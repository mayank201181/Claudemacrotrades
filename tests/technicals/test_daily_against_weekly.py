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
    pd.testing.assert_frame_equal(c.with_running_week(day, before), full, check_freq=False)
    assert c.with_running_week(day, full) is full


def test_a_missing_session_or_week_gives_nothing():
    day, before = bars(), weeks(bars(), "2026-12-11")
    gap = day.drop(pd.Timestamp("2026-12-16"))
    gap.attrs.update(day.attrs)
    assert c.with_running_week(gap, before) is None
    assert c.with_running_week(day, weeks(day, "2026-12-04")) is None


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
