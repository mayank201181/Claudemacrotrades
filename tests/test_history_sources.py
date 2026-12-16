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


def _chart(symbol, zone, stamps, quote, meta):
    meta = dict(symbol=symbol, dataGranularity="1d", exchangeTimezoneName=zone, **meta)
    result = dict(meta=meta, timestamp=stamps, indicators={"quote": [quote]})
    return json.dumps({"chart": {"result": [result]}}).encode()


def test_yahoo_overnight_blank_close_uses_final_regular_print_only_after_the_roll(monkeypatch):
    # 06:10 SGT: Yahoo has rolled the Hang Seng period to the next session and blanked the close it served at 20:00.
    zone = "Asia/Hong_Kong"
    tz = sources.ZoneInfo(zone)
    days = [date(2026, 12, 11), date(2026, 12, 14)]
    stamps = [int(sources.datetime.combine(d, sources.time(9, 30), tz).timestamp()) for d in days]
    final = int(sources.datetime.combine(days[1], sources.time(16, 8), tz).timestamp())
    nxt = int(sources.datetime.combine(date(2026, 12, 15), sources.time(9, 30), tz).timestamp())
    quote = dict(open=[10, 10], high=[12, 12], low=[9, 9], close=[11, None], volume=[1, 1])
    meta = dict(regularMarketPrice=11.5, regularMarketTime=final,
                currentTradingPeriod={"regular": {"start": nxt, "end": nxt + 6 * 3600}})
    now = pd.Timestamp(nxt - 3 * 3600, unit="s", tz="UTC")
    payload = {"meta": meta}
    monkeypatch.setattr(sources.transport, "get_bytes",
                        lambda url, **_: _chart("^HSI", zone, stamps, quote, payload["meta"]))
    rows, _ = sources._yahoo_daily("^HSI", days[0], days[1], now)
    assert [r[0] for r in rows] == ["2026-12-11", "2026-12-14"] and rows[-1][1:] == [10, 12, 9, 11.5]
    # Quote outside the bar's range keeps the close but drops the range.
    payload["meta"] = dict(meta, regularMarketPrice=13.0)
    rows, _ = sources._yahoo_daily("^HSI", days[0], days[1], now)
    assert rows[-1][1:] == [None, None, None, 13.0]
    # Period not yet rolled (quote could be intraday), or the quote is from another day: no fill.
    for bad in (dict(meta, currentTradingPeriod={"regular": {"start": final - 60, "end": final + 60}}),
                dict(meta, regularMarketTime=final - 86400 * 3),
                {k: v for k, v in meta.items() if k != "regularMarketTime"}):
        payload["meta"] = bad
        rows, _ = sources._yahoo_daily("^HSI", days[0], days[1], now)
        assert [r[0] for r in rows] == ["2026-12-11"]


def test_yahoo_futures_session_closes_at_the_new_york_halt(monkeypatch):
    zone = "America/New_York"
    tz = sources.ZoneInfo(zone)
    days = [date(2026, 12, 11), date(2026, 12, 14)]
    stamps = [int(sources.datetime.combine(d, sources.time(0, 0), tz).timestamp()) for d in days]
    start = stamps[1]
    quote = dict(open=[10, 10], high=[12, 12], low=[9, 9], close=[11, 11], volume=[1, 1])
    meta = dict(currentTradingPeriod={"regular": {"start": start, "end": start + 86399}})
    monkeypatch.setattr(sources.transport, "get_bytes", lambda url, **_: _chart("SI=F", zone, stamps, quote, meta))
    halt = sources.datetime.combine(days[1], sources.time(17, 0), tz)
    before = pd.Timestamp(halt) - pd.Timedelta(minutes=5)
    after = pd.Timestamp(halt) + pd.Timedelta(minutes=10)
    assert [r[0] for r in sources._yahoo_daily("SI=F", days[0], days[1], before)[0]] == ["2026-12-11"]
    assert [r[0] for r in sources._yahoo_daily("SI=F", days[0], days[1], after)[0]] == ["2026-12-11", "2026-12-14"]


def test_yahoo_equity_futures_bar_after_the_reopen_is_not_a_close(monkeypatch):
    zone = "America/New_York"
    tz = sources.ZoneInfo(zone)
    days = [date(2026, 12, 11), date(2026, 12, 14)]
    stamps = [int(sources.datetime.combine(d, sources.time(0, 0), tz).timestamp()) for d in days]
    reopen = int(sources.datetime.combine(days[1], sources.time(18, 0), tz).timestamp())
    quote = dict(open=[10, 10], high=[12, 12], low=[9, 9], close=[11, 11], volume=[1, 1])
    meta = dict(currentTradingPeriod={"regular": {"start": stamps[1], "end": stamps[1] + 86399}},
                regularMarketTime=reopen + 2400, regularMarketPrice=11)
    payload = {"meta": meta}
    monkeypatch.setattr(sources.transport, "get_bytes",
                        lambda url, **_: _chart("ES=F", zone, stamps, quote, payload["meta"]))
    now = pd.Timestamp(reopen + 2500, unit="s", tz="UTC")
    assert [r[0] for r in sources._yahoo_daily("ES=F", days[0], days[1], now)[0]] == ["2026-12-11"]
    # A settlement bar that no longer tracks the live quote (metals, energy, rates) is kept.
    payload["meta"] = dict(meta, regularMarketPrice=11.25)
    assert [r[0] for r in sources._yahoo_daily("ES=F", days[0], days[1], now)[0]] == ["2026-12-11", "2026-12-14"]
    # Inside the halt hour nothing has traded since 17:00.
    payload["meta"] = dict(meta, regularMarketTime=reopen - 3660)
    assert [r[0] for r in sources._yahoo_daily("ES=F", days[0], days[1], now)[0]] == ["2026-12-11", "2026-12-14"]


