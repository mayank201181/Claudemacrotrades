"""Check phase-four event clocks and completed observation windows."""
from __future__ import annotations

from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import argparse
import json
import re

import numpy as np
import pandas as pd
import event_figures
import event_policy
import event_time


def validate_policy(panels,target,today):
    """Cross-check all event labels independently via change masks."""
    source=pd.read_csv(target/"event_inventory.csv",parse_dates=["anchor_date"])
    actual=set(source.loc[source.cohort.eq("policy"),["clock","event","anchor_date"]]
               .itertuples(index=False,name=None))
    expected=set()
    inputs=pd.concat([pd.read_csv(panels/f,parse_dates=["date"]) for f in ("policy.csv","policy_extra.csv")])
    inputs=inputs.loc[inputs.date<=today].fillna({"segment":0})
    for (bank,_),series in inputs.groupby(["bank","segment"]):
        rates=series.sort_values("date").set_index("date").rate
        delta=(rates.diff()*100).round(8).dropna()
        delta=delta[delta.ne(0)]
        days=delta.index.to_series()
        switch=(np.sign(delta).diff().abs()==2)|(days.diff().dt.days>=180)
        for d in delta[switch].index:
            expected.add((bank,"first_cut" if delta.loc[d]<0 else "first_hike",d))
        levels=rates.reindex(delta.index)
        lift=(levels-levels.where(delta.lt(0)).ffill()).mul(100).round(8)
        above=lift.ge(25)
        for d in delta[above & ~above.shift(fill_value=False)].index:
            expected.add((bank,"hawkish",d))
    assert actual==expected
    print(len(expected),"effective policy starts independently verified")


def check(frame,panels,cutoff):
    """Use independent vector alignment and forward repricing for each asset."""
    for asset,rows in frame.groupby("asset"):
        paths = [p/"bars"/(asset+".csv") for p in (panels,panels.parent/"wide")]
        if asset=="USH_DOW_D":
            paths.append(panels.parent/"history"/"daily"/"USH_DOW_D.csv")
        table = pd.read_csv(next(p for p in paths if p.exists()),parse_dates=["date"],
                            float_precision="round_trip")
        for field in ("cut_utc","available_utc"):
            if field in table:
                ok = pd.to_datetime(table[field],utc=True)
                table = table[ok.le(cutoff)|ok.isna()]
        x = table.set_index("date").close.dropna()
        targets = pd.DatetimeIndex(rows.align_date)
        observed = np.where(rows.basis.eq("event"),
                            x.index.get_indexer(targets,method="bfill"),
                            x.index.get_indexer(targets,method="ffill"))
        assert (observed>=0).all()
        assert (x.index[observed]==rows.end_date).all()
        assert (rows.end_date>rows.anchor_date).all()
        direct = rows.basis.eq("elapsed_days") | rows.basis.eq("interrupted_days")
        assert ((rows.align_date-rows.anchor_date).dt.days.loc[direct]==rows.age_days.loc[direct]).all()
        assert not rows.loc[rows.basis.ne("event"),"is_current"].any()
        assert (rows.through_60<=rows.as_of).all()
        for h in event_time.HORIZONS:
            dates = x.index[observed+h]
            assert (dates==rows[f"through_{h}"]).all()
            val = x.iloc[observed].to_numpy()
            end = x.iloc[observed+h].to_numpy()
            delta = (end-val) if rows.unit.iloc[0]=="bp" else (end/val-1.)*100
            np.testing.assert_allclose(delta,rows[f"next_{h}"],atol=1e-8,rtol=1e-9)
    print(len(frame),"completed windows verified across",frame.asset.nunique(),"assets")


