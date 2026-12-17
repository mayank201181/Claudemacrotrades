"""Seeded replay to a separate ignored directory without disturbing initial run times."""
from __future__ import annotations

import argparse
from datetime import datetime,timezone
import json
import os
from pathlib import Path
import subprocess
import sys

from snapshots import CACHE,ROOT,REPO,STUDY,sha
from freeze import GRIDS,MANIFEST,START,verify

TEMP=CACHE/"replay"
OPTIONS=dict(turning_point_table="turning",tail_corr="tails",fx_regime_corr="fx_scan",
             confirmation="confirmation",stabilisation="stabilisation")


def stamp(path):
    return datetime.fromtimestamp(path.stat().st_mtime,timezone.utc).isoformat()


def record():
    verify()
    # Preserve the observed filesystem dates before any optional replays.
    files=[CACHE/(name+".csv") for name in GRIDS]+sorted(CACHE.glob("fx_results_*.csv"))
    files+=[ROOT/"confirmation_timing.csv.gz",*sorted((ROOT/"charts").rglob("*.png"))]
    times={str(p.relative_to(ROOT)):stamp(p) for p in files}
    key=min(times,key=times.get)
    receipt=dict(status=STUDY,manifest_sha256=sha(MANIFEST),manifest_mtime_utc=stamp(MANIFEST),
                 opened_utc=json.loads(START.read_text())["opened_utc"],
                 first_file=key,first_file_mtime_utc=times[key],files_considered=len(files),
                 runs={p.name:dict(sha256=sha(p),mtime_utc=stamp(p)) for p in files if p.suffix!=".png"})
    assert receipt["manifest_mtime_utc"]<receipt["opened_utc"]<receipt["first_file_mtime_utc"]
    with (ROOT/"first_run.json").open("x") as f:
        json.dump(receipt,f,sort_keys=True,indent=2)
        f.write("\n")
    print("Earliest",key,times[key])


def replay(name):
    receipt=verify()
    folder=TEMP/name
    folder.mkdir(parents=True,exist_ok=True)
    for path in receipt["cache_sha256"]:
        source=CACHE/path
        p=folder/path
        p.parent.mkdir(parents=True,exist_ok=True)
        if not p.exists():
            p.symlink_to(source)
        assert p.resolve()==source.resolve()
    module=__import__(OPTIONS[name])
    module.CACHE=folder
    if name=="confirmation":
        module.ROOT=folder
        module.main()
    elif name=="fx_regime_corr":
        module.run(0,1)
    else:
        module.run()
    new=folder/(name+".csv")
    orig=CACHE/new.name
    assert sha(new)==sha(orig),(name,sha(new),sha(orig))
    if name=="confirmation":
        assert sha(folder/"confirmation_timing.csv.gz")==sha(ROOT/"confirmation_timing.csv.gz")
    print(STUDY,name,sha(new),"reproduced byte-for-byte")


def current():
    files=[ROOT/"current_state.csv",ROOT/"current_state.md"]
    for i in range(2):
        subprocess.run([sys.executable,str(ROOT/"run_current.py")],cwd=REPO,check=True,
                       env={**os.environ,"PYTHONHASHSEED":str(101+i)})
        now={p.name:sha(p) for p in files}
        if i:
            assert now==earlier
        earlier=now
    return now


def finish():
    verify()
    runs=json.loads((ROOT/"first_run.json").read_text())["runs"]
    rows=[]
    for name in GRIDS:
        ref=CACHE/(name+".csv")
        repeat=TEMP/name/ref.name
        assert sha(ref)==sha(repeat)==runs[ref.name]["sha256"]
        rows.append((name,sha(ref),sha(repeat)))
    for path,v in current().items():
        rows.append((path,v,v))
    import pandas as pd
    df=pd.DataFrame(rows,columns=["comparison","original_sha256","replay_sha256"])
    df.insert(0,"status",STUDY)
    df["check"]="PASS"
    df.to_csv(ROOT/"replay_checks.csv",index=False)
    print(df[["comparison","check"]].to_string(index=False))


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("what",choices=[*GRIDS,"record","finish","current"])
    a=p.parse_args()
    if a.what in GRIDS:
        replay(a.what)
    else:
        globals()[a.what]()
