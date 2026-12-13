"""Offline tests for funding_lines() (R82 part C): stale or missing inputs never produce a bare "calm".
Run: python3 -I scripts/marketpack/test_funding_lines.py"""
import datetime as dt
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import marketpack as m  # noqa: E402

TODAY = m.NOW.date()
LEVEL = {"SOFR": 4.15, "SOFR99": 4.23, "IORB": 4.15, "RRPONTSYD": 0.4, "RPONTTLD": 0.0, "WRESBAL": 2.99e6,
         "BAMLC0A0CM": 0.97, "BAMLEMCBPIOAS": 1.94, "BAMLH0A0HYM2": 3.76, "DCPF3M": 4.36, "DTB3": 4.25}


def series(sid, lag_days):
    end = TODAY - dt.timedelta(days=lag_days)
    return [((end - dt.timedelta(days=k)).isoformat(), LEVEL[sid]) for k in range(59, -1, -1)]


def yahoo_ok(sym, rng="1mo", **_):
    t0 = dt.datetime.combine(TODAY - dt.timedelta(days=1), dt.time(21), dt.timezone.utc).timestamp()
    return {}, [(t0 - 86400 * k, 1, 1, 1, 100.0, 0) for k in range(20, -1, -1)]


def boom(*_a, **_k):
    raise RuntimeError("down")


def state_of(lines):
    return lines[1].split("state ", 1)[1]


def run(fred, yahoo):
    m.fred_series, m.yahoo_chart = fred, yahoo
    return m.funding_lines()


fresh = run(lambda sid, start: series(sid, 1), yahoo_ok)
assert state_of(fresh).startswith("calm (flags"), state_of(fresh)
stale = run(lambda sid, start: series(sid, 33), yahoo_ok)
assert state_of(stale).startswith("n/a (only 2 of 9"), state_of(stale)
assert "stale by 33 d" in stale[1]
out = run(boom, boom)
assert state_of(out).startswith("n/a (no check could run)"), state_of(out)
part = run(lambda sid, start: [] if sid in ("SOFR", "DCPF3M") else series(sid, 1), yahoo_ok)
assert state_of(part).startswith("calm (partial: 6 of 9"), state_of(part)
wide = dict(LEVEL)
def widening(sid, start):
    rows = series(sid, 1)
    if sid == "BAMLC0A0CM":  # IG 30bp wider over the month -> stress
        rows = [(d, v - (0.30 if i < 30 else 0)) for i, (d, v) in enumerate(rows)]
    return rows
assert state_of(run(widening, yahoo_ok)).startswith("stress"), state_of(run(widening, yahoo_ok))
print("funding_lines tests: 5 passed")
