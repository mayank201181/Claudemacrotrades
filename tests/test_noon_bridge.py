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


def test_priority_by_date_and_missing_primary_recovered(monkeypatch):
    symbol = "EURUSD"
    end = date(2025,3,11)
    history = {"2025-03-05":1.40, "2025-03-06":1.41, "2025-03-07":1.42}
    first,second = "2025-03-10","2025-03-11"
    primary = {**history, first:1.40}
    calls = []
    monkeypatch.setattr(fx_bridge, "dukascopy", lambda *args: primary)
    def fallback(pair,a,b,*,minute=False):
        assert pair == "EURUSD"
        calls.append((a,b,minute))
        return {first:1.5,second:1.44} if minute else {**history,first:1.5,second:1.43}
    monkeypatch.setattr(fx_bridge, "yahoo", fallback)
    prices, dates, error = fx_bridge.tail(symbol, history, "2025-03-07", end)
    assert (prices,dates,error) == ({first:1.40,second:1.44},{second},"")
    assert calls[-1] == (end,end,True)
    primary[second] = 1.42
    calls.clear()
    prices, dates, error = fx_bridge.tail(symbol, history, "2025-03-07", end, prices, dates)
    assert (prices,dates,error) == ({first:1.40,second:1.42},set(),"") and not calls


def test_real_noon_only_for_uncovered_and_transport_failures(tmp_path, monkeypatch):
    end = date(2025,3,10)
    observed = {"2025-03-07":10.0}
    row = {"2025-03-10":10.3}
    def no_primary(*args):
        raise OSError("provider unavailable")
    monkeypatch.setattr(fx_bridge, "dukascopy", no_primary)
    for symbol in ["USDINR","USDMYR","USDJPY"]:
        def probe(pair,a,b,*,minute=False):
            assert pair == symbol
            return {} if minute else row
        monkeypatch.setattr(fx_bridge, "yahoo", probe)
        values, days, _ = fx_bridge.tail(symbol,observed,"2025-03-07",end)
        assert not values and not days
        def exact(pair,a,b,*,minute=False): return row
        monkeypatch.setattr(fx_bridge, "yahoo", exact)
        values, days, _ = fx_bridge.tail(symbol,observed,"2025-03-07",end)
        assert values==row and days==set(row)


def test_yahoo_quote_validation_for_non_usd_base_and_offshore():
    import pytest
    start, end = date(2025,3,7), date(2025,3,10)
    frame = dict(meta=dict(symbol="GBPUSD=X",currency="USD",instrumentType="CURRENCY",longName="GBP/USD"),
                 timestamp=[int(datetime(2025,3,day,hour,tzinfo=timezone.utc).timestamp())
                            for day,hour in ((7,17),(10,16))],
                 indicators={"quote":[dict(open=[1,1],high=[1.1,1],low=[.9,1],close=[1.05,1])]})
    assert fx_bridge.yahoo_open("GBPUSD",frame,start,end)=={"2025-03-07":1}
    assert fx_bridge.yahoo_open("GBPUSD",frame,start,end,minute=True)=={"2025-03-07":1,"2025-03-10":1}
    for name in ["USD/GBP","USD/CNH"]:
        frame["meta"]["longName"]=name
        with pytest.raises(ValueError,match="quotation direction"):
            fx_bridge.yahoo_open("GBPUSD",frame,start,end)


def test_wednesday_as_of_and_monday_release_boundary():
    from astra_results.a55.midweek import releases
    from hybrid.daily import completed_date
    now = datetime.fromisoformat("2026-12-02T07:45:00+08:00")
    assert completed_date(now) == "2026-12-01"
    assert releases(now)[-1] == date(2026,11,30)
    assert releases(datetime.fromisoformat("2026-11-30T16:14:59-05:00"))[-1]==date(2026,11,23)
    assert releases(datetime.fromisoformat("2026-11-30T16:15:00-05:00"))[-1]==date(2026,11,30)


def test_vol_reopens_legacy_noon_cache(tmp_path, monkeypatch):
    from vol.daily import rebuild_hybrid_if_needed
    day = "2025-03-10"
    row = dict(as_of=day, fixing=fx_bridge.NOON, official_through="2025-03-07", bridge_dates=[day])
    from vol.sources import write_json
    monkeypatch.setattr("vol.sources.fx_universe", lambda: {"USDCNY"})
    calls = []

    def rebuild(root, as_of, **kwargs):
        calls.append(as_of)
        (root / "ny17").mkdir(exist_ok=True)
        (root / "ny17/USDCNY.csv").touch()
        write_json(root / "ny17/manifest.json",
                   dict(as_of=as_of, fx_history="ny17-v1", symbols=["USDCNY"]))

    monkeypatch.setattr("hybrid.collect.collect", rebuild)
    for bridge in ({}, {"bridge_yahoo_dates": [day]}):
        (tmp_path / "ny17/manifest.json").unlink(missing_ok=True)
        cache.save_meta(tmp_path, "USDCNY", {**row, **bridge})
        assert rebuild_hybrid_if_needed(tmp_path, day, 1) == "refreshed"
        assert rebuild_hybrid_if_needed(tmp_path, day, 1) == "restored"
    assert calls == [day, day]


def test_official_withdrawal_scrubs_cached_fallback_and_vol_cross(tmp_path,monkeypatch):
    from vol.sources import noon_cross
    end = date(2025,3,11)
    history = {"2025-03-05":1.2,"2025-03-06":1.21,"2025-03-07":1.20}
    fixing = lambda symbol: fx_sources.meta(symbol,"Federal Reserve H.10",symbol,"fed",fx_bridge.NOON)
    cutoff = "2025-03-07"
    for sym in ("GBPUSD","USDINR"):
        monkeypatch.setattr(fx_bridge,"dukascopy", lambda *args: {**history,"2025-03-10":1.21,"2025-03-11":1.22})
        monkeypatch.setattr(fx_bridge,"yahoo", lambda *args, **kw: {**history,"2025-03-10":1.20,"2025-03-11":1.20})
        fx_sources.refresh_h10(tmp_path,sym,end,lambda *args:(history,{"official_through":cutoff}),fixing(sym))
    bars,info = noon_cross("GBPINR",tmp_path,date(2025,3,5),end)
    assert info["bridge_yahoo_dates"] == ["2025-03-10","2025-03-11"]
    official = {**history,"2025-03-10":1.17}
    row = fx_sources.refresh_h10(tmp_path,"USDINR",end,
                                 lambda *args:(official,{"official_through":"2025-03-11"}),fixing("USDINR"))
    assert row["last_date"] == "2025-03-10" and row["bridge_dates"] == row["bridge_yahoo_dates"] == []
    assert cache.read_prices(tmp_path,"USDINR")==official
    bars,info = noon_cross("GBPINR",tmp_path,date(2025,3,5),end)
    assert "2025-03-11" not in bars and info["bridge_yahoo_dates"] == []
    assert info["bridge_dates"] == ["2025-03-10"]  # The other leg still uses Dukascopy.
