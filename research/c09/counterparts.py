"""Fixed geographic, precursor and quote mappings used in the single sealed opening.

The population is chosen by the registry, never by a transfer result. Prices and
dated signals in the earlier US folds may only be accessed with the opening lock.
"""
from __future__ import annotations

from dataclasses import replace
from functools import lru_cache
import re
from types import FunctionType

import numpy as np
import pandas as pd

from calendars import (DAY, START, CUT, REF, bundle, market, phase, leads, days,
                       event_frame, support)
from signals import (Signal, FIRST, RATES, US, HOLDOUT, DISCOVERY, original_clock, regular,
                     raw_series, calculate, empty_clock)
from grid import Target, ISO_MAP, RATES_US, OWN, DRAWDOWN, TREND, POLICY, STRESS, MACRO
from panels_b import (check_lock, decisions, quote, Future, moves, observed_before, state_values,
                      state_symbol, restart_state, original_key, impulses, drawdowns,
                      EventPanel, event_panel, series, forecast, months_phase)
from detail import Definition, Profile, profile, first_entries, released

ODD=tuple(c for c in HOLDOUT if c!='EMU')
EVEN=tuple(c for c in DISCOVERY if c!='WLD')
SPOT={'AUS':'AUDUSD','JPN':'USDJPY'}
NO_MARKET='no market analogue'
NO_SIGNAL='no native release clock'
NO_PATH='no covered dates'
EARLY70=FIRST-DAY
EARLY76=RATES-DAY


def is_usd_first(sym):
    return sym.startswith('USD') and len(sym)==6


def signal_name(name,origin,iso):
    """Keep US/world indicators unchanged. Map national publications within their own family."""
    if origin in (US,'WLD'):
        return name
    if name in {c+'_'+origin for c in ('IP','PMI','CLI','BCI','curve')}:
        return name[:-3]+iso
    if name in {'pw_exp_'+origin.lower(),'pw_imp_'+origin.lower()}:
        return name[:-3]+iso.lower()
    if name.startswith('indeed_'):
        codes={'AUS':'au','CAN':'ca','DEU':'de','ESP':'es','FRA':'fr','GBR':'gb','IND':'in',
               'IRL':'ie','ITA':'it','JPN':'jp','MEX':'mx','NLD':'nl','SGP':'sg'}
        return 'indeed_'+codes[iso] if iso in codes else None
    return None


@lru_cache(None)
def local_policy(iso,event):
    names=set()
    for route in bundle()['routes']:
        country,family,sym,name,strict=route.split('|')
        if (country==iso and family=='policy' and name==event and strict=='0' and sym!='ECB'):
            names.add(sym)
    if len(names)>1:
        raise ValueError('Ambiguous domestic policy calendar')
    return next(iter(names),None)


def map_target(t,iso,*,direct=False,spillover=False):
    if spillover:
        return t
    if t.family=='equity' or t.family.startswith('equity'):
        if direct:
            return None
        sym=ISO_MAP.loc[iso,'equity']
        return replace(t,economy=iso,instrument=sym) if sym else None
    if t.family=='currency' or t.family.startswith('sigma'):
        if t.instrument in (*RATES_US,'GOLD','COPPER'):
            return None
        sym=SPOT[iso] if direct else 'NEER_'+iso
        # Preserve economic appreciation when the ticker is quoted USD first.
        reverse=is_usd_first(sym)!=is_usd_first(t.instrument)
        event=t.event
        if reverse and event:
            event={'peak':'trough','trough':'peak'}[event]
        return replace(t,economy=iso,instrument=sym,event=event,sign=-t.sign if reverse else t.sign)
    if t.family=='macro' and t.instrument.split('_')[0] in ('IP','CLI','PMI'):
        return replace(t,economy=iso,instrument=t.instrument.split('_')[0]+'_'+iso)
    if t.family=='policy':
        sym=local_policy(iso,t.event)
        return replace(t,economy=iso,instrument=sym) if sym else None
    return None


@lru_cache(1)
def source_data():
    check_lock()
    # Previously issued input data only. Do not bring a quarterly IP series to a monthly grid.
    return {name:data for name,iso,source,data in raw_series({US,'WLD',*EVEN,*ODD})}


@lru_cache(None)
def frame_for(name,start,end):
    raw=source_data().get(name)
    return regular(raw,start,end) if raw is not None else None


@lru_cache(None)
def initial_series(sym,end):
    """The 1970–75 overlap in the rate precursor fold concerns the joint question."""
    check_lock()
    assert end in (EARLY70,EARLY76)
    source,col=quote(sym)
    if col not in market(source):
        return pd.Series([],index=pd.DatetimeIndex([]),dtype=float,name=sym)
    z=market(source)[col].loc[START:end].dropna().rename(sym)
    if sym not in RATES_US:
        assert (z>0).all()
    return z


@lru_cache(None)
def joint_history(a,b,t,end):
    import joint_inputs as ji
    # Hold the fitting code fixed and replace only its sample-start lookup.
    f=ji.monthly
    prior=FunctionType(f.__code__,dict(f.__globals__,discovery_start=lambda unused:START),
                       f.__name__,f.__defaults__)
    p=prior(initial_series(a,end),initial_series(b,end),t,cut=end)
    return {k:x for k,x in p.groupby('series')} if len(p) else {}


@lru_cache(None)
def retimed(name,iso,method,rule,start,end):
    check_lock()
    if name is None:
        return empty_clock()
    if name=='curve2' and end==EARLY76:
        name='curve1'
    if name in leads() and method=='level' and rule=='C08':
        return original_clock(name,start,end)
    if name.startswith('joint_'):
        _,a,_,b,_,t,_,_=name.split('_')
        data=joint_history(a,b,int(t[1:]),end).get(name)
        return calculate(regular(data,start,end),method,rule,end) if data is not None else empty_clock()
    x=frame_for(name,start,end)
    return calculate(x,method,rule,end) if x is not None else empty_clock()


