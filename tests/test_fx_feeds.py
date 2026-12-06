"""Quote convention and real transport/carried-stat regression tests. No network."""
from datetime import date, timedelta
import http.client
import io
import urllib.error
import pytest
from hybrid import cache, collect, fx_sources, market_sources
from hybrid.transport import Transport


@pytest.mark.parametrize("symbol,numerator,denominator,expected",[
    ("CADJPY","USDJPY","USDCAD",120.0),
    ("CADCHF","USDCHF","USDCAD",0.64),
    ("CHFJPY","USDJPY","USDCHF",187.5),
    ("NOKJPY","USDJPY","USDNOK",15.0),
    ("SEKJPY","USDJPY","USDSEK",12.5),
    ("NOKSEK","USDSEK","USDNOK",1.2),
    ("SGDJPY","USDJPY","USDSGD",100.0),
    ("SGDCNH","USDCNH","USDSGD",4.8),
])
def test_named_cross(symbol,numerator,denominator,expected):
    observed={"USDJPY":150,"USDCAD":1.25,"USDCHF":.8,"USDNOK":10,"USDSEK":12,
              "USDSGD":1.5,"USDCNH":7.2}
    prices={k:{"2026-11-30":v,"2026-12-01":v} for k,v in observed.items()}
    del prices[numerator]["2026-11-30"]
    result,_,_=fx_sources.cross(symbol,prices)
    assert list(result)==["2026-12-01"]
    assert result["2026-12-01"]==pytest.approx(expected)
    assert result["2026-12-01"]==pytest.approx(observed[numerator]/observed[denominator])


class Clock:
    def __init__(self):self.value=0.
    def now(self):return self.value
    def sleep(self,delay):self.value+=delay


def retry_http(code):
    def open_(req,timeout):
        raise urllib.error.HTTPError(req.full_url,code,"simulated",{"Retry-After":"5"},io.BytesIO(b""))
    return open_


def test_yahoo_throttling_and_retry_after():
    clock=Clock();times=[]
    def opener(req,timeout):
        times.append(clock.now())
        if len(times)<=2:return retry_http(429)(req,timeout)
        return io.BytesIO(b"quote")
    client=Transport(opener,clock.now,clock.sleep)
    assert client.fetch("https://query1.finance.yahoo.com/v8/finance/chart/%5EGSPC")==b"quote"
    assert client.fetch("https://query2.finance.yahoo.com/v8/finance/chart/%5ENDX")==b"quote"
    assert times==[0,5,10,12]


def test_fred_60second_timeout_two_retries():
    clock=Clock();calls=[]
    def opener(req,timeout):
        calls.append(timeout);raise TimeoutError("simulated FRED read timeout")
    client=Transport(opener,clock.now,clock.sleep)
    with pytest.raises(TimeoutError):client.fetch("https://fred.stlouisfed.org/graph/fredgraph.csv?id=DGS10")
    assert calls==[60,60,60]


@pytest.mark.parametrize("case,syms",[
    ("yahoo429", "SPX NDX RTY N225 HSI KOSPI NIFTY TAIEX ASX200 SX5E FTSE".split()),
    ("fredtimeout","VIX VXN OVX WTI BRENT US2Y US5Y US10Y US30Y".split()),
    ("gold403",["XAUUSD"]),("cnh_exception",["USDCNH"]),
])
def test_failed_source_carries_previous_stats(tmp_path,case,syms):
    for symbol in syms:
        clock=Clock();hits=[]
        def fake(req,timeout):
            hits.append(timeout)
            if case in {"yahoo429","gold403"}:
                return retry_http(429 if case=="yahoo429" else 403)(req,timeout)
            raise TimeoutError("FRED simulated 60s") if case=="fredtimeout" else RuntimeError("CNH parser raised")
        http=Transport(fake,clock.now,clock.sleep)
        previous={"symbol":symbol,"first_date":"2005-01-03","last_date":"2026-11-27","provider":"prior pub"}
        info={"name":symbol,"symbol":symbol,"provider":"source","asset_class":"fx"}
        def issue(start,end):
            url={"yahoo429":"https://query1.finance.yahoo.com/v8/finance/chart/test",
                 "fredtimeout":"https://fred.stlouisfed.org/graph/fredgraph.csv?id=test",
                 "gold403":"https://api.investing.com/api/financialdata/historical/68",
                 "cnh_exception":"https://www.dukascopy.com/datafeed/USDCNH"}[case]
            return http.fetch(url)
        # No private raw survived: preserve published stats, lineage and genuine date.
        row=cache.refresh_one(tmp_path,symbol,date(2026,12,1),issue,info)
        combined=collect.merge_previous(row,previous)
        assert combined["status"]=="previous_stats" and combined["last_date"]=="2026-11-27" and combined["stale"]
        # Cached raw survives: feed exception returns naturally and leaves actual prior series byte-identical.
        cache.refresh_one(tmp_path,symbol,date(2026,11,27),lambda a,b:{"2026-11-27":1},info)
        old=(tmp_path/"series"/(symbol+".csv")).read_bytes()
        row=cache.refresh_one(tmp_path,symbol,date(2026,12,1),issue,info)
        assert row["status"]=="carried" and row["last_date"]=="2026-11-27"
        assert old==(tmp_path/"series"/(symbol+".csv")).read_bytes()
        assert row["error"] and hits


