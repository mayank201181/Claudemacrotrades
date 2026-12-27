"""Synthetic cases only. Can run before any market/event join."""
import numpy as np
import pandas as pd
import pytest

from config import DAYS, NY, SEED
from inference import (Family, Set, bh, date_pool, grade, measures, rotate,
                       rotations, summarize, tail, with_news, SIZE, MID)
from intraday import endpoints, half_flags, route, walk_hit
from releases import implied_move, next_meetings, surprise
from tapes import (Tape, clocks, donor_mask, matching, rolling_scale, view, utc_minutes,
                   SPLIT, grid_indices, TIMES)


def fake_tape():
    day = pd.bdate_range("2011-11-04", periods=5)
    t = pd.DataFrame({"zone": NY, "cut": "17:00", "lag": 0, "pub_cut": "17:00",
                      "close": [10., 11., 10., 12., 14.], "open": [10., 10., 11., 11., 13.],
                      "low": [9., 9.8, 9., 10.5, 12.5], "high": [11., 12., 15., 13., 15.],
                      "roll": 0}, index=day)
    b, p = clocks(t)
    one = np.ones(5)
    return Tape("TEST", t, b, p, one.astype(bool), t.close.to_numpy(), one, one, one, one, one)


def small_view():
    return pd.DataFrame({"first": [1., -2., 3., -1.], "base_first": [1., -1., 1., -1.],
                         "after": [-1., -1., 1., 0.], "base_after": [.5, -.5, .5, 0.],
                         "controls": [3, 3, 1, 2], "base_up": [1., 0., 1., 0.],
                         "base_down": [0., 1., 0., 0.], "cost": [.1] * 4, "base_cost": [.2] * 4})


def test_ny17_summer_winter():
    t = fake_tape()
    assert list(pd.to_datetime(t.bell, utc=True, unit="m").hour[:2]) == [21, 22]
    assert (t.bell == t.published).all()
    t.data["lag"] = 1
    _, released = clocks(t.data)
    assert (released > t.bell).all()


def test_current_move_never_enters_own_scale():
    b = np.arange(31) * 1440
    dx = np.ones(31)
    dx[21] = 300
    scale = rolling_scale(dx, b, b, .1)
    assert np.isnan(scale[20]) and np.isclose(scale[21], 1.2533)
    assert np.isclose(scale[22], 1.2533 * 320 / 21)
    assert rolling_scale(dx, b, b, 5.)[21] == 5.
    assert np.isnan(rolling_scale(dx, b + 5, b, .1)[21])
    assert np.isclose(rolling_scale(dx, b + 5, b, .1)[22], 1.2533)


def test_rolls_gaps_and_cross_year_purge():
    t = fake_tape()
    t.linear = t.linear.copy()
    t.linear[2:] += 5
    t.linear -= np.array([0., 0., 5., 5., 5.])
    assert t.after(1)[0][1] == -1.
    t.segment[2:] = 2
    assert np.isnan(t.after(2)[0][0])
    t.published[-1] = SPLIT
    assert np.isnan(t.after(1)[0][3])
    assert np.isnan(t.after(1)[0][-1])


def test_donor_order_size_and_no_future():
    first = np.array([1.1, -1., 1.2, 3., 1.2, 1.4, 1.2, 1.2])
    vol = np.ones(8)
    vol[5] = 3
    ordinary = np.ones(8, bool)
    ordinary[0] = False
    ctrl = matching(first, vol, ordinary, np.zeros(8), offset=2, history=7)
    assert list(ctrl[7]) == [4, 2, -1]
    assert ((ctrl < 0) | (ctrl + 2 <= np.arange(len(ctrl))[:, None])).all()


