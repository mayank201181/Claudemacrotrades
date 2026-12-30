"""Independent C09 checks. Rebuild US calendars, exact matched odds and stepdown.

Run python research/c09/replicate.py --work /path/to/work to check the sealed
table. It reads the pinned C08 data and the local private inputs only. Use
--emit to print the independent CSV to stdout without looking at estimates.
"""
from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import io
import json
import math
import os
import statistics
import sys
from bisect import bisect_left, bisect_right
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import date, timedelta
from fractions import Fraction
from itertools import groupby
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
CUT = date(2026, 12, 16)
DAY = timedelta(days=1)
BASE = date(1900, 1, 1)
ASSET = {
    "L1": ("PMI_USA", 1, "macro", "IP_USA", "trough"),
    "L2": ("curve2", 1, "equity10", "SPX", "stabilisation"),
    "L3": ("IP_USA", -1, "fx", "DXY", "peak"),
}


def load(path):
    opener = gzip.open if path.suffix == ".gz" else open
    with opener(path, "rt", newline="") as stream:
        yield from csv.DictReader(stream)


def hash_text(rows):
    return hashlib.sha256("".join("|".join(map(str, r)) + "\n" for r in rows).encode()).hexdigest()


def verify_design(root):
    spec = json.loads((HERE / "manifest.json").read_text())
    for file in ("definitions.md", "definitions_v2.md"):
        hashes = json.loads((HERE / "manifest_b.json").read_text())["protocol_sha256"]
        assert hashlib.sha256((HERE / file).read_bytes()).hexdigest() == hashes[file]
    for file in ("definitions.md", "lead_calendar.csv.gz", "phase_changes.csv.gz",
                 "macro_dates.csv.gz", "events/macro.csv", "events/equity.csv", "events/fx.csv"):
        assert hashlib.sha256((root / file).read_bytes()).hexdigest() == spec["c08_sha256"][file]
    for lead, keys in ASSET.items():
        frozen = spec["primaries"][lead]
        assert tuple(frozen[k] for k in ("series", "sign", "family", "instrument", "event")) == keys
        assert frozen["window_days"] == [30, 270]


def month(t):
    return 12 * t.year + t.month - 1


@dataclass(frozen=True)
class Reading:
    ref: date
    released: date
    value: float
    dated: bool


def original_inputs(folder):
    items = defaultdict(list)
    for line in load(folder / "usmacro.csv"):
        if line["series"] in ("IP_USA", "PMI_USA"):
            value = float(format(float(line["value"]), ".12g"))
            items[line["series"]].append(Reading(date.fromisoformat(line["date"]),
                date.fromisoformat(line["available"]), value, line["eligible"] == "1"))
    for row in load(folder / "yields.csv"):
        if row["T10Y2YM"]:
            start = date.fromisoformat(row["date"])
            first_next_month = (start + 32 * DAY).replace(day=1)
            items["curve2"].append(Reading(first_next_month - DAY, first_next_month + 6 * DAY,
                                           float(row["T10Y2YM"]), True))
    for records in items.values():
        records.sort(key=lambda x: x.ref)
        assert len({month(x.ref) for x in records}) == len(records)
        assert all(x.released <= CUT and month(x.ref) < month(CUT) for x in records)
    return items


def average3(items):
    return [round(math.fsum(r.value for r in items[k-2:k+1]) / 3, 10)
            for k in range(2, len(items))]


def publication_tape(items):
    """Later reference wins on common dates, including when it is neutral."""
    tape = {}
    for j in range(6, len(items)):
        seven = items[j-6:j+1]
        ref = seven[-1].ref
        announced = max(v.released for v in seven)
        if month(ref) - month(seven[0].ref) != 6 or (announced - ref).days > 125:
            continue
        a, b, centre, c, d = average3(seven)
        side = int(centre < min(a, b, c, d)) - int(centre > max(a, b, c, d))
        tape[announced] = ref.replace(day=1), side, int(all(v.dated for v in seven))
    return tape


