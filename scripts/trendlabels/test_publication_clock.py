"""TL1 acquisition, session and public-boundary fixtures. Network free."""
import datetime as dt
import json
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).parent))
import trendlabels as tl  # noqa: E402


ASSETS = {a["id"]: a for a in tl.ASSETS}
END = dt.datetime.fromisoformat("2026-12-14T22:00:00+00:00")  # incident close
DAY = END.date()
HOUR = dt.timedelta(hours=1)


def reply(sym, timestamps, interval="1h"):
    prices = list(range(10, len(timestamps) + 10))
    values = {"open": prices, "high": [x + 1 for x in prices],
              "low": [x - 1 for x in prices], "close": prices}
    value = dict(meta=dict(symbol=sym, exchangeTimezoneName=tl.NY.key, dataGranularity=interval),
                 timestamp=[int(t.timestamp()) for t in timestamps], indicators=dict(quote=[values]))
    return value


def encode(obj):
    return json.dumps({"chart": {"result": [obj]}}).encode()


def test_observed_fx_cut_does_not_include_the_closed_weekend_or_the_next_hour(monkeypatch):
    sym = ASSETS["EURUSD"]["sym"]
    hours = [END - HOUR * k for k in (72, 25, 24, 2, 1, 0)]
    wire = reply(sym, hours)
    monkeypatch.setattr(tl, "http", lambda _: encode(wire))
    assert not tl.yahoo_fx_ny(sym, END - dt.timedelta(seconds=1))[0]
    bars, _ = tl.yahoo_fx_ny(sym, END)
    assert bars == [(DAY, 14, 15, 11)]
    wire = reply(sym, hours[:-2])
    assert not tl.yahoo_fx_ny(sym, END)[0]
    sym = ASSETS["USDINR"]["sym"]
    wire = reply(sym, hours[:-2])
    bars, meta = tl.yahoo_fx_ny(sym, END)
    assert bars == [(DAY, 13, 14, 11)]
    assert "15:00 NY vs 16:00" in meta["tail_note"]


@pytest.mark.parametrize("symbol,hours", [("DXY", 24), ("WTI", 23)])
def test_yahoo_reopening_live_price_never_becomes_last_close(monkeypatch, symbol, hours):
    asset = ASSETS[symbol]
    sym = asset["sym"]
    today = END.astimezone(tl.NY).replace(hour=0)
    daily = reply(sym, [today - 3 * dt.timedelta(days=1), today], "1d")
    daily["meta"]["regularMarketTime"] = int((END + HOUR).timestamp())
    daily["indicators"]["quote"][0]["close"][-1] = 999
    hourly = reply(sym, [END - HOUR * k for k in range(hours, -3, -1)])
    contract = "CLF27.NYM"
    dated = reply(contract, [END - HOUR * k for k in range(hours, -3, -1)])
    if symbol != "DXY":
        hourly["meta"].update(exchangeName="NYM", shortName="Crude Oil Jan 27")
        prev = reply(sym, [END - HOUR * (72 + k) for k in range(hours, 0, -1)])
        hourly["timestamp"] += prev["timestamp"]
        for k, v in hourly["indicators"]["quote"][0].items():
            v.extend(prev["indicators"]["quote"][0][k])
        daily["indicators"]["quote"][0]["high"][0] = 10 + hours
    # Even a bounded response can contain the first trades of the next session.
    def read(url):
        if contract in url:
            return encode(dated)
        return encode(hourly if "60m" in url else daily)
    monkeypatch.setattr(tl, "http", read)
    bars, meta = tl.yahoo_daily(sym, END + 2 * HOUR, asset)
    assert bars[-1] == (DAY, 9 + hours, 10 + hours, 9)
    assert "17:00" in meta["tail_note"]
    if symbol != "DXY":
        # A single intraday switch to the next delivery can preserve H/L and close.
        dated["indicators"]["quote"][0]["open"][5] -= 1
        bars, meta = tl.yahoo_daily(sym, END + 2 * HOUR, asset)
        assert bars[-1][0] < DAY and meta["tail_note"] == tl.UNVERIFIED
        dated["indicators"]["quote"][0]["open"][5] += 1
        daily["indicators"]["quote"][0]["high"][0] += 1
        bars, meta = tl.yahoo_daily(sym, END + 2 * HOUR, asset)
        assert bars[-1][0] < DAY and meta["tail_note"] == tl.UNVERIFIED
    assert not tl.completed_overnight(hourly, sym, DAY, END - HOUR)
    hourly["indicators"]["quote"][0]["high"][3] = None
    bars, _ = tl.yahoo_daily(sym, END + 2 * HOUR, asset)
    assert bars[-1][0] < DAY
    hourly["meta"]["symbol"] = "other"
    with pytest.raises(ValueError):
        tl.completed_overnight(hourly, sym, DAY, END + HOUR)


