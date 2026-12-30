"""C09 A1. Exact C08 matching and ranking on observed clocks plus 1,000 rolls.

The C08 random date sets do not depend on the direction at a given release.
One can count the appearances of each date and the missed-event sets of each
potential alarm once, then apply these integer counts to every rotation.
"""
from __future__ import annotations

from functools import lru_cache
import hashlib
import json

import numpy as np
import pandas as pd

from calendars import (AXIS, CUT, DAY, TKEY, days, event_frame, leads, original,
                       panel, rng, support, turning)
from protocol import HERE, REF, SPEC, verify
import screen

D = 1000
TOL = 1e-12
PERIODS = tuple(turning.PERIODS)
METRICS = ['n_calendar', 'n_released', 'n_events', 'n_hit', 'n_turns', 'n_false',
           'n_free', 'n_years', 'n_controls', 'hit_rate', 'null_hit', 'false_alarm',
           'null_false', 'p', 'lead_median', 'lead_min', 'lead_max']


def offsets(n, generator):
    """A 24-slot exclusion at both ends. Very short records have no two-sided roll."""
    if n >= 48:
        return generator.integers(24, n - 23, D)
    if n <= 1:
        return np.full(D, 24, dtype=int)
    allowed = np.arange(24, 24 + n)
    return generator.choice(allowed[allowed % n != 0], D)


@lru_cache(6)
def rotation(series):
    history = leads().get(series, pd.DataFrame(columns=['available', 'direction', 'eligible']))
    dates = days(history.available)
    n = len(dates)
    x = history.direction.to_numpy(dtype=np.int8)
    rolls = offsets(n, rng('A1', series))
    shifts, take = np.unique(np.r_[0, rolls % max(n, 1)], return_inverse=True)
    ix = (np.arange(n)[None, :] - shifts[:, None]) % max(n, 1)
    return dates, x[ix], history.eligible.to_numpy(bool), take


@lru_cache(8)
def alarms(key, strict):
    return np.r_[0, np.cumsum(~support(key, strict)[2].to_numpy())]


def entirely_supported(key, strict, t):
    bad = alarms(key, strict)
    start = days([AXIS[0]])[0]
    a = t + 30 - start
    b = t + 271 - start
    return ((a >= 0) & (b < len(bad)) &
            (bad[np.clip(a, 0, len(bad)-1)] == bad[np.clip(b, 0, len(bad)-1)]))


def failures(pub, event, candidates, actual, draw):
    """Counts, for each monthly publication, of draws without a target."""
    no_event = lambda z: (np.searchsorted(z, pub + 270, side='right') ==
                          np.searchsorted(z, pub + 30))
    obs = no_event(event)
    if not len(draw) or not len(pub):
        return obs, obs.astype(np.int64) * D
    fixed = np.setdiff1d(event, candidates[actual])
    # Add one at each first matching publication and remove it after the last.
    # An alarm covered by two placebo events is still vindicated only once.
    sampled = candidates[draw]
    left = np.searchsorted(pub, sampled - 270)
    right = np.searchsorted(pub, sampled - 30, side='right')
    width = len(pub) + 1
    batch = np.arange(D)[:, None] * width
    def tally(index):
        return np.bincount((batch + index).ravel(), minlength=D*width).reshape(D, width)
    covered = (tally(left) - tally(right))[:, :-1].cumsum(axis=1)
    return obs, no_event(fixed) * (covered == 0).sum(axis=0)


