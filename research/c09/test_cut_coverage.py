"""The cut can lack a monthly growth sign even when weekly reports are current."""
from datetime import date

from audit_release import cut_availability
from cut_coverage import claims_floor, explain, month, qualify


def test_three_weeks_without_month_end_coverage_are_insufficient():
    k = month(date(2025, 9, 1))
    dates = [(date(2025, 9, d), date(2025, 9, d+5)) for d in (6, 13, 20)]
    assert qualify(dates, k, True) is None
    final = (date(2025, 9, 27), date(2025, 10, 2))
    assert qualify(dates[:1]+[final], k, True) is None
    assert qualify(dates[:2]+[final], k, True) == final[1]


def test_year_ago_gap_then_seven_fresh_windows():
    assert claims_floor(month(date(2025, 10, 1)), 7, 30) == (date(2027, 5, 1), date(2027, 12, 31))
    assert not explain({"status": "inactive"})


def test_unknown_readings_agree_with_clock_sources():
    cut_availability()
