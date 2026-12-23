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


def test_a_us_fund_keeps_its_close_when_yahoo_blanks_it_in_the_evening(monkeypatch):
    # From 20:00 New York the day's bar has no close, and Yahoo's period is still the day's own.
    days, tz = [date(2026, 12, 21), date(2026, 12, 22)], sources.ZoneInfo("America/New_York")
    at = lambda d, *hour: int(sources.datetime.combine(d, sources.time(*hour), tz).timestamp())  # noqa: E731
    meta = dict(instrumentType="ETF", regularMarketPrice=11.5, regularMarketTime=at(days[1], 16),
                currentTradingPeriod={"regular": {"start": at(days[1], 9, 30), "end": at(days[1], 16)}})
    quote = dict(open=[10, 10], high=[12, 12], low=[9, 9], close=[11, None])
    monkeypatch.setattr(sources.transport, "get_bytes",
                        lambda url, **_: _chart("GLD", tz.key, [at(d, 9, 30) for d in days], quote, meta))
    read = lambda: sources._yahoo_daily("GLD", *days, pd.Timestamp(at(days[1], 21), unit="s", tz="UTC"))[0]  # noqa: E731
    assert read()[-1] == ["2026-12-22", 10, 12, 9, 11.5]
    meta["regularMarketTime"] -= 1      # a trade of the session, not its end
    assert read()[-1][0] == "2026-12-21"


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


def _ny(day, hour=0, minute=0):
    return int(pd.Timestamp(2026, 12, day, hour, minute, tz="America/New_York").timestamp())


def _yahoo(monkeypatch, charts, settled, minutes=None):
    """Yahoo with these daily charts, {symbol: (rows of (time, open, high, low, close), quote time)}, and settlements.
    minutes: {symbol: rows of (time, high, low, close, volume)}."""
    def answer(url, **_):
        if "interval=1m" in url:
            rows = (minutes or {})[url.split("/chart/")[1].split("?")[0]]
            quote = dict(zip(("high", "low", "close", "volume"), map(list, zip(*(r[1:] for r in rows)))))
            result = dict(timestamp=[r[0] for r in rows], indicators=dict(quote=[quote]))
            return json.dumps(dict(chart=dict(result=[result]))).encode()
        if "/spark?" in url:
            return json.dumps({k: {"previousClose": v} for k, v in settled.items() if k.replace("=", "%3D") in url}).encode()
        name = url.split("/chart/")[1].split("?")[0].replace("%3D", "=")
        rows, quoted = charts[name]
        midnight = _ny(pd.Timestamp(rows[-1][0], unit="s", tz="America/New_York").day)
        index = name == "DX-Y.NYB"
        meta = dict(exchangeName="NYB" if index else "CMX", instrumentType="INDEX" if index else "FUTURE",
                    regularMarketTime=quoted, regularMarketPrice=rows[-1][4],
                    currentTradingPeriod={"regular": {"start": midnight, "end": midnight + 86399}})
        quote = dict(zip(("open", "high", "low", "close"), map(list, zip(*(r[1:] for r in rows)))))
        return _chart(name, "America/New_York", [r[0] for r in rows], quote, meta)
    monkeypatch.setattr(sources.transport, "get_bytes", answer)


def _front(specs, key, now):
    ctx = sources.Context([specs[key]], "2026-12-18", "2026-12-22", False)
    ctx.now = pd.Timestamp(now, unit="s", tz="UTC")
    got = sources.fetch(ctx, dict(specs[key], second_feed=""), "2026-12-18", "2026-12-22")
    return [[int(r[0][-2:]), *r[1:]] for r in got["primary"]][-2:], got.get("held_session")


