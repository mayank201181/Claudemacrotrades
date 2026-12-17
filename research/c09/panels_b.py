"""C09 event and prospective outcomes, market states and partition checks."""
from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
import json

import numpy as np
import pandas as pd

from calendars import (DAY, START, CUT, AXIS, blocks, days, market, policy_calendar, phase,
                       event_frame, support, bundle, route, rng)
from signals import (FIRST, RATES, US, HOLDOUT, DISCOVERY, WINDOWS, open_long)
from protocol import HERE, WORK, digest
from grid import (Target, RATES_US, TREND, DRAWDOWN, POLICY, STRESS, MACRO, OWN,
                  ISO_MAP, TARGETS, verify_grid)
from forward import moves


@lru_cache(1)
def check_lock():
    lock = json.loads((WORK / 'holdout.lock').read_text())
    receipt = json.loads((HERE/'shortlist_receipt.json').read_text())
    sha = digest(HERE/'shortlist.csv')
    if not (lock['shortlist_sha256']==sha==receipt['sha256']['shortlist.csv']
            and lock['commit']==receipt['commit'] and pd.Timestamp(lock['utc'])>=pd.Timestamp(receipt['utc'])):
        raise ValueError('Invalid joint-opening receipt')
    return True


def confirm_partition(iso,start,end,rate=False):
    if iso in HOLDOUT:
        check_lock()
    elif iso==US:
        threshold=RATES if rate else FIRST
        if start<threshold:
            check_lock()
            if end>=threshold:
                raise ValueError('US sample crosses its boundary')
    elif iso not in DISCOVERY:
        raise ValueError(iso)


def month_closes(x,start,end):
    dates=x[(x>=start)&(x<=end)]
    dates=dates[dates.to_period('M')<(end+DAY).to_period('M')]
    return dates[~dates.to_period('M').duplicated(keep='last')]


@lru_cache(None)
def decisions(start,end=CUT):
    # Only the US exchange date index is used to schedule international questions.
    floor=max(start,pd.Timestamp('1928-01-01'))
    grid=month_closes(market('cash').SPX.dropna().index,floor,end)
    if len(grid)>1:
        assert (np.diff(grid.to_period('M').asi8)==1).all()
    return grid


def quote(sym):
    if sym.startswith('NEER_'):
        return 'neer',sym[5:]
    if sym=='DTWEXBGS':
        return 'broad',sym
    if sym in market('fx').columns:
        return 'fx',sym
    return 'cash',sym


@lru_cache(None)
def series(sym,start,end=CUT):
    source,col=quote(sym)
    if sym in ('SPX','NDX','SPXEW','RUT','GOLD','COPPER','VIX','DXY','DTWEXBGS','NEER_USA',*RATES_US):
        confirm_partition(US,start,end,sym in RATES_US)
    else:
        for iso in HOLDOUT:
            if sym in (ISO_MAP.loc[iso,'equity'],ISO_MAP.loc[iso,'fx'],'NEER_'+iso):
                check_lock()
    if col not in market(source):
        return pd.Series([],dtype=float,index=pd.DatetimeIndex([]),name=sym)
    s=market(source)[col].loc[start:end].dropna().rename(sym)
    if sym not in RATES_US:
        assert s.gt(0).all()
    return s


def drawdowns(prices,threshold):
    """C08 markets.drawdowns with the 20% threshold and no quotes in the output."""
    dates,v=prices.index,prices.to_numpy()
    if len(v)==0:
        return []
    recent=prices.rolling(20).max().shift().to_numpy()
    reset=np.r_[False,np.diff(days(dates))>30]
    high,low,segment=0,None,0
    events=[]
    for i,value in enumerate(v):
        if reset[i]:
            high,low,segment=i,None,i
        if low is None:
            if value>=v[high]:
                high=i
            elif value<=v[high]*(1-threshold/100):
                low=i
                events.append(('peak',dates[high],dates[i]))
        elif value<=v[low]:
            low=i
        elif i-segment>=20 and value>recent[i]:
            events.extend([('trough',dates[low],dates[i]),('stabilisation',dates[i],dates[i])])
            high,low=i,None
    return events


