"""Shared D07b estimation. The measurement and decision rules are in ../rules.md."""
from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
from math import sqrt
from pathlib import Path
import os
import re

import numpy as np
import pandas as pd
from scipy.stats import t as student

DRAWS = 1000
SEED = 20261221
SAMPLES = ('is', 'holdout', 'main', 'pre')
ROOT = Path(__file__).resolve().parents[1]
NA = np.nan


@dataclass
class Result:
    events: pd.DataFrame
    summary: pd.DataFrame
    robustness: pd.DataFrame
    cells: pd.DataFrame


def _rows(frame, direction, is_event):
    """Fail on unscreened missing endpoints and duplicate daily observations."""
    cols = ['date', 'entry', 'exit', 'gross', 'cost']
    if is_event:
        cols += ['w', 'ma50', 'ma200']
    df = frame.copy() if len(frame) else pd.DataFrame(columns=cols)
    missing = set(cols) - set(df.columns)
    if missing:
        raise ValueError(f'Missing {sorted(missing)}')
    for key in ('date', 'entry', 'exit'):
        x = pd.to_datetime(df[key])
        if x.dt.tz is not None or x.isna().any() or not x.equals(x.dt.normalize()):
            raise ValueError(f'{key} must contain local, date-only marks')
        df[key] = x
    if (df['entry'] > df['exit']).any():
        raise ValueError('Exit before entry')
    for key, default in [('era', 'main'), ('stratum', 'all')]:
        if key not in df:
            df[key] = default
        if df[key].isna().any():
            raise ValueError(f'Missing {key}')
        df[key] = df[key].astype(str)
    if not df.era.isin(['main', 'pre']).all():
        raise ValueError('Bad era')
    keys = ['era', 'date'] if is_event else ['era', 'stratum', 'date']
    if df.duplicated(keys).any():
        raise ValueError(f'Duplicate {keys}')
    for k in cols[3:]:
        df[k] = pd.to_numeric(df[k]).astype(float)
    if not np.isfinite(df[['gross', 'cost']]).all().all() or (df.cost < 0).any():
        raise ValueError('Invalid cost or return')
    if is_event:
        for key in ('ma50', 'ma200'):
            if not df[key].dropna().isin([0, 1]).all():
                raise ValueError(f'{key} expects a 0/1 flag')
    df['net'] = direction * df.gross - df.cost
    return df.sort_values(keys).reset_index(drop=True)


def split(events):
    """Allocate whole events in time order. The earlier extension never enters the split."""
    events = events.copy()
    main = events.loc[events.era.eq('main')].sort_values('date')
    n_test = (3 * len(main) + 9) // 10
    if 'sample' not in events:
        events['sample'] = np.where(events.era.eq('pre'), 'pre', 'is')
        events.loc[main.tail(n_test).index, 'sample'] = 'holdout'
    if (not events['sample'].isin(('is', 'holdout', 'pre')).all()
            or not events['sample'].eq('pre').equals(events.era.eq('pre'))):
        raise ValueError('Invalid split labels')
    held = events.loc[events['sample'].eq('holdout'), 'date']
    train = events.loc[events['sample'].eq('is'), 'date']
    if len(held) != n_test or (len(train) and train.max() >= held.min()):
        raise ValueError('Split must reserve the last ceil(0.3 * n) complete main events')
    if not len(held):
        return events, None
    january = pd.Timestamp(held.min().year, 1, 1)
    boundary = held.min() if len(train) and train.max() >= january else january
    return events, boundary


def panel(events, controls, sample, boundary):
    if sample in ('pre', 'main'):
        return events[events.era.eq(sample)], controls[controls.era.eq(sample)]
    x = events[events['sample'].eq(sample)]
    c = controls[controls.era.eq('main')]
    if boundary is None:
        return x, c.iloc[:0]
    return x, c[c.date.lt(boundary) if sample == 'is' else c.date.ge(boundary)]


def _disjoint(start, end):
    """Earliest finish gives a maximum set of windows sharing no calendar date."""
    count, last = 0, -np.inf
    for i in np.argsort(end, kind='stable'):
        if start[i] > last:
            last = end[i]
            count += 1
    return count


