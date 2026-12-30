"""D04 close-only state, conditional medians and historical neighbours for topics 3–7.

Use the pinned C12 implementation for prices. Keep signal data out of every
pre-close coordinate. For rates, measure changes and their volatility in bp.
"""
from hashlib import sha256
from importlib.util import module_from_spec, spec_from_file_location

import numpy as np
import pandas as pd

from public_us import CUT, WORK, yields

C12 = WORK / 'c12' / 'code'
PINS = {
    'fx': '6528a46a2afea1a60661f78cfc73de66be68a0ee703a82675f4290768a879e2a',
    'tff': '71065699f4f7ef07a3b5ef97b60a37282f20cf075b04a27fc0991db99fbd1598',
}


def c12_module(name):
    path = C12 / (name + '.py')
    if sha256(path.read_bytes()).hexdigest() != PINS[name]:
        raise ValueError('Wrong C12 source revision. See code/README.md')
    spec = spec_from_file_location('c12_' + name, path)
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _rates(y):
    """C12 rates.yield_window on every available date, before as-of selection."""
    y = y.dropna().sort_index()
    assert y.index.is_unique and np.isfinite(y).all()
    days = y.index.to_series()
    out = pd.DataFrame({'y2_date': days})
    for h, cap in [(5, 12), (21, 40)]:
        ok = days.diff(h).dt.days.le(cap)
        out[f'y2_{h}_bp'] = y.diff(h).mul(100).round(8).where(ok)
    return out


def state(px, y2=None, tff=None, is_yield=False, *, us_lag=0):
    """Inputs are dated closes. Index the returned data by day 0, lagged once.

    y2 in percentage points. us_lag=1 excludes same-day US rates at an earlier
    non-US close. tff, when applicable, is indexed by first eligible publication.
    """
    px = px.dropna().sort_index().astype(float)
    assert isinstance(px.index, pd.DatetimeIndex) and px.index.is_unique
    assert px.index.max() <= CUT and np.isfinite(px).all()
    if not is_yield and not px.gt(0).all():
        raise ValueError('Price must be positive')
    # C12 fx.state includes the separate 252-observation lag for z and RV.
    if not is_yield:
        f = c12_module('fx').state(px)
    else:
        f = pd.DataFrame(index=px.index)
        for h in (5, 21, 63):
            r = px.diff(h).mul(100).round(8)
            prior = r.shift().rolling(252)
            f[f'fx_{h}d_pct'] = r
            f[f'fx_{h}d_start'] = px.index.to_series().shift(h).dt.strftime('%Y-%m-%d')
            f[f'z_{h}d'] = (r - prior.mean()) / prior.std().replace(0, np.nan)
        for span in (50, 200):
            avg = px.rolling(span).mean()
            f[f'ma_{span}'] = avg
            f[f'above_{span}'] = (px > avg).astype(float).where(avg.notna())
        f['fx_pre'] = px
        f['mom_20_sign'] = np.sign(px.diff(20))
        f['from_high_pct'] = (px - px.rolling(252).max()) * 100
        f['from_low_pct'] = (px - px.rolling(252).min()) * 100
        rv = px.diff().mul(100).rolling(20).std() * np.sqrt(252)
        f['rv_20_pct'] = rv
        f['rv_median_pct'] = rv.shift().rolling(252).median()
        f['rv_ratio'] = rv / f.rv_median_pct.replace(0, np.nan)
    f['pre_date'] = px.index
    lookup = px.index - pd.Timedelta(days=us_lag if y2 is None else 0)
    quotes = _rates(yields()[2] if y2 is None else y2)
    matched = quotes.reindex(lookup, method='ffill')
    matched.index = px.index
    f = f.join(matched.where((f.pre_date - matched.y2_date).dt.days.le(5)))
    if tff is not None:
        assert tff.index.is_unique and tff.index.is_monotonic_increasing
        f = f.join(tff.reindex(px.index, method='ffill'))
        assert not f.tff_release.gt(f.pre_date).any()
    # The final observed mark can anchor an unobserved next event.
    out = f.shift()
    out.attrs.update(unit='bp' if is_yield else '%', last=f.iloc[-1].to_dict(),
                     rate='US 2y' if y2 is None else 'local 2y')
    return out


