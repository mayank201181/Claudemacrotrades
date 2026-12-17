"""Independent reconstruction of every archived discovery J, I and X observation.

Uses raw US discovery sessions with the original C08 and C09 eligibility rules.
No Hybrid routines, production calendar code, lead estimates or held series.
"""
from __future__ import annotations

import argparse
from bisect import bisect_right
from collections import Counter, defaultdict
import csv
from datetime import date
from hashlib import sha256
from itertools import product
from math import floor
from pathlib import Path

import numpy as np

from replicate import CUT, DAY, HERE, load
from replicate_b import verify_discovery

RATES = ("US2Y", "US10Y")
EQUITY_FX = ("SPX", "DXY")
DRIVERS = EQUITY_FX + RATES + ("NDX", "VIX", "COPPER", "GOLD")
SIGNS = {-1: "dn", 1: "up"}


def prices(work):
    bars = {name: {} for name in DRIVERS}
    for stream, columns in [("cash", set(DRIVERS)-{"DXY"}), ("fx", {"DXY"})]:
        with (work/"inputs"/(stream+".csv")).open() as f:
            rows = csv.reader(f)
            fields = next(rows)
            slots = {k: fields.index(k) for k in columns}
            for r in rows:
                d = date.fromisoformat(r[0])
                if d > CUT or d.weekday() >= 5 or d.year < 1970:
                    continue
                for sym, ix in slots.items():
                    if r[ix] and (sym not in RATES or d.year >= 1976):
                        assert d not in bars[sym]
                        bars[sym][d] = float(r[ix])
    return bars


def endpoints(days, t):
    """Inclusive weekday density and a reset on every gap exceeding a week."""
    start = 0
    for k, d in enumerate(days):
        if k and (d-days[k-1]).days > 7:
            start = k
        if k < start+t:
            continue
        first = days[k-t]
        weeks = (d-first).days//7 + int(d.weekday() < first.weekday())
        count = 5*weeks + d.weekday() - first.weekday() + 1
        if 4*count <= 5*(t+1):
            yield k


def change(a, b, rate):
    if not rate:
        return (b-a)/abs(a)*100
    u, v = round(10_000*a), round(10_000*b)
    tolerance = 8*np.finfo(float).eps
    if abs(a-u/10_000) <= tolerance and abs(b-v/10_000) <= tolerance:
        return ((v-u)/100)/100
    return b-a


def train(moves, rate, probability):
    """Direct counting on the expanding fit. Update both endpoints before the rounding step."""
    scale = 100 if rate else 1
    count = np.count_nonzero
    minimum = .01/scale
    pos, neg = count(moves >= minimum), count(moves <= -minimum)
    if max(pos, neg)/len(moves) <= probability:
        return minimum
    sample = moves if pos >= neg else -moves
    lower, upper = 0., (200. if rate else 30.)
    for _ in range(20):
        midpoint = (lower+upper)*.5
        incidence = count(sample >= midpoint/scale)/len(sample)
        if incidence > probability:
            lower = midpoint
        else:
            upper = midpoint
        if abs(incidence-probability) < .01:
            break
    return floor((lower+upper)*5+.5)/10/scale


def calendar(start):
    year, month = start.year, start.month
    while (year, month) < (CUT.year, CUT.month):
        prior = date(year, month, 1)-DAY
        year, month = (year+1, 1) if month == 12 else (year, month+1)
        yield prior, date(year, month, 1)-DAY


