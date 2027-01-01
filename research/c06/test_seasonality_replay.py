"""Offline regression tests. No private store or raw market history."""
from datetime import date, timedelta
import hashlib
import json

import numpy as np
import pytest
from seasonality import build, core

SEED = 20261216


def generated():
    anchor = date.fromisoformat(str(SEED))
    days = np.arange(np.datetime64(anchor - timedelta(days=9000)), np.datetime64(anchor))
    days = days[np.is_busday(days)]
    rng = np.random.default_rng(SEED)
    # A grid of integer-bp yields, expressed in two equivalent units.
    ticks = 300 + rng.integers(-3, 4, len(days)).cumsum()
    return days, ticks


def test_walk_forward_uses_the_same_inclusive_cut_in_either_unit():
    days, ticks = generated()
    def run(unit, close):
        return core.backtest(core.Series(dict(unit=unit, asset_class="Rates"), days, close))
    bp = run("bp", ticks)
    assert sum(bp[1::3]) > 0
    assert bp == run("%", ticks / 100)


def test_partial_series_is_absent_from_all_views_and_hashes(tmp_path, monkeypatch):
    days, ticks = generated()
    base = dict(unit="bp", asset_class="Rates", status="ok")
    rows = [(dict(base,id=sid), days, ticks) for sid in ("AAA","BBB")]
    original = core.backtest
    def fail_one(s):
        if s.meta["id"] == "AAA":
            raise RuntimeError("test failure after window assembly")
        return original(s)
    monkeypatch.setattr(core, "backtest", fail_one)
    doc = dict(asof=str(days[-1]), series=[r[0] for r in rows])
    meta = build.build(doc, rows, tmp_path)
    assert meta["coverage"]["built"] == meta["coverage"]["error"] == 1
    assert [x["id"] for x in meta["series"]] == ["BBB"]
    assert "deep/aaa.json" not in meta["sha256"]
    for name, digest in meta["sha256"].items():
        blob = (tmp_path / name).read_bytes()
        assert digest == hashlib.sha256(blob).hexdigest()
        if name == "screen.json":
            screen = json.loads(blob)
            assert screen["n_series"] == 1 and {e["series"] for e in screen["episodes"]} == {"BBB"}
        elif name == "signals_summary.txt":
            assert b"AAA" not in blob and blob.count(b"Part ") == 25
        elif name.startswith("signals_recent"):
            assert b"AAA" not in blob and b"BBB" not in blob  # Neither is a main market.
        elif name.startswith("signals_"):
            assert [s["id"] for s in json.loads(blob)["series"]] == ["BBB"]
        elif not name.startswith("deep/"):
            assert list(json.loads(blob)) == ["BBB"]
    with pytest.raises(ValueError, match="No complete"):
        build.build(doc, rows[:1], tmp_path)


def test_summary_counts_the_eligible_sample_and_dates_the_observations(tmp_path):
    days, _ = generated()
    series = [dict(id=sid,unit="%",scale=100,last=str(days[-2]),status="mismatch") for sid in ("AAA","BBB")]
    values = {"AAA":[[[],[40]*5]],"BBB":[[[],[40]*4+[None]]]}
    build.summary(tmp_path,dict(series=series,asof=str(days[-1])),values)
    body = (tmp_path / "seasonality_summary.txt").read_text()
    assert "1 of 1 eligible" in body and "before the magnitude filter" in body
    assert str(days[-2]) in body and "older close" in body and "mismatch" in body and "BBB" not in body


def test_partial_week_month_and_path_require_the_last_market_session():
    anchor = date.fromisoformat(str(SEED))
    month = anchor.replace(day=1) - timedelta(days=1)
    friday = anchor - timedelta(days=(anchor.weekday() - 4) % 7)
    week = friday.isocalendar().week - 1
    path = (friday - friday.replace(month=1, day=1)).days // 7
    end = friday.replace(month=1, day=1) + timedelta(days=7 * path + 6)
    first = anchor.replace(month=1, day=1) - timedelta(days=8)

    def through(close):
        days = np.arange(np.datetime64(first), np.datetime64(close + timedelta(days=1)))
        days = days[np.is_busday(days)]
        return core.Series(dict(unit="bp", asset_class="Rates", calendar="AUD"), days, np.arange(days.size))

    def weekly(close, cut=anchor):
        return core.calendar_years(through(close), cut, years=0)[1][anchor.year]

    assert weekly(friday)[week] is not None
    assert weekly(friday, friday - timedelta(days=1))[week] is None
    assert weekly(friday - timedelta(days=2))[week] is None
    assert weekly(friday - timedelta(days=2))[week - 1] is not None
    future = core.Series(dict(calendar="AUD"), [friday - timedelta(days=d) for d in (7, 2, -3)], [1, 2, 3])
    assert core.calendar_years(future, friday, years=0)[1][anchor.year][week] is None
    future.meta["cadence"] = "print"
    assert core.calendar_years(future, friday, years=0)[1][anchor.year][week] is not None
    assert core.calendar_years(future, friday - timedelta(days=1), years=0)[1][anchor.year][week] is None
    for close, missing in [(month, False), (month - timedelta(days=3), True)]:
        months = core.calendar_years(through(close), anchor, years=0)[0]
        assert (months[month.year][month.month - 1] is None) == missing
    for close, missing in [(end, False), (end - timedelta(days=1), True)]:
        points = core.year_paths(through(close), anchor, years=0)[anchor.year]
        assert (points[path] is None) == missing


def test_holiday_friday_retains_thursday_but_not_wednesday():
    from scripts.freshness import is_session

    anchor = date.fromisoformat(str(SEED))
    friday = next(d for i in range(360) if (d := anchor - timedelta(days=i)).weekday() == 4
                  and not is_session("AUD", d) and is_session("AUD", d - timedelta(days=1)))
    prev = friday - timedelta(days=7)
    iso = friday.isocalendar()
    for lag in (1, 2):
        last = friday - timedelta(days=lag)
        s = core.Series(dict(calendar="AUD"), [prev, last], [1, 2])
        rows = core.calendar_years(s, friday)[1]
        assert (rows[iso.year][iso.week - 1] is not None) == (lag == 1)
