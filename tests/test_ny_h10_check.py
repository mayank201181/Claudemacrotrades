from datetime import date, timedelta

import pytest

from hybrid import ny_fx
from hybrid.cache import store_series
from scripts import ny17_h10_check


def test_two_year_overlap_excludes_self_and_replays_seeded_ten_distinct_dates(tmp_path, monkeypatch):
    start = date(2024, 12, 5)
    days = [(start + timedelta(days=i)).isoformat() for i in range(15)]
    cutoff = "2026-12-04"
    outside = "2024-12-04"
    for symbol in ("EURUSD", "USDJPY"):
        store_series(tmp_path / "h10_official", symbol, {d: 2.0 for d in [outside, *days]})
    # A EUR/JPY NY close vs the synchronous noon USD-leg cross. The final
    # H.10-filled date must never enter either the gap distribution or the sample.
    ny_fx._write_panel(tmp_path, "EURJPY", {
        d: ny_fx.Bar(None, None, None, 4.004, ny_fx.CROSS) for d in [outside, *days[:-1]]
    } | {days[-1]: ny_fx.Bar(None, None, None, 4, ny_fx.H10)})
    monkeypatch.setattr(ny17_h10_check, "fx_universe", lambda: {"EURJPY", "AUDCHF"})
    result = ny17_h10_check.compare_h10(tmp_path, cutoff)
    assert result == ny17_h10_check.compare_h10(tmp_path, cutoff)
    assert result["start"] == start.isoformat()
    assert result["pooled"]["matched"] == 14
    assert result["pooled"]["median_abs_bp"] == pytest.approx(10)
    assert result["pooled"]["p99_abs_bp"] == pytest.approx(10)
    assert result["per_pair"][0] == {
        "symbol": "AUDCHF", "matched": 0, "median_abs_bp": None, "p99_abs_bp": None
    }
    dates = [r["date"] for r in result["sample"]]
    assert len(set(dates)) == 10
    assert outside not in dates and days[-1] not in dates
    assert all(set(r) == {"date", "symbol", "abs_gap_bp"} for r in result["sample"])
