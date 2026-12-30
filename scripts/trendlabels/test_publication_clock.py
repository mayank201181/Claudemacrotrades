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


def _short_day(symbol):
    """24 December: Yahoo's bars stop at 13:00 New York, its quote stays on the last trade."""
    asset, day = ASSETS[symbol], dt.date(2026, 12, 24)
    sym, at = asset["sym"], lambda h, m=0: dt.datetime.combine(day, dt.time(h, m), tl.NY)
    hourly = reply(sym, [at(18) - 24 * HOUR] + [at(9, 30) + HOUR * k for k in range(4)])
    hourly["indicators"]["quote"][0].update(open=[7, 10, 11, 12, 13], low=[6, 9, 10, 11, 12])
    hourly["meta"].update(
        currentTradingPeriod=dict(regular=dict(start=int(at(9, 30).timestamp()), end=int(at(13).timestamp()))),
        regularMarketTime=int(at(18, 4).timestamp() if symbol == "DXY" else at(13, 44).timestamp()),
        regularMarketPrice=12.5, regularMarketDayHigh=15, regularMarketDayLow=8)
    if symbol != "DXY":
        hourly["meta"].update(exchangeName="NYM", shortName="Crude Oil Feb 27")
    return asset, day, at, hourly


@pytest.mark.parametrize("symbol", ["DXY", "WTI"])
def test_an_early_close_uses_the_final_quote_only_after_the_day_ends(symbol):
    asset, day, at, hourly = _short_day(symbol)
    sym, contract = asset["sym"], "CLG27.NYM"
    leg = json.loads(json.dumps(hourly))
    leg["meta"]["symbol"] = contract

    def bar(now=at(19), leg=leg):
        return tl.checked_overnight(hourly, sym, day, now.astimezone(tl.UTC), None, lambda _: leg)
    assert bar() == ((7, 15, 6, 12.5), tl.PROVISIONAL)   # opens the evening before
    assert bar(at(17, 30))[0] is None
    if symbol != "DXY":
        assert bar(leg=dict(leg, meta=dict(leg["meta"], regularMarketPrice=12.4)))[0] is None  # another delivery
        other = json.loads(json.dumps(leg))
        other["indicators"]["quote"][0]["open"][0] = 10   # another delivery the evening before, same last trade
        assert bar(leg=other)[0] is None
    for key, value in (("regularMarketTime", int(at(18, 20).timestamp())),   # the evening reopening
                       ("regularMarketTime", int(at(12, 59).timestamp())), ("regularMarketDayHigh", 12)):
        kept = hourly["meta"][key]
        hourly["meta"][key] = value
        assert bar()[0] is None
        hourly["meta"][key] = kept
    hourly["meta"]["currentTradingPeriod"]["regular"]["end"] = int(at(23, 59).timestamp())   # a full day
    assert bar()[0] is None


def _after_the_holiday(symbol, hours):
    """Monday 28 December: the session before was the short 24 December, and the reopening was Sunday evening."""
    close = lambda d: dt.datetime(2026, 12, d, 17, tzinfo=tl.NY)
    half = [close(24) - HOUR * k for k in range(23, 17, -1)] + [close(24) - HOUR * 7.5 + HOUR * k for k in range(4)]
    return reply(symbol, half + [close(28) - HOUR * k for k in range(hours, 0, -1)]), close(28).date()


def test_the_session_after_a_half_day_is_checked_against_its_own_short_bars():
    front, day = _after_the_holiday("CL=F", 23)
    front["meta"].update(exchangeName="NYM", shortName="Crude Oil Feb 27")
    leg = json.loads(json.dumps(front))
    leg["meta"]["symbol"] = "CLG27.NYM"
    last = 19   # the tenth and final bar of 24 December

    def bar(prior=(dt.date(2026, 12, 24), last + 5, 5, last), leg=leg):
        return tl.checked_overnight(front, "CL=F", day, END + 15 * dt.timedelta(days=1), prior, lambda _: leg)
    assert bar() == ((20, 43, 19, 42), tl.PROVISIONAL)
    # The daily history closes elsewhere (silver and copper that day: another delivery), or its range is too narrow.
    for prior in ((last + 5, 5, last + 0.5), (last, 5, last), (last + 5, 10, last), (None, None, last)):
        assert bar((dt.date(2026, 12, 24), *prior)) == (None, tl.UNVERIFIED)
    for i in (0, -1):   # another delivery during the short session, or on the day itself
        other = json.loads(json.dumps(leg))
        other["indicators"]["quote"][0]["open"][i] -= 1
        assert bar(leg=other) == (None, tl.UNVERIFIED)
    # A full day whose bars merely stop early in Yahoo's feed is not a half day.
    front["timestamp"][9] = leg["timestamp"][9] = int(dt.datetime(2026, 12, 24, 15, tzinfo=tl.NY).timestamp())
    assert bar() == (None, tl.UNVERIFIED)


def test_the_dollar_index_may_reopen_an_hour_later_after_a_holiday():
    hourly, day = _after_the_holiday("DX-Y.NYB", 24)
    quote = hourly["indicators"]["quote"][0]
    now = END + 15 * dt.timedelta(days=1)
    first = len(quote["open"]) - 24
    for k in quote:
        quote[k][first] = None
    assert tl.completed_overnight(hourly, "DX-Y.NYB", day, now) == (21, 44, 20, 43)
    quote["open"][first] = 20   # a half-filled hour is still refused
    assert tl.completed_overnight(hourly, "DX-Y.NYB", day, now) is None
    for k in quote:
        quote[k][first], quote[k][first + 1] = 20, None   # any other missing hour too
    assert tl.completed_overnight(hourly, "DX-Y.NYB", day, now) is None


