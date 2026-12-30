"""Synthetic-only checks of joint-input timing, attribution and partitions."""
from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

if __package__:
    from . import joint_inputs as inputs
else:
    import joint_inputs as inputs


def sample(start, end, driver="SPX"):
    index = pd.bdate_range(start, end)
    k = np.arange(len(index))
    x = pd.Series(1 + .12*np.sin(k/19) + .03*np.cos(k/7), index=index, name="DXY")
    y = .31*np.cos(k/13) + .12*np.sin(k/17)
    if driver in inputs.RATES:
        y = np.round(y, 4)
    else:
        y = 1 + y
    # Deliberately different holiday calendars.
    return x, pd.Series(y, index=index, name=driver).iloc[k % 29 != 0]


@pytest.mark.parametrize("driver,tenor", [("SPX", 21), ("US2Y", 63)])
def test_asof_calibration_and_signed_counts(driver, tenor):
    a, b = sample("1983-01-01", "1989-12-31", driver)
    date = pd.Timestamp("1988-11-30")
    prior = date - pd.offsets.MonthEnd(1)
    rate = driver in inputs.RATES
    result = inputs.monthly(a, b, tenor, date + 20*inputs.DAY)
    selected = result[result.date == date].set_index("series")
    assert len(selected) == 24
    base, x, y = inputs.c08.windows(a.loc[:date], b.loc[:date], tenor, rate_b=rate)
    release = base.expiry + (14*inputs.DAY if rate else pd.Timedelta(0))
    assert selected.available.eq(max(date + inputs.DAY, release.iat[-1])).all()
    # An as-of replay fits only the previous month's available data. It uses
    # A's own sessions for A's target, even when B has fewer observations.
    targets = inputs.c08.native_target(a.loc[:prior], tenor)
    calibration = y[release.le(prior).to_numpy()]
    for sa, target in zip((1, -1), targets, strict=True):
        _, strike = inputs.evolving._calibrate(calibration, np.ones(len(calibration), bool), rate, target)
        for sb in (1, -1):
            for n in inputs.LOOKBACKS:
                first = sa*x[-n:] >= 5
                second = sb*y[-n:] >= strike / (100 if rate else 1)
                joint = np.mean(first & second)
                independent = np.mean(first) * np.mean(second)
                for measure, expected in zip("JIX", [joint, independent, joint - independent], strict=True):
                    key = inputs.series_id(a.name, b.name, tenor, sa, sb, n, measure)
                    assert abs(selected.at[key, "value"] - expected) < 1e-14


def test_future_and_reserved_history_cannot_move_prior_values():
    for driver, floor in (("SPX", "1970-01-01"), ("US10Y", "1976-01-01")):
        a, b = sample("1967-01-01", "1981-04-30", driver)
        cutoff = pd.Timestamp("1980-04-20")
        full = inputs.monthly(a, b, 21)
        earlier = inputs.monthly(a.loc[floor:cutoff], b.loc[floor:cutoff], 21, cutoff)
        assert not earlier.empty
        assert earlier.date.min() >= pd.Timestamp(floor) + pd.Timedelta(days=365)
        pd.testing.assert_frame_equal(full.loc[full.available <= cutoff], earlier, check_exact=True)


def test_missing_windows_and_stale_endpoints_do_not_carry():
    a, b = sample("2001-01-01", "2007-12-31")
    b = b.drop(b.loc["2004-02-01":"2004-02-19"].index).loc[:"2007-12-17"]
    out = inputs.monthly(a, b, 21)
    assert not out.date.between("2004-02-01", "2004-12-31").any()
    assert not out.date.between("2004-02-01", "2006-12-31")[out.series.str.contains("n756")].any()
    assert out.date.max() == pd.Timestamp("2007-11-30")
    assert set(out.series.str[-1]) == set("JIX")


def test_release_order_across_clock_change():
    days = pd.bdate_range("1989-12-26", "1990-01-31")
    clock = inputs.publication(days, True)
    assert clock.is_monotonic_increasing
    assert clock[0] == days[0] + 14*inputs.DAY
    assert clock[days.get_loc("1990-01-02")] == pd.Timestamp("1989-12-29") + 14*inputs.DAY
    assert clock[-1] == days[-1] + inputs.DAY


def test_no_short_calibration_or_invalid_prices():
    a, b = sample("2001-01-01", "2001-12-31")
    assert inputs.monthly(a, b, 21).empty
    b.iloc[1] = 0
    with pytest.raises(ValueError, match="Invalid market history"):
        inputs.monthly(a, b, 21)


def test_grid_counts_and_unique_names():
    ids = {inputs.series_id(a, b, t, sa, sb, n, metric)
           for a, b in inputs.PAIRS for t in inputs.c08.TENORS
           for sa, sb in inputs.c08.SIDES for n in inputs.LOOKBACKS for metric in "JIX"}
    assert len(ids) == 672
    assert all(" " not in key and "|" not in key for key in ids)
