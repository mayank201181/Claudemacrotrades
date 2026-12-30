"""Rebuild C28 after collecting the public inputs and freezing the code."""
from __future__ import annotations
import os
for k in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[k] = "1"

import argparse
from concurrent.futures import ProcessPoolExecutor
from functools import partial
import json
import multiprocessing
from pathlib import Path
from time import monotonic

import numpy as np
import pandas as pd

from book import Book, export, finish, json_dump
from current import snapshot
from checks import inputs
from diagnostics import diagnostic_one
from events import calm, levels
from figures import FIGURES
from grid import build_peers, primary, vol_names
from inference import compile_engine
from inputs import (ADDED, CL, CLASSES, FX, FOCUS, OUT, PANEL, RATES, WORK,
                    forward, history, study_window)
from law import HORIZONS
from panel import pooled
from publication import fx_lock, prepare, stack_csv

GROUPS = {"FX": FX} | ADDED | {"commodity": ADDED["commodity"] + ["XAGUSD"]}
EVENTS = ["level_dates", "levels", "calm_dates", "calm"]
_DATA = {}


def analyse(s, *, group):
    start = monotonic()
    x = _DATA[s]
    audit = diagnostic_one(s, x, hourly=(s in FX or s in ("XAUUSD", "XAGUSD")))
    if s not in GROUPS.get(group, []):
        return s, audit, None
    book = Book(s, x)
    for h in HORIZONS:
        for mode in (("hl", "close") if s in RATES else ("hl",)):
            fw = study_window(s, forward(x, h, mode))
            if mode == "hl" and s in RATES and not fw.valid.any():
                continue
            donors = np.load(WORK / f"peers_{group}_{mode}_{h}.npy", mmap_mode="r")
            for vol in vol_names(s, x):
                primary(book, x, fw, h, vol, donors, mode)
    if s in FIGURES:
        records, summary, calm_dates, calm_stats = [], [], [], []
        levels(book, x, study_window(s, forward(x, 10)), records, summary)
        calm(book, x, study_window(s, forward(x, 21)), calm_dates, calm_stats)
        for label, rows in zip(EVENTS, (records, summary, calm_dates, calm_stats)):
            pd.DataFrame(rows).to_pickle(WORK / f"diag/{s}_{label}.pkl")
    latest = snapshot(s, x)
    book.save()
    print(f"{group} {s} {len(book.rows):,} cells in {monotonic()-start:.1f}s", flush=True)
    return s, audit, latest


def stage(name, processes):
    global _DATA
    instruments = CLASSES[name]
    inputs(instruments)
    _DATA = {s: history(s) for s in instruments}
    if name in GROUPS:
        build_peers(_DATA, name)
        if name == "rates":
            build_peers(_DATA, name, "close")
    tasks = partial(analyse, group=name)
    if processes > 1:
        with ProcessPoolExecutor(max_workers=processes, mp_context=multiprocessing.get_context("fork")) as executor:
            results = list(executor.map(tasks, instruments))
    else:
        results = list(map(tasks, instruments))
    root = WORK / "families" / name
    root.mkdir(parents=True, exist_ok=True)
    export([z for _, z, _ in results], "coverage.csv", where=root)
    if name in GROUPS:
        data = finish(GROUPS[name], where=root)
        prepare(data, GROUPS[name], out=root)
        current = {s: z for s, _, z in results if z is not None}
        json_dump(root/"today.json", current)
        print(name, len(data), data.grade.value_counts().to_dict(), flush=True)
        if name == "FX":
            export(pooled(_DATA, only_fx=True), "panel.csv", where=root)
            json_dump(WORK / "fx_lock.json", fx_lock(None))


def append_diagnostics():
    root = WORK / "diag"
    for label, filename, markets in (("dates", "dates.csv.gz", PANEL),
                                     *(("paths", f"paths_{key}.csv.gz", markets)
                                       for key, markets in CLASSES.items()),
                                     ("monitoring", "monitoring.csv.gz", PANEL),
                                     *[(name, name+".csv", list(FIGURES)) for name in EVENTS]):
        frames = [pd.read_pickle(root / f"{s}_{label}.pkl") for s in markets]
        export(pd.concat([f for f in frames if not f.empty], ignore_index=True), filename)


def combine():
    pin = json.loads((WORK / "fx_lock.json").read_text())
    fx_lock(pin)
    parts = [WORK / "families" / name for name in GROUPS]
    for name in ("tests.csv", "thin.csv", "map.csv", "model_fit.csv", "one_month.csv"):
        stack_csv(parts, name)
    stack_csv(parts + [WORK/"families/volatility"], "coverage.csv")
    # FX first, including a byte-preserved copy of the class hash.
    result = {p.name: json.loads((p/"today.json").read_text()) for p in parts}
    json_dump(OUT/"today.json", dict(
        as_of_sgt="2026-12-27", fx_last_session="2026-12-24",
        note=("Historical frequencies on completed windows, conditional on low/high volatility "
              "one axis at a time. Rates use 60-day yield SD, other assets 21-day SD. "
              "Option indices are reference scales. No executable price or margin is observed."),
        markets={s: entry for entries in result.values() for s, entry in entries.items()}))
    append_diagnostics()
    aggregate = pooled({s: history(s) for s in PANEL})
    export(aggregate, "panel.csv")
    fx = pd.read_csv(parts[0]/"panel.csv", dtype=str, na_filter=False)
    total = pd.read_csv(OUT/"panel.csv", dtype=str, na_filter=False)
    check = total[total.group.isin(fx.group.unique()) & total["mode"].eq("hl")].reset_index(drop=True)
    pd.testing.assert_frame_equal(fx, check)
    fx_lock(pin)
    json_dump(OUT/"currency_lock.json", pin)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("stage", choices=["fx", "extension", "combine", "all", *ADDED, "volatility"])
    parser.add_argument("--jobs", type=int, default=3)
    args = parser.parse_args()
    compile_engine()
    if args.stage in ("fx", "all"):
        stage("FX", args.jobs)
    if args.stage != "fx":
        pin = json.loads((WORK / "fx_lock.json").read_text())
        fx_lock(pin)
        for name in [*ADDED, "volatility"]:
            if args.stage in ("extension", "all", name):
                stage(name, args.jobs)
                fx_lock(pin)
        if args.stage in ("all", "extension", "combine"):
            combine()


if __name__ == "__main__":
    main()
