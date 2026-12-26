"""Intraday reversal test. Require one intact minute source throughout the path."""
from __future__ import annotations

import numpy as np
import pandas as pd

from panel import BREAK, CUT, nearest
from rules import DATA, DAY, WORK


def extract(t, prices, sought):
    j = np.searchsorted(t, sought).clip(0, len(t)-1)
    return np.where(t[j] == sought, prices[j], np.nan)


def paths(origin, first, ends):
    """Half retraced at any NY close from the hour end through close +5."""
    change = first - origin
    retraced = (ends-origin[:,None])*np.sign(change[:,None]) <= .5*np.abs(change[:,None])
    ok = np.isfinite(ends).all(axis=1) & np.isfinite(change) & (change != 0)
    return np.where(ok, retraced.any(axis=1).astype(float), np.nan)


def hour_fades(series, times, z, sources, public):
    """At least 0.5z in hour one. Match its direction, clock and size band."""
    files = pd.read_csv(DATA/'intraday_coverage.csv')
    ids = files.index[files.market.eq(series.name) & files.series.eq('OANDA') & files.minutes.eq(1)]
    if not len(ids):
        return None
    assert len(ids) == 1
    source = ids[0]
    minute = pd.read_parquet(WORK/'minute'/files.at[source,'file'])
    t, p = minute.minute.to_numpy(), minute.close.to_numpy()
    valid = (sources == source+1) & (np.abs(z) >= .5)
    pos = np.flatnonzero(valid)
    j = np.searchsorted(series.bell,times[pos],side='right')
    k = np.minimum(j+5, len(series.bell)-1)
    good = ((k == j+5) & (series.bell[j] >= times[pos]+60) & (series.bell[k] <= CUT)
            & (series.bell[k]-times[pos] <= 14*DAY)
            & ~((times[pos]<BREAK) & (series.bell[k] >= BREAK)))
    pos, j = pos[good], j[good]
    at = times[pos]
    ends = series.bell[j[:,None]+np.arange(6)]
    move = paths(extract(t,p,at),extract(t,p,at+60),extract(t,p,ends))
    outcome = np.full(z.shape, np.nan)
    outcome[pos] = move
    # Five weeks between initial dates leaves the entire earlier path in the past.
    allowed = np.isfinite(outcome) & ~np.isin(times//DAY,public//DAY)
    band = np.digitize(np.abs(z),[.5,1.,2.])
    ctrl = np.full((len(z),3),-1,dtype='int32')
    finite = np.flatnonzero(np.isfinite(outcome))
    for i in range(0,len(finite),5000):
        q = finite[i:i+5000,None]
        past = times[q]-7*DAY*np.arange(5,53)
        candidates = np.searchsorted(times,past).clip(0,len(times)-1)
        mask = ((times[candidates] == past) & allowed[candidates] & (band[candidates] == band[q])
                & (z[candidates]*z[q] > 0))
        take,ok = nearest(np.abs(z[candidates]-z[q]),mask)
        ctrl[q.ravel()] = np.where(ok,np.take_along_axis(candidates,take,-1),-1)
    n = (ctrl>=0).sum(axis=1)
    matched = np.where(ctrl>=0,outcome[ctrl],0.).sum(axis=1)/np.where(n,n,np.nan)
    return outcome, matched, ctrl
