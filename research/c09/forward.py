"""A4. Gross changes after fresh US publications. No paths or levels are saved.

Run python research/c09/forward.py only after sealing the discovery shortlist.
The opener can call run() instead. Shares are fractions. Deltas are matched
case less control, in the leg's units for medians and pp for shares.

all = every fresh fire with an observed move, even if the alarm is unscorable.
eligible = the subset also having phase and complete event support.
matched = eligible cases in strata with enough disjoint control dates.
false = eligible false alarms. false_matched uses the original retained strata,
reweighting their controls by the number of false alarms, never by control outcomes.
"""
from __future__ import annotations

from hashlib import sha256
import json

import numpy as np
import pandas as pd

from calendars import DAY, days, event_frame, leads, market, panel, phase, support
from primary import representatives, summary
from protocol import HERE, SPEC, digest, git, verify


LEGS = {
    'L1': [('US2Y', 'bp', 1), ('US10Y-US2Y', 'bp', 1)],
    'L2': [('SP500TR', 'pct', 1), ('SPX_RV63', 'vol_points', -1)],
    'L3': [('DXY', 'pct', -1)],
}
SESSIONS = (21, 63, 126)
RV = 63


def check_receipts():
    """Require both seals and the exact committed files before reading any prices."""
    for filename, required in [('primary_receipt.json', {'primary.csv', 'null_top3.csv'}),
                               ('shortlist_receipt.json', {'shortlist.csv'})]:
        receipt = json.loads((HERE / filename).read_text())
        if not required.issubset(receipt['sha256']):
            raise ValueError(f'Incomplete {filename}')
        for name, expected in receipt['sha256'].items():
            if digest(HERE / name) != expected:
                raise ValueError(f'Changed {name}')
            committed = git('show', receipt['commit'] + ':research/c09/' + name)
            if sha256(committed).hexdigest() != expected:
                raise ValueError(f'Wrong freeze revision for {name}')


def prices():
    """Check exact private series against the source receipts, including end dates."""
    series = {}
    for source, keys in [('cash', ['US2Y', 'US10Y', 'SPX', 'SP500TR']), ('fx', ['DXY'])]:
        records = pd.read_csv(HERE / (source + '_sources.csv'), index_col='instrument')
        for key in keys:
            x = market(source)[key].dropna()
            record = records.loc[key]
            frame = x.rename('close').to_frame()
            if source == 'fx':
                # The DXY receipt binds the C08 extra-hour flag as well as closes.
                if record.close_only_n != 0:
                    raise ValueError('Unexpected DXY supplements')
                frame['extra'] = False
                expected = record.close_and_flag_sha256
            else:
                expected = record.close_sha256
            data = frame.to_csv(index_label='date', date_format='%Y-%m-%d', lineterminator='\n')
            if sha256(data.encode()).hexdigest() != expected:
                raise ValueError(f'Source mismatch for {key}')
            series[key] = x
    series['US10Y-US2Y'] = (series.pop('US10Y') - series['US2Y']).dropna()
    series['SPX_RV63'] = series.pop('SPX')
    return series


def alarms(releases, turn, states, targets, mask):
    """Select first fires before applying any support, phase or outcome filter."""
    dates = pd.DatetimeIndex(releases)
    turn = np.asarray(turn, bool)
    if not dates.is_unique or not dates.is_monotonic_increasing:
        raise ValueError('Unordered assessment calendar')
    first = turn.copy()
    first[turn] = representatives(dates[turn])
    states = np.asarray(states, str)
    covered = panel.complete(mask, dates + 30*DAY, dates + 270*DAY)
    eligible = covered & (states != '')
    observed = first & eligible
    # Deliberately use every dated target, independently of the target's phase.
    times = np.sort(days(targets))
    published = days(dates)
    lag = np.r_[times, 10**9][np.searchsorted(times, published + 30)] - published
    false = observed & (lag > 270)
    q1, med, q3 = summary(lag[observed & ~false])
    n = int(observed.sum())
    counts = dict(n_turns=turn.sum(), n_fresh=first.sum(),
                  n_no_phase=(first & (states == '')).sum(),
                  n_no_support_after_phase=(first & (states != '') & ~covered).sum(),
                  n_alarms=n, n_alarm_hits=n - false.sum(), n_false_alarms=false.sum(),
                  false_alarm_rate=false.sum()/n if n else np.nan,
                  lag_p25_days=q1, lag_median_days=med, lag_p75_days=q3)
    return pd.DataFrame(dict(turn=turn, fresh=first, phase=states, eligible=eligible,
                             false=false), index=dates), counts


def coverage(index, h):
    """Valid observed-session intervals [i, i+h], including both endpoints."""
    valid = np.zeros(len(index), bool)
    if len(index) <= h:
        return valid
    d = index.to_numpy(dtype='datetime64[D]')
    segment = np.r_[0, np.cumsum(np.diff(d) > np.timedelta64(7, 'D'))]
    seen = np.r_[0, np.cumsum(np.is_busday(d))]
    observed = seen[h+1:] - seen[:-h-1]
    weekdays = np.busday_count(d[:-h], d[h:] + np.timedelta64(1, 'D'))
    valid[:-h] = (segment[:-h] == segment[h:]) & (5*observed >= 4*weekdays)
    return valid


