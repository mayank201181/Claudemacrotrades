"""Exercise production adapter routing and parsers with short, synthetic provider responses."""
from datetime import date, timedelta
import csv
import io
import json
from urllib.error import HTTPError

import pytest

from hybrid import cache, market_sources as markets


END=date(2026,12,1)
DAYS=[date(2026,11,24),date(2026,11,25),date(2026,11,27),date(2026,11,30),END]


def document(header,rows):
    stream=io.StringIO()
    writer=csv.writer(stream,lineterminator="\n")
    writer.writerow(header)
    writer.writerows(rows)
    return stream.getvalue().encode()


def exercise(tmp_path, monkeypatch, symbol, fake):
    old={(date(2026,11,1)+timedelta(days=i)).isoformat():2.0 for i in range(25)}
    cache.store_series(tmp_path,symbol,old)
    calls=[]
    def recording(url,**kwargs):
        calls.append(url)
        return fake(url,**kwargs)
    monkeypatch.setattr(markets.transport,"get_bytes",recording)
    result=markets.collect_symbol(tmp_path,symbol,END)
    assert result["status"]=="ok",result
    assert result["last_date"]==str(END)
    assert cache.read_prices(tmp_path,symbol)[str(END)]==3.0
    assert cache.read_prices(tmp_path,symbol)["2026-11-01"]==2.0
    return calls,result


@pytest.mark.parametrize("symbol",["SPX","TLT"])
def test_yahoo_429_uses_matching_investing_instrument(tmp_path,monkeypatch,symbol):
    def fake(url,**kwargs):
        if markets.YAHOO in url:
            raise HTTPError(url,429,"test rate limit",None,None)
        assert markets.INVESTING in url
        return json.dumps({"data":[{"rowDateTimestamp":d.isoformat()+"T00:00:00Z","last_closeRaw":3} for d in DAYS]}).encode()
    calls,r=exercise(tmp_path,monkeypatch,symbol,fake)
    assert len(calls)==2 and r["provider"]=="Investing.com" and "429" in r["fallback_errors"][0]


@pytest.mark.parametrize("symbol",["US2Y","VIX"])
def test_official_yields_and_vol_refresh_when_fred_times_out(tmp_path,monkeypatch,symbol):
    def fake(url,**kwargs):
        if "fred.stlouisfed.org" in url:raise TimeoutError("simulated FRED timeout")
        if symbol=="US2Y":
            assert markets.TREASURY in url
            return document(["Date","2 Yr"],[(d.strftime("%m/%d/%Y"),3) for d in DAYS])
        assert "cdn.cboe.com" in url
        return document(["DATE","OPEN","HIGH","LOW","CLOSE"],[(d.strftime("%m/%d/%Y"),3,3,3,3) for d in DAYS])
    calls,r=exercise(tmp_path,monkeypatch,symbol,fake)
    assert len(calls)==1 and r["provider"] in ("US Treasury","Cboe")


@pytest.mark.parametrize("symbol,code", [("US2Y","DGS2"),("VIX","VIXCLS")])
def test_fred_takes_over_if_publisher_is_unavailable(tmp_path,monkeypatch,symbol,code):
    def fake(url,**kwargs):
        if "fred.stlouisfed.org" not in url:raise OSError("publisher test outage")
        assert kwargs["timeout"]==60
        return document(["observation_date",code],[(d.isoformat(),3) for d in DAYS])
    calls,r=exercise(tmp_path,monkeypatch,symbol,fake)
    assert r["provider"]=="FRED" and len(calls)==2


@pytest.mark.parametrize("symbol",["WTI","BRENT","NATGAS"])
def test_fred_timeout_reaches_physical_eia_workbook(tmp_path,monkeypatch,symbol):
    import xlrd
    from types import SimpleNamespace
    def fake(url,**kwargs):
        if "fred.stlouisfed.org" in url:raise TimeoutError("simulated FRED timeout")
        assert "eia.gov/dnav/" in url
        return b"synthetic workbook"
    # Workbook contents stand in for a tiny BIFF sheet; production code still selects
    # EIA endpoints, parses the appropriate xlrd cell types and maps serial dates.
    def open_fixture(*, file_contents):
        assert file_contents==b"synthetic workbook"
        def col(i):
            if i==0:return [SimpleNamespace(ctype=xlrd.XL_CELL_DATE,value=(d-date(1899,12,30)).days) for d in DAYS]
            return [SimpleNamespace(ctype=xlrd.XL_CELL_NUMBER,value=3) for d in DAYS]
        def read_sheet(name):
            assert name=="Data 1"
            return SimpleNamespace(col=col)
        return SimpleNamespace(datemode=0,sheet_by_name=read_sheet)
    monkeypatch.setattr(xlrd,"open_workbook",open_fixture)
    calls,r=exercise(tmp_path,monkeypatch,symbol,fake)
    assert len(calls)==2 and r["provider"]=="US Energy Information Administration"


