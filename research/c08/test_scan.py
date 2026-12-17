"""Synthetic cases only. These checks run before the calendars are sealed."""
from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from association import conditional, adjust, corr, bootstrap, moments, rotated, shifts, weights
from extremes import normal_tail, longin_solnik, log_likelihood
from leads import monthly
from panel import complete, connected, rng
from tails import align
import turning


def monthly_data():
    dates = pd.date_range("1995-01-01",periods=9,freq="MS")
    x = pd.DataFrame(dict(date=dates,value=[2.,3.,6.,7.,9.,5.,4.,1.,1.],
                          eligible=1,available=dates+pd.Timedelta(days=50),vintage="first"))
    spec = pd.Series(dict(freq="M",transform="level",orientation=1,series="fake",economy="USA"))
    return x,spec


def test_turn_timing():
    x,spec = monthly_data()
    m = monthly(x,spec)
    assert m.direction.tolist()==[0]*6+[-1,0,0]
    assert m.loc[6,"available"]==x.available.iloc[6]
    x.loc[4,"available"]=x.available.iloc[7]
    m = monthly(x,spec)
    assert m.loc[6,"available"]==x.available.iloc[7]
    assert m.loc[6,"usable"]==False and m.loc[7,"usable"]==True
    assert not m.direction.any()


def test_mix_and_launch():
    x,spec = monthly_data()
    x.loc[2,["vintage","eligible"]]=["revised",0]
    m = monthly(x,spec)
    assert not m.eligible.any() and m.usable.sum()==3
    x.loc[2,"vintage"]="prelaunch"
    assert not monthly(x,spec).usable.any()
    assert not monthly(x.drop(index=3),spec).usable.any()


def test_yoy_base_lag_propagates():
    x,spec = monthly_data()
    spec["transform"]="yoy"
    older = x.copy()
    older["date"] -= pd.DateOffset(years=1)
    older["available"] -= pd.DateOffset(years=1)
    older["value"] = 10.
    older.loc[0,"available"] = x.available.iloc[6]+pd.Timedelta(days=1)
    older.loc[0,"eligible"]=0
    r = monthly(pd.concat([x,older]),spec)
    assert r.available.iloc[6]==older.available.iloc[0] and not r.eligible.iloc[6]
    assert r.direction.iloc[6]==-1 and r.eligible.iloc[7]


def test_series_edges_and_paces():
    q = pd.Series([1.,2.,3.,4.,9.],index=pd.period_range("2000-01",periods=5,freq="M"))
    t = pd.Series([0.,2.],index=pd.PeriodIndex(["2000-03","2000-06"],freq="M"))
    z = align(q,"Q",t)
    assert z.x.to_list()==[2.]
    d = pd.date_range("2014-01-01",periods=20)
    obs = connected(d[[0,2,3,12,19]],7)
    assert complete(obs,d[[0,1,12,1]],d[[3,3,19,19]]).tolist()==[True,True,True,False]


def test_alarm_boundaries():
    a = np.array([1000,1050,1820,2400,2810])
    e = np.array([1029,1080,1321,2090,2429,3081])
    assert turning.failed(a,e)==2
    p = np.array([[1110,2091],[1080,2670],[2429,3090]])
    fixed = np.array([1029,1321])
    expected = np.mean([turning.failed(a,np.sort(np.r_[u,fixed])) for u in p])
    assert turning.null_failures(a,fixed,p)==expected
    assert turning.lead_days(np.array([1029,1030,1270,1271]),a[:1]).tolist()==[0,30,270,0]


def test_distinct_uniform_subsets():
    for n,k in ((3,1),(3,2),(5,5),(18,11),(54,48)):
        z = turning.sample_index(rng("subsets"),n,k)
        assert (np.diff(np.sort(z,axis=1),axis=1)>0).all()
        assert z.min()>=0 and z.max()<n
        assert np.max(abs(np.bincount(z.ravel())/len(z)-k/n))<.06


def test_season_and_state():
    dates = pd.date_range("2000-01-01",periods=16,freq="MS")
    support = np.array(["CLI+"]*15+["EQ-"])
    cases = np.isin(np.arange(len(dates)),[0,12,13,15])
    z,free,years,n = turning.random_indices(dates,support,cases,["test"])
    assert free==1 and years==3 and n==1
    for draw in z:
        assert len(set(draw))==4 and 15 in draw and 0 in draw and 12 in draw
        assert (13 in draw) ^ (1 in draw)


@pytest.mark.parametrize("n",[11,48,127,245,4001])
def test_wrap_equivalence(n):
    z = rng("wrap",n)
    x,y = z.normal(size=(2,n))
    mask = x>0
    a = moments(x,y)
    r = rotated(a,mask)
    brute = np.stack([a[np.roll(mask,k)].sum(axis=0) for k in shifts(n)[:30]])
    np.testing.assert_allclose(r[:30],brute,atol=1e-9)


def test_bootstrap_reference():
    z = rng("blocksqa")
    x,y = z.normal(size=(2,503))
    mask = (x>-.1) & (y<1.25)
    x += .4*y
    d = conditional(x,y,mask,20)
    vals = []
    for w in weights(26).astype(int):
        j = np.repeat(np.arange(len(x)),w[np.arange(len(x))//20])
        k = j[mask[j]]
        r = np.corrcoef(x[k],y[k])[0,1]
        f = adjust(r,x[k].var(ddof=1),x[j].var(ddof=1))
        vals.append([r,f,r-np.corrcoef(x[j],y[j])[0,1]])
    np.testing.assert_allclose(np.quantile(vals,.05,axis=0),[d["lo"],d["fr_lo"],d["diff_lo"]])
    assert d["n_boot"]==d["n_null"]==1000
    assert conditional(y,y*0,mask,20)["reason"]=="constant"
    assert conditional(x,y,mask&False,20)["reason"]=="n_lt3"
    assert conditional(x,y,np.ones(len(y),bool),20)["p"]==1


def test_gaussian_model():
    assert abs(normal_tail(0,.2)[0])<1e-12
    assert np.isclose(normal_tail(.6,.2)[0],.26316875,atol=1e-7)
    a,b = rng("gp").normal(size=(2,1600))
    b += .9*a
    assert not longin_solnik(a,-b,.2,corr(a,-b))
    fit = longin_solnik(a,b,.2,corr(a,b))
    assert 0<fit["ls_rho"]<1 and 0<fit["ls_null"]<1 and 0<=fit["ls_p"]<=1
    x,y = np.array([1.,.2]),np.array([.4,.9])
    assert np.isclose(log_likelihood(1,x,y,x>0,y>0),-(x+y).sum())


def test_measure_fake(monkeypatch):
    ix = pd.date_range("2001-01-01",periods=9*12,freq="MS")
    x = pd.DataFrame(dict(usable=True,eligible=True,available=ix,direction=np.where(ix.month==5,-1,0)))
    e = pd.DataFrame(dict(eligible=1,date=ix[(ix.month==10)&(ix.year>=2002)]))
    monkeypatch.setattr(turning,"candidates",lambda *args:(ix,np.array(["CLI+"]*len(ix))))
    monkeypatch.setattr(turning,"support_alarm",lambda *args:connected(ix,40))
    d = turning.measure(("USA","equity15","FAKE","peak"),e,"test",x,"all")
    assert d["hit_rate"]==d["null_hit"]==1 and d["p"]==1
    assert 0<=d["false_alarm"]<=1 and d["lead_median"]==153
