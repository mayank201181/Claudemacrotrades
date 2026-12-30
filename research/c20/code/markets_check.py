"""Offline integrity checks for the C20 public event-change ledger."""
from __future__ import annotations

from statistics import median

import numpy as np
import pandas as pd

from markets import (ASSETS, D, H, KEYS, MARKET, NY, TABLES, ZONES, clock,
                     close_info, daily, exact, load_events, local_day, move, side, sign_for)
from markets_data import Tape
from markets_sources import EVENTS


def synthetic():
    start = pd.Timestamp('2026-03-09T13:45Z')
    t = pd.date_range(start, periods=13, freq='5min')
    prices = pd.Series(np.arange(13) / 64 + 108., index=t)
    assert exact(Tape('regular', prices, 5), start, 'TY') == 12
    assert exact(Tape('missing', prices.drop(t[4]), 5), start, 'TY') is None
    assert exact(Tape('late', prices, 5), start + pd.Timedelta(minutes=1), 'TY') is None
    assert move('JPY', 150, 125) == 20 and move('AUD', .8, .6) == -25
    assert move('JGB', 135, 135.06) == 6 and move('US10Y', 4.25, 4.21) == -4
    assert sign_for('us_claims', 'TY') == 1 and sign_for('us_claims', 'DX') == -1
    assert sign_for('us_chicago', 'TY') == -1 and sign_for('kr_cpi', 'KOSPI') == -1
    assert all(side(x, 1) == 'near' for x in [-.5, .5, 0])
    assert side(.51, 1) == 'above' and side(-.51, 1) == 'below'
    # India after close. Thursday can use Friday. Friday cannot reach Monday.
    s = pd.Series([100., 101., 105., 103.], index=pd.bdate_range('2026-04-22', periods=4))
    thursday = pd.Timestamp('2026-04-23T10:30Z')
    mark = daily(Tape('cash', s), thursday, 'Nifty', 'close', 'Asia/Kolkata')
    assert mark.stop == pd.Timestamp('2026-04-24T10:00Z')
    assert daily(Tape('cash', s), thursday + D, 'Nifty', 'close', 'Asia/Kolkata') is None
    ids = pd.Series([1, 1, 2, 2], index=s.index)
    assert daily(Tape('roll', s, contract=ids), thursday + D - 10 * H,
                 'JGB', 'close', 'Asia/Tokyo') is None
    # A US release one week after the clock change must retain NY wall time.
    assert clock(pd.Timestamp('2026-03-05'), NY, '08:30').hour == 13
    assert clock(pd.Timestamp('2026-03-12'), NY, '08:30').hour == 12


def validate_intervals(events):
    assert not events.duplicated(KEYS + ['asset', 'horizon']).any()
    assert np.isfinite(events.change).all()
    disputed = pd.read_csv(TABLES / 'market_disputed.csv', parse_dates=['time_utc'])
    skip = set(zip(disputed.series, disputed.time_utc))
    for r in events.itertuples():
        zone = ZONES[r.release[:2]]
        assert r.asset in ASSETS[r.release[:2]] and r.polarity == sign_for(r.release, r.asset)
        ld = local_day(r.time_utc, zone)
        assert ld == pd.Timestamp(r.local_date)
        assert bool(r.holiday) == (ld.month == 12 and ld.day >= 24 or ld.month == 1 and ld.day <= 2)
        if r.horizon == '60m':
            assert (r.release, r.time_utc) not in skip
            assert pd.Timestamp(r.start) == r.time_utc and pd.Timestamp(r.end) - r.time_utc == H
            if pd.notna(r.ordinary):
                c = pd.Timestamp(r.ordinary_start)
                assert pd.Timestamp(r.ordinary_end) - c == H
                assert c.tz_convert(zone).time() == r.time_utc.tz_convert(zone).time()
                assert 1 <= (ld - local_day(c, zone)).days <= 7
        else:
            market, hm = close_info(r.asset, r.horizon)
            a, b = [clock(pd.Timestamp(k), market, hm) for k in (r.start, r.end)]
            assert a < r.time_utc < b and (local_day(b, zone) - ld).days in (0, 1)
            if pd.notna(r.ordinary):
                assert pd.Timestamp(r.ordinary_start) < pd.Timestamp(r.ordinary_end) <= pd.Timestamp(r.start)
        if pd.notna(r.event_55):
            total = r.event_55 + r.event_5
            if r.asset == 'DX':
                total += r.event_55 * r.event_5 / 100
            assert abs(total - r.pre) < 1e-7