def test_no_inferred_delivery_or_exchange():
    meta = dict(symbol="BZ=F", exchangeName="NYM", shortName="Brent Crude Oil Last Day Financ")
    assert tl.dated_contract(meta) is None
    meta.update(symbol="SI=F", shortName="Silver Mar 27")
    assert tl.dated_contract(meta) is None
    meta["exchangeName"] = "CMX"
    assert tl.dated_contract(meta) == "SIH27.CMX"


def test_calendar_cut_and_equity_exception():
    for key in ("EURUSD", "UST10Y", "WTI"):
        assert tl.expected_session(ASSETS[key], END) == DAY
        assert tl.expected_session(ASSETS[key], END - dt.timedelta(seconds=1)) < DAY
    veterans = DAY.replace(month=11, day=11)
    assert tl.is_session(ASSETS["SPX"], veterans)
    assert not tl.is_session(ASSETS["UST10Y"], veterans)


def test_a_delayed_class_reloads_the_response_and_exposes_only_final_bars(monkeypatch):
    calls = []
    assets = [ASSETS[x] for x in ("EURUSD", "UST10Y")]
    monkeypatch.setattr(tl, "ASSETS", assets)
    monkeypatch.setattr(tl.time, "sleep", lambda _: None)

    def fetch(a, now, cache):
        calls.append(a["id"])
        assert now == END
        late = a["id"] == "UST10Y" and calls.count("UST10Y") == 1
        if a["id"] == "UST10Y":
            assert "ust" not in cache
            cache["ust"] = late
        # Include a future-dated row to exercise the common cutoff on rates.
        rows = [(DAY - dt.timedelta(days=i), 200 - i, None, None)
                for i in range(180, 2 if late else -2, -1)]
        return rows, "fixture", None

    monkeypatch.setattr(tl, "fetch", fetch)
    raw = {}
    doc = tl.public_view(tl.build(END, bars_by_id=raw, live=True))
    assert calls == ["EURUSD", "UST10Y", "UST10Y"]
    assert doc["n_stale"] == 0
    for r in doc["rows"]:
        assert r["as_of"] == doc["generated_utc"]
        assert r["last_bar_date"] == r["last_date"] == DAY.isoformat()
        assert raw[r["asset"]][-1][0] == DAY
        assert r["sessions_behind"] == 0 and not (r.keys() & set(tl.PRICE_FIELDS))
        assert all("c" not in h for h in r["history"])


def test_no_current_fx_cohort_cannot_be_hidden_by_dxy(monkeypatch):
    assets = [ASSETS[x] for x in ("EURUSD", "DXY")]
    monkeypatch.setattr(tl, "ASSETS", assets)
    monkeypatch.setattr(tl.time, "sleep", lambda _: None)
    calls = []

    def fetch(a, now, cache):
        calls.append(a["id"])
        if a["src"] == "yahoo_fx":
            raise OSError("provider body with private data")
        return [(DAY - dt.timedelta(days=i), 200 - i, None, None)
                for i in range(180, -1, -1)], "fixture", None

    monkeypatch.setattr(tl, "fetch", fetch)
    with pytest.raises(RuntimeError, match="G10 FX"):
        tl.build(END, live=True)
    assert calls.count("EURUSD") == 3 and calls.count("DXY") == 1
    assert tl.build(END)["errors"] == {"EURUSD": "OSError"}


def test_mof_history_warning_and_unparseable_modern_date(monkeypatch, capsys):
    def load(url):
        if "historical/" in url:
            raise RuntimeError("non-public detail")
        return ("Date,10Y\nNote,\n" + DAY.isoformat() + ",0\n").encode()

    monkeypatch.setattr(tl, "http", load)
    assert tl.mof(END)[-1][0] == DAY
    notice = capsys.readouterr().err
    assert "history unavailable" in notice and "non-public" not in notice
    monkeypatch.setattr(tl, "http", lambda url: f"Date,10Y\n{DAY.year}/13/32,0\n".encode())
    with pytest.raises(ValueError, match="Invalid MOF"):
        tl.mof(END)


def test_mof_does_not_retry_refused_archive(monkeypatch):
    calls = []

    def refused(url):
        calls.append(url)
        raise RuntimeError("source_blocked")

    monkeypatch.setattr(tl, "http", refused)
    with pytest.raises(RuntimeError, match="source_blocked"):
        tl.mof(END)
    assert len(calls) == 1
