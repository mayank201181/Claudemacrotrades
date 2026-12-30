"""Regenerate item 3. See README.md for pinned dependencies, data clocks and usage."""
from zipfile import ZipFile
import json

import numpy as np
import pandas as pd

from inputs import HERE, SCAN_CODE, CACHE, acquire, prepare, prices
from inference import select, stats, test

PRIMARY = 'USDJPY | quiet up | J10'
NOON = 'USDJPY H.10'
HORIZONS = ['J5', 'J10', 'J5_to_J10']
END = pd.Timestamp('2026-12-21')


def save(df, name):
    df.to_csv(HERE / f'{name}.csv', index=False, float_format='%.12g', date_format='%Y-%m-%d')


def state(x):
    """C12 feature engine used by D08 common.states; no unrelated controls."""
    import fx
    assert x.index.is_monotonic_increasing and x.index.is_unique and (x > 0).all()
    assert x.index.weekday.max() < 5 and not x.index.strftime('%m-%d').isin(['01-01', '12-25']).any()
    assert x.index[-1] <= END
    s = fx.state(x)
    z = s[['fx_pre', 'fx_5d_pct', 'ma_50', 'ma_200', 'rv_20_pct', 'rv_median_pct', 'rv_ratio']].copy()
    z.columns = ['level', 'week_pct', 'ma50', 'ma200', 'rv20_pct', 'rv_med_pct', 'rv']
    z['trend'] = s.above_50.map({1: 'A', 0: 'B'}).fillna('?') + s.above_200.map({1: 'A', 0: 'B'}).fillna('?')
    z['pre'] = x.index
    return z


def windows(z, pair, first_year, month=1):
    """D08 t10.windows timing and t10.next_to_J{5,10} returns, also for pre-2000.

    Keep original calendar lags, shift the purchase to D08's 'event' field as
    required in candidate 2. H.10 uses observed noon publication dates only.
    """
    idx, x = z.index, z.level
    rows = []
    for y in range(first_year, 2027):
        first = pd.Timestamp(y, month, 1)
        d24 = first - pd.DateOffset(months=1) + pd.Timedelta(days=23)
        i, j = idx.searchsorted(d24) - 1, idx.searchsorted(first)
        if i < 0:
            continue
        pre, entry, j5, j10 = idx[[i, i + 1, j + 4, j + 9]]
        assert pre < d24 <= entry < first <= j5 < j10 and j10.month == month
        assert 1 <= (d24 - pre).days <= 4 and j10.day <= 19
        snap = z.loc[pre]
        if not np.isfinite(snap.rv) or '?' in snap.trend:
            flag = 'insufficient history'
        elif snap.trend != 'AA':
            flag = 'trend fails'
        elif snap.rv > 1:
            flag = 'vol fails'
        else:
            flag = 'eligible spot proxy'
        def move(a, b):
            return (x.at[b] / x.at[a] - 1) * 100
        rows.append(dict(pair=pair, year=y, month=month, pre=pre, entry=entry, exit5=j5, exit10=j10,
                         trend=snap.trend, fast_above_slow=snap.ma50 > snap.ma200,
                         week_pct=snap.week_pct, rv=snap.rv, signal=flag,
                         J5=move(entry, j5), J10=move(entry, j10), J5_to_J10=move(j5, j10)))
    d = pd.DataFrame(rows)
    # Absolute tolerance handles a zero return in 1975 to machine precision.
    np.testing.assert_allclose(d.J10, 100 * ((1 + d.J5 / 100) * (1 + d.J5_to_J10 / 100) - 1),
                               atol=1e-12)
    return d


