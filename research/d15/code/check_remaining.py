"""Offline reconstruction of the short-window and year-turn highlights from itemized records."""
from pathlib import Path

import numpy as np
import pandas as pd


D = Path(__file__).resolve().parents[1]
CUT = "2026-12-28"


def rows(stem):
    return pd.read_csv(D / (stem+".csv"))


def china():
    ev = rows("t08_events")
    assert ev.id.is_unique and len(ev)==130 and ev.date.max()==CUT
    assert ev["first"].le(ev.core).all()
    a = rows("t08_audit")
    assert a.year.tolist()==list(range(2015,2027))
    assert a.loc[a.year.between(2022,2025),"items"].eq(0).all()
    paths = rows("t08_paths").merge(ev[["id","first"]],on="id",validate="many_to_one")
    assert not paths.duplicated(["asset","id"]).any()
    counts = rows("t08_summary")
    for row in counts[counts.condition.isin(["first","all ledger"])].itertuples():
        take=paths.asset.eq(row.asset)
        if row.condition == "first":
            take &= paths["first"]
        window = paths[take].drop_duplicates("day")[row.window].dropna()
        assert (len(window),window.lt(0).sum())==(row.n,row.lower), row
        if len(window):
            assert np.isclose(window.median(),row.median,atol=1e-5)
    c = paths[paths.asset.eq("CGB10") & paths["first"]].drop_duplicates("day")
    assert c.D2.count()==41 and c.D2.lt(0).sum()==14
    yield_data=rows("t08_low").dropna(subset=["level"])
    last=yield_data.iloc[-1]
    assert last.date==CUT and last.low==1 and last.level==1.9337
    assert yield_data[yield_data.level.lt(last.level)].date.iloc[-1]=="2025-07-22"
    low=rows("t08_low_paths").query("asset == 'CGB30'")
    assert low.second.count()==115 and low.second.lt(0).sum()==62
    mark=rows("t08_availability").set_index("asset")
    assert list(mark.columns[-7:])==list(pd.date_range(end=CUT,periods=7).strftime("%Y-%m-%d"))
    assert mark[mark[CUT]=="unknown"].index.tolist()==["FR007"]
    assert rows("t08_nearest").groupby("asset").size().eq(5).all()
    cash=rows("market_liquidity")
    op=rows("market_operations")
    assert cash.id.tolist()==ev.id.tolist() and cash.reported.count()==58
    for r in cash.itertuples():
        delay=(pd.to_datetime(op.reported)-pd.Timestamp(r.asia_day)).dt.days
        leads=op.loc[delay.between(0,20),"reported"]
        if not len(leads):
            assert pd.isna(r.reported)
        else:
            assert r.reported==leads.min()
            lag=(pd.Timestamp(r.reported)-pd.Timestamp(r.asia_day)).days
            assert lag==(r.to_dec31_days+r.from_dec31_days if pd.isna(r.lag_calendar) else r.lag_calendar)
    assert (cash.iloc[-1].gross_bn,cash.iloc[-1].net_bn)==(56,38)
    timing=rows("t08_timing")
    t=timing[timing.asset.eq("CGB10") & timing["first"] & timing.offset.notna() &
             timing.cross.eq(False)].drop_duplicates("day")
    assert (len(t),pd.to_datetime(t.first_lower).lt(pd.to_datetime(t.cash_close)).sum())==(17,8)


