"""Audit the checked-in ledgers offline. --raw also checks the cached source bodies."""
from __future__ import annotations

from hashlib import sha256
from math import comb
from pathlib import Path
import argparse
import json

import numpy as np
import pandas as pd

D=Path(__file__).resolve().parents[1]
EXPECTED=[1957,1973,1974,1980,1982,1997,2000,2002,2008,2018,2022]


def read(filename,**kwargs):
    return pd.read_csv(D/f"cases/t08_{filename}.csv",**kwargs)


def exact(n,k,N,K):
    """Condition on the total number of hits. Sum outcome masses no larger than observed."""
    counts=[comb(K,i)*comb(N-K,n-i) for i in range(n+1)]
    return sum(c for c in counts if c<=counts[k])/comb(N,n)


def check_summary(data,stats,split):
    grouped=data.groupby(["asset","horizon"])
    for r in stats.itertuples():
        b=grouped.get_group((r.asset,r.horizon))
        if split:
            b=b.loc[b[r.split]==r.value]
        case=b["peak_any" if split else r.rule]
        y=b.loc[case,"result"].dropna()
        x=b.result.dropna()
        assert (r.n,r.base_n)==(len(y),len(x))
        assert (r.hits,r.base_hits)==((y>0).sum(),(x>0).sum())
        assert r.support==("unknown" if not len(y) else "THIN" if len(y)<10 else "scan")
        for series,mean,median,rate in [(x,r.base_mean,r.base_median,r.base_rate),(y,r.mean,r.median,r.rate)]:
            if len(series):
                np.testing.assert_allclose([series.mean(),series.median(),(series>0).mean()],
                                           [mean,median,rate],rtol=1e-7,atol=2e-9)
        if 0<r.n<r.base_n:
            p=exact(r.n,r.hits,r.base_n,r.base_hits)
            assert abs(r.p_two_sided-p)<1e-8
            if not split:
                assert abs(r.p_bonferroni-min(p*len(stats),1))<1e-8


def check_ledgers():
    calendar=read("calendar")
    assert calendar.year.to_list()==list(range(1950,2027))
    closed=calendar.status=="closed"
    assert calendar.loc[closed & calendar.peak_any,"year"].to_list()==EXPECTED
    assert (calendar.peak_any==(calendar.drawdown_pct.le(-5)&calendar.bounce_pct.gt(0))).all()
    assert (calendar.peak_half==(calendar.peak_any & calendar.recovery_pct.ge(50))).all()
    assert (calendar.nov_any==(calendar.nov_loss_pct.le(-5)&calendar.nov_recovery_pct.gt(0))).all()
    assert (calendar.nov_half==(calendar.nov_any & calendar.nov_recovery_pct.ge(50))).all()
    assert (calendar.peak_back_to_nov==(calendar.peak_any & calendar.dec_pct.ge(0))).all()
    assert calendar.loc[~closed,"signal_date"].isna().all()
    assert (calendar.loc[calendar.signal_date.notna(),"as_of"]==calendar.signal_date.dropna()).all()
    assert len(calendar.loc[closed & calendar.drawdown_pct.le(-5)])==len(EXPECTED)
    panel=read("paths")
    assert len(panel)==77*4*9 and not panel.duplicated(["year","asset","horizon"]).any()
    pd.testing.assert_frame_equal(panel.loc[panel.peak_any].reset_index(drop=True),read("events"))
    monitor=panel.loc[panel.status=="pending"]
    assert monitor.year.eq(2026).all() and monitor.dec_end.eq("2026-12-30").all()
    assert monitor[["signal_date","jan_start","jan_end","result"]].isna().all().all()
    data=panel.loc[panel.status=="closed"].copy()
    assert (pd.to_datetime(data.jan_end).dt.year==data.year+1).all()
    assert (pd.to_datetime(data.jan_end).dt.month==1).all()
    assert (pd.to_datetime(data.dec_end).dt.year==data.year).all()
    assert data.loc[data.horizon!="J5_J10","jan_start"].equals(data.loc[data.horizon!="J5_J10","dec_end"])
    for h,k in [("J5",5),("J10",10),("J5_J10",5)]:
        assert data.loc[data.horizon==h,"n_sessions"].eq(k).all()
    assert pd.to_datetime(data.loc[data.horizon=="Jan14","jan_end"]).dt.day.le(14).all()
    for asset in ["SPX","SMB","Low - high momentum"]:
        x=data.loc[data.asset==asset].pivot(index="year",columns="horizon",values="result")
        assert x.notna().all().all()
        combined=x.J5+x.J5_J10+(x.J5*x.J5_J10/100 if asset=="SPX" else 0)
        np.testing.assert_allclose(combined,x.J10,atol=2e-9)
    bad=data.loc[(data.asset=="Equal - cap") & (data.year==2018) & (data.horizon=="J10")]
    assert len(bad)==1 and bad.result.isna().all() and bad.dec.isna().all()
    tests=read("tests")
    assert len(tests)==180 and tests.tested_cells.eq(180).all()
    check_summary(data,tests,False)
    check_summary(data,read("splits"),True)
    audit=read("audit",keep_default_na=False).set_index("asset")
    stocks=read("stock_sources",keep_default_na=False)
    assert len(stocks)==1306 and stocks.dec2026_member.sum()==503
    for d in pd.date_range("2026-12-22","2026-12-30"):
        field=d.date().isoformat()
        if d.day in (25,26,27):
            assert stocks[field].eq("closed").all() and audit[field].eq("closed").all()
        else:
            assert pd.to_numeric(stocks.loc[stocks.dec2026_member,field]).gt(0).all()
            assert pd.to_numeric(audit.drop(["SMB","Mom"])[field]).gt(0).all()
            assert audit.loc[["SMB","Mom"],field].eq("unavailable").all()
    for b in read("baskets",keep_default_na=False).itertuples():
        combined=b.low_tickers_ascending.split()+b.high_tickers_ascending.split()
        assert len(set(combined))==b.per_leg*2 and b.per_leg==b.eligible//5
        assert b.sort_from<b.sort_to and b.roster_date<=b.sort_to
        assert not set(combined).intersection(b.unavailable.split()+b.identity_exclusions.split())
        assert b.eligible+len(b.unavailable.split())+len(b.identity_exclusions.split())==b.members
    print("PASS 77 formation years, 11 complete episodes, 9 outcomes, 4 clocks, 180 tests, all splits and holiday checks.")