def validate(d, z, months):
    """The post-1999 turns and every monthly date must reproduce the D08 implementation."""
    import t10
    utc = d.query("pair == 'USDJPY'")
    for name, pair, ledger, col in [('t10_events.csv', 'USDJPY', utc, 'asset'),
                                    ('t10_noon.csv', NOON, d[d.pair.eq(NOON) & d.year.ge(2000)], 'pair')]:
        archived = pd.read_csv(SCAN_CODE / name)
        archived = archived[archived[col].eq('USDJPY')]
        original = t10.windows(z[pair].level, z[pair], [], month=1)
        assert len(original) == len(archived) == len(ledger) == 27
        for old, new in [('next_to_J5', 'J5'), ('next_to_J10', 'J10'), ('rv', 'rv')]:
            np.testing.assert_allclose(ledger[new], original[old], atol=1e-10)
            np.testing.assert_allclose(ledger[new], archived[old], atol=1e-8)
        for old, new in [('pre', 'pre'), ('event', 'entry'), ('exit5', 'exit5'), ('exit10', 'exit10')]:
            assert np.array_equal(ledger[new].values, pd.to_datetime(archived[old]).values)
    comparison = pd.read_csv(SCAN_CODE / 't10_other_months.csv').sort_values(['year', 'month'])
    assert len(months) == len(comparison) == 297
    for old, new in [('pre', 'pre'), ('event', 'entry'), ('exit5', 'exit5'), ('exit10', 'exit10')]:
        assert np.array_equal(months[new].values, pd.to_datetime(comparison[old]).values)
    np.testing.assert_allclose(months.rv, comparison.rv, atol=1e-8)
    assert months.trend.tolist() == comparison.trend.tolist()


def excursions(active, z):
    """Exclude the entry bar. Include all later observed lows through the exit close."""
    import t10_inputs
    t10_inputs.ROOT = CACHE
    lows = t10_inputs.intraday().low
    age = t10_inputs.early_lags()
    rows, hits = [], []
    for r in active.itertuples():
        entry = z.level.at[r.entry]
        leg = lows.loc[(lows.index > r.entry) & (lows.index <= r.exit10)]
        expected = z.loc[r.entry:r.exit10].index[1:]
        assert expected.difference(leg.index).empty
        assert (z.level.loc[expected] >= leg.loc[expected]).all()
        # A down cross can skip a barrier. An intraday low is not a guaranteed fill.
        path = 100 * (leg / entry - 1)
        regular = path.loc[expected]
        assert all(day.strftime('%m-%d') in {'01-01', '12-25'} for day in leg.index.difference(expected))
        first = path[path.index <= r.exit5]
        before = path[path.index < r.exit10]
        through = path[path.index <= r.exit10]
        row = dict(year=r.year, entry=r.entry, exit5=r.exit5, exit10=r.exit10, J5=r.J5, J10=r.J10,
                   lag_pre_min=age.get(r.pre), lag_entry_min=age.get(r.entry),
                   lag_exit5_min=age.get(r.exit5), lag_exit10_min=age.get(r.exit10),
                   n_lows=len(path), n_holiday_lows=len(path)-len(regular),
                   min_regular_J10_pct=regular.min(), min_J5_pct=first.min(), min_before10_pct=before.min(),
                   min_J10_pct=through.min(), worst_session=through.idxmin())
        for level in [1, 2, 3]:
            for label, sample in [('J5', first), ('before10', before), ('J10', through)]:
                dates = sample.index[sample <= -level]
                assert set(dates) <= set(expected), 'holiday-only breach'
                row[f'hit{level}_{label}'] = len(dates) > 0
                if label == 'J10':
                    row[f'first{level}'] = dates.min()
                    row[f'sessions{level}'] = len(dates)
                    for date in dates:
                        hits.append(dict(year=r.year, barrier_pct=-level, session=date,
                                         intraday_low_vs_entry_pct=sample.at[date], first=date == dates.min()))
        rows.append(row)
    save(pd.DataFrame(hits), 'touches')
    out = pd.DataFrame(rows)
    save(out, 'paths')
    return out


def classify(d):
    return d[d.signal.eq('eligible spot proxy')].copy()


def split(d):
    k = int(.7 * len(d))
    return d.iloc[:k], d.iloc[k:]


