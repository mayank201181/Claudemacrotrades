"""Korea CPI bridge and event scan. Run from research/d05 after the common inputs."""
from pathlib import Path
import re

import numpy as np
import pandas as pd

from common import nearest, price, split, states
from cpi_inputs import END, WORK, check_context, ktb2, produce, read
from exports import kospi

CODE = Path('code')
SAMPLE = pd.period_range('2023-02', '2026-12', freq='M')
HORIZONS = ['d0', 'd1', 'd5']
CORE = 'ex_food_energy'
BASKET = [CORE, 'div_A', 'petroleum', 'electricity', 'city_gas', 'district_heating']


def save(frame, name):
    frame = frame.copy()
    for key in ('month', 'ref'):
        if key in frame:
            frame[key] = frame[key].astype(str)
    frame.to_csv(CODE / f'cpi_{name}.csv', index=False, float_format='%.8g',
                 date_format='%Y-%m-%d', lineterminator='\n')


def signal(series, lag, carry=False):
    """Observed day 1–18 mean vs lagged monthly mean, optional last-quote projection."""
    assert series.index.max() == END and series.index.is_unique
    partial = series[series.index.day <= 18]
    by_month = partial.groupby(partial.index.to_period('M'))
    baseline = series.groupby(series.index.to_period('M')).mean().shift(lag)
    current = by_month.mean()
    if carry:
        days = current.index.days_in_month
        current = (current * 18 + by_month.last() * (days - 18)) / days
    return pd.DataFrame({'change': (current / baseline - 1) * 100, 'prior': baseline,
                         'mean': by_month.mean(), 'last': by_month.last(), 'n': by_month.count()})


def fit(proxy, moves):
    """One in-sample affine mapping per component, using all available matched months."""
    y = moves.reindex(SAMPLE)
    x = proxy.reindex(SAMPLE)
    assert y.notna().sum() == 46 and pd.isna(y.iloc[-1]) and x.notna().all()
    slope, intercept = np.polyfit(x[y.notna()], y.dropna(), 1)
    return intercept + slope * x, intercept, slope


