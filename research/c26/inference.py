"""One forecast score per calendar date, joint timing null and family-wide grading."""
from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache

from numba import njit
import numpy as np

from definitions import CLASSES, DRAWS, GRID, SEED, STATES

EARLY = int(GRID.searchsorted('2019-01-01'))
DATES = GRID.to_numpy(dtype='datetime64[D]')
YEAR = GRID.year.to_numpy()
ASSETS = list(dict.fromkeys(CLASSES.values()))
CASES = np.dtype([
    ('date', 'i4'), ('day', 'i4'), ('end', 'i4'), ('pid', 'i4'), ('path', 'i4'),
    ('shock', 'f8'), ('aim', 'f8'), ('gross', 'f8'), ('cost', 'f8'),
    ('base', 'f8'), ('base_hit', 'f8'), ('asset1', 'i1'), ('asset2', 'i1'), ('carried', '?')
])
EPOCH = np.datetime64('1970-01-01')
START_2019 = int((np.datetime64('2019-01-01') - EPOCH).astype(int))
GROUPS = ['under', 'over', 'broken', 'opposite', 'news', 'quiet', 'unknown', 'known', 'unflagged']


@dataclass(frozen=True)
class Hypothesis:
    label: str
    condition: str
    value: str
    direction: str = 'side'
    horizon: int = 0
    charged: bool = True


BASE = [
    Hypothesis('open', 'all', 'gap', charged=False),
    Hypothesis('day', 'all', 'day'),
    Hypothesis('next', 'all', 'next1', horizon=1),
    Hypothesis('next5', 'all', 'next5', horizon=5),
    Hypothesis('after', 'all', 'after', horizon=4),
]
# Both sides of the gap are tested, never a hindsight choice of the larger leg.
DETAIL = [Hypothesis(group + '_' + label, group, val, dr, hold)
          for group in GROUPS for label, val, dr, hold in [
              ('day', 'day', 'aim', 0), ('target', 'after5', 'aim', 5),
              ('source', 'source5', 'reverse', 5)]]
UNSPLIT = [Hypothesis('close', 'all', 'total', charged=False),
           Hypothesis('close_next', 'all', 'next1', horizon=1),
           Hypothesis('close_next5', 'all', 'next5', horizon=5)]


def hypotheses(d, reverse):
    if reverse:
        return [Hypothesis(d.attrs['mode'], 'all', 'session')]
    if not d.gap.notna().any():
        return UNSPLIT
    if d.attrs['kind'] == 'hour':
        return BASE[:2]
    if d.attrs['mode'] in ('CC', 'future') and d.attrs['source'] != 'US2Y':
        return BASE
    overlap = [Hypothesis(group+'_sync',group,'sync','reverse',0) for group in ('under','over','broken')]
    return BASE + DETAIL + (overlap if 'sync' in d else [])


def regimes(d):
    return {STATES[0]: np.ones(len(d), dtype=bool),
            **{state: np.asarray(d[col] == value)
               for state, col, value in zip(STATES[1:], ['vix']*2 + ['move']*2 + ['corr']*2,
                                            [1, 0]*3, strict=True)}}


def conditions(d, reverse=False):
    result = {'all': np.ones(len(d), dtype=bool)}
    if not reverse:
        result.update({k: d[k].to_numpy() for k in ['under', 'over', 'broken', 'opposite']})
        result['unknown'] = result['broken'] & (d.news.to_numpy() == -1)
        for col, yes, no in [('news', 'news', 'quiet'), ('known', 'known', 'unflagged')]:
            result[yes] = result['broken'] & (d[col].to_numpy() == 1)
            result[no] = result['broken'] & (d[col].to_numpy() == 0)
    return result


def calendar_shifts(seed=SEED, draws=DRAWS):
    """A nonzero circular weekday-date rotation in each year.

    One matrix for every source, target, horizon, condition and pooled score.
    The annual blocks keep first and second samples and crisis years intact.
    """
    rng = np.random.default_rng(seed)
    perm = np.empty((len(GRID), draws), dtype='int16')
    for yr in np.unique(YEAR):
        loc = np.flatnonzero(YEAR == yr)
        k = rng.integers(1, len(loc), size=draws)
        perm[loc] = loc[0] + (np.arange(len(loc))[:, None] + k) % len(loc)
    return perm


