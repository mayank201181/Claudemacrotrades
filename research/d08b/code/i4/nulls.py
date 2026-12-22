"""One-sided D08b nulls and a separate, wider reconstruction of the D08 search."""
from itertools import combinations, product

import numpy as np
import pandas as pd

from events import GRIDS, HORIZONS, LEVELS, START, complete, spaced

DRAWS = 1_000
SEED = 2026122204


def upper_tail(sim, obs):
    return (1 + np.count_nonzero(sim >= obs - 1e-12)) / (len(sim) + 1)


def uniform_windows(indices, count, random):
    """Uniform disjoint sets without replacement. Randomly assign dates to labelled slots.

    ways[i, j] counts the j-date sets possible in controls[i:]. An included
    date steps at least 20 marks forward, even for the intermediate +12 mark.
    Inverse CDF sampling avoids overweighting isolated dates via greedy thinning.
    """
    m = len(indices)
    jump = np.searchsorted(indices, indices + 20)
    ways = np.zeros((m + 1, count + 1))
    ways[:, 0] = 1
    for i in range(m - 1, -1, -1):
        ways[i, 1:] = ways[i + 1, 1:] + ways[jump[i], :-1]
    assert ways[0, count] >= 1
    picks = np.zeros((DRAWS, count), dtype=int)
    start = np.zeros(DRAWS, dtype=int)
    for j in range(count, 0, -1):
        cutoff = (1 - random[:, j - 1]) * ways[start, j]
        loc = np.searchsorted(-ways[:, j], -cutoff, side='right') - 1
        assert (loc >= start).all() and (loc < m).all()
        picks[:, count-j] = loc
        start = jump[loc]
    assert (np.diff(indices[picks], axis=1) >= 20).all()
    return np.take_along_axis(picks, random[:, count:2*count].argsort(axis=1), axis=1)


def match_calendar(events, base):
    """Enumerate every maximal-size assignment on weekday, month and strict prior trend.

    Each assignment is disjoint internally. The counterfactual and the actual series
    may share exposure days. Show this separately. No relaxed matching when sparse.
    """
    assert events.mixed.all() and base.mixed.all()
    k = base.index.month * 10 + base.index.weekday
    candidates = [np.flatnonzero(k == d.month * 10 + d.weekday()) for d in events.index]
    ix = base.ix.to_numpy()
    for size in range(len(events), 0, -1):
        solutions = []
        for slots in combinations(range(len(events)), size):
            for choice in product(*(candidates[j] for j in slots)):
                if (np.diff(np.sort(ix[list(choice)])) >= 20).all():
                    solutions.append((slots, choice))
        if solutions:
            return np.asarray(solutions, dtype=int)
    return np.empty((0, 2, 0), dtype=int)


def matched(q, b, solutions, h, u):
    size = solutions.shape[-1]
    row = dict(match_n=size, assignments=len(solutions))
    if not size:
        return row
    delta = q[f'long{h}'].to_numpy()[solutions[:, 0]].mean(axis=1)
    other = b[f'long{h}'].to_numpy()[solutions[:, 1]].mean(axis=1)
    draws = np.floor(u * len(solutions)).astype(int)
    p = upper_tail((other - delta)[draws], 0.)
    # Partial comparisons are descriptive. The gate cannot pass with incomplete support.
    row.update(matched_signal_bp=delta.mean(), matched_control_bp=other.mean(),
               p_matched=p if size == len(q) else np.nan,
               partial_p=p if size < len(q) else np.nan)
    return row


def tests(samples):
    rows, distributions, support = [], {}, []
    rng = np.random.default_rng(SEED)
    n_max = max(len(complete(e)) for e, b in samples.values())
    # Share random quantiles across grids. Preserve nested levels, timing and horizons.
    u = rng.random((DRAWS, 2*n_max))
    v = rng.random(DRAWS)
    for name, (e, b) in samples.items():
        q = complete(e)
        _, offset = GRIDS[name]
        chosen = uniform_windows(b.ix.to_numpy(), len(q), u)
        for day in q.index:
            pool = b[(b.index.month == day.month) & (b.index.weekday == day.weekday())]
            for other in pool.index:
                gap = np.min(np.abs(q.ix - b.loc[other, 'ix']))
                support.append(dict(grid=name, signal=day, control=other, overlaps_any_signal=gap < 20))
            if pool.empty:
                support.append(dict(grid=name, signal=day, control=pd.NaT))
        labels = [None] + ([k + offset for k in LEVELS] if name != '5y round' else [])
        for level in labels:
            mask = (q.level_bp.eq(level) if level else q.level_bp.notna()).to_numpy()
            case = q[mask]
            solutions = match_calendar(case, b)
            for h in HORIZONS:
                tag = f"{name} / {f'{level/100:.2f}%' if level else 'pooled'} / +{h}"
                role = 'primary' if (name, level, h) == ('10y round', None, 20) else 'test'
                row = dict(variant=tag, role=role, n=len(case), controls=len(b))
                rows.append(row)
                if case.empty:
                    row.update(role='unavailable')
                    continue
                other = b[f'long{h}'].to_numpy()[chosen[:, mask]].mean(axis=1)
                avg = case[f'long{h}'].mean()
                assert other.std(ddof=1) > 0
                row.update(mean_bp=avg, shuffle_mean_bp=other.mean(),
                           p_shuffled=upper_tail(other, avg), rank_pct=100*(other < avg).mean(),
                           **matched(case, b, solutions, h, v))
                distributions[tag] = (other-other.mean()) / other.std(ddof=1)
                row['z'] = (avg-other.mean()) / other.std(ddof=1)
    best = np.max(list(distributions.values()), axis=0)
    for row in rows:
        if 'z' in row:
            row['p_selected'] = upper_tail(best, row['z'])
    # Additional tail check for the six-item comparison. Use the same three
    # labelled slots in exactly the same disjoint panels. It is not a candidate
    # in the original 16-way search and cannot change any of its p-values.
    e, b = samples['10y round']
    q = complete(e)
    selected = q['sample'].eq('holdout').to_numpy()
    case = q[selected]
    schedules = uniform_windows(b.ix.to_numpy(), len(q), u)
    other = b.long20.to_numpy()[schedules[:, selected]].mean(axis=1)
    avg = case.long20.mean()
    rows.append(dict(variant='10y round / holdout / +20', role='test', n=len(case), controls=len(b),
                     mean_bp=avg, shuffle_mean_bp=other.mean(), p_shuffled=upper_tail(other, avg),
                     rank_pct=100*(other < avg).mean(),
                     **matched(case, b, match_calendar(case, b), 20, v)))
    frame = pd.DataFrame(rows)
    fields = ['variant', 'role', 'n', 'p_shuffled', 'p_matched', 'p_selected']
    return frame[fields + [c for c in frame if c not in fields]], pd.DataFrame(support)


