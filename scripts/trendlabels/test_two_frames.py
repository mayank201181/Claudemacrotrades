import numpy as np
import pandas as pd
import pytest

from scripts.trendlabels import ta_metrics as m
from scripts.trendlabels.two_frames import _frame, reading, turn_age, two_frames, weeks


def _daily(n=700, seed=3, end="2026-12-16"):
    rng = np.random.default_rng(seed)
    days = pd.bdate_range(end=end, periods=n)
    close = 100 * np.exp(np.cumsum(rng.normal(0, 0.006, n)))
    return pd.DataFrame(dict(high=close * (1 + rng.random(n) * 0.004), low=close * (1 - rng.random(n) * 0.004),
                             close=close), index=days)


@pytest.fixture(autouse=True)
def every_weekday(monkeypatch):
    from scripts import freshness
    monkeypatch.setattr(freshness, "is_session", lambda cal, d: d.weekday() < 5)


def _two(f):
    return two_frames("EURUSD", "g10_fx", f, m.states_for("EURUSD", "g10_fx", f), calendar="FX")


def test_turn_age_counts_from_the_flip():
    assert turn_age([-1, -2, 1, 2, 1]) == (1, 3, True)
    assert turn_age([1, 1]) == (1, 2, False)
    assert turn_age([0, 1]) == (1, 1, False)
    assert turn_age([1, 0]) == (0, None, False)


def test_running_week_becomes_the_completed_week_on_friday():
    f = _daily(end="2026-12-18")
    friday, thursday = _two(f), _two(f.iloc[:-1])
    assert friday["now"]["complete"] and friday["now"]["date"] == friday["done"]["date"] == "2026-12-18"
    assert not thursday["now"]["complete"] and thursday["done"]["date"] == "2026-12-11"
    bars, complete, missing = weeks(f, "FX")
    week, x = bars.iloc[-1:], f.loc["2026-12-14":]
    assert complete and missing == 0
    assert (week.high.iloc[0], week.low.iloc[0], week.close.iloc[0]) == (x.high.max(), x.low.min(), x.close.iloc[-1])


def test_running_week_matches_an_independent_resample():
    for seed in range(6):
        f = _daily(seed=seed)
        f = f.loc[f.index[f.index.weekday == 0][0]:]  # start on a Monday: a cut first week is skipped by design
        w = f.resample("W-SUN").agg(dict(high="max", low="min", close="last"))
        expected = _frame(m.states_for("EURUSD", "g10_fx", w))
        got = _two(f)["now"]
        assert {k: got[k] for k in expected} == expected


def test_nothing_later_changes_an_earlier_reading():
    f = _daily()
    cut = f.iloc[:-7]
    changed = f.copy()
    changed.iloc[-7:] *= 1.2
    assert _two(cut) == _two(changed.iloc[:-7])


def test_a_missing_session_is_counted_and_never_drops_the_week():
    f = _daily()
    gap = f.drop([f.index[-2], pd.Timestamp("2026-12-11"), pd.Timestamp("2026-11-02")])
    got = _two(gap)
    assert got["missing"] == 2 and got["done"]["date"] == "2026-12-10"
    assert len(weeks(gap, "FX")[0]) == len(weeks(f, "FX")[0])


@pytest.mark.parametrize("d,n,turned,w,mo,want", [
    (1, 1, True, 1, -1, "with"), (-1, 3, True, 1, 1, "against"), (-1, 4, True, 1, 1, "pullback"),
    (-1, 9, True, 1, -1, "both"), (1, 9, True, 1, 1, "agree"), (1, 9, True, 1, -1, "lagging"),
    (1, 2, False, 1, 1, "agree"), (0, None, False, 1, 1, None)])
def test_reading(d, n, turned, w, mo, want):
    assert reading(dict(mom=d, mom_n=n, mom_turned=turned), dict(trend=w, mom=mo)) == want