@njit(cache=True)
def timing_null(dates, ids, signs, values, shifts):
    """Move complete pre-computed paths, not individual return increments.

    Drop only missing outcomes. On each draw re-average the available votes
    within each date before aggregating dates. Partial votes cannot count as
    several separate shocks. A singleton is the same algorithm as a pool.
    """
    draws = shifts.shape[1]
    signed_sum = np.zeros(draws)
    n_date = np.zeros(draws)
    i = 0
    while i < len(dates):
        j = i + 1
        while j < len(dates) and dates[j] == dates[i]:
            j += 1
        date = dates[i]
        if j == i + 1:
            k, sign = ids[i], signs[i]
            for r in range(draws):
                a = values[k, shifts[date, r]]
                if np.isfinite(a):
                    signed_sum[r] += sign*a
                    n_date[r] += 1
        else:
            for r in range(draws):
                idx = shifts[date, r]
                total = 0.
                n = 0
                for u in range(i, j):
                    a = values[ids[u], idx]
                    if np.isfinite(a):
                        total += signs[u]*a
                        n += 1
                if n:
                    signed_sum[r] += total / n
                    n_date[r] += 1
        i = j
    return signed_sum / np.sqrt(np.maximum(n_date, 1.)), n_date


def p_value(records, observed, values, shifts):
    if len(records) < 3 or np.count_nonzero(np.diff(records['date'])) < 2:
        return np.nan, np.nan
    r = records
    sims, sizes = timing_null(r['date'], r['path'], r['aim'], values, shifts)
    # A draw with no observable outcomes is counted against the hypothesis.
    p = (1 + np.sum((np.abs(sims) >= abs(observed)-1e-12) | (sizes == 0))) / (1 + len(sims))
    return p, sizes.mean()


def adjust(p):
    """Benjamini-Hochberg across the one prespecified family, including ties."""
    p = np.asarray(p, dtype=float)
    valid = np.flatnonzero(np.isfinite(p))
    idx = valid[np.argsort(p[valid], kind='stable')]
    q = np.full_like(p, np.nan)
    raw = p[idx]*len(idx)/np.arange(1, len(idx)+1)
    q[idx] = np.minimum.accumulate(raw[::-1])[::-1].clip(0., 1.)
    return q


@njit(cache=True)
def matched(event, end, groups, ordinary, loc, net):
    """Up to five most recent matched *completed* control observations.

    For each observation, end is monotone within the panel. Controls must
    have finished on a strictly earlier date, even on multi-day outcomes.
    """
    ans = np.full(len(loc), np.nan)
    wins = np.full(len(loc), np.nan)
    prev = np.empty(len(end), dtype=np.int64)
    recent = np.full(8, -1, dtype=np.int64)
    count = 0
    for u in range(len(loc)):
        j = loc[u]
        while count < len(end) and count < j:
            if not ordinary[count]:
                count += 1
                continue
            if end[count] >= event[j]:
                break
            g = groups[count]
            prev[count] = recent[g]
            recent[g] = count
            count += 1
        k = recent[groups[j]]
        n, a, b = 0, 0., 0.
        while k >= 0 and n < 5 and event[j] - event[k] <= 1095:
            if event[k] < START_2019 <= event[j]:
                break
            a += net[k]
            b += net[k] > 0
            n += 1
            k = prev[k]
        if n:
            ans[u], wins[u] = a / n, b / n
    return ans, wins


def int_days(d):
    return np.asarray(d, dtype='datetime64[D]').astype('int64')


