"""State machine for development, registration of candidates and one locked evaluation."""
from __future__ import annotations

import argparse
import fcntl
from datetime import datetime, timezone
import os
from pathlib import Path
import shutil
import subprocess
import sys

for library in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[library] = "1"

import numpy as np
import pandas as pd

from design import (HERE, KEY, SPLITS, csv, digest, load_json, read, save_json,
                    tree, utc, validate)
from experiment import evaluate

STATS = ["n","members","atr_mean","delta_atr","ev_gross","ev_net","pct_a","pct_b",
         "p_raw","rw_p","q","dsr_z","dsr_prob"]
PUBLIC_DATA = ["coverage.csv","cleaning.csv","sources.csv.gz"]


def frozen(root, directory, candidates=False):
    receipt = load_json(directory / "manifest.json")
    validate(receipt, directory, require_candidates=candidates)
    for name in ["inventory.csv"]:
        assert digest(root / "inputs" / name) == digest(directory / name)
    if tree(root / "inputs") != load_json(root / "inputs.json"):
        raise RuntimeError("Normalized inputs have changed")
    if candidates and digest(root / "inputs.json") != receipt["inputs_index_sha256"]:
        raise RuntimeError("New data after candidate freeze")
    return receipt


def first_mtime(paths):
    return datetime.fromtimestamp(min(f.stat().st_mtime_ns for f in paths)/1e9,
                                  timezone.utc).isoformat(timespec="microseconds")


def develop(root, directory, workers):
    receipt = frozen(root,directory)
    if receipt.get("candidate_lock") or receipt["holdout_runs"]:
        raise RuntimeError("Use a separate empty audit tree for new research")
    out = root / "summary"
    out.mkdir(exist_ok=False)
    for split in ("is","validation"):
        evaluate(root, out, split, directory, workers)
        if split == "is":
            first = first_mtime((out / "is_parts").glob("*.npz"))
            with (directory / "grid.csv").open("rb") as mutex:
                fcntl.flock(mutex, fcntl.LOCK_EX)
                receipt = load_json(directory / "manifest.json")
                receipt["first_outcome_utc"] = min(receipt.get("first_outcome_utc", first), first)
                assert first > receipt["definitions_recorded_utc"]
                save_json(directory / "manifest.json", receipt)
    print("Development only. Holdout still closed.",flush=True)


def gates(frame):
    above = (frame.pct_a > 50) & (frame.pct_b > 50) & (frame.ev_net > 0)
    local = ((frame.pct_a > 95) & (frame.pct_b > 95) & (frame.ev_net > 0)
             & (frame.delta_atr > 0) & (frame.n >= 30))
    breadth = ~frame.asset.str.startswith("@") | (frame.members >= 2)
    strong = local & (frame.rw_p < .10) & (frame.q < .10) & (frame.dsr_z > 0) & breadth
    return above, local, strong


def concat_splits(datasets, use=STATS):
    first = next(iter(datasets.values()))
    pieces = [first[KEY]]
    for split,d in datasets.items():
        assert first.cell.equals(d.cell)
        pieces.append(d[use].add_prefix(split + "_"))
    return pd.concat(pieces, axis=1)


def candidate_frame(inside, validation):
    combined = concat_splits({"is":inside,"validation":validation})
    keep = (inside.regime != "all") & (inside.ev_net > 0) & (validation.ev_net > 0)
    median, _, strong = gates(validation)
    combined["validation_tier"] = np.select([strong, median],["PASS","WATCH"],default="positive_EV")
    return combined.loc[keep].reset_index(drop=True)


def pair_check(root, twin, directory):
    lock = frozen(root, directory)
    frozen(twin, directory)
    if root.resolve()==twin.resolve():
        raise ValueError("Require a second clean reconstruction")
    for name in ["raw.json","inputs.json",*PUBLIC_DATA]:
        if digest(root / name) != digest(twin / name):
            raise ValueError(f"Rebuild mismatch: {name}")
    files = ["directions.csv"]
    for split in ("is","validation"):
        files.extend([f"cells_{split}.csv.gz", f"spa_{split}.csv",
                      f"{split}_weights.npy",f"{split}_null.npy",f"{split}_A.npy",f"{split}_B.npy"])
    receipts = {}
    for f in files:
        sha = digest(root / "summary" / f)
        if sha != digest(twin / "summary" / f):
            raise ValueError(f"Non-deterministic rebuild: {f}")
        receipts[f] = sha
    return lock, receipts


