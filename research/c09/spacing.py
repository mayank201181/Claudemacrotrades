"""Count how often the existing matched sets respect the observed minimum spacing.

This is a calculation on the date pools of the three A2 comparisons and 20 US
discovery questions. No forward outcome or shifted test is evaluated. Only a
path's observability matters. Keep all original denominators, p-values and grades.
"""
from __future__ import annotations

import argparse
from base64 import b64decode
from bisect import bisect_left, bisect_right
from collections import Counter, defaultdict
import csv
from datetime import date
from fractions import Fraction
import gzip
from hashlib import sha256
import json
from math import comb, prod
import os
from pathlib import Path

import numpy as np

from protocol import HERE, SPEC
from run_history import DAY, clock_data, phase_calendar, rows, table


def before_event(work):
    filename = work/"research"/"c08"/"lead_calendar.csv.gz"
    expected = json.loads((HERE/"manifest.json").read_text())["c08_sha256"][filename.name]
    assert sha256(filename.read_bytes()).hexdigest() == expected
    calendars = defaultdict(list)
    with gzip.open(filename, "rt") as f:
        for r in csv.DictReader(f):
            calendars[r["series"]].append(date.fromisoformat(r["available"]))
    support = HERE/"c08_support.json.gz"
    assert sha256(support.read_bytes()).hexdigest() == json.loads(
        (HERE/"primary_receipt.json").read_text())["sha256"][support.name]
    with gzip.open(support, "rt") as f:
        route = json.load(f)
    start, stop = date.fromisoformat(route["origin"]), date.fromisoformat(route["cut"])
    for label, spec in SPEC.items():
        series, iso, family, instrument, event, _ = spec
        key = "|".join((iso, family, instrument, event, "0"))
        code = route["routes"][key][0]
        data = route["masks"][code]
        assert sha256(data.encode()).hexdigest() == code
        days = np.unpackbits(np.frombuffer(b64decode(data), np.uint8), count=(stop-start).days+1)
        history = sorted(calendars[series])
        eligible = []
        for offset in np.flatnonzero(days):
            d = start+int(offset)*DAY
            if bisect_right(history, d-30*DAY)-bisect_left(history, d-270*DAY) >= 7:
                eligible.append(d)
        selected = [date.fromisoformat(r["event"]) for r in rows("episodes.csv") if r["lead"] == label]
        yield label, 270, eligible, selected


def after_signal():
    questions = table("shortlist.csv")
    wanted = {q[k] for q in questions.values() for k in ("signal", "confirm")}-{"-1"}
    floors, tapes, states = clock_data(wanted)
    dates = defaultdict(list)
    symbols = {r["target"]: (r["instrument"], r["horizon"]) for r in rows("targets.csv")
               if r["mode"] == "forward" and r["sign"] == "1"}
    for r in rows("market_signs.csv.gz"):
        if r["target"] in symbols and r["end"]:
            dates[symbols[r["target"]]].append(date.fromisoformat(r["date"]))
    selected = defaultdict(list)
    for r in rows("flag_history.csv.gz"):
        if r["status"] == "fresh" and r["measured"] == "True":
            selected[r["id"]].append(date.fromisoformat(r["decision"]))
    for label, q in questions.items():
        ids = [q[k] for k in ("signal", "confirm") if q[k] != "-1"]
        state = q["state"]
        floor = max([1976 if state == "slope_pos" else 1970]+[floors[k] for k in ids])
        schedules = [[a[0] for a in tapes[k, floor]] for k in ids]
        symbol = q["market"] if state in ("above_ma", "high_rv") else "USA"
        lo, hi = int(q["from_days"]), int(q["to_days"])
        threshold = 5 if q["window"] == "0" else 7
        eligible = []
        for d in dates[q["market"], q["horizon"]]:
            if d.year < floor or (state != "all" and states[state, symbol, floor][d] == -1):
                continue
            if all(bisect_right(w, d-lo*DAY)-bisect_left(w, d-hi*DAY) >= threshold for w in schedules):
                eligible.append(d)
        yield label, max(270, hi-lo), eligible, selected[label]


def pools(work):
    change, phase = phase_calendar(work)

    def group(d):
        return phase[bisect_left(change, d)-1], d.month

    a = {r["lead"]: r for r in rows("primary.csv")}
    b = table("shortlist.csv")
    for label, width, dates, selected in (*before_event(work), *after_signal()):
        assert dates == sorted(set(dates)) and set(selected) <= set(dates)
        assert all((y-x).days > width for x, y in zip(selected, selected[1:]))
        target = Counter(group(d) for d in selected)
        assert all(p for p, _ in target)
        ordering = sorted(target)
        counts = [target[g] for g in ordering]
        tags = {g: k for k, g in enumerate(ordering)}
        opportunities = [(d.toordinal(), tags[group(d)]) for d in dates if group(d) in tags]
        if label in a:
            assert sum(counts) == int(a[label]["n_episodes"])
            assert len(opportunities) == sum(counts)+int(a[label]["controls"])
        else:
            assert sum(counts) == int(b[label]["n_episodes"])
            assert sum(bool(group(d)[0]) for d in dates) == int(b[label]["n_base"])
            sizes = Counter(i for _, i in opportunities)
            for r in rows("flag_history.csv.gz"):
                if r["id"] == label and r["status"] == "fresh" and r["measured"] == "True":
                    assert sizes[tags[group(date.fromisoformat(r["decision"]))]] == int(r["match_n"])
        yield label, width, opportunities, counts, set(d.toordinal() for d in selected)


