"""Offline checks only. Synthetic quotes are generated in memory."""
from datetime import UTC, date, datetime
import json
import lzma
from types import SimpleNamespace
from urllib.error import HTTPError

import pytest

from history import catalog, listed_replacements as feeds

DAY = "2026-12-11"
NOW = datetime.fromisoformat(DAY).replace(hour=22, tzinfo=UTC)
CTX = SimpleNamespace(now=NOW)


@pytest.fixture(scope="module")
def specs():
    return {s["id"]: {**s, **feeds.route(s["id"])} for s in catalog.universe()
            if feeds.route(s["id"])}


def test_exact_registry_and_exclusions(specs):
    assert set(specs) == {*feeds.CASH, "TOPIX", "XAUUSD", "XAGUSD"}
    assert set(feeds.BLOCKED) == {"MOVE", "SOFR3"}
    for key in (*feeds.BLOCKED, "GOLD_FUT", "CSI300_ETF", "KOSPI"):
        assert feeds.route(key) is None
    assert all(s["source_url"].startswith("https://") and "investing" not in s["source_url"]
               for s in specs.values())
    assert specs["CSI300"]["second_symbol"] == "000300.SS"
    with pytest.raises(ValueError, match="Unverified"):
        feeds.fetch(CTX, dict(specs["KOSPI200"], symbol="^KS11"), DAY, DAY)


def chart(key, **kwargs):
    symbol, name, venue = feeds.CASH[key]
    meta = dict(symbol=symbol, shortName=name, exchangeName=venue, instrumentType="INDEX",
                exchangeTimezoneName="UTC", dataGranularity="1d")
    meta.update(kwargs)
    data = {k: [i] for k, i in zip(feeds.feeds.OHLC, (2, 4, 1, 3))}
    row = dict(meta=meta, timestamp=[NOW.timestamp()], indicators=dict(quote=[data]))
    return json.dumps({"chart": {"result": [row]}}).encode()


@pytest.mark.parametrize("key", sorted(feeds.CASH.keys() - {"CSI300"}))
def test_snapshot_identity_and_short_window(monkeypatch, specs, key):
    monkeypatch.setattr(feeds, "_get", lambda url: chart(key))
    response = feeds.fetch(CTX, specs[key], DAY, DAY)
    assert len(response["primary"]) == 1
    assert response["warnings"] == ["short_source_window"]
    monkeypatch.setattr(feeds, "_get", lambda url: chart(key, shortName="Unrelated fund"))
    with pytest.raises(ValueError, match="Wrong cash"):
        feeds.fetch(CTX, specs[key], DAY, DAY)
    trading = {"regular": {"start": NOW.timestamp() - 60, "end": NOW.timestamp() + 60}}
    monkeypatch.setattr(feeds, "_get", lambda url: chart(key, currentTradingPeriod=trading))
    with pytest.raises(ValueError, match="No eligible"):
        feeds.fetch(CTX, specs[key], DAY, DAY)


def test_csi_official_close_not_replaced_by_comparator(monkeypatch, specs):
    values = {key: i for key, i in zip(feeds.feeds.OHLC, (4, 8, 2, 6))}
    entry = dict(indexCode="000300", indexNameEn="CSI 300", tradeDate=DAY.replace("-", ""), **values)

    def download(url):
        if url.startswith(feeds.CSI):
            assert "startDate=20050408" in url
            return json.dumps(dict(success=True, data=[entry])).encode()
        return chart("CSI300")

    monkeypatch.setattr(feeds, "_get", download)
    result = feeds.fetch(CTX, specs["CSI300"], "1800-01-01", DAY)
    assert result["primary"][0][-1] == values["close"] != result["secondary"][0][-1]
    entry["indexCode"] = "000001"
    with pytest.raises(ValueError, match="Wrong CSI"):
        feeds.fetch(CTX, specs["CSI300"], "1800-01-01", DAY)


def test_topix_pagination_and_instrument(monkeypatch, specs):
    def table(url):
        page = 2 if url.endswith("&page=2") else 1
        day = NOW.day + 1 - page
        prices = "".join(f"<td>{n + day}</td>" for n in (2, 4, 1, 3))
        return (f'<title>TOPIX 998405.T</title><tr><th>2026/12/{day}</th>{prices}</tr>'
                f'<button aria-label="{page + 1}ページへ"></button>').encode()

    monkeypatch.setattr(feeds, "_get", table)
    monkeypatch.setattr(feeds.transport.SHARED, "pause", lambda _: None)
    two = feeds.fetch(CTX, specs["TOPIX"], "2026-12-10", DAY)["primary"]
    assert [r[0] for r in two] == ["2026-12-10", DAY]
    monkeypatch.setattr(feeds, "_get", lambda _: b"<title>Other</title>")
    with pytest.raises(ValueError, match="Wrong Japanese"):
        feeds.fetch(CTX, specs["TOPIX"], DAY, DAY)


def bi5(count, step, active):
    return lzma.compress(b"".join(feeds.cnh.RECORD.pack(
        i * step, i + 2, i + 3, i + 1, i + 4, int(i in active)) for i in range(count)))


