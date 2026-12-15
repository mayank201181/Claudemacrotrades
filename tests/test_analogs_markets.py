"""Synthetic and offline tests for completed closes. No recorded market levels."""
from hashlib import sha256
import gzip
import json
from urllib.error import HTTPError

import numpy as np
import pandas as pd
import pytest

from analogs import markets as m


SEED = 20261215
DAY = pd.Timestamp(str(SEED))
NY = "America/New_York"
CLOSE = (DAY + pd.Timedelta(hours=16)).tz_localize(NY).tz_convert("UTC")
TICK = pd.Timedelta(seconds=1)


def test_universe_and_clocks():
    assert list(m.MARKETS)[:6] == ["SPX", "NDX", "VIX", "DXY", "BRENT", "GOLD"]
    assert all(k in m.MARKETS for k in "NKY HYG LQD KOSPI SOX BKX NATGAS SILVER_FUT BTCUSD XLK XLU".split())
    assert m.MARKETS["DXY"][0] == "DX-Y.NYB"
    assert all(not ticker.endswith("=X") for ticker, *_ in m.MARKETS.values())
    for sym, zone, minute in (("SPX", NY, 960), ("VIX", NY, 1020), ("WTI", NY, 1020),
                              ("DXY", NY, 1020), ("NKY", "Asia/Tokyo", 930)):
        local = (DAY+pd.Timedelta(minutes=minute)).tz_localize(zone)
        assert m.expected(sym, local-TICK) < DAY.date().isoformat()
        assert m.expected(sym, local) == DAY.date().isoformat()
    cal = m._calendar("XNYS", DAY.year)
    dates = pd.bdate_range(DAY-pd.Timedelta(days=100), DAY)
    holiday = dates.difference(cal.sessions)[-1]
    now = (holiday+pd.Timedelta(hours=18)).tz_localize(NY)
    assert m.expected("SPX", now) == str(cal.date_to_session(holiday, direction="previous").date())
    sunday = pd.offsets.Week(weekday=6).rollforward(DAY).tz_localize("UTC")
    assert m.expected("BTCUSD", sunday) == str((sunday-pd.Timedelta(days=1)).date())
    assert m.expected("SPX", sunday) == str((sunday-pd.Timedelta(days=2)).date())
    year_end = (DAY+pd.offsets.YearEnd()).tz_localize("Europe/Berlin")+pd.Timedelta(hours=20)
    assert m.expected("DAX", year_end) == str(m._calendar("XETR", DAY.year).last_session.date())


def chart(ticker, kind):
    dates = pd.bdate_range(end=DAY, periods=5).tz_localize(NY)
    stamp = [int(t.timestamp()) for t in dates]
    closes = np.random.default_rng(SEED).uniform(1, 2, len(stamp)).tolist()
    meta = dict(dataGranularity="1d", symbol=ticker, instrumentType=kind, exchangeTimezoneName=NY,
                regularMarketTime=int(CLOSE.timestamp()))
    result = dict(meta=meta, timestamp=stamp, indicators={"quote":[dict(close=closes)]})
    return result


def test_year_rollover_with_exhausted_exchange_calendar(monkeypatch):
    # Some calendars stop at December even while post-publication aging
    # schedules must extend into January.
    monkeypatch.setattr(m, "_calendar", lambda *unused: None)
    new_year = pd.Timestamp(year=DAY.year+1, month=1, day=1)
    for market in ("SHCOMP", "STI"):
        zone = m.VENUES[m.MARKETS[market][1]][2]
        after = (new_year+pd.Timedelta(hours=20)).tz_localize(zone)
        assert m.expected(market, after) < new_year.date().isoformat()
        first = pd.offsets.BDay().rollforward(new_year+pd.Timedelta(days=3))
        close = m._bell(market, first)
        assert m.expected(market, close-TICK) < str(first.date())
        assert m.expected(market, close) == str(first.date())


def receipt(tmp, key, result, seen):
    folder = tmp/"markets"
    folder.mkdir(exist_ok=True)
    start = pd.Timestamp(year=1900, month=1, day=1, tz="UTC")
    end = CLOSE.normalize()+pd.Timedelta(days=1)
    url = m._YAHOO+f"%5EGSPC?interval=1d&period1={int(start.timestamp())}&period2={int(end.timestamp())}"
    body = json.dumps({"chart":{"result":[result]}}).encode()
    (folder/(key+".gz")).write_bytes(gzip.compress(body))
    (folder/(key+".json")).write_text(json.dumps(dict(
        url=url, fetched=seen.isoformat(), sha256=sha256(body).hexdigest())))


def test_frozen_capture_never_matures_or_impersonates_other_market(tmp_path, monkeypatch):
    monkeypatch.setattr(m, "MARKETS", {k:m.MARKETS[k] for k in ["SPX","NDX"]})
    monkeypatch.setattr(m.transport, "get_bytes", lambda *a, **kw: pytest.fail("Unexpected HTTP request"))
    raw = chart("^GSPC", "INDEX")
    receipt(tmp_path, "SPX", raw, CLOSE-TICK)
    snapshot = m.collect(tmp_path, CLOSE+TICK, offline=True)
    s = snapshot["SPX"]["series"]
    assert s.index[-1] < pd.Timestamp(snapshot["SPX"]["expected"])
    assert s.index.tz is None and s.index.is_unique and s.index.is_monotonic_increasing
    assert snapshot["NDX"]["series"].empty and snapshot["NDX"]["issue"]
    raw["meta"]["regularMarketTime"] = int((CLOSE-pd.Timedelta(minutes=10)).timestamp())
    receipt(tmp_path, "SPX", raw, CLOSE+TICK)
    assert m.collect(tmp_path, CLOSE+TICK, offline=True)["SPX"]["series"].index[-1] < DAY
    raw["meta"]["regularMarketTime"] = int(CLOSE.timestamp())
    receipt(tmp_path, "SPX", raw, CLOSE+TICK)
    assert m.collect(tmp_path, CLOSE+TICK, offline=True)["SPX"]["series"].index[-1] == DAY
    raw["meta"]["symbol"] = "^NDX"
    receipt(tmp_path, "SPX", raw, CLOSE+TICK)
    assert m.collect(tmp_path, CLOSE+TICK, offline=True)["SPX"]["series"].empty
    (tmp_path/"markets/SPX.gz").write_bytes(gzip.compress(b"changed"))
    with pytest.raises(ValueError):
        m._Archive(tmp_path, True).get("SPX", json.loads((tmp_path/"markets/SPX.json").read_text())["url"])


