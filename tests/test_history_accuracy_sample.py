"""Synthetic in-memory sessions. No public feed, private store or cache access."""
from copy import deepcopy
from datetime import date, datetime, time, timedelta
import json
from urllib.error import HTTPError
from urllib.parse import parse_qs, unquote, urlsplit
from zoneinfo import ZoneInfo

import pytest

from history import accuracy_sample as sample
from history.accuracy import Book

TODAY = date(2026, 12, 11)
DAY = TODAY.isoformat()


def instrument(key, *, feed="yahoo", source="Yahoo Finance", symbol=None,
               asset="Equities", unit="price"):
    return dict(id=key, symbol=symbol or key, feed=feed, source=source,
                asset_class=asset, unit=unit)


def rates(key, **kwargs):
    return instrument(key, feed="fred", source="FRED", asset="Rates", unit="bp", **kwargs)


def ledger(*specs, full=True, size=1, asof=DAY):
    dates = [(TODAY - timedelta(days=i)).isoformat() for i in reversed(range(size))]
    return Book({s["id"]: s for s in specs}, {}, {s["id"]: dict(d=dates, c=[TODAY.day] * size)
                                                  for s in specs}, full=full, asof=asof)


def yahoo(code, value, *, stamp=None, hourly=False):
    meta = dict(symbol=code, exchangeTimezoneName="UTC", dataGranularity="1h" if hourly else "1d",
                instrumentType="CURRENCY" if hourly else "INDEX")
    quote = dict(close=[value])
    stamp = stamp or int(datetime.fromisoformat(DAY + "T12:00:00+00:00").timestamp())
    return json.dumps({"chart": {"result": [
        dict(meta=meta, timestamp=[stamp], indicators=dict(quote=[quote]))]}}).encode()


def test_seeded_without_replacement_and_fresh_on_every_run():
    pool = [instrument(f"Q{i}") for i in range(35)]
    first, other = ledger(*pool), ledger(*reversed(pool))
    order = lambda book: [item[0] for item in sample._candidates(book)]
    assert order(first) == order(other)
    assert order(first) != order(ledger(*pool, asof="2026-12-12"))
    calls = []

    def fresh(url, *, timeout):
        assert timeout <= 16 and url.startswith("https://query1.finance.yahoo.com/")
        symbol = unquote(urlsplit(url).path.split("/")[-1])
        calls.append(symbol)
        return yahoo(symbol, TODAY.day)

    sample.run(first, fetch=fresh)
    sample.run(other, fetch=fresh)
    assert len(calls) == 40 and set(calls[:20]) == set(calls[20:]) == set(order(first)[:20])
    assert all(r[sample.CODE]["status"] == "pass" for r in first.results().values())


def test_skip_missing_or_wrong_symbol_but_do_not_replace_a_disagreement():
    pool = [instrument(f"Q{i}") for i in range(25)]
    book = ledger(*pool)
    draws = [s[0] for s in sample._candidates(book)]

    def fetch(url, **_):
        code = urlsplit(url).path.split("/")[-1]
        if code == draws[0]:
            raise TimeoutError
        if code == draws[1]:
            return yahoo("WRONG", TODAY.day)
        return yahoo(code, TODAY.day + int(code == draws[2]))

    sample.run(book, fetch=fetch)
    rows = book.results()
    assert len(rows) == 22
    assert [rows[k][sample.CODE]["status"] for k in draws[:3]] == ["skip", "skip", "fail"]
    assert rows[draws[2]][sample.CODE]["unit"] == "%"
    assert rows[draws[2]][sample.CODE]["failures"] == 1


@pytest.mark.parametrize("classify", ["investing", "source_blocked", "dtcc", "sdr", "cross"])
def test_no_fallback_or_untrusted_source_links(classify):
    item = instrument("SPX", feed=classify, symbol="^GSPC")
    item.update(source_url="https://example.invalid", second_feed="investing")
    book = ledger(item)
    calls = []
    sample.add_references(book, fetch=lambda *a, **k: calls.append(a))
    sample.run(book, fetch=lambda *a, **k: calls.append(a))
    assert not calls


def test_fx_uses_exact_pre_cut_ny_hour():
    key = "USDBRL"
    for day, utc in (("2026-07-10", 20), ("2026-12-11", 21)):
        spec = instrument(key, feed="nyhour", asset="FX", symbol=key + "=X")
        url, parse = sample._primary(key, spec, day)
        hour = int(datetime.combine(date.fromisoformat(day), time(utc), ZoneInfo("UTC")).timestamp())
        assert parse_qs(urlsplit(url).query)["period1"] == [str(hour)]
        assert parse(yahoo(key + "=X", TODAY.day, stamp=hour, hourly=True)) == TODAY.day
        assert parse(yahoo(key + "=X", TODAY.day, stamp=hour - 3600, hourly=True)) is None
        with pytest.raises(ValueError):
            parse(yahoo(key + "=X", TODAY.day, stamp=hour))


