"""Generated, in-memory spot fixtures only. No calls to public publishers."""
from datetime import UTC, date, datetime, timedelta
import json
import lzma
from types import SimpleNamespace
from urllib.error import HTTPError
from urllib.parse import parse_qs, urlsplit

import pytest

from history import listed_replacements as feed, metal_bid
from hybrid import duka_guard

LAST = date(2026, 12, 11)
NOW = datetime(2026, 12, 12, 4, tzinfo=UTC)
DAY = timedelta(days=1)


def bar(d, hour=21, volume=1):
    stamp = datetime.combine(d, datetime.min.time(), UTC).replace(hour=hour)
    return [int(stamp.timestamp()) * 1000, 100, 102, 99, 101, volume]


def raw(rows):
    return b"a45(" + json.dumps(rows).encode() + b");"


def get_series(monkeypatch, symbol, get, *, full=True):
    monkeypatch.setattr(feed, "_get", get)
    monkeypatch.setattr(feed.transport.SHARED, "sleep", lambda _: None)
    ctx = SimpleNamespace(now=NOW, full=full)
    return feed.fetch(ctx, dict(feed.route(symbol), id=symbol),
                      "1800-01-01" if full else "2026-11-02", LAST.isoformat())


@pytest.mark.parametrize("symbol", ["XAUUSD", "XAGUSD"])
def test_full_gap_pages_on_active_new_york_bid_only(monkeypatch, symbol):
    calls = []
    start = date(2026, 11, 2)
    dates = [start + i*DAY for i in range(30) if (start + i*DAY).weekday() < 5]
    excluded = {date(2026, 11, 26), date(2026, 11, 27)}
    assert len(dates) == 22
    summer = date(2015, 7, 1)

    def get(url):
        assert url.startswith(feed.cnh.CHART)
        params = parse_qs(urlsplit(url).query)
        assert params["path"] == ["chart/json3"] and params["offer_side"] == ["BID"]
        assert params["instrument"] == [symbol[:3]+"/USD"] and params["interval"] == ["1HOUR"]
        calls.append(int(params["last_update"][0]))
        if len(calls) == 1:
            assert params["limit"] == ["30000"]
            return raw([bar(LAST)] + [bar(d) for d in dates if d not in excluded]
                       + [bar(d, 19) for d in excluded] + [bar(d, volume=0) for d in excluded])
        if len(calls) == 2:
            assert calls[-1] == bar(start)[0]-1000
            return raw([bar(summer, 20), bar(summer, 21, volume=0)])
        raise HTTPError(url, 403, "access denied", {}, None)

    data = get_series(monkeypatch, symbol, get)
    assert len(calls) == 3
    assert [r[0] for r in data["primary"]] == sorted(
        d.isoformat() for d in set(dates)-excluded | {summer, LAST})
    assert all(r[1:4] == [None]*3 for r in data["primary"])
    assert "bid_chart_unavailable" in data["warnings"]


@pytest.mark.parametrize("both_down", [True, False])
def test_private_https_archive_503_and_same_cut_chart(monkeypatch, both_down):
    calls = []

    def get(url):
        calls.append(url)
        if url.startswith(feed.cnh.CHART):
            if not both_down:
                return raw([bar(LAST), bar(date(2026, 11, 2))]) if len(calls) == 4 else raw([])
        else:
            assert url.startswith("https://datafeed.dukascopy.com/datafeed/XAGUSD/")
        raise HTTPError(url, 503, "outage", {}, None)

    if both_down:
        with pytest.raises(HTTPError) as exc:
            get_series(monkeypatch, "XAGUSD", get, full=False)
        assert exc.value.code == 503 and len(calls) == 4
    else:
        batch = get_series(monkeypatch, "XAGUSD", get, full=False)
        assert [r[0] for r in batch["primary"]] == ["2026-11-02", LAST.isoformat()]
        assert "bid_chart_hourly" in batch["warnings"]


@pytest.mark.parametrize("status", [403, 429, 503])
def test_no_redirect_or_refusal_retry(monkeypatch, status):
    calls = []

    def direct(req, timeout):
        calls.append(req.full_url)
        assert req.get_header("User-agent").startswith("MacroDesk") and not req.has_header("Cookie")
        raise HTTPError(req.full_url, status, "terminal", {"Retry-After":"90"}, None)

    monkeypatch.setattr(metal_bid, "build_opener", lambda handler: SimpleNamespace(open=direct))
    monkeypatch.setattr(metal_bid.transport, "SHARED", feed.transport.Transport())
    assert metal_bid._DirectOnly().redirect_request(None) is None
    with pytest.raises((feed.SourceBlocked, HTTPError)):
        get_series(monkeypatch, "XAUUSD", feed._get)
    assert len(calls) == 1
    with pytest.raises(ValueError):
        metal_bid.direct("http://datafeed.dukascopy.com/datafeed/XAUUSD/")


def test_private_quarantine_drops_entire_cut_hour_and_has_no_quotes():
    bad = bar(LAST)
    bad[2] = 1000
    active = 21*60
    compressed = lzma.compress(b"".join(
        feed.cnh.RECORD.pack(i*60, 100, 101, 99, 999 if i == active+59 else 102,
                             int(i == active or i == active+59)) for i in range(1440)))
    with duka_guard.capture() as events:
        assert metal_bid._hourly(raw([bad]), "XAUUSD", LAST, LAST)[0] == {}
        assert feed._bid_closes(compressed, LAST, minute=True, key="XAGUSD") == {}
    assert [(r["id"], r["date"], r["source"]) for r in events] == [
        ("XAUUSD", LAST.isoformat(), "chart"), ("XAGUSD", LAST.isoformat(), "bi5")]
    assert all(set(r) == {"id","date","reason","source","action"} for r in events)


def test_duplicate_and_subhour_chart_times_rejected():
    row = bar(LAST)
    with pytest.raises(ValueError):
        metal_bid._hourly(raw([row, row]), "XAUUSD", LAST, LAST)
    row[0] += 1000
    with pytest.raises(ValueError):
        metal_bid._hourly(raw([row]), "XAUUSD", LAST, LAST)


def test_shared_cooldown_never_opens_a_socket(monkeypatch):
    client = feed.transport.Transport()
    client.unavailable["freeserv.dukascopy.com"] = client.clock() + 120
    monkeypatch.setattr(metal_bid.transport, "SHARED", client)
    monkeypatch.setattr(metal_bid, "build_opener", lambda handler: SimpleNamespace(open=pytest.fail))
    with pytest.raises(feed.SourceBlocked) as error:
        get_series(monkeypatch, "XAGUSD", feed._get)
    assert error.value.code == "cooldown"