def test_a_front_future_ends_on_the_settlement_of_its_listed_contract(monkeypatch, specs):
    # 22 December 2026 after the 18:00 reopening: the day's bar has the evening's open, high and low and no close.
    evening = _ny(22, 18, 20)
    past = [(_ny(18), 98, 101, 97, 100), (_ny(21), 100, 102, 99, 101)]
    late = (evening, 99.2, 99.5, 99, 99.4)
    blank, day = (_ny(22), 99.2, 99.5, 99, None), (_ny(22), 101, 103, 97, 98.5)
    charts = {"SI=F": ([*past, blank, late], evening), "SIH27.CMX": ([*past, day, late], evening)}
    settled = {"SI=F": 98.5, "SIF27.CMX": 98.1, "SIH27.CMX": 98.5}
    _yahoo(monkeypatch, charts, settled)
    assert _front(specs, "SILVER_FUT", evening) == ([[21, 100, 102, 99, 101], [22, 101, 103, 97, 98.5]], None)
    # Neither chart has the day yet: the settlement alone.
    charts["SIH27.CMX"] = charts["SI=F"]
    assert _front(specs, "SILVER_FUT", evening) == ([[21, 100, 102, 99, 101], [22, None, None, None, 98.5]], None)
    # Yahoo's settlement is still the one of the session before.
    settled.update({"SI=F": 101, "SIH27.CMX": 101})
    assert _front(specs, "SILVER_FUT", evening)[1] == "2026-12-22"


def test_a_front_future_between_two_contracts_keeps_its_own_bar_or_waits(monkeypatch, specs):
    evening = _ny(22, 18, 20)
    december = [(_ny(18), 97, 100, 96, 99), (_ny(21), 99, 101, 98, 100)]
    march = [(_ny(18), 98, 101, 97, 100), (_ny(21), 100, 102, 99, 101), (_ny(22), 101, 103, 97, 98.5)]
    late = (evening, 99.2, 99.5, 99, 99.4)
    charts = {"SI=F": ([*december, (_ny(22), 99.2, 99.5, 99, None), late], evening), "SIH27.CMX": ([*march, late], evening)}
    _yahoo(monkeypatch, charts, {"SI=F": 98.5, "SIH27.CMX": 98.5})
    assert _front(specs, "SILVER_FUT", evening) == ([[18, 97, 100, 96, 99], [21, 99, 101, 98, 100]], "2026-12-22")
    charts["SI=F"] = [*december, (_ny(22), 100, 102, 96, 97.6), late], evening
    assert _front(specs, "SILVER_FUT", evening) == ([[21, 99, 101, 98, 100], [22, 100, 102, 96, 97.6]], None)
    # The first day on March: the same high and low. Coffee and cocoa do not reopen in the evening.
    charts["SI=F"] = [*december, (_ny(22), 100.5, 103, 97, 98.9)], _ny(22, 13, 29)
    charts["SIH27.CMX"] = [*march[:2], (_ny(22), 101, 103, 97, 98.9)], _ny(22, 13, 29)
    assert _front(specs, "SILVER_FUT", evening) == ([[21, 99, 101, 98, 100], [22, 101, 103, 97, 98.5]], None)


def test_a_front_future_has_the_price_of_its_settlement_window_until_the_settlement_is_out(monkeypatch, specs):
    # As on a Friday: nothing reopens in the evening, and Yahoo still gives the settlement of the day before.
    evening, traded = _ny(22, 18, 20), _ny(22, 16, 59)
    past = [(_ny(18), 98, 101, 97, 100), (_ny(21), 100, 102, 99, 101)]
    chart = [*past, (_ny(22), 101, 103, 97, 99.4)], traded
    minutes = {"SIH27.CMX": [(_ny(22, 13, 23), 99, 99, 99, 900), (_ny(22, 13, 24), 98.75, 98.25, 98.5, 40),
                             (_ny(22, 13, 25), 98, 98, 98, 900)]}
    _yahoo(monkeypatch, {"SI=F": chart, "SIH27.CMX": chart}, {"SI=F": 101, "SIH27.CMX": 101}, minutes)
    assert _front(specs, "SILVER_FUT", evening) == ([[21, 100, 102, 99, 101], [22, 101, 103, 97, 98.5]], None)
    # Yahoo's bars of a minute do not answer: the last trade.
    minutes.clear()
    assert _front(specs, "SILVER_FUT", evening) == ([[21, 100, 102, 99, 101], [22, 101, 103, 97, 99.4]], None)