def test_percent_and_bp_errors_and_exact_observation_date():
    key = "CRV_US_GOV_10Y"
    treasury = instrument(key, source="US Treasury", feed="curve", asset="Rates", unit="%", symbol="10 yr")
    book = ledger(treasury, rates("DFII10"), rates("SOFR99"))

    def fetch(url, **_):
        if "home.treasury.gov" in url:
            return f"Date,10 Yr\n{TODAY:%m/%d/%Y},{TODAY.day + .01}\n".encode()
        symbol = parse_qs(urlsplit(url).query)["id"][0]
        d = TODAY if symbol == "DFII10" else TODAY - timedelta(days=1)
        return f"observation_date,{symbol}\n{d},{TODAY.day / 100}\n".encode()

    sample.run(book, fetch=fetch)
    stats = book.results()
    assert stats[key][sample.CODE]["worst"] == pytest.approx(-1)
    assert stats[key][sample.CODE]["unit"] == "bp"
    assert stats["DFII10"][sample.CODE]["status"] == "pass"
    assert stats["SOFR99"][sample.CODE]["status"] == "skip"


def test_reference_keeps_date_before_append_window_and_never_mutates_input():
    spy = instrument("SPY")
    book = ledger(spy, size=31, full=False)
    old = deepcopy(book.data)
    dates = book.data["SPY"]["d"]

    def fetch(url, **_):
        query = parse_qs(urlsplit(url).query)
        assert query["fromdate"] == [dates[-21]]
        assert query["assetclass"] == ["etf"]
        rows = [{"date": date.fromisoformat(d).strftime("%m/%d/%Y"), "close": f"${i + 1}"}
                for i, d in enumerate(dates)]
        return json.dumps(dict(status=dict(rCode=200), data=dict(symbol="SPY", tradesTable=dict(rows=rows)))).encode()

    sample.add_references(book, fetch=fetch)
    assert list(book.secondary["SPY"]) == dates[-21:]
    assert book.specs["SPY"]["accuracy_reference"]
    assert "accuracy_reference" not in spy and old == book.data
    assert book.index_record("SPY")["reference"]["name"] == "Nasdaq"


def test_cross_check_excludes_wrong_ticker_and_retains_existing_feed():
    book = ledger(instrument("IXIC", symbol="^IXIC"), instrument("SPY"))
    book.secondary["SPY"] = {DAY: TODAY.day}

    def wrong(url, **_):
        assert "/COMP/" in url
        return json.dumps(dict(status=dict(rCode=200), data=dict(symbol="NDX", tradesTable=dict(rows=[])))).encode()

    sample.add_references(book, fetch=wrong)
    assert not book.secondary["IXIC"]
    assert book.secondary["SPY"] == {DAY: TODAY.day}
    assert "accuracy_reference" not in book.specs["SPY"]


def test_fed_table_identifies_sections_and_fetches_once():
    spread = instrument("US2Y10Y", feed="slope", asset="Rates", unit="bp")
    book = ledger(rates("DCPF3M"), rates("DTB3"), spread)
    labels = ("Instruments", "Nonfinancial", "3-month", "Financial", "3-month",
              "Treasury bills (secondary market)", "3-month", "Nominal", "2-year", "10-year")
    calls = []

    def table(url, **_):
        calls.append(url)
        html = "".join(f"<tr><th>{label}</th><td>{i if i else TODAY.strftime('%Y %b %d')}</td></tr>"
                       for i, label in enumerate(labels))
        return html.encode()

    sample.add_references(book, fetch=table)
    assert calls == [sample.H15]
    assert book.secondary["DCPF3M"][DAY] == labels.index("3-month", 3) * 100
    assert book.secondary["DTB3"][DAY] == labels.index("3-month", 5) * 100
    assert book.secondary["US2Y10Y"][DAY] == (labels.index("10-year") - labels.index("2-year")) * 100


def test_treasury_breakeven_requires_both_legs():
    book = ledger(rates("T10YIE"), rates("DFII10"), size=2)
    calls = []

    def treasury(url, **_):
        calls.append(url)
        real = "par-real-" in url
        rows = [f"{TODAY:%m/%d/%Y},{TODAY.day - int(real)}"]
        if real:
            rows.append(f"{TODAY - timedelta(days=1):%m/%d/%Y},{TODAY.month}")
        return ("Date,10 YR\n" + "\n".join(rows)).encode()

    sample.add_references(book, fetch=treasury)
    assert len(calls) == 2
    assert len(book.secondary["DFII10"]) == 2
    assert book.secondary["T10YIE"] == {DAY: 100}


def test_swea_initial_and_between_request_pacing_and_stop_on_refusal(monkeypatch):
    clock, calls = [0], []
    monkeypatch.setattr(sample, "monotonic", lambda: clock[0])
    monkeypatch.setattr(sample, "sleep", lambda s: clock.__setitem__(0, clock[0] + s))

    def read(url, **kwargs):
        calls.append(clock[0])
        if len(calls) == 2:
            raise HTTPError(url, 403, "Refused", {}, None)
        return b"ok"

    monkeypatch.setattr(sample, "_download", read)
    batch = sample._Reads(90, None)
    batch.load([sample.SWEA + str(i) for i in range(3)])
    assert calls == pytest.approx([12.2, 24.4])
    assert batch.files[sample.SWEA + "2"][1] == "publisher_unavailable"
