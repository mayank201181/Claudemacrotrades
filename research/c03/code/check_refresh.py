"""Run the single-file refresh and record wall time, as-of and same-clock offline comparisons.

The normal daily command is refresh_upcoming.py. This additional diagnostic is
for the original publication or a controlled verification in a separate checkout.
"""
from __future__ import annotations

import argparse
from copy import deepcopy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import time

from c03io import digest, now, require, save_json
from design import ROOT, registered


def invoke(root, path, offline_as_of=None):
    command=[sys.executable,"-B",str(ROOT/"refresh_upcoming.py"),
             "--inputs",str(root),"--output",str(path)]
    if offline_as_of:
        command += ["--offline","--as-of",offline_as_of]
    start=time.monotonic()
    subprocess.run(command,check=True,timeout=300)
    elapsed=round(time.monotonic()-start,3)
    require(elapsed<300,"Refresh exceeded 5 minutes")
    return json.loads(path.read_bytes()),elapsed


def projection(record):
    row=deepcopy(record)
    for name in ("policy_source","vix_source"):
        row["current_regime"].pop(name)
    return row


def check(root, out):
    registered()
    out.mkdir(parents=True,exist_ok=True)
    files=("events.csv","reaction_table.csv","regime_snapshot.json","series.csv")
    before={name:digest(root/name) for name in files}
    path=out/"upcoming.json"
    start=now()
    live,seconds=invoke(root,path)
    with tempfile.TemporaryDirectory() as tmp:
        past,replay_seconds=invoke(root,Path(tmp)/"offline.json",live["as_of"])
    require(before=={name:digest(root/name) for name in files}, "Research file changed during refresh")
    current={ (r["event"],r["release_date"]):projection(r) for r in live["events"] }
    cached={ (r["event"],r["release_date"]):projection(r) for r in past["events"] }
    matches=sum(key in cached and cached[key]==r for key,r in current.items())
    result=dict(started_utc=start,as_of=live["as_of"],finished_utc=now(),live_seconds=seconds,
                offline_seconds=replay_seconds,live_event_count=len(current),offline_event_count=len(cached),
                equal_events_excluding_feed_names=matches,
                differing_events=[list(k) for k in sorted(set(current)|set(cached)) if current.get(k)!=cached.get(k)],
                sha256=digest(path),input_hashes=before,schema_sha256=digest(ROOT/"upcoming.schema.json"))
    save_json(out/"refresh_receipt.json",result)
    print("Refresh checks complete",matches,"identical event records excluding feed names")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--inputs",type=Path,default=ROOT)
    p.add_argument("--out",type=Path,default=ROOT)
    a=p.parse_args()
    check(a.inputs.resolve(),a.out.resolve())