def validate_stats(events, x):
    rows = pd.read_csv(TABLES / 'market_summary.csv').set_index(MARKET)
    leans = pd.read_csv(TABLES / 'market_leans.csv').set_index(MARKET + ['model'])
    assert rows.index.is_unique and leans.index.is_unique
    assert len(rows) == events.groupby(MARKET).ngroups

    def check(row, name, values):
        values = values.dropna().to_list()
        assert len(values) == row[name + '_n']
        for suffix, fn in [('med', lambda a: a), ('abs', abs)]:
            reported = row[name + '_' + suffix]
            if not values:
                assert pd.isna(reported)
            else:
                assert np.isclose(median(map(fn, values)), reported, atol=1e-7)

    for key, g in events.groupby(MARKET):
        line = rows.loc[key]
        for group in ('above', 'below', 'near', 'unclassified'):
            check(line, group, g.loc[g.group.eq(group), 'change'])
        check(line, 'ordinary', g.ordinary)
        check(line, 'holiday', g.loc[g.holiday, 'change'])
        check(line, 'other', g.loc[~g.holiday, 'change'])
    joined = events.merge(x, on=KEYS, how='left')
    assert joined.model.notna().all() and len(leans) == joined.groupby(MARKET + ['model']).ngroups
    for key, data in joined.groupby(MARKET + ['model']):
        line = leans.loc[key]
        calls = data[data.lean.abs() == 1]
        signed = calls.change * calls.lean * calls.polarity
        score = calls.surprise * calls.lean
        drift = calls.pre * calls.lean * calls.polarity
        check(line, 'right', signed[score > 0])
        check(line, 'wrong', signed[score < 0])
        check(line, 'tie', signed[score == 0])
        check(line, 'pre', drift)
        if drift.notna().any():
            assert np.isclose((drift.dropna() > 0).mean(), line.pre_aligned)
        assert line.calls_n == line.right_n + line.wrong_n + line.tie_n
    strict = pd.read_csv(TABLES / 'market_us_overlap.csv')
    assert not (strict.pair_clear & ~strict.event_clear).any()
    assert strict.loc[strict.pair_clear, ['other_high', 'other_releases', 'ordinary_high']].isna().all().all()
    assert strict.loc[strict.pair_clear, 'ordinary_start'].notna().all()


def published_calls(events):
    """Cross-check market windows using the committed walk, even on a clean clone."""
    names = pd.read_csv(TABLES / 'grades.csv')[['release','benchmark','model']]
    names = names[~names.model.str.endswith('_revised')]
    history = pd.read_csv(TABLES / 'walk.csv', parse_dates=['time_utc'])
    key = KEYS + ['model']
    scope = events[KEYS].drop_duplicates().merge(names, on=['release','benchmark'])
    # The public walk starts on each rule's first eligible date. Earlier
    # windows count toward event medians but cannot have a directional call.
    x = scope.merge(history[key + ['lean','surprise']], on=key, how='left', validate='1:1')
    x['lean'] = x.lean.fillna(0).astype(int)
    if EVENTS.exists():
        raw = x.merge(load_events(), on=key, how='left', validate='1:1', suffixes=('', '_source'))
        assert (raw.lean == raw.lean_source).all()
        active = raw.lean.ne(0)
        np.testing.assert_allclose(raw.surprise[active],raw.surprise_source[active])
    return x


def check_pairs(events, x):
    # Independent signed pair differences for every quoted US split.
    filters = pd.read_csv(TABLES / 'market_us_overlap.csv', parse_dates=['time_utc'])
    z = events[events.horizon.eq('60m') & events.release.str.startswith('us_')]
    z = z.merge(filters[KEYS + ['asset','event_clear','pair_clear']], on=KEYS + ['asset'],
                validate='1:1', how='left')
    assert z.event_clear.notna().all()
    z = z.merge(x[x.lean.ne(0)], on=KEYS)
    z['diff'] = (z.change - z.ordinary)*z.lean*z.polarity
    z['right'] = np.sign(z.surprise)*z.lean
    columns = MARKET + ['model']
    results = pd.read_csv(TABLES / 'market_us_directions.csv').set_index(columns + ['sample','side'])
    assert results.index.is_unique
    count = 0
    for key, group in z.groupby(columns):
        for sample in ['full','event_clear','pair_clear']:
            g = group if sample == 'full' else group[group[sample]]
            for tag, h in [('both',g),('above',g[g.lean>0]),('below',g[g.lean<0])]:
                if not len(h):
                    continue
                row = results.loc[key + (sample,tag)]
                count += 1
                if sample != 'full':
                    h = h[h.pair_clear]
                for label, outcome in [('right_excess',1), ('wrong_excess',-1)]:
                    v = h.loc[h.right.eq(outcome),'diff'].dropna()
                    assert len(v) == row[label + '_n']
                    assert int((v > 0).sum()) == row[label + '_positive']
                    assert int((v == 0).sum()) == row[label + '_flat']
                    assert np.isclose(median(v) if len(v) else np.nan, row[label + '_med'], equal_nan=True)
    assert count == len(results)
    print(f'Checked {count} US ordinary-hour comparisons on matched dates.')


def main():
    synthetic()
    data = pd.read_csv(TABLES / 'market_events.csv', parse_dates=['time_utc'])
    x = published_calls(data)
    validate_intervals(data)
    extra = pd.read_csv(TABLES / 'market_without_survey.csv', parse_dates=['time_utc'])
    validate_intervals(extra)
    joined = pd.concat([data[data.benchmark == "consensus"], extra], ignore_index=True)
    cols = [c for c in MARKET if c != "benchmark"]
    counts = pd.read_csv(TABLES / 'market_holiday.csv').set_index(cols)
    assert not joined.duplicated(cols + ["time_utc"]).any()
    for key, g in joined.groupby(cols):
        for tag, sample in [("holiday",g[g.holiday]),("other",g[~g.holiday])]:
            assert len(sample) == counts.loc[key, tag + "_n"]
            if len(sample):
                assert np.isclose(median(abs(sample.change)), counts.loc[key, tag + "_abs"])
    validate_stats(data, x)
    check_pairs(data, x)
    print(f'Checked {len(data)} market rows, {data.release.nunique()} releases, clocks and conditional medians.')


if __name__ == '__main__':
    main()
