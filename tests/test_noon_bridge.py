from datetime import date, datetime, timezone

from hybrid import cache, fx_bridge, fx_sources
from vol.sources import merge_cache


def test_clock_midpoint_and_inactive_hours():
    start, end = date(2025, 3, 7), date(2025, 3, 10)
    def row(time, price, vol=1):
        epoch = datetime.fromisoformat(time).replace(tzinfo=timezone.utc).timestamp() * 1000
        return [epoch,price,price+1,price-1,price+.25,vol]
    bars = [row("2025-03-07T17:00",100), row("2025-03-10T16:00",101),
            row("2025-03-10T17:00",200), row("2025-03-07T16:00",200)]
    b = fx_bridge.duka_open(bars, start,end)
    assert b == {"2025-03-07":100,"2025-03-10":101}
    assert fx_bridge.bid_ask(b,{start.isoformat():100.2,end.isoformat():100}) == {start.isoformat():100.1}
    assert not fx_bridge.duka_open([row("2025-03-07T17:00",100,0)], start,end)


def test_official_replacement_and_missing_fix_retracts_bridge(tmp_path,monkeypatch):
    sym = "USDCAD"
    monkeypatch.setenv("H10_BRIDGE_SOURCES","dukascopy")
    prior = {"2025-03-04":1.4,"2025-03-05":1.41,"2025-03-06":1.41,"2025-03-07":1.42}
    cache.store_series(tmp_path,sym,prior)
    cache.save_meta(tmp_path,sym,{"symbol":sym,"provider":"Federal Reserve H.10"})
    info=fx_sources.meta(sym,"Federal Reserve H.10","DEXCAUS","federalreserve.gov",fx_bridge.NOON)
    quoted=prior|{"2025-03-10":1.43,"2025-03-11":1.44}
    monkeypatch.setattr(fx_bridge,"dukascopy",lambda s,a,b: quoted)
    end=date(2025,3,11)
    def old(start,stop): return prior,{"official_through":"2025-03-07"}
    row=fx_sources.refresh_h10(tmp_path,sym,end,old,info)
    assert row["bridge_dates"]==["2025-03-10","2025-03-11"]
    assert cache.read_prices(tmp_path/"h10_official",sym)==prior

    # The new release covered Tuesday but supplied only Monday. Tuesday must
    # disappear everywhere and Monday must take its revised official value.
    def new(start,stop): return prior|{"2025-03-10":1.46},{"official_through":"2025-03-11"}
    row=fx_sources.refresh_h10(tmp_path,sym,end,new,info)
    assert row["bridge_dates"]==[] and row["last_date"]=="2025-03-10"
    assert cache.read_prices(tmp_path,sym)==prior|{"2025-03-10":1.46}
    assert merge_cache({"2025-03-11":(None,None,None,1.44)},info,{},row)=={}


def test_opt_in_is_provider_specific(monkeypatch):
    monkeypatch.delenv("H10_BRIDGE_SOURCES", raising=False)
    assert not fx_bridge.enabled("USDJPY") and not fx_bridge.enabled("USDTWD")
    monkeypatch.setenv("H10_BRIDGE_SOURCES"," yahoo ")
    assert fx_bridge.enabled("USDTWD") and not fx_bridge.enabled("USDJPY")


def test_stale_status_distinguishes_rights_and_missing_noon(tmp_path, monkeypatch):
    symbol = "USDINR"
    end = date(2025, 3, 10)
    history = {"2025-03-07":85.0}
    info = fx_sources.meta(symbol, "Federal Reserve H.10", "DEXINUS", "fed", fx_bridge.NOON)
    def official(start, stop):
        return history, {"official_through":"2025-03-07"}

    monkeypatch.delenv("H10_BRIDGE_SOURCES", raising=False)
    row = fx_sources.refresh_h10(tmp_path, symbol, end, official, info)
    assert row["bridge_status"] == "not_enabled"
    monkeypatch.setenv("H10_BRIDGE_SOURCES","yahoo")
    monkeypatch.setattr(fx_bridge, "yahoo", lambda *args: {})
    row = fx_sources.refresh_h10(tmp_path, symbol, end, official, info)
    assert row["bridge_status"] == "no_quote" and row["last_date"] == "2025-03-07"

    def unavailable(*args):
        raise OSError("unavailable")
    monkeypatch.setattr(fx_bridge, "yahoo", unavailable)
    row = fx_sources.refresh_h10(tmp_path, symbol, end, official, info)
    assert row["bridge_status"] == "source_error"
    assert fx_bridge.expected_session(date(2025, 2, 17)) == "2025-02-14"


def test_yahoo_open_rejects_inactive_reciprocal_and_offshore():
    import pytest
    start, end = date(2025, 3, 7), date(2025, 3, 10)
    row = dict(meta=dict(symbol="CNY=X",currency="CNY",instrumentType="CURRENCY",longName="USD/CNY"),
               timestamp=[int(datetime(2025, 3, day, hour, tzinfo=timezone.utc).timestamp())
                          for day, hour in ((7,17),(10,16))],
               indicators={"quote":[dict(open=[7,7], high=[7.1,7],low=[6.9,7],close=[7.05,7])]})
    assert fx_bridge.yahoo_open("USDCNY", row, start, end) == {"2025-03-07":7}
    for name in ("CNY/USD","USD/CNH"):
        row["meta"]["longName"] = name
        with pytest.raises(ValueError, match="quotation direction"):
            fx_bridge.yahoo_open("USDCNY", row, start, end)


def test_yahoo_tail_requires_actual_noon_minute(monkeypatch):
    symbol = "USDTWD"
    official = {"2025-03-05":30, "2025-03-06":30.1, "2025-03-07":30.2}
    active_hours = {**official, "2025-03-10":30.2, "2025-03-11":30.3}
    def quotes(pair, start, end, *, minute=False):
        assert pair == symbol
        return {"2025-03-11":30.31} if minute else active_hours
    monkeypatch.setenv("H10_BRIDGE_SOURCES", "yahoo")
    monkeypatch.setattr(fx_bridge, "yahoo", quotes)
    assert fx_bridge.tail(symbol, official, "2025-03-07", date(2025,3,11)) == {"2025-03-11":30.31}


def test_vol_reopens_current_cache_when_source_permission_changes(tmp_path, monkeypatch):
    from vol.daily import rebuild_hybrid_if_needed
    symbol = "EURUSD"
    row = dict(as_of="2025-03-10", fixing=fx_bridge.NOON, official_through="2025-03-07",
               bridge_dates=["2025-03-10"])
    called = []
    monkeypatch.setattr("hybrid.collect.collect", lambda *args, **kwargs: called.append(args))
    monkeypatch.delenv("H10_BRIDGE_SOURCES", raising=False)
    cache.save_meta(tmp_path, symbol, row)
    assert rebuild_hybrid_if_needed(tmp_path, row["as_of"], 1) == "refreshed"
    row.update(bridge_status="not_enabled", bridge_dates=[])
    cache.save_meta(tmp_path, symbol, row)
    monkeypatch.setenv("H10_BRIDGE_SOURCES", "dukascopy")
    assert rebuild_hybrid_if_needed(tmp_path, row["as_of"], 1) == "refreshed"
    assert len(called) == 2
