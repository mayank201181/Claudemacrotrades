"""Daily shock comparisons with venue-specific D0, no crossing an explicit blank.

Pass each event's earliest responsive date to analyze. All input dates represent
completed marks on that market's own clock. No prior-looking roll on closures.
"""
from __future__ import annotations
import numpy as np
import pandas as pd

from common import CUT
from states import panel, nearest, conditions
from event_stats import summarize


def _ret(x, y, unit):
    if unit=='bp':
        return 100*(y-x)
    if unit=='diff':
        return y-x
    if unit!='pct':
        raise ValueError(unit)
    return (100*(y/x-1)).where((x>0)&(y>0))


def paths(prices, horizons=(0,1,2), unit='pct'):
    """The reaction at +h ends h session slots after D0. Do not compress NaNs."""
    x = prices.loc[:CUT].astype(float).rename('close')
    assert x.index.is_unique and x.index.is_monotonic_increasing and x.index.tz is None
    t = x.index.to_series()
    base = pd.DataFrame({'pre':t.shift(),'pre_px':x.shift(),'d0_date':t},index=x.index)
    last = t.groupby(t.dt.year).transform('max')
    # Last trading date for the pre-event year, including an unresolved row.
    dec_date = last.shift()
    dec_close = x.reindex(dec_date).set_axis(x.index)
    for h in horizons:
        key = f'd{h}'
        end = x.shift(-h)
        when = t.shift(-h)
        valid = (x.rolling(h+2).count().shift(-h)==h+2)
        # Large gaps that are not ordinary closures do not define a reaction.
        valid &= (t.diff().dt.days.rolling(h+1).max().shift(-h)<=12)
        turn = (base.pre.dt.year != when.dt.year) & when.notna() & base.pre.notna()
        base[key+'_date'] = when
        base[key+'_px'] = end.where(valid)
        base[key] = _ret(base.pre_px,end,unit).where(valid)
        base[key+'_dec'] = _ret(base.pre_px,dec_close,unit).where(valid & turn)
        base[key+'_jan'] = _ret(dec_close,end,unit).where(valid & turn)
        base[key+'_turn'] = dec_date.where(turn)
    if {0,2} <= set(horizons):
        base['fade'] = (base.d2/base.d0.replace(0,np.nan)<=.5+1e-10).astype(float).where(
            base.d0.ne(0) & base.d0.notna() & base.d2.notna())
    return base


def analyze(prices, events, asset, code=None, early=True, horizons=(0,1,2,60),
            start='2015-01-01', unit='pct', max_delay=11, target_date=None):
    """Apply a single state, event and base convention. Returns five dataframes.

    events.date = first possible mark date, events.group = stratum.
    Pass only relevant events for the asset. D0 is the first scheduled row on
    or after date. An explicit blank at the row invalidates that outcome.
    Both parts of a year-crossing observation appear next to the full path.
    """
    x = prices.loc[:CUT].astype(float)
    if x.empty:
        raise ValueError(f'no observations for {asset}')
    state = panel(x,code,early)
    base = paths(x,horizons,unit).join(state.shift())
    base['asset'] = asset
    base = base.loc[start:]
    inputs = events.copy().reset_index(drop=True)
    inputs['date'] = pd.to_datetime(inputs.date)
    if 'group' not in inputs:
        inputs['group'] = 'all'
    conflicts = set(inputs.columns) & set(base.columns)
    if conflicts:
        inputs = inputs.rename(columns={k:'source_'+k for k in conflicts})
    pick = base.index.searchsorted(inputs.date)
    selected = base.reindex(pd.Index(base.index.take(np.minimum(pick,len(base)-1))))
    selected = selected.reset_index(drop=True)
    delay = (selected.d0_date-inputs.date).dt.days
    bad = ~delay.between(0,max_delay) | (pick>=len(base))
    selected.loc[bad,:] = np.nan
    selected['asset'] = asset
    ev = pd.concat([inputs,selected],axis=1).set_index('date').sort_index()
    ev['delay_days'] = (ev.d0_date-ev.index).dt.days
    units = dict(pct='%', bp='bp', diff='points')[unit]
    windows = {}
    turn_parts = []
    for h in horizons:
        k = f'd{h}'
        end = 'D0' if not h else f'D0 +{h} sessions'
        label = ' | background, not caused by the event' if h>2 else ''
        windows[k] = f'last pre close to {end} close ({units})'+label
        if ev[k+'_turn'].notna().any():
            windows[k+'_dec'] = f'pre to last Dec close, {end} path ({units})'+label
            windows[k+'_jan'] = f'last Dec close to {end} close ({units})'+label
        take = ev[k+'_turn'].notna()
        part = ev.loc[take,['asset','group','pre',k+'_turn',k+'_date',k+'_dec',k+'_jan']].copy()
        part.columns = ['asset','group','pre','year_end','end','to_year_end','from_year_end']
        part['horizon'],part['window'] = h,windows[k]
        turn_parts.append(part)
    if 'fade' in ev:
        windows['fade']='D0 nonzero initial move at least half reversed by D0 +2 close (1=yes)'
    groups = [('all',ev)]
    groups += [(f'group {k}',f) for k,f in ev.groupby('group')]
    records = []
    for name, frame in groups:
        masks = [('',pd.Series(True,index=frame.index)), *conditions(frame)]
        for field, mask in masks:
            label = name if not field else (field if name=='all' else f'{name} / {field}')
            sub = frame.loc[mask]
            for k,win in windows.items():
                # One row per segment for the year-crossing paths.
                if k.endswith(('_dec','_jan')) and field:
                    continue
                records.append(summarize(sub,base,k,win,label,asset))
    stats = pd.DataFrame(records)
    target = state.loc[:target_date or CUT].tail(1).copy()
    target['asset'] = asset
    target.index.name = 'as_of'
    complete = [f'd{h}' for h in horizons if h<=2]
    eligible = ev[ev[complete].notna().all(axis=1) & ev.d0_date.lt(target.index[0])]
    eligible = eligible.loc[~eligible.d0_date.duplicated(keep='first')]
    near = nearest(eligible,target.iloc[0])
    return ev,stats,near,target,pd.concat(turn_parts)
