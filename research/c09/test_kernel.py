"""Checks on the fixed B numerical kernels and date construction."""
from pathlib import Path
import subprocess

import numpy as np
import pandas as pd

from build_sweep import STATS, compile_engine, rotation
from calendars import N_BLOCKS, DAY, CUT, START, market, rng
from signals import FIRST, RATES, regular, calculate, turns
from panels_b import (drawdowns, impulses, month_closes, shuffle_blocks, observed_before, restart_state,
                      forecast)
from inference import weights, stepdown, bh
from sweep_run import INFLUENCE


def test_steps_identical_to_reference(tmp_path):
    gen=rng('kernel_unit')
    w=weights('B')
    n=241
    labels=gen.normal(size=n)
    labels[2:12]=1.4
    labels[0]=np.nan
    labels[231:]=-4
    rows=np.zeros(n,dtype=STATS)
    rows['t']=labels
    rows['n']=gen.integers(3,36,n)
    eff=[]
    boot=np.zeros((n,2000))
    for i,row in enumerate(rows):
        if not np.isfinite(row['t']):
            continue
        k=row['n']
        g=gen.choice(N_BLOCKS,k,replace=False)
        z=gen.normal(size=k)
        z=(z-z.mean())/np.linalg.norm(z)
        row['offset']=len(eff)
        eff.extend(zip(z,g))
        boot[i]=w[:,g]@z
    rows.tofile(tmp_path/'b01.stats')
    np.array(eff,dtype=INFLUENCE).tofile(tmp_path/'b01.influence')
    w.T.copy().astype('<f8').tofile(tmp_path/'weights.bin')
    solver=compile_engine('stepdown_test','stepdown.cpp')
    subprocess.run([solver,tmp_path,tmp_path/'weights.bin','1',tmp_path/'output','3'],check=True)
    p,spa=stepdown(labels,boot)
    got=np.fromfile(tmp_path/'output.rw',dtype='<u2').reshape(-1,3)
    maxima=np.loadtxt(tmp_path/'output.max')
    np.testing.assert_allclose((1+got[:,2])/2001,p,rtol=0,atol=1e-12)
    np.testing.assert_allclose(maxima[:,0],boot[1:].max(axis=0),atol=1e-12,rtol=0)
    assert abs((1+(maxima[:,1]>=np.nanmax(labels)-1e-12).sum())/2001-spa)<1e-12
    assert np.all(got[:,0]<=got[:,1]) and np.all(got[:,1]<=got[:,2])


def test_shifts():
    for n in (0,1,2,24,30,47,48,103,687):
        shifts=rotation('test',n)
        assert shifts[0]==0 and shifts.shape==(1001,)
        if n>1:
            assert np.all((shifts[1:]>0)&(shifts[1:]<n))
        if n>=48:
            assert shifts[1:].min()>=24 and shifts[1:].max()<=n-24


def test_no_monthly_fill():
    x=pd.DataFrame(dict(date=pd.date_range('1970-01-31',periods=90,freq='ME'),
                        value=np.sin(np.arange(90)),eligible=1))
    x['available']=x.date+7*DAY
    x=x.drop(35)
    q=regular(x,FIRST)
    assert q.loc['1972-12-01'].isna().all()
    c=calculate(q,'d3','C08')
    assert len(c)==90-9-10
    assert not c.month.between('1972-12-01','1973-09-01').any()
    assert (c.available>c.month).all()
    k=pd.Series([49.,50.,51.,50.,49.,49.])
    assert turns(k,'50')[0].tolist()==[0,0,1,0,-1,0]


def test_regime_permutation_and_clock():
    s=np.array([1]*12+[0]*12+[1]*12+[0,0,-1],dtype=np.int8)
    z=shuffle_blocks(s,rng('permutation_test'))
    assert np.all(z[:,-1]==-1) and np.all((z==1).sum(axis=1)==24)
    assert np.any(z[:,0]==0)
    x=pd.Series([1.,2.,3.],index=pd.to_datetime(['1989-12-29','1990-01-02','1990-01-03']))
    got=observed_before(x,pd.to_datetime(['1990-01-11','1990-01-12','1990-01-21']),lagged=True,max_age=7)
    assert np.isnan(got[0]) and got[1]==3 and np.isnan(got[2])
    d=pd.Series([100.,80.,85.,60.],index=pd.to_datetime(['1990-01-01','1990-01-02','1990-01-03','1990-01-12']))
    np.testing.assert_allclose(restart_state(d,'dd'),[0,.2,.15,0])


def test_equity_breakout():
    d=pd.bdate_range('2017-01-01',periods=23)
    x=pd.Series([100.,95.,80.,80.]+[82.]*18+[90.],index=d)
    assert drawdowns(x,20)==[('peak',d[0],d[2]),('trough',d[3],d[22]),('stabilisation',d[22],d[22])]
    k=x.copy()
    k.index=d[:4].append(d[4:]+35*DAY)
    assert drawdowns(k,20)==[('peak',d[0],d[2])]


def test_c08_detector_equality():
    import fx_data
    import markets
    s=market('fx').DXY.loc[FIRST:].dropna()
    dates,events=impulses(s,2,False)
    expected=[(v['event'],pd.Timestamp(v['date']),pd.Timestamp(v['known'])) for v in fx_data.make_calendar(s)]
    assert events==expected and all(d in dates for _,d,k in events)
    for sym in ('SPX','NDX'):
        x=market('cash')[sym].loc[FIRST:].dropna()
        for depth in (10,15):
            e=markets.drawdowns(sym,x,pd.Series('source',index=x.index),depth)
            reference=[(v['event'],pd.Timestamp(v['date']),pd.Timestamp(v['known'])) for v in e]
            assert drawdowns(x,depth)==reference


def test_future_endpoints_and_censor():
    x=market('cash').SPX.loc[FIRST:].dropna()
    d=forecast('SPX',126,FIRST)
    valid=np.isfinite(d.change)
    assert np.all(x.index[d.start[valid]]>d.dates[valid])
    assert np.all(d.stop[valid]==x.index[d.start[valid]+126])
    assert not valid[-1] and d.stop.max()<=CUT
    assert d.dates[0].year==1970 and d.dates[-1].month==11
    assert len(d.dates)==683
