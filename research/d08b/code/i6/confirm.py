"""Item 6. Run with --cache outside the repository. See README.md."""
import argparse
from pathlib import Path

import numpy as np
import pandas as pd

from load_es import (HERE, bound_bp, break_even_bp, clock_checks, current, fetch, inputs,
                     march_coverage, price_hashes, state, verify_es)

SEED = 20261222
DRAWS = 1000
# Comparators and transfers are part of the selection penalty. None can replace the first row.
CASES = {
    'ES high': ('ES', 'high', 'close'),
    'ES low': ('ES', 'low', 'close'),
    'ES all': ('ES', 'all', 'close'),
    'SPX open': ('SPX', 'high', 'open'),
    'NDX open': ('NDX', 'high', 'open'),
    'SPX close': ('SPX', 'high', 'close'),
    'NDX close': ('NDX', 'high', 'close'),
}


def eligibility(ratio, regime):
    if regime == 'high':
        return ratio > 1
    if regime == 'low':
        return ratio <= 1
    assert regime == 'all'
    return np.ones_like(ratio, dtype=bool)


def annual(name, bars, calendar):
    """D08 t14.history calendar. Apply the next-session entry lag before measuring."""
    asset, regime, basis = CASES[name]
    z = state(bars.close)
    rows = []
    for year in range(bars.index[0].year, 2026):
        signal = z.loc[:f'{year}-12-23'].index[-1]
        dates = calendar[(calendar > signal) & (calendar.year == year)]
        entry, expiry = dates[[0, -1]]
        assert 21 <= signal.day <= 23 and entry.day >= 24 and expiry.day >= 29
        s = z.loc[signal]
        obs = dict(variant=name, year=year, signal=signal, entry=entry, expiry=expiry,
                   sessions=len(dates), ratio=s.ratio, above50=s.above50, week_bp=s.week_bp)
        if (not np.isfinite(s.ratio)) and regime != 'all':
            reason = 'insufficient RV history'
        elif not eligibility(s.ratio, regime):
            reason = 'regime absent'
        elif basis == 'open' and asset == 'SPX' and year < 1962:
            reason = 'no independent open column'
        elif not dates.isin(bars.index).all():
            reason = 'missing session'
        else:
            reason = 'eligible'
            price, close = bars.at[entry, basis], bars.at[expiry, 'close']
            assert price > 0 and close > 0
            obs.update(terminal_bp=1e4 * (close / price - 1), be_bp=break_even_bp(price, close),
                       inside=abs(close / price - 1) < .02,
                       same_as_signal=(price == bars.at[signal, 'close']))
            if name == 'ES high':
                low, high = bars.loc[entry, ['low', 'high']]
                assert low <= price <= high
                lo, hi = bound_bp(low, high, close)
                obs.update(range_min_bp=lo, range_max_bp=hi)
        obs['status'] = reason
        rows.append(obs)
    ledger = pd.DataFrame(rows)
    if name == 'ES high':
        verify_es(ledger)
    good = ledger.status.eq('eligible')
    original = good & ledger.year.ge(2000)
    n_fit = int(.70 * original.sum())
    ledger['sample'] = 'skipped'
    ledger.loc[good & ~original, 'sample'] = 'pre'
    ledger.loc[original, 'sample'] = 'holdout'
    ledger.loc[ledger.index[original][:n_fit], 'sample'] = 'fit'
    return ledger


def describe(x, name, cut):
    """For disjoint annual windows the cluster-robust intercept t is the usual sample t."""
    assert x.year.is_monotonic_increasing and x.year.is_unique
    assert (x.expiry.shift().dropna().to_numpy() < x.entry.iloc[1:].to_numpy()).all()
    y = x.be_bp
    t = y.mean() * np.sqrt(len(y)) / y.std(ddof=1) if len(y) > 1 and y.std() > 0 else np.nan
    return dict(variant=name, cut=cut, n=len(x), inside_pct=100 * (y < 200).mean(),
                median_bp=y.median(), mean_bp=y.mean(), t_cost=t,
                worst_share_pct=100 * y.max() / y.sum() if y.sum() else np.nan)


def slices(name, ledger):
    core = ledger.loc[ledger['sample'].isin(['fit', 'holdout'])]
    yield describe(core, name, 'full')
    for label in ['fit', 'holdout', 'pre']:
        yield describe(ledger.loc[ledger['sample'].eq(label)], name, label)
    yield describe(core.drop(core.be_bp.idxmin()), name, 'drop smallest debit')
    yield describe(core.drop(core.be_bp.idxmax()), name, 'drop one largest debit')
    for decade in (2000, 2010, 2020):
        yield describe(core.loc[core.year.between(decade, decade + 9)], name, str(decade) + 's')
    for label, flag in [('week positive', core.week_bp > 0), ('week flat or down', core.week_bp <= 0),
                        ('above MA50', core.above50), ('at or below MA50', ~core.above50)]:
        yield describe(core.loc[flag], name, label)


