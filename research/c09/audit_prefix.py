"""Rebuild B release ledgers at each public information date.

Only discovery predictors enter. Inputs are the original staged monthly files.
C08's inherited assessments are fixed inputs and have their own source review.
"""
from __future__ import annotations

import argparse
from collections import Counter
import gc
import json
import multiprocessing as mp
from pathlib import Path

import numpy as np
import pandas as pd

from folds import supplemental
from replay_full import HERE, digest, timestamp
from signals import (COLUMNS, CUT, DISCOVERY, US, calculate, clocks, leads,
                     open_long, regular, source_inventory)

# Workers share read-only starting histories on Linux.
TAPES = {}
HISTORY = {}
INHERITED = set()


def inputs():
    sealed = json.loads((HERE/"grid_receipt.json").read_text())["sha256"]
    for name in ("signals.py", "folds.py", "discovery_clocks.csv.gz", "common_clocks.csv.gz",
                 "common_signals.csv", "signals.csv"):
        assert digest(HERE/name) == sealed[name]
    original = set(leads())
    for signal in list(clocks().values()) + list(supplemental().values()):
        key = signal.id, signal.start.year
        assert key not in TAPES and signal.iso in (US, *DISCOVERY)
        TAPES[key] = signal
        if signal.base and signal.name in original:
            INHERITED.add(key)
    assert len(TAPES) == 5938 and sum(len(s.clock) for s in TAPES.values()) == 2_359_811
    for name, (_, origin, data) in source_inventory().items():
        if data is not None:
            HISTORY[origin, name] = data
    for source in ("joint", "joint_1976"):
        for name, data in open_long(source).groupby("series", sort=False):
            HISTORY[source, name] = data


def history_for(signal):
    origin = signal.origin
    if origin == "joint" and signal.start.year == 1976:
        origin = "joint_1976"
    return HISTORY[origin, signal.name]


def prefixes(history, boundary):
    """All distinct issue days, including those on which no valid sign was emitted.

    Slice the already-regular monthly grid only where time order permits.
    Reconstruct the full grid for a late release or an unclosed reference month.
    """
    table = regular(history, boundary)
    if table.empty:
        return
    ix = np.flatnonzero(table.available.notna())
    ordering = table.available.iloc[ix].to_numpy()
    monotone = (ordering[1:] >= ordering[:-1]).all()
    if monotone:
        assert table.index.is_monotonic_increasing
    for day in np.unique(ordering):
        d = pd.Timestamp(day)
        if monotone:
            last = ix[np.searchsorted(ordering, day, side="right")-1]
            if table.index[last] + pd.offsets.MonthEnd() <= d:
                yield d, table.iloc[:last+1], False
                continue
        yield d, regular(history, boundary, d), True


def fields(frame):
    assert list(frame) == COLUMNS
    return tuple(frame[k].to_numpy(dtype="datetime64[D]" if k in COLUMNS[:2] else "i1")
                 for k in COLUMNS)


def examine(key):
    signal = TAPES[key]
    base = dict(signal=signal.id, series=signal.name, start=signal.start.year, source=signal.origin,
                transform=signal.transform, rule=signal.rule, assessments=len(signal.clock))
    result = Counter(issues=0, with_assessment=0, prior_and_new=0, reordered=0,
                     changed_prefixes=0, missing_dates=0)
    flag = ""
    if key in INHERITED:
        return dict(**base, inherited=1, **result, first_difference=flag)
    expected = fields(signal.clock)
    dates = expected[1]
    assert np.all(dates[1:] > dates[:-1])
    for d, data, rebuilt in prefixes(history_for(signal), signal.start):
        assert d <= CUT
        result["issues"] += 1
        result["reordered"] += int(rebuilt)
        n = np.searchsorted(dates, np.datetime64(d.date()), side="right")
        if n and dates[n-1] == np.datetime64(d.date()):
            result["with_assessment"] += 1
        actual = fields(calculate(data, signal.transform, signal.rule, end=d))
        result["prior_and_new"] += int(n)
        if not all(np.array_equal(got, want[:n]) for got, want in zip(actual, expected, strict=True)):
            result["changed_prefixes"] += 1
            flag = flag or str(d.date())
    result["missing_dates"] = len(dates) - result["with_assessment"]
    return dict(**base, inherited=0, **result, first_difference=flag)


def run(private, threads, selected):
    assert threads > 0 and not private.resolve().is_relative_to(HERE.parents[1])
    private.mkdir(parents=True, exist_ok=False)
    proof = {"start": timestamp(), "code": digest(Path(__file__)), "sample": bool(selected)}
    inputs()
    ids = [k for k in TAPES if not selected or k[0] in selected]
    assert ids and set(selected) <= {k[0] for k in ids}
    ids.sort(key=lambda k: (-len(TAPES[k].clock), k))
    proof.update(clocks=len(ids), inherited=len(set(ids) & INHERITED))
    print(proof, flush=True)
    gc.collect()
    summary = Counter()
    records = []
    with (private/"progress.jsonl").open("x") as out, mp.get_context("fork").Pool(threads) as pool:
        for item in pool.imap_unordered(examine, ids):
            out.write(json.dumps(item)+"\n")
            out.flush()
            records.append(item)
            summary.update({k: item[k] for k in ("issues", "with_assessment", "prior_and_new",
                                                 "reordered", "changed_prefixes", "missing_dates")})
            if len(records) % 100 == 0 or item["changed_prefixes"] or item["missing_dates"]:
                print(timestamp(), len(records), dict(summary), flush=True)
    entries = pd.DataFrame.from_records(records).sort_values(["signal", "start"])
    entries.to_csv(private/"clocks.csv", index=False)
    counts = ["assessments", *summary]
    groups = (entries.assign(clocks=1).groupby(["inherited", "source", "start", "rule"])
              [["clocks", *counts]].sum().reset_index())
    groups.to_csv(private/"prefix_check.csv", index=False)
    proof.update(end=timestamp(), totals=dict(summary), clocks_sha256=digest(private/"clocks.csv"),
                 summary_sha256=digest(private/"prefix_check.csv"))
    (private/"receipt.json").write_text(json.dumps(proof, indent=2)+"\n")
    print(proof, flush=True)
    if summary["changed_prefixes"] or summary["missing_dates"]:
        raise ValueError("Review every changed publication prefix")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run without Python optimization flags")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--private", type=Path, required=True)
    parser.add_argument("--threads", default=1, type=int)
    parser.add_argument("--signals", type=int, nargs="*", default=[])
    args = parser.parse_args()
    run(args.private, args.threads, args.signals)
