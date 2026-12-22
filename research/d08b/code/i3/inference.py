"""D08b item 3. Directional mean, interval clusters and date randomizations."""
import numpy as np
import pandas as pd

N = 1000
SEED = 2026122203


def stats(rows, name, outcome='J10'):
    """Cluster standard errors by the connected components of the interval graph."""
    sample = rows.dropna(subset=[outcome]).sort_values('entry')
    x = sample[outcome]
    n = len(sample)
    stop = 'exit5' if outcome == 'J5' else 'exit10'
    boundary = sample[stop].cummax().shift()
    labels = (boundary.isna() | (sample.entry > boundary)).cumsum()
    groups = labels.nunique()
    scores = (x - x.mean()).groupby(labels).sum()
    se = np.sqrt(np.dot(scores, scores) * groups / (groups - 1)) / n if groups > 1 else np.nan
    return dict(sample=name, horizon=outcome, n=n, clusters=groups, positive=int(x.gt(0).sum()),
                hit_pct=100 * x.gt(0).mean(), mean_pct=x.mean(), median_pct=x.median(),
                cluster_t=x.mean() / se if se > 1e-13 else np.nan)


def randomize(rows, grid, outcome, matched, start, end):
    """Retain D→entry and D→exit lags. Permute dates, rejecting internal overlaps.

    Uniform streams indexed by the original year/month synchronize related tests.
    Restrict the matched pool to controls disjoint from observed intervals. If
    replacing dates becomes necessary, disclose the count and preserve clusters.
    """
    times = grid.index
    price = grid.level.to_numpy()
    starts = times.get_indexer(rows['exit5' if outcome == 'J5_to_J10' else 'entry'])
    stops = times.get_indexer(rows['exit5' if outcome == 'J5' else 'exit10'])
    anchors = times.get_indexer(rows.pre)
    assert np.all((anchors >= 0) & (anchors < starts) & (starts < stops))
    assert np.all(starts[1:] > stops[:-1]), 'real trade overlap'
    pool = np.flatnonzero((times >= start) & (times < end) & grid.rv.notna().to_numpy())
    limit = times.searchsorted(end, side='right')
    trend = grid.trend.to_numpy()
    weekdays, months = times.weekday.to_numpy(), times.month.to_numpy()
    candidates = []
    for j, t in enumerate(anchors):
        a = starts[j] - t
        b = stops[j] - t
        choices = pool[pool + b < limit]
        if matched:
            mask = ((weekdays[choices] == weekdays[t]) & (months[choices] == months[t])
                    & (trend[choices] == trend[t]))
            choices = choices[mask]
            for enter, leave in zip(starts, stops):
                choices = choices[(choices + b < enter) | (choices + a > leave)]
        candidates.append((j, a, b, choices))

    smallest = min((len(v) for _, _, _, v in candidates), default=0)
    misses = sum(len(v) == 0 for _, _, _, v in candidates)
    if not smallest:
        return None, smallest, misses, 0
    # Use the scarcest matching strata first. Draws are independent across replications.
    chosen_start = np.zeros((len(rows), N), dtype=np.int32)
    chosen_stop = np.zeros_like(chosen_start)
    totals = np.zeros(N)
    replacements = 0
    for i, (j, a, b, choices) in enumerate(sorted(candidates, key=lambda v: len(v[3]))):
        event = rows.iloc[j]
        rng = np.random.default_rng([SEED, int(matched), event.year, event.month])
        loc = rng.choice(choices, N)
        for _ in range(100):
            conflict = ((loc + a <= chosen_stop[:i]) & (loc + b >= chosen_start[:i])).any(axis=0)
            if not conflict.any():
                break
            loc[conflict] = rng.choice(choices, int(conflict.sum()))
        else:
            # Explicitly resolve any sparse residual conflicts. No with-replacement
            # sampling in a trial unless it is impossible to place the next window.
            for k in np.flatnonzero(conflict):
                valid = choices.copy()
                for start_, stop_ in zip(chosen_start[:i, k], chosen_stop[:i, k]):
                    valid = valid[(valid + a > stop_) | (valid + b < start_)]
                if len(valid):
                    loc[k] = rng.choice(valid)
                else:
                    replacements += 1
        chosen_start[i] = loc + a
        chosen_stop[i] = loc + b
        totals += 100 * (price[loc + b] / price[loc + a] - 1)
    return totals / len(rows), smallest, misses, replacements


def pvalue(reference, observed):
    return (1 + np.count_nonzero(reference >= observed)) / (N + 1)


def test(rows, grid, variant, role, outcome='J10', start='1999-12-01', end='2026-12-21'):
    """Event means, matched and unrestricted p-values, and normalized draws for selection."""
    observed = rows[outcome].mean()
    result = dict(variant=variant, role=role, n=len(rows), p_shuffled=np.nan, p_matched=np.nan,
                  p_selected=np.nan, **{k: v for k, v in stats(rows, variant, outcome).items()
                                       if k not in ['sample', 'n']})
    z = None
    for mode in ('shuffled', 'matched'):
        ref, size, missed, collisions = randomize(rows, grid, outcome, mode == 'matched', start, end)
        result[mode + '_min_pool'] = size
        result[mode + '_unmatched'] = missed
        result[mode + '_replacements'] = collisions
        if ref is None:
            continue
        result['p_' + mode] = pvalue(ref, observed)
        result[mode + '_rank_pct'] = 100 * np.mean(ref < observed)
        result[mode + '_mean_pct'] = ref.mean()
        result[mode + '_sd_pct'] = ref.std(ddof=1)
        if mode == 'shuffled' and ref.std(ddof=1) > 0:
            result['z'] = (observed - ref.mean()) / ref.std(ddof=1)
            z = (ref - ref.mean()) / ref.std(ddof=1)
    return result, z


def select(tests):
    """One-sided, synchronized max-z test across the fixed set of item-3 variants."""
    peak = np.max([z for _, z in tests if z is not None], axis=0)
    results = []
    for result, z in tests:
        if z is not None:
            result['p_selected'] = pvalue(peak, result['z'])
            assert result['p_selected'] >= result['p_shuffled']
        results.append(result)
    return pd.DataFrame(results)
