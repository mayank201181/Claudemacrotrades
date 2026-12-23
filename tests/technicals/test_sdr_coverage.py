from datetime import date, time
from types import SimpleNamespace

import pytest

from technicals import sdr_calendars
from technicals.sdr_calendars import add_business_days, business_dates, full_local_dates, is_business_day
from technicals.sdr_coverage import dated_reports, measure, report_paths


def test_full_local_days_and_spot_lag_follow_the_rate_market():
    first, last = date(2024, 11, 2), date(2026, 12, 4)
    # The last report ends at 19:00 in New York and 18:00 in Mexico City, after the close.
    assert full_local_dates("USD", first, last) == full_local_dates("MXN", first, last) == (first, last)
    assert full_local_dates("JPY", first, last) == (date(2024, 11, 3), last)
    # London is on GMT at both UTC archive boundaries in this test.
    assert full_local_dates("GBP", first, last) == (first, last)
    assert add_business_days("USD", date(2026, 11, 24), 2) == date(2026, 11, 27)
    assert is_business_day("HUF", date(2026, 8, 8))  # MNB's working Saturday
    assert not is_business_day("HUF", date(2026, 8, 21))
    assert add_business_days("MYR", date(2026, 5, 29), 1) == date(2026, 6, 3)


def test_a_local_day_waits_for_the_report_that_holds_its_close(monkeypatch):
    monkeypatch.setattr(sdr_calendars, "CLOSE", time(19))
    reports = date(2024, 12, 3), date(2026, 12, 4)
    assert full_local_dates("USD", *reports)[1] == date(2026, 12, 4)
    assert full_local_dates("MXN", *reports)[1] == date(2026, 12, 3)
    assert full_local_dates("KRW", *reports)[1] == full_local_dates("EUR", *reports)[1] == date(2026, 12, 4)


def test_coverage_includes_zeros_and_the_eighty_percent_boundary():
    sessions = business_dates("EUR", date(2025, 12, 5), date(2026, 12, 4))
    assert len(sessions) == 255
    spec = {"EXAMPLE": SimpleNamespace(currency="EUR", settlement="EUR", name="Example")}
    bars = {d.isoformat(): {"print_count": 3, "settlement_native": 1, "settlement_usd": 1, "settlement_undeclared": 1} for d in sessions[:204]}
    bars[sessions[-1].isoformat()] = {"print_count": 1, "settlement_native": 0, "settlement_usd": 0, "settlement_undeclared": 1}
    def row():
        return measure(spec, {"EXAMPLE": bars}, date(2024, 11, 2), date(2026, 12, 4))[0]
    r = row()
    assert (r["depth_pass"], r["zero_print_days"], r["one_or_two_print_days"]) == ("yes", 50, 1)
    assert (r["total_window_prints"], r["settlement_undeclared"]) == (613, 205)
    assert r["first_three_print_day"] == sessions[0].isoformat()
    del bars[sessions[0].isoformat()]
    assert row()["depth_pass"] == "no"
    bars.clear()
    assert row()["median_prints_per_business_day"] == 0


def test_missing_reporting_days_fail_closed(tmp_path):
    (tmp_path / "2026-12-04.zip").touch()
    with pytest.raises(FileNotFoundError, match="2026-12-03"):
        report_paths(tmp_path, date(2026, 12, 3), date(2026, 12, 4))
    with pytest.raises(ValueError, match="received 2026-12-03"):
        list(dated_reports([tmp_path / "2026-12-04.zip"], [{"date": "2026-12-03"}]))
