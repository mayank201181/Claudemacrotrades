"""C28 NY sessions with explicit repeat flags on sparse currency feeds.

Yahoo daily OHLC fields have different timing. A London opening is always
labelled by *its own* date, and never represented as a New York close.
"""
from __future__ import annotations

from io import BytesIO

import numpy as np
import pandas as pd

from .instruments import OHLC

# OANDA daily archive. Source pins from C18 (5ebdd80) and C32 (ac78c7f).
BROKER = {
    'USDTHB': 'e651ca492ce3018aadcf40d65d816e34d710720d',
    'USDMXN': 'bd8f7e3ddfd35a6db5bb918e64cf37663c28d53c',
}


def broker_days(frame, b):
    """C32 _broker_days. Add one local calendar day to the 17 NY opening."""
    t = pd.DatetimeIndex(pd.to_datetime(frame.time, unit='s', utc=True)).tz_convert(b.NY)
    if not ((t.hour == 17) & (t.minute == 0) & (t.second == 0)).all():
        raise ValueError('Invalid OANDA session boundary')
    d = t.tz_localize(None).normalize() + pd.Timedelta(days=1)
    if d.has_duplicates:
        raise ValueError('Duplicate broker date')
    x = frame.set_axis(d)
    good = b.terms(x[OHLC]) & x.volume.gt(0) & x.high.gt(x.low)
    extra = pd.to_datetime(['2016-12-26', '2017-01-02', '2022-12-26'])
    sessions = (d >= b.START) & (d < '2026-12-01') & (d.weekday < 5) & ~b.fx_closed(d) & ~d.isin(extra)
    return x.loc[good & sessions, OHLC].sort_index().assign(segment='OANDA', clock='NY17')


def add_broker(symbol, core, readers, diagnostics):
    """Extend back to the older NY session. THB uses broker bars through November."""
    b, a, f = readers.fx_bars, readers.fx_sources, readers.fx_fetch
    base = f'https://raw.githubusercontent.com/bunqii/OANDA_{symbol}_{symbol}/{BROKER[symbol]}/D/'
    frames = []
    for year in ([2000, 2010, 2020] if symbol == 'USDTHB' else [2000]):
        path = f'OANDA_{symbol}_{symbol}_D_{year}-01-01_to_{year+9}-12-31.parquet'
        frames.append(pd.read_parquet(BytesIO(f.get(base + path)), columns=['time', *OHLC, 'volume']))
    # The prior archive has isolated weekly prints among one-tick placeholders.
    old = broker_days(pd.concat(frames, ignore_index=True), b).loc['2005-01-01':]
    recent = core.loc[core.clock.str.startswith('NY')]
    if diagnostics:
        idx = pd.bdate_range(b.START, b.END)
        reference = np.log(old.close.reindex(idx)).diff().clip(-.05, .05)
        series = np.log(recent.close.reindex(idx)).diff().clip(-.05, .05)
        row = a.corr_shift(series, reference, idx.year >= 2000)
        if row['n_same'] < 30:
            raise ValueError(f'No reference overlap for {symbol}')
        a.DIAGNOSTICS.append(dict(symbol=symbol, field='Yahoo H1 last' if symbol == 'USDTHB'
                                  else 'Duka H1 last', reference='OANDA NY17', period='overlap', **row))
    handoff = pd.Timestamp('2026-12-01') if symbol == 'USDTHB' else recent.index.min()
    prefix = core.loc[core.index < old.index.min()]
    return pd.concat([prefix, old.loc[old.index < handoff],
                      recent.loc[recent.index >= handoff]], verify_integrity=True)


def keep_h1(hours, symbol, bars):
    x = hours.loc[bars.terms(hours)].sort_index()
    if x.index.has_duplicates or x.empty:
        raise ValueError('Missing or duplicate Yahoo hours')
    repeat = x.high.eq(x.low) & x.close.eq(x.close.shift())
    x = x.copy()
    x['suspect'] = ((x.high > x[['open', 'close']].max(axis=1) * 1.02)
                    | (x.low < x[['open', 'close']].min(axis=1) * .98))
    frame = bars.ny_session(symbol, x, 'YahooH')
    return repeat_fields(frame, repeat, bars.days(x.index), x.index.tz_convert(bars.NY).hour)


def repeat_fields(frame, repeat, labels, hr):
    frame = frame.copy()
    # No quote on that calendar date by the cutoff means no observation.
    # A populated but unchanged field is different from an absent field.
    frame['stale'] = repeat.groupby(labels).last().reindex(frame.index).astype(int)
    active = (~repeat).to_numpy() & (hr <= 16)
    last = pd.Series(hr[active], index=labels[active]).groupby(level=0).last()
    frame['fresh_clock'] = last.map(lambda h: 'NY17' if h == 16 else f'NY{h+1:02}_last')
    return frame


