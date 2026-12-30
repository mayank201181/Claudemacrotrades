"""Synthetic source and clock tests. No market observations needed."""
import numpy as np
import pandas as pd
import pytest

import rates
import rates_inventory


def test_regular_and_short_cboe_bars_keep_clock_and_units():
    idx = pd.DatetimeIndex(['2020-01-03 13:20', '2020-04-06 12:20', '2020-07-02 14:30',
                            '2020-07-06 12:20'], tz='UTC')
    quote = {'open': [1.05] * 4, 'high': [1.1] * 3 + [1.05],
             'low': [1.02] * 3 + [1.05], 'close': [1.04] * 3 + [1.05]}
    doc = {'meta': dict(symbol='^TNX', exchangeName='CGI', dataGranularity='1d', instrumentType='INDEX'),
           'timestamp': idx.asi8 // 10**9, 'indicators': {'quote': [quote]}}
    y = rates.cash(doc, '^TNX')
    assert y.close.tolist() == [104] * 3
    assert y.open.tolist() == [105] * 3
    assert y.short.tolist() == [False, False, True]
    doc['timestamp'] = (idx.asi8 // 10**9) + 3600
    with pytest.raises(ValueError, match='regular/short'):
        rates.cash(doc, '^TNX')


def test_verify_move_requires_both_minimum_overlap_and_tolerance():
    dates = pd.bdate_range('2000-01-03', periods=101)
    ref = pd.Series(np.arange(1., 102.), index=dates)
    vendor = ref.iloc[:100].copy() + .11
    vendor.iloc[:10] += 1
    assert rates.move_check(vendor, ref)['passed']
    vendor.iloc[10] += .001
    assert not rates.move_check(vendor, ref)['passed']
    assert not rates.move_check(ref.iloc[:99], ref)['passed']
    assert not rates.move_check(ref.shift(1), ref)['passed']


def test_zero_and_negative_cash_yields_are_real_observations():
    x = pd.Series([-.06, 0, .11, np.nan], index=pd.bdate_range('2019-04-02', periods=4))
    assert rates.bp(x).close.tolist() == [-6, 0, 11]
    rows = []
    with pytest.raises(ValueError, match='yield identity'):
        rates.yield_check('index', 'curve', x, x + .1, 1, .05, rows)
    assert rows[0]['n'] == 3 and not rows[0]['passed']


def test_jgb_winter_and_summer_do_not_cross_contracts_or_use_23_marker():
    # The first bar starts on the preceding UK calendar day in winter.
    wall = pd.DatetimeIndex(['2022-01-04 23:00', '2022-01-04 23:45', '2022-01-05 05:00',
                             '2022-07-04 00:45', '2022-07-04 06:00',
                             '2022-07-05 00:45', '2022-07-05 06:00',
                             '2022-07-06 00:45', '2022-07-06 06:00'])
    hours = pd.DataFrame({'PRICE': np.arange(1., 10.),
                          'PRICE_CONTRACT': [3, 3, 3, 9, 9, 9, 12, 12, 12]}, index=wall)
    dates = pd.to_datetime(['2022-01-05', '2022-07-04', '2022-07-05'])
    d = rates.jgb_bars(hours, dates)
    assert d.open.tolist() == [2, 4] and d.close.tolist() == [3, 5]
    assert d.roll.tolist() == [0, 1]
    assert d.index.equals(dates[:2])


@pytest.mark.parametrize('minutes', [5, 60])
def test_tu_exact_endpoints_ignore_gaps_after_open_and_roll_window(minutes):
    winter = pd.date_range('2020-01-03 08:00', '2020-01-03 14:59', tz=rates.NY, freq=f'{minutes}min')
    summer = pd.date_range('2020-06-01 08:00', '2020-06-01 14:59', tz=rates.NY, freq=f'{minutes}min')
    x = pd.DataFrame(dict(open=100., high=102., low=99., close=101., volume=10.),
                     index=winter.union(summer).tz_convert('UTC'))
    x.loc[x.index[1], 'high'] = 103.
    d = rates.tu_window(x, minutes)
    assert d.high.tolist() == [103., 102.]
    assert rates.switch_window(d.index, 'US2_F').tolist() == [0, 1]
    d = rates.tu_window(x.drop(x.index[[1, -1]]), minutes)
    assert d.open.tolist() == [100] and d.close.tolist() == [101]
    assert d.high.isna().all() and d.low.isna().all()
    assert rates.tu_window(x.drop(x.index[[0, -1]]), minutes).empty


def test_bund_switch_windows_and_london_new_york_dst_divergence():
    days = pd.to_datetime(['2020-02-24', '2020-02-25', '2020-03-10', '2020-03-11'])
    assert rates.switch_window(days, 'BUND_F').tolist() == [0, 1, 1, 0]
    # Between the US and UK DST switches, 08 London = 08 UTC, 09 NY = 13 UTC.
    idx = pd.date_range('2020-03-17 08:00', periods=15, freq='h', tz='UTC')
    hours = pd.DataFrame({'open': range(15), 'close': range(1, 16)}, index=idx)
    assert rates.cut(hours, 'open', rates.LONDON, 8).item() == 0
    assert rates.cut(hours, 'open', rates.NY, 9).item() == 5
    assert rates.cut(hours, 'close', rates.BERLIN, 22).item() == 13


def test_investing_uses_us_date_convention_keeps_negatives_rejects_bad_ohlc_and_holidays():
    raw = (b'Date,Price,Open,High,Low,Change %\n'
           b'02/05/2020,1,1,2,1,0%\n02/04/2020,-0.5,0,0.2,-0.6,0%\n'
           b'02/03/2020,1,1,1,1,0%\n01/31/2020,0,1,3,1,0%\n')
    bars = rates_inventory.investing(raw, pd.bdate_range('2020-01-31', '2020-02-04'))
    assert bars.index.tolist() == [pd.Timestamp('2020-02-04')]
    assert bars.values.tolist() == [[0., 20., -60., -50.]]
    with pytest.raises(ValueError, match="Ambiguous yield date"):
        rates_inventory.investing(raw + b"02/04/2020,1,1,2,1,0%\n", bars.index)

    uk = b'Date,Price,Open,High,Low,Change %\n"Feb 04, 2020",-0.5,0,0.2,-0.6,0%\n'
    assert rates_inventory.investing(uk, bars.index, '%b %d, %Y').equals(bars)


def test_inventory_needs_500_matching_official_dates_and_six_bp_limit():
    ref = pd.Series(0., index=pd.bdate_range('2001-01-01', periods=500))
    assert rates_inventory.identity('A', 'B', ref + 6, ref)['passed']
    assert not rates_inventory.identity('A', 'B', ref + 6.01, ref)['passed']
    rejected = rates_inventory.identity('A', 'B', ref.iloc[:-1], ref)
    assert rejected['n'] == 499 and not rejected['passed']


def test_pit_only_uses_observed_0820():
    t = pd.date_range('2018-02-01 08:20', '2018-02-01 14:55', freq='5min',tz=rates.NY)
    x = pd.DataFrame(dict(open=100.,high=101.,low=99.,close=100.5,volume=1.),index=t)
    assert rates.tu_window(x, 5).empty
    d = rates.tu_window(x, 5, 20)
    assert d.shape == (1,4) and d.high.item() == 101 and d.close.item()==100.5
    assert rates.tu_window(x.iloc[1:], 5, 20).empty


def test_intraday_chain_quarantines_switch_jumps_and_missing_intervals():
    dates = pd.to_datetime(['2020-03-04','2020-03-17'])
    idx = pd.date_range('2020-03-04 00:00', '2020-03-17 23:00', freq='h', tz='UTC')
    px = np.arange(len(idx)) + 40.
    d = pd.DataFrame({'open':px, 'close':px*.999},index=idx)
    z = rates.intraday_chain(d,dates,rates.LONDON,8,rates.NY,9)
    assert np.allclose(z, -1e4*np.log(.999)*np.array([6,5]))
    # Re-price an entire incoming contract. This must not affect the chain.
    d.loc['2020-03-04 10:00':] *= 3
    assert np.allclose(z, rates.intraday_chain(d,dates,rates.LONDON,8,rates.NY,9))
    d = d.drop(pd.Timestamp('2020-03-04 14:00Z'))
    actual = rates.intraday_chain(d,dates,rates.NY,9,rates.BERLIN,22)
    assert np.isnan(actual[0]) and np.isclose(actual[1],-1e4*np.log(.999)*8)


def test_session_gap_prevents_false_holiday_carry():
    idx = pd.date_range('2024-04-01', periods=6)
    x = pd.DataFrame(dict(open=[10.,11.,12.], close=[10.,11.,12.]),index=idx[[1,3,4]])
    out = rates.keep_sessions(x,idx[[0,1,2,4,5]])
    assert out.index.equals(idx[1:5])
    assert out.loc[idx[2]].isna().all() and out.loc[idx[3],'open']==11
