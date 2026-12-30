"""Daily shock comparisons with venue-specific D0, no crossing an explicit blank.

Pass each event's earliest responsive date to analyze. All input dates represent
completed marks on that market's own clock. No prior-looking roll on closures.
"""
from __future__ import annotations
import numpy as np
import pandas as pd

from common import CUT
from states import panel, nearest, conditions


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
