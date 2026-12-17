"""Synthetic tests of the joint scan. No downloaded observations required."""
from __future__ import annotations

from fractions import Fraction
from pathlib import Path
import sys

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0,str(Path(__file__).resolve().parent))
import export_joint as export
import joint_common as jc
import joint_market as jm
from joint_recovery import matched, score, usd_side
import joint_regime as jr
from snapshots import SEED, DRAWS


@pytest.mark.parametrize("tenor",[21,63])
def test_market_tick_equality_and_mirror(tenor):
    idx=pd.bdate_range("2000-01-03",periods=8*tenor)
    a=pd.Series(np.repeat([100.,105.]*4,tenor),index=idx)
    b=pd.Series(np.repeat([.57,.82]*4,tenor),index=idx)
    np.testing.assert_allclose(jm.native_target(a,tenor),[4/7,0])
    # Equality from rates that in unrounded binary would often miss the strike.
    np.testing.assert_allclose(jm.native_target(b,tenor,True),[4/7,3/7])
    c=jm.make_contracts(a,b,tenor,rate_b=True)
    for sign in (-1,1):
        up,down=c[sign,1],c[sign,-1]
        assert up.attrs==down.attrs and up.attrs["unit_b"]=="bp"
        assert up.attrs["strike_a"]==5 and up.attrs["strike_b"]>=.01
        assert not (up.b & down.b).any()
        assert up.index.equals(idx[:-tenor]) and up.expiry.tolist()==idx[tenor:].tolist()
        assert up.a.sum()==(4*tenor if sign==1 else 0)
    assert c[1,1].attrs["strike_b"]==.01


def test_no_roll_no_infill_and_short_support():
    ix=pd.bdate_range("2000-01-03",periods=121)
    x=pd.Series(100.+np.arange(121),index=ix)
    gap=x.drop(ix[25:39])
    z,*_=jm.windows(x,gap,21)
    assert not ((z.index<ix[25])&(z.expiry>ix[38])).any()
    assert z.index[4]==ix[39]
    none,*_=jm.windows(x.iloc[:70],x,21)
    assert none.empty
    rate=pd.Series(1.,index=ix)
    rate.iloc[22]=0.
    s,*_=jm.windows(x,rate,21,rate_b=True)
    assert ix[22] not in s.index and ix[1] not in s.index and ix[5] in s.index
    with pytest.raises(ValueError,match="Nonpositive"):
        jm.windows(rate,x,21)


def test_friday_start_preserves_daily_contract(monkeypatch):
    dates=pd.bdate_range("2000-01-03",periods=250)
    prices=pd.Series(100.+np.sin(np.arange(len(dates))*.11)*9,index=dates)
    for t in jm.TENORS:
        rows=jm.make_contracts(prices,prices.shift(3).dropna(),t)
        monkeypatch.setattr(jr,"contracts",lambda *args:rows)
        friday=dates[dates.weekday==4]
        marks=pd.DataFrame({"big_move":np.arange(len(friday))%2},index=friday)
        group=pd.DataFrame({"rho_id":[0],"regime":["big_move"],"instrument":["Y"]})
        tests=list(jr.candidate_rows("A","Y",[("W",group,marks)],t))
        valid=friday[(friday>=dates[3]) & (friday<=dates[-1-t])]
        assert len(tests)==4 and all(c["n_full"]==len(valid) for c in tests)
        assert tests[0]["n_windows"]==marks.loc[valid].big_move.sum()


def test_matched_bins_fixed_ties_and_volatility_order():
    a=np.tile(np.arange(5),5)
    b=np.repeat(np.arange(5),5)
    g=jc.volatility_bins(a,b)
    assert (g==5*a+b).all()
    assert (jc.volatility_bins(a*0,b*0)==0).all()
    u=a>1
    v=b<2
    mask=(a+b)%2==0
    draws,n=jc.matched_draws(u,v,mask,g)
    assert n==0
    assert np.all(draws.T==jc.count(u[mask],v[mask])[1:])
    r=jc.compare(u,v,mask,1,"full",g)
    assert (r["placebo_pctl"],r["placebo_x_pctl"],r["p"],r["p_j"])==(50,50,1,1)
    with pytest.raises(ValueError):
        jc.volatility_bins(a,np.where(v,b,np.inf))


def test_unfixed_draws_joint_strata_and_population_constraints():
    # Select one entry from each of two distinct joint-volatility bins.
    a=np.array([0,1,1,1],bool)
    b=np.array([1,0,1,1],bool)
    g=np.array([0,0,24,24])
    m=np.array([0,1,0,1],bool)
    samples,n=jc.matched_draws(a,b,m,g)
    assert n==2 and samples.shape==(3,DRAWS)
    assert set(map(tuple,samples.T))=={(2,1,1),(1,2,1)}
    np.testing.assert_array_equal(samples,jc.matched_draws(a,b,m,g)[0])


