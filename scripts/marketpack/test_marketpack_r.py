"""Offline tests for market pack section R (R99 rates board): python3 -I test_marketpack_r.py"""
import datetime as dt
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import marketpack as m  # noqa: E402


def series(vals, start=dt.date(2026, 1, 1)):
    out, d = {}, start
    for v in vals:
        while d.weekday() >= 5:
            d += dt.timedelta(days=1)
        out[d.isoformat()] = (v, "test")
        d += dt.timedelta(days=1)
    return out


def test_stats_basic():
    vals = [4.00 + 0.01 * (i % 3) for i in range(130)] + [4.10]
    s = m._r_stats(series(vals))
    assert abs(s["d1"] - 10.0) < 1e-6, s["d1"]
    assert s["turn"] == "above prior 5d high"
    assert s["ma100"] is not None and s["pct"] == 100
    assert s["mad"] is not None and s["mad"] > 0


def test_stats_short_history():
    s = m._r_stats(series([3.0, 3.02, 3.01]))
    assert s["ma20"] is None and s["mad"] is None and s["pct"] is None and s["turn"] == "n/a"


def test_overdue_counts_weekdays():
    assert m._r_overdue("not a date") == 99
    assert m._r_overdue((m.NOW.date() + dt.timedelta(days=3)).isoformat()) == 0


def test_te_session_closed():
    utc = dt.timezone.utc
    # 06:38 SGT Fri 18 Dec = 11:38 NZDT: the NZ session of 18 Dec is still open, the UK session of 17 Dec is closed
    now = dt.datetime(2026, 12, 17, 22, 38, tzinfo=utc)
    assert not m._r_session_closed("NZ", "2026-12-18", now)
    assert m._r_session_closed("NZ", "2026-12-17", now)
    assert m._r_session_closed("UK", "2026-12-17", now)
    assert not m._r_session_closed("UK", "2026-12-18", now)


def test_lag_table():
    assert m.R_LAG["BoE"] == 2 and m.R_LAG.get("Bundesbank", 1) == 1


if __name__ == "__main__":
    n = 0
    for k, f in list(globals().items()):
        if k.startswith("test_"):
            f(); n += 1
    print(f"section R tests: {n} passed")