# D08 t16.groups, copied to reproduce the original search masks.
def groups(q):
    nearest = q[q.threshold == 5]
    mixture = q[q.between]
    out = {}
    for k in (4, 4.5, 5, 5.5):
        x = q[q.threshold == k]
        out[f'{k:g}%'] = x
        out[f'{k:g}% fresh'] = x[x.fresh]
        out[f'{k:g}% recross'] = x[~x.fresh]
        out[f'{k:g}% between'] = x[x.between]
    for days in (5, 10, 21, 60):
        out[f'5% after at least {days} below'] = nearest[nearest.below >= days]
    out.update({
        '5% after 5 to 19 below': nearest[nearest.below.between(5, 19)],
        '5% exact': nearest[nearest.overshoot == 0],
        '5% overshoot': nearest[nearest.overshoot > 0],
        '5% recross, other trend': nearest[~nearest.fresh & ~nearest.between],
        'Between': mixture,
        'Between ex 4.5%': mixture[mixture.threshold != 4.5],
        'Other trends': q[~q.between],
        'Other trends on recross': q[~q.between & ~q.fresh],
        'Between + 50d reclaim': mixture[mixture.reclaim],
        'Between without reclaim': mixture[~mixture.reclaim],
    })
    for span in (12, 20, 60):
        out[f'Between spaced {span}'] = spaced(mixture, span)
        out[f'Between + 50d reclaim spaced {span}'] = spaced(mixture[mixture.reclaim], span)
        out[f'5% spaced {span}'] = spaced(nearest, span)
        for col, x in [('kept', mixture), ('reclaim_kept', mixture[mixture.reclaim])]:
            q[f'{col}{span}'] = q.index.isin(spaced(x, span).index)
    return {k: q.loc[v.index] for k, v in out.items()}


def scan_penalty(y, cross, reference, primary):
    """Stress the wider *scan*, without treating any nuisance rule as a new candidate.

    Circularly shift the entire D08 date pattern, preserving clustering and nested
    labels. Each horizon wraps on the calendar of complete starts, never inside
    a return. The full-sample directional score is calculated only for the freeze.
    """
    y = y.loc[START:]
    bp = (y.to_numpy() * 100).round()
    cross = cross.assign(ix=y.index.get_indexer(cross.index))
    check = reference.set_index(['group', 'h'])
    shifts = np.random.default_rng(SEED + 1).integers(1, len(y) - 60, size=DRAWS)
    best = np.full(DRAWS, -np.inf)
    menu = []
    seen = set()
    observed = None
    for label, q in groups(cross).items():
        item = {'screen': label}
        for h in [5, 12, 20, 60]:
            ids = q.ix.to_numpy()
            ids = ids[ids < len(y) - h]
            assert len(ids) == check.loc[(label, h), 'n'] == check.loc[(label, h), 'delayed_n']
            item[f'n{h}'] = len(ids)
            if not len(ids):
                continue
            moved = (ids + shifts[:, None]) % (len(y)-h)
            for lag in (0, 1):
                seen.add((h, lag, tuple(ids)))
                simulated = (bp[moved+lag] - bp[moved+h]).mean(axis=1)
                mu, sd = simulated.mean(), simulated.std(ddof=1)
                best = np.maximum(best, (simulated-mu)/sd)
                if (label, h, lag) == ('Between spaced 20', 20, 1):
                    assert np.isclose((bp[ids + lag] - bp[ids+h]).mean(), primary)
                    observed = (primary-mu)/sd
        menu.append(item)
    assert observed is not None
    return pd.DataFrame(menu), dict(unique=len(seen), observed=observed, p=upper_tail(best, observed))