def seal(root, twin, directory):
    receipt, checks = pair_check(root, twin, directory)
    if receipt.get("candidate_lock") or receipt["holdout_runs"]:
        raise ValueError("Candidate receipt already exists")
    s = root / "summary"
    survivors = candidate_frame(read(s / "cells_is.csv.gz"),read(s / "cells_validation.csv.gz"))
    for name in PUBLIC_DATA:
        shutil.copyfile(root / name, directory / name)
    for name in checks:
        if not name.endswith(".npy"):
            shutil.copyfile(s / name, directory / name)
    for dest in [directory, s, twin / "summary"]:
        csv(survivors, dest / "candidates.csv")
    firsts = [first_mtime((build / "summary" / "is_parts").glob("*.npz")) for build in (root,twin)]
    receipt.update(first_outcome_utc=min(firsts), first_outcome_by_build_utc=firsts,
                   inputs_index_sha256=digest(root / "inputs.json"),
                   raw_index_sha256=digest(root / "raw.json"), development_rebuild=checks,
                   candidate_count=len(survivors), candidates_sha256=digest(directory / "candidates.csv"),
                   candidate_lock={f:digest(directory / f) for f in ("candidates.csv","directions.csv")},
                   candidates_recorded_utc=utc())
    save_json(directory / "manifest.json",receipt)
    print(f"{len(survivors)} candidates locked. Holdout remains closed.",flush=True)


def labels(datasets, candidates):
    inside, valid, holdout = (datasets[s] for s in SPLITS)
    candidate = holdout.cell.isin(candidates.cell)
    assert set(candidates.cell)==set(candidate_frame(inside, valid).cell)
    median, _, strong = gates(holdout)
    controls = holdout.regime.eq("all")
    win = candidate & strong
    watch = candidate & median & ~win
    parent = "@" + holdout.asset_class + "|" + holdout.cell.str.split("|",n=1,regex=False).str[1]
    isolated = win & ~holdout.asset.str.startswith("@") & ~parent.isin(holdout.cell[win])
    group = [holdout[c] for c in ["asset","variant","h","regime"]]
    support = pd.DataFrame({k:v.n.gt(0) for k,v in datasets.items()})
    all_splits = support.groupby(group).transform("any").all(axis=1)
    local = pd.DataFrame({k:gates(d)[1] for k,d in datasets.items()})
    total = local.sum(axis=1).groupby(group).transform("sum")
    one = local.any(axis=1) & (total==1) & all_splits
    output = holdout[KEY].copy()
    output["candidate"] = candidate
    output["measured_splits"] = support.sum(axis=1)
    output["label"] = np.select([controls,isolated,win,watch,one],
                                ["BASELINE","ISOLATED","PASS","WATCH","REGIME-ONLY"],
                                default="NO EDGE")
    output["only_split"] = local.idxmax(axis=1).where(output.label.eq("REGIME-ONLY"),"")
    return output


def launch(root,twin,directory,workers):
    receipt = frozen(root,directory,True)
    frozen(twin,directory,True)
    if receipt["holdout_runs"]:
        raise RuntimeError("The locked run has already been consumed")
    for build in [root,twin]:
        for file,sha in {**receipt["candidate_lock"],**receipt["development_rebuild"]}.items():
            if digest(build / "summary" / file)!=sha:
                raise ValueError(f"Modified pre-holdout artifact: {file}")
    successful = read(root / "preflight/comparison.csv")
    assert len(successful) == 72 and successful.status.eq("PASS").all()
    assert read(root / "preflight/redteam_checks.csv").status.eq("PASS").all()
    for split in ("is","validation"):
        assert read(root / f"preflight/stats_{split}.csv").status.eq("PASS").all()
    opened = utc()
    assert receipt["candidates_recorded_utc"] < opened
    with (root / "holdout.open").open("x") as permit:
        permit.write(opened)
    receipt["holdout_runs"].append(dict(started_utc=opened, reason="single registered evaluation",
                                        status="started"))
    save_json(directory / "manifest.json",receipt)
    summary = root / "summary"
    test = evaluate(root, summary, "holdout", directory, workers, twin=twin)
    receipt["first_holdout_outcome_utc"] = first_mtime((summary / "holdout_parts").glob("*.npz"))
    assert receipt["first_holdout_outcome_utc"] > opened
    chosen = read(summary / "candidates.csv")
    pieces = {k:read(summary / ("cells_" + k + ".csv.gz")) for k in ("is","validation")}
    pieces["holdout"] = test
    final = labels(pieces, chosen)
    csv(final, summary / "labels.csv")
    receipt["holdout_runs"][0].update(finished_utc=utc(),status="computed",
        cells_sha256=digest(summary / "cells_holdout.csv.gz"), labels_sha256=digest(summary / "labels.csv"))
    save_json(directory / "manifest.json",receipt)
    print(final.label.value_counts().to_string(),flush=True)
    # These audits use the one sealed holdout. No parameter feedback or replay.
    from verification import check_sealed
    check_sealed(root,twin,directory)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("stage", choices=["develop","seal","launch"])
    p.add_argument("--root", required=True, type=Path)
    p.add_argument("--twin", type=Path)
    p.add_argument("--directory", type=Path, default=HERE)
    p.add_argument("--workers", type=int, default=3)
    a = p.parse_args()
    if a.stage=="develop":
        develop(a.root,a.directory,a.workers)
    elif a.twin is None:
        p.error("supply both rebuilds")
    elif a.stage=="seal":
        seal(a.root,a.twin,a.directory)
    else:
        launch(a.root,a.twin,a.directory,a.workers)


if __name__=="__main__":
    main()
