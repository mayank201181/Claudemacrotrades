"""Offline edge cases. No fitted data, real quotes or real test outcomes in this file."""
import datetime as dt
import json
import math

import numpy as np
import pandas as pd
import pytest

from .build_flows_stats import emit, historical, compact_response, payload
from .calendars import jp_estimate, published, flags
from .continuation import episodes, flow_path
from .currency import moving_marks
from .inference import bh, cluster, dates_weight, Placebo, grade, slope_hac
from .match import nearest, design, confirmed_flips, absorption, group, KR, TW, KOREA, screens
from .observations import Line, past_rank, run_lengths, dashboard_lines
from .prices import days, date_label, normal, Tape, BOUNDARY, YEAR, GRID
from .study import evaluate
from asiaflows import build


def cal(n=500):
    return pd.bdate_range("2016-01-04", periods=n)


def fake(k="KOSPI", n=500, *, index=None, values=None, source=None, clock=None, stale=0):
    index = cal(n) if index is None else index
    x = np.arange(len(index))
    v = np.exp(.003*np.sin(x/4) + .0002*x) if values is None else values
    f = pd.DataFrame(dict(close=v, source="test" if source is None else source,
                          clock="NY17" if clock is None else clock, stale=stale), index=index)
    return Tape(k, f, .1)


def line(k=KR, n=500, observations=None):
    idx = cal(n)
    rng = np.random.default_rng(1931)
    flow = rng.normal(size=n) if observations is None else observations
    df = pd.DataFrame(dict(known=idx,flow=flow,converted_at=idx), index=idx)
    return Line(k, "KR", "daily", "kospi", 1, df)


def test_ranks_are_historical_midranks():
    rank, count = past_rank([1.,1.,np.nan,2.,0.,1.])
    assert count.tolist() == [0,1,2,2,3,4]
    np.testing.assert_allclose(rank, [np.nan,50,np.nan,100,0,50], equal_nan=True)
    np.testing.assert_allclose(past_rank([1.,1.,np.nan,2.,0.,1.,1e5])[0][:-1],rank)


def test_streak_break_and_first_against():
    r = run_lengths([-1]*6+[1,1,0,-1,np.nan,-1])
    assert r.tolist() == [-1,-2,-3,-4,-5,-6,1,2,0,-1,0,-1]
    assert np.flatnonzero(confirmed_flips(r,5,"sell")).tolist() == [6]
    assert not confirmed_flips(r,10,"sell").any()


def test_missing_rolling_and_open_run():
    obs = [1]*7 + [np.nan] + [-1]*5
    f = line(n=13,observations=obs)
    w = f.window(5)
    assert w.total.iloc[7:12].isna().all()
    assert w.total.iat[-1] == -5
    d = design(f,1,{"KOSPI":fake()})
    assert [a["ending"] for a in episodes(d)] == ["gap","open"]


def test_clock_guards():
    assert published("nsdl",dt.date(2024,1,5),dt.date(2024,1,8)) == dt.date(2024,1,8)
    assert published("ph",dt.date(2026,12,21)) == dt.date(2026,12,25)
    assert published("ksd",dt.date(2026,11,26)) == dt.date(2026,12,1)
    assert jp_estimate(dt.date(2026,12,19)) == dt.date(2026,12,24)
    assert jp_estimate(dt.date(2026,12,26)) >= dt.date(2027,1,7)
    with pytest.raises(ValueError):
        published("nsdl",dt.date(2024,1,8),dt.date(2024,1,8))


def test_implementation_close_and_proxy():
    labels = pd.to_datetime(["2024-11-25","2024-11-29","2006-05-29","2016-04-04"])
    x = flags("KR",labels)
    assert x.msci.tolist() == [True,False,True,False]
    assert x.msci_proxy.tolist() == [False,False,True,False]
    assert x.dividend.tolist() == [False,False,False,True]


def test_normal_is_prior_and_floor_is_binding():
    x = np.r_[np.ones(21),100.,1.]
    y = normal(x,np.zeros(len(x)),.05)
    assert np.isnan(y[:21]).all()
    assert y[21] == pytest.approx(1.2533)
    assert y[22] == pytest.approx(1.2533*120/21)
    assert normal(np.zeros(len(x)),np.zeros(len(x)),.25)[-1] == .25
    assert group([0,.25,-.26,2,-2]).tolist() == [0,0,-1,2,-2]