def test_weekend_and_post_close_news_block_next_active_close():
    t = fake_tape()
    states = pd.DataFrame({"ordinary": True}, index=DAYS)
    stamps = utc_minutes(["2011-11-06 10:00", "2011-11-08 17:00"], NY)
    states.attrs["excluded_utc_minutes"] = tuple(stamps)
    # The Sunday headline affects Monday. Tuesday 17:00 is known only
    # after the start of the new FX session. Wednesday must also be blocked.
    states.loc["2011-11-08", "ordinary"] = False
    assert donor_mask(t, states).tolist() == [True, False, False, False, True]
    assert states.ordinary.sum() == len(DAYS) - 1


def test_day_of_week_penalty_applied_before_recency():
    dx = np.array([.6, .7, .8, .8])
    dow = np.array([1, 2, 3, 1])
    ids = matching(dx, np.ones(4), np.ones(4, bool), dow, offset=2, history=3)
    assert ids[-1].tolist() == [0, 1, -1]


def test_unmatched_outcome_does_not_become_zero():
    ctrl = np.array([[-1, -1], [0, -1], [1, 0]])
    v = view(DAYS[:3], np.ones(3), np.array([np.nan, -1., 1.]), np.ones(3), ctrl)
    assert np.isnan(v.base_after[1]) and v.controls[2] == 1 and v.base_after[2] == -1
    assert np.isnan(measures(v).event[1])


def test_retention_and_news_are_different():
    x = measures(small_view(), "news")
    assert list(x.event) == [1., 0., 0., 0.]
    news = with_news(x, np.array([-1., 1., 1., -1.]))
    assert list(news.event) == [0., 1., 0., 0.]
    s = summarize({k: x[k].to_numpy() for k in x}, np.ones(4, bool), "kept")
    assert s["kept"] == pytest.approx(8 / 7)
    assert s["base_kept"] == pytest.approx(1.375)
    assert s["net_z"] == pytest.approx(-.35)


def test_path_ignores_first_day_and_bounds_order():
    t = fake_tape()
    # Day one low 9.8 misses 9.5, the second session contains it.
    r = route(t, np.array([0]), np.array([9.5]), np.array([.5]), 2)
    assert r["touch_day"][0] == 2 and r["run_low"][0] == 2 and r["run_high"][0] == 5
    assert np.isnan(route(t, np.array([3]), np.array([10.]), np.array([2.]), 2)["touch"][0])
    t.data.iloc[1, t.data.columns.get_loc("roll")] = 1
    assert np.isnan(route(t, np.array([0]), np.array([9.5]), np.array([.5]), 2)["touch"][0])


def test_jump_over_level_is_no_touch():
    t = fake_tape()
    t.data.loc[t.data.index[1], ["open", "high", "low"]] = [8., 8.5, 7.]
    r = route(t, np.array([0]), np.array([9.]), np.array([1.]), 1)
    assert r["touch"][0] == 0


def test_walk_symmetric_and_clock_exact():
    assert walk_hit(1., 1) == pytest.approx(.31731050786)
    assert walk_hit(2., 5) == walk_hit(-2., 5) < walk_hit(2., 10)
    data = pd.DataFrame({"time": np.arange(100, 162), "close": np.arange(62)})
    pre, hour = endpoints(data, np.array([100, 99, 103]), 1)
    assert pre[0] == 0 and hour[0] == 60 and np.isnan(pre[1]) and np.isnan(hour[2])
    m = data.drop(np.arange(20, 40))
    assert np.isnan(endpoints(m, np.array([100]), 1)[1][0])


def test_half_both_signs_and_small_move():
    got = half_flags(np.array([1., -1., -.2, -.25, 1.]), np.array([.5, -.6, 0., 1., -.1]))
    np.testing.assert_allclose(got, [1., 0., np.nan, 1., 1.])