def controls(name, bars, dates, length):
    """High-RV controls for high-RV tests. Keep the same entry to exit cash-session count."""
    asset, regime, basis = CASES[name]
    z = state(bars.close).reindex(dates).shift()
    x = bars.reindex(dates)
    a = x[basis]
    b = x.close.shift(1 - length)
    grid = pd.DataFrame(dict(entry=dates, signal=dates.to_series().shift(),
                             expiry=dates.to_series().shift(1 - length), above50=z.above50,
                             be_bp=break_even_bp(a, b), ratio=z.ratio))
    complete = x.close.rolling(length).count().shift(1 - length).eq(length)
    valid = complete & a.gt(0) & z.week_bp.notna() & eligibility(z.ratio, regime)
    # Restrict both draws to original-era year blocks. Exclude all December event windows.
    valid &= dates.year == grid.expiry.dt.year
    valid &= ~((grid.expiry.dt.month == 12) & (grid.expiry.dt.day >= 24))
    # A price-relative 50-session trend must be available at signal.
    valid &= bars.close.rolling(50).mean().reindex(dates).shift().notna()
    result = grid.loc[valid].copy()
    assert result.be_bp.between(0, 200).all()
    return result


def draw_population(events, grids, stream):
    """One random date per event year and a separate, non-overlapping matched calendar.

    Same random priorities per calendar date across related assets and clocks. The
    selected date for a variant is the highest-priority one of its eligible dates.
    For matches, seat the scarcest weekday/month/trend cell first. If it is impossible
    to cover the events without overlapping windows the matched null is unavailable.
    """
    matches = []
    raw = []
    support = []
    for e in events.itertuples():
        g = grids[e.sessions]
        pool = g.loc[g.index.year == e.year]
        matched = g.loc[(g.index.month == e.entry.month) &
                        (g.index.weekday == e.entry.weekday()) &
                        g.above50.eq(e.above50)]
        assert len(pool) and (pool.signal < pool.entry).all()
        assert (matched.entry.dt.weekday == e.entry.weekday()).all()
        assert (matched.entry.dt.month == e.entry.month).all()
        assert matched.above50.eq(e.above50).all()
        # Different variants can have different pools. The date-indexed keys synchronise them.
        u = np.random.default_rng([SEED, e.year]).random((DRAWS, 366))
        win = np.argmin(u[:, pool.index.dayofyear - 1], axis=1)
        raw.append(pool.be_bp.to_numpy()[win])
        matches.append((e.year, matched))
        support.append(dict(variant=e.variant, sample=stream, year=e.year, sessions=e.sessions,
                            shuffled_candidates=len(pool), matched_candidates=len(matched),
                            shuffled_pool_bp=pool.be_bp.mean(), matched_pool_bp=matched.be_bp.mean()))
    direct = np.column_stack(raw).mean(axis=1)
    selected = []
    lefts, rights = [], []
    for year, m in sorted(matches, key=lambda pair: (len(pair[1]), pair[0])):
        if m.empty:
            return direct, None, support
        lo, hi = m.index.to_numpy(), m.expiry.to_numpy()
        valid = np.ones((DRAWS, len(m)), dtype=bool)
        for start, end in zip(lefts, rights):
            valid &= (lo[None, :] > end[:, None]) | (hi[None, :] < start[:, None])
        count = valid.sum(axis=1)
        if not count.min():
            return direct, None, support
        rng = np.random.default_rng([SEED, 12, year])
        k = (rng.random(size=DRAWS) * count).astype(int)
        index = (np.cumsum(valid, axis=1) > k[:, None]).argmax(axis=1)
        assert valid[np.arange(DRAWS), index].all()
        lefts.append(lo[index])
        rights.append(hi[index])
        selected.append(m.be_bp.to_numpy()[index])
    return direct, np.column_stack(selected).mean(axis=1), support


def tail(null, observed):
    """Greater is better after the cost sign has been reversed."""
    if null is None:
        return np.nan, np.nan
    assert len(null) == DRAWS
    return (1 + (null >= observed).sum()) / (DRAWS + 1), 100 * (null < observed).mean()


