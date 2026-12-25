"""Primary tests on fixed, non-overlapping event episodes. No transfer reads here."""
from __future__ import annotations

from dataclasses import dataclass
import json
import numpy as np
import pandas as pd

from calendars import (AXIS, CUT, START, blocks, days, event_frame, leads, phase, support)
from inference import bh, deflate, matched, moments, stepdown, uncertainty, weights
from protocol import HERE, SPEC, digest, verify


def lag(last, events, low=30, high=270):
    last, events = days(last), days(events)
    pos = np.searchsorted(last, events - low, side='right') - 1
    difference = events - np.r_[last, -10**8][pos]
    return np.where((pos >= 0) & (difference <= high), difference, 0)


def summary(a):
    return np.quantile(a, [.25, .5, .75]) if len(a) else (np.nan,)*3


def representatives(dates, width=270):
    """Transitively connected components. Selection uses no sign or hit information."""
    if not len(dates):
        return np.array([], bool)
    delta = np.diff(days(dates))
    if np.any(delta <= 0):
        raise ValueError('Event dates must be sorted and unique')
    return np.r_[True, delta > width]


@dataclass
class Sample:
    name: str
    iso: str
    lead: str
    dates: pd.DatetimeIndex
    frame: pd.DataFrame
    releases: pd.DatetimeIndex
    turns: pd.DatetimeIndex
    start: pd.Timestamp = START
    end: pd.Timestamp = CUT
    minimum: int = 7


def standard(lead, name='all', strict=False, start=START, end=CUT):
    series, iso, family, target, event, sign = SPEC[lead]
    key = (iso, family, target, event)
    x = leads()[series]
    frame = event_frame(key)
    if strict:
        x = x[x.eligible]
        frame = frame[frame.eligible == 1]
    return Sample(name, iso, lead, support(key, strict)[0], frame, pd.DatetimeIndex(x.available),
                  pd.DatetimeIndex(x.available[x.direction == sign]), start, end)


def evaluate(s):
    events = s.frame[s.frame.date.between(s.start, s.end)].sort_values('date')
    assert events.date.is_unique and s.releases.is_unique and s.turns.is_unique
    assert s.turns.is_monotonic_increasing and s.releases.is_monotonic_increasing
    grid = s.dates.union(pd.DatetimeIndex(events.date)).unique().sort_values()
    grid = grid[(grid >= s.start) & (grid <= s.end)]
    g, pub = days(grid), days(s.releases)
    count = np.searchsorted(pub, g-30, side='right') - np.searchsorted(pub, g-270)
    stages = phase(s.iso, grid)
    covered = (count >= s.minimum)
    observed = grid.isin(events.date)
    use = covered & (stages != '')
    ix, labels = grid[use], stages[use]
    raw = ix[observed[use]]
    first = representatives(raw)
    anchors = raw[first]
    chosen = ix.isin(anchors)
    lags = lag(s.turns, ix)
    match = matched(ix, labels, lags > 0, chosen, 'A', s.lead, s.name, s.iso)
    matched_lags = lags[chosen]
    dates = anchors - pd.to_timedelta(matched_lags, unit='D')
    selected = dates[matched_lags > 0]
    assert selected.is_unique and len(selected) == match.actual.sum()
    raw_lags = lags[observed[use]]
    raw_leads = raw - pd.to_timedelta(raw_lags, unit='D')
    distinct = len(raw_leads[raw_lags > 0].unique())
    low, mid, high = summary(matched_lags[matched_lags > 0])
    out = dict(lead=s.lead, sample=s.name, economy=s.iso, n_calendar=len(events),
               n_reports_ok=int(observed[covered].sum()), n_events=len(raw), n_episodes=len(anchors),
               n_raw_hits=int((raw_lags > 0).sum()), n_raw_distinct_releases=distinct,
               n_distinct_releases=len(selected), **match.properties(),
               lead_p25_days=low, lead_median_days=mid, lead_p75_days=high)
    if len(raw):
        sizes = np.diff(np.r_[np.flatnonzero(first), len(raw)])
        last = raw[np.cumsum(sizes)-1]
    else:
        sizes, last = np.array([], int), anchors
    ep = pd.DataFrame({'lead': s.lead, 'sample': s.name, 'economy': s.iso,
                       'event': anchors, 'known': events.set_index('date').known.reindex(anchors).to_numpy(),
                       'cluster_end': last, 'events': sizes, 'phase': labels[chosen],
                       'release': dates.where(matched_lags > 0),
                       'days': np.where(matched_lags > 0, matched_lags, np.nan),
                       'matched': match.expected, 'hit': match.actual.astype(int)})
    return out, match, ep


def run():
    verify()
    rows, episodes, t, boots, raw_moments = [], [], [], [], []
    common = weights('A2')
    for lead in SPEC:
        record, test, ep = evaluate(standard(lead))
        se, stat, z, lo, hi = uncertainty(test, blocks(ep.event), common)
        record.update(se_pp=100*se, t=stat, lo90_pp=100*lo, hi90_pp=100*hi,
                      centred_boot_sd=z.std(ddof=1), raw_boot_p=(1+int((z >= stat-1e-12).sum()))/2001)
        t.append(stat)
        boots.append(z)
        episodes.append(ep)
        raw_moments.append(moments(test.actual - test.expected))
        rows.append(record)
    out = pd.DataFrame(rows)
    out['bh_q'] = bh(out.placebo_p)
    out['rw_p'], out['spa_p'] = stepdown(np.array(t), np.stack(boots))
    sr, skew, kurt = np.array(raw_moments).T
    out['score_ratio'] = sr
    out['deflation_trials'] = 87291
    out['deflation_hurdle'], out['deflated_score_prob'] = deflate(
        sr, skew, kurt, out.n_episodes.to_numpy(), 87291)
    selection = json.loads((HERE / 'selection.json').read_text())
    for field in ['score', 'rank_p', 'max_p']:
        out['selection_' + field] = [selection[k][field] for k in out.lead]
    out['selection_joint_p'] = selection['joint_p']
    out['c08_trials'] = selection['c08_original_trials']
    out.to_csv(HERE / 'primary.csv', index=False, float_format='%.15g')
    pd.concat(episodes).to_csv(HERE / 'episodes.csv', index=False, float_format='%.15g')
    print(out[['lead','n_events','n_episodes','hits','hit_rate','matched','lift_pp','placebo_p',
               'rw_p','selection_rank_p','selection_joint_p']].to_string(index=False))


if __name__ == '__main__':
    run()