def spain():
    r=rows("t10_events")
    assert r.period.tolist()==list(pd.period_range("2011-03","2026-11",freq="M").astype(str))
    surveyed=r.dropna(subset=["consensus"])
    assert len(surveyed)==187
    gap=surveyed.actual-surveyed.consensus
    np.testing.assert_allclose(gap,surveyed.gap,atol=1e-7)
    expected=gap/gap.shift().expanding(min_periods=12).std()
    np.testing.assert_allclose(expected,surveyed.z,equal_nan=True,atol=1e-7)
    fx=rows("t10_paths").query("asset=='EURUSD'")
    assert set(fx.period)==set(surveyed.period)
    assert (fx.solo.sum(),fx["first"].sum(),fx.strict.sum())==(62,33,31)
    assert fx[["m30","m60","C0"]].notna().all().all()
    assert fx.loc[fx.C2.isna(),"period"].tolist()==["2016-12"]
    solo=fx[fx.solo]
    for subset,hits,n in [(solo,33,62),(solo[solo.gap.ge(0.2)],11,21),(solo[solo.ordinary],15,26)]:
        assert (subset.m60.gt(0).sum(),len(subset))==(hits,n)
    through=solo[solo.m60.ne(0)].dropna(subset=["through_de60"])
    assert through.lag.between(0,2).all()
    assert (len(through),through.m60.mul(through.through_de60).gt(0).sum())==(24,15)
    a=rows("t10_turn")
    assert a.date.str[:4].astype(int).tolist()==list(range(2007,2026))
    np.testing.assert_allclose(a.first_bp+a.second_bp,a.C0_C2,atol=2e-5,equal_nan=True)
    holiday=fx[fx["first"] & fx.holiday].dropna(subset=["C2"])
    assert holiday.date.tolist()==a.loc[a["first"].eq(True)&a.C0_C2.notna(),"date"].tolist()
    assert (len(holiday),holiday.C2.lt(holiday.C0).sum(),holiday.gap.gt(0).sum())==(9,9,4)
    for panel,counts in [(a,(10,14,13,18,14,18)),(a[a["first"].eq(True)],(5,7,8,9,9,9))]:
        dec=panel.loc[panel.dec_sessions.gt(0),"first_bp"]
        jan=panel.second_bp
        full=panel.C0_C2
        assert (dec.lt(0).sum(),dec.count(),jan.lt(0).sum(),jan.count(),full.lt(0).sum(),full.count())==counts
    nearest=rows("t10_nearest")
    assert (nearest.pre_date<nearest.date).all()
    assert nearest.groupby(["asset","pool"]).size().eq(5).all()



def singapore():
    p=rows("t09_roster")
    assert len(p)==41 and p.date.is_unique and p.off_cycle.sum()==3
    joint=rows("t09_joint")
    assert joint.date.tolist()==p.date.tolist()
    score=joint.stance.map({"tighten":1,"unchanged":0,"ease":-1})
    assert score.notna().all() and score.eq(0).sum()==22 and score.gt(0).sum()==11
    sign=np.sign(joint.SGS2)
    assert [int((np.sign(joint[k]).eq(score) & score.ne(0)).sum())
            for k in ["SGS2","SG-US","US2 matched"]]==[17,8,14]
    assert (sign.gt(0).sum(),(sign.gt(0)&score.eq(0)).sum())==(23,12)
    assert sign.where(joint.SGS2.abs().gt(5),0).eq(score).sum()==22
    assert (joint["US2 matched"]*joint.SGS2<0).sum()==8
    current=rows("t09_current").set_index("asset")
    assert current.loc["SGS2","prior_level"]==2.08 and current.loc["SGS2","prior"]==CUT
    match=joint.SGS2.gt(0)&joint["SG-US"].lt(0)&joint.Basket.gt(0)
    assert match.equals(joint.same_as_current)
    assert score[match].value_counts().to_dict()=={1:5,0:4}
    for _,x in rows("t09_events").groupby("asset"):
        assert x.date.is_unique and len(x)==41 and x.prior.lt(x.date).all()
    assert rows("t09_nearest").groupby("asset").size().eq(5).all()
    assert np.isclose(rows("t09_weights").normalised.sum(),1)
    a=rows("t09_turn")
    assert (a.start<=a.december).all()
    assert (a.december<a.end).all()
    r=a[a.asset.isin(["SGS2","SG-US","SG-US early","US2 matched"])]
    np.testing.assert_allclose(r.leg1+r.leg2,r.whole,atol=1e-5,equal_nan=True)