@pytest.mark.parametrize("month,hour", ((7, 20), (12, 21)))
def test_bid_archive_cut_dst_and_real_print(month, hour):
    day = date(2026, month, 1)
    active = (hour * 60, hour * 60 + 57, hour * 60 + 60)
    minutes = bi5(1440, 60, active)
    assert feeds._bid_closes(minutes, day, minute=True) == {day: (active[1] + 3) / 1000}
    hours = bi5(31 * 24, 3600, (hour, hour + 1))
    assert feeds._bid_closes(hours, day, minute=False) == {day: (hour + 3) / 1000}
    assert not feeds._bid_closes(bi5(1440, 60, ()), day, minute=True)
    with pytest.raises(ValueError, match="Incomplete"):
        feeds._bid_closes(bi5(1439, 60, active), day, minute=True)


@pytest.mark.parametrize("key", sorted(feeds.METALS))
def test_metal_close_only_and_no_forming_day(monkeypatch, specs, key):
    def get(url):
        assert f"/{key}/2026/11/11/BID_candles_min_1.bi5" in url
        return bi5(1440, 60, [21 * 60 + 59])

    monkeypatch.setattr(feeds, "_get", get)
    valid, = feeds.fetch(CTX, specs[key], DAY, DAY)["primary"]
    assert valid[0] == DAY and valid[1:4] == [None] * 3
    with pytest.raises(ValueError, match="No eligible"):
        feeds.fetch(SimpleNamespace(now=NOW.replace(hour=21)), specs[key], DAY, DAY)


def test_public_transport_refusal_is_terminal(monkeypatch):
    calls = []

    def refuse(request, **kwargs):
        calls.append(request)
        assert request.get_header("User-agent").startswith("MacroDesk")
        assert not request.has_header("Referer") and not request.has_header("Cookie")
        raise HTTPError(request.full_url, 403, "Denied", {}, None)

    monkeypatch.setattr(feeds.transport, "SHARED", feeds.transport.Transport(opener=refuse))
    with pytest.raises(feeds.SourceBlocked) as error:
        feeds._get(feeds.JP)
    assert len(calls) == 1 and error.value.code == "http_403"


@pytest.mark.parametrize("cut", ("time", "outage"))
def test_topix_older_archive_failure_keeps_latest(monkeypatch, specs, cut):
    requests = []

    def page(url, number):
        requests.append(url)
        if len(requests) > 1:
            raise TimeoutError
        return {NOW.date(): [DAY, None, None, None, NOW.day]}, False

    clock = iter((0, 1, 400 if cut == "time" else 2))
    monkeypatch.setattr(feeds, "time", SimpleNamespace(monotonic=lambda: next(clock)))
    monkeypatch.setattr(feeds.transport.SHARED, "pause", lambda _: None)
    monkeypatch.setattr(feeds, "_topix_page", page)
    result = feeds.fetch(CTX, specs["TOPIX"], "1800-01-01", DAY)
    assert len(result["primary"]) == 1
    assert len(requests) == (1 if cut == "time" else 2)
    assert result["warnings"] == ["archive_time_budget" if cut == "time" else "archive_unavailable"]


@pytest.mark.parametrize("prior_failure", (True, False))
def test_missing_bid_archive_never_creates_a_close(monkeypatch, specs, prior_failure):
    def get(url):
        if url.endswith("/11/BID_candles_min_1.bi5") and prior_failure:
            return bi5(1440, 60, [21 * 60 + 59])
        raise HTTPError(url, 503, "Unavailable", {}, None)

    monkeypatch.setattr(feeds, "_get", get)
    if prior_failure:
        result = feeds.fetch(CTX, specs["XAUUSD"], "2026-12-08", DAY)
        assert [row[0] for row in result["primary"]] == [DAY]
        assert result["warnings"] == ["missing_bid_archive"]
    else:
        with pytest.raises(HTTPError):
            feeds.fetch(CTX, specs["XAUUSD"], "2026-12-08", DAY)


def test_monthly_archives_are_reachable_when_newest_file_is_missing(monkeypatch, specs):
    attempts = []

    def get(url):
        attempts.append(url)
        if "candles_min" in url:
            raise HTTPError(url, 503, "Unavailable", {}, None)
        days = 30 if "/10/" in url else 31
        return bi5(days * 24, 3600, range(days * 24))

    monkeypatch.setattr(feeds, "_get", get)
    result = feeds.fetch(CTX, specs["XAGUSD"], "2026-10-01", DAY)
    assert attempts[0].endswith("/11/11/BID_candles_min_1.bi5")
    assert attempts[1].endswith("/10/BID_candles_hour_1.bi5")
    assert attempts[2] == attempts[0]
    assert attempts.count(attempts[0]) == 2
    assert attempts[3].endswith("/09/BID_candles_hour_1.bi5")
    assert len(result["primary"]) > 35
    assert result["primary"][-1][0] == "2026-11-30"
    assert result["warnings"] == ["missing_bid_archive"]


def test_single_transient_latest_failure_recovers(monkeypatch, specs):
    calls = []

    def get(url):
        calls.append(url)
        if len(calls) == 1:
            raise HTTPError(url, 503, "Temporary outage", {}, None)
        return bi5(1440, 60, [21 * 60 + 59])

    monkeypatch.setattr(feeds, "_get", get)
    result = feeds.fetch(CTX, specs["XAUUSD"], "2026-12-10", DAY)
    assert len(calls) == 3 and calls[0] == calls[-1] != calls[1]
    assert len(result["primary"]) == 2 and result["primary"][-1][0] == DAY
    assert result["warnings"] == []
