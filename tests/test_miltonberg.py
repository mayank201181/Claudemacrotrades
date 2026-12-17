import numpy as np, pandas as pd
from miltonberg import engine
from miltonberg.labels import label


def test_sell_rule_and_override():
    idx = pd.bdate_range('2020-01-01', periods=8)
    close = pd.Series([100, 110, 105, 101, 100, 104, 99, 98.0], idx)  # 101.2 = 8% under 110
    r, pos, trades, open_trade = engine.simulate(close, [0])
    assert trades[0][1] == 3 and open_trade is None            # first close 8%+ below the high since entry
    r, pos, trades, open_trade = engine.simulate(close, [0, 3])
    assert pos[3] and open_trade is not None and not trades    # a model firing that day keeps the position, high resets


def test_outcomes_use_exit_rule():
    close = pd.Series([100, 120, 112, 100, 130.0])
    oc = engine.outcomes(close, [0])
    assert oc[0][1] == 3 and abs(oc[0][0]) < 1e-12


def test_select_needs_every_past_trade_good():
    ev = pd.DataFrame({'cid': [1, 1, 1, 2, 2, 2], 'day': [1, 2, 3, 1, 2, 3], 'R': [.2, .1, .3, .2, .01, .3],
                       'exit': [5, 5, 5, 5, 5, 5], 'done': [True] * 6})
    assert list(engine.select(ev, 10).index) == [1]
    assert engine.select(ev, 5).empty                           # outcomes closing on or after the cutoff are unknown


def test_labels():
    assert label('SP500_10DayROC_350DayMin') == 'S&P 500 10-day decline greatest in 350 days'
    assert label('NDX100_DECLINE_19_HeldLow_5_5DaysAgo').startswith('5 days ago, NASDAQ 100 fell 19%+')


def test_open_trade_reports_trailing_high_after_override():
    close = pd.Series([100.0, 110.0, 101.0, 98.0], index=pd.bdate_range('2020-01-01', periods=4))
    r, pos, trades, open_trade = engine.simulate(close, [0, 2])
    assert open_trade is not None and open_trade[3] == 101.0   # override reset the high to 101, stop 92.92 not 101.2


def test_intraday_bar_dropped_until_close():
    from zoneinfo import ZoneInfo
    import datetime as dt
    from miltonberg import data
    df = pd.DataFrame({'close': [1.0, 2.0]}, index=pd.to_datetime(['2026-12-16', '2026-12-17']))
    ny = ZoneInfo('America/New_York')
    assert len(data.completed(df, dt.datetime(2026, 12, 17, 11, 0, tzinfo=ny))) == 1
    assert len(data.completed(df, dt.datetime(2026, 12, 17, 16, 30, tzinfo=ny))) == 2
