"""Snapshot known at the latest completed New York close. Never read later observations."""
from __future__ import annotations

import json

import numpy as np
import pandas as pd

from definitions import EAST, FX, NY_SOURCES, RATES, cost_table, floor
from exchanges import sessions
from panels import (compress, daily_change, east_kind, move, normal, slope, source, tape, target)
from public import NY_CUT
from study import TABLES

CUT = pd.Timestamp(NY_CUT)
BANDS = [0, .5, 1, 2, np.inf]


def value(x):
    return round(float(x), 5) if pd.notna(x) and np.isfinite(x) else None


def day(x):
    return str(pd.Timestamp(x).date()) if not pd.isna(x) else None


def past_gaps(data, price, actual, expectation, age, before, dst, cost):
    """Compare like checkpoints. Every analogue must have finished before the current shock."""
    residual = actual - expectation
    if not np.isfinite(residual) or residual == 0:
        return None
    y = price.close
    if age == 'NY17':
        start = tape(dst).close.loc[:CUT].reindex(data['last']).to_numpy()
        now = move(price.base.reindex(data.index), start, dst) / data.sigma
        advance = 0
    else:
        advance = age
        start = y.shift(-age).reindex(data.index)
        now = move(price.base.reindex(data.index), start, dst)/data.sigma
    r = now - data.pred
    i = np.searchsorted(BANDS, abs(residual), side='right') - 1
    lo, hi = BANDS[i:i+2]
    hit = ((data.shocks > 0) & (np.sign(r) == np.sign(residual)) &
           (r.abs() >= lo) & (r.abs() < hi) & (data.index < before))
    answer = dict(checkpoint='NY17' if age == 'NY17' else f'close+{age}',
                  absolute_gap_from=lo, absolute_gap_below=value(hi), sign=int(np.sign(residual)))
    for h in [1, 5]:
        ahead = advance + h - (1 if age == 'NY17' else 0)
        end = y.shift(-ahead).reindex(data.index)
        dates = pd.Series(y.index, index=y.index).shift(-ahead).reindex(data.index)
        outcome = -np.sign(r) * move(start, end, dst) / data.sigma
        ok = hit & (dates < before) & np.isfinite(outcome)
        z = outcome[ok]
        answer[f'next_{h}'] = dict(n=len(z), first=day(data.event[ok].min()), last=day(data.event[ok].max()),
                                   mean_toward_z=value(z.mean()), net_toward_z=value((z-cost/data.sigma[ok]).mean()),
                                   fraction_toward=value((z > 0).mean()) if len(z) else None,
                                   fixed_gap_closed=value((z >= r[ok].abs()).mean()) if len(z) else None)
        if 3 <= len(z) <= 9:
            from inference import coin
            net = z - cost/data.sigma[ok]
            answer[f'next_{h}']['thin'] = dict(
                source_dates=[day(v) for v in data.event[ok]],
                dates=[day(v) for v in z.index], through=[day(v) for v in dates[ok]],
                shock_z=[value(v) for v in data.shock[ok]],
                gross_z=[value(v) for v in z], net_z=[value(v) for v in net],
                cost_z=[value(v) for v in (cost/data.sigma[ok])],
                wins=int((net > 0).sum()), p_fair_sign=coin(len(z), int((net > 0).sum())))
    return answer


