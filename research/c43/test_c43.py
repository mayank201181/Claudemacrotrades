"""Deterministic toy tapes and invariant checks. No network or local prices needed."""

import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

from events import attach
from exhibits import relative_path, state_object
from features import base_features, cells, era_ok, previous, trailing
from indices import clean, monthly_contract, two_legs
from inference import Clock, assign_grade, bh, chance, date_mean, neighbors, rotate
from markets import CLASSES, daily, standardize


def sample(n=150):
    d = pd.bdate_range("2016-01-01", periods=n, name="date")
    x = pd.DataFrame({"close": 100 * np.exp(np.cumsum(np.cos(np.arange(n) / 3) * 0.01))}, index=d)
    x["open"] = x.close.shift() * 1.002
    v = pd.Series(15.0 + np.arange(n) * 0.1, index=d)
    b = pd.DataFrame(0.0, index=d, columns=CLASSES)
    return x, v, b


def test_normal_is_ex_ante_and_floor_is_reported():
    v = pd.Series([0.0] + [2.0, -2.0] * 10 + [2.0, 12.0])
    z, _, normal = standardize(v, 0.05)
    assert z.iloc[:21].isna().all()
    assert np.isclose(normal.iloc[-1], 2 * 1.2533)
    v.iloc[-1] = 24
    assert np.isclose(standardize(v, 0.05)[0].iloc[-1], 2 * z.iloc[-1])
    _, clipped, scale = standardize(v * 0, 0.05)
    assert clipped.iloc[-1] and scale.iloc[-1] == 0.05


def test_gap_multiplication_and_forward_horizon():
    x, v, b = sample()
    v.iloc[88:95] = np.nan
    f = base_features(x, v, b)
    expected = 100 * np.log(x.close.iloc[101] / x.close.iloc[80])
    np.testing.assert_allclose(f.loc[f.index[1] :, "gap"] + f.day.iloc[1:], f.r.iloc[1:], atol=1e-10)
    assert f.ret21.iloc[80] == pytest.approx(expected)
    assert f.fv.iloc[80] == pytest.approx(np.sqrt(12 * np.sum(f.r.iloc[81:102] ** 2)))
    assert f.premium.iloc[80] == pytest.approx(v.iloc[80] - f.fv.iloc[80])
    assert f.fv.iloc[-21:].isna().all()
    assert np.isnan(f.div5.iloc[85])
    assert np.isnan(f.iv_change.iloc[95])
    assert f.next_open.iloc[80] == pytest.approx(100 * np.log(x.close.iloc[101] / x.open.iloc[81]))


def test_forward_iv_never_changes_signal():
    x, v, b = sample()
    before = base_features(x, v, b)
    v.iloc[51:] += 100
    x.iloc[51:, x.columns.get_loc("close")] *= 1.25
    after = base_features(x, v, b)
    for col in ("p1", "co_up", "z", "normal", "rv", "quiet", "five_z", "carry", "v_z"):
        pd.testing.assert_series_equal(before[col].iloc[:51], after[col].iloc[:51])
    assert before.fv.iloc[50] != after.fv.iloc[50]


def test_same_day_new_york_blocked_and_no_bridge_on_missing_quote():
    d = pd.to_datetime(["2021-07-02", "2021-07-06", "2021-07-07"])
    src = pd.DataFrame({"v": [11.0, np.nan, 33.0]}, index=d)
    dates = pd.to_datetime(["2021-07-02", "2021-07-06", "2021-07-07", "2021-07-14"])
    p = previous(src, dates).v
    np.testing.assert_allclose(p, [np.nan, 11.0, np.nan, np.nan], equal_nan=True)
    assert previous(src, dates, forward=True).v.iloc[0] == 11


def test_fx_requires_two_fresh_terminal_hours_and_adjacent_sessions():
    d = pd.bdate_range("2020-07-06", periods=9)
    x = pd.DataFrame(
        dict(source="a", close=np.arange(9.0) + 80, stale=0, clock="NY17", fresh_clock="NY17"), index=d
    )
    x.loc[d[3], "stale"] = 1
    x.loc[d[1], "fresh_clock"] = "NY16_last"
    t = daily(
        "USDKRW",
        x.drop(index=d[6]),
        SimpleNamespace(FX=["USDKRW"], RATES=[], FUTURES=[], MANAGED=["USDKRW"]),
    )
    assert list(t.r.dropna().index) == [d[5], d[8]]
    assert t.floor.iloc[0] == 0.05


