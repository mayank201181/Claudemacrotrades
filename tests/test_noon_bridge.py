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