def ip_troughs(records):
    groups = []
    for r in records:
        prev = groups[-1][-1] if groups else None
        if not prev or month(prev.ref) + 1 != month(r.ref) or prev.dated != r.dated:
            groups.append([])
        groups[-1].append(r)
    supports, troughs = {}, {}
    for group in groups:
        values = average3(group)
        last = {}
        prev = None
        for i in range(5, len(values) - 5):
            t, known = group[i+2].ref, group[i+7].released
            supports[t] = known
            before, x, after = values[i-5:i], values[i], values[i+1:i+6]
            if x > max(before) and x >= max(after) and x > min(after):
                kind = "peak"
            elif x < min(before) and x <= min(after) and x < max(after):
                kind = "trough"
            else:
                continue
            if prev == kind or (prev and i - last[prev] < 5) or i - last.get(kind, -15) < 15:
                continue
            prev, last[kind] = kind, i
            if kind == "trough":
                troughs[t] = known
    return supports, troughs


def prices(file, col):
    rows = [(date.fromisoformat(x["date"]), float(x[col])) for x in load(file) if x[col]]
    assert [t for t, p in rows] == sorted({t for t, p in rows}) and rows[-1][0] <= CUT
    return dict(rows)


def recoveries(history):
    buffer, hits, last = [], {}, None
    high = None
    for t, value in history.items():
        if not last or (t - last).days > 30:
            high, buffer = value, []
        elif high is None:
            if len(buffer) == 20 and value > max(buffer):
                hits[t] = t
                high = value
        elif value <= high * 0.9:
            high = None
        else:
            high = max(value, high)
        buffer = buffer[-19:] + [value]
        last = t
    return set(history), hits


def currency_peaks(history):
    """Build move support and date extremes independently on weekday indices."""
    a, z = min(history), max(history)
    dates = [a + i * DAY for i in range((z - a).days + 1) if (a + i * DAY).weekday() < 5]
    x = {i: math.log(history[t]) for i, t in enumerate(dates) if t in history}
    assert len(x) == len(history)
    observed = list(x)
    changes = {i: x[i] - x[i-1] for i in x if i-1 in x}
    sigma, support, peaks = {}, set(), {}
    earliest, prev, restart, last_confirmation = 0, 0, 0, 0
    pending = None
    for j, i in enumerate(observed):
        if (dates[i] - dates[prev]).days > 7:
            pending, restart = None, i
        prev = i
        while (dates[i] - dates[earliest]).days >= 365:
            earliest += 1
        if earliest:
            window = [changes[k] for k in range(earliest, i+1) if k in changes]
            if len(window) >= 126 and min(window) < max(window):
                sigma[i] = statistics.stdev(window)
        options = []
        for span in (21, 42, 63):
            start = i - span
            if start < restart or start not in sigma:
                continue
            count = j + 1 - bisect_left(observed, start)
            if 5 * count < 4 * (span + 1):
                continue
            support.add(dates[i])
            move = x[i] - x[start]
            amplitude = abs(move) / (sigma[start] * math.sqrt(span))
            if amplitude < 2 or start < last_confirmation:
                continue
            side = 1 if move > 0 else -1
            if all(side * x[i] >= side * x[k] for k in observed[j+1-count:j]):
                options.append((amplitude, -span, side, sigma[start]))
        if pending:
            point, direction, scale = pending
            reversal = direction * (x[point] - x[i])
            if i - point > 21 or reversal <= 0:
                pending = None
            elif reversal >= math.sqrt(21) * scale:
                if direction == 1:
                    peaks[dates[point]] = dates[i]
                pending, last_confirmation = None, i
                continue
            elif i - point == 21:
                pending = None
        if options and not pending:
            _, _, side, scale = max(options)
            pending = i, side, scale
    return support, peaks