def _target(frame, target, pre=None):
    t = pd.Timestamp(target)
    if pre is None and t in frame.index:
        row = frame.loc[t]
    else:
        cut = pd.Timestamp(pre) if pre is not None else t - pd.Timedelta(days=1)
        if cut >= t:
            raise ValueError('State cutoff must precede event')
        if cut >= frame.index[-1]:
            row = pd.Series(frame.attrs['last'])
        else:
            row = frame.loc[frame.pre_date.le(cut)].iloc[-1]
    assert row.pre_date < t
    return row


# C12 neighbours.ranked: equal weight across available state blocks.
# D04 conditions on the named asset and its 2y, with no scenario or price block.
BLOCKS = {
    'run': ('fx_5d_pct', 'fx_21d_pct', 'fx_63d_pct', 'z_5d', 'z_21d', 'z_63d'),
    'trend': ('above_50', 'above_200', 'mom_20_sign', 'from_high_pct', 'from_low_pct'),
    'rates': ('y2_5_bp', 'y2_21_bp'),
    'position': ('tff_net', 'tff_pctile', 'tff_change'),
    'risk': ('rv_ratio',),
}


def neighbours(history, target_state, complete, n=7):
    """Require finished outcomes and three overlapping nonconstant blocks."""
    losses = {}
    overlaps = pd.Series(0, index=history.index)
    for name, keys in BLOCKS.items():
        parts = {}
        for key in keys:
            if key not in history or pd.isna(target_state.get(key)):
                continue
            sd = history[key].std()
            if np.isfinite(sd) and sd > 1e-10:
                parts[key] = ((history[key] - target_state[key]) / sd) ** 2
        if parts:
            rows = pd.DataFrame(parts)
            overlaps += rows.notna().any(axis=1).astype(int)
            losses[name] = rows.fillna(1.).mean(axis=1)
    dist = pd.DataFrame(losses, index=history.index).mean(axis=1).pow(.5)
    keep = complete & overlaps.ge(3) & dist.notna()
    match = history.loc[keep].copy()
    match['distance'] = dist[keep]
    match['blocks'] = overlaps[keep]
    return match.sort_index(ascending=False).sort_values('distance', kind='stable').head(n)


def _groups(h):
    """Underlying direction, magnitude, trend, front end, volatility and TFF."""
    for span, name in [(5, '1w'), (21, '1m')]:
        r = h[f'fx_{span}d_pct']
        z = h[f'z_{span}d']
        for desc, cond in [('rose', r > 0), ('fell', r < 0), ('flat', r == 0)]:
            if desc != 'flat' or cond.any():
                yield f'{name} {desc}', cond, r
        for desc, cond in [('z ≥ 1', z >= 1), ('−1 < z < 1', z.abs() < 1), ('z ≤ −1', z <= -1)]:
            yield f'{name} {desc}', cond, r
    specs = [('50d MA', 'above_50', 0, 'above', 'at/below'),
             ('200d MA', 'above_200', 0, 'above', 'at/below'),
             ('2y 1w bp', 'y2_5_bp', 0, 'up', 'flat/down'),
             ('2y 1m bp', 'y2_21_bp', 0, 'up', 'flat/down'),
             ('RV / median', 'rv_ratio', 1, '> 1', '≤ 1'),
             ('LF net', 'tff_net', 0, 'long', 'flat/short'),
             ('LF percentile', 'tff_pctile', 50, '> 50', '≤ 50'),
             ('LF weekly Δ', 'tff_change', 0, 'up', 'flat/down')]
    for label, key, bound, yes, no in specs:
        if key not in h:
            continue
        s = h[key]
        measure = None if key.startswith('above') else s
        for test, text in [(s.gt(bound), yes), (s.le(bound), no)]:
            yield f'{label} {text}', test, measure


def fmt(v, digits=2, signed=True):
    if pd.isna(v):
        return '—'
    sign = '+' if signed else ''
    return f'{v:{sign},.{digits}f}'.replace('-', '−')


