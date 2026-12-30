"""Portable checks on the weekly claims clocks. No validation market inputs."""

from datetime import date
from fractions import Fraction

from audit_release import claim_inputs
from claims_audit import aggregate, month, turn, week


def test_release_week_and_coverage_floor():
    stamp = date(2025, 1, 8)  # Wednesday
    assert week("ICSA", stamp) == date(2025, 1, 4)
    assert week("CCSA", stamp) == date(2024, 12, 28)
    sep = month(date(2025, 9, 1))
    w = {date(2025, 9, d): 2 for d in (6, 13, 20)}
    assert aggregate(w) == {}
    w[date(2025, 9, 27)] = 5
    assert aggregate(w) == {sep: Fraction(11, 4)}
    assert not aggregate({t: x for t, x in w.items() if t.day > 13})


def test_low_in_growth_is_negative_oriented_and_needs_the_comparison_base():
    m = {i: Fraction(12) for i in range(19)}
    assert turn(m, 18) == 0
    m.update({14: Fraction(11), 15: Fraction(10), 16: Fraction(11)})
    assert turn(m, 18) == -1
    m[4] = Fraction(8)
    assert turn(m, 18) != -1
    del m[4]
    assert turn(m, 18) is None


def test_claim_dates_support_the_disclosures():
    claim_inputs()