def test_yield_units_and_negative_front():
    ins = SimpleNamespace(FX=[], RATES=["J"], FUTURES=["W"], MANAGED=[])
    x = pd.DataFrame(
        dict(close=[10.0, 12.0], source="A", front=[-10.0, 1.0]),
        index=pd.bdate_range("2021-01-04", periods=2),
    )
    assert daily("J", x, ins).r.iloc[1] == 2
    assert daily("W", x, ins).r.iloc[1] == 20


def test_ranks_exclude_current_and_cover_prior_calendar():
    d = pd.bdate_range("2017-01-02", periods=300)
    v = pd.Series(5.0, index=d)
    v.iloc[-1] = 12
    r, median = trailing(v, 1, True)
    assert r.iloc[200:].dropna().iloc[0] == 0.5
    assert np.isnan(r.iloc[240]) and r.iloc[-1] == 1.0 and median.iloc[-1] == 5.0
    assert trailing(v, 3).isna().all()
    assert list(cells(pd.Series([0.1, 0.11, 0.9]), pd.Series([0.0, 0.1, -0.3]))) == [
        "low_below",
        "middle_above",
        "high_below",
    ]


def test_purge_split():
    dates = pd.to_datetime(["2018-11-30", "2018-12-15", "2019-01-02", "2019-02-03"])
    end = pd.Series(pd.to_datetime(["2018-12-31", "2019-01-01", "2019-01-30", None]), index=dates)
    assert list(era_ok(dates, end)) == [True, False, True, False]


def test_publication_and_withdrawal_dates():
    d = pd.bdate_range("2024-01-01", periods=18)
    v = {"jp": pd.Series(10.0, index=d)}
    c = pd.DataFrame(
        [
            dict(index="jp", state="policy", known=d[1], event_date=d[7], retired=d[4]),
            dict(index="jp", state="policy", known=d[5], event_date=d[7], retired=pd.NaT),
            dict(index="jp", state="policy", known=d[8], event_date=d[12], retired=d[9]),
            dict(index="jp", state="policy", known=d[13], event_date=d[16], retired=pd.NaT),
        ]
    )
    plan = attach(c, v)
    assert plan.signal.iloc[0] == d[2]
    assert plan.signal.iloc[1:3].isna().all()
    assert plan.signal.iloc[-1] == d[14]


def test_contract_scaling_expiry_and_near_roll():
    data = (
        b"Trade Date,Futures,Settle\n03/23/2007,J (Apr 07),140\n"
        b"03/26/2007,J (Apr 07),15\n04/18/2007,J (Apr 07),17\n"
    )
    t = monthly_contract(data, pd.Timestamp("2007-04-18"))
    assert list(t.value) == [14.0, 15.0]
    with pytest.raises(ValueError):
        monthly_contract(data, pd.Timestamp("2007-05-16"))
    d = pd.DataFrame([[1, 2, 6], [3, 4, 8]], columns=pd.date_range("2016-01-01", periods=3))
    r = two_legs(d, np.array([0, 1]), "VX")
    assert list(r.m2 - r.m1) == [1, 4]


def test_path_signs_censoring_and_contribution_identity():
    x = pd.DataFrame(
        dict(
            spread=np.r_[6.0, 8.0, 3.0, np.repeat(-1.0, 19)],
            us=np.arange(22) * 0.1 + 20,
            z=1.0,
            relative_rank=1.0,
            target=0.0,
            us_date=pd.bdate_range("2021-04-01", periods=22),
        ),
        index=pd.bdate_range("2021-04-02", periods=22),
    )
    x["iv"] = x.spread + x.us
    a = relative_path(x, 0, 1)
    assert a["half_time"] == 2 and a["full_time"] == 3 and a["half_adverse"] == 2.0
    assert a["closure21"] == pytest.approx(a["local21"] + a["us21"])
    x.iloc[4, x.columns.get_loc("spread")] = np.nan
    assert not relative_path(x, 0, 1)["gradeable"]


