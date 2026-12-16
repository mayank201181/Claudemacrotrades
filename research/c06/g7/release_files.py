"""First semiweekly release. Compare separate CFTC downloads with the API.

Run from a code checkout with C06_CACHE set. Print dates, file hashes, counts
and missing symbols only. The three direct files rotate at every release.
"""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import contextlib
import csv
from datetime import datetime, timezone, timedelta
from hashlib import sha256
import io
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import pandas as pd
import requests
import transition as t

from scripts.trendlabels.ta_sources import positioning
from snapshot import get

independent = t.independent
builder = t.builder
BASE = "https://www.cftc.gov/dea/newcot/"
# Zero-based Futures Only column pairs. Verify each value with the named API fields.
COLUMNS = {
    "tff": ("FinFutWk.txt", {"dealer":8, "am":11, "lev":14}),
    "disagg": ("f_disagg.txt", {"pm":8, "sd":10, "mm":13}),
    "legacy": ("deafut.txt", {"nc":8, "cm":11})
}
DAY = t.FIRST.isoformat()
CACHE = Path(os.environ["C06_CACHE"])/"first-release"


def direct(family):
    name, locations = COLUMNS[family]
    path=CACHE/name
    if not path.is_file():
        req = requests.get(BASE+name,headers={"User-Agent":"MacroDesk/C06"},timeout=45)
        req.raise_for_status()
        assert next(csv.reader(io.StringIO(req.content.decode("cp1252"))))[2]==DAY, "rolling file has changed"
        path.write_bytes(req.content)
    data = path.read_bytes()
    rows=list(csv.reader(io.StringIO(data.decode("cp1252"))))
    assert {r[2] for r in rows} == {DAY}
    desired={r["code"]:r["key"] for r in independent.TABLE["rows"] if family in ("legacy",r["report"])}
    by_code = {}
    for row in rows:
        code=row[3].strip()
        if code not in desired:
            continue
        assert code not in by_code
        fields={"open_interest_all":int(row[7])}
        for g,start in locations.items():
            for j,key in enumerate(independent.DATA[family][1][g]):
                fields[key]=int(row[start+j])
        by_code[code]=fields
    info=dict(url=BASE+name,date=DAY,report_rows=len(rows),matched=len(by_code),
        absent=sorted(desired[c] for c in desired.keys()-by_code.keys()),
        sha256=sha256(data).hexdigest(),
        cached_utc=datetime.fromtimestamp(path.stat().st_mtime,timezone.utc).isoformat(timespec="seconds"))
    return by_code, info


def build(frames):
    def fetch(report, codes):
        values=pd.concat([frames[report][c] for c in sorted(codes)]).reset_index()
        values[builder.DATE]=values[builder.DATE].dt.strftime("%Y-%m-%d")
        return values
    with TemporaryDirectory() as tmp, contextlib.redirect_stdout(io.StringIO()), patch.object(builder,"fetch",fetch):
        builder.build(tmp)
        return json.loads((Path(tmp)/"cftc.json").read_text())


def review(frames):
    table=build(frames)
    # Test the first transition even when replaying a cached file after the next release.
    instant = builder.release_utc(t.FIRST)+timedelta(minutes=5)
    table["meta"]["expected_report"], _ = builder.expected_report(instant)
    table["meta"]["generated"] = instant.isoformat()
    rows={r["key"]:r for r in table["rows"]}
    new=[r for r in rows.values() if r["d"]==DAY]
    imported=[positioning(r["asset"],table,table["meta"]["generated"])
              for r in get("trend","ta_summary.json")["rows"] if r.get("cftc")]
    missing=[g for r in new for g in r["g"].values() if g["net"] is None]
    assert all(imported)
    assert all(x["late"]==(x["report_date"]<DAY) for x in imported)
    return dict(current=len(new),lagging=table["meta"]["lagging"],missing_groups=len(missing),
                # Isolate the seven stale ranks per absent group. Flow change is already missing.
                old_statistics=sum(g.get(field) is not None for g in missing
                   for field in ("p1y","p3y","p5y","z1y","z3y","z5y","poi_p3y")),
                trend_imports=len(imported),trend_late=sorted({x["contract"] for x in imported if x["late"]}))


def main():
    CACHE.mkdir(parents=True,exist_ok=True)
    now = datetime.now(timezone.utc)
    assert builder.release_utc(t.FIRST)<=now
    with ThreadPoolExecutor(3) as pool:
        downloads = dict(zip(COLUMNS,pool.map(direct,COLUMNS)))
    book=t.official(DAY)
    checks=Counter()
    codes=Counter()
    complete = {}
    for family,frames in book.items():
        direct_rows,info=downloads[family]
        complete[family]={}
        for code,frame in frames.items():
            if frame.index[-1]==pd.Timestamp(DAY):
                assert code in direct_rows
                codes[family]+=1
                for field,value in direct_rows[code].items():
                    assert int(frame[field].iloc[-1])==value, (family,field)
                    checks[family]+=1
            current=frame.loc[:t.PIN].copy()
            if code in direct_rows:
                record=direct_rows[code]
                current.loc[pd.Timestamp(DAY)]={**record,independent.CODE:code}
            complete[family][code]=current
    # Reconstruct the actual staggered API state with just the first family.
    mix={f:{c:(v if f=="tff" else v.loc[:t.PIN]) for c,v in frames.items()} for f,frames in complete.items()}
    delayed={**complete,"legacy":mix["legacy"]}
    partial,late,final=review(mix),review(delayed),review(complete)
    independent_check=t.replay(complete,t.FIRST)
    assert final["current"]==len(downloads["legacy"][0])
    assert final["lagging"]==downloads["legacy"][1]["absent"]
    for case in (partial,late):
        assert case["missing_groups"]==2*case["current"]
    assert late["current"]==final["current"] and final["missing_groups"]==0
    result=dict(checked_utc=now.isoformat(timespec="seconds"),direct={k:v[1] for k,v in downloads.items()},
        live_api_dated={f:codes[f] for f in COLUMNS},live_api_comparisons=dict(checks),mismatches=0,
        tff_first=partial,legacy_pending=late,complete_files=final,checks=independent_check)
    print(json.dumps(result,indent=2))


if __name__=="__main__":
    main()
