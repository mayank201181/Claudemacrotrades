"""Readable one-question reference for the odds map, decompositions and transfer receipts."""
from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache

import numpy as np
import pandas as pd

from calendars import days, blocks, phase, CUT, START, DAY
from signals import Signal, FIRST, RATES, WINDOWS, US
from folds import clock_for
from grid import Target, boundary_of, question, descriptor, OWN
from panels_b import (event_panel, forecast, months_phase, state_symbol, state_values,
                      calculate_state, decisions, series, strata, Future)
from inference import matched, pooled, uncertainty, weights, TOL
from forward import describe


ERAS=('pre2000','2000_17','2018plus')


@dataclass
class Definition:
    signal: Signal
    side: int
    confirm: Signal | None
    side2: int
    window: int
    state: str
    target: Target
    start: pd.Timestamp
    end: pd.Timestamp = CUT
    cell: int = -1

    @property
    def spacing(self):
        lo,hi,_=WINDOWS[self.window]
        return max(270,hi-lo)

    @property
    def legs(self):
        return ([(self.signal,self.side)]+
                ([(self.confirm,self.side2)] if self.confirm is not None else []))


def definition(cell):
    r,t=question(cell)
    start=boundary_of(r.signal,r.confirm,r.state,t.economy,t.instrument)
    other=clock_for(r.confirm,start) if r.confirm>=0 else None
    return Definition(clock_for(r.signal,start),int(r.side),other,int(r.side2),int(r.window),
                      r.state,t,start,CUT,int(cell))


def release_windows(signal,side,window,dates):
    lo,hi,number=WINDOWS[window]
    d=days(dates)
    c=signal.clock
    reports=days(c.available)
    n=reports.searchsorted(d-lo,side='right')-reports.searchsorted(d-hi)
    turns=reports[c.direction.to_numpy()==side]
    i=turns.searchsorted(d-lo,side='right')-1
    latest=np.r_[turns,-100000][i]
    seen=(i>=0)&(latest>=d-hi)
    relevant=pd.to_datetime(np.where(seen,latest,0),unit='D').where(seen)
    return n>=number,seen,relevant,n


def released(defn,dates):
    valid=np.ones(len(dates),dtype=bool)
    hit=valid.copy()
    latest=[]
    for s,side in defn.legs:
        ok,on,stamp,_=release_windows(s,side,defn.window,dates)
        valid&=ok
        hit&=on
        latest.append(stamp)
    return valid,hit,latest


def first_entries(dates,active,gap):
    # Break on missing coverage. A censored onset still suppresses the next entry.
    result=np.zeros(len(dates),dtype=bool)
    elapsed=days(dates)
    last=-1000000
    for i in np.flatnonzero(active & ~np.r_[False,active[:-1]]):
        if elapsed[i]-last>gap:
            result[i]=True
            last=elapsed[i]
    return result


@dataclass
class Profile:
    definition: Definition
    dates: pd.DatetimeIndex
    phase: np.ndarray
    full: np.ndarray
    active: np.ndarray
    onset: np.ndarray
    hits: np.ndarray
    required: np.ndarray
    latest: list
    path: Future | None

    @property
    def cases(self):
        return self.full & self.onset

    @property
    def releases(self):
        if len(self.latest)==1:
            return self.latest[0]
        return pd.DatetimeIndex(np.maximum(self.latest[0].values,self.latest[1].values))

    @property
    def ids(self):
        return strata(self.dates,self.phase)

    def subset(self,key):
        use=self.full.copy()
        if key in ERAS:
            year=self.dates.year
            end=self.path.stop.year if self.path is not None else year
            if key==ERAS[0]:
                use&=(end<2000)
            elif key==ERAS[1]:
                use&=(year>=2000)&(end<2018)
            else:
                use&=year>=2018
        elif key=='same_state':
            use&=self.required==1
        elif key!='all':
            d=self.definition
            state=state_values(key,state_symbol(key,d.target.instrument),d.start,d.end)
            use&=state==1
        return use


