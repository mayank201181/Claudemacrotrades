"""Exact intraday futures, kept separate from benchmark yields and cash equities."""
from __future__ import annotations

import numpy as np
import pandas as pd
from rules import DATA, DAY, MINUTE_NS, WORK, minutes, sign, write_csv
from panel import (BREAK, CUT, FIRST, as_string, control_measures, hour_grid,
                   hour_matches, scales)
from calendar_tests import usable

UNDERLYING = {'TU':'US2Y', 'TY':'US10Y', 'ES':'SPX'}
NY = 'America/New_York'


def session(proxy):
    """Same-session moves only, never an overnight continuous-contract jump."""
    raw = pd.read_parquet(WORK / 'minute' / f'{proxy}_future_5.parquet')
    idx = pd.to_datetime(raw.minute, unit='m',utc=True).dt.tz_convert(NY).dt.tz_localize(None)
    s = pd.Series(raw.close.values,index=pd.DatetimeIndex(idx))
    start, end = ('09:30','16:00') if proxy == 'ES' else ('08:30','15:00')
    a = s.between_time(start,end)
    days = a.groupby(a.index.normalize())
    bars = days.agg(['first','last','min','max','size'])
    f = a.index.strftime('%H:%M')
    stamps = pd.Series(f,index=a.index).groupby(a.index.normalize()).agg(['first','last'])
    full = stamps['first'].eq(start) & stamps['last'].eq(end) & bars['size'].ge(60)
    d = bars.loc[full]
    when = pd.DatetimeIndex(d.index + pd.Timedelta(end+':00')).tz_localize(NY).tz_convert('UTC')
    r = 1e4*(d['last']/d['first']-1)
    ranges = 1e4*(d['max']-d['min'])/d['first']
    # A33 non-FX fallback, applied to previous 21 complete session ranges.
    cost = ranges.rolling(21).mean()*.06
    return when.as_unit('ns').asi8//MINUTE_NS, r.to_numpy(), cost.to_numpy()


def proxy_tests(events, ts, collector):
    rows = []
    valid = usable(events,ts)
    exact = events.precision.eq('minute').to_numpy()
    active = valid & exact[None,:]
    clocks = np.unique(ts[0,exact] % DAY)
    start, end = FIRST//DAY-222, CUT//DAY+1
    origins = np.arange(start,end)[:,None]*DAY + clocks
    public = events.t.loc[events.precision.ne('retrospective')].to_numpy()
    for proxy, target in UNDERLYING.items():
        bars, feed = hour_grid(proxy, clocks, start,end)
        cutoff, r, cost = session(proxy)
        before = np.searchsorted(cutoff,origins,side='left')-1
        normal = scales(r,cutoff,origins,0.)
        normal = np.where((normal > 0) & (origins + 60 <= CUT)
                          & ~((origins<BREAK)&(origins+60>=BREAK)),normal,np.nan)
        v = (bars/normal).ravel()
        fee = (cost[before]/normal).ravel()
        not_news = ~np.isin(origins//DAY,public//DAY)
        controls = hour_matches(bars,feed,normal,not_news)
        med,up,down,_,matched_cost = control_measures(v,controls,fee)
        j = (ts//DAY-start)*len(clocks)+np.searchsorted(clocks,ts % DAY)
        active_j = active & (j >= 0) & (j < len(v))
        j = np.where(active_j,j,0)
        sides = np.array([sign(r.kind,target,r.entity,r.polarity) for r in events.itertuples()])
        if proxy != 'ES':
            sides = -sides
        raw = np.where(active_j, v[j], np.nan)
        z = raw*sides
        ctrl = np.where(active_j, med[j], np.nan)*sides
        hit = np.where(np.isfinite(raw), (z>0).astype(float),np.nan)
        base = np.where(sides > 0,up[j],down[j])
        frame = events[['id','date','kind']].copy()
        frame['proxy'],frame['related_cash'] = proxy, target
        frame['expected'] = sides
        frame['z'] = raw[0]
        frame['matched_z'] = ctrl[0]*sides
        frame['base_hit'] = base[0]
        frame['round_trip_z'] = fee[j[0]]
        frame['net_aligned_z'] = z[0]-fee[j[0]]
        stamps = pd.to_datetime(origins.ravel(), unit='m',utc=True)
        frame['matches'] = ['|'.join(stamps[b[b>=0]].strftime('%Y-%m-%dT%H:%MZ')) for b in controls[j[0]]]
        rows.append(frame.dropna(subset=['z']))
        for kind, group in events.groupby('kind'):
            sl = slice(group.index[0],group.index[-1]+1)
            for measure, x, y in [('median',z,ctrl),('hit',hit,base)]:
                collector.evaluate(group,proxy,'h1',measure,x[:,sl],y[:,sl],z[0,sl],
                                   fee[j[0,sl]],b_fee=matched_cost[j[0,sl]],quoted=raw[0,sl])
    write_csv(pd.concat(rows,ignore_index=True),'proxy_hours.csv')