def limits(opportunities, quota, gap):
    """Only keep strata counts still attainable using the remaining opportunities."""
    days, tags = zip(*opportunities)
    assert all(a < b for a, b in zip(days, days[1:]))
    tags = np.asarray(tags)
    used = np.zeros((len(days)+1, len(quota)), np.int32)
    used[1:] = np.cumsum(np.eye(len(quota), dtype=np.int32)[tags], axis=0)
    maximum = np.asarray(quota)
    assert np.all((0 < maximum) & (maximum <= used[-1]))
    low = np.maximum(0, maximum+used-used[-1])
    high = np.minimum(maximum, used)
    jumps = np.searchsorted(days, np.asarray(days)-gap, side="left")
    return low, high, jumps


def exact(opportunities, quota, gap):
    """Coefficient of the stratum quotas in the polynomial of spaced subsets.

    Skip date i, or include i after any subset ending strictly before i-gap.
    Slices represent the same stratum counts even as lower/upper bounds change.
    NumPy's object arrays here store arbitrary-precision Python integers.
    """
    low, high, jumps = limits(opportunities, quota, gap)
    live = {0: np.ones((1,)*len(quota), dtype=object)}
    uses = Counter(jumps)
    units = np.eye(len(quota), dtype=np.int64)
    for i, ((_, group), previous) in enumerate(zip(opportunities, jumps, strict=True), 1):
        values = np.zeros(tuple(high[i]-low[i]+1), dtype=object)
        for src, increment in ((i-1, 0), (previous, units[group])):
            lower = low[src]+increment
            lo, hi = np.maximum(low[i], lower), np.minimum(high[i], high[src]+increment)
            if np.all(lo <= hi):
                dest = tuple(map(slice, lo-low[i], hi-low[i]+1))
                origin = tuple(map(slice, lo-lower, hi-lower+1))
                values[dest] += live[src][origin]
        live[i] = values
        uses[previous] -= 1
        for k in {previous, i-1}:
            if not uses[k]:
                del live[k]
    assert len(live) == 1 and values.size == 1 and type(values.item()) is int
    return values.item()


def proximity(opportunities, quota, gap):
    """Expected pair count. Each pair is weighted by its joint inclusion probability."""
    size = Counter(s for _, s in opportunities)
    pairs = Counter()
    first = 0
    for i, (day, group) in enumerate(opportunities):
        while opportunities[first][0] < day-gap:
            first += 1
        for _, other in opportunities[first:i]:
            pairs[other, group] += 1
    return sum((count*Fraction(quota[x], size[x])*Fraction(quota[y]-int(x == y), size[y]-int(x == y))
                for (x, y), count in pairs.items()), start=Fraction())


def report(label, gap, opportunities, quota, anchors):
    assert {d for d, _ in opportunities} >= anchors and len(anchors) == sum(quota)
    sizes = Counter(i for _, i in opportunities)
    assert Counter(i for d, i in opportunities if d in anchors) == dict(enumerate(quota))
    denominator = prod(comb(sizes[i], k) for i, k in enumerate(quota))
    disjoint = prod(comb(sizes[i]-k, k) for i, k in enumerate(quota))
    expected = sum(Fraction(k*k, sizes[i]) for i, k in enumerate(quota))
    close = proximity(opportunities, quota, gap)
    numerator = exact(opportunities, quota, gap)
    reverse = [(-d, i) for d, i in reversed(opportunities)]
    assert numerator == exact(reverse, quota, gap)
    assert 0 < numerator <= denominator and 0 <= disjoint < denominator
    probability = Fraction(numerator, denominator)
    # A set with any short gap has at least one close pair.
    assert 1-probability <= close <= (1-probability)*comb(len(anchors), 2)
    return dict(id=label, spacing_days=gap, episodes=len(anchors), strata=len(quota),
                dates=len(opportunities), min_case_overlap=sum(max(0, 2*k-sizes[i]) for i, k in enumerate(quota)),
                expected_case_overlap=float(expected), expected_close_pairs=float(close),
                total_sets=denominator, sets_without_cases=disjoint, sets_spaced=numerator,
                share_without_cases=disjoint/denominator, share_spaced=float(probability))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--work", type=Path, default=Path(os.environ.get("C09_WORK", HERE.parents[2]/"work")))
    cli.add_argument("--out", type=Path, required=True)
    opts = cli.parse_args()
    result = []
    for item in pools(opts.work):
        info = report(*item)
        print(info["id"], info["share_spaced"], info["expected_close_pairs"], flush=True)
        result.append(info)
    assert len(result) == 23
    with opts.out.open("x", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=result[0].keys(), lineterminator="\n")
        writer.writeheader()
        writer.writerows(result)