def test_two_sided_observed_gap_and_breaks():
    dates = cal(60)
    t = fake(index=dates, source=["a"]*30+["b"]*30)
    assert np.isnan(t.change[30])
    assert np.isnan(t.z[51])
    assert np.isfinite(t.z[52])
    assert np.isnan(t.future(5).obs[t.d[26]])
    bad = fake(index=dates.delete(slice(26,35)))
    assert np.isnan(bad.change[26])


def test_first_later_close_and_unknown_terminal():
    t=fake(n=100)
    a=t.d[4]
    path=t.future(5)
    assert path.entry[a] == t.d[5]
    assert path.exit[a] == t.d[10]
    assert path.obs[a] == pytest.approx(100*math.log(t.c[10]/t.c[5]))
    assert path.exit[a] > path.entry[a] > a
    assert np.isnan(path.obs[t.d[-5]])
    assert date_label(t.d[1]) == str(cal(2)[1].date())


def test_currency_positive_local_london_removed_unchanged_terminal_marked():
    fx = fake("USDKRW",n=100,clock=["LON00_proxy"]*4+["NY17"]*96,
              values=np.arange(100)+100, stale=[0]*7+[1]+[0]*92)
    assert len(fx.d)==96
    assert fx.change[1] < 0
    assert not fx.future(5).fresh[fx.d[0]]
    assert fx.future(5).fresh[fx.d[4]]
    assert moving_marks(fx,"daily")[fx.d[1]] == pytest.approx(fx.change[1])


def test_rate_is_bp_and_negative_front_allowed():
    a = fake("JP10Y",n=50,values=np.arange(50)-25)
    assert a.change[-1] == 1
    x=fake("WTI",n=60,values=np.arange(60)-10)
    assert x.change[10]==100


def test_controls_are_known_only_and_same_era():
    dates=np.array([100,200,400,401,402,460,550,BOUNDARY])
    x=np.array([1.1,.98,.99,-.99,1.9,1.,2.,1.])
    ordinary=np.array([True,True,True,True,True,False,False,False])
    choose=~ordinary
    a=nearest(dates,dates-40,x,ordinary,choose)
    assert a[5]==2
    assert a[6]==-1 and a[7]==-1
    a=nearest(dates,dates-70,x,ordinary,choose)
    assert a[5]==1
    a=nearest(dates,dates-40,x,ordinary,choose,np.array([.9,1.,-1.,1.,1.,1.,1.,1.]))
    assert a[5]==1


def test_no_time_leak_when_prices_or_future_flows_change():
    a=line()
    b=line()
    b.frame.iloc[380:,0]=b.frame.index[380:]
    b.frame.iloc[380:,1]=2e6
    t=fake()
    altered=t.c.copy()
    altered[380:]*=4
    d=design(a,20,{"KOSPI":t})
    e=design(b,20,{"KOSPI":fake(values=altered)})
    for left,right in ((d.rank,e.rank),(d.matches,e.matches),(d.reference,e.reference)):
        np.testing.assert_allclose(left[:380],right[:380],equal_nan=True)


def test_old_ordinary_match_must_have_finished():
    k=fake()
    d=design(line(),1,{"KOSPI":k})
    m=d.matches
    i=np.flatnonzero(m>=0)
    assert (d.gate[i]-d.gate[m[i]]>=45).all()
    assert (d.gate[m[i]]<d.begin[i]).all()
    assert (np.abs(d.reference[i]-d.reference[m[i]])<=.5).all()
    assert (d.ordinary[m[i]]).all()


def test_sum_absorbed_by_other_includes_residual():
    base = [-100.,-100.,-100.,100.,-100.]
    lines = {k:design(line(k,n=5,observations=v),1,{}) for k,v in
             zip((KR,*KOREA),(base,[59,35,40,-20,80],[30,51,40,-70,90]))}
    vals=absorption(lines[KR],{(k,1):v for k,v in lines.items()})
    assert vals["who"].tolist()==["retail","institution","split_or_other","institution","institution"]
    assert vals["other"].tolist()==[11,14,20,-10,-70]