def charts(frame,target):
    html = (target/"event_paths.html").read_text()
    payload = json.loads(re.search(r'<script id="payload" type="application/json">(.*?)</script>',html,re.S)[1])
    links = pd.read_csv(target/"event_chart_map.csv")
    joined = links.merge(frame[["asset","chart_id","slot"]],on=["asset","chart_id","slot"],validate="one_to_one")
    assert len(joined)==len(frame)==len(links)
    assert set(frame.chart_id)=={v["id"] for v in payload["views"]}
    mapped = links.set_index(["chart_id","slot"]).to_dict("index")
    for view in payload["views"]:
        assert 1<=len(view["past"])<=5
        now = view["current"]
        age = (pd.Timestamp(now["match"])-pd.Timestamp(now["anchor"])).days
        for i,path in enumerate([view["current"]]+view["past"]):
            days,moves = payload["traces"][path["key"]]
            assert len(days)==len(moves) and days[0]>0 and moves[0]==0
            assert 0<=path["i"]<=path["j"]<len(days)
            match = path["i"]
            assert days[match]==(pd.Timestamp(path["match"])-pd.Timestamp(path["anchor"])).days
            if view["immediate"]:
                assert match==0 and path["match"]==path["start"]
            # Recover the original levels up to an arbitrary scale, then
            # calculate the exact change measured from the comparison close.
            n = path["j"]+1
            xx,yy = event_figures.coordinates(payload,view,path)
            raw_x,raw_y = event_figures.coordinates(payload,view,path,matched=False)
            np.testing.assert_allclose(raw_x*payload["month_days"],days[:n],rtol=0,atol=1e-9)
            assert np.array_equal(raw_y,moves[:n])
            assert xx[match]==age/payload["month_days"] and yy[match]==0
            np.testing.assert_allclose(xx-xx[match],raw_x-raw_x[match],rtol=0,atol=1e-9)
            if view["unit"]=="%":
                level = 1+raw_y/100
                expected = 100*(level/level[match]-1)
            else:
                expected = raw_y-raw_y[match]
            np.testing.assert_allclose(yy,expected,rtol=0,atol=1e-9)
            if i:
                m = mapped[(view["id"],i)]
                assert (path["anchor"],path["start"],path["match"],path["last"])==(
                    m["anchor_date"],m["start_date"],m["end_date"],m["through_60"])
                assert path["j"]-path["i"]==60
                assert pd.Timestamp(path["last"])==pd.Timestamp(path["anchor"])+pd.Timedelta(days=days[path["j"]])
                # Paths and cells are rounded separately for the HTML payload.
                np.testing.assert_allclose(yy[match+np.asarray(event_time.HORIZONS)],path["moves"],
                                           rtol=0,atol=1e-4)
            else:
                assert path["j"]-path["i"]<=60
    md = (target/"event_time.md").read_text()
    assert set(re.findall(r"event_paths.html#([^)]+)",md)).issubset(set(frame.chart_id))
    print("All chart IDs, dates, matched and elapsed paths verified",len(payload["views"]),"pages")


def audit(panels,target,cutoff):
    stamp = pd.Timestamp(cutoff)
    df = pd.read_csv(target/"event_time.csv",parse_dates=["as_of","end_date","anchor_date","align_date"]
                     +["through_"+str(h) for h in event_time.HORIZONS])
    assert not set(df.asset)&{"USIG","USHY","BAA10Y","BAA20Y","BAA_AAA"}
    validate_policy(panels,target,df.as_of.max())
    check(df,panels,stamp)
    charts(df,target)
    with TemporaryDirectory(dir=panels.parent) as folder:
        out = Path(folder)
        with patch("socket.socket.connect",side_effect=AssertionError("Network during replay")):
            event_policy.build(panels.parent/"raw"/"event_policy",out,stamp,False)
            for name in ["policy_extra.csv","sources_event_policy.csv","coverage_event_policy.csv"]:
                assert (out/name).read_bytes()==(panels/name).read_bytes(),name
            event_time.build(panels,out,stamp)
            files = list(out.glob("event_*.*"))+list((out/"event_charts").glob("*.png"))
            for path in files:
                name = path.relative_to(out)
                assert path.read_bytes()==(target/name).read_bytes(),name
        print("Identical offline policy and event rebuild")


if __name__=="__main__":
    cli=argparse.ArgumentParser()
    cli.add_argument("panels",type=Path)
    cli.add_argument("target",type=Path)
    cli.add_argument("cutoff")
    audit(**vars(cli.parse_args()))