def comparisons(d, months, z):
    import t10
    base = d[d.pair.eq('USDJPY')]
    active = classify(base)
    full, late = split(active)
    old = classify(d[d.pair.eq(NOON) & d.year.lt(2000)])
    bridge = classify(d[d.pair.eq(NOON) & d.year.ge(2000)])
    exact_clock = active[active.pre >= '2005-01-01']
    ordinary = classify(months)
    # Keep the historical split within each sample in the event ledger.
    d['period'] = 'non-signal'
    for pair in z:
        eligible = classify(d[d.pair.eq(pair)])
        d.loc[eligible[eligible.year < 2000].index, 'period'] = 'pre'
        for label, part in zip(('fit', 'holdout'), split(eligible[eligible.year >= 2000])):
            d.loc[part.index, 'period'] = label
    save(d, 'events')
    save(months, 'other_months')
    paths = excursions(active, z['USDJPY'])
    sample = [
        ('Fit', full), ('Holdout', late), ('All NY', active),
        ('1975–99 noon', old), ('2000–26 noon', bridge), ('2005+ signals', exact_clock),
        ('Other months', ordinary), ('Drop best', active.drop(index=active.J10.idxmax())),
        ('Holdout drop best', late.drop(index=late.J10.idxmax())),
        ('Week up', active[active.week_pct.gt(0)]), ('Week flat/down', active[active.week_pct.le(0)]),
        ('MA50 > MA200', active[active.fast_above_slow]), ('MA50 ≤ MA200', active[~active.fast_above_slow])]
    for start in [1970, 1980, 1990, 2000, 2010, 2020]:
        sub = old if start < 2000 else active
        sample.append((f'{start}s', sub[sub.year.between(start, start + 9)]))
    for m in range(2, 13):
        sample.append((f'Exit month {m:02}', ordinary[ordinary.month.eq(m)]))
    # D08's six state buckets plus the unconditional comparator.
    tests = []
    names = ['all', 'quiet up', 'high vol up', 'quiet other', 'high vol other', 'low vol', 'high vol']
    regimes = t10.regimes(base)
    assert list(regimes.values())[1].index.equals(active.index)
    for label, rows in zip(names, regimes.values(), strict=True):
        for outcome in HORIZONS:
            variant = f'USDJPY | {label} | {outcome}'
            tests.append(test(rows, z['USDJPY'], variant,
                              'primary' if variant == PRIMARY else 'test', outcome))
    for pair in z:
        if pair in ('USDJPY', NOON):
            continue
        alt = classify(d[d.pair.eq(pair)])
        sample += [(pair, alt), (pair + ' fit', split(alt)[0]), (pair + ' holdout', split(alt)[1])]
        tests.append(test(alt, z[pair], pair + ' | quiet up | J10', 'test'))
    for label, rows, pair, start in [('clock 2005+', exact_clock, 'USDJPY', '2005-01-01'),
                                     ('noon bridge', bridge, NOON, '1999-12-01'),
                                     ('holdout', late, 'USDJPY', str(late.pre.iloc[0].date()))]:
        tests.append(test(rows, z[pair], f'USDJPY | quiet up | {label} J10', 'test', start=start))
    # The pre-sample is a separate replication, held outside the modern max-z choice.
    variants = select(tests)
    replication = test(old, z[NOON], 'USDJPY | quiet up | noon 1975–99 J10',
                       'test', start='1974-12-01', end='1999-11-30')[0]
    detail = [
        replication,
        dict(variant='USDJPY | full execution with tom-next', role='unavailable', n=0),
        dict(variant='USDJPY | same-state other months', role='diagnostic', n=len(ordinary)),
        dict(variant='USDJPY | path lows by J5, before and through J10 at −1, −2 and −3%', role='diagnostic',
             n=len(paths)),
        dict(variant='USDJPY | drop best, decades, week direction, MA order, fit split', role='diagnostic',
             n=len(active))]
    variants = pd.concat([variants, pd.DataFrame(detail)], ignore_index=True)
    save(variants, 'variants')
    data = pd.DataFrame([stats(part, name, horizon) for name, part in sample for horizon in ('J5', 'J10')])
    save(data, 'robustness')
    return paths, data, variants