def test_tab_signed_rank_and_ties():
    assert historical(np.array([-1,-3,np.nan,-3])).tolist()==[False,True,False,False]
    assert historical(np.array([6,5,4,5])).tolist()==[True,True,False,False]
    assert historical(np.array([0,1,-1,0])).tolist()==[True,True,True,False]
    assert not historical(np.array([-1,np.nan])).any()


def test_tab_text_shows_paired_median_and_missing_fresh_closes():
    from .build_flows_stats import words
    marks = [40, 0.71, 0.6, 13, -0.0004, 0.4, 0.21, 0.6, 0]
    data = {"20": {"sum": -3500, "after": {"fx": {"5": marks}}}}
    text = words(line(), data)
    assert "13 matched dates" in text and "net sales of at least $3.50bn" in text
    assert "+0.21% versus 0.00%" in text and "no case had fresh New York closes" in text
    marks[8] = 11
    assert "no case" not in words(line(), data)


def test_clustering_and_common_shifts():
    a,b=cluster(np.array([7,7,8]),np.array([1.,3.,6.]))
    np.testing.assert_equal(a,[7,8])
    np.testing.assert_equal(b,[2.,6.])
    np.testing.assert_allclose(dates_weight(np.array([7,7,8]))[1],[.5,.5,1])
    n=Placebo(40)
    assert (YEAR[n.table]==YEAR[:,None]).all()
    assert (n.table[100]==Placebo(40).table[100]).all()
    assert ((n.table[101]-n.table[100])%366==1).all()
    assert n.paired(np.ones(len(GRID)),np.array([1,2,3]),np.array([4,5,6]),0)==(1,40)
    assert n.paired(np.full(len(GRID),np.nan),np.array([1,2,3]),None,1)==(1,0)
    assert n.chance(np.zeros(40),1)==pytest.approx(1/41)


def test_bh_and_two_split_grades():
    np.testing.assert_allclose(bh([.01,.05,.03,np.nan]),[.04,.2/3,.06,1])
    row=dict(n=50,pre_n=25,late_n=25,pre_excess=.1,late_excess=.2,mean=.2,median_difference=.12,
             excess=.15,cost=.05,q=.03,unit="%")
    grade(row)
    assert row["grade"]=="A"
    row["q"]=1
    grade(row)
    assert row["grade"]=="B"
    row["pre_n"]=0
    grade(row)
    assert row["grade"]=="C" and row["read"]
    row.update(pre_n=25,pre_excess=-.1)
    grade(row)
    assert row["grade"]=="D" and row["read"]


def test_slope_and_rotation():
    x=np.arange(10.)
    y=2*x+5
    assert slope_hac(x,y,2)==pytest.approx((2,0))
    assert np.isnan(slope_hac(np.zeros(10),y,1)[0])
    n=Placebo(10)
    stats=n.slope(np.ones(len(GRID)),x,np.arange(10))
    np.testing.assert_allclose(stats,0)


def test_tab_excludes_nonmatured_and_collapses_dates(tmp_path):
    panel={"KOSPI":fake(),"USDKRW":fake("USDKRW"),"KR10":fake("KR10")}
    z=line()
    d=design(z,5,panel,raw_tab=True)
    target=historical(d.amount)
    x=compact_response(d,target,panel["KOSPI"],5,d.gate[250])
    assert x[0] == np.sum(target[:245])
    doc=payload({"built_at":"2017-12-12T13:00:00+00:00"}, {KR:z},panel)
    record=doc["lines"][KR]["windows"]["5"]
    assert record["n"]==target.sum()
    assert len(record["dates"])==min(target.sum(),30)
    assert emit(doc,tmp_path/"out.json")<300000
    assert json.loads((tmp_path/"out.json").read_bytes())==doc
    with pytest.raises(ValueError):
        emit({"body":"y"*300000},tmp_path/"big.json")
    with pytest.raises(ValueError):
        emit({"body":float("nan")},tmp_path/"bad.json")


