"""Check a public cftc-data edition by commit against the publisher and the local draft.

From the combined code tree run python /path/to/g7/published.py <public commit>.
Use --local during the first release interval to exercise the unsimulated producer.
The actual UI data is read-only. Only counts, file hashes and dates leave memory.
"""
from concurrent.futures import ThreadPoolExecutor
import contextlib
from datetime import datetime, timezone
from hashlib import sha256
import io
import json
import re
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

import pandas as pd
import requests

from release_files import build, independent, t
from snapshot import REPO


def load(sha, file):
    assert re.fullmatch("[0-9a-f]{40}",sha)
    url=f"https://raw.githubusercontent.com/{REPO}/{sha}/{file}.json"
    r=requests.get(url,headers={"User-Agent":"MacroDesk/C06"},timeout=40)
    r.raise_for_status()
    return r.json(),sha256(r.content).hexdigest()


def same(existing, rebuilt):
    if isinstance(existing,dict):
        return isinstance(rebuilt,dict) and all(k in rebuilt and same(v,rebuilt[k]) for k,v in existing.items())
    if isinstance(existing,list):
        return isinstance(rebuilt,list) and len(existing)==len(rebuilt) and all(same(i,j) for i,j in zip(existing,rebuilt))
    return existing==rebuilt


def verify(sha):
    now=datetime.now(timezone.utc)
    if sha=="--local":
        assert t.builder.release_utc(t.FIRST)<=now<t.builder.release_utc(t.SECOND)
        with TemporaryDirectory() as tmp,contextlib.redirect_stdout(io.StringIO()):
            t.builder.build(tmp)
            x,y=[(Path(tmp)/name).read_bytes() for name in ("cftc.json","hist.json")]
        doc,hist=json.loads(x),json.loads(y)
        a,b=[sha256(z).hexdigest() for z in (x,y)]
        sha=None
    else:
        with ThreadPoolExecutor(2) as pool:
            (doc,a),(hist,b)=pool.map(lambda name:load(sha,name),("cftc","hist"))
    report=doc["meta"]["report_date"]
    assert report in (t.PIN,t.FIRST.isoformat())
    book=t.official(report)
    result=dict(commit=sha,mode="public" if sha else "local build",generated=doc["meta"]["generated"],checked_utc=now.isoformat(timespec="seconds"),
                sha256=dict(cftc=a,hist=b),report=report,cadence=doc["meta"]["cadence"],
                expected=doc["meta"]["expected_report"],lagging=doc["meta"]["lagging"])
    assert set(hist)=={row["key"] for row in doc["rows"]} and len(hist)==len(independent.HIST)
    assert result["lagging"]==sorted(r["key"] for r in doc["rows"] if r["d"]<report)
    assert all(pd.DatetimeIndex(s["d"]).to_period("W-SUN").is_unique for s in hist.values())
    with contextlib.redirect_stdout(io.StringIO()), patch.multiple(independent,TABLE=doc,HIST=hist,
            AS_OF=report,pull=lambda family:book[family]):
        checked,wrong=independent.main()
    rebuilt=build(book)
    current=[r for r in doc["rows"] if r["d"]==report]
    result.update(checks=sum(checked.values()),mismatches=dict(wrong),weekly_histories=len(hist),
                  current=len(current),current_groups=sum(len(r["g"]) for r in current),
                  same_prior_and_week=sum(bool(r["prev"]) and r["prev"]==r["wk_ago"] for r in current),
                  all_original_row_fields_identical=same(doc["rows"],rebuilt["rows"]))
    result["phone"] = json.loads(subprocess.check_output(
        ["node", Path(__file__).with_suffix(".cjs")], input=json.dumps(doc), text=True))
    print(json.dumps(result,indent=2))
    assert not wrong and result["all_original_row_fields_identical"]


if __name__=="__main__":
    verify(sys.argv[1])
