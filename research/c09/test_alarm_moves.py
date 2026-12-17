"""Verify first-fire arithmetic separately from the original vectorised calculations."""

from datetime import date, timedelta
from fractions import Fraction
from math import isclose, log, sqrt

from alarm_moves import change, rate, trace, weighted, yield_legs


def test_weighted_cut_points_and_flat_windows():
    values = [(-3, Fraction(1, 5)), (-2, Fraction(1, 20)), (0, Fraction(1, 2)), (6, Fraction(1, 4))]
    check = weighted(values[::-1], -1)
    assert (check["p25"], check["median"], check["p75"]) == (-1, 0, 3)
    assert check["positive_share"] == check["directional_share"] == 0.25
    assert weighted([(1, 1), (2, 0)], 1)["n"] == 1


def test_rates_use_common_dates_and_exact_basis_points():
    tapes = yield_legs({1: rate("3.15"), 2: rate("3.24"), 3: rate("3.25")}, {1: rate("3.10"), 3: rate("3.20")})
    assert tapes["US10Y-US2Y"] == {1: -5, 3: -5}
    assert change(list(tapes["US2Y"].values()), "bp") == 10
    assert change(list(tapes["US10Y-US2Y"].values()), "bp") == 0


def test_rv_window_has_63_log_returns_with_sample_correction():
    # One jump in the opening window and none in the closing window.
    series = [1] + [2] * 84
    assert isclose(change(series, "vol_points"), -100 * sqrt(252 / 63) * log(2))
    assert change(series, "pct") == 100


def test_control_comparison_requires_every_intermediate_session():
    days = [date(2011, 3, 1) + timedelta(days=i) for i in range(22)]
    base = dict.fromkeys(days, 1.0)
    full = base.copy()
    full[days[-1]] = 2
    gap = full.copy()
    del gap[days[10]]
    windows = [
        dict(
            leg="DXY",
            sessions="21",
            release="2011-02-28",
            first=str(days[0]),
            end=str(days[-1]),
            from_date=str(days[0]),
            phase="IP-",
            role="control",
            fresh="0",
        )
    ]
    cases, evidence, signs = trace(windows, days, base, {"full": full, "gap": gap})
    assert cases == []
    assert signs[0]["comparisons"] == 1 and signs[0]["agree"] == 0 and signs[0]["move_sign"] == 0
    assert sorted(r["covered"] for r in evidence) == [0, 1]
