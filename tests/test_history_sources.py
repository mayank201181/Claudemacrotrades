"""Offline A64 adapter checks. Generate all synthetic observations at runtime."""
from datetime import date, timedelta
import json

import pandas as pd
import pytest

from history import catalog, engine, feed_tapes, sources


@pytest.fixture()
def specs():
    return {s["id"]: s for s in catalog.universe()}


def test_ny_roll_requires_24_distinct_hours_for_candles(monkeypatch, specs):
    # Monday after New York's autumn DST change. Opening hour Sunday 17 NY.
    day = date(2026, 11, 2)
    now = pd.Timestamp(day, tz="UTC") + pd.Timedelta(hours=23)
    ctx = sources.Context([specs["USDJPY"]], str(day), str(day), False)
    ctx.now = now
    timestamps = pd.date_range(end=now - pd.Timedelta(hours=2), periods=24, freq="h")
    frame = pd.DataFrame(index=timestamps)
    frame["open"] = range(1, 25)
    frame["close"] = frame.open + 1
    frame["high"], frame["low"] = frame.close, frame.open
    monkeypatch.setattr(sources.feeds, "duka_request", lambda *a, **kw: [])
    monkeypatch.setattr(sources.feeds, "duka_frame", lambda *a: frame)
    row, = sources._ny(ctx, "USDJPY", "duka", day, day)
    assert row == [str(day), 1, 25, 1, 25]
    frame.drop(frame.index[5], inplace=True)
    row, = sources._ny(ctx, "USDJPY", "duka", day, day)
    assert row[1:4] == [None]*3 and row[4] == 25
    frame.drop(frame.index[-1], inplace=True)
    assert not sources._ny(ctx, "USDJPY", "duka", day, day)


def test_yahoo_never_uses_daily_fx_or_repairs_null_close(monkeypatch):
    day = date(2026, 1, 7)
    now = pd.Timestamp(day, tz="UTC") + pd.Timedelta(hours=23)
    with pytest.raises(ValueError, match="Daily FX"):
        sources._yahoo_daily("JPY=X", day, day, now)

    def fake(url, **_):
        q = {key: [1, 1] for key in sources.feeds.OHLC}
        q["close"][-1] = None
        meta = dict(symbol="TEST", regularMarketPrice=12, dataGranularity="1d", exchangeTimezoneName="UTC")
        ts = [sources.market._epoch(day - timedelta(days=n)) for n in (1, 0)]
        result = dict(meta=meta, timestamp=ts, indicators={"quote": [q]})
        return json.dumps({"chart":{"result":[result]}}).encode()
    monkeypatch.setattr(sources.transport, "get_bytes", fake)
    rows, _ = sources._yahoo_daily("TEST", day - timedelta(days=1), day, now)
    assert len(rows) == 1 and rows[0][0] < str(day)
    assert rows[0][1:4] == [None]*3  # no range from repeated snapshot fields


def test_measured_roll_requires_both_sides():
    base = date(2026, 1, 5)
    contract = [[str(base+timedelta(days=n)), *range(n, n+4)] for n in range(5)]
    front = [r.copy() for r in contract]
    for row in front[:2]:
        row[2] += 1
    assert not sources._switch(front[:-1], contract)
    assert not sources._switch(front, contract[1:])
    assert sources._switch(front, contract) == [contract[2][0]]


def test_federal_reserve_noon_cross_not_mixed_with_close(monkeypatch, specs):
    day = date(2026, 1, 5)
    spec = specs["EURJPY"]
    ctx = sources.prepare([spec], str(day), str(day), True)
    calls = []
    def load(symbol, lo, hi):
        calls.append(symbol)
        return {str(day): len(calls)}
    monkeypatch.setattr(sources.fx_sources, "fred_one", load)
    rows = sources._fx_prefix(ctx, "EURJPY", day, day)
    assert rows[0][1:4] == [None]*3 and rows[0][4] == 2
    assert set(calls) == {"DEXUSEU", "DEXJPUS"}
    assert not sources._fx_prefix(ctx, "USDCNH", day, day)


def test_yield_bps_and_secondary_failure(monkeypatch, specs):
    spec = specs["US10Y"]
    day = "2026-01-05"
    ctx = sources.prepare([spec], day, day, False)
    def observations(*args, **kwargs):
        v = {"rowDateTimestamp": day}
        v.update({col: x for col, x in zip(sources.yield_feed.FIELDS.values(), (0, 2, -1, 1))})
        return [v, dict(v, rowDateTimestamp="2026-01-03")]
    def unavailable(*args):
        raise OSError("fixture outage")
    monkeypatch.setattr(sources.yield_feed, "_load_window", observations)
    monkeypatch.setattr(sources.market, "_fred", unavailable)
    # Exercise the historic parser with a fixture. Production rejects it as a primary.
    read = sources._load
    def load(ctx, spec, feed, sym, lo, hi, **kwargs):
        if feed == "fixture":
            return sources._investing(spec, sym, lo, hi, ctx.investing)
        return read(ctx, spec, feed, sym, lo, hi, **kwargs)
    monkeypatch.setattr(sources, "_load", load)
    got = sources.fetch(ctx, dict(spec, feed="fixture"), "2026-01-03", day)
    assert len(got["primary"]) == 1 and got["primary"][0][4] == 100
    assert got["secondary"] == [] and "second_unavailable" in got["warnings"]
    assert engine.merge(spec, None, got, day)[0]["checked"] == ""


def test_tape_failure_keeps_unrelated_sources(monkeypatch, specs):
    def outage(*args):
        raise OSError("fixture outage")
    spec = specs["USDJPY_IV_1M"]
    monkeypatch.setattr(feed_tapes, "_fx", outage)
    monkeypatch.delenv("A64_VOL_ROOT", raising=False)
    ctx = sources.prepare([spec, specs["VIX"]], "2026-01-01", "2026-01-05", False)
    assert ctx.tapes["dtcc"] == {} and "VIX" in ctx.specs
    assert feed_tapes._affected("EURJPY", {"USDJPY"})
    assert not feed_tapes._affected("EURJPY", {"GBPUSD"})