def stats(x, lag_days):
    """Bartlett sandwich on actual date gaps, with the n/(n-1) correction."""
    v = x.net.to_numpy(dtype=float)
    n = len(v)
    hits = int((v > 0).sum())
    se = t = p = NA
    span = lag_days
    independent = 0
    if n:
        start = x.entry.to_numpy(dtype='datetime64[D]').astype(int)
        end = x.exit.to_numpy(dtype='datetime64[D]').astype(int)
        independent = _disjoint(start, end)
        span = max(lag_days, int((end - start).max()))
        if n > 1 and v.max() > v.min():
            u = v - v.mean()
            w = np.maximum(0., 1. - abs(start[:, None] - start) / (span + 1.))
            se = sqrt(max(0., float(u @ w @ u)) / (n * (n - 1)))
            if se > 0:
                t = float(v.mean() / se)
                p = float(student.sf(t, n - 1))
    return dict(n=n, hits=hits, hit_pct=100. * hits / n if n else NA,
                mean=v.mean() if n else NA, median=np.median(v) if n else NA, t=t, se=se, p=p,
                lag_days=span, disjoint=independent, first=x.date.min(), last=x.date.max(),
                gross_mean=x.gross.mean(), gross_median=x.gross.median(), avg_cost=x.cost.mean(),
                worst=v.min() if n else NA, best=v.max() if n else NA)


def _rng(variant, sample, kind):
    token = f'{SEED}|{variant}|{sample}|{kind}'.encode()
    return np.random.default_rng(int.from_bytes(sha256(token).digest()[:8], 'big'))


def _sums(rng, values, count, replace):
    """One vector element per draw, each with its own independent selection."""
    if count == 1 or replace:
        return values[rng.integers(len(values), size=(DRAWS, count))].sum(axis=1)
    return np.fromiter((rng.choice(values, size=count, replace=False).sum()
                        for _ in range(DRAWS)), dtype=float, count=DRAWS)


def _null(x, c, variant, sample, kind):
    """Condition on clock and window. Permute membership, never just the order of the payoffs."""
    matched = kind == 'matched'
    rng = _rng(variant, sample, kind)
    keys = ['stratum']
    if matched:
        x = x.assign(month=x.date.dt.month, weekday=x.date.dt.weekday)
        c = c.assign(month=c.date.dt.month, weekday=c.date.dt.weekday)
        keys.extend(['month', 'weekday'])
    draws = np.zeros(DRAWS)
    cells = []
    for key, rows in x.groupby(keys, sort=True):
        select = np.ones(len(c), dtype=bool)
        for name, value in zip(keys, key, strict=True):
            select &= c[name].to_numpy() == value
        other = c.net.to_numpy()[select]
        n = len(rows)
        replacement = matched and 0 < len(other) < n
        pool = other if matched else np.concatenate([other, rows.net.to_numpy()])
        cells.append(dict(variant=variant, sample=sample, null=kind, **dict(zip(keys, key)),
                          events=n, non_events=len(other), pool=len(pool), replacement=replacement))
        if len(other):
            draws += _sums(rng, pool, n, replacement)
    gaps = sum(not r['non_events'] for r in cells)
    values = dict(draws=0, rank=NA, p=NA, below=NA, tied=NA, null_mean=NA, q05=NA, q95=NA,
                  min_pool=min((r['non_events'] for r in cells), default=0),
                  missing_cells=gaps, short_cells=sum(r['replacement'] for r in cells))
    if len(x) and not gaps:
        draws /= len(x)
        actual = x.net.mean()
        # Arithmetic ties should remain ties despite reordering and summing in groups.
        tied = np.isclose(draws, actual, rtol=1e-12, atol=1e-13)
        below = int(((draws < actual) & ~tied).sum())
        ties = int(tied.sum())
        values.update(draws=DRAWS, rank=100. * (below + .5 * ties) / DRAWS,
                      p=(1 + DRAWS - below) / (DRAWS + 1), below=below, tied=ties,
                      null_mean=draws.mean(), q05=np.quantile(draws, .05), q95=np.quantile(draws, .95))
    return {f'{kind}_{k}': v for k, v in values.items()}, cells


