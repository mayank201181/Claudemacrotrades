"""Create a one-time public freeze receipt, then require it at each live entry point."""
from __future__ import annotations

import argparse
from datetime import datetime,timezone
import hashlib
import json
import platform
import importlib.metadata as packages

import pandas as pd

from snapshots import CACHE,DRAWS,END,REPO,ROOT,SEED,STUDY,git,sha

BRIEF = "astra_tasks/C08_turning_point_and_regime_correlations.md"
EXPECTED = "b3c60c5c31456a15d9e11852b648547a6547deb760290cf1b5f928d83b648aee"
MANIFEST = ROOT/"manifest.json"
START = ROOT/"analysis_start.json"
TAPES = ("policy","equity","fx","macro","crowded","tax")
GRIDS = ("turning_point_table","tail_corr","fx_regime_corr","confirmation","stabilisation")
PANELS = ("alt c01_regimes china_orders classic fx fx_high fx_low fx_other fx_strict iv "
          "lead_panel lead_registry macro macro_support markets markets_available markets_high "
          "markets_low official policy positions").split()
PUBLIC = ("revisions.json lead_calendar.csv.gz phase_changes.csv.gz lead_coverage.csv "
          "policy_moves.csv policy_coverage.csv alt_map.csv classic_map.csv macro_map.csv "
          "markets_coverage.csv fx_coverage.csv iv_coverage.csv cot_coverage.csv cot_overlap.csv "
          "market_map.csv macro_dates.csv.gz alt_inputs.csv.gz").split()


def utc():
    return datetime.now(timezone.utc).isoformat()


def save(path,record):
    with path.open("x") as f:
        json.dump(record,f,sort_keys=True,indent=2,ensure_ascii=False)
        f.write("\n")


def event_files():
    names = [f"events/{s}.csv" for s in TAPES]
    assert {ROOT/p for p in names}==set((ROOT/"events").glob("*.csv"))
    return names


def mapping():
    from panel import LOCAL,EXPOSED
    rows=[]
    for iso,(pair,index,rate) in sorted(LOCAL.items()):
        rows.append(dict(economy=iso,fx=pair,equity=index,local_2y=rate,
                         extra_series="|".join(sorted(s for s,rec in EXPOSED.items() if iso in rec))))
    pd.DataFrame(rows).to_csv(ROOT/"market_map.csv",index=False)


def checksums(paths,base):
    return {p:sha(base/p) for p in sorted(paths)}


def preflight():
    events={}
    for fname in event_files():
        data = pd.read_csv(ROOT/fname,parse_dates=["date","known"])
        k = ["economy","family","instrument","event","date"]
        assert data[k+["known","source"]].notna().all().all()
        assert data.source.str.match(r"^https?://").all()
        assert data.date.le(data.known).all() and data.known.le(END).all()
        assert not data.duplicated(k).any()
        events[fname]=len(data)
    assert not list((ROOT/"charts").rglob("*.png"))
    for folder in (ROOT,CACHE):
        for name in (*GRIDS,"best_by_economy","current_state"):
            assert not (folder/(name+".csv")).exists()
        assert not list(folder.glob("fx_results_*.csv"))
        assert not (folder/"confirmation_timing.csv.gz").exists()
    assert not (ROOT/"study.md").exists()
    ref = json.loads((ROOT/"revisions.json").read_text())["main"]
    assert hashlib.sha256(git("show",ref+":"+BRIEF)).hexdigest()==EXPECTED==sha(REPO/BRIEF)
    return events


def seal():
    assert not MANIFEST.exists() and not START.exists()
    counts=preflight()
    states=sorted(str(p.relative_to(CACHE)) for p in (CACHE/"states").glob("*.csv"))
    assert len(states)==36
    data = checksums([p+".csv" for p in PANELS]+states,CACHE)
    methods = checksums(["definitions.md",*event_files()],ROOT)
    public = checksums(PUBLIC,ROOT)
    versions = {p:packages.version(p) for p in
                ["numpy","pandas","scipy","exchange-calendars","holidays","requests",
                 "openpyxl","xlrd","Pillow","pypdf","tzdata","lxml","pytest"]}
    save(MANIFEST,dict(status=STUDY,asof=str(END.date()),seed=SEED,draws=DRAWS,
                       requested=BRIEF,brief_sha256=EXPECTED,inputs=json.loads((ROOT/"revisions.json").read_text()),
                       event_counts=counts,sha256=methods,public_inputs=public,
                       cache_sha256=data,python=platform.python_version(),packages=versions,
                       sealed_utc=utc()))
    print("Sealed",counts,sha(MANIFEST))


def verify(public=False):
    receipt=json.loads(MANIFEST.read_text())
    assert set(receipt["sha256"])==set(event_files()+["definitions.md"])
    assert receipt["seed"]==SEED and receipt["draws"]==DRAWS
    for section in ["sha256","public_inputs"]+([] if public else ["cache_sha256"]):
        base = CACHE if section=="cache_sha256" else ROOT
        for name,digest in receipt[section].items():
            if sha(base/name)!=digest:
                raise ValueError(f"Changed input: {name}")
    if not public:
        z=json.loads(START.read_text())
        assert receipt["sealed_utc"]<z["opened_utc"]
        assert z["manifest_sha256"]==sha(MANIFEST)
    return receipt


def start():
    preflight()
    verify(public=True)
    rev=git("rev-parse","HEAD").decode().strip()
    for name in ["manifest.json","definitions.md",*event_files()]:
        assert git("show",rev+":research/c08/"+name)==(ROOT/name).read_bytes()
    save(START,dict(status=STUDY,freeze_commit=rev,manifest_sha256=sha(MANIFEST),opened_utc=utc()))
    verify()
    print("Verified freeze at",rev)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("command",choices=("mapping","preflight","seal","start","verify","public"))
    command=p.parse_args().command
    if command=="public":
        verify(public=True)
    else:
        globals()[command]()
