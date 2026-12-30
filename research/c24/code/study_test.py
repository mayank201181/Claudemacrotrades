"""Synthetic invariants only. These tests make no network calls."""
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest
from scipy.special import expit
from scipy.sparse import csr_matrix
from scipy.stats import false_discovery_control

from design import (CLASS, COST, FLOOR, HORIZONS, MARKETS, SIGNALS, TIMED, WATCH, tagged)
from features import (build_tape, forward, known_state, neighbours, positioning,
                      states, trailing_scale, week_inside)
from implied import attach, premium
from luck import (BLOCKS, DATES, DRAWS, GLOBAL, N, YEAR, cross, datemean, fdr, grade,
                  hac, matched, prob, rotations)
from model import brier, calendar_weights, fit, walk
from sessions import flag_plans, local_to_utc, stamp_rows


def bars(n=300, first="2012-01-02"):
    d = pd.bdate_range(first, periods=n)
    c = 100 + np.cumsum(np.sin(np.arange(n)))
    return pd.DataFrame(dict(close=c, high=c+.1, low=c-.1, prev_adjust=0., segment=1,
                             fx_ny=0, zone="America/New_York", cut="16:00", roll=0,
                             lag=0, pub_cut="16:00"), index=d)


def test_universe():
    assert len(CLASS) == len(MARKETS) == 56
    assert all(COST[m] > 0 and FLOOR[m] > 0 for m in MARKETS)
    assert all(x in WATCH for x in TIMED)
    assert not (set().union(*(set(v.split()) for v in WATCH.values())) - set(MARKETS))


def test_lag_floor_exact():
    a = pd.Series([2., -1.] * 11 + [500., 0])
    x = trailing_scale(a, 21, .5)
    assert x.iloc[:21].isna().all()
    assert x.iloc[21] == pytest.approx(1.2533 * 32/21)
    assert x.iloc[22] < 2
    assert x.iloc[23] > 20
    assert trailing_scale(pd.Series(np.zeros(23)), 21, 5).iat[-1] == 5


def test_first_and_complete_path():
    hit, first = forward(pd.Series([0., -2., 2.1, 1.9, np.nan, 3]), 3)
    np.testing.assert_equal(hit, [1., np.nan, np.nan, np.nan, np.nan, np.nan])
    assert first[0] == -2.
    assert forward(pd.Series([6., 1.999]), 1)[0][0] == 0.


def test_week_not_filled():
    ix = pd.bdate_range("2016-02-01", periods=15)
    hi = pd.Series(np.repeat([10., 8., 7.], 5), index=ix)
    lo = pd.Series(np.repeat([1., 2., 3.], 5), index=ix)
    tag = week_inside(hi, lo)
    assert np.isnan(tag.iat[4]) and tag.iat[9] == 1. and tag.iat[10] == 0.
    lo.iloc[6] = np.nan
    assert week_inside(hi, lo).iloc[[9,14]].isna().all()


def test_earlier_states_dont_depend_on_later_prices():
    b = bars(900)
    x = states("US10Y", b)
    b.loc[b.index[800]:, ["close", "high", "low"]] += 1e5
    b.loc[b.index[820], "prev_adjust"] = 1500
    pd.testing.assert_frame_equal(x.iloc[:800], states("US10Y", b).iloc[:800])


def test_switch_and_gap():
    b = bars()
    b.loc[b.index[50]:, "close"] += 15
    b.loc[b.index[50], ["prev_adjust", "roll"]] = [15, 1]
    b.loc[b.index[80]:, "segment"] = 2
    x = states("US10Y", b)
    assert x.move.iat[50] == pytest.approx(np.sin(50))
    assert pd.isna(x.move.iat[80])
    a = build_tape("US10Y", "US", b)
    assert pd.isna(a.hit5.iat[78])
    assert np.isfinite(a.hit1.iat[49]) and pd.isna(a.terminal1.iat[49])


def test_no_crossing_split_or_late_label():
    a = build_tape("SPX", "US", bars(80, "2018-10-01"))
    assert a.loc["2018-12-31", ["hit1", "hit3", "hit5"]].isna().all()
    assert np.isfinite(a.loc["2018-12-21", "hit5"])
    late = bars(80, "2026-10-01")
    late["lag"] = 3
    t = build_tape("US10Y", "US", late)
    assert t.loc["2026-12-21":, "hit1"].isna().all()


