"""One pass per split. The final pass combines saved development tests and new holdout tests.

No self-tuning, no database, no implicit queries or external network calls.
"""
from __future__ import annotations

import csv
from collections import defaultdict
from itertools import chain
from math import isfinite
import numpy as np

from c03io import read, require, write
from design import (COUNTRY, CUTOFF, EVENTS, FIELDS, PANELS, REGIMES, START, WINDOWS,
                    assets, cell, cells, scale)
from state import EMPTY, States, sec, tape, utc
from statistics_c03 import NAN, bh, drift, estimate, label, mean_or_nan
from windows import BOUND, Events, Window

# These columns belong only to the distinct drift hypotheses.
DRIFT_KEYS = ("n", "aligned_mean", "extend_share", "t_hac", "p", "q", "matched_n",
              "matched_share", "matched_mean", "placebo_mean", "placebo_q05", "placebo_q95", "placebo_p")
DRIFT_COLS = ([s+"_"+k for s in ("is", "oos") for k in DRIFT_KEYS] +
              ["holdout_same_sign", "beats_placebo", "drift_n", "aligned_mean", "extend_share", "direction"])


def read_prices(cache, final):
    limit = sec(CUTOFF) + 1 if final else BOUND
    with (cache / "rates.csv").open(encoding="utf-8-sig", newline="") as a, \
         (cache / "markets.csv").open(encoding="utf-8-sig", newline="") as b:
        book = tape(chain(csv.DictReader(a), csv.DictReader(b)), end=limit)
    require(all(len(p.clock) and p.clock.max() < limit for p in book.values()), "Price after gate")
    return book


def by_event(rows, final):
    by = defaultdict(list)
    stop = sec(CUTOFF) + 1 if final else BOUND
    for r in rows:
        if sec(START) <= sec(r["release_utc"]) < stop:
            by[r["event"]].append(r)
    return by


def dev_tests(path):
    out = {}
    for row in read(path):
        key = row["event"], row["asset"], row["regime"]
        require(key not in out, "Duplicate development hypothesis")
        out[key] = {k: float(row[k]) if row[k] else NAN for k in DRIFT_KEYS}
        out[key]["n"] = int(out[key]["n"])
        out[key]["matched_n"] = int(out[key]["matched_n"])
    return out


def cell_rows(event, asset, series, prices, states, split, prior, tenor):
    w = Window(prices, asset, series.t)
    active = series.drift_mask(w, split)
    random, counts = w.controls(event, active, states, series.policy, series.risk, split)
    combined = active if split == "is" else (active | series.drift_mask(w, "is"))
    for panel in PANELS:
        for stratum in REGIMES:
            group = series.strata[stratum]
            if panel == "pre_only":
                group = group & series.strict
            for horizon in WINDOWS:
                fields = cell(event, asset, horizon, panel, stratum)
                row = dict(zip(FIELDS, fields, strict=True))
                row["tenor"] = tenor
                mask = group
                if horizon == "DRIFT_1_5":
                    # Purge development events whose D5 session reaches 2022.
                    mask = group & ((series.t >= BOUND) | (w.ends["D5"] < BOUND))
                stats = estimate(series.days, series.raw, series.z[panel], w.moves[horizon], mask,
                                 series.strict, scale(event)[1])
                row.update(stats)
                row["label"] = "DESCRIPTIVE"
                if horizon == "DRIFT_1_5":
                    ix = event, asset, row["regime"]
                    dev = prior[ix] if split == "oos" else None
                    fixed = dev["aligned_mean"] if dev is not None else None
                    test = drift(series.days, w.aligned, active & group, random, counts, direction=fixed)
                    row["test"] = test
                    aligned = w.aligned[combined & group]
                    row.update(drift_n=len(aligned), aligned_mean=mean_or_nan(aligned),
                               extend_share=mean_or_nan(aligned > 0))
                yield row


def apply_tests(scores, prior, split, family):
    tests = [r for r in scores if r["window"] == "DRIFT_1_5"]
    require(len(tests) == family, "Incorrect multiple-test family")
    qvalues = bh([r["test"]["p"] for r in tests])
    dev_export = []
    for r, q in zip(tests, qvalues, strict=True):
        test = r.pop("test")
        test["q"] = float(q)
        ix = r["event"], r["asset"], r["regime"]
        if split == "is":
            dev = test
            dev_export.append(dict(event=ix[0], asset=ix[1], regime=ix[2], **test))
            r["label"] = "PENDING"
        else:
            dev = prior[ix]
            r.update({"oos_"+k: v for k, v in test.items()})
            r["label"], r["holdout_same_sign"], r["beats_placebo"] = label(dev, test)
            require(r["drift_n"] == dev["n"] + test["n"], "Boundary mismatch " + str(ix))
        r.update({"is_"+k: v for k, v in dev.items()})
        r["direction"] = ("extend" if dev["aligned_mean"] > 0 else "fade") \
            if isfinite(dev["p"]) and dev["aligned_mean"] != 0 else ""
    return dev_export


def changes(scores):
    groups = defaultdict(dict)
    for row in scores:
        ix = row["event"], row["asset"], row["window"], row["panel"]
        groups[ix][row["stratum"]] = row
    for group in groups.values():
        for c in ("slope_1sd", "slope_step"):
            group["all"]["delta_3y_"+c] = group["last_3y"][c] - group["prior_3y"][c]


def score(cache, inputs, work, final, registry):
    """No call to this function with final=True until the input and code seal is committed."""
    split = "oos" if final else "is"
    book = read_prices(cache, final)
    states = States(book)
    universe = by_event(read(inputs / "events.csv"), final)
    md = {r["asset"]: r for r in read(inputs / "series.csv")}
    prior = dev_tests(work / "development_drift.csv") if final else {}
    rows = []
    for event in EVENTS:
        series = Events(universe[event], states)
        for asset in assets(event):
            tenor = md[asset]["tenor"]
            rows.extend(cell_rows(event, asset, series, book.get(asset, EMPTY),
                                  states, split, prior, tenor))
    require(len(rows) == registry["candidates"], "Row count")
    require(all(tuple(r[k] for k in FIELDS) == c for r, c in zip(rows, cells(), strict=True)), "Grid mismatch")
    export = apply_tests(rows, prior, split, registry["drift_family"])
    changes(rows)
    if not final:
        write(work / "development_drift.csv", export)
    columns = [k for k in rows[0] if not k.startswith("delta_") and k != "label"]
    columns += ["delta_3y_slope_1sd", "delta_3y_slope_step", *DRIFT_COLS, "label"]
    path = work / ("reaction_table.csv" if final else "development.csv")
    write(path, rows, columns)
    return path