def moves(prices, releases, h, unit):
    """Return the opening session index and move. No search past a bad window."""
    x = prices.dropna()
    if not x.index.is_unique or not x.index.is_monotonic_increasing or not np.isfinite(x).all():
        raise ValueError('Invalid market series')
    dates = days(x.index)
    pub = days(releases)
    start = np.searchsorted(dates, pub, side='right')
    valid = coverage(x.index, h)
    v = x.to_numpy(dtype=float)
    if unit in ('pct', 'vol_points') and np.any(v <= 0):
        raise ValueError('Nonpositive index')
    if unit == 'vol_points':
        # A missing RV at the first close does not move that close or shorten h.
        rv = np.full(len(x), np.nan)
        if len(x) > RV:
            windows = np.lib.stride_tricks.sliding_window_view(np.diff(np.log(v)), RV)
            good = coverage(x.index, RV)[:-RV]
            rv[RV:] = np.where(good, windows.std(axis=1, ddof=1) * np.sqrt(252)*100, np.nan)
        v = rv
    result = np.full(len(pub), np.nan)
    ok = np.r_[valid, False][start] & (np.r_[dates, 10**9][start] <= pub + 7)
    i = start[ok]
    if unit == 'bp':
        # H.15 rates are percent. Remove cancellation noise on equal spreads.
        result[ok] = np.round(100 * (v[i+h] - v[i]), 10)
    elif unit == 'pct':
        result[ok] = 100 * (v[i+h]/v[i] - 1)
    elif unit == 'vol_points':
        result[ok] = v[i+h] - v[i]
    else:
        raise ValueError(unit)
    return start, result


def match(frame, start, move, span):
    """Exact release-month and prior-day phase. One unit of mass per case.

    Reject overlaps with every covered fresh move, before any stratum drops.
    Return intervals may touch at one close. For volatility the span includes
    the initial 63-session history as well as the forward observation window.
    Controls need not be independent of each other. Their weights integrate
    over the eligible dates, without a new random draw or a significance test.
    """
    valid = np.isfinite(move)
    observed = valid & frame.fresh.to_numpy()
    eligible = valid & frame.eligible.to_numpy()
    cases = eligible & observed
    lo = np.searchsorted(start[observed], start - span, side='right')
    hi = np.searchsorted(start[observed], start + span)
    controls = eligible & ~frame.turn.to_numpy() & (lo == hi)
    keep = np.zeros(len(frame), bool)
    weight = np.zeros(len(frame))
    false_weight = np.zeros(len(frame))
    months = frame.index.month.to_numpy()
    labels = frame.phase.to_numpy()
    false = frame.false.to_numpy()
    for month, state in sorted(set(zip(months[cases], labels[cases]))):
        same = (months == month) & (labels == state)
        hits, pool = cases & same, controls & same
        if pool.sum() < hits.sum():
            continue
        keep |= hits
        weight[pool] = hits.sum()/pool.sum()
        false_weight[pool] = (hits & false).sum()/pool.sum()
    assert np.isclose(weight.sum(), keep.sum())
    assert np.isclose(false_weight.sum(), (keep & false).sum())
    return observed, cases, keep, weight, false_weight


def describe(move, mass, sign):
    """Quartiles invert cumulative mass, averaging adjacent values at a boundary."""
    use = mass > 0
    x, w = move[use], mass[use].astype(float)
    q = np.full(3, np.nan)
    positive = directional = np.nan
    if len(x):
        assert np.isfinite(x).all()
        order = np.argsort(x)
        x, w = x[order], w[order]
        cdf = np.cumsum(w) / w.sum()
        for k, p in enumerate((.25, .5, .75)):
            i = np.searchsorted(cdf, p - 1e-12)
            q[k] = (x[i] + x[i+1])/2 if abs(cdf[i] - p) <= 1e-12 else x[i]
        positive = np.average(x > 0, weights=w)
        directional = np.average(sign*x > 0, weights=w)
    return dict(n=len(x), p25=q[0], median=q[1], p75=q[2],
                positive_share=positive, directional_share=directional)


def comparison(frame, prices, h, unit, sign):
    start, move = moves(prices, frame.index, h, unit)
    span = h + (RV if unit == 'vol_points' else 0)
    all_fires, cases, matched, weights, false_weights = match(frame, start, move, span)
    false = frame.false.to_numpy()
    result = dict(n_missing_market=int((frame.fresh.to_numpy() & ~all_fires).sum()),
                  n_unmatched=int((cases & ~matched).sum()))
    for group, mass in [('all', all_fires), ('eligible', cases), ('matched', matched),
                        ('control', weights), ('false', cases & false),
                        ('false_matched', matched & false), ('false_control', false_weights)]:
        for field, value in describe(move, mass, sign).items():
            result['n_' + group if field == 'n' else group + '_' + field] = value
    for prefix in ('', 'false_'):
        for field, label, scale in [('median', 'median_delta', 1),
                                    ('positive_share', 'positive_delta_pp', 100),
                                    ('directional_share', 'directional_delta_pp', 100)]:
            result[prefix + label] = scale * (result[prefix + 'matched_' + field] -
                                               result[prefix + 'control_' + field])
    return result


def run():
    check_receipts()
    verify()
    series = prices()
    rows = []
    for lead, (source, iso, family, target, event, side) in SPEC.items():
        key = (iso, family, target, event)
        ledger = leads()[source]
        dates = ledger.available
        frame, counts = alarms(dates, ledger.direction == side, phase(iso, dates),
                               event_frame(key).date, support(key)[2])
        for leg, unit, sign in LEGS[lead]:
            x = series[leg]
            for h in SESSIONS:
                stats = comparison(frame, x, h, unit, sign)
                rows.append(dict(lead=lead, leg=leg, sessions=h, unit=unit,
                                 expected_direction='up' if sign > 0 else 'down',
                                 first_session=x.index[0].date(), last_session=x.index[-1].date(),
                                 **counts, **stats))
    results = pd.DataFrame(rows)
    results.to_csv(HERE / 'forward.csv', index=False, float_format='%.15g')
    return results


if __name__ == '__main__':
    print(len(run()), 'A4 forward comparisons')
