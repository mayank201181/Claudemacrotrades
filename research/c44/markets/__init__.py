"""Public non-energy C44 panel. Prices and caches must stay outside Git."""
from __future__ import annotations

import numpy as np
import pandas as pd

from .cash import RATES, indices, sovereign
from .currencies import clock_diagnostics, load_fx
from .metadata import describe
from .readers import CONTEXT, OHLC, cached, directory, readers


def changes(x, percent, schedule=None):
    """No price bridge over a missing scheduled FX close, roll or basis break."""
    missing = x.index.to_series().diff().gt(pd.Timedelta(days=7))
    if schedule is not None:
        where = schedule.get_indexer(x.index)
        if (where < 0).any():
            raise ValueError('Unexpected session')
        missing |= pd.Series(where, index=x.index).diff().gt(1)
    blocked = missing | x['roll'] | x.segment.ne(x.segment.shift())
    x['change'] = x.close.diff().mask(blocked)
    if percent:
        if not x.close.gt(0).all():
            raise ValueError('Nonpositive log price')
        x['move'] = (100 * np.log(x.close).diff()).mask(blocked)
    else:
        x['move'] = x.change
    return x


def prepare(key, frame, r):
    x = frame.copy()
    x.index = pd.DatetimeIndex(x.index, name='date').as_unit('ns')
    if (x.empty or x.index.hasnans or not x.index.is_unique or x.index.tz
            or not x.index.equals(x.index.normalize()) or not x.index.is_monotonic_increasing
            or not np.isfinite(x.close).all() or x.index.max() > pd.Timestamp(r.sources.END)):
        raise ValueError('Unusable panel for ' + key)
    for col in OHLC[:3]:
        if col not in x:
            x[col] = np.nan
    good = (x.high.gt(x.low) & x.open.between(x.low, x.high) & x.close.between(x.low, x.high))
    x.loc[~good, OHLC[:3]] = np.nan
    for flag in ('partial', 'roll', 'cross'):
        x[flag] = x[flag].eq(True) if flag in x else False
    if x.loc[x['cross'], OHLC[:3]].notna().any().any():
        raise ValueError('Cross-derived intraday range')
    if 'segment' not in x:
        x['segment'] = key
    info = describe(key, x, r)
    if key in RATES:
        x['known'] = r.instruments.released(key, x.index, x)
    else:
        x['known'] = x.index
    if (x.known < x.index).any():
        raise ValueError('A mark predates observation')
    x = x.loc[x.known <= '2026-12-26'].copy()
    schedule = None
    if info['asset'] == 'FX':
        grid = pd.bdate_range(x.index[0], x.index[-1])
        schedule = grid[r.fx._calendar(grid)]
    x = changes(x, info['unit'] == '%', schedule)
    x.attrs.update(info)
    return x


def coverage(marks):
    rows = []
    for key, x in sorted(marks.items()):
        good = x.dropna(subset=OHLC)
        rows.append(dict(**x.attrs, first=x.index.min(), last=x.index.max(),
                         n=len(x), ohlc=len(good), partial_ohlc=int(good.partial.sum()),
                         derived_close=int(x['cross'].sum()), first_ohlc=good.index.min(),
                         last_ohlc=good.index.max(), last_public=x.known.max(),
                         rolls=int(x['roll'].sum()), missing_steps=int(x.change.isna().sum() - 1)))
    panel = pd.DataFrame(rows)
    for month in ('jan', 'jul'):
        clock = panel[month + '_utc'].replace('', np.nan)
        panel[month + '_order'] = clock.rank(method='dense').astype('Int64')
    return panel


def load(work, offline=True, *, diagnostics=True):
    """Read public data. Run diagnostics=False for pre-freeze ingestion only."""
    root = directory(work)
    r = readers(root)
    c = r.sources.Cache(root, offline=offline)
    frames = indices(c, r)
    frames.update(sovereign(c, r.sources))
    frames.update(load_fx(root, r, c.receipts, offline))
    for key, url in CONTEXT.items():
        cached(root / 'context', key, url, c.receipts, offline)
    marks = {key: prepare(key, frame, r) for key, frame in frames.items()}
    panel = coverage(marks)
    if panel.requested.sum() != 52 or len(panel[panel.ohlc.gt(0) & panel.role.ne('range audit only')]) < 55:
        raise ValueError('Incomplete non-energy coverage')
    manifest = pd.DataFrame(c.receipts.values()).sort_values('url')
    receipt = root / 'receipts.csv'
    if receipt.exists():
        old = pd.read_csv(receipt).set_index('url').sha256
        if old.to_dict() != manifest.set_index('url').sha256.to_dict():
            raise ValueError('Input set changed. Use a separate external directory to refetch.')
    manifest[['url', 'fetched_utc', 'sha256', 'bytes']].to_csv(receipt, index=False)
    pd.DataFrame(c.checks).to_csv(root / 'overlap.csv', index=False)
    panel.to_csv(root / 'markets.csv', date_format='%Y-%m-%d', index=False)
    rows = [dict(market=k, date=d, rule=v, treatment='omit close-to-close change')
            for k in r.sources.FUT for d, v in marks[k].roll_rule.dropna().items()]
    pd.DataFrame(rows).to_csv(root / 'roll_days.csv', date_format='%Y-%m-%d', index=False)
    if diagnostics:
        clock_diagnostics(root, r, marks).to_csv(root / 'fx_check.csv', index=False, float_format='%.9g')
    return marks


def normal(move, floor):
    prior = move.dropna().abs().rolling(21).mean().shift() * 1.2533
    scale = prior.clip(lower=floor).reindex(move.index)
    return move / scale, prior.lt(floor).reindex(move.index, fill_value=False)


def export_z(marks, work):
    """Post-freeze only. Publish dimensionless diagnostics and counts, never OHLC."""
    root = directory(work)
    series, rows = [], []
    for key, x in sorted(marks.items()):
        z, bound = normal(x.move, x.attrs['floor'])
        big = z.abs().ge(2)
        series.append(pd.DataFrame(dict(market=key, date=x.index, known=x.known, z=z,
                                        big=big.astype(int), floor_bound=bound.astype(int))).dropna())
        for label, mask in [('through 2018', x.index.year < 2019), ('2019-26', x.index.year >= 2019)]:
            rows.append(dict(market=key, period=label, n=int(mask.sum()), valid_z=int(z[mask].count()),
                             big=int(big[mask].sum()), floor_bound=int(bound[mask].sum())))
    pd.concat(series).to_csv(root / 'market_z.csv.gz', index=False, float_format='%.9g',
                             date_format='%Y-%m-%d', compression={'method': 'gzip', 'mtime': 0})
    pd.DataFrame(rows).to_csv(root / 'normal_counts.csv', index=False)