def conditional_counts(margins):
    """Integer generating polynomial for independent uniform subsets by stratum."""
    count = [1]
    expectation = variance = Fraction()
    for size, hits, k in margins:
        assert 0 <= hits <= size and 0 < k <= size
        ways = [math.comb(hits, i) * math.comb(size - hits, k - i) for i in range(k + 1)]
        nxt = [0] * (len(count) + k)
        for j, old in enumerate(count):
            for i, factor in enumerate(ways):
                nxt[i+j] += old * factor
        assert sum(nxt) == sum(count) * math.comb(size, k)
        count = nxt
        p = Fraction(hits, size)
        expectation += k * p
        if size > 1:
            variance += k * p * (1 - p) * (size - k) / (size - 1)
    assert fraction_moment(count, 1) == expectation
    assert fraction_moment(count, 2) == variance + expectation ** 2
    return count, expectation, variance


def fraction_moment(counts, power):
    return Fraction(sum(n * i**power for i, n in enumerate(counts)), sum(counts))


def independent_anchors(ordered):
    """Only the first eligible event of a transitive component is scored."""
    return [t for i, t in enumerate(ordered) if i == 0 or (t - ordered[i - 1]).days > 270]


def score(phases, tape, direction, support, events):
    state_days = sorted(phases)
    reports = sorted(tape)
    strata, assigned = {}, {}
    pools = defaultdict(list)
    for t in sorted(set(support) | set(events)):
        first, last = bisect_left(reports, t - 270 * DAY), bisect_right(reports, t - 30 * DAY)
        if last - first < 7:
            continue
        # Calendar day t-1 includes all phase labels strictly before t.
        ptr = bisect_left(state_days, t)
        state = phases[state_days[ptr-1]] if ptr else ""
        if not state:
            continue
        signal = next((j for j in reports[first:last][::-1] if tape[j][1] == direction), None)
        strata[t] = state, t.month
        assigned[t] = signal
        pools[strata[t]].append(int(signal is not None))

    eligible = sorted(set(strata) & set(events))
    anchors = independent_anchors(eligible)
    anchor_counts = Counter(strata[t] for t in anchors)
    margins = {key: (len(pools[key]), sum(pools[key]), k) for key, k in anchor_counts.items()}
    counts, mean, variance = conditional_counts(margins.values())
    probs = {key: Fraction(h, n) for key, (n, h, _) in margins.items()}
    scores = {t: int(assigned[t] is not None) - probs[strata[t]] for t in anchors}

    latest = {assigned[t] for t in eligible if assigned[t] is not None}
    used = [assigned[t] for t in anchors if assigned[t] is not None]
    elapsed = [(t - assigned[t]).days for t in anchors if assigned[t] is not None]
    assert len(used) == len(set(used))
    assert all(30 <= d <= 270 for d in elapsed)
    n, h = len(anchors), len(used)
    assert sum(scores.values()) == h - mean
    q1, median, q3 = statistics.quantiles(elapsed, n=4, method="inclusive")
    pattern = [(d, assigned[d] or "", *strata[d], *margins[strata[d]]) for d in anchors]
    row = dict(n_assessments=len(tape), n_calendar=len(events), n_target_pool=len(support),
               n_eligible_pool=len(strata), n_events=len(eligible),
               n_event_hits=sum(assigned[t] is not None for t in eligible),
               distinct_latest=len(latest), n_episodes=n, n_hits=h, assigned_unique=len(set(used)),
               hit_rate=h / n, matched_rate=float(mean / n), lift_pp=float(100 * (h - mean) / n),
               exact_p=float(Fraction(sum(counts[h:]), sum(counts))),
               lag_q25_days=q1, lag_median_days=median, lag_q75_days=q3,
               anchors_sha256=hash_text(pattern))
    return row, scores, variance


