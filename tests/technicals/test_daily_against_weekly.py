import numpy as np
import pandas as pd

from technicals import comparisons as c, indicators
from technicals.data import weekly_bars


def bars(n=900, seed=1, end="2026-12-18"):
    rng = np.random.default_rng(seed)
    days = pd.bdate_range(end=end, periods=n)
    close = 100 * np.exp(np.cumsum(rng.normal(0, .006, n)))
    out = pd.DataFrame(dict(open=close, high=close * 1.004, low=close * .996, close=close), index=days)
    out.attrs.update(asset="EURUSD", asset_class="FX G10")
    return out


def weeks(day, last):
    out = weekly_bars(day, last)
    out.attrs.update(day.attrs)
    return out


def cut(day, last):
    out = day.loc[:last]
    out.attrs.update(day.attrs)
    return out


def test_running_week_ends_as_the_completed_week():
    day = bars()
    full = weeks(day, "2026-12-18")
    before = weeks(day, "2026-12-11")
    bars_, complete, missing = c.with_running_week(day, before)
    pd.testing.assert_frame_equal(bars_, full, check_freq=False)
    assert complete and missing == 0 and c.with_running_week(day, full)[0] is full
    _, thursday, _ = c.with_running_week(cut(day, "2026-12-17"), before)
    assert not thursday


def test_a_missing_session_is_counted_and_keeps_its_week():
    day = bars()
    gap = day.drop([pd.Timestamp("2026-12-09"), pd.Timestamp("2026-12-16")])
    gap.attrs.update(day.attrs)
    before = weeks(gap, "2026-12-11")
    assert before.index[-1] == pd.Timestamp("2026-12-04")
    out, complete, missing = c.with_running_week(gap, before)
    assert list(out.index[-3:].strftime("%m-%d")) == ["12-04", "12-11", "12-18"] and complete and missing == 2


def test_last_completed_week_is_the_published_one():
    day, before = bars(), weeks(bars(), "2026-12-11")
    _, tapes = indicators.evaluate(before, "W")
    states = [tapes[s["id"]].state.iloc[-1] for s in indicators.CATALOG]
    up, down = states.count(1), states.count(-1)
    assert c.running_vote(cut(day, "2026-12-16"), before)["done"] == round(100 * (up - down) / (up + down), 1)


def test_running_vote_ignores_later_days():
    day, before = bars(), weeks(bars(), "2026-12-11")
    later = day.copy()
    later.loc["2026-12-17":] *= 1.3
    later.attrs.update(day.attrs)
    now = c.running_vote(cut(day, "2026-12-16"), before)
    assert now == c.running_vote(cut(later, "2026-12-16"), before)
    assert now["through"] == "2026-12-16" and not now["complete"]


def test_side_and_age_match_the_published_strength_bar_by_bar():
    day = bars(400)
    _, tapes = indicators.evaluate(day, "D")
    side, age = c.vote_side(tapes)
    signs = [int(np.sign(sum(tapes[s["id"]].state.fillna(0).iloc[-k] for s in indicators.CATALOG))) for k in range(1, 61)]
    assert side == signs[0]
    assert age == next((k for k, v in enumerate(signs) if v != side), None)


def test_christmas_and_new_year_are_not_missing_sessions():
    day = bars(end="2026-12-31")
    shut = day.drop(pd.Timestamp("2026-12-25"))
    shut.attrs.update(day.attrs)
    out, complete, missing = c.with_running_week(shut, weeks(day, "2026-12-18"))
    assert missing == 0 and complete and out.index[-1] == pd.Timestamp("2027-01-01")
    assert c.with_running_week(cut(shut, "2026-12-30"), weeks(day, "2026-12-18"))[1:] == (False, 0)