def _cash_day(symbol, closed, quote, end):
    tz = tl.ZoneInfo(ASSETS[symbol]["tz"])
    day = dt.date(2026, 12, 24)
    at = lambda t: int(dt.datetime.combine(day, dt.time.fromisoformat(t), tz).timestamp())
    daily = reply(ASSETS[symbol]["sym"], [dt.datetime.combine(day, dt.time(9), tz)], "1d")
    daily["indicators"]["quote"][0].update(close=[None], high=[15], low=[8])
    daily["meta"].update(exchangeTimezoneName=tz.key, regularMarketTime=at(quote), regularMarketPrice=12.5,
                         regularMarketDayHigh=15, regularMarketDayLow=8,
                         currentTradingPeriod=dict(regular=dict(start=at("09:00"), end=at(end))))
    return day, dt.datetime.fromtimestamp(at(closed), tl.UTC), daily


def test_a_hong_kong_half_day_keeps_its_close(monkeypatch):
    day, now, daily = _cash_day("HSI", "20:00", "12:09", "12:06")
    monkeypatch.setattr(tl, "http", lambda *a, **k: encode(daily))
    assert tl.yahoo_daily("^HSI", now, ASSETS["HSI"])[0] == [(day, 12.5, 15, 8)]
    day, now, daily = _cash_day("HSI", "20:00", "12:09", "16:06")   # a full day whose quote stopped at noon
    assert not tl.yahoo_daily("^HSI", now, ASSETS["HSI"])[0]


def test_the_nikkei_close_comes_from_its_own_file(monkeypatch):
    day, now, daily = _cash_day("NKY", "20:00", "09:30", "15:30")
    files = {"nikkei": b"Date of Data,Close\n2026/12/24,12.25\nNote,\n"}

    def read(url, **k):
        return files["nikkei"] if "nikkei.co.jp" in url else encode(daily)
    monkeypatch.setattr(tl, "http", read)
    assert tl.yahoo_daily("^N225", now, ASSETS["NKY"])[0] == [(day, 12.25, 15, 8)]
    files["nikkei"] = b"moved"
    assert not tl.yahoo_daily("^N225", now, ASSETS["NKY"])[0]


@pytest.mark.parametrize("name,zone,minute,hours,expected", [
    ("HSI", "Asia/Hong_Kong", 30, 7, (16.02, 17, 9)),
    ("KOSPI", "Asia/Seoul", 0, 6, (15.02, None, None)),   # no bar for the last half hour: the close alone
])
def test_an_asian_close_survives_the_next_open(monkeypatch, name, zone, minute, hours, expected):
    asset, tz = ASSETS[name], tl.ZoneInfo(zone)
    sym, day, live = asset["sym"], dt.date(2026, 12, 28), dt.date(2026, 12, 29)
    at = lambda d, h, m=minute: dt.datetime.combine(d, dt.time(h, m), tz)
    daily = reply(sym, [at(dt.date(2026, 12, 24), 9), at(day, 9), at(live, 9)], "1d")
    for v in daily["indicators"]["quote"][0].values():
        v[1] = None
    today = reply(sym, [at(live, 9)], "1d")
    earlier = [d for n in range(20, 1, -1) if (d := day - dt.timedelta(days=n)).weekday() < 5]
    before = hours * len(earlier)
    hourly = reply(sym, [at(d, 9 + h) for d in [*earlier, day] for h in range(hours)] + [at(live, 9)])
    quotes = hourly["indicators"]["quote"][0]
    for key in ("high", "low", "close"):   # the day's closes run from 10 up
        quotes[key][before:] = [x - before for x in quotes[key][before:]]
    for r in (daily, today, hourly):
        r["meta"].update(exchangeTimezoneName=tz.key, regularMarketTime=int(at(live, 9, 53).timestamp()))
    monkeypatch.setattr(tl, "http", lambda url: encode(
        hourly if "60m" in url else today if "range=1d" in url else daily))

    def last(previous):
        today["meta"]["chartPreviousClose"] = previous
        return tl.yahoo_daily(sym, at(live, 9, 55).astimezone(tl.UTC), asset)[0][-1]
    close = expected[0]
    assert last(close) == (day, *expected)
    assert last(close + 1)[0] < day   # another session's close
    for v in hourly["indicators"]["quote"][0].values():   # an hour is missing: no range for that day
        v[before + 2] = None
    assert last(close) == (day, close, None, None)
    for v in hourly["indicators"]["quote"][0].values():   # the bars stop well before the close
        v[before + hours - 1] = v[before + hours - 2] = None
    assert last(hours + 7)[0] < day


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
    out = tl.build(END, live=True)
    assert "G10 FX" in out["late_cohorts"]
    assert calls.count("EURUSD") == 3 and calls.count("DXY") == 1
    assert tl.build(END)["errors"] == {"EURUSD": "OSError"}


def test_one_absent_pair_is_retried_on_every_pass(monkeypatch):
    monkeypatch.setattr(tl, "ASSETS", [ASSETS[x] for x in ("EURUSD", "USDCHF")])
    monkeypatch.setattr(tl.time, "sleep", lambda _: None)
    calls = []

    def fetch(a, now, cache):
        calls.append(a["id"])
        if a["id"] == "USDCHF" and calls.count("USDCHF") < 3:
            raise ValueError("Unexpected FX instrument or cadence")
        return [(DAY - dt.timedelta(days=i), 200 - i, None, None) for i in range(180, -1, -1)], "fixture", None

    monkeypatch.setattr(tl, "fetch", fetch)
    out = tl.build(END, live=True)
    assert not out["errors"] and out["n_rows"] == 2 and calls.count("EURUSD") == 1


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
