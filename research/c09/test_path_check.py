"""Check the read-only comparison against synthetic paths and the signed release."""

from datetime import date

from audit_release import market_paths
from path_check import add, marks, quartiles


def test_path_requires_every_fixed_date_and_never_uses_a_later_observation():
    days = [date(2010, 1, k) for k in range(4, 8)]
    series = dict(zip(days, (100, 100, 103, 98), strict=True))
    up = marks(days, series, 1)
    down = marks(days, series, -1)
    assert up.first == days[2] and up.sessions == 2 and down.first == days[3]
    assert up.change == down.change == up.worst
    assert up.best == -down.worst and up.worst == -down.best
    assert marks(days[:2], series, 1).first is None
    del series[days[2]]
    series[date(2010, 1, 8)] = 103
    assert marks(days, series, 1) is None


def test_original_cut_and_timing_interpolation():
    series = {}
    add(series, "DXY", "2026-12-15", "1")
    add(series, "DXY", "2026-12-16", "2")
    assert series == {date(2026, 12, 15): 1}
    assert quartiles([2, 3, 4, 9]) == (2.75, 3.5, 5.25)


def test_public_path_comparison():
    market_paths()
