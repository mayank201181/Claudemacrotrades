"""Seal the change of measurement basis without modifying any C08 v1 receipt."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from freeze import verify, utc, GRIDS, EXPECTED, BRIEF
from snapshots import ROOT, CACHE, REPO, SEED, DRAWS, END, STUDY, git, sha

MAIN = "084eee88fb3242ffebdc5d710a7be354d70bb5a3"
ORIGINAL = "7c3de0b6c46bb976bfeaf8e756c1f8fcdc164cfe"
ADDENDUM = "astra_tasks/C08_addendum_joint_hit_rate.md"
DIGEST = "5e5303d6b5cee91d368a21b561febb493a19a830495dbb1d4e21e966965c488a"
V2 = ROOT / "manifest_v2.json"
OPEN = ROOT / "analysis_start_v2.json"
OUT = CACHE / "joint"
HYBRID = ("hybrid/evolving.py", "hybrid/evolving_kernel.cpp", "hybrid/attention.py",
          "hybrid/scanner.py", "site/hybrid.js")
SOURCES = ["definitions_v2.md", "manifest.json", "definitions.md", "first_run.json",
           "analysis_start.json", "market_map.csv", "confirmation_timing.csv.gz",
           *["events/"+k+".csv" for k in ("equity","policy","fx","macro","tax","crowded")]]
LIVE = ("regime", "tail", "paths", "desk", "recovery")


def create(path, obj):
    with path.open("x", encoding="utf-8") as f:
        json.dump(obj, f, indent=2, sort_keys=True)
        f.write("\n")


def no_measurements():
    assert not (ROOT/"charts/joint").exists()
    assert not any(ROOT.glob("joint*.csv*"))
    assert not (OUT/"regime").exists()
    assert not any((OUT/(name+".csv")).exists() for name in LIVE)
    assert not list(OUT.rglob("*.png"))


def seal():
    verify()
    no_measurements()
    assert not OPEN.exists()
    assert git("rev-parse","HEAD").decode().strip()==ORIGINAL
    assert git("rev-parse","main").decode().strip()==MAIN
    for f,digest in ((ADDENDUM,DIGEST),(BRIEF,EXPECTED)):
        assert hashlib.sha256(git("show",MAIN+":"+f)).hexdigest()==digest
    for f in HYBRID:
        assert git("show",MAIN+":"+f)==(REPO/f).read_bytes()
    for f in SOURCES[1:]:
        assert git("show",ORIGINAL+":research/c08/"+f)==(ROOT/f).read_bytes()
    hashes={name+".csv":sha(ROOT/(name+".csv")) for name in GRIDS}
    for f,digest in hashes.items():
        assert hashlib.sha256(git("show",ORIGINAL+":research/c08/"+f)).hexdigest()==digest
    create(V2,dict(status=STUDY, asof=str(END.date()), seed=SEED, placebo_draws=DRAWS,
                   bootstrap_draws=199, original=ORIGINAL, main=MAIN, requested=ADDENDUM,
                   addendum_sha256=DIGEST, brief_sha256=EXPECTED,
                   sha256={f:sha(ROOT/f) for f in SOURCES},
                   hybrid={f:sha(REPO/f) for f in HYBRID}, grid_sha256=hashes,
                   sealed_utc=utc()))
    print("Addendum SHA-256", DIGEST, "definition", sha(ROOT/"definitions_v2.md"))
    print("Receipt",sha(V2))


def verify_v2(public=False, opened=True):
    verify(public=public)
    info=json.loads(V2.read_text())
    assert info["addendum_sha256"]==DIGEST and info["brief_sha256"]==EXPECTED
    assert (info["original"],info["main"])==(ORIGINAL,MAIN)
    assert info["seed"]==SEED and info["placebo_draws"]==DRAWS
    for f,digest in info["sha256"].items():
        assert digest==sha(ROOT/f),f
    for f,digest in info["hybrid"].items():
        if not public or (REPO/f).exists():
            assert digest==sha(REPO/f),f
    if (REPO/ADDENDUM).exists():
        assert sha(REPO/ADDENDUM)==DIGEST
    for f,digest in info["grid_sha256"].items():
        if not public or (ROOT/f).exists():
            assert sha(ROOT/f)==digest,f
    if not public:
        originals=json.loads((ROOT/"first_run.json").read_text())["runs"]
        for key in GRIDS:
            assert sha(CACHE/(key+".csv"))==originals[key+".csv"]["sha256"]
    if opened:
        rec=json.loads(OPEN.read_text())
        assert rec["manifest_sha256"]==sha(V2)
        assert info["sealed_utc"] < rec["opened_utc"]
    return info


def start():
    no_measurements()
    verify_v2(opened=False)
    head=git("rev-parse","HEAD").decode().strip()
    for f in ("manifest_v2.json","definitions_v2.md","joint_freeze.py"):
        assert git("show",head+":research/c08/"+f)==(ROOT/f).read_bytes()
    create(OPEN,dict(status=STUDY,freeze_commit=head,manifest_sha256=sha(V2),opened_utc=utc()))
    verify_v2()
    print("Joint protocol opened", head)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("action",choices=["seal","start","verify","public"])
    a=parser.parse_args()
    if a.action=="seal":
        seal()
    elif a.action=="start":
        start()
    else:
        verify_v2(public=a.action=="public")
