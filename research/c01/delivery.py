"""Check the release using only existing summaries. No payoff or sampling functions are invoked."""
from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import json
import platform
import re
import subprocess
from pathlib import Path

import numpy as np
import pandas as pd

from design import HERE, BUCKETS, KEY, SPLITS, digest, load_json, read, save_json, validate


def documents():
    for md in HERE.glob("*.md"):
        for link in re.findall(r"\]\(([^ )]+)\)", md.read_text()):
            if not link.startswith(("http:", "https:", "#")):
                assert (HERE / link.split("#")[0]).is_file(), (md.name, link)
    files = {}
    for f in sorted(HERE.iterdir()):
        if not f.is_file() or f.name=="manifest.json" or f.suffix not in (".md",".csv",".gz",".py",".txt"):
            continue
        record = {"sha256":digest(f), "bytes":f.stat().st_size}
        if f.name.endswith((".csv",".csv.gz")):
            with (gzip.open(f, "rt", newline="") if f.suffix==".gz" else f.open(newline="")) as stream:
                record["rows"] = sum(1 for _ in csv.reader(stream))-1
        files[f.name] = record
    return files


def timeline(m):
    validate(m,HERE,True)
    run, = m["holdout_runs"]
    assert run["status"]=="computed"
    stamps = [m["definitions_recorded_utc"],m["first_outcome_utc"],m["candidates_recorded_utc"],
              run["started_utc"],m["first_holdout_outcome_utc"],run["finished_utc"],run["verification_finished_utc"]]
    assert all(pd.Timestamp(a)<pd.Timestamp(b) for a,b in zip(stamps,stamps[1:]))
    assert min(m["first_outcome_by_build_utc"])==m["first_outcome_utc"]
    assert max(m["first_outcome_by_build_utc"])<m["candidates_recorded_utc"]
    for name,sha in m["development_rebuild"].items():
        if not name.endswith(".npy"):
            assert digest(HERE/name)==sha, name
    assert digest(HERE/"candidates.csv")==m["candidates_sha256"]
    assert digest(HERE/"definitions.md")==m["definitions_sha256"]
    rebuilt = read(HERE/"rebuild.csv").set_index("file")
    assert rebuilt["first"].equals(rebuilt["second"])
    assert rebuilt.at["summary/cells_holdout.csv.gz","first"]==run["cells_sha256"]
    for name in ("raw","inputs"):
        assert rebuilt.at[name+".json","first"]==m[name+"_index_sha256"]
    assert hashlib.sha256(gzip.decompress((HERE/"labels.csv.gz").read_bytes())).hexdigest()==run["labels_sha256"]


def public_tables(m):
    table=lambda f: read(HERE/f)
    grid=table("grid.csv")
    labels=table("labels.csv.gz")
    selected=table("candidates.csv")
    hold=table("cells_holdout.csv.gz")
    inv=table("inventory.csv")
    assert grid.cell.is_unique and len(grid)==m["total_cells"] and len(grid)*len(SPLITS)==m["split_measurements"]
    assert grid.regime.eq("all").sum()==m["unconditional_controls"]
    assert grid.asset.str.startswith("@").sum()==m["pooled_cells"]
    assert labels[KEY].equals(grid) and labels.label.eq("BASELINE").equals(grid.regime.eq("all"))
    assert selected[KEY].equals(grid[labels.candidate].reset_index(drop=True))
    assert selected[KEY].equals(hold[KEY]) and len(selected)==m["candidate_count"]
    assert hold.label.equals(labels.label[labels.candidate].reset_index(drop=True))
    red=table("redteam_candidates.csv.gz")
    assert set(red.cell)==set(hold.cell) and red.gate_match.all()
    counts=table("label_counts.csv").iloc[0]
    grades=labels.loc[labels.regime.ne("all"),"label"].value_counts()
    grades={k:int(grades.get(k,0)) for k in ["PASS","ISOLATED","WATCH","REGIME-ONLY","NO EDGE"]}
    assert all(counts[k]==v for k,v in grades.items())
    assert sum(grades.values())==counts.trials
    for name in ("checks","comparison","stat_checks","clock_audit","rebuild","redteam_checks"):
        assert table(name+".csv").status.eq("PASS").all(),name
    assert len(table("checks.csv"))==7 and table("clock_audit.csv").date.nunique()==25
    comp=table("comparison.csv")
    assert comp.max_abs.max()<=1e-9 and comp.exceptions.sum()==0
    sample=table("replication_sample.csv")
    audit=set(sample.cell)|set(labels.cell[labels.label.isin(["WATCH","ISOLATED","PASS"])])
    assert len(sample)==sample.cell.nunique()==25 and len(audit)==m["holdout_runs"][0]["verified_keys"]
    assert comp.loc[comp.split.eq("holdout"),"rows"].eq(len(audit)).all()
    assert set(table("coverage.csv").asset)==set(inv.asset)
    snap=table("current_regime.csv")
    assert set(snap.regime)==set(BUCKETS)-{"all"} and snap.regime.is_unique
    assert snap.as_of_utc.eq(m["cutoff_utc"]).all()
    panel=table("current_signals.csv")
    key=["asset","variant","h","regime"]
    assert len(panel)==len(table("directions.csv"))*len(BUCKETS) and not panel.duplicated(key).any()
    assert set(panel.asset)==set(inv.asset) and panel.cell.notna().equals(panel.lookup.eq("linked"))
    active=panel.loc[panel.lookup.eq("linked")].set_index("cell")
    assert active.index.is_unique
    ref=labels.set_index("cell").loc[active.index]
    for field in [*KEY[1:],"label","candidate","measured_splits"]:
        assert (ref[field].to_numpy()==active[field].to_numpy()).all(), field
    for split in SPLITS:
        base=hold if split=="holdout" else table(f"cells_{split}.csv.gz")
        if split!="holdout":
            assert base[KEY].equals(grid)
            assert base.loc[labels.candidate,"ev_net"].gt(0).all()
        check_links(active,base,split)
    return dict(conditional_labels=grades, signals_rows=len(panel), linked_states=len(active),
                series=len(inv), current_lookups={str(k):int(v) for k,v in panel.lookup.value_counts().items()},
                verified_holdout_keys=len(audit), max_replication_discrepancy=float(comp.max_abs.max()))