def impulses(prices,threshold,rate):
    """C08 fx_data.make_calendar and panel.fx_support with a parameterised z threshold."""
    if prices.empty:
        return pd.DatetimeIndex([]),[]
    assert (prices.index.weekday<5).all()
    x=prices.asfreq('B')
    if not rate:
        x=np.log(x)
    dates=x.index
    v=x.to_numpy()
    sd=x.diff().rolling('365D',min_periods=126).std(ddof=1)
    sd=sd.where(dates>=dates[0]+365*DAY)
    epoch=prices.index.to_series().diff().dt.days.gt(7).cumsum().reindex(dates)
    possible=pd.Series(False,index=dates)
    offers={}
    for h in (21,42,63):
        need=int(np.ceil(.8*(h+1)))
        scale=sd.shift(h)
        valid=scale.gt(0)&epoch.eq(epoch.shift(h))&(x.notna().rolling(h+1).sum()>=need)
        possible|=valid
        z=x.diff(h)/(scale.where(scale.gt(0))*np.sqrt(h))
        rolling=x.rolling(h+1,min_periods=need)
        reaches=(x.eq(rolling.max())&z.ge(threshold))|(x.eq(rolling.min())&z.le(-threshold))
        for j in np.flatnonzero(reaches & valid):
            offers.setdefault(j,[]).append((h,z.iat[j],scale.iat[j]))
    finished,pending,previous,events=-1,None,None,[]
    stamp=days(dates)
    for i in np.flatnonzero(x.notna()):
        if previous is not None and stamp[i]-stamp[previous]>7:
            pending=None
        previous=i
        if pending is not None:
            j,side,sigma=pending
            change=side*(v[j]-v[i])
            if i-j>21 or change<=0:
                pending=None
            elif change>=sigma*np.sqrt(21):
                events.append(('peak' if side>0 else 'trough',dates[j],dates[i]))
                finished,pending=i,None
        if pending is None and i in offers:
            candidates=[c for c in offers[i] if i-c[0]>=finished]
            if candidates:
                h,zval,sigma=max(candidates,key=lambda c:abs(c[1]))
                pending=i,np.sign(zval),sigma
    return dates[possible],events


@lru_cache(None)
def derived(sym,fam,start,end):
    s=series(sym,start,end)
    if fam.startswith('equity'):
        return s.index,drawdowns(s,int(fam[6:]))
    return impulses(s,int(fam[5:])/10,sym in RATES_US)


def original_key(t):
    key=t.key()
    if t.family=='sigma20':
        key=t.economy,'fx',t.instrument,t.event
    if route(key,False) in bundle()['routes']:
        return key
    return None


@dataclass
class EventPanel:
    iso: str
    dates: pd.DatetimeIndex
    status: np.ndarray
    is_event: np.ndarray
    source: str


@lru_cache(None)
def event_panel(t,start=None,end=CUT):
    floor=t.start if start is None else start
    confirm_partition(t.economy,floor,end,t.instrument in RATES_US)
    key=original_key(t)
    if key:
        ix,_,_=support(key)
        real=event_frame(key)
        events=pd.DatetimeIndex(real.loc[real.known<=end,'date'])
        source='C08'
    elif t.family in ('macro','policy'):
        ix=events=pd.DatetimeIndex([])
        source='unavailable'
    else:
        ix,rows=derived(t.instrument,t.family,floor,end)
        events=pd.DatetimeIndex([d for e,d,k in rows if e==t.event and k<=end])
        source='parameterised'
    ix=ix.union(events).unique().sort_values()
    ix=ix[(ix>=floor)&(ix<=end)]
    states=phase(t.economy,ix)
    valid=states!=''
    return EventPanel(t.economy,ix[valid],states[valid],ix[valid].isin(events),source)


@dataclass
class Future:
    sym: str
    dates: pd.DatetimeIndex
    start: np.ndarray
    stop: pd.DatetimeIndex
    change: np.ndarray
    horizon: int
    start_date: pd.Timestamp
    end_date: pd.Timestamp


@lru_cache(None)
def forecast(sym,horizon,start,end=CUT):
    grid=decisions(start,end)
    x=series(sym,start,end)
    initial,change=moves(x,grid,horizon,'bp' if sym in RATES_US else 'pct')
    dates=np.full(len(grid),np.datetime64('NaT'),dtype='datetime64[ns]')
    ok=np.isfinite(change)
    dates[ok]=x.index.to_numpy()[initial[ok]+horizon]
    return Future(sym,grid,initial,pd.DatetimeIndex(dates),change,horizon,start,end)


def strata(dates,states):
    assert len(dates)==len(states)
    months=dates.month.to_numpy()
    ids=pd.factorize(states,sort=True)[0]*12+months-1
    return np.where(states!='',ids,-1).astype(np.int32)


@lru_cache(None)
def months_phase(iso,start,end=CUT):
    return phase(iso,decisions(start,end))


def observed_before(s,dates,*,lagged=False,max_age=0):
    """Values and publication dates on the decision clock. No backfilling."""
    times=days(s.index)
    if lagged:
        times=np.maximum.accumulate(times+np.where(s.index.year<1990,14,1))
    today=days(dates)
    pos=np.searchsorted(times,today,side='right')-1
    release=np.r_[times,-1000000][pos]
    valid=(pos>=0)&(today-release<=max_age)
    v=np.r_[s.to_numpy(dtype=float),np.nan][pos]
    return np.where(valid,v,np.nan)


def restart_state(s,which):
    """A missing run longer than seven calendar days breaks every trailing statistic."""
    out=[]
    for _,x in s.groupby(s.index.to_series().diff().dt.days.gt(7).cumsum()):
        if which=='dd':
            y=1-x/x.cummax()
        elif which=='ma':
            y=x-x.rolling(200).mean()
        else:
            z=x
            if which=='rv':
                z=(x if x.name in RATES_US else np.log(x)).diff().rolling(20).std(ddof=1)
            y=z-z.shift().rolling(252).quantile(.8,interpolation='linear')
        out.append(y)
    return pd.concat(out) if out else s.copy()