def inference(ledgers, series, grid_dates):
    results, supports = [], []
    for stream in ('full', 'holdout', 'pre'):
        scores, records = [], []
        for name, ledger in ledgers.items():
            events = (ledger.loc[ledger['sample'].isin(['fit', 'holdout'])] if stream == 'full'
                      else ledger.loc[ledger['sample'].eq(stream)])
            if events.empty:
                continue
            asset, regime, basis = CASES[name]
            if stream == 'pre':
                first = 1962 if asset == 'SPX' and basis == 'open' else series[asset].index[0].year
                last = 1999
            else:
                first, last = (2000 if stream == 'full' else events.year.min()), 2025
            grids = {}
            for length in events.sessions.unique():
                grid = controls(name, series[asset], grid_dates, length)
                grids[length] = grid.loc[(grid.index.year >= first) & (grid.index.year <= last)]
            shuffled, matched, support = draw_population(events, grids, stream)
            supports.extend(support)
            mean = events.be_bp.mean()
            p, rank = tail(-shuffled, -mean)
            pm, rankm = tail(None if matched is None else -matched, -mean)
            sd = shuffled.std(ddof=1)
            assert sd > 0
            scores.append((shuffled.mean() - shuffled) / sd)
            records.append(dict(variant=name, sample=stream, n=len(events), observed_bp=mean,
                                shuffled_mean_bp=shuffled.mean(), shuffled_sd_bp=sd,
                                matched_mean_bp=matched.mean() if matched is not None else np.nan,
                                rank_shuffled=rank, p_shuffled=p, rank_matched=rankm, p_matched=pm,
                                z_observed=(shuffled.mean() - mean) / sd))
        max_z = np.max(np.stack(scores), axis=0)
        for record in records:
            ps, rank = tail(max_z, record['z_observed'])
            assert ps >= record['p_shuffled']
            record.update(p_selected=ps, rank_selected=rank, n_variants=len(records))
            results.append(record)
    return pd.DataFrame(results), pd.DataFrame(supports)


def register(nulls, timing):
    # Keep the original names for the full-era tests, and give every additional
    # inferential look an unambiguous row in the pooled multiplicity register.
    description = {
        'ES high': 'Generic ES next close, high RV, continuous wing break-even',
        'ES low': 'D08 selection guard, low RV, next ES close',
        'ES all': 'D08 selection guard, unconditional, next ES close',
        'SPX open': 'SPX transfer, high RV, next reported open',
        'NDX open': 'NDX transfer, high RV, next reported open',
        'SPX close': 'SPX close-clock audit due to repeated early opens',
        'NDX close': 'NDX close-clock audit due to repeated early opens',
    }
    suffix = {'full': '', 'holdout': ' · holdout', 'pre': ' · pre-2000'}
    rows = []
    for r in nulls.itertuples():
        name = r.variant + suffix[r.sample]
        rows.append(dict(variant=name, role='primary' if name == 'ES high' else 'test', n=r.n,
                         p_shuffled=r.p_shuffled, p_matched=r.p_matched, p_selected=r.p_selected,
                         description=description[r.variant], era=r.sample))
    assert len(rows) == len({r['variant'] for r in rows}) == 18
    for name, role, count, desc in [
        ('Strict March fly', 'unavailable', 0, 'No historical matched simultaneous quotes or complete March state'),
        ('ES daily range', 'diagnostic', len(timing), 'Entry range with daily close expiry'),
        ('ES quarter hour', 'diagnostic', int(timing.bar_min_bp.count()), '10:00 entry bar bounds against the 15:45 expiry bar close'),
        ('SPX500 intraday', 'diagnostic', int(timing.cfd_bp.count()), 'OANDA CFD only where both 10:05 and expiry marks exist'),
        ('Decade, week, trend and deletion cuts', 'diagnostic', None, 'All cuts in robustness.csv'),
    ]:
        rows.append(dict(variant=name, role=role, n=count, description=desc))
    return pd.DataFrame(rows)


def run(cache, out):
    fetch(cache)
    bars = inputs(cache)
    pd.testing.assert_frame_equal(price_hashes(bars), pd.read_csv(HERE / 'price_hashes.csv'))
    today, target = current(bars)
    dates = bars['SPX'].index
    ledgers = {name: annual(name, bars[asset], dates)
               for name, (asset, _, _) in CASES.items()}
    ledger = pd.concat(ledgers.values(), ignore_index=True)
    robust = pd.DataFrame(row for name, data in ledgers.items() for row in slices(name, data))
    nulls, support = inference(ledgers, bars, dates)
    es = ledger.loc[ledger.variant.eq('ES high') & ledger.status.eq('eligible')].copy()
    timing = clock_checks(cache, es, bars['ES'])
    fixed = march_coverage(cache, bars['ES'])
    variants = register(nulls, timing)
    assert len(es) == 9 and timing.bar_min_bp.count() == 4
    out.mkdir(parents=True, exist_ok=True)
    for label, df in [('events', ledger), ('robustness', robust), ('nulls', nulls),
                      ('support', support), ('variants', variants), ('timing', timing),
                      ('march_coverage', fixed), ('current', today.reset_index())]:
        df.to_csv(out / (label + '.csv'), index=False, float_format='%.10g', date_format='%Y-%m-%d')
    from render import publish
    publish(out, es, robust, nulls, support, today, target, fixed, timing, ledger)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cache', type=Path, required=True)
    parser.add_argument('--out', type=Path, default=HERE)
    args = parser.parse_args()
    run(args.cache.resolve(), args.out.resolve())