def robustness(x, lag_days):
    if x.empty:
        return
    omit = x.net.idxmax()
    yield dict(split='drop_best', bucket='remaining', dropped=x.at[omit, 'date'],
               **stats(x.drop(omit), lag_days))
    labels = {
        'decade': (x.date.dt.year // 10 * 10).astype(str) + 's',
        'w': x.w.gt(0).map({True: 'up', False: 'flat_or_down'}).where(x.w.notna()),
        'ma50': x.ma50.map({0.: 'at_or_below', 1.: 'above'}),
        'ma200': x.ma200.map({0.: 'at_or_below', 1.: 'above'}),
        'trend': (2 * x.ma50 + x.ma200).map(
            {0: 'below_both', 1: 'above_200_only', 2: 'above_50_only', 3: 'above_both'}),
    }
    for split_name, group in labels.items():
        for bucket, subset in x.groupby(group.fillna('unknown'), sort=True):
            yield dict(split=split_name, bucket=bucket, dropped=pd.NaT, **stats(subset, lag_days))


def evaluate(variant, events, controls, *, direction, unit='%', lag_days=7, description=''):
    if not re.fullmatch('[A-Za-z0-9_]+', variant) or direction not in (-1, 1) or lag_days < 1:
        raise ValueError('Expected a simple variant ID, sign and positive bandwidth')
    e, boundary = split(_rows(events, direction, True))
    c = _rows(controls, direction, False)
    if not e[['era', 'date']].merge(c[['era', 'date']]).empty:
        raise ValueError(f'{variant}: event anchors in non-event pool')
    # Optional finite-pool audit. Keep the eligible dates in external scratch only.
    if variant in os.getenv('D07_AUDIT_VARIANTS', '').split(','):
        work = Path(os.environ['D07_WORK']).resolve() / 'pools'
        if work.is_relative_to(ROOT.parent.parent):
            raise ValueError('Keep non-event panels outside the repository')
        work.mkdir(parents=True, exist_ok=True)
        held, other = panel(e, c, 'holdout', boundary)
        fields = ['date', 'entry', 'exit', 'stratum', 'net']
        sample = pd.concat([held[fields].assign(event=True), other[fields].assign(event=False)])
        sample.to_csv(work / f'{variant}.csv', index=False, float_format='%.17g')
    e['variant'] = variant
    e['unit'] = unit
    e['direction'] = direction
    head = ['variant', 'sample', 'era', 'date', 'entry', 'exit', 'unit', 'direction',
            'gross', 'cost', 'net', 'w', 'ma50', 'ma200', 'stratum']
    e = e[head + [k for k in e if k not in head]]
    results, diag, cells = [], [], []
    for label in SAMPLES:
        x, pool = panel(e, c, label, boundary)
        row = dict(variant=variant, sample=label, **stats(x, lag_days), unit=unit,
                   direction=direction, description=description, control_boundary=boundary)
        for kind in ('matched', 'shuffle'):
            fields, support = _null(x, pool, variant, label, kind)
            row.update(fields)
            cells.extend(support)
        results.append(row)
        diag.extend(dict(variant=variant, sample=label, unit=unit, **check)
                    for check in robustness(x, lag_days))
    return Result(e, pd.DataFrame(results), pd.DataFrame(diag), pd.DataFrame(cells))


def export(df, path):
    df.to_csv(path, index=False, float_format='%.12g', date_format='%Y-%m-%d', lineterminator='\n')


def publish(item, results):
    """Write event-level evidence, diagnostics and simulation counts. No raw return panels."""
    if not re.fullmatch(r'i0[1-6]', item):
        raise ValueError(item)
    results = list(results)
    out = ROOT / item
    data = {}
    for key in ('summary', 'robustness', 'events', 'cells'):
        parts = [getattr(r, key) for r in results if not getattr(r, key).empty]
        if not parts:
            raise ValueError(f'{item}: no {key} to publish')
        data[key] = pd.concat(parts, ignore_index=True)
    if data['summary'].duplicated(['variant', 'sample']).any():
        raise ValueError('Variant ID reused')
    for key, df in data.items():
        export(df, out / f'{key}.csv')
    return data['summary']


def bh(p):
    """Benjamini–Hochberg adjusted p-values in input order, including every registered cell."""
    p = np.asarray(p, dtype=float)
    if p.ndim != 1 or not np.isfinite(p).all() or not ((p >= 0) & (p <= 1)).all():
        raise ValueError('Invalid p value')
    order = np.argsort(p, kind='stable')
    adjusted = np.empty_like(p)
    scaled = p[order] * len(p) / np.arange(1, len(p) + 1)
    adjusted[order] = np.minimum(1., np.minimum.accumulate(scaled[::-1])[::-1])
    return adjusted
