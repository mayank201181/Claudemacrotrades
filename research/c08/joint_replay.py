"""Audit replay hashes and record, once, timestamps from the first v2 run."""
from __future__ import annotations

import csv
import json

from joint_freeze import OUT, V2, OPEN, verify_v2, create
from replay import stamp
from snapshots import ROOT, STUDY, sha
from test_joint_confirmation import audit

REPEATS = {"regime.csv":"regime_repeat.csv","tail.csv":"tail.replay.csv",
           "desk.csv":"desk/desk.csv","recovery.csv":"recovery_repeat.csv",
           "paths.csv":"paths/replay.csv","paths/curves.npz":"paths/replay.npz"}


def main():
    info = verify_v2()
    start = json.loads(OPEN.read_text())
    receipt = ROOT/"first_run_v2.json"
    runs = {}
    for name, again in REPEATS.items():
        first, second = OUT/name, OUT/again
        a,b = sha(first),sha(second)
        assert a==b, name
        runs[name] = dict(sha256=a,bytes=first.stat().st_size,mtime_utc=stamp(first))
    dates = {k:v["mtime_utc"] for k,v in runs.items()}
    for p in [*sorted((OUT/"regime").glob("*.csv")), *sorted((OUT/"paths").glob("*.png"))]:
        dates[str(p.relative_to(OUT))] = stamp(p)
    key = min(dates,key=dates.get)
    assert info["sealed_utc"]<start["opened_utc"]<dates[key]
    clocks = audit()
    if not receipt.exists():
        create(receipt,dict(status=STUDY,manifest_sha256=sha(V2),opened_utc=start["opened_utc"],
                            first_file=key,first_file_mtime_utc=dates[key],files_considered=len(dates),
                            runs=runs,desk_release_audit=clocks))
    saved = json.loads(receipt.read_text())
    assert clocks==saved["desk_release_audit"]
    with (ROOT/"joint_replays.csv").open("w",newline="") as f:
        w = csv.writer(f,lineterminator="\n")
        w.writerow(["status","grid","original_sha256","replay_sha256","check"])
        for name,again in REPEATS.items():
            a,b = saved["runs"][name]["sha256"],sha(OUT/again)
            assert a==b
            w.writerow([STUDY,name,a,b,"PASS"])
    print("PASS",len(runs),"unrounded grids and trajectory archives replayed")
    print("First output",saved["first_file"],saved["first_file_mtime_utc"])


if __name__=="__main__":
    main()
