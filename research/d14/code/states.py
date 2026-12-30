"""Adapt C12 fx.state, tff.state and neighbours.ranked to D14 via D13 pre-close snapshots.

Source ba4d863e9534369c48c5da76053eee7df9c95d18, research/c12/code.
Never compact a series around a missing print. For the asset run-up,
the whole interval, including both endpoints, must be observed.
"""
from functools import lru_cache
import numpy as np
import pandas as pd

from common import tff, audit
from markets import treasury

THRESH = dict(week=0,month=0,ma50=0,ma200=0,y2w=0,y2m=0,rv=1,net=0,pctile=50,change=0)
BLOCKS = [('week','month'), ('ma50','ma200'), ('y2w','y2m'), ('rv',), ('net','pctile','change')]


@lru_cache(None)
def rates():
    x = treasury()['2y']
    audit('US 2y', x, 'US Treasury par yield curve CSV (markets.py)', 'US Treasury date', 'US2Y')
    out = pd.DataFrame(index=x.index)
    for name, n, days in [('y2w',5,12), ('y2m',21,40)]:
        ok = (x.rolling(n+1).count() == n+1) & (x.index.to_series().diff(n).dt.days <= days)
        out[name] = (x.diff(n)*100).where(ok)
    out['yield_date'] = x.index
    return out


def panel(series, code=None, early=True):
    """Display quote direction. Use US 2y as common front-end control for these cross-market shocks."""
    x = series.astype(float)
    assert x.index.is_monotonic_increasing and x.index.is_unique and x.index.tz is None
    s = pd.DataFrame(index=x.index)
    for name, n in [('week',5), ('month',21)]:
        s[name] = (100*(x/x.shift(n)-1)).where(x.rolling(n+1).count()==n+1)
    for n in (50,200):
        m = x.rolling(n).mean()
        s[f'ma{n}'] = (x>m).astype(float).where(m.notna()) - .5
    rv = np.log(x.where(x>0)).diff().rolling(20).std() * np.sqrt(252)*100
    s['rv'] = rv / rv.shift().rolling(252).median().replace(0,np.nan)
    when = s.index - pd.Timedelta(days=int(early))
    r = rates().reindex(when, method='ffill', tolerance=pd.Timedelta(days=5-int(early)))
    s[['y2w','y2m','yield_date']] = r.set_axis(s.index)
    if code is not None:
        p = tff(code).rename_axis('published').reset_index().set_index('published',drop=False)
        p = p.reindex(when, method='ffill', tolerance=pd.Timedelta(days=14)).set_axis(s.index)
        s[['net','change','pctile','published','position']] = p[['net','change','pctile','published','position']]
    else:
        s[['net','change','pctile']] = np.nan
    return s


def nearest(hist, target, n=5, scale=None):
    """C12 block-balanced z distance, missing penalty of 1, at least 3 matched blocks."""
    loss = {}
    present = pd.Series(0, index=hist.index)
    for block in BLOCKS:
        parts = {}
        for k in block:
            sd = (hist if scale is None else scale)[k].std()
            if pd.notna(target[k]) and np.isfinite(sd) and sd>1e-10:
                parts[k] = ((hist[k]-target[k])/sd)**2
        if parts:
            z = pd.DataFrame(parts)
            present += z.notna().any(axis=1).astype(int)
            loss[block[0]] = z.fillna(1.).mean(axis=1)
    q = hist.copy()
    q['blocks'] = present
    q['distance'] = pd.DataFrame(loss,index=q.index).mean(axis=1).pow(.5)
    return q.loc[present>=3].sort_index(ascending=False).sort_values('distance', kind='stable').head(n)


def conditions(rows):
    for k, t in THRESH.items():
        if rows[k].notna().any():
            yield f'{k} > {t}', rows[k]>t
            yield f'{k} <= {t}', rows[k]<=t
