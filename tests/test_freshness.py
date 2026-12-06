"""Previous-close freshness checks use only dates and never assume a carried rate is current."""

import json
from datetime import UTC, date, datetime
from unittest.mock import patch

import pytest

from drivers_live.build import completed_fx_series
from scripts import freshness as f


def test_stale_and_local_holiday_fixture(tmp_path):
    # On the Friday morning after US Thanksgiving, a Wednesday Fed fixing is
    # current. A Wednesday TARGET close is already one session old.
    (tmp_path / "hybrid.json").write_text(
        json.dumps(
            {
                "universe": [
                    {"symbol": "EURUSD", "last_date": "2026-11-25", "fixing": "12:00 America/New_York"},
                    {"symbol": "EU2Y", "last_date": "2026-11-25"},
                    {"symbol": "UK10Y", "last_date": None},
                ]
            }
        )
    )
    report = f.build("hybrid", tmp_path, date(2026, 11, 27))
    rows = {r["id"]: r for r in report["series"]}
    assert (rows["EURUSD"]["expected"], rows["EURUSD"]["status"]) == ("2026-11-25", "fresh")
    assert (rows["EU2Y"]["expected"], rows["EU2Y"]["status"], rows["EU2Y"]["lag_sessions"]) == (
        "2026-11-26",
        "stale",
        1,
    )
    assert rows["UK10Y"]["status"] == "unavailable"
    report["series"][0]["values"] = [1, 2, 3]
    with pytest.raises(ValueError):
        f.validate_report(report)


def test_weekend_roll_unavailable_and_retained_dates():
    sunday = date(2026, 12, 6)
    assert f.prior_close(sunday, "CAD", "daily") == date(2026, 12, 4)
    assert f.row(sunday, "FX", "2026-12-05", "FX")["status"] == "off_calendar"
    assert f.row(sunday, "COP5YIBR", "2026-12-03", "COP")["lag_sessions"] == 1
    # MNB open Saturday is a genuine local session when looking back on Sunday.
    assert f.is_session("HUF", date(2026, 8, 8))
    assert f.row(sunday, "raw", "2026-12-07", "FX")["status"] == "future"


def test_morning_uses_singapore_service_date(tmp_path):
    (tmp_path / "hybrid.json").write_text(
        json.dumps({"universe": [{"symbol": "EURUSD", "last_date": "2026-12-03"}]})
    )
    dest = tmp_path / "freshness.json"
    args = [
        "freshness",
        "--branch",
        "hybrid",
        "--root",
        str(tmp_path),
        "--out",
        str(dest),
        "--as-of",
        "2026-12-04T23:00:00+00:00",
    ]
    with patch("sys.argv", args):
        f.main()
    report = json.loads(dest.read_bytes())
    assert report["as_of"] == "2026-12-05"
    assert report["series"][0]["expected"] == "2026-12-04"
    assert report["series"][0]["lag_sessions"] == 1


def test_drivers_counts_only_completed_currency_sessions():
    def epochs(times):
        return [int(datetime.fromisoformat(t).replace(tzinfo=UTC).timestamp()) for t in times]

    daily = dict(
        meta={"exchangeTimezoneName": "Europe/London"},
        timestamp=epochs(["2026-12-02", "2026-12-03", "2026-12-04", "2026-12-05"]),
        indicators={"quote": [{"open": [1, 2, 3, 4]}]},
    )
    hr = dict(
        timestamp=epochs(["2026-12-03T21:00", "2026-12-04T21:00", "2026-12-05T21:00"]),
        indicators={"quote": [{"close": [10, 11, 12]}]},
    )
    s = completed_fx_series(daily, hr, datetime(2026, 12, 6, 2, tzinfo=UTC))
    assert s.index.tolist() == [date(2026, 12, 3), date(2026, 12, 4)]
    assert s.iloc[-1] == 11
    # At 16:30 NY on Friday the last bar is still forming.
    s = completed_fx_series(daily, hr, datetime(2026, 12, 4, 21, 30, tzinfo=UTC))
    assert s.index[-1] == date(2026, 12, 3)


def test_bridge_labels_follow_public_provider_status():
    for status, expected in (
        ("not_enabled", "noon_bridge_not_enabled"),
        ("no_quote", "missing_noon_observation"),
        ("source_error", "noon_source_unavailable"),
    ):
        reason = f.spot_reason({"bridge_status": status}, "EURUSD")
        assert reason == expected
        assert f.row(date(2026, 12, 6), "EURUSD", "2026-11-27", "XFED", reason=reason)["reason"] == expected
    assert f.spot_reason({"last_date": "2026-12-04", "bridge_dates": ["2026-12-04"]}, "EURUSD") == "bridge-dukascopy"


def test_dtcc_iv_is_trade_driven_while_tape_and_cboe_remain_daily(tmp_path):
    day = date(2026, 12, 6)
    old = "2025-04-10"
    symbols = ["EURUSD", "SPX"]
    index = {
        "as_of": "2026-12-04",
        "universe": [dict(symbol=s, last_date=old, range_first=None, range_last=None, ohlc_rows=0) for s in symbols],
        "cboe": [],
        "dtcc": {"last_report": "2026-12-03"},
    }
    sources = {"EURUSD": "DTCC CFTC FX cumulative", "SPX": "Cboe VIX"}
    (tmp_path / "vol.json").write_text(json.dumps(index))
    (tmp_path / "assets").mkdir()
    for symbol in symbols:
        info = dict(history_start=old, date=old, history_end=old, provider=sources[symbol])
        tenors = {"21": {"iv_info": info}}
        if symbol == "EURUSD":
            tenors["10"] = {"iv_info": dict(info, history_start=None, date=None, history_end=None)}
        (tmp_path / f"assets/{symbol}.json").write_text(json.dumps(dict(as_of=index["as_of"], symbol=symbol, tenors=tenors)))
    report = f.build("vol", tmp_path, day)
    rows = {r["id"]: r for r in report["series"]}
    dtcc = rows["EURUSD/IV/21"]
    assert (dtcc["cadence"], dtcc["status"], dtcc["last"]) == ("trade-driven", "last_print", old)
    assert dtcc["expected"] is None and dtcc["lag_sessions"] is None
    assert rows["EURUSD/IV/10"]["status"] == "unavailable"
    for key in ("EURUSD", "SPX/IV/21", "DTCC/reports"):
        assert (rows[key]["cadence"], rows[key]["status"]) == ("daily", "stale")
    dtcc["expected"] = "2026-12-04"
    with pytest.raises(ValueError):
        f.validate_report(report)