def test_after_an_early_close_a_front_future_ends_on_the_quote_of_the_day(monkeypatch, specs):
    # Yahoo's bars of a minute stop at 13:00 New York, before the window of silver. Its daily bar follows the quote.
    evening = _ny(22, 18, 20)
    past = [(_ny(18), 98, 101, 97, 100), (_ny(21), 100, 102, 99, 101)]
    day, blank = (_ny(22), 101, 103, 97, 99.4), (_ny(22), 101, 101.5, 100, None)
    charts = {"SI=F": ([*past, day], _ny(22, 13, 45)), "SIH27.CMX": ([*past, day], _ny(22, 13, 45))}
    _yahoo(monkeypatch, charts, {"SI=F": 101, "SIH27.CMX": 101}, {"SIH27.CMX": [(_ny(22, 13), 98, 98, 98, 40)]})
    assert _front(specs, "SILVER_FUT", evening) == ([[21, 100, 102, 99, 101], [22, 101, 103, 97, 99.4]], None)
    # After the next reopening the front has lost it and its contract has not.
    late = (evening, 101, 101.5, 100, 101.2)
    charts |= {"SI=F": ([*past, blank, late], evening), "SIH27.CMX": ([*past, day, late], evening)}
    assert _front(specs, "SILVER_FUT", evening) == ([[21, 100, 102, 99, 101], [22, 101, 103, 97, 99.4]], None)


def test_a_quiet_future_has_only_the_bar_of_the_evening(monkeypatch):
    past = [(_ny(18), 95, 97, 94, 96), (_ny(21), 96, 97, 95, 96)]
    charts = {"ZQG27.CBT": ([*past, (_ny(22), 96.5, 96.5, 96.5, 96.5)], _ny(22, 18, 40))}
    _yahoo(monkeypatch, charts, {})
    read = lambda now, price: [r[4] for r in sources._yahoo_daily(  # noqa: E731
        "ZQG27.CBT", date(2026, 12, 18), date(2026, 12, 22), pd.Timestamp(now, unit="s", tz="UTC"), price)[0]]
    assert read(_ny(22, 18, 50), 96.25) == [96, 96, 96.25]
    # Unchanged, or still the settlement of the session before? After two hours it is the day's own.
    assert read(_ny(22, 18, 50), 96) == [96, 96]
    assert read(_ny(22, 20, 10), 96) == [96, 96, 96]


def test_two_hours_count_from_the_reopening_on_sunday_too(monkeypatch):
    sunday = _ny(20, 18, 20)
    bars = [(_ny(17), 98, 101, 97, 100), (_ny(18), 100, 102, 99, 101), (sunday, 101.2, 101.5, 101, 101.4)]
    _yahoo(monkeypatch, {"SIH27.CMX": (bars, sunday)}, {})
    read = lambda now, price: [r[4] for r in sources._yahoo_daily(  # noqa: E731
        "SIH27.CMX", date(2026, 12, 17), date(2026, 12, 18), pd.Timestamp(now, unit="s", tz="UTC"), price)[0]]
    assert read(_ny(20, 18, 25), 101.3) == [100, 101.3]
    assert read(_ny(20, 18, 25), 100) == [100, 101]       # still Thursday's settlement
    assert read(_ny(20, 20, 10), 100) == [100, 100]       # Friday's, unchanged


def test_the_dollar_index_asks_for_its_own_settlement(monkeypatch, specs):
    evening = _ny(22, 20, 20)
    past = [(_ny(18), 98, 101, 97, 100), (_ny(21), 100, 102, 99, 101)]
    charts = {"DX-Y.NYB": ([*past, (_ny(22), 99.2, 99.5, 99, None), (evening, 99.2, 99.5, 99, 99.4)], evening)}
    settled = {}
    _yahoo(monkeypatch, charts, settled)
    assert _front(specs, "DXY", evening) == ([[18, 98, 101, 97, 100], [21, 100, 102, 99, 101]], "2026-12-22")
    settled["DX-Y.NYB"] = 101.2
    assert _front(specs, "DXY", evening) == ([[21, 100, 102, 99, 101], [22, None, None, None, 101.2]], None)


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