def test_gold_403_uses_stooq_when_both_vendor_endpoints_fail(tmp_path,monkeypatch):
    def fake(url,**kwargs):
        if "investing.com" in url:raise HTTPError(url,403,"simulated gold block",None,None)
        assert "stooq.com" in url and "xauusd" in url
        return document(["Date","Close"],[(d.isoformat(),3) for d in DAYS])
    calls,r=exercise(tmp_path,monkeypatch,"XAUUSD",fake)
    assert len(calls)==3 and r["provider"]=="Stooq" and len(r["fallback_errors"])==2


def test_treasury_archive_and_current_headers_share_the_same_tenor(monkeypatch):
    def fake(url,**kwargs):
        if "1990-2023" in url:
            return b"date,2 yr\n12/29/2023,3.5\n"
        assert "2024.csv" in url
        return b"Date,2 Yr\n01/02/2024,3.6\n"
    monkeypatch.setattr(markets.transport,"get_bytes",fake)
    rows,_=markets._treasury("US2Y",date(2023,12,29),date(2024,1,2))
    assert rows=={"2023-12-29":3.5,"2024-01-02":3.6}


def test_reviewed_move_carry_is_removed_from_existing_cache_if_correction_unavailable(tmp_path,monkeypatch):
    day=markets.MOVE_REVIEW_DATE
    cache.store_series(tmp_path,"MOVE",{"2023-03-14":3.0,day:3.0,"2023-03-16":4.0})
    def unavailable(url,**kwargs):
        raise OSError("document unavailable")
    monkeypatch.setattr(markets.transport,"get_bytes",unavailable)
    state={"first_date":"2023-03-14","last_date":"2023-03-16","refresh_start":"2023-03-01"}
    result=markets._correct_move(tmp_path,END,state,{})
    assert day not in cache.read_prices(tmp_path,"MOVE")
    assert "unavailable" in result["historical_quarantine_error"]


def test_index_prefix_is_rejected_when_vendor_benchmarks_disagree(monkeypatch):
    start=date(2005,1,1)
    original={(date(2007,4,1)+timedelta(days=i)).isoformat():100.0 for i in range(60)}
    bogus={k:v*1.01 for k,v in original.items()}
    bogus["2005-01-03"]=90.0
    monkeypatch.setattr(markets,"_investing",lambda *args:(bogus,{"url":"test"}))
    meta={"provider":"Yahoo Finance"}
    markets._index_prefix("SX5E",original,start,meta)
    assert "2005-01-03" not in original and meta["history_extension_pending"]


def test_spread_dates_follow_the_current_intersection_even_after_a_withdrawal(tmp_path):
    legs = ("US10Y", "US2Y")
    state = {leg: {"stale": False} for leg in legs}
    cutoff = date(2026, 12, 4)
    for leg, levels in zip(legs, [(3., 4.), (1., 2.)]):
        cache.store_series(tmp_path, leg, dict(zip(("2026-12-03", "2026-12-04"), levels)))
    make = lambda: markets.collect_spread(tmp_path, "US2Y10Y", legs, cutoff, state)
    assert make()["last_date"] == "2026-12-04"

    cache.store_series(tmp_path, "US2Y", {"2026-12-03": 1., "2026-12-07": 2.})
    assert make()["last_date"] == "2026-12-03"
    assert cache.read_prices(tmp_path, "US2Y10Y") == {"2026-12-03": 2.}

    cache.store_series(tmp_path, "US2Y", {})
    missing = make()
    assert missing["status"] == "missing"
    assert cache.read_prices(tmp_path, "US2Y10Y") == {}
    from hybrid.collect import merge_previous
    assert merge_previous(missing, {"last_date": str(cutoff)})["last_date"] is None


def test_hybrid_preserves_uk_provenance_and_applies_official_revisions(tmp_path, monkeypatch):
    from hybrid import official_yields
    dates = [d.isoformat() for d in DAYS]
    early, old_tail, new_tail = "2024-11-01", dates[-2], dates[-1]
    prior = dict(provider=official_yields.BOE_FITTED, fixing="fitted curve",
                 last_date=old_tail, observation_sources={early: "fitted curve", old_tail: "fitted curve"})
    prior_dates = [(END - timedelta(days=i)).isoformat() for i in range(1, 30)]
    cache.store_series(tmp_path, "UK10Y", {early: 3., **dict.fromkeys(prior_dates, 3.)})
    cache.save_meta(tmp_path, "UK10Y", prior)
    def read(symbol, lo, hi):
        assert symbol == "UK10Y"
        return dict.fromkeys(dates, 4.), {"provider": official_yields.BOE_FITTED, "fixing": "fitted curve",
                                          "observation_sources": {new_tail: "fitted curve"}}
    monkeypatch.setattr(official_yields, "observed", read)
    result = markets.collect_symbol(tmp_path, "UK10Y", END)
    assert result["last_date"] == new_tail
    assert result["observation_sources"] == {early: "fitted curve", new_tail: "fitted curve"}
    assert cache.read_prices(tmp_path, "UK10Y")[old_tail] == 4.
