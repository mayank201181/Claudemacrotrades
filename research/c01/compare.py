"""Invoke separately written verifiers and compare exact missingness and full precision."""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import subprocess
import sys

import numpy as np
import pandas as pd

from design import HERE, KEY, MEASURES, csv, digest, load_json, read, rng, utc, validate


def sample_keys(summary):
    frame = read(summary / "cells_is.csv.gz")
    eligible = frame.loc[(frame.n>0) & frame.regime.ne("all"), "cell"].sort_values()
    sample = rng("sample").choice(eligible.to_numpy(), size=25, replace=False)
    keys = frame.set_index("cell").loc[sample].reset_index()[KEY]
    assert len(keys)==25 and keys.cell.is_unique
    return keys


def choose(summary, out, with_labels):
    random = sample_keys(summary)
    out.mkdir(exist_ok=True,parents=True)
    csv(random, out / "sample.csv")
    if with_labels:
        labels = read(summary / "labels.csv")
        selected = labels.loc[labels.label.isin(["PASS","ISOLATED","WATCH"]),KEY]
    else:
        selected = read(summary / "candidates.csv")[KEY]
    frame = pd.concat([random,selected]).drop_duplicates("cell")
    dest = out / "keys.csv"
    csv(frame, dest)
    return dest


def command(script, *args):
    subprocess.run([sys.executable, str(HERE / script), *map(str,args)],check=True)


def recompute(build, keys, out, who, split):
    result = out / f"{who}_{split}.csv"
    print(utc(), "start",who,split,flush=True)
    command(f"replica_{who}.py","--inputs",build / "inputs","--keys",keys,
            "--split",split,"--out",result)
    print(utc(),"done",who,split,flush=True)


def comparison(summary, out, who, split, keys):
    other = read(out / f"{who}_{split}.csv").set_index("cell")
    main = read(summary / f"cells_{split}.csv.gz").set_index("cell")
    wanted = read(keys).cell
    assert other.index.is_unique and main.index.is_unique
    assert set(wanted)==set(other.index)
    columns = MEASURES + (["pct_a","pct_b"] if who=="two" else [])
    actual, expected = other.loc[wanted, columns], main.loc[wanted, columns]
    equal = np.isclose(actual, expected, atol=1.e-9, rtol=0, equal_nan=True)
    diff = np.abs(actual.to_numpy()-expected.to_numpy())
    failures = np.argwhere(~equal)
    if len(failures):
        csv(pd.DataFrame([dict(cell=actual.index[i], field=columns[j],
                               study=expected.iat[i,j], replica=actual.iat[i,j])
                          for i,j in failures]), out / f"mismatch_{who}_{split}.csv")
    rows = []
    for j,col in enumerate(columns):
        nbad = int((~equal[:,j]).sum())
        rows.append(dict(replica=who, split=split, metric=col, rows=len(wanted),
                         finite=int(np.isfinite(diff[:,j]).sum()), exceptions=nbad,
                         max_abs=float(np.nanmax(diff[:,j],initial=0)),
                         status="PASS" if nbad==0 else "FAIL"))
    return rows


def check_stats(summary, split, out):
    command("stat_audit.py","--summary",summary,"--split",split,"--out",out / f"stats_{split}.csv")


def preflight(root, twin, directory=HERE, reuse_one=False):
    receipt = load_json(directory / "manifest.json")
    validate(receipt,directory,True)
    if receipt["holdout_runs"]:
        raise RuntimeError("Preflight is pre-holdout only")
    assert digest(root / "inputs.json")==digest(twin / "inputs.json")==receipt["inputs_index_sha256"]
    summary = root / "summary"
    out = root / "preflight"
    queries = choose(summary,out,False)
    options = {"one":directory / "grid.csv","two":queries}
    futures = []
    with ThreadPoolExecutor(max_workers=3) as pool:
        for split in ("is","validation"):
            futures.append(pool.submit(recompute,twin,queries,out,"two",split))
            if not reuse_one:
                futures.append(pool.submit(recompute,root,options["one"],out,"one",split))
            futures.append(pool.submit(check_stats,summary,split,out))
        futures.append(pool.submit(command,"redteam.py","--inputs",root / "inputs","--summary",summary,
                                   "--out",out,"--development","--registration",directory))
        for future in futures:
            future.result()
    report = pd.DataFrame([row for split in ("is","validation") for who,keys in options.items()
                           for row in comparison(summary,out,who,split,keys)])
    csv(report,out / "comparison.csv")
    print(report.groupby(["replica","split"]).agg({"rows":"max","exceptions":"sum","max_abs":"max"}))
    assert report.status.eq("PASS").all()


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--root",type=Path,required=True)
    p.add_argument("--twin",type=Path,required=True)
    p.add_argument("--directory",type=Path,default=HERE)
    p.add_argument("--reuse-one",action="store_true")
    preflight(**vars(p.parse_args()))
