"""Independent replay of the C08 search and its 1,000 frozen A1 rotations.

Run with --work "$C09_WORK" --private "$PRIVATE_AUDIT". The default pass
reads the pinned C08 observations and writes a sealed ranking privately.
Use replay_selection_compare.py as a separate pass to compare sealed results.
"""

from __future__ import annotations

import argparse
import csv
from datetime import datetime, timezone
from hashlib import sha256
from itertools import groupby
import json
from pathlib import Path

import numpy as np
import pandas as pd

from replay_selection_calendars import (
    DAYS, HERE, KEY, PHASES, YEAR, check_inputs, compare_routes, digest, index, reconstruct,
)

N = 1000
EPS = 1.e-12
SPLIT = index(["2000-01-01", "2018-01-01"])
LIMITS = {"all": (0, DAYS), "strict": (0, DAYS), "2000-17": tuple(SPLIT), "2018+": (SPLIT[1], DAYS)}
VERIFY_FIELDS = (
    "direction", "n_events", "n_hit", "hit_rate", "null_hit", "null_pct", "lead_median",
    "lead_min", "lead_max", "n_turns", "n_false", "false_alarm", "null_false", "p",
    "n_calendar", "n_released", "n_free", "n_years", "n_controls", "n_null", "reason",
    "null_lead_median", "null_lead_min", "null_lead_max", "n_null_hits",
)


def rng(*parts):
    tag = "|".join(("20261217", *parts))
    seed = int.from_bytes(sha256(tag.encode()).digest()[:8], "little")
    return np.random.Generator(np.random.PCG64(seed))


def displacement(name, length):
    stream = rng("C09", "A1", name)
    if length >= 48:
        draws = stream.integers(24, length - 23, size=N)
    elif length >= 2:
        options = np.arange(24, 24 + length)
        draws = stream.choice(options[options % length != 0], size=N)
    else:
        draws = np.zeros(N, dtype=int)
    return np.r_[0, draws]


def sign(target):
    _, family, symbol, label = target
    negative = label in ("peak", "last_hike", "penultimate_hike", "first_cut", "second_cut")
    invert = family == "fx" and symbol.startswith("USD")
    return -1 if negative != invert else 1


class Shifted:
    """One source, orientation and fixed eligibility mask. Compute each distinct roll once."""

    def __init__(self, tape, direction, strict, shifts):
        available = index(tape.available)
        assert (np.diff(available) > 0).all() and available[0] >= 0 and available[-1] < DAYS
        slots = np.flatnonzero(tape.eligible.to_numpy() == 1) if strict else np.arange(len(tape))
        self.dates = available[slots]
        values = tape.direction.to_numpy(dtype=np.int8)
        offsets, order = np.unique(shifts % len(tape), return_inverse=True)
        self.order = order
        self.size = len(offsets)
        rolls = (slots[None, :] - offsets[:, None]) % len(tape)
        self.group, self.slot = np.nonzero(values[rolls] == direction)
        triggers = self.dates[self.slot]
        self.original = triggers[self.group == order[0]]

        # A hit is membership of the union of all forward alarm windows.
        # Assign the overlap with a preceding interval only to that earlier interval.
        self.lo = triggers + 30
        self.hi = triggers + 271
        same = self.group[1:] == self.group[:-1]
        self.lo[1:] = np.maximum(self.lo[1:], self.hi[:-1] * same)

    def reduce(self, weights):
        sums = np.bincount(self.group, weights=weights, minlength=self.size)
        return sums.astype(np.int64)[self.order]

    def hits(self, events):
        prefix = np.cumsum(np.r_[0, np.bincount(events.ravel(), minlength=DAYS+270)])
        return self.reduce(prefix[self.hi] - prefix[self.lo])

    def alarms(self, valid, events, anchors, draws):
        """Calculate all null false alarms from the union of date windows in each draw."""
        starts = self.dates + 30
        stops = self.dates + 271

        def absent(a):
            return a.searchsorted(starts) == a.searchsorted(stops)

        failures = absent(events)
        if len(anchors):
            fixed = np.setdiff1d(events, anchors, assume_unique=True)
            ordered = np.sort(draws, axis=1)
            lo = self.dates.searchsorted(ordered - 270)
            hi = self.dates.searchsorted(ordered - 29)
            lo[:, 1:] = np.maximum(lo[:, 1:], hi[:, :-1])
            # Count matched sets that cover each assessment, once per set.
            enter = np.bincount(lo.ravel(), minlength=len(starts)+1)
            leave = np.bincount(hi.ravel(), minlength=len(starts)+1)
            covered = np.cumsum(enter - leave)[:-1]
            assert np.all((0 <= covered) & (covered <= N))
            null = (N - covered) * absent(fixed)
        else:
            null = failures * N
        alarms = self.reduce(valid[self.slot])
        misses = self.reduce((valid & failures)[self.slot])
        null_misses = self.reduce((valid * null)[self.slot])
        assert np.all(misses <= alarms) and np.all(null_misses <= alarms * N)
        return alarms, misses, null_misses