def stepdown(summaries):
    buckets = 1 + (CUT - BASE).days // 270
    seed = hashlib.sha256(b"20261217|C09|A2").digest()[:8]
    random = np.random.Generator(np.random.PCG64(int.from_bytes(seed, "little")))
    resample = random.multinomial(buckets, np.full(buckets, 1/buckets), size=2000)
    simulated = {}
    for lead, (row, scores, variance) in summaries.items():
        avg = sum(scores.values()) / len(scores)
        blocks = [Fraction() for _ in range(buckets)]
        for t, score_value in scores.items():
            blocks[(t - BASE).days // 270] += score_value - avg
        assert sum(blocks) == 0
        sd = math.sqrt(max(sum(v ** 2 for v in blocks), variance))
        assert len(scores) > 1 and sd > 0
        row["se"] = sd / len(scores)
        row["stat"] = float(sum(scores.values())) / sd
        simulated[lead] = (resample @ np.array(blocks, dtype=float)) / sd

    remaining, previous = set(summaries), 0.0
    while remaining:
        observed = max(summaries[s][0]["stat"] for s in remaining)
        joint = np.maximum.reduce([simulated[s] for s in sorted(remaining)])
        previous = max(previous, (1 + sum(x >= observed - 1e-12 for x in joint)) / 2001)
        for s in tuple(remaining):
            row = summaries[s][0]
            if row["stat"] == observed:
                row["rw_p"] = float(previous)
                remaining.remove(s)


def reconstruct(work):
    root = work / "research" / "c08"
    inputs = work / "inputs"
    verify_design(root)
    records = original_inputs(inputs)
    ledgers = {key: publication_tape(data) for key, data in records.items()}
    expected = defaultdict(dict)
    for item in load(root / "lead_calendar.csv.gz"):
        if item["series"] in ledgers:
            d = date.fromisoformat(item["available"])
            assert d not in expected[item["series"]]
            expected[item["series"]][d] = (date.fromisoformat(item["month"]),
                                           int(item["direction"]), int(item["eligible"]))
    assert ledgers == expected, "Release, direction or eligibility discrepancy"
    dates = {"L1": ip_troughs(records["IP_USA"]),
             "L2": recoveries(prices(inputs / "cash.csv", "SPX")),
             "L3": currency_peaks(prices(inputs / "fx.csv", "DXY"))}
    centres = {date.fromisoformat(r["date"]): date.fromisoformat(r["known"])
               for r in load(root / "macro_dates.csv.gz") if r["series"] == "IP_USA" and r["known"]}
    assert dates["L1"][0] == centres, "IP support discrepancy"
    phases = {date.fromisoformat(r["date"]): r["phase"]
              for r in load(root / "phase_changes.csv.gz") if r["economy"] == "USA"}
    summaries = {}
    for code, (key, sign, family, asset, event) in ASSET.items():
        support, actual = dates[code]
        file = "equity" if family == "equity10" else family
        frozen = {date.fromisoformat(x["date"]): date.fromisoformat(x["known"])
                  for x in load(root / "events" / (file + ".csv"))
                  if (x["economy"], x["family"], x["instrument"], x["event"]) ==
                     ("USA", family, asset, event)}
        assert actual == frozen, code + " dated event or recognition discrepancy"
        summaries[code] = score(phases, ledgers[key], sign, support, actual)
    stepdown(summaries)
    table = io.StringIO()
    writer = csv.DictWriter(table, fieldnames=["lead", *summaries["L1"][0]], lineterminator="\n")
    writer.writeheader()
    for code, (row, _, _) in summaries.items():
        writer.writerow({"lead": code, **{k: format(v, ".13g") if isinstance(v, float) else v
                                          for k, v in row.items()}})
    return table.getvalue()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work", type=Path, default=Path(os.environ.get("C09_WORK", HERE.parents[2] / "work")))
    parser.add_argument("--emit", action="store_true")
    options = parser.parse_args()
    estimates = reconstruct(options.work)
    if options.emit:
        sys.stdout.write(estimates)
    elif (HERE / "replication.csv").read_text() != estimates:
        raise SystemExit("Replicated values differ from the sealed independent estimates")
    else:
        print("All three independent estimates reproduced from US source inputs")
