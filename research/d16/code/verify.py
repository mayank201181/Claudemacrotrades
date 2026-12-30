"""Offline checks of the committed tables, dates, figures, references and scope."""
from pathlib import Path
from hashlib import sha256
import ast
import csv
import json
import re
from xml.etree import ElementTree
import subprocess

import numpy as np
import pandas as pd
from PIL import Image

D=Path(__file__).resolve().parents[1]
ROOT=D.parents[1]
BASE="9db1f4c47caffe9928053b5cda4a5f7975409471"
BRIEF="astra_tasks/D16_daily_2026-12-30.md"
HASH="aa3ee5268b680becc91008f80bca25c5eab89ec0cc0e6ef2d7187a5d618b3bdd"


def frame(name):
    return pd.read_csv(D/"details"/(name+".csv"),low_memory=False)


def priority():
    a=frame("t01_events")
    assert len(a)==203 and a.period.is_unique and a.private_forecast.isna().sum()==33
    i=a[a.eligibility=="pair"]
    assert len(i)==136 and i.lead_min.gt(0).all()
    assert (i.official_surprise*i.private_surprise>0).sum()==69 and i.private_surprise.gt(0).sum()==70
    dec=i[i.official_utc.str[:4].ne(i.private_utc.str[:4])]
    assert len(dec)==7 and (dec.official_surprise*dec.private_surprise>0).sum()==5
    b=frame("t02_events")
    assert len(b)==240 and b.date.is_unique and b.employment_poll.count()==113
    assert b.market_ok.sum()==238 and (b.discord & b.market_ok).sum()==87
    for k in ["headline","prices","employment"]:
        assert np.allclose(b[k],b[k+"_actual"]-b[k+"_poll"],equal_nan=True)
    p=frame("t02_reactions")
    assert p.groupby("asset").size().eq(238).all() and not p.duplicated(["asset","date"]).any()
    gold=p[p.asset=="Gold"]
    m=gold.loc[gold.cell=="beat_miss","m30"]
    assert ((m<0).sum(),m.count(),(gold.m30<0).sum(),gold.m30.count())==(20,24,60,113)
    ea=frame("t03_events")
    assert len(ea)==168 and ea.period.is_unique and ea.ec_gap.notna().sum()==160
    assert (ea.ea_gap*ea.ec_gap<0).sum()==7
    x=frame("t03_windows")
    for leg,want in [("m60",(1,3,8,39)),("close",(3,3,11,38))]:
        q=x[x.asset.isin(["FGBS","FGBL","EURUSD","ER"])].pivot(index="date",columns="asset",values=leg)
        q=q.loc[q.index.isin(ea[ea.ec_gap.notna()].date)].dropna()
        hit=(q.EURUSD<0)&(q.ER>0)&(q.FGBS>0)&(q.FGBL>0)
        focus=hit[hit.index.isin(ea[ea.packet=="+-"].date)]
        assert (focus.sum(),len(focus),hit.sum(),len(hit))==want
    jobs=frame("t04_roster")
    assert len(jobs)==239 and jobs.date.is_unique and jobs.jobs_actual.iloc[-1]==-6
    for k in ["jobs","jobless","pay"]:
        assert np.allclose(jobs[k],jobs[k+"_actual"]-jobs[k+"_survey"])
    neg=jobs[jobs.following_negative]
    assert (len(neg),neg.jobs.lt(0).sum(),neg.prior_revision_k.lt(0).sum(),neg.prior_revision_k.median())==(37,21,21,-5)
    r=frame("t04_paths")
    assert not r.duplicated(["asset","date"]).any() and r.pre.lt(r.date).all()
    t=r[(r.asset=="TU") & r.jobs.ne(0)]
    small=t[t.jobs.abs()<50]
    dual=small[(small.jobs*small.jobless>0)&(small.jobs*small.pay<0)]
    for subset,expected in [(dual,(12,13)),(small,(41,112)),(t,(75,231))]:
        v=subset.m60*subset.jobs
        assert (v.gt(0).sum(),v.count())==expected
    assert (dual.next*dual.jobs>0).sum()==7
    assert frame("t04_gold_clock").difference_abs_bp.max()<10
    assert len(frame("t04_audit"))==64
    print("Release rosters, joint signs, independent reaction counts and revisions verified.")


def files(n=12):
    topics=list(range(1,n+1))
    assert sha256(subprocess.check_output(["git","show",BASE+":"+BRIEF],cwd=ROOT)).hexdigest()==HASH
    docs=json.loads((D/"codex_research.json").read_text())
    assert [int(x["topic"]) for x in docs]==topics
    for x in docs:
        assert set(x)==set("topic headline n base_rate caveat assets as_of why_rejected".split()),x
        assert isinstance(x["n"],int) and x["n"]>=0 and x["as_of"]=="2026-12-29"
        assert isinstance(x["assets"],list) and isinstance(x["why_rejected"],str)
    report=(D/"stands_out.md").read_text()
    assert [int(x) for x in re.findall(r"^## (\d+)\.",report,re.M)]==topics
    assert 0<len(re.findall(r"^- ",report.split("\n## ")[0],re.M))<=8
    assert len(re.findall(r"!\[.*?\]\(charts/.*?\)",report))==n
    checklist=(D/"completeness.md").read_text()
    for i in topics:
        rows=[r for r in checklist.splitlines() if r.startswith(f"| {i} |")]
        assert len(rows)>=6,(i,len(rows))
        for row in rows:
            fields=[f.strip() for f in row.strip("|").split("|")]
            assert len(fields)==4 and fields[2] in {"done","partial","not done"} and fields[3],row
    docs=[*D.glob("*.md"),*D.glob("details/*.md"),D/"code/README.md"]
    for path in docs:
        body=path.read_text()
        for ref in re.findall(r"\]\(([^) ]+)\)",body):
            dest=ref.partition("#")[0]
            if dest and not dest.startswith(("http:","https:","mailto:")):
                assert (path.parent/dest).is_file(),(path,ref)
    for chart in (D/"charts").iterdir():
        if chart.suffix==".png":
            with Image.open(chart) as im:
                assert min(im.size)>=240
                im.verify()
        else:
            assert chart.suffix==".svg" and ElementTree.parse(chart).getroot().tag.endswith("svg")
    for p in (D/"code").glob("*.py"):
        ast.parse(p.read_text(),filename=str(p))
    for p in (D/"details").glob("*.csv"):
        with p.open(newline="",encoding="utf-8-sig") as handle:
            it=csv.reader(handle)
            width=len(next(it))
            assert width>0 and all(len(row)==width for row in it if row),p
    print(f"{n} topics, digest, ledger, local links, charts and table shapes checked.")


if __name__=="__main__":
    priority()
    files()
