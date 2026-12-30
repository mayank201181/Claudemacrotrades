"""Descriptive conditioning for D05. Run scripts from research/d05.

C12 fx.state for positive prices. C12 metrics.condition and neighbours.ranked rules,
adapted to quoted orientation, requested fields, signed changes and arbitrary outcomes.
"""
import sys

import numpy as np
import pandas as pd

from inputs import END, OUTPUT, SRC

sys.path.insert(0, str(SRC.resolve()))
import fx  # git-pinned C12

GROUPS = (('w', 'm', 'zw', 'zm'), ('ma50', 'ma200'), ('y5', 'y21'),
          ('net', 'pctile', 'change'), ('rv', 'dxy5'))
FEATURES = sum(GROUPS, ())[:-1]
LIMIT = dict(rv=1, pctile=50)


def price(asset):
    x = pd.read_csv(OUTPUT / f'{asset}.csv', parse_dates=['date'], index_col='date').value
    x.name = asset
    return x


def _check(x):
    assert isinstance(x.index, pd.DatetimeIndex) and x.index.tz is None
    assert x.index.equals(x.index.normalize()) and x.index.max() <= END
    assert x.index.is_monotonic_increasing and x.index.is_unique and np.isfinite(x).all()


def _rates(y):
    _check(y)
    dates = y.index.to_series()
    z = pd.DataFrame({'ydate': dates})
    for n, maximum in [(5, 12), (21, 40)]:
        gap = (dates - dates.shift(n)).dt.days
        z[f'y{n}'] = (100 * y.diff(n)).round(9).where(gap <= maximum)
    return z


def _asof(x, dates, bound, maxlag=None):
    result = x.reindex(pd.DatetimeIndex(bound), method='ffill',
                       tolerance=None if maxlag is None else pd.Timedelta(days=maxlag))
    result.index = dates
    return result


def _signed(x, scale):
    z = pd.DataFrame({'level': x})
    for n, label in [(5, 'w'), (21, 'm')]:
        r = x.diff(n) * scale
        past = r.shift().rolling(252)
        z[label] = r
        z['z' + label] = (r - past.mean()) / past.std().replace(0, np.nan)
    for n in [50, 200]:
        ma = x.rolling(n).mean()
        z[f'ma{n}'] = (x > ma).astype(float).where(ma.notna())
    vol = (scale * x.diff()).rolling(20).std() * np.sqrt(252)
    z['rv'] = vol / vol.shift().rolling(252).median().replace(0, np.nan)
    return z


def states(asset, px=None, y2=None, kind='price', local=False):
    """Each row is fully backward-looking at that observed mark, never on an event calendar.

    local=True moves US control cutoffs back one calendar day. A provided domestic
    yield series is through its own local date. A boolean vector can flag early cuts.
    """
    x = price(asset) if px is None else px
    _check(x)
    if kind == 'price':
        assert (x > 0).all()
        keys = {'fx_pre': 'level', 'fx_5d_pct': 'w', 'fx_21d_pct': 'm',
                'z_5d': 'zw', 'z_21d': 'zm', 'above_50': 'ma50',
                'above_200': 'ma200', 'rv_ratio': 'rv'}
        z = fx.state(x)[list(keys)].rename(columns=keys)
    elif kind in ('yield', 'spread'):
        z = _signed(x, 100 if kind == 'yield' else 1)
    else:
        raise ValueError(kind)
    dates = x.index
    z.insert(0, 'pre', dates)
    us_cut = dates - pd.to_timedelta(np.asarray(local, dtype=int), unit='D')
    if y2 is None:
        rates, bound = price('US2Y'), us_cut
    else:
        rates, bound = y2, dates
    r = _asof(_rates(rates), dates, bound, maxlag=5)
    z = z.join(r)
    dxy = price('DXY')
    # Do not double-weight DXY's own 5d move in the distance.
    # The DXY bar can be incomplete at a US cash equity close or CMT mark.
    dxy_cut = (dates - pd.Timedelta(days=1)
               if asset in {'US2Y', 'US10Y', 'SPX', 'NDX', 'SOX'} else us_cut)
    z['dxy5'] = (np.nan if asset == 'DXY' else
                 _asof((dxy / dxy.shift(5) - 1) * 100, dates, dxy_cut, maxlag=5))
    pos = pd.read_csv(OUTPUT / 'positions.csv', parse_dates=['report', 'released'])
    pos = pos.loc[pos.asset.eq(asset), ['released', 'report', 'net', 'pctile', 'change']]
    pos = pos.set_index('released', drop=False)
    z = z.join(_asof(pos, dates, us_cut))
    assert (z.ydate.isna() | z.ydate.le(bound)).all()
    assert (z.released.isna() | z.released.le(us_cut)).all()
    return z


def split(df, outcomes):
    """Retain empty buckets, flats and both sides of each C12 contrast."""
    records = []
    for feature in FEATURES:
        x = pd.to_numeric(df[feature], errors='raise').astype(float)
        t = LIMIT.get(feature, 0)
        buckets = {'>': x > t, '<=': x <= t}
        if feature in ('w', 'm'):
            buckets.update({'<': x < 0, '=': x == 0})
        if feature in ('zw', 'zm'):
            buckets.update({'<-1': x < -1, '-1..+1': x.between(-1, 1), '>+1': x > 1})
        for outcome in outcomes:
            y = pd.to_numeric(df[outcome], errors='raise').astype(float)
            for key, mask in buckets.items():
                values = y[mask & np.isfinite(x) & np.isfinite(y)]
                records.append(dict(outcome=outcome, feature=feature, bucket=key, n=len(values),
                                    mean=values.mean(), median=values.median(),
                                    up=(values > 0).sum(), down=(values < 0).sum(),
                                    flat=(values == 0).sum()))
    return pd.DataFrame(records)


def nearest(df, target, outcomes, k=7, own_2y=False):
    """C12 block RMS distance. The caller restricts to comparable past events.

    Equal block weights. Omit unavailable target fields and constants. A missing
    candidate field costs one squared standardized unit. Outcomes filter only.
    """
    x = df.copy()
    fields = pd.Series(0, index=x.index)
    blocks = pd.Series(0, index=x.index)
    possible, losses = 0, []
    for names in GROUPS:
        if own_2y and names == ('y5', 'y21'):
            # A 2y yield event already uses the same bp changes in w and m.
            continue
        parts = {}
        for key in names:
            if key not in x or pd.isna(target.get(key)):
                continue
            values = x[key].astype(float)
            sd = values.std()
            if np.isfinite(sd) and sd > 1e-10:
                parts[key] = ((values - float(target[key])) / sd)**2
        if parts:
            loss = pd.DataFrame(parts)
            blocks += loss.notna().any(axis=1).astype(int)
            fields += loss.count(axis=1)
            possible += len(parts)
            losses.append(loss.fillna(1.).mean(axis=1))
    x['blocks'], x['matched'], x['possible'] = blocks, fields, possible
    x['distance'] = pd.DataFrame(dict(enumerate(losses)), index=x.index).mean(axis=1).pow(.5)
    valid = np.isfinite(x[outcomes].astype(float)).all(axis=1) & blocks.ge(3)
    valid &= pd.to_datetime(x.pre).lt(pd.Timestamp(target.pre))
    return x.loc[valid].sort_values(['distance', 'pre'], ascending=[True, False],
                                    kind='stable').head(k)
