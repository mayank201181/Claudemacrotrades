"""Extract only ALFRED cells inside the exact observation & vintage ranges.

The saved selection is replayable offline. --refresh requests public CSVs again.
The original transport was a web reader on the same URLs, saved as Markdown.
"""
import csv
import hashlib
import io
import json
from urllib.parse import urlsplit, parse_qs
from pathlib import Path

import pandas as pd
import requests

from calendar_data import C, T, save

PREFIX = 'https://alfred.stlouisfed.org/graph/alfredgraph.csv?'


def extract(url, grid):
    assert url.startswith(PREFIX)
    query = parse_qs(urlsplit(url).query)
    keys = [query[k][0].split(',') for k in ['id','vintage_date','cosd','coed']]
    ids,stamps,starts,ends = keys
    assert len({len(v) for v in keys})==1 and max(stamps)<='2026-12-26'
    head,*rows=grid
    cols=['observation_date']+[a+'_'+b.replace('-','') for a,b in zip(ids,stamps)]
    assert head==cols,(head,cols)
    assert all(len(r)==len(cols) for r in rows)
    out=[]
    for i,(series,stamp,start,end) in enumerate(zip(*keys),1):
        assert start<=end<stamp
        # Need both denominators for PCE, only the y/y denominator for NSA CPI.
        want={start,end}
        if series=="PCEPILFE":
            want.add(str(pd.Period(end[:7],freq="M")-1)+"-01")
        if len(ids)==1 or (len(ids)==2 and len(set(ends))==1):
            want={str(m)+"-01" for m in pd.period_range(start,end,freq="M")}
        for r in rows:
            if r[0] in want and r[i] not in (".","","NA"):
                out.append((series,stamp,r[0][:7],float(r[i])))
    return out


def digest(values):
    return hashlib.sha256(json.dumps(values,separators=(',',':')).encode()).hexdigest()


def capture():
    jobs={}
    for name in ["alfred_jobs","extra","more_vint"]:
        p=C/(name+".json")
        if p.exists():
            jobs.update(json.loads(p.read_text()))
    sources,cells=[],[]
    for name,url in sorted(jobs.items()):
        file=C/"vint"/(name+".txt")
        vals=[]
        if file.exists():
            grid=[[a.strip() for a in line.strip()[1:-1].split('|')]
                  for line in file.read_text().splitlines() if line.startswith('| ') and '---' not in line]
            vals=extract(url,grid)
        sources.append([name,url,len(vals),digest(vals),"2026-12-26","selected" if vals else "no cells recovered"])
        cells.extend([[name,*v] for v in vals])
    pd.DataFrame(sources,columns=["query","url","n","sha256","retrieved_utc_day","status"]).to_csv(
        T/"vintage_sources.csv",index=False)
    pd.DataFrame(cells,columns=["query","series","vintage","period","value"]).to_csv(
        T/"vintage_cells.csv",index=False)


def verify(refresh=False):
    d=pd.read_csv(T/"vintage_cells.csv")
    assert not d.duplicated(["query","series","vintage","period"]).any()
    for r in pd.read_csv(T/"vintage_sources.csv").itertuples():
        g=d[d["query"]==r.query].drop(columns="query")
        assert len(g)==r.n and digest(list(g.itertuples(index=False,name=None)))==r.sha256,r.query
        if refresh and r.n:
            assert r.url.startswith(PREFIX)
            res=requests.get(r.url,timeout=45)
            res.raise_for_status()
            cells=extract(r.url,list(csv.reader(io.StringIO(res.content.decode('utf-8-sig')))))
            assert digest(cells)==r.sha256,r.query
    return d


def indices():
    d=verify()
    latest=d[d["query"].str.startswith("latest_")].pivot(index="period",columns="series",values="value")
    first=d[~d["query"].str.startswith(("latest_","rev_"))]
    return first.set_index(["series","vintage","period"]).value.to_dict(), latest


if __name__=="__main__":
    import sys
    if "--capture" in sys.argv:
        capture()
    d=verify("--refresh" in sys.argv)
    print(d.groupby("series").value.count())