def context(z, paths):
    import t10
    import markets
    live = z['USDJPY'].iloc[-1]
    stamp = markets.final_minute('USDJPY')[1]
    orig = pd.read_csv(SCAN_CODE / 't10_targets.csv').query("asset == 'USDJPY'").iloc[0]
    np.testing.assert_allclose([live.level, live.ma50, live.ma200, live.rv],
                               [orig.level, orig.mean50, orig.mean200, orig.rv], atol=5e-7)
    assert live.pre == END and live.trend == 'AA' and live.rv <= 1
    # Use D08's analytical RV/MA boundary calculation, with no scenario tuned to outcomes.
    t10.save = lambda *args: None
    scenarios = t10.scenarios()
    np.testing.assert_allclose(scenarios, pd.read_csv(SCAN_CODE / 't10_scenarios.csv'), atol=1e-6)
    save(scenarios, 'scenarios')
    txt = (CACHE / 'financial_lf121626.htm').read_text()
    assert 'December 16, 2026' in txt and 'Updated December 18, 2026' in txt
    block = txt.split('CFTC Code #097741', 1)[1].split('Positions', 1)[1]
    counts = [int(v.replace(',', '')) for v in block.strip().splitlines()[0].split()]
    net = counts[6] - counts[7]
    assert net == orig.net and (orig.report, orig.released) == ('2026-12-16', '2026-12-18')
    fed = (CACHE / 'fed_20261209.html').read_text()
    assert 'to 4 to 4-1/4 percent' in fed
    us = pd.read_csv(CACHE / 'emcarry_bis.csv').query("REF_AREA == 'US'").set_index('TIME_PERIOD').OBS_VALUE
    jp = pd.read_csv(CACHE / 'boj.csv').set_index('TIME_PERIOD').OBS_VALUE
    events = json.loads((CACHE / 'global.json').read_text())['events']
    public, = [e for e in events if e['id'] == '1001645337901']
    assert public['actual'] == public['forecast'] and public['date'].startswith('2026-12-18')
    assert jp.iloc[-1] == public['previous'] and us.iloc[-1] == (4 + 4.25) / 2
    rba = (CACHE / 'rba_201902.html').read_text()
    assert '2 pips' in rba and '300 pips' in rba
    # Calculate reference policy accrual only. Daily rates over the historic holds
    # are deliberately ex post, never used to choose a signal or compute net P&L.
    rates = pd.concat([us.rename('us'), jp.rename('jp')], axis=1).sort_index()
    rates.index = pd.to_datetime(rates.index)
    rates = rates.resample('D').asfreq().ffill(limit=10)
    carry = []
    for r in paths.itertuples():
        obs = rates.loc[r.entry:r.exit10 - pd.Timedelta(days=1)]
        assert len(obs) == (r.exit10 - r.entry).days
        valid = (obs.us - obs.jp).dropna()
        carry.append(dict(year=r.year, calendar_days=len(obs),
                          covered_days=len(valid),
                          policy_differential_bp=100 * valid.sum() / 365 if len(valid) == len(obs)
                          else np.nan))
    save(pd.DataFrame(carry), 'policy')
    future = pd.bdate_range('2027-01-02', '2027-01-31')
    days = (future[9] - pd.Timestamp('2026-12-24')).days
    ref = dict(as_of=str(live.pre.date()), observed_ny=stamp, price=live.level, mean50=live.ma50,
               mean200=live.ma200, rv20=live.rv20_pct, rv_median=live.rv_med_pct, ratio=live.rv,
               leveraged_net=net, leveraged_pctile_3y=orig.pctile, US_midpoint_pct=us.iloc[-1],
               JP_actual_pct=public['actual'], JP_forecast_pct=public['forecast'],
               expected_exit5=str(future[4].date()), expected_exit10=str(future[9].date()),
               policy_bp=100 * (us.iloc[-1] - public['actual']) * days / 365,
               reference_spread_bp=.02 / live.level * 10000)
    (HERE / 'current.json').write_text(json.dumps(ref, ensure_ascii=False, indent=2) + '\n')
    return ref


def main():
    prepare()
    sources = acquire()
    save(pd.DataFrame(sources).sort_values('file'), 'sources')
    p = prices()
    import early_fx
    with ZipFile(CACHE / 'h10.zip') as archive:
        history = early_fx.noon('BoJ', archive.read('H10_data.xml').decode(), set(range(1971, 2027)))
    # Long USD on every transfer. Compute means and volatility after inversion.
    z = {(pair if pair.startswith('USD') else 'USD' + pair[:3]):
         state(x if pair.startswith('USD') else 1 / x) for pair, x in p.items()}
    z[NOON] = state(history.sort_index().loc[:END])
    d = pd.concat([windows(g, pair, 1975 if pair == NOON else 2000) for pair, g in z.items()],
                  ignore_index=True)
    other = pd.concat([windows(z['USDJPY'], 'USDJPY', 2000, m) for m in range(2, 13)],
                      ignore_index=True).sort_values(['year', 'month'])
    validate(d, z, other)
    paths, data, variants = comparisons(d, other, z)
    live = context(z, paths)
    from audit_minutes import audit
    from render import build
    audit(p['USDJPY'])
    build()
    print(data[data.horizon.eq('J10')].to_string(index=False))
    print(variants[['variant', 'n', 'p_shuffled', 'p_matched', 'p_selected']].to_string(index=False))
    print(live)
    print(paths.to_string(index=False))


if __name__ == '__main__':
    main()
