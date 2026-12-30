"""Shared US event panel. Use each asset's own publication calendar. No fills."""
from datetime import date
from functools import lru_cache
from hashlib import sha256

import exchange_calendars as xc
import numpy as np
import pandas as pd

from common import C12, c12_module, state
from public_us import CUT, WORK, SOURCES, fetch, index_close, yields


def hy_spreads():
    """Same ICE BofA US High Yield OAS series, bp. Test every overlapping print."""
    old = pd.read_json(fetch('hy_archive.json')).set_index('date').value
    old = pd.to_numeric(old, errors='coerce').dropna()
    new = pd.read_csv(fetch('hy_update.csv'), parse_dates=['observation_date'],
                      index_col='observation_date').BAMLH0A0HYM2.dropna()
    both = old.index.intersection(new.index)
    assert len(both) >= 300 and (old.loc[both] - new.loc[both]).abs().max() < 1e-8
    x = new.combine_first(old).sort_index().loc[:CUT].mul(100).round()
    assert x.index.is_unique and x.index.max() == pd.Timestamp('2026-12-16')
    return x


@lru_cache
def leveraged():
    """Use only TFF futures-only E-mini and classic 10y note contracts.

    Adopt C12's dated dissemination calendar for CME group, including the new
    December 2026 frequency. A 15:30 release misses a 13:00 equity close.
    """
    tf = c12_module('tff')
    tf.MARKETS.update(ES='13874A', TY='043602')
    clock = C12 / 'tff_calendar.csv'
    assert sha256(clock.read_bytes()).hexdigest() == '1c26c51b302c57956d2fc86e7847d25f830bfe497370fd950409c431cfaeed88'
    panel = {}
    for yr in range(2010, 2027):
        p = tf.annual(fetch(f'tff{yr}.zip'))
        assert all(d.year == yr for d, _ in p)
        panel.update(p)
    back = tf.annual(fetch('back.zip'))
    panel.update({k: v for k, v in back.items() if k[0] < tf.FIRST})
    clocks = tf.publication_dates(panel, True, False)
    for d in (date(2026, 12, 8), tf.LAST):
        key = f'cftc{d}.htm'
        SOURCES[key] = tf.report_url(d)
        assert tf.weekly(fetch(key), d, panel) == clocks[d]
    hist = tf.history(panel, clocks)
    early = xc.get_calendar('XNYS', start='1988-01-01', end=CUT).early_closes
    series = {}
    for name in ('ES', 'TY'):
        releases = sorted({g for (c, d), g in hist[2].items() if c == tf.MARKETS[name] and d >= tf.FIRST})
        rows = []
        for day in releases:
            snap = tf.state(name, day, hist)
            real = pd.Timestamp(day)
            snap['available'] = real + pd.Timedelta(days=int(real in early))
            rows.append(snap)
        tab = pd.DataFrame(rows).set_index('available')
        for field in ('tff_date', 'tff_release'):
            tab[field] = pd.to_datetime(tab[field])
        assert (tab.tff_date < tab.tff_release).all() and (tab.tff_release <= tab.index).all()
        assert tab.tff_date.iloc[-1].date() == date(2026, 12, 14)
        series[name] = tab
    return series


def forward(x, horizons, is_yield=False):
    """Forward measurements on observed sessions, always from the day-0 mark."""
    d = x.index.to_series()
    out = {}
    for h in horizons:
        shifted = x.shift(-h)
        out[f'f{h}'] = ((shifted - x).mul(100).round(8) if is_yield else
                        (shifted / x - 1) * 100)
        out[f'end{h}'] = d.shift(-h)
    return pd.DataFrame(out, index=x.index)