def subsets(stream, pool, k):
    """Uniform ordered subsets, with identical random consumption to the C08 rule."""
    size = len(pool)
    if size == k:
        return np.broadcast_to(pool, (N, size))
    slots = np.column_stack([stream.integers(size - i, size=N) for i in range(k)])
    # Undo each deletion from last to first, substituting the item moved
    # from the right edge into its selected position for later picks.
    for i in range(k - 2, -1, -1):
        later = slots[:, i+1:]
        later[later == slots[:, i, None]] = size - 1 - i
    selected = pool[slots]
    if k > 1:
        assert (np.diff(np.sort(selected, axis=1), axis=1) > 0).all()
    return selected


def controls(series, target, period, dates, strata, actual):
    stream = rng("turn", *target, series, period)
    n_free = n_years = n_controls = 0
    pieces = []
    labels, k = np.unique(strata[actual], return_counts=True)
    for label, number in zip(labels, k):
        pool = dates[strata == label]
        assert number <= len(pool)
        pieces.append(subsets(stream, pool, number))
        n_controls += len(pool) - number
        if len(pool) > number:
            n_free += number
        if YEAR[pool[0]] != YEAR[pool[-1]]:
            n_years += number
    matrix = np.column_stack(pieces) if pieces else np.empty((N, 0), dtype=np.int32)
    return matrix, n_free, n_years, n_controls