def test_published_prices_only():
    dates = pd.bdate_range("2021-12-20", periods=6)
    close = dates + pd.Timedelta(hours=16)
    published = close + pd.Timedelta(hours=2)
    t = known_state(pd.DataFrame({"sample": range(6)}, index=dates), published, close)
    assert np.isnan(t["sample"].iat[0])
    assert t["sample"].iat[2] == 1 and (t.state_known.iloc[1:] <= close[1:]).all()


def test_local_daylight_and_publication():
    days = pd.to_datetime(["2026-01-14", "2026-07-14"])
    ny = local_to_utc(days, "17:00", "America/New_York")
    assert list(ny.hour) == [22, 21]
    target = stamp_rows(days, ["16:00", "13:00"], ["America/New_York", "Asia/Singapore"])
    assert list(target.hour) == [21, 5]


def test_announcement_known_three_sessions_and_retirement():
    grid = pd.bdate_range("2026-03-02", periods=14)
    bell = grid + pd.Timedelta(hours=20)
    def case(known, retired=pd.NaT, minute=-1):
        events = pd.DataFrame(dict(day=[grid[7]], utc=[bell[7] + pd.Timedelta(minutes=minute)],
                                   available=[known], retires=[retired]))
        return flag_plans(grid, bell, grid, bell, events, 5, "fed")
    assert list(np.flatnonzero(case(bell[4]))) == [4, 5, 6]
    assert not case(bell[5]).any()
    assert list(np.flatnonzero(case(bell[1], bell[5]))) == [2, 3, 4]
    assert not case(bell[1], minute=0).any()
    assert list(np.flatnonzero(case(bell[1], minute=30))) == [3, 4, 5, 6, 7]


def test_neighbour_freshness():
    t = pd.DataFrame({"cut_utc": pd.to_datetime(["2025-04-01 05:00", "2025-04-02 05:00",
                                                 "2025-04-03 05:00", "2025-04-04 05:00"])})
    source = pd.DataFrame(dict(available=pd.to_datetime(["2025-04-01 20:00", "2025-04-03 20:00"]),
                               actual_z=[-3., .02]), index=pd.to_datetime(["2025-04-01","2025-04-03"]))
    neighbours("KOSPI", t, {"SOX": source})
    np.testing.assert_equal(t.sox_big.to_numpy(), [np.nan, 1., np.nan, 0.])


def test_position_surprise_clock():
    t = pd.DataFrame({"cut_utc": pd.bdate_range("2021-01-01", periods=600) + pd.Timedelta(hours=19)})
    rows = pd.DataFrame(dict(release=pd.date_range("2021-01-01 20:30", periods=110, freq="W-FRI"),
                             net=np.r_[np.arange(109), -100], timing="estimated calendar"))
    positioning(t, rows)
    pos = t.cut_utc.searchsorted(rows.release.iat[-1])
    assert t.cot_low.iat[pos-1] == 0 and t.cot_low.iat[pos] == 1 and t.cot_low.iat[pos+1] == 0
    assert t.cot_observed.iat[pos] == 0


def test_strict_iv_and_bs_conversion():
    dates = pd.to_datetime(["2026-05-18", "2026-05-19", "2026-05-20"])
    a = pd.DataFrame(dict(date=dates, cut_utc=dates + pd.Timedelta(hours=20), scale=80.,
                          planned_1=dates+pd.Timedelta(days=1)))
    for h in HORIZONS:
        a[f"hit{h}"], a[f"exact{h}"], a[f"terminal{h}"], a[f"sq{h}"] = 0., True, -82., 82.**2
    iv = pd.DataFrame(dict(date=dates, stamp=a.cut_utc+pd.Timedelta(minutes=15),
                           iv=[16., 21., 28.], basis="synthetic", tenor=30))
    x = attach(a, "SPX", "VIX", iv)
    assert x.index.tolist() == [1, 2] and x.iv.tolist() == [16., 21.]
    assert x.net1.iloc[0] == pytest.approx(82-2-1.1*premium(16., 1))
    assert premium(100, 1, True) == pytest.approx(100*np.sqrt(2/np.pi/252))
    assert premium(20, 1, False, 405) == premium(20, 1)
    assert premium(20, 1, False, 225) < premium(20, 1)
    iv["tenor"] = 1
    assert attach(a, "SPX", "VIX1D_CASH", iv).empty


