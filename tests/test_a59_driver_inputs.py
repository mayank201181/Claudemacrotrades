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