def check_raw():
    from common import CACHE, NY
    from t08_stocks import STORE, TICKERS
    from t08_study import inputs
    for r in read("sources").itertuples():
        assert sha256((CACHE/r.file).read_bytes()).hexdigest()==r.sha256
    px=inputs()
    sp=px["SPX"]
    for r in read("calendar").itertuples():
        allp=sp.loc[r.nov:r.as_of]
        worst=min(allp.iloc[j]/allp.iloc[i]-1 for j in range(1,len(allp)) for i in range(j+1))
        assert abs(100*worst-r.drawdown_pct)<1e-8
        if r.status=="closed":
            jan=sp.loc[f"{r.year+1}-01"].index
            assert (jan[4],jan[9],jan[jan.day<=14][-1])==tuple(map(pd.Timestamp,(r.j5,r.j10,r.jan14)))
    for r in read("paths").query("status=='closed'").itertuples():
        if r.asset in ("Low - high momentum","SMB"):
            raw=-px["Mom"] if r.asset=="Low - high momentum" else px["SMB"]
            result=raw.loc[pd.Timestamp(r.jan_start)+pd.Timedelta(days=1):r.jan_end].sum()
            assert abs(result-r.result)<1e-7
        if r.asset=="SPX":
            result=100*(sp.loc[r.jan_end]/sp.loc[r.jan_start]-1)
            assert abs(result-r.result)<1e-7
    roster=pd.read_csv(CACHE/("t08_sp500_"+TICKERS),index_col=0).sort_index()
    stocks={}
    for r in read("stock_sources",keep_default_na=False).itertuples():
        if r.status!="observed":
            continue
        body=(STORE/(r.vendor+".json")).read_bytes()
        assert sha256(body).hexdigest()==r.sha256
        item,=json.loads(body)["chart"]["result"]
        dates=pd.to_datetime(item["timestamp"],unit="s",utc=True).tz_convert(NY).tz_localize(None).normalize()
        stocks[r.ticker]=pd.Series(item["indicators"]["adjclose"][0]["adjclose"],index=dates)
    quotes=pd.DataFrame(stocks).reindex(sp.loc["1995-12":].index)
    panel=read("paths").query("asset=='Calendar losers - winners'")
    for b in read("baskets",keep_default_na=False).itertuples():
        ids=sorted(set(roster.loc[:b.sort_to].iloc[-1].tickers.split(","))-set(b.identity_exclusions.split()))
        hist=quotes.loc[b.sort_from:b.sort_to].reindex(columns=ids)
        ok=(hist>0).all()
        annual=hist.iloc[-1,ok.values]/hist.iloc[0,ok.values]
        ordered=sorted(annual.index,key=lambda s:(annual[s],s))
        picks=[ordered[:b.per_leg],ordered[-b.per_leg:]]
        assert picks==[b.low_tickers_ascending.split(),b.high_tickers_ascending.split()]
        assert len(ordered)==b.eligible
        for r in panel.loc[panel.year==b.year].itertuples():
            legs=[]
            for group in picks:
                raw=quotes.loc[b.sort_to:r.jan_end,group]
                assert raw.notna().all().all()
                scale=raw.loc[b.sort_to]
                legs.append((raw.loc[r.jan_end]/scale).sum()/(raw.loc[r.jan_start]/scale).sum())
            assert abs((legs[0]-legs[1])*100-r.result)<1e-7
    print("PASS raw source hashes, exhaustive drawdowns, factor sums and constituent rankings and returns.")


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--raw",action="store_true")
    args=p.parse_args()
    check_ledgers()
    if args.raw:
        check_raw()