def measure(key, series, period):
    """Return scalar replay checks and scores for identity plus all random rolls."""
    start, end = turning.PERIODS[period]
    first, last = days([start, end])
    strict = period == 'strict'
    frame = event_frame(key)
    event = days(frame.date)
    in_period = (event >= first) & (event <= last)
    n_calendar = int(in_period.sum())
    if strict:
        in_period &= frame.eligible.to_numpy() == 1
    event = event[in_period]
    grid, states, _ = support(key, strict)
    g = days(grid)
    sign = panel.activity_sign(*key[2:])
    pub, directions, eligible, take = rotation(series)
    if strict:
        pub = pub[eligible]
        directions = directions[:, eligible]
    turns = directions == sign
    lower = np.searchsorted(pub, g - 270)
    upper = np.searchsorted(pub, g - 30, side='right')
    enough = ((upper-lower >= 7) & (g >= first) & (g <= last))
    use = enough & (states != '')
    actual_dates = np.isin(g, event)
    actual = actual_dates[use]
    n = int(actual.sum())
    t = g[use]
    draw, free, years, controls = [], 0, 0, 0
    checks = dict(n_calendar=n_calendar, n_released=int(actual_dates[enough].sum()), n_events=n,
                  n_hit=0, lead_median=np.nan, lead_max=np.nan, lead_min=np.nan, p=np.nan)
    raw = np.full(len(turns), np.nan)
    base = raw.copy()
    if n:
        draw, free, years, controls = turning.random_indices(
            grid[use], states[use], actual, (*key, series, period))
        # Dates sharing the same pair of end indices must have the same hit.
        # Collapse those identical questions before multiplying by draw counts.
        compressed = lower[use] * (len(pub)+1) + upper[use]
        ranges, index = np.unique(compressed, return_inverse=True)
        lo, hi = np.divmod(ranges, len(pub)+1)
        counts = np.empty((len(turns), len(pub) + 1), dtype=np.int16)
        counts[:, 0] = 0
        turns.cumsum(axis=1, dtype=np.int16, out=counts[:, 1:])
        flags = counts[:, hi] > counts[:, lo]
        observed = flags[:, index[actual]].sum(axis=1)
        null_hits = np.bincount(index[draw].ravel(), minlength=len(hi))
        expectation = flags.astype(float) @ null_hits.astype(float)
        raw = observed / n
        base = expectation / D / n
        simulated = flags[0, index[draw]].sum(axis=1)
        h = observed[0]
        checks.update(n_hit=h, p=(1 + (simulated >= h).sum()) / (D+1))
        if h:
            lags = turning.lead_days(t[actual], pub[turns[0]])
            lags = lags[lags > 0]
            assert len(lags) == h
            checks.update(lead_median=np.median(lags), lead_min=lags.min(), lead_max=lags.max())
    whole = ((pub >= first) & (pub + 270 <= last) & entirely_supported(key, strict, pub))
    possible = turns[:, whole]
    failed, failed_reference = failures(pub[whole], event, t, actual, draw)
    total = possible.sum(axis=1)
    nf = possible[:, failed].sum(axis=1)
    simulated_nf = possible.astype(float) @ failed_reference.astype(float)
    with np.errstate(invalid='ignore'):
        fa = nf / total
        null_fa = simulated_nf / D / total
    checks.update(n_free=free, n_years=years, n_controls=controls,
                  hit_rate=raw[0], null_hit=base[0], false_alarm=fa[0], null_false=null_fa[0],
                  n_turns=total[0], n_false=nf[0] if total[0] else np.nan)
    return checks, (raw-base)[take], (fa <= null_fa + TOL)[take]


def identity_checks(rebuilt):
    """All published precision, not just the cells which reached the shortlist."""
    reference = original().set_index([*TKEY, 'period']).sort_index()
    replay = rebuilt.set_index([*TKEY, 'period']).sort_index()
    assert reference.index.equals(replay.index) and reference.index.is_unique
    bad = []
    audit = []
    for field in METRICS:
        digits = 12 if field.startswith('n_') else (7 if field == 'p' else 4)
        z = replay[field].map(lambda a: float(format(a, f'.{digits}g'))).to_numpy()
        target = reference[field].to_numpy()
        correct = np.isclose(z, target, atol=1e-12, rtol=0, equal_nan=True)
        audit.append(dict(field=field, checks=len(z), differences=int((~correct).sum())))
        if not correct.all():
            for i in np.flatnonzero(~correct)[:5]:
                bad.append((field, replay.index[i], z[i], target[i]))
    if bad:
        raise ValueError(bad)
    winners = screen.shortlist(rebuilt)
    published = pd.read_csv(REF / 'shortlist.csv')
    pd.testing.assert_frame_equal(winners[TKEY], published[TKEY])
    assert list(winners[TKEY].head(3).itertuples(index=False, name=None)) == [v[:5] for v in SPEC.values()]
    pd.DataFrame(audit).to_csv(HERE / 'replay_checks.csv', index=False)
    return winners