def bridge():
    check_context()
    panel = read('kr_cpi.csv', parse_dates=['date']).pivot(index='date', columns='series', values='index')
    panel.index = panel.index.to_period('M')
    cpi = panel.reindex(pd.period_range('2010-01', '2026-12', freq='M'))
    assert cpi.iloc[-1].isna().all() and cpi.loc['2022':'2026-11', BASKET].notna().all().all()
    realized = cpi.pct_change(12, fill_method=None) * 100
    # Independent dissemination of the same two national series.
    oecd = read('mini.csv')
    for k, item in [('_T', 'all'), ('_TXCP01_NRG', CORE)]:
        o = oecd[oecd.EXPENDITURE.eq(k) & oecd.UNIT_MEASURE.eq('PA')]
        y = o.set_index('TIME_PERIOD').OBS_VALUE
        y.index = pd.PeriodIndex(y.index, freq='M')
        np.testing.assert_allclose(y.reindex(SAMPLE[:-1]), realized.loc[SAMPLE[:-1], item], atol=1e-6)
    # Net expenditure shares evolve with relative prices. Normalize with 2022 means.
    w = read('kr_weights.csv').set_index('series').weight
    assert np.isclose(w[BASKET].sum(), 1000)
    gross = cpi[BASKET + ['fresh']].div(cpi.loc['2022'].mean()[BASKET + ['fresh']]).mul(w[BASKET + ['fresh']])
    gross['other_food'] = gross.div_A - gross.fresh
    total = gross[BASKET].sum(axis=1, min_count=len(BASKET))
    shares = gross.div(total, axis=0).shift()
    moves = cpi.pct_change(fill_method=None) * 100
    moves['other_food'] = gross.other_food.pct_change(fill_method=None) * 100
    replication = total.pct_change(fill_method=None) * 100 - moves['all']
    assert replication.loc[SAMPLE[:-1]].abs().max() < .015
    base = (cpi.shift() / cpi.shift(12) - 1) * 100
    fresh, cover, count, basket = produce()
    save(basket, 'produce')
    gas = read('history.csv', parse_dates=['date']).set_index('date')
    gas = signal(gas.loc[gas.code.eq('GASOLINE_KR'), 'value'], 1, carry=True)
    fx = signal(price('USDKRW'), 3)
    pred = pd.DataFrame(index=SAMPLE)
    pred['fresh'], f0, f1 = fit(fresh, moves.fresh)
    pred['petroleum'], g0, g1 = fit(gas.change, moves.petroleum)
    pred['other_food'] = moves.other_food.loc[SAMPLE[:-1]].median()
    for k in ['electricity', 'city_gas', 'district_heating']:
        # Summer tier change and subsequent unwind. No assumed surprise revision.
        history = moves[k].loc['2018':'2026-11']
        pred[k] = pd.Series(SAMPLE.month, index=SAMPLE).map(history.groupby(history.index.month).median())
        assert pred[k].iloc[-1] == 0
    # Seasonality and one FX coefficient on top of core's previous 12m trend.
    idx = pd.period_range('2012-01', '2026-12', freq='M')
    trend = ((1 + realized[CORE].shift().loc[idx] / 100)**(1/12) - 1) * 100
    design = pd.get_dummies(idx.month, dtype=float)
    design.index = idx
    design['fx'] = fx.change
    response = moves.loc[idx, CORE] - trend
    observed = response.notna()
    assert observed.sum() == 179 and not observed.iloc[-1]
    beta = np.linalg.lstsq(design[observed], response[observed], rcond=None)[0]
    pred[CORE] = trend + design @ beta
    assert pred.notna().all().all()
    amount = pred.mul(shares.loc[SAMPLE, pred.columns])
    np.testing.assert_allclose(shares.loc[SAMPLE, pred.columns].sum(axis=1), 1)
    result = pd.DataFrame(index=SAMPLE)
    for k in ['all', CORE]:
        result[k + '_base_yoy'] = base[k]
        result[k + '_mom'] = pred[CORE] if k == CORE else amount.sum(axis=1)
        result[k + '_estimate_yoy'] = base[k] + (1 + base[k] / 100) * result[k + '_mom']
        result[k + '_actual_yoy'] = realized[k]
        result[k + '_error_pp'] = result[k + '_estimate_yoy'] - realized[k]
        result[k + '_carry_error_pp'] = realized[k].shift() - realized[k]
    for k in pred:
        result[k + '_weight'] = shares[k]
        result[k + '_mom'] = pred[k]
        result[k + '_headline_yoy_pp'] = amount[k] * (1 + base['all'] / 100)
    result['old_basket_reconstruction_gap_pp'] = replication
    result['kamis_move_pct'], result['kamis_items'], result['kamis_weight_per_1000'] = fresh, count, cover
    result['gasoline_mtd_pct'] = (gas['mean'] / gas.prior - 1) * 100
    result['gasoline_projected_pct'] = gas.change
    result['gasoline_last_krw_litre'], result['gasoline_n'] = gas['last'], gas.n
    result['usdkrw_pct'], result['usdkrw_n'] = fx.change, fx.n
    result['core_fx_pp_mom'] = fx.change * beta[-1]
    result['core_trend_pct_mom'] = trend
    result['core_calendar_pp_mom'] = pred[CORE] - trend - result.core_fx_pp_mom
    result['food_intercept'], result['food_slope'] = f0, f1
    result['fuel_intercept'], result['fuel_slope'] = g0, g1
    result['core_fx_slope'] = beta[-1]
    assert pd.isna(result.iloc[-1].all_actual_yoy)
    assert result.all_error_pp.count() == result.ex_food_energy_error_pp.count() == 46
    save(result.rename_axis('month').reset_index(), 'bridge')
    return result


def h10():
    """Consistent noon-to-noon history including the 2 Dec 2026 reaction."""
    rows = re.findall(r'<th [^>]*>\s*(\d+-[A-Z]+-\d{2})\s*</th>\s*<td [^>]*>\s*([0-9.]+)',
                      Path('work/markets/ko.htm').read_text())
    day, value = zip(*rows)
    px = pd.Series(np.asarray(value, float), index=pd.to_datetime(day, format='%d-%b-%y'))
    px = px.sort_index().loc['2000-01-01':'2026-12-11']
    assert px.index.max() == pd.Timestamp('2026-12-11')
    assert px.loc[:'2026-11-30'].equals(price('USDKRW').loc[:'2026-11-30'])
    return px