def map_leg(s,iso,start,end):
    if s is None:
        return None
    if s.iso in (US,'WLD') and end==CUT and s.start==start:
        return s
    origin=s.iso if s.iso in (US,'WLD') or end<CUT else iso
    name=signal_name(s.name,s.iso,origin) if iso!=US else s.name
    if name=='curve2' and end==EARLY76:
        name='curve1'
    c=retimed(name,origin,s.transform,s.rule,start,end)
    return Signal(s.id,name or s.name,origin,s.transform,s.rule,c,s.origin,start)


def counterpart(d,iso,*,direct=False):
    check_lock()
    if iso==US:
        if d.target.economy!=US:
            return None
        t=d.target
        start,end=START,d.start-DAY
        assert end in (EARLY70,EARLY76)
    else:
        assert iso in (*EVEN,*ODD)
        spillover=d.signal.iso not in (US,'WLD') and d.target.economy==US
        t=map_target(d.target,iso,direct=direct,spillover=spillover)
        if t is None:
            return None
        start,end=d.start,CUT
    a=map_leg(d.signal,iso,start,end)
    b=map_leg(d.confirm,iso,start,end)
    return replace(d,target=t,signal=a,confirm=b,start=start,end=end)


@lru_cache(None)
def early_path(sym,h,end):
    sessions=decisions(START,end)
    s=initial_series(sym,end)
    i,change=moves(s,sessions,h,'bp' if sym in RATES_US else 'pct')
    ok=np.isfinite(change)
    stop=np.full(len(sessions),np.datetime64('NaT'),dtype='datetime64[ns]')
    stop[ok]=s.index.to_numpy()[i[ok]+h]
    assert not np.any(pd.DatetimeIndex(stop)>end)
    return Future(sym,sessions,i,pd.DatetimeIndex(stop),change,h,START,end)


@lru_cache(None)
def early_state(state,sym,end):
    check_lock()
    if state=='all' or state in POLICY or state.startswith('ip_'):
        return state_values(state,sym,START,end)
    dates=decisions(START,end)
    if state in STRESS or state.startswith('slope_'):
        # No contemporaneous VIX or daily 2s10s in these folds. Never infer that state.
        assert initial_series('VIX' if state in STRESS else 'US2Y',end).empty
        return np.full(len(dates),-1,dtype=np.int8)
    if state in TREND+DRAWDOWN:
        prices=initial_series('SPX',end)
        z=restart_state(prices,'dd' if state in DRAWDOWN else 'ma')
        y=observed_before(z,dates)
        active=y>=int(state[-2:])/100-1e-12 if state in DRAWDOWN else (y>0)==(state=='bull')
    else:
        assert state in OWN
        z=restart_state(initial_series(sym,end),state.split('_')[1])
        y=observed_before(z,dates,lagged=sym in RATES_US,max_age=7)
        active=(y>0)==(state in ('above_ma','high_rv'))
    return np.where(np.isfinite(y),active,-1).astype(np.int8)


@lru_cache(None)
def known_centres(sym,end):
    md=pd.read_csv(REF/'macro_dates.csv.gz',parse_dates=['date','known'])
    return pd.DatetimeIndex(md.loc[(md.series==sym)&(md.known<=end),'date'])


@lru_cache(None)
def early_events(t,end):
    check_lock()
    key=original_key(t)
    if key:
        ix=support(key)[0]
        actual=event_frame(key)
        events=pd.DatetimeIndex(actual.loc[actual.known<=end,'date'])
        if t.family=='macro' and '_' in t.instrument:
            ix=ix.intersection(known_centres(t.instrument,end))
    elif t.family in ('macro','policy'):
        ix=events=pd.DatetimeIndex([])
    else:
        s=initial_series(t.instrument,end)
        if t.family.startswith('equity'):
            ix,rows=s.index,drawdowns(s,int(t.family[6:]))
        else:
            ix,rows=impulses(s,int(t.family[5:])/10,t.instrument in RATES_US)
        events=pd.DatetimeIndex([d for e,d,k in rows if e==t.event and k<=end])
    ix=ix.union(events).unique().sort_values()
    ix=ix[(ix>=START)&(ix<=end)]
    states=phase(US,ix)
    keep=states!=''
    return EventPanel(US,ix[keep],states[keep],ix[keep].isin(events),'precursor')


def target_path(t,start,end):
    if end<CUT:
        return early_path(t.instrument,t.horizon,end)
    return forecast(t.instrument,t.horizon,start,end)


def required_state(state,t,start,end):
    sym=state_symbol(state,t.instrument)
    return early_state(state,sym,end) if end<CUT else state_values(state,sym,start,end)


def realised(d):
    """Exactly one calculation per locked trial and transfer panel."""
    check_lock()
    if d.end==CUT:
        return profile(d)
    t=d.target
    assert t.mode=='forward' and d.start==START
    f=early_path(t.instrument,t.horizon,d.end)
    ph=months_phase(US,START,d.end)
    covered,flag,latest=released(d,f.dates)
    state=required_state(d.state,t,d.start,d.end)
    active=covered&flag&(state==1)
    first=first_entries(f.dates,active,d.spacing)
    full=covered&(state>=0)&np.isfinite(f.change)&(ph!='')
    return Profile(d,f.dates,ph,full,active,first,t.sign*f.change>0,state,latest,f)


def close_series(p):
    f=p.path
    return (series(f.sym,f.start_date,f.end_date) if f.end_date==CUT
            else initial_series(f.sym,f.end_date))