def check_links(active, base, split):
    prefix=split+"_"
    subset=active.loc[active.index.isin(base.cell)]
    ref=base.set_index("cell").loc[subset.index]
    fields=[f for f in subset.columns if f.startswith(prefix)]
    cols=[f[len(prefix):] for f in fields]
    assert len(subset)>0 and len(fields)>0
    np.testing.assert_array_equal(subset[fields].to_numpy(float), ref[cols].to_numpy(float))


def record_archive(m,root):
    from summaries import open_tables
    tables,labels=open_tables(root,HERE)
    pd.testing.assert_frame_equal(labels,read(HERE/"labels.csv.gz"),check_exact=True)
    public=read(HERE/"cells_holdout.csv.gz")
    private=tables["holdout"].loc[labels.candidate].reset_index(drop=True)
    pd.testing.assert_frame_equal(public[private.columns],private,check_exact=True)
    active=read(HERE/"current_signals.csv").query("lookup=='linked'").set_index("cell")
    for split,d in tables.items():
        assert active.index.isin(d.cell).all()
        check_links(active,d,split)
    assert digest(root/"raw.json")==m["raw_index_sha256"]
    result = dict(raw_paths=len(load_json(root/"raw.json")), inputs=len(load_json(root/"inputs.json")),
                  all_linked_states_verified_against_full_grid=len(active),
                  full_holdout_rows=len(tables["holdout"]), published_holdout_rows=len(public),
                  publication="Candidate holdout extract plus paired means. Full grid used only for registered summaries, corrections, classifications, verification and exact current lookups.")
    return result


def checkpoints(m):
    def git(*args):
        return subprocess.check_output(["git",*args],cwd=HERE).decode().strip()
    commits={}
    for name,ref in [("prior_research","cdb7d89"),("registration","42635d6"),
                     ("candidates","807973d"),("pre_launch","b8d8f18"),
                     ("launch_receipt","aeb370c"),("verified","6619ba8"),("exports","3d86a56")]:
        current=git("rev-parse",ref+"^{commit}")
        commits[name]=current
        if name=="prior_research":
            assert git("rev-parse",current+":research/c01/prior_research.csv")==git("hash-object","prior_research.csv")
            continue
        then=json.loads(git("show",current+":research/c01/manifest.json"))
        assert all(m[k]==v for k,v in then.items() if k!="holdout_runs")
        if name in ("registration","candidates","pre_launch"):
            assert not then["holdout_runs"]
        elif name=="launch_receipt":
            assert then["holdout_runs"][0]["started_utc"]==m["holdout_runs"][0]["started_utc"]
        else:
            assert m["holdout_runs"]==then["holdout_runs"]
    return commits


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--record-from",type=Path,help="Once only, add delivery hashes from sealed tables")
    a=p.parse_args()
    m=load_json(HERE/"manifest.json")
    timeline(m)
    result=public_tables(m)
    files=documents()
    if a.record_from:
        assert "delivery" not in m
        frozen=record_archive(m,a.record_from)
        commits=checkpoints(m)
        m["delivery"]={"audit":result,"archive":frozen,"commits":commits,
                       "python":platform.python_version(),"files":files}
        save_json(HERE/"manifest.json",m)
    else:
        assert m["delivery"]["audit"]==result
        assert m["delivery"]["files"]==files
    print(json.dumps({"files":len(files),**result},indent=2))


if __name__=="__main__":
    main()
