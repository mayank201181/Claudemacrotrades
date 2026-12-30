"""Synthetic validation of mappings and empty panels, with no holdout observations."""
from dataclasses import replace
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

import counterparts as cp
from calendars import CUT, DAY
from signals import FIRST, US, Signal, empty_clock
from panels_b import Future, month_closes
from grid import Target
from detail import Definition, Profile, margin, first_entries, release_windows
from validation_primary import summarise_label
from validation_grid import popcount, target_registry


def test_quote_and_event_sides():
    t=Target('USA','forward','currency','DXY',horizon=63,sign=1)
    assert cp.map_target(t,'JPN',direct=True).sign==-1
    assert cp.map_target(t,'JPN',direct=True).instrument=='USDJPY'
    assert cp.map_target(t,'AUS',direct=True).sign==1
    assert cp.map_target(t,'JPN').instrument=='NEER_JPN'
    assert cp.map_target(t,'JPN').sign==1
    a=Target('CHE','event','sigma25','USDCHF','peak')
    assert cp.map_target(a,'KOR').event=='trough'
    assert cp.map_target(a,'AUS').instrument=='NEER_AUS'
    assert cp.map_target(a,'JPN',direct=True).event=='peak'
    assert cp.map_target(a,'JPN',spillover=True)==a
    assert cp.map_target(Target('USA','event','equity20','SPX','peak'),'IRL') is None
    assert cp.map_target(Target('USA','event','sigma20','US10Y','peak'),'JPN') is None
    assert cp.map_target(Target('USA','event','macro','NBER','peak'),'DEU') is None


def test_masks_and_destinations():
    a=np.array([[0,1,3],[1,2,4],[0,0,0],[1,0,1<<45]],dtype='<u8')
    assert popcount(a).tolist()==[3,3,0,2]
    assert len(cp.ODD)==16 and len(cp.EVEN)==13
    assert not set(cp.ODD)&set(cp.EVEN)
    assert 'EMU' not in cp.ODD and 'WLD' not in cp.EVEN
    assert cp.signal_name('IP_GBR','GBR','KOR')=='IP_KOR'
    assert cp.signal_name('tw_orders','TWN','JPN') is None
    assert cp.signal_name('IP_USA','USA','AUS')=='IP_USA'
    for role,iso in [('early','USA'),('geographic','KOR'),('direct','AUS')]:
        panels,routes=target_registry(role,iso)
        assert len(panels) and len(routes)>=len(panels)
        assert len({(s,t,y) for s,t,y,_ in routes})==len(routes)
        if role=='early':
            assert all(k[2]<pd.Timestamp('1976-01-01') for k in panels)
        if role=='direct':
            assert all(k[0].instrument=='AUDUSD' for k in panels)


def test_null_calendar_and_no_market():
    date=pd.date_range('2000-01-31',periods=20,freq='ME')
    zero=np.zeros(len(date),bool)
    signal=Signal(0,'test','USA','level','C08',empty_clock(),'synthetic',FIRST)
    dest=Target('AAA','forward','equity','empty',horizon=63,sign=1)
    q=Definition(signal,1,None,0,0,'all',dest,FIRST,CUT,1)
    p=Profile(q,date,np.repeat('phase',len(date)),zero,zero,zero,zero,
            np.ones(len(date)),[pd.DatetimeIndex([pd.NaT]*len(date))],
            Future(dest.instrument,date,np.zeros(len(date),int),date,np.full(len(date),np.nan),63,FIRST,CUT))
    assert margin(p).total==0
    row=SimpleNamespace(id='example',cell=1,market='test',target_sign=1,horizon=63)
    score,local,ep=summarise_label(row,'synthetic',[('BBB',None),('AAA',p)])
    assert not ep and score['n_episodes']==0 and np.isnan(score['hit_rate'])
    assert not score['enough'] and not score['positive_transfer']
    assert sum(k['n_episodes'] for k in local)==0


def test_one_release_cannot_score_twice():
    d=pd.date_range('2000-01-31',periods=21,freq='ME')
    active=np.array([True,False]*10+[True])
    keep=first_entries(d,active,270)
    assert np.flatnonzero(keep).tolist()==[0,10,20]
    assert np.flatnonzero(first_entries(d,active,360)).tolist()==[0,12]
    a=pd.to_datetime(['2000-01-01','2000-02-01','2000-03-01','2000-04-01','2000-05-01'])
    clock=pd.DataFrame({'available':a,'direction':[1,0,0,0,0]})
    s=Signal(0,'test','USA','level','C08',clock,'synthetic',FIRST)
    dates=pd.DatetimeIndex([a[0]+180*DAY,a[0]+181*DAY])
    ok,hit,relevant,count=release_windows(s,1,0,dates)
    assert ok.tolist()==[True,False] and hit.tolist()==[True,False] and count.tolist()==[5,4]
    assert relevant[0]==a[0] and pd.isna(relevant[1])