def test_shift_and_cluster_exact_small_calculation():
    d, v = date_mean(np.array([1, 1, 2]), np.array([0.0, 10.0, 1.0]))
    assert list(d) == [1, 2] and np.mean(v) == 3.0
    grid = np.array([[0, 1, 2, 3], [1, 0, 3, 2]], dtype="i4")
    t = np.array([0, 2])
    ptr, owner = np.array([0, 2, 3]), np.array([0, 1, 1])
    tape = np.array([[3.0, 4.0, 1.0, 3.0], [1.0, 2.0, 7.0, 9.0]])
    sums, ns = rotate(grid, 2, t, ptr, owner, np.zeros(3), tape, np.zeros((2, 2)), False)
    np.testing.assert_allclose(sums, [[2.0, 3.0], [7.0, 9.0]])
    assert (ns == 1).all()
    pair, _ = rotate(grid, 2, t, ptr, owner, np.array([3.5, 1.5, 8.0]), tape, np.full((2, 2), 0.5), True)
    np.testing.assert_allclose(pair, [[0.5, -0.5], [0.5, -0.5]])
    assert chance(1.0, 5, 1, np.array([0.0, 2.0]), np.array([2, 5]))["p"] == pytest.approx(2 / 3)


def test_clock_shares_permutation_without_leaking_across_eras():
    d = pd.bdate_range("2018-12-17", periods=30)
    a = Clock({"a": pd.DataFrame(index=d), "b": pd.DataFrame(index=d[::2])}, draws=12)
    for grid in a.rotations:
        assert np.all(grid[:, : a.cut] < a.cut)
        assert np.all(grid[:, a.cut :] >= a.cut)
        for row in grid:
            assert sorted(row) == list(range(len(d)))


def test_control_outcomes_already_mature():
    obs = np.arange(12)
    x = np.zeros((12, 6))
    x[:, 0] = obs
    a = neighbors(x, np.array([8, 10]), obs, obs + 4, obs, obs * 1.0, np.zeros(12), False)
    assert np.isnan(a[0]).all()
    assert np.all(a[1] == 3.0)  # The latest five admissible controls are rows 1..5.


def test_multiplicity_grading_and_incomplete_state():
    np.testing.assert_allclose(bh([0.01, 0.08, 0.04, 1]), [0.04, 0.08 * 4 / 3, 0.08, 1])
    a = dict(
        n=24,
        pre_n=10,
        post_n=14,
        pre_effect=3.0,
        post_effect=2.0,
        effect=2.4,
        matched_n=16,
        matched_effect=2.0,
        q=0.04,
        sign=1,
        without_best=1.0,
        nonoverlap=1.0,
        field="premium",
    )
    assert assign_grade(a)["grade"] == "A"
    assert assign_grade(dict(a, q=0.15))["grade"] == "B"
    assert assign_grade(dict(a, post_effect=-1.0))["grade"] == "D"
    assert assign_grade(dict(a, q=0.5, matched_n=3))["grade"] == "C"
    x, v, b = sample()
    f = base_features(x, v, b)
    assert not state_object("dummy", f, None, f.index[-1])["state"]
    assert not state_object("dummy", f, None, f.index[-1] + pd.Timedelta(days=1))["state"]


def test_ambiguous_or_nonpositive_index_rejected():
    with pytest.raises(ValueError):
        clean(pd.Series([1, 2], index=["2001-01-01", "2001-01-01"]))
    with pytest.raises(ValueError):
        clean(pd.Series([0], index=["2001-01-01"]))


def test_cfe_old_empty_tail_and_ambiguous_qvix():
    from indices import unique_prints

    data = b"Trade Date,Futures,Settle\n03/23/2007,J (Apr 07),148,\n"
    assert monthly_contract(data, pd.Timestamp("2007-04-18")).value.iloc[0] == 14.8
    with pytest.raises(ValueError):
        monthly_contract(data.rstrip() + b"column", pd.Timestamp("2007-04-18"))
    q = pd.Series([12.0, 14.0, 15.0], index=pd.to_datetime(["2010-01-01", "2010-01-02", "2010-01-02"]))
    assert list(unique_prints(q)) == [12.0]