def test_refusal_ends_chart_requests(tmp_path, monkeypatch):
    calls = []

    def denied(request, **kwargs):
        calls.append(request.full_url)
        raise HTTPError(request.full_url, 403, "refused", {}, None)

    monkeypatch.setattr(m.transport, "SHARED", m.transport.Transport(opener=denied))
    monkeypatch.setattr(m, "MARKETS", {k:m.MARKETS[k] for k in ("SPX", "NDX")})
    result = m.collect(tmp_path, CLOSE)
    assert len(calls) == 1
    assert all(v["series"].empty and v["issue"] for v in result.values())


def test_overnight_candle_excluded_and_prior_settlement_checked(monkeypatch):
    seen = CLOSE+pd.Timedelta(hours=3)
    raw = chart("BZ=F", "FUTURE")

    class Response:
        def get(self, *_):
            return json.dumps({"chart":{"result":[raw]}}).encode(), seen

    frame, _, _ = m._chart(Response(), "BRENT", seen)
    assert frame.index.max() < DAY
    target = frame.close.iat[-1]
    stamp = DAY+pd.Timedelta(minutes=m._SETTLE["BRENT"]-1)
    window = pd.DataFrame({"high":[target*1.01], "low":[target*.99]}, index=[stamp])
    quote = dict(regularMarketTime=int(seen.timestamp()), exchangeTimezoneName=NY,
                 previousClose=target, regularMarketPrice=2*target, fulldayPrice=2*target,
                 fulldayChange=target)
    monkeypatch.setattr(m, "_chart", lambda *args: (window, quote, seen))
    assert m._endpoint(None, "BRENT", DAY, seen) == target
    quote["previousClose"] *= 2
    with pytest.raises(ValueError):
        m._endpoint(None, "BRENT", DAY, seen)


def test_weekend_daily_close_is_kept_without_live_substitution():
    friday = pd.offsets.Week(weekday=4).rollback(DAY)
    sunday = (friday+pd.Timedelta(days=2, hours=8)).tz_localize("UTC")
    raw = chart("BZ=F", "FUTURE")

    class Weekend:
        def get(self, key, _):
            assert key == "BRENT"
            return json.dumps({"chart":{"result":[raw]}}).encode(), sunday

    assert m.expected("BRENT", sunday) == str(friday.date())
    daily = m._one(Weekend(), "BRENT", friday, sunday)[0]
    assert daily.index[-1] == friday
    assert daily.iat[-1] == raw["indicators"]["quote"][0]["close"][-3]


def test_no_repeated_fills_or_wrong_fund_scale():
    prices = np.arange(1., 7.)
    dates = pd.bdate_range(end=DAY, periods=len(prices))
    prices[:3] = prices[0]
    prices[-1] *= -1
    frame = pd.DataFrame({"close": prices}, index=dates)
    assert m._clean(frame, "WTI").index.equals(dates.delete(2))
    assert m._clean(frame, "COPPER").index.equals(dates.delete([2,5]))
    series = pd.Series(np.ones(len(dates)), index=dates)
    series.iloc[-2:] /= 2
    event = dict(date=int(dates[-2].tz_localize(NY).timestamp()), numerator=2, denominator=1)
    with pytest.raises(ValueError, match="split"):
        m._fund_prices(None, series, {"split": event}, NY, "XLK")


@pytest.mark.parametrize("symbol", ["WTI", "NATGAS"])
def test_causal_curve_links_and_withheld_switch(symbol):
    dates = pd.bdate_range(end=DAY, periods=500)
    rolls = m._rolls(symbol, dates)
    i, j = [dates.searchsorted(d, side="right") for d in rolls[-4:-2]]
    v = np.random.default_rng(SEED).uniform(1, 2, len(dates))
    if symbol == "WTI":
        v[i-5] *= -1
    x = pd.DataFrame({"close":v, "open":v*.98}, index=dates)
    official = pd.DataFrame({"f1":v, "f2":v*1.02}, index=dates).iloc[:i+1]
    s = m._linked(symbol, x, official, DAY)
    assert np.isclose(s.iat[i]/s.iat[i-1], v[i]/official.f2.iat[i-1])
    assert np.isclose(s.iat[j]/s.iat[j-1], v[j]/x.open.iat[j])
    assert np.array_equal(np.sign(s), np.sign(v))
    edge = x.iloc[:j+1].copy()
    edge.loc[dates[j], "open"] = np.nan
    held = m._linked(symbol, edge, official, DAY)
    assert held.index[-1] == dates[j-1]
    pd.testing.assert_series_equal(held, s.loc[:dates[j-1]])