def observations(first, second, a, b, tenor, start):
    rate = b in RATES
    start = max(start, 1976 if rate else 1970)
    native = sorted(d for d in first if d.year >= start)
    expiry = []
    raw = []
    for i in endpoints(native, tenor):
        expiry.append(native[i])
        raw.append(change(first[native[i-tenor]], first[native[i]], False))
    counts = {s: np.r_[0, (s*np.array(raw) >= 5).cumsum()] for s in SIGNS}
    common = [d for d in native if d in second]
    known = []
    last = date.min
    for d in common:
        if rate:
            last = max(last, d + (14 if d.year < 1990 else 1)*DAY)
        known.append(last if rate else d)
    terminal, available, leg_a, leg_b = [], [], [], []
    breaks = []
    for i in endpoints(common, tenor):
        first_day, d = common[i-tenor], common[i]
        if not all((first[first_day], first[d], second[first_day], second[d])):
            continue
        if terminal and (d-terminal[-1]).days > 7:
            breaks.append(len(terminal))
        terminal.append(d)
        available.append(known[i])
        leg_a.append(change(first[first_day], first[d], False))
        leg_b.append(change(second[first_day], second[d], rate))
    x, y = np.asarray(leg_a), np.asarray(leg_b)
    for prior, ref in calendar(terminal[0]):
        native_n = bisect_right(expiry, prior)
        training = bisect_right(available, prior)
        k = bisect_right(terminal, ref)
        if min(native_n, training) < 252 or (ref-terminal[k-1]).days > 7:
            continue
        publish = max(ref+DAY, available[k-1])
        if publish > CUT:
            continue
        assert available[training-1] <= prior < ref < publish
        assert training == len(terminal) or prior < available[training]
        last_gap = breaks[bisect_right(breaks, k-1)-1] if breaks and k > breaks[0] else 0
        if k-last_gap < 252:
            continue
        for sa in SIGNS:
            prob = int(counts[sa][native_n])/native_n
            level = train(y[:training], rate, prob)
            for width in (252, 756):
                if k-last_gap < width:
                    continue
                first_hit = x[k-width:k]*sa >= 5.
                for sb in SIGNS:
                    second_hit = y[k-width:k]*sb >= level
                    both = int(np.count_nonzero(first_hit & second_hit))
                    together = int(first_hit.sum())*int(second_hit.sum())
                    measures = dict(J=both/width, I=together/(width*width),
                                    X=(both*width-together)/(width*width))
                    for label, value in measures.items():
                        key = f"joint_{a}_{SIGNS[sa]}_{b}_{SIGNS[sb]}_t{tenor}_n{width}_{label}"
                        yield key, ref, publish, value


def check(work, bars, alternate):
    source = "joint_1976" if alternate else "joint"
    start = 1976 if alternate else 1970
    entries = defaultdict(dict)
    for a, b, t in product(EQUITY_FX, DRIVERS, (21, 63)):
        if a == b:
            continue
        for key, month, release, val in observations(bars[a], bars[b], a, b, t, start):
            assert month not in entries[key]
            entries[key][month] = release, val
    # Compare only after finishing every fresh calculation in this sample.
    counts = Counter()
    hashes = {}
    for key in entries:
        hashes[key] = sha256(b"series,date,available,value,eligible\n")
    totals = Counter()
    with (work/"inputs"/(source+".csv")).open() as f:
        header = next(f)
        assert header == "series,date,available,value,eligible\n"
        for line in f:
            key, month, date_known, value, quality = line.strip().split(",")
            hashes[key].update(line.encode())
            reference = date.fromisoformat(month)
            release, test = entries[key].pop(reference)
            counts[key] += 1
            totals["dates"] += 1
            totals["release_errors"] += int(release.isoformat() != date_known)
            totals["value_errors"] += int(test != float(value))
            assert quality == "1"
    metadata = list(load(HERE / (source+"_sources.csv")))
    assert len(metadata) == len(hashes) == 672 and not any(entries.values())
    for r in metadata:
        key = r["series"]
        assert int(r["n"]) == counts[key]
        assert r["series_sha256"] == hashes[key].hexdigest()
    return dict(ledger=source, series=len(hashes), **totals)


def run(work, private):
    verify_discovery(work)
    bars = prices(work)
    results = []
    for later in (False, True):
        result = check(work, bars, later)
        print(result, flush=True)
        results.append(result)
    with (private/"joint.csv").open("x", newline="") as f:
        out = csv.DictWriter(f, results[0].keys(), lineterminator="\n")
        out.writeheader()
        out.writerows(results)
    assert all(not (r["value_errors"] or r["release_errors"]) for r in results)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work", type=Path, required=True)
    parser.add_argument("--private", type=Path, required=True)
    args = parser.parse_args()
    assert not args.private.resolve().is_relative_to(HERE.parents[1])
    args.private.mkdir(parents=True, exist_ok=False)
    run(args.work, args.private)
