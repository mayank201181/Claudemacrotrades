"""Check the monthly leg arithmetic without any staged observations."""

from datetime import date
from decimal import Decimal as D

from audit_release import spread_history
from curve_vintages import sign
from spread_history import gap, monthly, subtract


def test_round_each_leg_before_subtraction():
    a, b = date(1988, 6, 1), date(1988, 6, 2)
    left = {a: D("1.00"), b: D("1.01")}
    right = {a: D("0.50"), b: D("0.48")}
    assert monthly(left)[a] == D("1.01")
    assert subtract(monthly(left), monthly(right))[a] == D("0.52")
    assert monthly(subtract(left, right))[a] == D("0.52")
    right[b] = D("0.49")
    assert subtract(monthly(left), monthly(right))[a] == D("0.51")
    assert monthly(subtract(left, right))[a] == D("0.51")
    left[b] = D("1.02")
    assert subtract(monthly(left), monthly(right))[a] == D("0.51")
    assert monthly(subtract(left, right))[a] == D("0.52")


def test_common_days_only_for_daily_spreads():
    a, b, c = date(1991, 3, 1), date(1991, 3, 4), date(1991, 4, 1)
    left = {a: D("1.05"), b: D("1.03"), c: D("1.02")}
    right = {b: D("1.05")}
    assert monthly(subtract(left, right)) == {a: D("-.02")}
    assert subtract(monthly(left), monthly(right)) == {a: D("-.01")}


def test_one_bp_on_a_sum_is_one_third_of_a_bp_on_the_smoothed_series():
    seq = [D(v) / 100 for v in [10, 20, 8, 4, 12, 9, 4]]
    assert gap(seq) == 1 and sign(seq, 1) == 1 and sign(seq, -1) == -1
    seq[-1] -= D(".01")
    assert gap(seq) == 0 and sign(seq, 1) == sign(seq, -1) == 0


def test_published_spread_checks():
    spread_history()