def test_era_rotation_preserves_clock_and_date_coincidence():
    shifts = rotations()
    assert len(shifts) == 2001 and np.array_equal(shifts, rotations())
    dates = np.array([0, SIZE, MID - 1, MID, SIZE - 1, 2 * SIZE - 1])
    x = rotate(dates, shifts)
    np.testing.assert_array_equal(x[0], dates)
    assert (x[:, 1] == x[:, 0] + SIZE).all()
    assert (x[:, 2] < MID).all() and (x[:, 3] >= MID).all() and (x[:, 3] < SIZE).all()
    assert (x[:, -1] == x[:, -2] + SIZE).all()
    assert not np.any(x[1:] == dates)
    for tm in ("08:30", "10:00"):
        idx = grid_indices(pd.DataFrame({"date": DAYS[[1, MID + 42]], "clock": tm}))
        wall = pd.to_datetime(TIMES[idx], unit="m", utc=True).tz_convert(NY).strftime("%H:%M")
        assert (wall == tm).all()


def test_date_cluster():
    x, y = measures(small_view()), measures(small_view())
    y.loc[0, "event"] = 0
    pooled = date_pool([x, y])
    assert pooled.event[0] == .5 and pooled.event.count() == len(x)
    event = pd.DataFrame({"date": [DAYS[1]] * 2, "clock": ["08:30", "10:00"]})
    with pytest.raises(ValueError):
        Set.build(event, rotations())


def test_controls_recomputed_in_rotations_and_thin():
    n = len(DAYS)
    test = pd.DataFrame({"date": DAYS[[0, 1, 2, MID, MID + 1, MID + 2]], "clock": "08:30", "gap": 1.})
    shifts = np.array([[0, 0], [24, 23], [123, 22]])
    s = Set.build(test, shifts)
    x = pd.concat([measures(small_view(), "news")] * (2 * n // 4 + 1), ignore_index=True).iloc[:2*n]
    family = Family(shifts)
    for kind in ("news", "fade", "kept"):
        family.test("USDJPY", "example", 5, kind, x, s)
    family.test("USDJPY", "split", 5, "fade", x, s, flag=s.matrix % 2, comparison=True)
    assert len(family.weak) >= 18
    assert family.rows[0]["n"] == 6
    assert len(family.sensitivity) == 24
    assert tail(np.array([2., 0., -3., np.nan]), False)[0] == .5
    assert tail(np.array([2., 0., -3., np.nan]), True)[0] == .75


def test_cut_and_grades():
    np.testing.assert_allclose(bh([.02, .03, .21, 1.]), [.06, .06, .28, 1.])
    samples = {e: dict(n=20, edge=.1, rate=.6) for e in ("all", "early", "late")}
    assert grade(.1, samples)["grade"] == "A"
    assert grade(.2, samples)["grade"] == "B"
    samples["late"]["rate"] = .4
    assert grade(.2, samples)["grade"] == "D"
    samples["all"]["n"] = 3
    assert grade(.2, samples)["grade"] == "C"


def test_same_month_fed_strip_has_no_future_information():
    meeting = pd.Timestamp("2017-06-14")
    rates = pd.Series(4., index=pd.date_range("2017-05-01", "2017-06-30"))
    rates.loc["2017-06-09":] = 8.
    price = 100 - (14 * 4 + 16 * 4.25) / 30
    assert implied_move(price, meeting, rates, pd.Timestamp("2017-06-08")) == pytest.approx(25.)
    assert np.isnan(implied_move(price, meeting + pd.Timedelta(days=14), rates, pd.Timestamp("2017-06-08")))


def test_future_calendar_revision_is_unknown():
    f = pd.DataFrame({"date": pd.to_datetime(["2020-03-18", "2020-04-29"]),
                      "known": pd.to_datetime(["2019-05-17", "2019-05-17"]),
                      "retired": pd.to_datetime(["2020-03-16", None])})
    result = next_meetings(pd.to_datetime(["2020-03-13", "2020-03-16"]), f)
    assert list(result.meeting.dt.month) == [3, 4]
    assert list(surprise(pd.DataFrame({"actual": [.3, .1], "consensus": [.2, .2]}))) == [.1, -.1]
