import numpy as np, pandas as pd
import pytest
from miltonberg import engine
from miltonberg.components import breadth_components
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


def _breadth(adv):
    adv = np.asarray(adv, dtype=float)
    return pd.DataFrame({'adv': adv, 'dec': 100 - adv, 'upv': 12., 'dnv': 1.})


@pytest.mark.parametrize('gap', [1, 1700])
def test_breadth_restarts_after_missing_sessions(gap):
    past = _breadth([20] * 12)
    missing = past.reindex(range(12, 12 + gap))
    fresh = _breadth([99] * 12)
    full = pd.concat([past, missing, fresh], ignore_index=True)
    out = breadth_components(full).tail(len(fresh)).reset_index(drop=True)
    pd.testing.assert_frame_equal(out, breadth_components(fresh))
    assert not out.NYSE_ZweigThrust.any()
    # Five- and ten-session windows require every observation. One-day signals do not.
    for name, required in [('NYSE_NetUpVol5_Above_35', 5), ('NYSE_Thrust5_Above_2', 5),
                           ('NYSE_Two10to1_in10', 10), ('NYSE_TRIN10_Above_1.5', 10),
                           ('NYSE_10to1_UpVolDay', 1)]:
        assert out[name].idxmax() == required - 1 and out[name].iloc[required - 1]


def test_zweig_can_fire_on_tenth_fresh_observation():
    b = _breadth([99] * 12 + [np.nan, 20] + [99] * 9)
    thrust = breadth_components(b).NYSE_ZweigThrust
    assert not thrust.iloc[:-1].any() and thrust.iloc[-1]


@pytest.mark.parametrize('stamp,final', [
    ('12:59 PM EST 12/24/26', False),
    ('01:00 PM EST 12/24/26', True),
    ('04:15 PM EST 12/25/26', False),  # no session
    ('03:59 PM EST 12/23/26', False),
    ('04:00 PM EST 12/23/26', True),
    ('03:59 PM EDT 06/03/26', False),
    ('04:00 PM EDT 06/03/26', True),
    ('unknown', False),
])
def test_diary_uses_nyse_close(monkeypatch, stamp, final):
    from miltonberg import build, data
    hist = _breadth([50]).assign(unchv=1.)
    hist.index = pd.to_datetime(['2020-02-28'])
    rec = hist.iloc[0].to_dict()
    monkeypatch.setattr(data, 'yahoo', lambda _: pd.DataFrame({'high': [2], 'low': [1]}, index=hist.index))
    monkeypatch.setattr(data, 'unicorn', lambda: hist)
    monkeypatch.setattr(data, 'live_breadth', lambda: hist.iloc[:0].copy())
    monkeypatch.setattr(data, 'wsj_diary', lambda: (rec, stamp))
    _, _, breadth, live = build.load()
    assert len(live) == int(final)
    assert len(breadth) == len(hist) + int(final)
    if final:
        assert live.index[0].strftime('%m/%d/%y') == stamp.split()[-1]