def table(headers, rows):
    def row(r):
        assert len(r) == len(headers)
        return '| ' + ' | '.join(map(str, r)) + ' |'
    return '\n'.join([row(headers), row(['---'] + ['---:'] * (len(headers) - 1)), *map(row, rows)])


def appendix(frame, outcomes, target, labels, n=7, *, pre=None, ends=None, title=None):
    """Common full split and proximity tables. Each cell uses its own endpoint n.

    outcomes is indexed by historical event date. Pass ends for a per-event
    final horizon date when a stale pre snapshot predates the last signal.
    """
    tgt = _target(frame, target, pre)
    cols = list(labels)
    out = outcomes[cols].sort_index().loc[lambda x: x.index < pd.Timestamp(target)]
    assert out.index.is_unique and out.index.isin(frame.index).all()
    h = frame.loc[out.index].copy()
    assert not (h.pre_date >= h.index).any()
    full = out.notna().all(axis=1) & (out.index <= tgt.pre_date)
    if ends is not None:
        full &= pd.to_datetime(ends.reindex(h.index)).le(tgt.pre_date)
    near = neighbours(h.loc[h.index <= tgt.pre_date], tgt, full.loc[h.index <= tgt.pre_date], n)
    unit = frame.attrs['unit']
    tff = 'tff_net' in h
    rows = []
    for key, selected, measure in _groups(h):
        sample = out.loc[selected]
        med = '—' if measure is None or not selected.any() else fmt(
            measure[selected].median(), 0 if key.startswith(('LF net', 'LF weekly')) else 2)
        cells = [f'{fmt(s.median())} ({s.count()})' if s.count() else '— (0)'
                 for _, s in sample.items()]
        rows.append([key, int(selected.sum()), med, *cells])
    split = table(['Into day 0', 'n', 'Pre median', *labels.values()], rows)
    headers = ['Day 0', 'Distance', f'1w / 1m {unit}', '50 / 200', '2y 1w / 1m bp', 'RV ×']
    if tff:
        headers.append('LF net')
    headers += list(labels.values())
    def quote(r):
        def trend(v):
            return '—' if pd.isna(v) else '↑' if v else '↓'
        cells = [f'{fmt(r.fx_5d_pct)} / {fmt(r.fx_21d_pct)}',
                 f'{trend(r.above_50)} / {trend(r.above_200)}',
                 f'{fmt(r.y2_5_bp, 1)} / {fmt(r.y2_21_bp, 1)}',
                 fmt(r.rv_ratio, signed=False)]
        if tff:
            cells.append(fmt(r.tff_net, 0))
        return cells
    near_rows = [[f'{pd.Timestamp(target):%Y-%m-%d}', 'Marker', *quote(tgt), *(['—'] * len(cols))]]
    for d, r in near.iterrows():
        near_rows.append([f'{d:%Y-%m-%d}', fmt(r.distance, signed=False), *quote(r),
                          *[fmt(out.at[d, c]) for c in cols]])
    if title is None:
        title = 'Pre-event splits and closest past setups'
    summary = (f'{title} · {len(out)} past dates · {len(near)} neighbours')
    caveat = (f"Pre close **{tgt.pre_date:%Y-%m-%d}** · **{frame.attrs['rate']}** "
              f"({tgt.y2_date:%Y-%m-%d})" if pd.notna(tgt.y2_date)
              else f"Pre close **{tgt.pre_date:%Y-%m-%d}** · {frame.attrs['rate']} unavailable")
    if tff and pd.notna(tgt.tff_release):
        caveat += f' · LF dated {tgt.tff_date:%Y-%m-%d}, public {tgt.tff_release:%Y-%m-%d}'
    note = (f'{caveat}. Run-up rows show pre-move sizes in {unit}. '
            'Outcomes are medians (n) from day 0 close. Missing states drop out of their split.')
    return '\n\n'.join([f'<details>\n<summary>{summary}</summary>', note, split,
                        'Closest earlier dates with all shown horizons. ↑ above the mean, ↓ at or below.',
                        table(headers, near_rows), '</details>'])
