"""Synthetic market clock, bar and switch tests. No live prices required."""
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from markets_cash import publication_lag
from markets_fx import asof_ny, minute_sessions, session_dates
from markets_io import NY, session_frame
from markets_rolls import FUTURES, planned_rolls
from markets_verify import instant, ordering
import markets_futures as legs


def test_oanda_starts_are_prior_ny_date_even_on_dst_weekends():
    times = pd.to_datetime(['2024-03-03 22:00', '2024-03-10 21:00',
                            '2024-10-27 21:00', '2024-11-03 22:00'], utc=True)
    assert session_dates(times).equals(pd.to_datetime([
        '2024-03-04', '2024-03-11', '2024-10-28', '2024-11-04']))
    with pytest.raises(ValueError):
        session_dates(times+pd.Timedelta(hours=1))


def test_minutes_need_a_real_terminal_hour_and_more_than_one_print():
    t = pd.to_datetime(['2003-01-05 17:00', '2003-01-06 16:59', '2003-01-07 16:30',
                        '2003-01-08 12:00', '2003-01-08 15:59'])
    a = np.array([[1, 3, 1, 2], [2, 6, 2, 4], [4, 4, 4, 4], [5, 7, 2, 2], [4, 5, 1, 5]])
    x = minute_sessions(t, a)
    assert x.index.equals(pd.to_datetime(['2003-01-06']))
    assert x.iloc[0].tolist() == [1, 6, 1, 4]


def test_early_last_print_never_rolls_to_next_session_or_fills_a_closure():
    ts = pd.to_datetime(['2024-03-18 08:00', '2024-03-18 16:00', '2024-03-18 17:00',
                         '2024-03-20 00:00', '2024-03-20 23:00', '2024-03-22 10:00',
                         '2024-12-25 16:00']).tz_localize(NY).tz_convert('UTC')
    x = asof_ny(pd.DataFrame({'close': [1, 2, 3, 4, 5, 6, 7]}, index=ts))
    assert x.index.equals(pd.to_datetime(['2024-03-18', '2024-03-20', '2024-03-22']))
    assert x.close.tolist() == [2, 4, 6]
    assert x.age_hours.tolist() == [0, 16, 6]
    assert x.high.isna().all()


def test_no_fake_candles_from_flat_or_invalid_bounds():
    x = pd.DataFrame({'open': [3, 5, 5], 'high': [4, 5, 6], 'low': [1, 5, 3], 'close': [3, 5, 7]},
                     index=pd.bdate_range('2024-01-08', periods=3))
    valid = session_frame(x)
    assert valid.high.notna().tolist() == [True, False, False]
    assert valid.close.tolist() == [3, 5, 7]
    with pytest.raises(ValueError):
        session_frame(pd.concat([x, x]))


def test_release_clock_weekends_and_weekly_australia():
    assert publication_lag(pd.to_datetime(['2026-12-11']), 'UK').tolist() == [4]
    assert publication_lag(pd.to_datetime(['2026-12-16', '2026-12-17']), 'AU').tolist() == [2, 12]
    jan = instant(pd.Timestamp('2026-01-15'), '17:00', NY)
    jul = instant(pd.Timestamp('2026-07-15'), '17:00', NY)
    assert (jan.hour, jul.hour) == (22, 21)


def test_snapshot_excludes_post_cut_publication():
    t = pd.to_datetime(['2026-12-23', '2026-12-24'])
    x = pd.DataFrame(dict(zone=NY, cut='15:30', pub_cut='18:00', lag=0, age_hours=0), index=t)
    row = ordering(SimpleNamespace(market='US2Y', cut='15:30', zone=NY), x)
    assert row['last_observation_by_snapshot'] == t[0].date()


def test_projection_is_calendar_only_and_extends_through_the_forecast():
    for m in FUTURES:
        dates = planned_rolls(m)
        assert dates.is_monotonic_increasing and dates.is_unique
        assert dates[-1].year == 2027
    assert pd.Timestamp('2026-12-22') in planned_rolls('WTI')
    assert pd.Timestamp('2026-12-30') in planned_rolls('NATGAS')
    assert pd.Timestamp('2026-12-31') in planned_rolls('TTF')
    assert pd.Timestamp('2026-11-30') in planned_rolls('GOLD')
    assert pd.Timestamp('2026-12-30') not in planned_rolls('GOLD')
    assert len(planned_rolls('SPX')) == 0


def test_dated_settlement_and_unlinked_switch_are_different(monkeypatch):
    ledger = []
    monkeypatch.setattr(legs, 'ROLLS', ledger)
    dates = pd.to_datetime(['2024-01-22', '2024-01-23', '2024-02-20', '2024-02-21',
                            '2024-03-20', '2024-03-21'])
    x = pd.DataFrame({'close': [-2, 2, 3, 9, 10, 12]}, index=dates)
    curve = pd.DataFrame({'f1': [-2], 'f2': [1]}, index=dates[:1])
    out = legs.links('WTI', x.copy(), (dates[-1], dates[-2], 9), curve=curve)
    assert out.prev_adjust.tolist() == [0, 3, 0, 6, 0, -1]
    assert out['break'].tolist() == [False, False, False, True, False, False]
    assert [row['method'] for row in ledger] == ['EIA F1/F2', 'omitted bridge', 'Yahoo dated pair']
    assert out.close.equals(x.close)


@pytest.mark.parametrize('shift, expected', [(1, 'previous'), (0, 'same'), (-1, 'next')])
def test_yahoo_label_diagnostic_detects_alignment(monkeypatch, shift, expected):
    import markets_fx as fx

    dates = pd.bdate_range('2023-03-01', periods=44)
    benchmark = pd.DataFrame({'source': 'reference', 'close': np.arange(len(dates))+100.}, index=dates)
    body = {'meta': {'instrumentType': 'CURRENCY', 'dataGranularity': '1d',
                     'exchangeTimezoneName': 'Europe/London'},
            'timestamp': [d.tz_localize('Europe/London').timestamp() for d in dates],
            'indicators': {'quote': [{'close': benchmark.close.shift(shift).tolist()}]}}
    monkeypatch.setattr(fx, 'fetch', SimpleNamespace(yahoo=lambda _: body))
    monkeypatch.setattr(fx, 'CLOCK', [])
    fx.clock_audit('EURUSD', benchmark)
    assert fx.CLOCK[0]['closest'] == expected
    assert fx.CLOCK[0][expected+'_bp'] == 0


def test_publication_must_follow_the_close_and_lag_must_be_whole_days():
    from markets_verify import validate_clocks

    dates = pd.to_datetime(['2026-03-06', '2026-03-09'])
    d = pd.DataFrame(dict(zone=NY, cut='15:30', pub_cut='10:00', lag=[3, 1], segment=1), index=dates)
    validate_clocks(d)
    with pytest.raises(ValueError):
        validate_clocks(d.assign(lag=0))
    with pytest.raises(ValueError):
        validate_clocks(d.assign(lag=.5))
