"""Common shuffled dates for core variants and exact matched controls, with re-selection."""
from hashlib import sha256

import numpy as np
import pandas as pd

from study import EARLY, LABEL, PRIMARY, PRE

SEED, N = 20261224, 1000


def pool(study, horizons, trend=None, entries=None):
    """Same number of joint steps. Exclude observed entry dates, never shift a missing mark."""
    if trend is None:
        eligible = study.valid & np.logical_and.reduce(list(study.ok.values()))
    else:
        eligible = study.valid & study.ok[trend]
    candidates = np.flatnonzero(eligible)
    groups = []
    for k,h in enumerate(horizons):
        a = candidates[candidates+h < len(study.ix)]
        a = a[study.miss[a+h+1] == study.miss[a]]
        if trend is not None:
            d = entries[k]
            t = study.trend[trend]
            ix = study.ix
            a = a[(ix.month[a] == ix.month[d]) & (ix.weekday[a] == ix.weekday[d])
                  & (t[a] == t[d]) & (t[a] != '')]
        groups.append(a)
    return groups


def draw(groups, length, seed, matched):
    """Non-overlap by construction, with earlier trades flat before the next signal.

    Shuffle on the full date grid by rejection. For sparse matched strata, fill
    the scarcest first and discard whole incomplete calendars. These are Monte
    Carlo reference distributions, not exact permutations of independent years.
    """
    rng = np.random.default_rng(seed)
    n = len(groups)
    order = np.argsort(list(map(len, groups)), kind='stable') if matched else np.arange(n)
    if min(map(len, groups)) == 0:
        raise ValueError('Unmatched target, do not report a matched pass.')
    complete, missing, attempted = [], N, 0
    while missing and attempted < 50*N:
        attempted += missing
        z = np.zeros((missing, n), dtype=int)
        for rank, k in enumerate(order):
            prev = order[:rank]
            choices = groups[k]
            if matched:
                available = np.ones((len(z), len(choices)), dtype=bool)
                for j in prev:
                    available &= ((choices-1 > z[:,j,None]+length[j]) |
                                  (choices+length[k] < z[:,j,None]-1))
                ok = available.any(axis=1)
                z, available = z[ok], available[ok]
                if not len(z):
                    break
                pick = (rng.random(len(z))*available.sum(axis=1)).astype(int)
                z[:,k] = choices[(available.cumsum(axis=1) > pick[:,None]).argmax(axis=1)]
            else:
                need = np.arange(len(z))
                while len(need):
                    guess = rng.choice(choices, len(need))
                    prior = z[need][:,prev]
                    valid = ((guess[:,None]-1 > prior+length[prev]) |
                             (guess[:,None]+length[k] < prior-1)).all(axis=1)
                    z[need[valid], k] = guess[valid]
                    need = need[~valid]
        complete.append(z)
        missing -= len(z)
    if missing:
        raise RuntimeError('Too few non-overlapping controls.')
    z = np.concatenate(complete)
    idx = z.argsort(axis=1)
    s, e = (np.take_along_axis(a, idx, axis=1) for a in (z, z+length))
    assert z.shape == (N,n) and np.all(s[:,1:]-1 > e[:,:-1])
    return z, attempted


def pvalue(null, score):
    assert len(null) == N and np.isfinite(null).all()
    return (1 + (null >= score).sum()) / (N + 1)


def fingerprint(dates):
    return sha256(dates.astype('<i8').tobytes()).hexdigest()


