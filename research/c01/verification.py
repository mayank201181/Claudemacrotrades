"""Audit the single scheduled holdout. Imported only after sealing the output tape."""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
import shutil
import pandas as pd

from clock_audit import verified_dates
from compare import check_stats, choose, command, comparison, recompute
from design import SPLITS, csv, digest, load_json, read, save_json, utc, validate


def twin_audit(root,twin):
    paths = ["raw.json","inputs.json","coverage.csv","cleaning.csv","sources.csv.gz",
             "summary/directions.csv","summary/candidates.csv"]
    for s in SPLITS:
        paths += [f"summary/cells_{s}.csv.gz",f"summary/spa_{s}.csv",
                  *[f"summary/{s}_{suffix}.npy" for suffix in ("weights","A","B","null")]]
    rows = []
    for p in paths:
        a = digest(root / p)
        b = digest(twin / p)
        rows.append(dict(file=p,first=a,second=b,status="PASS" if a==b else "FAIL"))
    return pd.DataFrame(rows)


def audit_clocks(root):
    return pd.concat([verified_dates(root, split) for split in SPLITS], ignore_index=True)


def check_sealed(root,twin,directory):
    receipt = load_json(directory / "manifest.json")
    validate(receipt,directory,True)
    runs = receipt["holdout_runs"]
    assert len(runs)==1 and runs[0]["status"]=="computed"
    assert (root / "holdout.consumed").exists()
    summary = root / "summary"
    pre = root / "preflight"
    out = root / "final_checks"
    out.mkdir(exist_ok=False)
    keys = choose(summary,out,True)
    ids = read(keys).cell
    for name in ("one","two"):
        for split in ("is","validation"):
            stored = read(pre / f"{name}_{split}.csv")
            assert set(ids)<=set(stored.cell)
    assert digest(summary / "cells_holdout.csv.gz")==runs[0]["cells_sha256"]
    print(utc(), "Verifying",len(ids),"unique holdout keys with two replicas",flush=True)
    # This is the only launch of each independent holdout assertion.
    with ThreadPoolExecutor(max_workers=4) as pool:
        one = pool.submit(recompute,root,keys,out,"one","holdout")
        two = pool.submit(recompute,twin,keys,out,"two","holdout")
        stats = pool.submit(check_stats,summary,"holdout",out)
        red = pool.submit(command,"redteam.py","--inputs",root / "inputs","--summary",summary,
                          "--registration",directory,"--out",out)
        clocks = pool.submit(audit_clocks,root)
        twins = pool.submit(twin_audit,root,twin)
        for future in (one,two,stats,red):
            future.result()
        csv(clocks.result(),out / "clock_audit.csv")
        csv(twins.result(),out / "rebuild.csv")
    extra = pd.DataFrame([r for who in ("one","two")
                          for r in comparison(summary,out,who,"holdout",keys)])
    comp = pd.concat([read(pre / "comparison.csv"),extra],ignore_index=True)
    csv(comp,out / "comparison.csv")
    csv(pd.concat([read((out if s=="holdout" else pre) / f"stats_{s}.csv").assign(split=s)
                   for s in SPLITS],ignore_index=True),out / "stat_checks.csv")
    shutil.copyfile(out / "sample.csv",out / "replication_sample.csv")
    files = ["stat_checks.csv","comparison.csv","rebuild.csv","clock_audit.csv",
             "replication_sample.csv","redteam_sparse.csv","redteam_candidates.csv.gz","redteam_checks.csv"]
    for name in files:
        shutil.copyfile(out / name, directory / name)
    receipt["holdout_runs"][0]["verification_finished_utc"]=utc()
    receipt["holdout_runs"][0]["replica_checks"] = ["replica_one.py","replica_two.py"]
    receipt["holdout_runs"][0]["verified_keys"]=int(len(ids))
    save_json(directory / "manifest.json", receipt)
    as_checks(directory)
    print(utc(),"Scheduled independent checks complete",flush=True)


def as_checks(directory):
    receipt = load_json(directory / "manifest.json")
    validate(receipt,directory,True)
    comp = read(directory / "comparison.csv")
    clocks = read(directory / "clock_audit.csv")
    stats = read(directory / "stat_checks.csv")
    red = read(directory / "redteam_checks.csv")
    rebuilt = read(directory / "rebuild.csv")
    ncand = len(read(directory / "redteam_candidates.csv.gz"))
    def passed(df):
        return len(df)>0 and df.status.eq("PASS").all()
    keys = receipt["holdout_runs"][0]["verified_keys"]
    count = len(read(directory / "replication_sample.csv"))
    comp_ok = passed(comp) and len(comp)==108 and count==25 and len(comp.replica.unique())==2
    rows = []
    def emit(name,ok,note):
        rows.append(dict(check=name,status="PASS" if ok else "FAIL",detail=note))
    a,b = receipt["definitions_recorded_utc"],receipt["first_outcome_utc"]
    emit("a. Definition lock",a<b,f"SHA-256 recorded {a}. First outcome file {b}.")
    c,d = receipt["candidates_recorded_utc"],receipt["first_holdout_outcome_utc"]
    emit("b. Candidate lock",b<c<d and len(receipt["holdout_runs"])==1,
         f"{receipt['candidate_count']:,} candidates hashed {c}. First holdout file {d}. One payoff pass.")
    emit("c. Two independent replications",comp_ok,
         f"{count} random keys plus every PASS, ISOLATED and WATCH. {keys:,} unique holdout keys. "
         f"Maximum absolute discrepancy {comp.max_abs.max():.4g}. See comparison.csv.")
    emit("d. No look-ahead",passed(clocks) and clocks.date.nunique()==25,
         f"{len(clocks)} distinct cut dates across three splits. Truncated inputs, event clocks, next opens, "
         f"stops and expiries verified on {clocks.active.sum()} active occurrences. See clock_audit.csv.")
    emit("e. Seeded simulation and inference",passed(stats) and len(stats)==27 and
         passed(comp[comp.metric.isin(["pct_a","pct_b"])]) and passed(rebuilt),
         "1,000 draws per test. Both placebos independently sampled. Common stationary weights, RW, "
         "BH, SPA and deflated scores checked independently. See stat_checks.csv and rebuild.csv.")
    emit("f. Two raw rebuilds",passed(rebuilt) and len(rebuilt)==25,
         "Independent raw replays and development evaluations. Identical panels and cell files. "
         "Within one holdout launch both builds aggregate a single immutable payoff tape. See rebuild.csv.")
    emit("g. Adversarial tests",passed(red) and ncand==receipt["candidate_count"],
         f"{len(red)} tests. {ncand:,} candidate challenges. See redteam_notes.md and redteam_checks.csv.")
    result = pd.DataFrame(rows)
    csv(result,directory / "checks.csv")
    print(result[["check","status"]].to_string(index=False),flush=True)
    return result
