"""Fixed clocks and generated unit indices only. No provider access."""
import sys
from datetime import UTC, date, datetime

import pytest

from drivers_live import build as dv


def epoch(instant):
    return int(datetime.fromisoformat(instant).timestamp())


def test_advancing_a_day_never_replaces_friday_with_monday_open():
    days = ["2026-12-03", "2026-12-04", "2026-12-07", "2026-12-08"]
    daily = dict(meta={"exchangeTimezoneName": "Europe/London"},
                 timestamp=[epoch(d + "T00:00Z") for d in days],
                 indicators={"quote": [{"open": list(range(1, len(days) + 1))}]})
    hours = dict(timestamp=[epoch("2026-12-04T21:00Z")], indicators={"quote": [{"close": [1]}]})
    friday = date(2026, 12, 4)
    for n in (10, 11, 21):
        clock = datetime(2026, 12, n, 23, tzinfo=UTC)
        assert dv.completed_fx_series(daily, hours, clock)[friday] == 1
        assert friday not in dv.completed_fx_series(daily, {}, clock)


def test_daily_provider_clock_uses_completed_venue_sessions(monkeypatch):
    def latest(sym, zone, previous, day, instant, end=None):
        monkeypatch.setattr(dv, "NOW", datetime.fromisoformat(instant))
        regular = {"end": epoch(end)} if end else {}
        result = dict(meta={"exchangeTimezoneName": zone, "currentTradingPeriod": {"regular": regular}},
                      timestamp=[epoch(d + "T10:00Z") for d in (previous, day)],
                      indicators={"quote": [{"close": [1, 1]}]})
        monkeypatch.setattr(dv, "yahoo_chart", lambda *_: result)
        return str(dv.yahoo(sym).index[-1])

    ny = "America/New_York"
    assert latest("GC=F", ny, "2026-12-10", "2026-12-11", "2026-12-11T10:40Z") == "2026-12-10"
    assert latest("GC=F", ny, "2026-03-06", "2026-03-09", "2026-03-09T21:00Z") == "2026-03-09"
    assert latest("GC=F", ny, "2026-10-30", "2026-11-02", "2026-11-02T21:59Z") == "2026-10-30"
    assert latest("^N225", "Asia/Tokyo", "2026-12-10", "2026-12-11", "2026-12-11T06:30Z") == "2026-12-11"
    assert latest("^GSPC", ny, "2026-12-24", "2026-12-25", "2026-12-25T22:15Z") == "2026-12-24"
    assert latest("^GSPC", ny, "2026-11-25", "2026-11-27", "2026-11-27T18:01Z",
                  "2026-11-27T18:00Z") == "2026-11-27"


def test_stalled_daily_panel_cannot_pass_by_size(monkeypatch):
    monkeypatch.setattr(sys, "argv", ["build"])
    monkeypatch.setattr(dv, "NOW", datetime(2026, 12, 11, 23, tzinfo=UTC))
    targets = [{"key": k, "last_date": "2026-12-04"} for k, _, _ in dv.TARGETS]
    monkeypatch.setattr(dv, "build", lambda _: {"targets": targets})
    with pytest.raises(SystemExit) as exc:
        dv.main()
    assert exc.value.code == 2
    targets[0]["last_date"] = "2026-12-11"
    dv.main()


def test_futures_clock_ignores_whole_day_period_and_fills_null_close(monkeypatch):
    # 16 Dec 2026 01:18Z: Yahoo gave GC=F a 00:00-23:59 regular period, an empty
    # 15 Dec close and a live next-session bar stamped 15 Dec 20:28 New York.
    monkeypatch.setattr(dv, "NOW", datetime.fromisoformat("2026-12-16T01:18Z"))
    daily = dict(meta={"exchangeTimezoneName": "America/New_York", "currentTradingPeriod": {"regular": {
        "end": epoch("2026-12-16T04:59Z")}}},
        timestamp=[epoch("2026-12-14T05:00Z"), epoch("2026-12-15T05:00Z"), epoch("2026-12-16T01:28Z")],
        indicators={"quote": [{"close": [3689.6, None, 3707.0]}]})
    hourly = dict(meta={"symbol": "GC=F", "dataGranularity": "60m"},
                  timestamp=[epoch("2026-12-15T20:00Z"), epoch("2026-12-15T21:00Z"), epoch("2026-12-15T23:00Z")],
                  indicators={"quote": [{"close": [3720.0, 3724.9, 3707.0]}]})
    assert dv.completed_day("GOLD", dv.NOW, daily["meta"]).isoformat() == "2026-12-15"
    s = dv.completed_daily_series(daily, "GOLD", dv.NOW, lambda: hourly)
    assert str(s.index[-1]) == "2026-12-15" and s.iloc[-1] == 3724.9
    # Without an hourly bar at the close the date stays missing; the live bar is never used.
    s = dv.completed_daily_series(daily, "GOLD", dv.NOW, lambda: dict(timestamp=[], indicators={"quote": [{"close": []}]}))
    assert str(s.index[-1]) == "2026-12-14"