@pytest.mark.parametrize("n",[2,17,48,101])
def test_fft_matches_literal_circular_shift(n):
    a,b,case=np.random.default_rng(SEED).integers(2,size=(3,n)).astype(bool)
    observed=jc.shift_draws(a,b,case)
    expected=[jc.count(a[np.roll(case,i)],b[np.roll(case,i)])[1:] for i in jc.shift_offsets(n)]
    np.testing.assert_array_equal(observed.T,expected)


def test_annual_and_outside_block_benchmarks():
    a,b=np.random.default_rng(SEED).integers(2,size=(2,380)).astype(bool)
    on=np.arange(len(a))%5<2
    inside=jc.compare(a,b,on,21)
    base=jc.compare(a,b,on,21,"full",np.zeros(len(a),int))
    # Under identical paired draws, the ΔJ vs full is attenuated by the outside share.
    for k in ("dJ","joint_lo","joint_hi"):
        assert np.isfinite(inside[k])
        assert base[k]==pytest.approx(inside[k]*(1-on.mean()),abs=1e-13)
    direct=jc.evolving.cohort_stats(np.r_[a[~on],a[on]],np.r_[b[~on],b[on]],
                                    [(~on).sum()],21,seed=SEED)[0]
    np.testing.assert_allclose(direct[10:],[base[k] for k in ("correl_lo","correl_hi","joint_lo","joint_hi")])
    for ref,r in [([True]*len(a),base),(~on,inside)]:
        x,y=a[ref],b[ref]
        assert r["J_ref"]==pytest.approx((x&y).mean())
        assert r["I_ref"]==pytest.approx(x.mean()*y.mean())
        assert r["X_ref"]==pytest.approx((x&y).mean()-x.mean()*y.mean())
        assert 100*r["dJ"]==pytest.approx(r["legs_pp"]+r["correl_pp"])


def test_blank_and_constant_are_distinct():
    a=np.arange(200)%2==0
    outside=jc.compare(a,~a,a,21)
    assert outside["J_cond"]==0 and np.isnan(outside["neff"])
    missing=jc.compare(a,~a,a&~a,21)
    assert np.isnan(missing["J_cond"]) and np.isnan(missing["p"])
    fixed=jc.compare(a,~a,a|~a,21,"full")
    assert fixed["dJ"]==0 and fixed["p"]==1 and fixed["placebo_pctl"]==50
    off=jc.compare(a,a,a|~a,21)
    assert off["n_ref"]==0 and np.isnan(off["J_ref"]) and np.isnan(off["dJ"])
    assert jc.midrank([0,1e-14,1.,2.],0.)==25.


def test_export_recovers_both_references():
    attrs=dict(n_full="9",a_full="6",b_full="5",j_full="4",n_windows="4",a_cond="3",b_cond="2",j_cond="2")
    for name,j,i in [("regime",Fraction(4,9),Fraction(30,81)),
                     ("tail",Fraction(2,5),Fraction(9,25)),("desk",Fraction(4,9),Fraction(30,81))]:
        r=attrs.copy()
        export.derive(name,r)
        assert float(r["J_ref"])==float(j)
        assert float(r["I_ref"])==float(i)
        assert float(r["correl_pp"])==float(100*(Fraction(1,8)-(j-i)))
    with pytest.raises(ValueError):
        export.derive("tail",dict(attrs,j_cond="3"))


def test_usd_labels_and_disjoint_recoveries():
    assert [usd_side(p) for p in ("USDJPY","DXY","EURUSD")]==[-1,-1,1]
    with pytest.raises(ValueError):
        usd_side("EURJPY")
    idx=pd.to_datetime(["2000-01-03","2000-01-10","2000-01-21","2001-01-03","2002-01-03",
                        "2003-01-03","2004-01-05","2005-01-03","2006-02-02"])
    q=pd.DataFrame(dict(obs_ix=[0,5,14,255,504,755,1010,1260,1500],a=[1,0,1,0,1,0,1,1,1],
                        b=[1,0,1,1,0,1,0,1,1]),index=idx,dtype=int)
    phase=np.array(["a"]*6+["b","a","a"])
    events=idx[[0,1,3]]
    ok=np.ones(len(idx),bool)
    r,(selected,draws,exact)=matched(q,phase,ok,events,ok,21,np.random.default_rng(SEED))
    assert r["n_overlap"]==1 and r["n_unmatched"]==0 and list(selected)==[0,3]
    assert set(map(tuple,exact))=={(4,5),(4,7),(5,7)}
    assert np.isin(draws,[4,5,7]).all()
    stats=score(q,phase,np.ones(len(q)),events,ok,21,np.random.default_rng(SEED))
    assert stats["n_windows"]==2 and np.isnan(stats["p"])
    di=q.a.to_numpy()[draws].mean(axis=1)*q.b.to_numpy()[draws].mean(axis=1)
    assert stats["I_ref"]==pytest.approx(di.mean())
