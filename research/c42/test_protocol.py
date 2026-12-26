"""Offline synthetic tests. They never load market observations or any fitted result."""
from pathlib import Path
import sys
from types import SimpleNamespace
import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

from cards import card
from design import lag_direction
from events import convert, french_budget, news_kind
from inference import bh, find_matches, grade, offsets, rotation, tail
from labels import fit, KEYS
from name_day import CLASS, NAMES, factors, name_day, normalize
from panel import COL, MARKETS, NY, clock, observations, paths
from score import collapse

EXAMPLES = {
    "growth": dict(US10Y=1.4, SPX=.5, RUT=.4, COPPER=.5),
    "inflation": dict(US10Y=.6, WTI=1.3, SPX=-.4, US5Y=.7),
    "central_bank": dict(US2Y=1.5, NDX=-1., GOLD=-.2, US10Y=.1),
    "term_premium": dict(US30Y=1.4, US2Y=.1, US10Y=.7, GOLD=.3),
    "risk_aversion": dict(SPX=-1.6,VIX=.8,USDJPY=-.4,AUDUSD=-.2),
    "dollar_funding": dict(USDJPY=1., USDCHF=1.1, USDCAD=1., EURUSD=-1.,
                           GBPUSD=-1., USDZAR=.7, USDMXN=1.1, SPX=-.3),
    "energy_supply": dict(BRENT=1.3, SPX=-.5, USDNOK=-.3, USDCAD=-.3),
    "china": dict(HSI=1.2, AUDUSD=.5, USDCNH=-.3, USDSGD=-.4),
    "ai_chips": dict(NDX=1.5, RUT=.6, TAIEX=.4, KOSPI=.3),
}


@pytest.mark.parametrize("n", NAMES)
@pytest.mark.parametrize("side", [1,-1])
def test_names_and_both_polarities(n,side):
    z = {k:v*side for k,v in EXAMPLES[n].items()}
    r = name_day(z, standardized=True)
    assert r["name"]==n and r["polarity"]==side
    assert r["runner_up"] != n
    assert r["leader"] in z and r["leader"] in r["deciding_z"]
    assert r == name_day(z|dict(NEWS=6,REAL10=-200), standardized=True)


def test_scale_and_latest_day_only():
    rows = [dict(SPX=10.,US10Y=1.,RUT=12.,COPPER=8.,USDMYR=0.) for _ in range(21)]
    rows.append(dict(SPX=13.,US10Y=2.,RUT=12.,COPPER=12.,USDMYR=10.))
    assert name_day(rows)["name"]=="growth"
    assert name_day(pd.DataFrame(rows))==name_day(rows)
    assert name_day(rows[1:])["name"]=="unnamed"
    assert normalize(rows)["USDMYR"]==2.
    assert normalize(rows)["SPX"]==pytest.approx(13/12.533)
    assert normalize([{"SPX":100000}] + rows) == normalize(rows)
    assert name_day([])["leader"] is None and len(CLASS)==56


def test_abstain_and_boundaries():
    z = dict(US10Y=1., SPX=.35, RUT=.1, COPPER=.1)
    assert name_day(z, standardized=True)["name"]=="growth"
    for m in ("US10Y","RUT","SPX"):
        r = name_day(z|{m:z[m]-.001}, standardized=True)
        assert r["name"]=="unnamed" and r["runner_up"]=="growth"
    assert name_day({"SPX":np.nan}, standardized=True)["leader"] is None
    assert "USD" not in factors(dict(EURUSD=.3, USDJPY=1, AUDUSD=.2))[0]
    assert lag_direction("growth","USDKRW")==-1
    assert lag_direction("risk_aversion","USDKRW")==1
    assert lag_direction("central_bank","DE10Y")==1


def mock_bars():
    days = pd.bdate_range("2016-02-01",periods=72)
    return pd.DataFrame(dict(close=np.arange(72,dtype=float)+100., segment=1,
                             prev_adjust=0., zone=NY, cut="17:00",pub_cut="17:00",lag=0,
                             fx_ny=1,age_hours=0), index=days)


def test_clock_and_gaps():
    t = clock(pd.to_datetime(["2016-03-11","2016-03-14"]), "17:00", NY)
    assert t.hour.tolist()==[22,21]
    a = mock_bars()
    a.loc[a.index[40],["fx_ny","age_hours"]]=[0,1]
    a = a.drop(a.index[45])
    obs = observations("USDINR",a,5.)
    assert obs.move.iloc[[40,41,45]].isna().all()
    obs = observations("DE10Y",a.assign(lag=1),.5)
    assert obs.feature.isna().all() and obs.z.notna().any()
    assert obs.scale.iloc[22]==pytest.approx(1.2533)
    assert np.isnan(obs.scale.iloc[21])


def test_rolling_no_lookahead():
    a = mock_bars()
    b = observations("US2Y",a,.5)
    a.loc[a.index[22]:,"close"] += 99.
    c = observations("US2Y",a,.5)
    assert b.scale.iloc[22]==c.scale.iloc[22]
    assert c.z.iloc[22]==pytest.approx(100/1.2533)
    assert c.scale.iloc[23] > b.scale.iloc[23]