def new_year():
    grid=rows("t11_ny_months")
    assert len(grid)==52*12+1 and grid.iloc[-1].observed==0 and not grid.duplicated(["year","month"]).any()
    assert (grid.prior<grid["first"]).all() and (grid["first"]<grid.fifth).all()
    original=rows("t11_outcomes")
    assert original.loc[original.year==2026,"rest_year"].isna().all()
    labels=["asset","rule","n_days","month"]
    monthly=rows("t11_months")
    for window in ["rest_month","rest_year","after_month"]:
        x=original.dropna(subset=["opening",window])
        x=x[x.opening.ne(0)]
        v=x.assign(hit=x.opening.mul(x[window]).gt(0),up=x[window].gt(0),down=x[window].lt(0))
        comp=v.groupby(labels).agg(n=("year","size"),hit=("hit","sum"),up=("up","sum"),down=("down","sum"))
        target=monthly[monthly.window.eq(window)].set_index(labels)
        assert comp.index.is_unique and target.index.is_unique
        check=comp.reindex(target.index,fill_value=0)
        np.testing.assert_equal(check.to_numpy(),target[["n","hit","up","down"]].to_numpy())
        assert check[["up","down"]].max(axis=1).eq(target.drift).all()
    v=monthly[monthly.window.eq("rest_year") & monthly.rule.eq("US")]
    jan=v[v.month.eq(1)]
    rest=v[v.month.ne(1)]
    assert (len(jan),len(rest),jan.hit.gt(jan.drift).sum(),rest.hit.gt(rest.drift).sum())==(18,198,1,40)
    a=jan[jan.asset.eq("SPX") & jan.n_days.eq(5)].iloc[0]
    assert (a.n,a.hit,a.up,a.down_signal,a.down_and_down)==(51,30,37,19,6)
    q=rows("t11_january")
    assert q.signal.gt(q.prior).all()
    assert q.month.eq(1).all()
    assert set(q.asset)=={"DXY","SPX","KOSPI","NKY","HSCEI","UST10","USDJPY","Gold","Brent"}


def list_actions():
    led=rows("t12_ledger")
    assert len(led)==24 and led.case.is_unique and led.reported.max()==CUT
    assert led.observed_return_to_list.eq("same day, new record").sum()==1
    hist=led[led.batch.ne("C")]
    assert hist.batch.nunique()==8 and len(hist)==23
    r=rows("t12_reactions")
    assert r.loc[r.pending,["D0","D1","D2"]].isna().all().all()
    assert r.loc[r.pending,"date"].gt(CUT).all()
    assert r.loc[~r.pending,"date"].le(CUT).all()
    firms=r[~r.pending & r.role.eq("issuer")]
    assert len(firms)==14 and firms.batch.nunique()==8
    assert firms.loc[firms.D0.lt(0),"symbol"].tolist()==["HSAI"]
    assert firms.loc[firms.w21.le(0),"D0"].gt(0).sum()==10
    for horizon,n in [("D0",13),("D1",10),("D2",11)]:
        assert firms[horizon].gt(0).sum()==n
        assert firms[horizon+"_date"].le(CUT).all()
        raw=rows("t12_dates").query("metric=='raw'")
        rates=raw[raw.horizon.eq(horizon)].set_index("batch")
        means=firms.groupby("batch")[horizon].mean().reindex(rates.index)
        np.testing.assert_allclose(means,rates.observed_pct,atol=1e-5)
        assert means.gt(0).sum()==7
    net=rows("t12_dates").query("metric=='less domestic index' and horizon=='D0'")
    assert net.observed_pct.gt(0).sum()==6 and len(net)==8
    assert (net.base_up.sum(),net.base_n.sum())==(4991,10711)
    assert rows("list_id_changes").outcome.ne("review").all()


if __name__=="__main__":
    china()
    singapore()
    spain()
    new_year()
    list_actions()
    print("T08–12 individual counts, calendars, comparisons, controls and split legs passed")