def reactions():
    events = pd.read_csv('work/research/c03/events.csv', low_memory=False)
    events = events[events.event.eq('KR_CPI') & events.release_local_date.ge('2012-01-01')].copy()
    events = events[['release_local_date', 'release_utc', 'actual', 'consensus', 'surprise', 'timing']]
    events['date'] = pd.to_datetime(events.pop('release_local_date'))
    assert len(events) == 179 and events.date.is_unique
    utc = pd.to_datetime(events.release_utc, utc=True)
    local = utc.dt.tz_convert('Asia/Seoul').dt.tz_localize(None)
    assert (local == events.date + pd.Timedelta(hours=8)).all()
    events['ref'] = events.date.dt.to_period('M') - events.date.dt.day.lt(15).astype(int)
    assert events.ref.tolist() == list(pd.period_range('2012-01', '2026-11', freq='M'))
    frames, splits, closest = [], [], []
    for asset, px in [('USDKRW', h10()), ('KOSPI', kospi())]:
        states_at_close = states(asset, px=px, y2=ktb2(), local=True)
        if asset == 'USDKRW':
            live = price(asset)
            target = states(asset, px=live, y2=ktb2(), local=live.index < '2026-12-01').loc[END]
        else:
            target = states_at_close.loc[END]
        # At 08:00 Seoul prior NY noon and Seoul close have passed. Use
        # previous observed date and the first actual mark on/after release.
        first = px.index.searchsorted(events.date)
        assert first.min() > 0 and first.max() + 5 < len(px)
        x = states_at_close.iloc[first - 1].reset_index(drop=True)
        x = pd.concat([events.reset_index(drop=True), x], axis=1)
        assert (x.date - x.pre).dt.days.between(1, 8).all()
        x.insert(0, 'asset', asset)
        for n in (0, 1, 5):
            x[f'end{n}'] = px.index[first + n]
            x[f'd{n}'] = (px.iloc[first + n].to_numpy() / x.level - 1) * 100
        assert x.net.isna().all() and x[HORIZONS].notna().all().all()
        late = (x.end0 - x.date).dt.days.gt(7)
        x['gap'] = ''
        x.loc[late, 'gap'] = 'first mark >7 days after release'
        x.loc[late, HORIZONS] = np.nan
        for n in (1, 5):
            long = (x[f'end{n}'] - x.end0).dt.days.gt(13)
            x.loc[long, 'gap'] = f'+{n} >13 days from first mark'
            x.loc[long, f'd{n}'] = np.nan
        expected = [179, 179, 179] if asset == 'USDKRW' else [178, 178, 177]
        assert x[HORIZONS].count().tolist() == expected
        frames.append(x)
        setup = target.to_frame().T.assign(asset=asset, date=pd.Timestamp('2026-12-31'), ref='2026-12',
                                            sample='snapshot')
        closest.append(setup)
        for label, group in [('all', x), ('December CPI', x[x.ref.dt.month.eq(12)])]:
            table = split(group, HORIZONS)
            assert table['n'].eq(table.up + table.down + table.flat).all()
            splits.append(table.assign(asset=asset, sample=label))
            close = nearest(group, target, HORIZONS, k=7)
            assert len(close) == 7 and close.distance.is_monotonic_increasing
            closest.append(close.assign(sample=label, rank=np.arange(1, len(close) + 1)))
    out = pd.concat(frames, ignore_index=True)
    save(out, 'events')
    save(pd.concat(splits, ignore_index=True), 'splits')
    cols = ['asset', 'sample', 'rank', 'date', 'ref', 'actual', 'consensus', 'surprise', 'timing',
            'pre', 'level', 'w', 'm', 'zw', 'zm', 'ma50', 'ma200', 'ydate', 'y5', 'y21', 'rv', 'dxy5',
            'distance', 'matched', 'possible', 'blocks', 'end0', 'd0', 'end1', 'd1', 'end5', 'd5']
    near = pd.concat(closest, ignore_index=True)[cols].copy()
    for col in ['date', 'pre', 'ydate', 'end0', 'end1', 'end5']:
        near[col] = pd.to_datetime(near[col])
    for col in ['w', 'm', 'zw', 'zm', 'ma50', 'ma200', 'y5', 'y21', 'rv', 'dxy5']:
        near[col] = pd.to_numeric(near[col])
    save(near, 'nearest')
    return out, near


if __name__ == '__main__':
    from cpi_report import write_report
    results = bridge()
    event_table, neighbors = reactions()
    write_report(results, event_table, neighbors)
    print(results[['all_estimate_yoy', 'ex_food_energy_estimate_yoy']].iloc[-1])
    print(results[['all_error_pp', 'ex_food_energy_error_pp']].abs().mean())