def test_dukascopy_request_reaches_the_last_complete_hour(monkeypatch, specs):
    # 17:50 New York on a winter weekday: the 16:00-17:00 bar (21:00Z) is complete and must be requested.
    day = date(2026, 12, 15)
    now = pd.Timestamp("2026-12-15T22:50:00Z")
    ctx = sources.Context([specs["USDJPY"]], str(day), str(day), False)
    ctx.now = now
    cuts = []
    monkeypatch.setattr(sources.feeds, "duka_request", lambda sym, root, cut, limit, *a, **kw: cuts.append(cut) or [])
    monkeypatch.setattr(sources.feeds, "duka_frame", lambda *a: pd.DataFrame(columns=["open", "high", "low", "close"]))
    try:
        sources._ny(ctx, "USDJPY", "duka", day, day)
    except Exception:
        pass
    last_bar = int(pd.Timestamp("2026-12-15T21:00:00Z").timestamp())
    assert cuts and last_bar < cuts[0] < last_bar + 3600


def test_withheld_session_keeps_the_stored_row_instead_of_failing(monkeypatch, specs):
    spec = specs["ES"]
    days = ["2026-12-10", "2026-12-11", "2026-12-14", "2026-12-15"]
    item, data, _ = engine.merge(spec, None, dict(primary=[[d, 1.0, 2.0, 0.5, 1.5] for d in days]), days[-1])
    fresh = [[d, 1.0, 2.0, 0.5, 1.6] for d in days[:-1]]
    with pytest.raises(ValueError, match="regressed"):
        engine.merge(spec, data, dict(primary=fresh), days[-1])
    item, merged, _ = engine.merge(spec, data, dict(primary=fresh, held_session=days[-1]), days[-1])
    assert merged["d"][-1] == days[-1] and merged["c"][-1] == 1.5 and merged["c"][-2] == 1.6
    # Only the withheld session itself may be missing.
    with pytest.raises(ValueError, match="regressed"):
        engine.merge(spec, data, dict(primary=fresh[:-1], held_session=days[-1]), days[-1])


def test_yahoo_reports_reopened_and_voided_sessions_as_held(monkeypatch):
    zone = "America/New_York"
    tz = sources.ZoneInfo(zone)
    days = [date(2026, 12, 14), date(2026, 12, 15)]
    stamps = [int(sources.datetime.combine(d, sources.time(0, 0), tz).timestamp()) for d in days]
    reopen = int(sources.datetime.combine(days[1], sources.time(18, 0), tz).timestamp())
    quote = dict(open=[10, 10], high=[12, 12], low=[9, 9], close=[11, 11], volume=[1, 1])
    meta = dict(currentTradingPeriod={"regular": {"start": stamps[1], "end": stamps[1] + 86399}},
                regularMarketTime=reopen + 600, regularMarketPrice=11)
    monkeypatch.setattr(sources.transport, "get_bytes", lambda url, **_: _chart("ES=F", zone, stamps, quote, meta))
    rows, info = sources._yahoo_daily("ES=F", days[0], days[1], pd.Timestamp(reopen + 700, unit="s", tz="UTC"))
    assert [r[0] for r in rows] == ["2026-12-14"] and info["held_session"] == "2026-12-15"
    # ASX 200 during the next session: the previous bar is all null and the forming bar is dropped.
    zone = "Australia/Sydney"
    tz = sources.ZoneInfo(zone)
    days = [date(2026, 12, 11), date(2026, 12, 14), date(2026, 12, 15)]
    stamps = [int(sources.datetime.combine(d, sources.time(10, 0), tz).timestamp()) for d in days]
    quote = dict(open=[10, None, 10], high=[12, None, 12], low=[9, None, 9], close=[11, None, 11], volume=[1, 0, 1])
    meta = dict(currentTradingPeriod={"regular": {"start": stamps[2], "end": stamps[2] + 6 * 3600}},
                regularMarketTime=stamps[2] + 1800, regularMarketPrice=11)
    monkeypatch.setattr(sources.transport, "get_bytes", lambda url, **_: _chart("^AXJO", zone, stamps, quote, meta))
    rows, info = sources._yahoo_daily("^AXJO", days[0], days[2], pd.Timestamp(stamps[2] + 1900, unit="s", tz="UTC"))
    assert [r[0] for r in rows] == ["2026-12-11"] and info["held_session"] == "2026-12-14"