def panel_blocks(d, pid, cost, responses, reverse):
    """Yield one compact array per eligible arm. Rotation tape includes non-events."""
    src, dst = d.attrs['source'], d.attrs['target']
    cond = conditions(d, reverse)
    regimes_one = regimes(d)
    a = int_days(d.event)
    day = int_days(d.index)
    outcomes = {}
    dirs = {'side': d.side.to_numpy()}
    if not reverse:
        dirs.update(aim=d.aim.to_numpy(), reverse=(-d.aim*np.sign(d.beta)).to_numpy())
    large = (d.shocks > 0).to_numpy()
    controls = ((d.shock.abs() >= .5) & (d.shock.abs() < 2) & (d.legs == 1)).to_numpy()
    grid = d.date_id.to_numpy()
    for h in hypotheses(d, reverse):
        y = d[h.value].to_numpy()
        ends = int_days(d['end' + str(h.horizon)]) if h.horizon else day
        # No official-yield control can enter a match before publication.
        # As with the slope, use two JP or ten AU subsequent sessions. A
        # compressed receipt can only move that date later.
        available = ends
        if dst in ('JP10Y', 'AU10Y'):
            delay = 2 if dst == 'JP10Y' else 10
            future = np.searchsorted(day, ends, side='left') + delay
            available = np.where(future < len(day), day[future.clip(max=len(day)-1)], 10**8)
        if h.value not in outcomes:
            outcomes[h.value] = len(responses)
            path = np.full(len(GRID), np.nan)
            # Never rotate a path ending in 2019 into a discovery-year null.
            straddles = (a < START_2019) & (ends >= START_2019)
            path[grid] = np.where(straddles, np.nan, y)
            responses.append(path)
        sign = dirs[h.direction]
        denom = d.source_sigma if h.direction == 'reverse' else d.sigma
        charged = src if h.direction == 'reverse' else dst
        rt = cost[charged] / denom.to_numpy()
        if h.value == 'source5':
            rt = rt * d.source_rounds.to_numpy()
        signed = y * sign
        net = signed - rt if h.charged else signed
        # Zero-forecast links and exact ties of the residual carry no sign.
        valid = (np.isfinite(net + d.pred.to_numpy()) & (sign != 0) & cond[h.condition]
                 & (ends >= day))
        # Same source sign, expected target direction and prior volatility bucket.
        groups = ((d.shock.to_numpy() > 0).astype('int64') * 4 +
                  (sign > 0).astype('int64') * 2 + d.vol.fillna(0).to_numpy(dtype='int64'))
        for st, state in regimes_one.items():
            idx = np.flatnonzero(large & valid & state)
            if not len(idx):
                continue
            known_vol = d.vol.notna().to_numpy()
            base, odds = matched(a, available, groups, controls & valid & state & known_vol, idx, net)
            base[~known_vol[idx]], odds[~known_vol[idx]] = np.nan, np.nan
            block = np.empty(len(idx), dtype=CASES)
            block['date'], block['day'], block['end'] = grid[idx], day[idx], ends[idx]
            block['pid'], block['path'] = pid, outcomes[h.value]
            block['shock'], block['aim'] = d.shock.to_numpy()[idx], sign[idx]
            block['gross'] = signed[idx]
            block['cost'] = rt[idx] if h.charged else 0.
            block['base'], block['base_hit'] = base, odds
            block['asset1'], block['asset2'] = ASSETS.index(CLASSES[src]), ASSETS.index(CLASSES[dst])
            block['carried'] = d.holiday.to_numpy()[idx]
            yield (h.label, st), block


def date_means(dates, x):
    """Sorted dates only. A common source shock is one observation."""
    if len(dates) < 2 or np.all(np.diff(dates) > 0):
        return dates, x
    if np.any(np.diff(dates) < 0):
        raise ValueError('Unsorted date clusters')
    cut = np.r_[0, np.flatnonzero(np.diff(dates)) + 1]
    return dates[cut], np.add.reduceat(x, cut) / np.diff(np.r_[cut, len(x)])


def mean(x):
    return np.mean(x) if len(x) else np.nan


def one_score(r):
    t = r['date']
    raw = r['gross']
    z = raw - r['cost']
    days, net = date_means(t, z)
    _, gross = date_means(t, raw)
    have = np.isfinite(r['base'])
    ok, baseline = date_means(t[have], r['base'][have])
    _, odds = date_means(t[have], r['base_hit'][have])
    _, edge = date_means(t[have], z[have] - r['base'][have])
    # Like-for-like comparisons on precisely the rows that had controls.
    # In a pool, average constituent hit fractions within date on both
    # sides. "hit" above all dates remains the sign of the date mean.
    _, paired = date_means(t[have], z[have])
    _, paired_hit = date_means(t[have], (z[have] > 0).astype(float))
    n = len(days)
    return dict(n=n, gross=mean(gross), cost=mean(gross-net), net=mean(net), hit=mean(net > 0),
                matched_n=len(ok), paired_net=mean(paired), paired_hit=mean(paired_hit),
                matched=mean(baseline), matched_hit=mean(odds), edge=mean(edge))


def remove_years(r):
    dates, z = date_means(r['date'], r['gross'] - r['cost'])
    t = YEAR[dates]
    years, a = np.unique(t, return_inverse=True)
    ranks = np.argsort(-np.bincount(a, weights=z), kind='stable')
    best = years[ranks[:2]]
    choose = ~np.isin(t, best)
    shock = (t != 2008) & (t != 2020)
    only = ~r['carried']
    return dict(best_years='|'.join(map(str, best)), drop_best_n=int(choose.sum()), drop_best=mean(z[choose]),
                drop_crises_n=int(shock.sum()), drop_crises=mean(z[shock]),
                no_carry=mean(date_means(r['date'][only], (r['gross']-r['cost'])[only])[1]))


def periods(r):
    return [('all', r), ('to18', r[r['end'] < START_2019]), ('from19', r[r['date'] >= EARLY])]


@lru_cache(None)
def coin(n, k):
    """Descriptive two-sided sign reference only, never part of the grade."""
    import math
    return min(1., 2*sum(math.comb(n, i) for i in range(min(k, n-k)+1))/2**n)