def test_event_summary_and_flow_clock():
    panel={"KOSPI":fake(),"USDKRW":fake("USDKRW"),"KR10":fake("KR10")}
    d=design(line(),1,panel)
    s=next(screens(d,panel,{}))
    row=evaluate(d,s,panel["KOSPI"],5,Placebo(20),1,[])
    assert row["n"]<=row["raw_n"]<=row["signals"]
    assert 0 < row["p"] <= 1 and row["pre_n"] == row["n"]
    assert row["excess"] == pytest.approx(row["mean"]-row["normal"])
    fwd,exits=flow_path(d,5)
    assert fwd[d.gate[0]] == pytest.approx(d.f.flow.iloc[1:6].sum())
    assert exits[d.gate[0]]==d.gate[5]


def test_raw_state_to_dollars_missing_debt_never_assumed_verified(monkeypatch):
    subset=[x for x in build.SERIES if x["id"] in {KR,"in_fpi_debt","jp_res_bonds"}]
    monkeypatch.setattr(build,"SERIES",subset)
    state={"built_at":"2024-01-31T22:00:00+00:00","raw":{
        "kospi":{"2024-01-02":{"foreign":200},"2024-01-04":{"foreign":-100}},
        "mof":{"2024-01-06":{"res_bonds":300},"2024-01-20":{"res_bonds":-20}},
        "nsdl":{"2024-01-02":{"debt":1,"nsdl_v2":True},"2024-01-03":{"debt":9}}}}
    lines=dashboard_lines(state,{"KRW":{"2024-01-02":1000},"JPY":{"2024-01-04":150}})
    assert lines[KR].frame.flow.iat[0]==20
    assert np.isnan(lines[KR].frame.flow.iat[1])
    assert lines["jp_res_bonds"].frame.flow.iat[0]==200
    assert lines["jp_res_bonds"].frame.flow.isna().sum()==2
    assert np.isnan(lines["in_fpi_debt"].frame.flow.iat[-1])
    assert lines["in_fpi_debt"].frame.known.iat[-1] == pd.Timestamp("2024-01-03")


def test_joint_dates_and_class_deletions():
    from .match import regional
    from .markets.instruments import SHARED
    from .observations import ASIA
    from .study import baskets
    panel={s:fake(s) for s in SHARED}
    use={}
    for k in ASIA:
        l=line(k)
        if k=="ph_foreign":
            l.frame.known += pd.offsets.Week(weekday=4)
        use[k,5]=design(l,5,panel)
    for how in (True,False):
        d=regional(use,5,pair=how)
        assert (d.gate>=d.date).all()
        assert len(d.members)==(2 if how else 6)
        assert np.isfinite(d.rank).sum()>0
    b=baskets(panel,5)
    assert len(b)==6
    assert all(np.isfinite(q.path.obs).sum()>50 for q in b)
    assert all(np.isnan(q.path.obs[0]) for q in b)


def test_control_uses_late_reference_only_after_publication():
    q=line("in_fpi_debt")
    q.market="IN"
    t=fake("IN10")
    t.available += 3
    d=design(q,1,{"IN10": t})
    use=np.isfinite(d.reference)
    assert use.any() and (d.gate[use]>=d.date[use]+3).all()


def test_ksd_residual_not_a_real_print_and_no_fill_on_missing():
    k=line("kr_res_us_equity",n=5,observations=[1,2,3,4,5])
    k.src="ksd"
    k.frame.index=pd.bdate_range("2026-11-24",periods=5)
    a=k.window(3)
    b=k.window(3,raw_tab=True)
    assert np.isnan(a.flow.iat[2]) and a.total.isna().all()
    assert b.flow.iat[2]==3 and b.total.iat[-1]==12


def test_end_of_data_dates_extend_beyond_cut_for_tab_only():
    idx=pd.bdate_range("2027-01-04",periods=60)
    t=fake(index=idx)
    path=t.future(5,through=int(t.d[-1]))
    assert path.entry[t.d[25]]==t.d[26]
    assert date_label(t.d[26])==str(idx[26].date())


def test_annual_rotation_respects_matured_2018_exits():
    from .match import Screen
    from .study import exposures
    k=line(n=900)
    t=fake(n=900)
    d=design(k,1,{"KOSPI":t})
    s=Screen("tail","all","buy",d.date>=BOUNDARY-40,d.matches,10)
    _,raw,_,_=exposures(d,s,t,20)
    assert np.all((d.gate[raw]<BOUNDARY)==(t.future(20).exit[d.gate[raw]]<BOUNDARY))