def family(state):
    if state=='all':
        return 'all'
    if state in TREND+DRAWDOWN:
        return 'spx'
    if state in POLICY:
        return 'fed'
    if state in STRESS:
        return 'vix'
    if state in MACRO:
        return state.split('_')[0]
    if state in OWN:
        return state.split('_')[1]
    raise ValueError(state)


def state_symbol(state,sym):
    return sym if state in OWN else US


@lru_cache(None)
def growth_input(start,end):
    a=open_long('usmacro')
    a=a[(a.series=='IP_USA')&a.date.between(start,end)&a.available.between(start,end)]
    return a.sort_values(['available','date']).drop_duplicates('available',keep='last')


@lru_cache(None)
def fed():
    df=policy_calendar()
    return df[df.economy==US].set_index('date').phase


@lru_cache(None)
def price_state(sym,start,end,name):
    return restart_state(series(sym,start,end),name)


def calculate_state(state,sym,dates,start,end):
    """Ternary state at the decision close. Missing, opposite and required are -1, 0 and 1."""
    if state=='all':
        return np.ones(len(dates),dtype=np.int8)
    f=family(state)
    if f=='fed':
        y=fed().reindex(dates)
        return np.where(y.isna(),-1,(y==state).astype(int)).astype(np.int8)
    elif f=='ip':
        x=growth_input(start,end)
        pos=x.available.searchsorted(dates,side='right')-1
        age=days(dates)-np.r_[days(x.date),-1000000][pos]
        value=np.where((pos>=0)&(age<=125),np.r_[x.value.to_numpy(),np.nan][pos],np.nan)
    elif f=='slope':
        s=(series('US10Y',start,end)-series('US2Y',start,end)).dropna()
        value=observed_before(s,dates,lagged=True,max_age=7)
    elif f=='vix':
        value=observed_before(price_state('VIX',start,end,'vix'),dates)
    elif state in DRAWDOWN:
        value=observed_before(price_state('SPX',start,end,'dd'),dates)
        return np.where(np.isfinite(value),value>=int(state[-2:])/100-1e-12,-1).astype(np.int8)
    elif state in TREND:
        value=observed_before(price_state('SPX',start,end,'ma'),dates)
    else:
        value=observed_before(price_state(sym,start,end,f),dates,lagged=sym in RATES_US,max_age=7)
    positive=state in ('bull','ip_pos','slope_pos','above_ma','high_rv','high_vix')
    return np.where(np.isfinite(value),(value>0)==positive,-1).astype(np.int8)


@lru_cache(None)
def state_values(state,sym,start,end=CUT):
    return calculate_state(state,sym,decisions(start,end),start,end)


def shuffle_blocks(values,gen,n=1000):
    keep=np.flatnonzero(values>=0)
    result=np.full((n,len(values)),-1,dtype=np.int8)
    if len(keep):
        groups=[values[keep[i:i+12]] for i in range(0,len(keep),12)]
        for i in range(n):
            order=gen.permutation(len(groups))
            result[i,keep]=np.concatenate([groups[j] for j in order])
    return result


@lru_cache(80)
def state_paths(state,sym,start):
    values=state_values(state,sym,start)
    if state=='all':
        return values[None,:]
    gen=rng('Bstate',family(state),start.year,sym)
    return np.vstack((values,shuffle_blocks(values,gen)))


def public_panels():
    """No levels. The signed discovery outcomes, event masks and regime codes suffice for replay."""
    import gzip
    events,paths,states=[],[],[]
    processed=set()
    for i,t in enumerate(TARGETS):
        if t.mode=='event':
            p=event_panel(t)
            events.append(pd.DataFrame(dict(target=i,date=p.dates,event=p.is_event.astype(int))))
        if t.mode=='forward' and t.sign>0:
            x=forecast(t.instrument,t.horizon,t.start)
            paths.append(pd.DataFrame(dict(target=i,date=x.dates,end=x.stop,
                sign=np.where(np.isfinite(x.change),np.sign(x.change),-9).astype(int))))
        if t.economy!=US or t.mode!='forward':
            continue
        for s in (*TREND,*DRAWDOWN,*POLICY,*STRESS,*MACRO,*OWN):
            for floor in (FIRST,RATES):
                if floor==FIRST and (s.startswith('slope_') or t.instrument in RATES_US):
                    continue
                sym=state_symbol(s,t.instrument)
                key=(s,sym,floor)
                if key in processed:
                    continue
                processed.add(key)
                states.append(pd.DataFrame(dict(state=s,symbol=sym,start=floor.year,date=decisions(floor),
                                                 value=state_values(s,sym,floor))))
    for f,frames in [('event_masks',events),('market_signs',paths),('state_clocks',states)]:
        frame=pd.concat(frames,ignore_index=True)
        raw=frame.to_csv(date_format='%Y%m%d',index=False,lineterminator='\n').encode()
        out=HERE/(f+'.csv.gz')
        out.write_bytes(gzip.compress(raw,compresslevel=6,mtime=0))
        print(f,len(frame),out.stat().st_size)


if __name__=='__main__':
    verify_grid()
    public_panels()