def audit_unshifted(aligned, events, draws, hits, sum_draw_hits):
    """Compute actual C08 leads and tails directly, separately checking the union method."""
    previous = np.r_[-DAYS, aligned]

    def lag(x):
        result = x - previous[aligned.searchsorted(x-29)]
        return np.where(result <= 270, result, 0)

    raw = lag(events)
    leads = raw[raw > 0]
    sampled = np.sort(lag(draws), axis=1)[:, ::-1]
    freq = np.count_nonzero(sampled, axis=1)
    assert freq.sum() == sum_draw_hits and hits == len(leads)
    metrics = {
        "p": (1 + np.count_nonzero(freq >= hits)) / (1+N),
        "null_pct": (np.count_nonzero(freq < hits) + np.count_nonzero(freq == hits) * .5) / N,
    }
    if hits:
        metrics.update(lead_min=leads.min(), lead_max=leads.max(), lead_median=np.median(leads))
    which = np.flatnonzero(freq)
    if len(which):
        k = freq[which]
        middle = (sampled[which, k//2] + sampled[which, (k-1)//2]) * .5
        metrics.update(n_null_hits=len(k), null_lead_median=np.mean(middle),
                       null_lead_min=np.mean(sampled[which, k-1]), null_lead_max=np.mean(sampled[which, 0]))
    return metrics


def evaluate(series, target, period, window, shifted):
    lo, hi = LIMITS[period]
    released = shifted.dates

    def within(v):
        return (v >= lo) & (v < hi)

    n_calendar = np.count_nonzero(within(window.raw))
    events = window.permitted[within(window.permitted)]
    raw = window.dates
    enough = released.searchsorted(raw - 29) - released.searchsorted(raw - 270) >= 7
    kept = enough & within(raw) & (window.strata >= 0)
    dates = raw[kept]
    actual = np.isin(dates, events, assume_unique=True)
    anchors = dates[actual]
    n = len(anchors)
    n_released = np.count_nonzero(enough[raw.searchsorted(events)])
    draws, free, years, extra = controls(series, target, period, dates, window.strata[kept], actual)

    valid = (released >= lo) & (released + 270 < hi) & window.complete[released]
    alarms, misses, null_misses = shifted.alarms(valid, events, anchors, draws)
    hit = shifted.hits(anchors)
    null_hit = shifted.hits(draws)
    assert (hit <= n).all() and (null_hit <= n * N).all()
    row = dict(direction=sign(target), n_calendar=n_calendar, n_released=n_released, n_events=n,
               n_hit=hit[0], n_turns=alarms[0], n_free=free, n_years=years, n_controls=extra,
               n_null=N if n or alarms[0] else 0, reason="")
    if alarms[0]:
        row.update(n_false=misses[0], false_alarm=misses[0]/alarms[0],
                   null_false=(null_misses[0]/N)/alarms[0])
    if n:
        rate, baseline = hit/n, (null_hit/N)/n
        row.update(hit_rate=rate[0], null_hit=baseline[0])
        row.update(audit_unshifted(shifted.original, anchors, draws, hit[0], null_hit[0]))
        if not free:
            row["reason"] = "fixed"
        elif n < 5 or years < 5:
            row["reason"] = "thin"
    else:
        row["reason"] = "no_event" if not n_calendar else "no_overlap" if not n_released else "no_phase"
        rate = baseline = np.full(N+1, np.nan)
    denominator = np.maximum(alarms, 1)
    quality = (alarms > 0) & (misses/denominator <= (null_misses/N)/denominator + EPS)
    return row, rate, baseline, quality


def printed(field, value):
    if value is None:
        return ""
    if isinstance(value, str):
        return value
    if field == "p":
        return format(value, ".7g")
    if field.startswith("n_") or field in ("lead_max", "lead_min", "direction"):
        return format(value, ".12g")
    return format(value, ".4g")


def ranked(answers):
    row, rate, base, alarm_ok = answers["all"]
    dev, r0, b0, _ = answers["2000-17"]
    late, r1, b1, _ = answers["2018+"]
    strict, r2, b2, _ = answers["strict"]
    n = row["n_events"]
    eligible = (n >= 10 and row["n_free"] >= 5 and row["n_years"] >= 5
                and dev["n_events"] >= 3 and late["n_events"] >= 3)
    if not eligible:
        return False, np.zeros(N+1, dtype=bool), np.zeros(N+1)
    advantage = rate - base
    keep = (advantage >= .1-EPS) & alarm_ok & (r0 > b0+EPS) & (r1 > b1+EPS)
    if strict["n_events"] >= 5:
        keep &= r2 >= b2-EPS
    return True, keep, advantage * n / (n+10)


def save(path, rows):
    with path.open("x", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=rows[0].keys(), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def leaders(winners):
    # Sort before removing repeat economy and source pairs.
    order = sorted(winners, key=lambda v: (-v[0], -v[1], v[2][0], v[2][3], v[2][4], v[2][1], v[2][2]))
    chosen = {}
    for item in order:
        chosen.setdefault(item[2][:2], item)
    return list(chosen.values())


def summarize(draw, winners):
    selected = leaders(winners)
    row = dict(draw=draw, qualifying=len(winners), distinct=len(selected),
               retained=min(15, len(selected)),
               score_ties=len(winners)-len(set(v[0] for v in winners)))
    scores = []
    for i in range(3):
        score, n, key = selected[i] if i < len(selected) else (0., 0, ())
        scores.append(score)
        rank = i + 1
        row[f"id_{rank}"] = "|".join(key)
        row[f"n_{rank}"] = n
        row[f"rank_{rank}"] = score
    row["sum3"] = sum(scores)
    return row


def probabilities(rows):
    comparisons = []
    for field in ("rank_1", "rank_2", "rank_3", "sum3"):
        for label in ([field, "maximum"] if field in ("rank_2", "rank_3") else [field]):
            observed = rows[0][field]
            values = np.asarray([r["rank_1" if label == "maximum" else label] for r in rows[1:]])
            exceed = np.count_nonzero(values >= observed-EPS)
            ties = np.count_nonzero(np.abs(values-observed) <= EPS)
            comparisons.append(dict(statistic=field, reference=label, observed=observed, ties=ties,
                                    exceedances=exceed, draws=N, plus_one_p=(1+exceed)/(1+N)))
    return comparisons


def execute(work, private):
    private.mkdir(parents=True, exist_ok=True)
    root, reference, roster = check_inputs(work)
    masks, routes = reconstruct(work, root, roster)
    assert len(routes) == 1292 and not compare_routes(routes)
    clocks = pd.read_csv(root / "lead_calendar.csv.gz")
    tapes = {key: frame.sort_values("available") for key, frame in clocks.groupby("series")}
    assert len(tapes) == 154 and set(tapes) == {k[0] for k in roster}
    candidates = [[] for _ in range(N+1)]
    counts = {p: 0 for p in PHASES}
    verified, discrepancies = [], []
    short = short_keys = short_viable = eligible = screened = 0
    shifted_inputs = sha256()
    for series, keys in groupby(roster, key=lambda k: k[0]):
        tape = tapes[series]
        short += int(len(tape) < 48)
        shifts = displacement(series, len(tape))
        aligned = {}
        for key in keys:
            target = key[1:]
            direction = sign(target)
            metrics = {}
            for period in PHASES:
                strict = period == "strict"
                tag = (direction, strict)
                if tag not in aligned:
                    aligned[tag] = Shifted(tape, direction, strict, shifts)
                result = evaluate(series, target, period, masks[target, strict], aligned[tag])
                metrics[period] = result
                baseline, rates, controls_mean, alarms = result
                shifted_inputs.update(rates.astype("<f8").tobytes())
                shifted_inputs.update(controls_mean.astype("<f8").tobytes())
                shifted_inputs.update(np.packbits(alarms).tobytes())
                counts[period] += baseline["n_events"]
                original = reference[(*key, period)]
                values = {field: printed(field, baseline.get(field)) for field in VERIFY_FIELDS}
                for field, value in values.items():
                    if value != original[field]:
                        discrepancies.append((key, period, field, value, original[field]))
                verified.append(dict(zip(KEY, key)) | {"period": period} | values)
            covered, passes, utility = ranked(metrics)
            full = metrics["all"][0]
            n = full["n_events"]
            screened += int(n >= 10 and full["n_free"] >= 5 and full["n_years"] >= 5)
            eligible += int(covered)
            short_keys += int(len(tape) < 48)
            short_viable += int(len(tape) < 48 and covered)
            for draw in np.flatnonzero(passes):
                candidates[draw].append((utility[draw], n, key))
        if (len(verified) // 4) % 400 < 25:
            print("audited", len(verified), "C08 period cells", flush=True)
    assert not discrepancies, (len(discrepancies), discrepancies[:8])
    assert len(verified) == len(reference)
    with (root / "shortlist.csv").open() as stream:
        archive = [tuple(r[k] for k in KEY) for r in csv.DictReader(stream)]
    actual = [key for _, _, key in leaders(candidates[0])[:15]]
    assert actual == archive and len(actual) == 15
    rows = [summarize(draw, items) for draw, items in enumerate(candidates)]
    probs = probabilities(rows)
    save(private / "verified.csv", verified)
    save(private / "top.csv", rows)
    save(private / "probability.csv", probs)
    seal = {
        "utc": datetime.now(timezone.utc).isoformat(),
        "code_sha256": {f.name: digest(f) for f in (HERE / "replay_selection.py",
                                                     HERE / "replay_selection_calendars.py")},
        "private_sha256": {f: digest(private / f) for f in ("verified.csv", "top.csv", "probability.csv")},
        "routes_sha256": sha256(json.dumps(routes, sort_keys=True).encode()).hexdigest(),
        "shifted_inputs_sha256": shifted_inputs.hexdigest(),
        "sources": len(tapes), "short_sources": short, "short_keys": short_keys,
        "short_keys_with_coverage": short_viable, "all_coverage": screened,
        "split_coverage": eligible, "matched_events_by_period": {p: int(v) for p, v in counts.items()},
        "period_rows": len(verified), "fields_checked": len(VERIFY_FIELDS),
        "actual_shortlist_ids_in_order": len(actual), "draws": N,
        "ties_before_dedup": sum(v["score_ties"] for v in rows),
        "incomplete_top_three_draws": sum(r["distinct"] < 3 for r in rows[1:]),
    }
    with (private / "seal.json").open("x") as fh:
        json.dump(seal, fh, indent=2, sort_keys=True)
        fh.write("\n")
    print(json.dumps(seal, indent=2, sort_keys=True))
    print(rows[0])
    print(probs)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work", type=Path, required=True)
    parser.add_argument("--private", type=Path, required=True)
    args = parser.parse_args()
    execute(args.work, args.private)