def test_observed_session_warm_refresh_and_gap_flag(tmp_path):
    d=date(2026,11,2);values={}
    for n in range(50):
        t=d+timedelta(days=n)
        if t.weekday()<5 and t!=date(2026,11,26):values[str(t)]=5.
    info={"symbol":"X","name":"X","provider":"unit"}
    cache.refresh_one(tmp_path,"X",date(2026,11,27),lambda s,e:values,info)
    seen=[]
    cache.refresh_one(tmp_path,"X",date(2026,11,30),lambda s,e:(seen.append(s),values)[1],info)
    assert len([k for k in values if str(seen[0])<=k<="2026-11-30"])==15
    row=cache.refresh_one(tmp_path,"X",date(2027,1,15),lambda s,e:{str(e):6.},info)
    assert row["incomplete_history"] and row["backfill_gap"]


def test_ny_close_dst_and_weekend():
    import struct,lzma
    from datetime import datetime,timezone
    from hybrid.cnh import ny_close
    def sample(year,month,day,hours):
        from calendar import monthrange
        records=b"".join(struct.pack(">5If",i*3600,700000,700000+i%24,699990,700100,
                         5 if (i//24+1==day and i%24 in hours) else 0)
                         for i in range(24*monthrange(year,month)[1]))
        return ny_close(year,month,lzma.compress(records))
    assert sample(2026,7,1,[19,20,21])=={"2026-07-01":7.0002}
    assert sample(2026,12,1,[19,20,21])=={"2026-12-01":7.00021}
    assert sample(2026,7,4,[19,20,21])=={}


def test_corrupt_chart_replaced_by_native_month(tmp_path):
    from hybrid.cnh import reconcile_chart
    path=tmp_path/"cnh_months"
    path.mkdir()
    (path/"2025-12.csv").write_text("2025-12-15,7.04281\n2025-12-16,7.03555\n2025-12-23,7.01\n")
    sample={"2025-11-25":7.05,"2025-11-26":7.05,"2025-11-28":7.05,
            "2025-12-15":60.373,"2025-12-16":58.838}
    repaired=reconcile_chart(tmp_path,sample,date(2025,11,1),date(2025,12,31))
    assert repaired["2025-12-15"]==7.04281
    assert repaired["2025-12-23"]==7.01
    assert repaired["2025-11-28"]==7.05


def test_host_cooldown_does_not_block_fallback():
    clock=Clock();attempts=[]
    def opener(req,timeout):
        attempts.append(req.host)
        if req.host=="fred.stlouisfed.org":raise TimeoutError("host down")
        return io.BytesIO(b"fallback")
    client=Transport(opener,clock.now,clock.sleep)
    with pytest.raises(TimeoutError):client.fetch("https://fred.stlouisfed.org/one")
    with pytest.raises(RuntimeError,match="cooling down"):client.fetch("https://fred.stlouisfed.org/two")
    assert client.fetch("https://home.treasury.gov/chart")==b"fallback"
    assert attempts.count("fred.stlouisfed.org")==3


def test_fred_gets_plain_user_agent():
    from hybrid.transport import Transport
    seen = {}
    class Resp:
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def read(self): return b"ok"
    def opener(request, timeout):
        seen[request.full_url.split("/")[2]] = request.get_header("User-agent")
        return Resp()
    t = Transport(opener=opener)
    t.fetch("https://fred.stlouisfed.org/graph/fredgraph.csv?id=DEXUSEU")
    t.fetch("https://www.federalreserve.gov/releases/h10/current/")
    assert seen["fred.stlouisfed.org"].startswith("python-requests/")
    assert seen["www.federalreserve.gov"].startswith("Mozilla/")


@pytest.mark.parametrize("failure", [http.client.IncompleteRead(b"a45([", 200),
                                     http.client.BadStatusLine("malformed response")])
@pytest.mark.parametrize("recovers", [True, False])
def test_protocol_error_retries_before_any_cache_write(tmp_path, monkeypatch, failure, recovers):
    import gzip
    from technicals import feeds

    clock, attempts = Clock(), []
    class BrokenResponse(io.BytesIO):
        def read(self):
            raise failure

    def open_reply(request, timeout):
        attempts.append(clock.now())
        if len(attempts) == 2 and recovers:
            return io.BytesIO(b"a45([]);")
        return BrokenResponse()

    monkeypatch.setattr(feeds.transport, "SHARED", Transport(open_reply, clock.now, clock.sleep))
    path = tmp_path / "raw" / "duka" / "EURUSD" / "warm.json.gz"
    old = b"a45([[0,1,2,1,2,1]]);"
    feeds.rawsave(path, old)
    initial = path.read_bytes()
    url = feeds.source_bars.DUKA + "instrument=EUR%2FUSD"
    if recovers:
        assert feeds.fetch(url, path) == b"a45([]);"
        assert gzip.decompress(path.read_bytes()) == b"a45([]);"
        assert attempts == [0, 1]
    else:
        with pytest.raises(OSError, match="after 3 attempts") as err:
            feeds.fetch(url, path)
        assert err.value.__cause__ is failure
        assert attempts == [0, 1, 3]
        assert path.read_bytes() == initial
        assert list(path.parent.iterdir()) == [path]