def snapshot_target(src, mode, event, dst, cost):
    """Rebuild the trailing slope with a pending row even on a holiday."""
    kind = east_kind(dst)
    summary = dict(market=dst, clock=kind, expected_z=None, done_z=None, gap_z=None, past_gaps=None)
    y = target(dst, kind).loc[:CUT].copy()
    # Exclude unreleased closing observations for delayed official yields.
    if dst in ('JP10Y','AU10Y'):
        stop = CUT - (pd.offsets.BDay(1) if dst == 'JP10Y' else pd.offsets.BDay(7))
        y = y.loc[:stop]
    valid = y.close.dropna()
    summary['last_published_observation'] = day(valid.index.max())
    before = valid.loc[:event]
    if before.empty or (event - before.index[-1]).days > 7:
        summary['status'] = 'stale or missing domestic observations'
        return summary
    s = source(src, mode).loc[:CUT]
    if src == 'US2Y':
        s = s.loc[s.index < CUT]
    # A placeholder only for *forecasting*. It is never called a trading day.
    idx = y.index.append(pd.DatetimeIndex([CUT + pd.Timedelta(days=1)]))
    d = compress(s, idx)
    which = (d['first'] <= event) & (d['last'] >= event)
    if not which.any():
        summary['status'] = 'no covered event window'
        return summary
    opening = d.index[which][0]
    sig = y.sigma.reindex(d.index)
    skip = {'JP10Y': 2, 'AU10Y': 10}.get(dst, 0)
    history = y.move.shift(skip).tail(21)
    sig.iloc[-1] = max(float(history.abs().mean(skipna=False))*1.2533, floor(dst))
    if kind == 'asia' and dst != 'THB':
        x = tape(dst).loc[:CUT]
        sig[:] = normal(daily_change(dst,x), floor(dst)).reindex(d['first']).to_numpy()
    d['sigma'] = sig
    d['beta'] = slope(d.x, y.move.reindex(d.index) / sig)
    if dst in ('JP10Y', 'AU10Y'):
        d['beta'] = d.beta.shift(2 if dst == 'JP10Y' else 10)
    d['pred'] = d.beta * d.x
    row = d.loc[opening]
    summary.update(beta_250=value(row.beta), source_sessions=int(row.legs), expected_z=value(row.pred),
                   first_session=day(opening) if opening <= CUT else None,
                   reference_date=day(before.index[-1]))
    observed = valid.loc[valid.index > event]
    if len(observed):
        mark = observed.iloc[-1]
        age = int(y.index.get_loc(observed.index[-1]) - y.index.get_loc(opening))
        summary.update(status='published local close', as_of=day(observed.index[-1]),
                       initial_open_z=value(move(before.iloc[-1], y.open.loc[opening], dst)/row.sigma))
    elif kind == 'asia' and dst != 'THB' and CUT in tape(dst).index and pd.notna(tape(dst).at[CUT, 'close']):
        mark = tape(dst).at[CUT, 'close']
        age = 'NY17'
        summary.update(status='interim NY17, next Asia session pending', as_of=NY_CUT)
    else:
        summary['status'] = 'awaiting local session or publication'
        return summary
    done = move(before.iloc[-1], mark, dst) / row.sigma
    summary.update(done_z=value(done), gap_z=value(done-row.pred))
    summary['past_gaps'] = past_gaps(d, y, done, row.pred, age, event, dst, cost)
    return summary


def build():
    dates = sessions('XNYS')
    dates = dates[dates <= CUT][-5:]
    assert dates[-1] == CUT
    budgets = cost_table().round_trip.to_dict()
    result = dict(as_of='2026-12-24T17:00:00-05:00', run_utc='2026-12-26',
                  sessions=[day(t) for t in dates], threshold_abs_z=2, big_moves=[], coverage=[],
                  units='USD per foreign unit is inverted to foreign units per USD. Yields rise with rates. '
                        'Gap = observed minus 250-session forecast in target normal days. Null marks are unknown.',
                  clocks='Latest NY close. No Christmas Day Asian closes. US2Y par observation published later is withheld. '
                         'US2_F is a two-year note futures sensitivity. Brent and copper intraday use labelled CFDs. '
                         'Regional and indicative clocks are separated from domestic venue prices.',
                  daily_crosscheck=[], daily_coverage=[])

    def coverage(src, mode, d):
        missing = []
        for t in d.index[d.z.isna()]:
            cause = ('later release withheld' if src == 'US2Y' and t == CUT else
                     'missing session mark' if pd.isna(d.at[t,'move']) else
                     'incomplete prior 21-session scale')
            missing.append(dict(date=day(t), reason=cause))
        return dict(source=src, mode=mode, z=[value(z) for z in d.z], n=int(d.z.count()), missing=missing)

    for src in NY_SOURCES + ['US2_F']:
        mode = 'CC' if src == 'US2Y' else 'NY'
        d = source(src, mode).reindex(dates)
        if src == 'US2Y':
            d.loc[CUT, 'z'] = np.nan
        result['coverage'].append(coverage(src, mode, d))
        for t, z in d.loc[d.z.abs() >= 2, 'z'].items():
            result['big_moves'].append(dict(source=src, mode=mode, date=day(t), z=value(z),
                targets=[snapshot_target(src, mode, t, dst, budgets[dst]) for dst in EAST]))
        if src in NY_SOURCES and src != 'US2Y':
            cc = source(src, 'CC').reindex(dates)
            result['daily_coverage'].append(coverage(src, 'CC', cc))
            for t, z in cc.loc[cc.z.abs() >= 2, 'z'].items():
                result['daily_crosscheck'].append(dict(source=src, mode='CC', date=day(t), z=value(z),
                    targets=[snapshot_target(src, 'CC', t, dst, budgets[dst]) for dst in EAST]))
    TABLES.mkdir(exist_ok=True, parents=True)
    (TABLES/'today.json').write_text(json.dumps(result, indent=2, ensure_ascii=False, allow_nan=False)+'\n')


if __name__ == '__main__':
    build()