def yahoo_hours(symbol, readers):
    b = readers.fx_bars
    doc = readers.fx_fetch.yahoo(symbol, hourly=True)
    meta = doc['meta']
    if meta['exchangeTimezoneName'] != 'Europe/London' or meta.get('currency') != symbol[3:]:
        raise ValueError(f'Wrong feed identity for {symbol}')
    idx = pd.to_datetime(doc['timestamp'], unit='s', utc=True)
    hours = pd.DataFrame(doc['indicators']['quote'][0], index=idx, dtype=float)[OHLC]
    hours = hours.loc[(idx == idx.floor('h')) & (b.days(idx) <= b.END)]
    if hours.empty or b.days(hours.index).min() > b.YH_HOURS:
        raise ValueError('Yahoo H1 window has rolled past the pinned edition. Restore the cache.')
    return keep_h1(hours, symbol, b).loc[b.YH_HOURS:]


def london_proxy(symbol, rows, b):
    """Adapt C28 proxy_daily. Only prior bar information and today's open."""
    r = rows.loc[b.PROXY_START.get(symbol, '2000-01-01'):].copy()
    if symbol == 'USDTWD':
        r = r.loc[(r.index < '2011') | (r.index >= '2017')]
    if symbol == 'USDBRL':
        r = r.loc[(r.index < '2005') | ((r.index >= '2007') & (r.index < '2009'))
                  | (r.index >= '2013')]
    r = r.loc[r.open.gt(0) & np.isfinite(r.open)]
    if symbol == 'USDVND':
        # No ECB dong series. Reject a gross change of unit at the opening.
        rejected = np.log(r.open).diff().abs().gt(np.log(2))
    else:
        rejected = b.opening_check(symbol, r.open)
    r = r.loc[~rejected]
    section = r.index.to_series().diff().gt(pd.Timedelta(days=7)).cumsum()
    section += rejected.cumsum().reindex(r.index)
    label = ('YahooD' + section.astype(str)).replace('YahooD0', 'YahooD')
    prev = r.shift()
    grid = pd.bdate_range(b.START, b.END)
    grid = grid[~b.fx_closed(grid)]
    linked = pd.Series(grid.get_indexer(r.index), index=r.index).diff().eq(1)
    upper = np.maximum(prev.high, r.open)
    lower = np.minimum(prev.low, r.open)
    top, base = np.maximum(prev.open, r.open), np.minimum(prev.open, r.open)
    bounds = prev.open.between(prev.low, prev.high) & prev.low.gt(0) & prev.high.gt(prev.low)
    extreme = (upper > top * 1.02) | (lower < base * .98)
    good = bounds & linked & ~extreme
    repeat = prev.high.eq(prev.low) & prev.open.eq(r.open)
    return pd.DataFrame(dict(open=prev.open.where(linked), high=upper.where(good),
                             low=lower.where(good), close=r.open, segment=label,
                             clock='LON00_proxy', stale=repeat.astype(int),
                             fresh_clock=np.where(repeat, '', 'LON00_proxy')))


def currency(symbol, readers, diagnostics):
    b, a, f = readers.fx_bars, readers.fx_sources, readers.fx_fetch
    if symbol in f.ONSHORE or symbol == 'USDVND':
        # Retain observed repeated quotes instead of dropping the whole day.
        # Keep the dated, separate Dukascopy history for BRL.
        blocks = [yahoo_hours(symbol, readers)]
        if symbol == 'USDBRL':
            direct = b.duka_hours(symbol)
            d = b.ny_session(symbol, direct, 'DukaH')
            blocks.append(d.loc[d.index < b.YH_HOURS])
        core = pd.concat(blocks).sort_index()
        raw = b.yahoo_raw(symbol, False)
        before = b.YH_HOURS if symbol == 'USDBRL' else core.index[0]
        prefix = london_proxy(symbol, raw.loc[raw.index < before], b)
        if len(prefix) >= 22:
            core = pd.concat([prefix, core]).sort_index()
    else:
        callback = a.archive_clock if diagnostics else lambda *_: None
        core = b.assemble(symbol, a.CN_MONTHS, callback)
        if symbol == 'USDCNH':
            replaced = [pd.Timestamp(e['date']) for e in a.EVENTS
                        if e['symbol'] == symbol and e['action'] == 'whole-session replacement']
            core.loc[replaced, 'segment'] = 'Yahoo_CNH_repair'
    if symbol in BROKER:
        core = add_broker(symbol, core, readers, diagnostics)
    if core.empty or core.index[-1] != b.END:
        raise ValueError(f'Incomplete {symbol} archive')
    if 'stale' not in core:
        core['stale'] = 0
    core['stale'] = core.stale.fillna(0).astype(int)
    if 'fresh_clock' not in core:
        core['fresh_clock'] = core.clock
    core['fresh_clock'] = core.fresh_clock.fillna(core.clock.where(core.stale.eq(0), ''))
    if diagnostics and symbol != 'USDVND':
        a.audit_daily(symbol, core)
    return core