def build(asset):
    """Event-day characteristics stay separate from last-close states."""
    if asset not in ('SOX', 'SPX'):
        raise ValueError(asset)
    sp = asset == 'SPX'
    px = index_close(asset)
    y = yields()[10].dropna()
    hy = hy_spreads().reindex(px.index)
    h = (1, 5, 20) if sp else (5, 20, 60)
    panel = forward(px, h)
    panel['pre'] = px.index.to_series().shift()
    panel['jump'] = (px / px.shift() - 1) * 100
    panel['hy_bp'] = hy.diff()
    panel['prior_dd'] = (px.shift() / px.shift().rolling(21).max() - 1) * 100
    if sp:
        # Compare exact integer bp or cents for inclusive day-0 boundaries.
        panel['dy'] = y.mul(100).round().diff()
        panel['prior_y'] = y.index.to_series().shift()
        panel['y_high_gap'] = (y.rolling('364D').max() - y).mul(100).round(6)
        panel = panel.join(forward(y, h, True).add_prefix('y'))
        # A touch means at least one future close at or below the day -1 close.
        for k in (5, 20):
            low = px.shift(-k).rolling(k).min()
            panel[f'touch{k}'] = low.le(px.shift()).astype(float).where(low.notna())
        active = ((px * 100).round() * 1000 >= (px * 100).round().shift() * 1025) & panel.dy.ge(8)
        start = '1990-01-01'
    else:
        active = (px * 100).round() * 100 >= (px * 100).round().shift() * 107
        start = '2000-01-01'
    events = panel.loc[active].loc[start:CUT].copy()
    assert events.index[-1] == CUT
    assert events.loc[CUT, [f'f{t}' for t in h] + ['hy_bp']].isna().all()
    base = state(px, tff=leveraged()['ES'] if sp else None)
    assert base.loc[events.index, 'pre_date'].equals(events.pre)
    return px, events, base


def event_states(frame, idx, prefix):
    """Only derived states, window stamps and public CFTC measurements."""
    from common import BLOCKS
    fields = [k for keys in BLOCKS.values() for k in keys if k in frame]
    for key in ('pre_date', 'y2_date', 'fx_5d_start', 'fx_21d_start', 'tff_date', 'tff_release'):
        if key in frame:
            fields.append(key)
    return frame.loc[idx, fields].add_prefix(prefix)


def regenerate():
    """Freeze dated event summaries, without retaining the underlying daily strips."""
    px, sp, base = build('SPX')
    ty = state(yields()[10].dropna(), tff=leveraged()['TY'], is_yield=True)
    _, so, so_state = build('SOX')
    so['also_spx'] = so.index.isin(sp.index)
    sp['also_sox'] = sp.index.isin(so.index)
    for k in range(1, 21):
        prev = (px.shift(-k) <= px.shift()).astype(float).where(px.shift(-k).notna())
        sp[f'back{k}'] = prev
    sp['first_touch'] = sp[[f'back{k}' for k in range(1, 21)]].apply(
        lambda s: next((k for k, v in enumerate(s, start=1) if v == 1), np.nan), axis=1)
    sp = sp.drop(columns=[f'back{k}' for k in range(1, 21)])
    ty_pre = event_states(ty, sp.index, 'ty_')
    sp = sp.join(event_states(base, sp.index, 'sp_')).join(ty_pre)
    so = so.join(event_states(so_state, so.index, 'so_'))
    for key, df in [('t04', sp), ('t05', so)]:
        df.to_csv(WORK.parent / 'code' / f'{key}_events.csv', float_format='%.12g',
                  date_format='%Y-%m-%d', index_label='day0', lineterminator='\n')


def replay(key, prefix):
    """Return event outcomes and the saved state only. The current row has no outcomes."""
    df = pd.read_csv(WORK.parent / 'code' / f'{key}_events.csv', parse_dates=['day0'], index_col='day0')
    assert df.index.is_monotonic_increasing and df.index.is_unique and df.index[-1] == CUT
    pre = df.filter(regex=f'^{prefix}').rename(columns=lambda c: c[len(prefix):])
    for field in ('pre_date', 'y2_date', 'tff_date', 'tff_release'):
        if field in pre:
            pre[field] = pd.to_datetime(pre[field])
            assert not (pre[field] >= df.index).any()
    pre.attrs.update(unit='bp' if prefix == 'ty_' else '%', rate='US 2y')
    return df, pre


if __name__ == '__main__':
    regenerate()