def thin_rows(row, r):
    for period, v in periods(r):
        if 3 <= len(v) <= 9:
            net = v['gross'] - v['cost']
            wins = int((net > 0).sum())
            yield {'test': row['test'], 'sample': period, 'n': len(v), 'wins': wins,
                   'p_fair_sign': coin(len(v), wins), 'p_shift_full': row['p'],
                   'p_shift_period': row['p' if period == 'all' else period + '_p'],
                   'source_dates': '|'.join(str(d) for d in DATES[v['date']]),
                   'target_dates': '|'.join(str(EPOCH + int(day)) for day in v['day']),
                   'through': '|'.join(str(EPOCH + int(day)) for day in v['end']),
                   'shock_z': '|'.join(f'{z:.4f}' for z in v['shock']),
                   'gross_z': '|'.join(f'{z:.4f}' for z in v['gross']),
                   'cost_z': '|'.join(f'{z:.4f}' for z in v['cost']),
                   'net_z': '|'.join(f'{z:.4f}' for z in net)}


def assess(r, keys, paths, shifts, pooled=False):
    if not len(r):
        raise ValueError('Empty cell')
    row = dict(keys, rows=len(r), first=str(DATES[r['date'][0]]), last=str(DATES[r['date'][-1]]))
    for period, sub in periods(r):
        info = one_score(sub)
        prefix = '' if period == 'all' else period + '_'
        for col, value in info.items():
            row[prefix + col] = value
        row[prefix+'p'], row[prefix+'mean_null_n'] = p_value(
            sub, info['gross'] * np.sqrt(info['n']), paths, shifts)
    row.update(remove_years(r))
    if pooled:
        for j, asset in enumerate(ASSETS):
            use = r[(r['asset1'] != j) & (r['asset2'] != j)]
            dates, z = date_means(use['date'], use['gross'] - use['cost'])
            row['ex_' + asset + '_n'], row['ex_' + asset] = len(dates), mean(z)
    return row


def render(x):
    return f'{x:+.4g}' if np.isfinite(x) else 'unavailable'


def grade(row):
    """Frozen gates. Report every failed case in the same units as the test."""
    luck = bool(row['n'] >= 20 and row['q'] <= .1 and row['to18_q'] <= .1)
    stable = bool(row['to18_n'] >= 10 and row['from19_n'] >= 10 and
                  min(row['to18_net'], row['from19_net']) > 0)
    beats = bool(row['matched_n'] >= max(10, .5 * row['n']) and row['edge'] > 0 and row['net'] > 0)
    passes = sum([luck, stable, beats])
    if row['gross'] < 0:
        label = 'D'
    elif row['n'] < 10 or row['net'] <= 0:
        label = 'C'
    else:
        label = {3: 'A', 2: 'B'}.get(passes, 'C')
    appeal = breaker = support = ''
    if label in ('C', 'D'):
        measure = row.get('measure','')
        idea = {'open':'The open may reflect the move', 'day':'The move may continue',
                'next':'The next session may follow', 'next5':'The next five may follow',
                'after':'A response may take five sessions', 'close':'The close may follow',
                'close_next':'The following close may follow', 'close_next5':'The next five may follow',
                'EU':'Europe may follow','NY':'New York may follow'}.get(
            measure, 'The first mover may close the gap' if measure.endswith(('_sync','_source'))
            else 'The local market may close the gap')
        appeal = f"{idea}. {100*row['hit']:.0f}% positive on {int(row['n'])} " + ('date' if row['n']==1 else 'dates')
        if label == 'D':
            breaker = 'Opposite sign even before costs at ' + render(row['gross'])
        elif row['n'] < 10:
            breaker = f"Only {row['n']} " + ('date' if row['n']==1 else 'dates')
        elif row['net'] <= 0:
            breaker = 'After costs ' + render(row['net'])
        elif not stable:
            breaker = ('Two periods ' + render(row['to18_net']) + ' / ' + render(row['from19_net']) +
                       f" on {row['to18_n']} / {row['from19_n']} dates")
        elif not luck:
            breaker = (f"Adjusted p early {row['to18_q']:.3f} / full {row['q']:.3f}"
                       if np.isfinite(row['q'] + row['to18_q']) else 'Insufficient early placebo support')
        else:
            breaker = f"Excess {render(row['edge'])} on {row['matched_n']} matched dates"
        if row['edge'] > 0:
            support = f"Matched excess {render(row['edge'])} on {row['matched_n']} " + (
                'date' if row['matched_n']==1 else 'dates')
        elif row['from19_net'] > 0:
            support = 'Later period ' + render(row['from19_net'])
        elif row['to18_net'] > 0:
            support = 'Early period ' + render(row['to18_net'])
        elif row['drop_crises'] > 0:
            support = 'Without 2008 and 2020 ' + render(row['drop_crises'])
        elif row['gross'] > 0:
            support = 'Before costs ' + render(row['gross'])
        else:
            support = 'No positive confirmation'
    return dict(grade=label, fdr=int(luck), both=int(stable), beats=int(beats),
                looked_good=appeal, broke_it=breaker, still_for=support)