def test_weights_matching_and_fdr():
    d = np.r_[0, np.repeat(1, 20)]
    x = np.r_[0, np.repeat(1., 20)]
    assert datemean(d, x) == .5
    assert np.average(x, weights=calendar_weights(d)) == pytest.approx(.5)
    r = matched(np.array([1, 0, 1, 1.]), np.array([1, 1, 1, 2]), np.array([1, 0, 0, 1], bool))
    assert r[0] == .5 and np.isnan(r[1])
    p = np.array([.002, .012, .001, .001, .6, .91])
    np.testing.assert_allclose(fdr(p), false_discovery_control(p))
    assert hac(np.ones(10)) == 0


def test_fft_both_randomisations_against_explicit_roll():
    x = np.arange(5.)
    w = np.array([1, 0, 2, 1, 3])
    np.testing.assert_allclose(cross(w, x), [w @ np.roll(x, -k) for k in range(5)])
    use = np.arange(N) % 7 != 3
    days = np.flatnonzero(use)
    yr = YEAR[days]
    y = np.sin(days/184.) + yr/20
    on = days % 19 == 0
    weights = np.ones((1, on.sum()))
    draws = rotations(days, yr, y, on, weights)
    assert len(GLOBAL) == DRAWS == 2000
    assert prob(draws[0])["global_shift0"] == pytest.approx(y[on].mean() - y.mean())
    annual_values = np.full(N, np.nan)
    global_values = np.full(N, np.nan)
    global_values[days] = y-y.mean()
    annual_values[days] = y - (np.bincount(yr, y)/np.bincount(yr))[yr]
    for j in [0, 12, 234, DRAWS-1]:
        arr = np.zeros(N)
        for grid, offsets in BLOCKS:
            for t, k in zip(grid, offsets[:, j]):
                arr[t] = np.roll(annual_values[t], -k)
        for i, a in enumerate([arr, np.roll(global_values, -GLOBAL[j])]):
            obs = a[days[on]]
            assert draws[0, i, 0, j+1] == pytest.approx(np.nansum(obs))
            assert draws[0, i, 1, j+1] == pytest.approx(np.isfinite(obs).sum())


def test_grade_and_thin():
    r = SimpleNamespace(lift=.08, q=.08, annual_shift0=.04, early_n=11, late_n=10, early_lift=.1,
                        late_lift=.05, matched_n=12, matched_lift=.1, n=21)
    assert grade(r)[0] == "A"
    r.q = .11
    assert grade(r)[0] == "B"
    r.n = 8
    assert grade(r)[0] == "C"
    r.lift = -.01
    assert grade(r)[0] == "D"


def test_logit_intercept():
    x = csr_matrix(np.column_stack([np.ones(200), np.zeros(200)]))
    y = np.arange(200) % 5 == 0
    beta, _ = fit(x, y.astype(float), np.ones(len(y)))
    assert expit(beta[0]) == pytest.approx(.20)
    assert beta[1] == 0


def test_yearly_fit_never_sees_own_test_labels():
    dates = pd.bdate_range("2001-01-02", "2005-12-29")
    frame = pd.DataFrame(dict(market="SPX", date=dates, year=dates.year, short_ratio=0.,
                              slow_ratio=0., abs_z=.1, rv_rank=.5, hit1=(np.arange(len(dates)) % 17 == 0),
                              first1=np.nan, sum1=0., end1=dates + pd.Timedelta(days=1),
                              resolved1=dates + pd.Timedelta(days=5), holiday_flag=False,
                              exact1=True, ny1=True, state_date=dates))
    frame["class"] = "equity"
    for f in SIGNALS:
        frame[tagged(f, 1)] = 0.
    a, names, log, _, _ = walk(frame, 1)
    frame.loc[frame.resolved1 >= "2005-01-01", "hit1"] = True
    b, *_ = walk(frame, 1)
    pd.testing.assert_frame_equal(a[names], b[names])
    assert all(pd.Timestamp(r["last_label_known"]) < pd.Timestamp("2005-01-01") for r in log)
    metrics, bins, *_ = brier(a, names, "all", 1)
    assert len(metrics) == len(names) * 2 and len(bins) == len(metrics)