def profile(d):
    t=d.target
    if t.mode=='event':
        # The target's own recursion is common across predictors.
        start=None if d.end==CUT else d.start
        ev=event_panel(t,start,d.end)
        allowed=ev.dates>=d.start
        dates=ev.dates[allowed]
        ph=ev.status[allowed]
        valid,flag,latest=released(d,dates)
        fired=ev.is_event[allowed]&valid
        idx=np.flatnonzero(fired)
        first=np.zeros(len(dates),bool)
        if len(idx):
            first[idx[np.r_[True,np.diff(days(dates)[idx])>d.spacing]]]=True
        return Profile(d,dates,ph,valid,fired,first,flag,np.ones(len(dates),int),latest,None)

    f=forecast(t.instrument,t.horizon,d.start,d.end)
    dates=f.dates
    ph=months_phase(t.economy,d.start,d.end)
    covered,flag,latest=released(d,dates)
    st=state_values(d.state,state_symbol(d.state,t.instrument),d.start,d.end)
    active=covered&flag&(st==1)
    onset=first_entries(dates,active,d.spacing)
    full=covered&(st>=0)&np.isfinite(f.change)&(ph!='')
    return Profile(d,dates,ph,full,active,onset,t.sign*f.change>0,st,latest,f)


@dataclass
class Margins:
    use: np.ndarray
    case: np.ndarray
    expectation: np.ndarray
    mass: np.ndarray
    total: int
    hit: int
    free: int
    multi: int

    @property
    def lift(self):
        if not self.total:
            return np.nan
        return self.hit/self.total-self.expectation.mean()


def margin(p,key='all'):
    use=p.subset(key)
    case=use&p.onset
    idx=p.ids
    pool=np.bincount(idx[use])
    size=len(pool)
    good=np.bincount(idx[use&p.hits],minlength=size)
    chosen=np.bincount(idx[case],minlength=size)
    expected=good[idx[case]]/pool[idx[case]]
    mass=np.zeros(len(idx),dtype=float)
    mass[use]=chosen[idx[use]]/pool[idx[use]]
    yr=p.dates.year.to_numpy()
    start=np.full(size,10000,int)
    end=np.zeros(size,int)
    np.minimum.at(start,idx[use],yr[use])
    np.maximum.at(end,idx[use],yr[use])
    free=chosen<pool
    return Margins(use,case,expected,mass,int(case.sum()),int((case&p.hits).sum()),
                   int(chosen[free].sum()),int(chosen[free&(start<end)].sum()))


def group_case(r,point):
    return dict(n_events=int((point.active&r.use).sum()),n_episodes=r.total,hits=r.hit,
                n_base=int(r.use.sum()),base_hits=int(point.hits[r.use].sum()),
                expected=float(r.expectation.sum()),free=r.free,multiyear=r.multi)


def rates(count):
    out=count.copy()
    n=out['n_episodes']
    out.update(base=out['base_hits']/out['n_base'] if out['n_base'] else np.nan,
               hit_rate=out['hits']/n if n else np.nan,matched=out['expected']/n if n else np.nan)
    out['lift_pp']=100*(out['hit_rate']-out['matched'])
    return out


def rate_summary(p,key='all'):
    return rates(group_case(margin(p,key),p))


def detail_match(p,r,*seed):
    use=r.use
    m=matched(p.dates[use],p.phase[use],p.hits[use],r.case[use],*seed)
    np.testing.assert_allclose(m.expected,r.expectation,atol=1e-12,rtol=0)
    assert m.free==r.free and m.multiyear>=r.multi
    return m


@lru_cache(1)
def common_weights():
    return weights('B')