def test_omitted_and_verified_switch():
    a = mock_bars()
    a.loc[a.index[31]:,"close"] += 10.
    a.loc[a.index[31],"prev_adjust"]=10.
    obs = observations("WTI",a,2.)
    assert obs.move.iloc[31]==pytest.approx(1e4 / 140.)
    a.loc[a.index[31]:,"segment"]=2
    x = observations("WTI",a,2.)
    assert np.isnan(x.move.iloc[31]) and np.isnan(paths(x,5)[0].iloc[28])
    assert np.isfinite(paths(x,5)[0].iloc[32])


def test_native_horizon_era_and_entry():
    a = mock_bars()
    a.index = pd.bdate_range("2018-11-01",periods=len(a))
    a.loc[a.index[26]:,"close"]+=5
    b = observations("US10Y",a,.5)
    assert paths(b,1)[0].iloc[25]==pytest.approx(6/1.2533)
    assert paths(b,1,1)[0].iloc[25]==pytest.approx(1/1.2533)
    assert np.isnan(paths(b,20)[0].iloc[30])


def test_events_are_separate():
    assert news_kind(9,"new chip licence")==("ai_chips","chip_limits")
    assert news_kind(9,"tariff")==("china","c33_9")
    assert news_kind(12,"FX intervention")[0]==""
    assert french_budget({"uid":"VTANR5L17V519","t":"motion","k":"censure"})
    assert not french_budget({"uid":"other","k":"autre","t":"un article du projet de loi de finances"})
    assert convert("2024-01-01","23:59","Europe/Paris").hour==22


def test_cluster_fit_deterministic():
    x = np.random.default_rng(12).normal(size=(300,len(KEYS)))
    a,b,c = fit(x,x[:,1]>0)
    d,e,f = fit(x,x[:,1]>0)
    assert np.array_equal(a,d) and (b,c)==(e,f) and len(a)==18


def test_matches_are_prior_and_era_specific():
    x = np.array([1.,-.9,1.02,1.05,1.05,1.01,1.08,1.,1.,1.])
    ix = [4,5,7,9]
    clock_end = np.arange(len(x))+1
    m = find_matches(5,ix,np.ones(len(x)),clock_end,x)
    assert m.tolist()==[2,-1,5,7]
    lag = np.zeros(len(x))
    lag[2] = .99
    assert find_matches(5,ix,np.ones(len(x)),clock_end,x,lag)[0]==0
    m = find_matches(5,[4],np.ones(len(x)),clock_end,x+np.array([2,0,2,0,0,0,0,0,0,0]))
    assert m[0]==-1


def test_rotation_preserves_date_clusters():
    y = np.array([[1.,2.,4.,8.,3.,2.,1.,5.],[2.,3.,1.,2.,np.nan,5.,4.,3.]])
    cases = np.array([[2,0,0],[2,0,1],[3,1,0],[7,6,1]],np.int32)
    s = np.array([[0,0],[1,1],[2,3],[3,2]],np.int32)
    vals,ns = rotation(y,cases,4,s)
    assert vals[0,0]==pytest.approx(((3-1)/2+6)/2)
    assert ns[0].tolist()==[2,1,3] and ns[1,1]==0
    for j, (a,b) in enumerate(s):
        moved = np.column_stack([np.roll(y[:,:4],-a,axis=1),np.roll(y[:,4:],-b,axis=1)])
        t,ctrl,k = cases.T
        _, delta = collapse(t,moved[k,t]-moved[k,ctrl])
        assert vals[j,2]==pytest.approx(delta.mean())
    d = offsets(200,123)
    assert d.shape==(2000,2) and np.array_equal(d,offsets(200,123))
    assert (d>0).all() and (d < [123,77]).all()


def test_fdr_and_grading():
    np.testing.assert_allclose(bh([.04,.02,.5,.001]),[.04*4/3,.04,.5,.004])
    assert tail(2.,np.array([-2.,0.,np.nan,1.]))==pytest.approx(.6)
    r=dict(early_n=25,late_n=12,early_q=.05,early_edge=.3,late_edge=.1,early_value=.4,late_value=.3,
           early_hurdle=0.,late_hurdle=0.)
    assert grade(r)[0]=="A"
    assert grade(r|dict(early_q=.4))[0]=="B"
    assert grade(r|dict(late_n=9))[0]=="C"
    assert grade(r|dict(late_edge=-.1))[0]=="D"


def test_card_excludes_future_analogues():
    n = 50
    days = pd.bdate_range("2017-05-01",periods=n)
    x = np.ones((n,len(MARKETS)))
    r = name_day(EXAMPLES["growth"], standardized=True)
    z = SimpleNamespace(z=x,rows=[r]*n,active=np.ones(n,bool), name=np.full(n,"growth"),
                        side=np.ones(n,int))
    p = SimpleNamespace(n=n,days=days,cut=clock(days,"18:30",NY),bp=x,cost=x*.1,
                        known={h:np.arange(n)[:,None]+x*h for h in (5,20)},
                        y={h:x.copy() for h in (5,20)})
    c = card(p,z,26)
    assert c["following"]["20"]["like"]["n"]==7
    p.y[20][7:]=9000.
    assert c==card(p,z,26)


def test_next_tokyo_release_is_late_on_same_new_york_date():
    f = mock_bars().assign(zone="Asia/Tokyo",cut="15:00",pub_cut="10:00",lag=1)
    a = observations("JP10Y",f,.5)
    assert (a.pub.dt.tz_convert(NY).dt.date == a.index.date).all()
    assert (a.pub > clock(a.index,"18:30",NY)).all()
    assert a.feature.isna().all()