def test_paired_shift_matches_slow_direct_dates():
    n=Placebo(19)
    y=np.cos(np.arange(len(GRID))*.01)
    a=np.array([111,111,150,164,200])
    b=np.array([1,2,3,4,5])
    def stat(a,b):
        z=y[a]-y[b]
        return np.mean([(z[0]+z[1])/2,*z[2:]])
    obs=stat(a,b)
    stats=[stat(n.table[a,i],n.table[b,i]) for i in range(19)]
    assert n.paired(y,a,b,obs)==(n.chance(np.array(stats),obs),19)


def test_percentile_ordinary_filter_and_independent_gap_handling():
    q=line(n=500)
    q.frame.loc[q.frame.index[20],"flow"]=np.nan
    d=design(q,20,{"KOSPI":fake()})
    assert d.f.flow.isna().sum()==1
    assert d.f.total.isna().sum()==39
    assert np.isnan(d.rank[98])
    assert d.f["past"].iat[99]==60 and np.isfinite(d.rank[99])


def test_resolutions_observe_only_reported_intervening_flow():
    from .continuation import announced, resolves
    q=line("kr_foreign_kosdaq")
    q.frame["known"] += pd.Timedelta(days=2)
    panel={"KOSPI":fake(),"USDKRW":fake("USDKRW")}
    d=design(q,5,panel)
    a=d.date[100]
    z=announced(d, np.minimum(GRID+4,len(GRID)-1))
    want=q.frame.loc[(d.date>a)&(d.gate<=a+4),"flow"]
    assert z[a] == pytest.approx(want.sum())
    assert np.isnan(announced(d,GRID+1)).all()
    rows=resolves({(q.id,5):d},panel,Placebo(13))
    assert len(rows)==8
    for r in rows:
        if r["n"]:
            assert sum(r[k] for k in ("both","neither","fx_only","flow_only")) == pytest.approx(1.)


def test_monthly_change_starts_at_previous_eom():
    t=fake("USDKRW")
    m=moving_marks(t,"monthly")
    d,j=days(["2016-02-29","2016-01-31"])
    assert m[d]==pytest.approx(t.diff(t.d.searchsorted(j,"right")-1,t.d.searchsorted(d,"right")-1))


def test_calendar_removes_every_touch_in_the_window():
    q=line("kr_foreign_kosdaq")
    d=design(q,20,{"KOSPI":fake(),"USDKRW":fake("USDKRW")})
    list(screens(d,{"USDKRW":fake("USDKRW")},{}))
    tagged=d.extra["clear"]["dividend"][0]
    assert tagged[q.frame.index.get_loc("2016-05-10")]
    assert not tagged[q.frame.index.get_loc("2016-06-10")]


def test_negative_tail_is_required_for_divergent_sales():
    q=line("kr_foreign_kosdaq",observations=np.arange(500,0,-1))
    d=design(q,5,{"KOSPI":fake(),"USDKRW":fake("USDKRW")})
    x=list(screens(d,{"USDKRW":fake("USDKRW")},{}))
    assert d.tail("sell",10).any()
    assert not any(s.mask.any() for s in x if s.family=="divergence" and s.direction=="sell")



def test_compact_payload_order_ignores_unrelated_universe():
    multi = {k:fake(k) for k in ("KR10", "USDKRW", "KOSPI")}
    small = {k:multi[k] for k in ("KOSPI","USDKRW","KR10")}
    state = {"built_at":"2017-12-12T13:00:00+00:00"}
    study = {**multi, "N225":fake("N225")}
    flow = {KR:line()}
    assert json.dumps(payload(state, flow, study)) == json.dumps(payload(state,flow,small))


def test_thin_strict_audit_rows_share_the_already_scored_p():
    from .match import Screen
    t=fake("USDKRW")
    d=design(line(),1,{"KOSPI":fake()})
    keep=np.zeros(len(d.gate),dtype=bool)
    keep[np.flatnonzero(d.matches>=0)[:5]]=True
    s=Screen("tail","p10","sell",keep,d.matches,10)
    rows=[]
    r=evaluate(d,s,t,5,Placebo(23),1,rows)
    strict=[a for a in rows if a["sample"]=="strict"]
    assert r["n"]==r["strict_n"]==len(strict)==5
    assert all(a["p"]==r["strict_p"] for a in strict)