def infer(scores,dates):
    s=pooled(scores)
    idx=blocks(dates)
    se,t,_,lo,hi=uncertainty(s,idx,common_weights())
    props=s.properties()
    return dict(n_time_blocks=int(np.unique(idx).size),n_dates=int(pd.DatetimeIndex(dates).nunique()),
                se_pp=100*se,t=t,lo90_pp=100*lo,hi90_pp=100*hi,
                placebo_p=props['placebo_p'],mc_p=props['mc_p'],mc_matched=props['mc_matched'])


def combined(profiles,key='all',*,inference=True,seed='summary'):
    """Pool within-country comparisons by episode. Cluster their scores on the common time axis."""
    counts=dict(n_events=0,n_episodes=0,hits=0,n_base=0,base_hits=0,expected=0.,free=0,multiyear=0)
    scores,dates=[],[]
    n_used=0
    for p in profiles:
        m=margin(p,key)
        if m.total:
            n_used+=1
        for k,v in group_case(m,p).items():
            counts[k]+=v
        if inference:
            d=p.definition
            scores.append(detail_match(p,m,seed,d.cell,d.target.economy,d.target.instrument,key))
            dates.extend(p.dates[m.case])
    out=rates(counts)
    out.update(n_markets=len(profiles),n_markets_used=n_used)
    if inference:
        out.update(infer(scores,pd.DatetimeIndex(dates)))
    return out


def movement(p,key='all'):
    """Empirical raw move quartiles, and first favourable close for hits."""
    f=p.path
    if f is None:
        raise ValueError('A forward path is required')
    r=margin(p,key)
    sign=p.definition.target.sign
    out={}
    for tag,ma in [('move',r.case),('false_move',r.case&~p.hits),('matched_move',r.mass)]:
        z=describe(f.change,ma,sign)
        for field in ('p25','median','p75','positive_share'):
            out[tag+'_'+field]=z[field]
    out['n_false']=int((r.case&~p.hits).sum())
    out['false_share']=out['n_false']/r.total if r.total else np.nan
    out['median_shortfall']=-sign*out['false_move_median']
    out['raw_median_delta']=out['move_median']-out['matched_move_median']
    a,lag=[],[]
    x=series(f.sym,f.start_date,f.end_date)
    release=p.releases
    for i in np.flatnonzero(r.case&p.hits):
        j=f.start[i]
        ok=np.flatnonzero((x.iloc[j+1:j+1+f.horizon].to_numpy()-x.iloc[j])*sign>0)
        assert len(ok)
        first=x.index[j+1+ok[0]]
        a.append((first-p.dates[i]).days)
        lag.append((first-release[i]).days)
    ages=(p.dates[r.case]-release[r.case]).days
    for tag,sample in [('decision_to_first_days',a),('turn_to_first_days',lag),('turn_age_days',ages)]:
        q=np.quantile(sample,[.25,.5,.75]) if len(sample) else [np.nan]*3
        out.update({tag+'_'+k:v for k,v in zip(('p25','median','p75'),q)})
    return out


def verify_cell(cell,st,with_p=False):
    d=definition(cell)
    p=profile(d)
    m=margin(p)
    metrics=group_case(m,p)
    for k,s in [('n_events','n_active'),('n_episodes','n'),('hits','hits'),('free','free'),
                ('multiyear','multi'),('n_base','pool'),('base_hits','pool_hits')]:
        if metrics[k]!=st[s]:
            raise ValueError((cell,k,metrics[k],st[s]))
    assert np.isclose(m.expectation.sum(),st['expected'],atol=2e-10,rtol=0)
    if with_p and m.total:
        s=detail_match(p,m,'verify',cell)
        out=s.properties()
        assert abs(st['p']-out['placebo_p'])<1e-10
    if p.path is not None:
        for k,name in enumerate(ERAS):
            r=margin(p,name)
            usable=r.total>=2 and r.multi>0
            assert bool(st['era_ok']&(1<<k))==usable
            assert bool(st['era_pos']&(1<<k))==(usable and r.lift>TOL)
    return p
