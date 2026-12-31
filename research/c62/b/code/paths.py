"""Forward paths by observed session, for use from the pack directory.

paths(bars, s, h) aligns by row with states.read() and states.build().
Up and down always refer to the quoted direction. The weekly judge is applied
later, so a placebo or a control can reuse the very same path.
"""
from __future__ import annotations
import numpy as np
import pandas as pd
from numpy.lib.stride_tricks import sliding_window_view

BARRIERS = ((1., '1'), (1.5, '1p5'), (2., '2'))
BASE_FIELDS = ('range_u','range_21_u','range_ratio','range_scaled',
               'rv_u','rv_21_u','rv_ratio','end_1u','end_sqrt_u',
               'high_low','close_only','mixed','close_range_u','prior_high_low')
EDGE_FIELDS = ('up','down','first_up','first_down','tie','both','neither',
               'close_up','close_down','first_day_mass')
PATH_FIELDS = BASE_FIELDS + tuple(key + tag for _,tag in BARRIERS for key in EDGE_FIELDS)


def _divide(a, b):
    return np.divide(a, b, out=np.full_like(a, np.nan, dtype=float), where=b>0)


def _segment(d, u, h):
    """Return valid row numbers within one segment and the endpoint vectors."""
    scale = 100. if d['class'].iat[0]=='yields' else 1.
    c,hi,lo = (d[name].to_numpy(dtype=float)*scale for name in ('close','high','low'))
    hl = d.basis.eq('high_low').to_numpy(dtype=bool)
    t = np.arange(22, len(d)-h-1)
    era = np.asarray(d.index.year<2019)
    t = t[(u[t]>0) & np.isfinite(u[t]) & (era[t]==era[t+1+h])]
    if not len(t):
        return t, {}
    unit = u[t]
    entry = c[t+1]
    def ahead(x):
        return sliding_window_view(x,h)[t+2]
    def before(x):
        return sliding_window_view(x,21)[t-21]

    # Entry close is a reference level, never part of the high-low sample.
    future, top, bottom = ahead(c), ahead(hi), ahead(lo)
    rng = top.max(axis=1)-bottom.min(axis=1)
    prev = before(hi).max(axis=1)-before(lo).min(axis=1)
    sq = np.square(np.diff(c,prepend=np.nan))
    post_sd = np.sqrt(ahead(sq).mean(axis=1))
    pre_sd = np.sqrt(before(sq).mean(axis=1))
    end = np.abs(future[:,-1]-entry)
    nhl = ahead(hl).sum(axis=1)
    root_h = np.sqrt(h)
    out = dict(
        range_u=rng/unit, range_21_u=prev/unit, range_ratio=_divide(rng,prev),
        range_scaled=_divide(rng,prev)*np.sqrt(21./h),
        rv_u=post_sd/unit, rv_21_u=pre_sd/unit, rv_ratio=_divide(post_sd,pre_sd),
        end_1u=end<=unit, end_sqrt_u=end<=unit*root_h,
        high_low=nhl==h, close_only=nhl==0, mixed=(nhl>0)&(nhl<h),
        close_range_u=np.ptp(future,axis=1)/unit,
        prior_high_low=before(hl).all(axis=1))
    top -= entry[:,None]
    bottom = entry[:,None]-bottom
    close_up = future.max(axis=1)-entry
    close_down = entry-future.min(axis=1)
    for k,tag in BARRIERS:
        level = (k*root_h)*unit
        def first(x):
            hit = x>=level[:,None]
            return np.where(hit.any(axis=1),hit.argmax(axis=1)+1,h+1)
        a,b = first(top), first(bottom)
        up,down = a<=h, b<=h
        side = dict(up=up,down=down,first_up=a<b,first_down=b<a,
                    tie=up&(a==b),both=up&down,neither=~(up|down),
                    close_up=close_up>=level,close_down=close_down>=level,
                    first_day_mass=np.where(up|down,np.minimum(a,b),0))
        out.update({key+tag:v for key,v in side.items()})
    return t,out


def paths(bars, s, h):
    """Return one row per signal date. Missing horizon or invalid U gives NaN.

    Positions t+2 through t+1+h follow the next close. The comparison range
    and RMS of one-session changes use observations t-21 through t-1. Each
    threshold is in U times sqrt(h). Marginal touches count once per side.
    Simultaneous first touches have their own category.
    """
    if h not in (5,20,60):
        raise ValueError('Use a registered session horizon')
    if not (bars.index.equals(s.index) and bars.segment.equals(s.segment)
            and bars.market.equals(s.market)):
        raise ValueError('Bars and states must have the same panel ordering')
    n = len(bars)
    unit = s.unit.to_numpy(dtype=float)
    result = np.full((n,len(PATH_FIELDS)),np.nan,dtype=float)
    for positions in bars.groupby('segment',sort=False).indices.values():
        d = bars.iloc[positions]
        if not d.index.is_monotonic_increasing or not d.index.is_unique:
            raise ValueError('Non-unique or unsorted session dates')
        t, values = _segment(d,unit[positions],h)
        if len(t):
            result[positions[t]] = np.column_stack([values[k] for k in PATH_FIELDS])
    return pd.DataFrame(result,columns=PATH_FIELDS)