def simulate(studies):
    generated, records = {}, []
    for si, study in enumerate(studies):
        rows = np.flatnonzero(study.full.turn & study.full[study.keys[0]].notna())
        starts = study.start[rows]
        h15, h8 = study.h15[rows], study.h8[rows]
        # Same dates and same horizon pair for all five-currency shuffled alternatives.
        uncond = pool(study, h15)
        shuffled, _ = draw(uncond, h15, SEED + si, False)
        paired = {}
        for k in study.keys:
            v = study.base(k)
            length = h8 if k in EARLY else h15
            assert study.full.loc[rows, k].notna().all()
            # Match using the pre-state implied by each particular set of weights.
            identifier = (v, k in EARLY)
            if identifier not in paired:
                groups = pool(study, length, v, starts)
                actual_dates = study.ix[starts]
                matched, tried = draw(groups, length, SEED + 10*(si+1) + len(paired), True)
                flat = study.ix[matched.ravel()]
                assert np.all(flat.month.to_numpy().reshape(matched.shape) == actual_dates.month.to_numpy())
                assert np.all(flat.weekday.to_numpy().reshape(matched.shape) == actual_dates.weekday.to_numpy())
                assert (study.trend[v][matched] == study.trend[v][starts]).all()
                # A shifted December interval may contain some of the same underlying days.
                touch = np.zeros(matched.shape, dtype=bool)
                for a,h in zip(starts, length):
                    touch |= (matched < a+h) & (matched+length > a)
                paired[identifier] = matched, tried, groups, touch.mean()
            matched, tried, groups, overlap = paired[identifier]
            obs = study.full.loc[rows, k].to_numpy()
            sh = study.payoff(k, shuffled, length)
            ma = study.payoff(k, matched, length)
            assert np.allclose(study.payoff(k, starts, length), obs)
            generated[k] = (obs, sh, ma)
            records.append(dict(variant=k, role='primary' if k == PRIMARY else 'test', n=len(obs),
                                controls_min=min(map(len, groups)), controls_max=max(map(len, groups)),
                                matched_draws_tried=tried, fraction_with_turn_overlap=overlap,
                                shuffle_hash=fingerprint(study.dates[shuffled]),
                                matched_hash=fingerprint(study.dates[matched])))
    assert set(generated) == set(LABEL) | {PRE}
    v = pd.DataFrame(records).set_index('variant').reindex([*LABEL, PRE])
    for stage in ['full', 'tail']:
        # Tail columns are sensitivity diagnostics for the same variants.
        tail = '' if stage == 'full' else 'tail_'
        zscore, selected = {}, {}
        for k, (obs, sh, ma) in generated.items():
            if stage == 'tail' and k == PRE:
                continue
            q = slice(0 if stage == 'full' else 7*len(obs)//10, None)
            score = obs[q].mean()
            a, b = sh[:,q].mean(axis=1), ma[:,q].mean(axis=1)
            center, sigma = a.mean(), a.std(ddof=1)
            assert sigma > 0
            if k != PRE:
                zscore[k] = (score-center)/sigma
                selected[k] = (a-center)/sigma
            for c, x in dict(observed=score, rank=100*(a < score).mean(), p_shuffled=pvalue(a,score),
                             p_matched=pvalue(b,score), matched_mean=b.mean(), shuffled_mean=center,
                             shuffled_sd=sigma, shuffled_p90=np.quantile(a,.9),
                             matched_p90=np.quantile(b,.9)).items():
                v.at[k,tail+c] = x
        best = np.max(np.stack(list(selected.values())), axis=0)
        for k,x in zscore.items():
            v.at[k,tail+'p_selected'] = pvalue(best, x)
            assert v.at[k,tail+'p_selected'] >= v.at[k,tail+'p_shuffled']
    # The independent earlier period has one ex-IDR transfer and no variant choice.
    v.at[PRE,'p_selected'] = v.at[PRE,'p_shuffled']
    # Each holdout probability also enters pooled BH. Reselect within each
    # predeclared sample, since the tail is a sensitivity of the same rule.
    fields = ['role', 'n', 'controls_min', 'controls_max', 'matched_draws_tried',
              'fraction_with_turn_overlap', 'shuffle_hash', 'matched_hash']
    tail = v.loc[list(LABEL),fields + [c for c in v if c.startswith('tail_')]].copy()
    tail = tail.rename(columns=lambda c: c.removeprefix('tail_'))
    tail['n'] = tail.n - (7*tail.n//10)
    tail['role'] = 'test'
    tail.index = tail.index + '_holdout'
    v = pd.concat([v.drop(columns=[c for c in v if c.startswith('tail_')]), tail])
    v.loc['strict_1m_same_delivery', ['role', 'n']] = ['unavailable', 0]
    v['n'] = v.n.astype(int)
    return v.reset_index()


def clean_support(core):
    """Count possible matches without any true-turn exposure. No payoff is re-tested."""
    rows = np.flatnonzero(core.full.turn)
    s, h = core.start[rows], core.h15[rows]
    groups = pool(core, h, PRIMARY, s)
    records = []
    for gap, rule in enumerate(('no shared returns', 'no shared marks', 'no shared signal through exit')):
        by_year, edges = {}, []
        for g, length in zip(groups, h):
            keep = ((g[:,None]+length+gap <= s) | (g[:,None] >= s+h+gap)).all(axis=1)
            options = g[keep]
            edges.append(sorted(core.ix[options].year.unique()))
            for start in options:
                by_year.setdefault(core.ix[start].year, []).append((start, start+length))
        # Within a year the surviving December windows necessarily overlap one
        # another. Between years they are disjoint. A maximum bipartite matching
        # (target to candidate year) therefore gives exact simultaneous support.
        for year, intervals in by_year.items():
            assert max(a for a,b in intervals) <= min(b for a,b in intervals)
            assert all(core.ix[b].year == year for a,b in intervals)
        used = {}
        def match(j, seen):
            for year in edges[j]:
                if year in seen:
                    continue
                seen.add(year)
                if year not in used or match(used[year], seen):
                    used[year] = j
                    return True
            return False
        maximum = sum(match(j,set()) for j in range(len(s)))
        assert len(set(used.values())) == maximum
        for target, years in zip(s, edges):
            records.append(dict(exclusion=rule, target=core.ix[target], years=len(years),
                                eligible_years=' '.join(map(str, years)),
                                supported=sum(bool(z) for z in edges), max_simultaneous=maximum))
    return pd.DataFrame(records)