def rank_candidates(keys, scores, n):
    """Follow screen.ranked and screen.shortlist on every draw, including ties."""
    precedence = sorted(range(len(n)), key=lambda i: (-n[i], keys[i][0], *keys[i][3:], keys[i][1], keys[i][2]))
    precedence = np.asarray(precedence)
    top = []
    for d in range(D + 1):
        choice = precedence[scores[precedence, d] > 0]
        order = choice[np.argsort(-scores[choice, d], kind='stable')]
        seen, picked = set(), []
        for i in order:
            k = keys[i][:2]
            if k not in seen:
                seen.add(k)
                picked.append(int(i))
        entry = dict(draw=d, passing=len(order), distinct=len(picked))
        for j in range(3):
            idx = picked[j] if j < len(picked) else None
            entry[f'key_{j+1}'] = '|'.join(keys[idx]) if idx is not None else ''
            entry[f'score_{j+1}'] = scores[idx, d] if idx is not None else 0.
        entry['sum3'] = sum(entry[f'score_{j}'] for j in range(1, 4))
        top.append(entry)
    return pd.DataFrame(top)


def run():
    verify()
    keys, scores, counts, records = [], [], [], []
    # Group by source for the rotation cache, then event for period pairing.
    universe = sorted(set(original()[TKEY].itertuples(index=False, name=None)))
    for i, tup in enumerate(universe):
        series, *parts = tup
        key = tuple(parts)
        k = dict(zip(TKEY, tup))
        d, margins, false_ok = {}, {}, {}
        for period in PERIODS:
            d[period], margins[period], false_ok[period] = measure(key, series, period)
            records.append(dict(**k, period=period, **d[period]))
        n = d['all']['n_events']
        if (n >= 10 and d['all']['n_free'] >= 5 and d['all']['n_years'] >= 5
                and d['2000-17']['n_events'] >= 3 and d['2018+']['n_events'] >= 3):
            assert len(leads()[series]) >= 48, 'Short record capable of entering a rank'
            ok = ((margins['all'] >= .1 - TOL) & false_ok['all'] &
                  (margins['2000-17'] > TOL) & (margins['2018+'] > TOL) &
                  ((d['strict']['n_events'] < 5) | (margins['strict'] >= -TOL)))
            keys.append(tup)
            scores.append(np.where(ok, margins['all'] * n / (n + 10), 0.))
            counts.append(n)
        if (i+1) % 250 == 0:
            print('Replayed', (i+1)*4, 'rows of', len(original()), flush=True)
    assert len(universe) == 3710 and len(records) == 14840
    rebuilt = pd.DataFrame(records)
    winners = identity_checks(rebuilt)
    top = rank_candidates(keys, np.asarray(scores), np.asarray(counts))
    observed, draws = top.iloc[0], top.iloc[1:]
    summary = dict(candidates=len(universe), period_rows=len(records),
                   source_series=original().series.nunique(), c08_original_trials=87291,
                   c08_including_joint=1121205, possible_by_coverage=len(keys),
                   short_eligible_for_ranking=0, shifted_datasets=D,
                   short_sources=sum(len(leads().get(k, [])) < 48 for k in original().series.unique()),
                   observed_distinct=int(observed.distinct), observed_passing=int(observed.passing),
                   min_distinct_null=int(draws.distinct.min()))
    def tail(series, x):
        return (1+int((series >= x - TOL).sum()))/(D+1)
    for j in range(1, 4):
        key = f'key_{j}'
        field = f'score_{j}'
        assert observed[key] == '|'.join(winners.iloc[j-1][TKEY].tolist())
        assert abs(observed[field] - winners.iloc[j-1].score) < TOL
        summary[f'L{j}'] = dict(key=observed[key], score=observed[field],
                                 rank_p=tail(draws[field], observed[field]),
                                 max_p=tail(draws.score_1, observed[field]))
    summary.update(sum3=observed.sum3, joint_p=tail(draws.sum3, observed.sum3))
    draws.to_csv(HERE / 'null_top3.csv', index=False, float_format='%.15g')
    (HERE / 'selection.json').write_text(json.dumps(summary, indent=2, sort_keys=True)+'\n')
    print(json.dumps(summary, indent=2))


if __name__ == '__main__':
    run()
