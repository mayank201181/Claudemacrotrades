"""Generated in memory. A publisher's in-progress session is never a stored close."""
from datetime import UTC, datetime
import json
from pathlib import Path
import runpy
from types import SimpleNamespace
from zoneinfo import ZoneInfo

import pytest

from history import engine, extensions, listed_replacements as listed, run, sources, store

NOW = datetime(2026, 12, 14, 3, 50, tzinfo=UTC)
FRIDAY = "2026-12-11"
THURSDAY = "2026-12-10"
ZONES = dict(HSTECH="Asia/Hong_Kong", PSEI="Asia/Manila", SET="Asia/Bangkok", FTXIN9="Asia/Shanghai")
Memory = runpy.run_path(str(Path(__file__).with_name("test_history_engine.py")))["Memory"]


@pytest.fixture(scope="module")
def specs():
    return {s["id"]: s for s in extensions.universe() if s["id"] in ZONES}


def bar(day, offset=""):
    unit = len(day + offset)
    return [day, unit, unit * 2, unit // 2, unit + 1]


def chart(key, day=NOW, wrong=False):
    symbol, name, venue = listed.CASH[key]
    stamp = int(day.timestamp())
    regular = dict(start=stamp - 60, end=stamp + 60)
    meta = dict(symbol=symbol, shortName="Other" if wrong else name, exchangeName=venue,
                exchangeTimezoneName=ZONES[key], instrumentType="INDEX",
                dataGranularity="1d", currentTradingPeriod=dict(regular=regular))
    values = bar(day.astimezone(ZoneInfo(ZONES[key])).date().isoformat(), "live")
    quote = dict(zip(listed.feeds.OHLC, ([v] for v in values[1:])))
    result = dict(meta=meta, timestamp=[stamp], indicators=dict(quote=[quote]))
    return json.dumps(dict(chart=dict(result=[result]))).encode()


def memory(spec, day):
    cache = Memory()
    if day:
        item, data, _ = engine.merge(spec, None, dict(primary=[bar(day)]), day)
        payload = store.pack(data)
        item.update(sha256=store.digest(payload), bytes=len(payload), status="failed",
                    failure_code="invalid_data")
        cache.files[item["sha256"]] = payload
        cache.index = store.pack(dict(series=[item]))
    return cache


def refresh(cache, spec, mode="append", now=NOW):
    provider = SimpleNamespace(prepare=lambda *args: SimpleNamespace(now=now), fetch=sources.fetch)
    result = run.refresh(cache, [spec], provider, mode, "92-1", now)
    assert not result["failed"] and not result["stale"]
    item, = store.unpack(cache.index)["series"]
    audit, = cache.audit["92-1"]["series"]
    assert "failure_code" not in item
    return item, audit


@pytest.mark.parametrize("mode", ["append", "full"])
@pytest.mark.parametrize("key", sorted(ZONES))
def test_forming_day_preserves_exact_stored_close(monkeypatch, specs, mode, key):
    spec = specs[key]
    assert engine.observation(spec, NOW)[0] == FRIDAY
    cache = memory(spec, FRIDAY)
    monkeypatch.setattr(listed, "_get", lambda url: chart(key))
    monkeypatch.setattr(listed.listed_archive, "fetch", lambda *args: [])
    item, audit = refresh(cache, spec, mode)
    assert item["last"] == item["expected"] == audit["retained_session"] == FRIDAY
    assert not (audit["updated"] or audit["added"] or audit["revised"] or item["checked"])
    assert item["status"] == ("below_depth" if key in {"SET", "FTXIN9"} else "ok")
    assert engine.as_rows(cache.load(item)) == {FRIDAY: tuple(bar(FRIDAY))}


@pytest.mark.parametrize("key", ["HSTECH", "PSEI"])
@pytest.mark.parametrize("prior", [None, THURSDAY])
def test_only_exact_archive_date_can_fill_and_never_self_checks(monkeypatch, specs, key, prior):
    spec = specs[key]
    cache = memory(spec, prior)
    actual = bar(FRIDAY)
    if key == "HSTECH":
        actual[1:4] = [None] * 3
    monkeypatch.setattr(listed, "_get", lambda url: chart(key))
    monkeypatch.setattr(listed.listed_archive, "fetch", lambda *args: [bar(THURSDAY), actual])
    item, audit = refresh(cache, spec)
    assert item["last"] == audit["exchange_session"] == FRIDAY
    assert FRIDAY in item["second_source_note"] and item["second_source_url"] == spec["second_source_url"]
    assert not item["checked"] and not audit["overlap"] and not audit["revised"]
    assert engine.as_rows(cache.load(item))[FRIDAY] == tuple(actual)
    item, audit = refresh(cache, spec, "full")
    assert audit["retained_session"] == FRIDAY and not audit["updated"]
    assert not item["checked"] and not audit["overlap"] and FRIDAY in item["second_source_note"]
    after = NOW.replace(hour=22, minute=7)
    monkeypatch.setattr(listed.listed_archive, "fetch", lambda *args: [actual, bar(NOW.date().isoformat(), "live")])
    item, audit = refresh(cache, spec, now=after)
    assert item["last"] == NOW.date().isoformat() and item["checked"] == spec["second"]
    assert audit["exchange_sessions"] == [FRIDAY] and audit["overlap"] == 1
    assert FRIDAY in item["second_source_note"]


@pytest.mark.parametrize("key", ["HSTECH", "PSEI"])
def test_exact_anchor_mismatch_is_visible(monkeypatch, specs, key):
    spec = specs[key]
    cache = memory(spec, FRIDAY)
    monkeypatch.setattr(listed, "_get", lambda url: chart(key))
    monkeypatch.setattr(listed.listed_archive, "fetch", lambda *args: [bar(FRIDAY, "other")])
    item, audit = refresh(cache, spec)
    assert item["status"] == "mismatch" and audit["dates"] == [FRIDAY]
    assert item["checked"] == spec["second"] and not audit["updated"]


@pytest.mark.parametrize("key", sorted(ZONES))
@pytest.mark.parametrize("case", ["outage", "missing", "wrong", "late", "after_close"])
def test_no_blanket_suppression(monkeypatch, specs, key, case):
    spec = specs[key]
    cache = memory(spec, THURSDAY if case == "late" else FRIDAY)

    def get(url):
        if case == "outage":
            raise TimeoutError
        if case == "missing":
            return chart(key, NOW.replace(day=10))
        return chart(key, wrong=case == "wrong")

    monkeypatch.setattr(listed, "_get", get)
    monkeypatch.setattr(listed.listed_archive, "fetch", lambda *args: [bar(THURSDAY)])
    with pytest.raises(RuntimeError, match="No valid primary"):
        # After Monday closes a Tuesday live quote cannot satisfy Monday.
        if case == "after_close":
            monkeypatch.setattr(listed, "_get", lambda url: chart(key, NOW.replace(day=15)))
            refresh(cache, spec, now=NOW.replace(day=15))
        else:
            refresh(cache, spec)


def test_cold_exchange_fill_cannot_certify_its_own_prefix(monkeypatch, specs):
    spec = specs["PSEI"]
    cache = memory(spec, None)
    monday = NOW.date().isoformat()
    archive = [bar(THURSDAY), bar(FRIDAY), bar(monday, "live")]
    monkeypatch.setattr(listed, "_get", lambda url: chart(spec["id"]))
    monkeypatch.setattr(listed.listed_archive, "fetch", lambda *args: archive)
    item, audit = refresh(cache, spec)
    assert not item["checked"] and item["first"] == item["last"] == FRIDAY
    item, audit = refresh(cache, spec, "full", now=NOW.replace(hour=22))
    assert item["first"] == THURSDAY and item["primary_first"] == monday
    assert item["prefix_last"] == FRIDAY and item["prefix"] == item["checked"] == spec["second"]
    assert audit["prefix_check"]["overlap"] == 1


def test_exchange_tag_clears_on_genuine_completed_yahoo_bar(monkeypatch, specs):
    spec = specs["PSEI"]
    cache = memory(spec, THURSDAY)
    monkeypatch.setattr(listed, "_get", lambda url: chart(spec["id"]))
    monkeypatch.setattr(listed.listed_archive, "fetch", lambda *args: [bar(FRIDAY)])
    refresh(cache, spec)
    monkeypatch.setattr(listed, "_cash", lambda *args: [bar(FRIDAY)])
    item, audit = refresh(cache, spec)
    assert item["checked"] == spec["second"] and audit["overlap"] == 1
    assert FRIDAY not in item["second_source_note"] and "exchange_sessions" not in audit


def test_periodless_snapshot_requires_desk_cutoff(monkeypatch, specs):
    spec = specs["SET"]
    payload = json.loads(chart(spec["id"]))
    del payload["chart"]["result"][0]["meta"]["currentTradingPeriod"]
    monkeypatch.setattr(listed, "_get", lambda url: json.dumps(payload).encode())
    item, audit = refresh(memory(spec, FRIDAY), spec)
    assert item["status"] == "below_depth" and not audit["updated"]
    with pytest.raises(ValueError, match="cutoff"):
        listed.fetch(SimpleNamespace(now=NOW), spec, run.FIRST, THURSDAY)


def test_a50_snapshot_listed_in_london_before_its_regular_period(monkeypatch, specs):
    # Live Yahoo shape seen 14 Dec 05:25Z: XIN9.FGI is listed under Europe/London
    # with a 08:00-16:30 UTC regular period, yet carries a same-day China-hours stamp.
    spec = specs["FTXIN9"]
    now = datetime(2026, 12, 14, 5, 25, tzinfo=UTC)
    stamp = datetime(2026, 12, 14, 5, 10, tzinfo=UTC)
    symbol, name, venue = listed.CASH["FTXIN9"]
    meta = dict(symbol=symbol, shortName=name, exchangeName=venue, exchangeTimezoneName="Europe/London",
                instrumentType="INDEX", dataGranularity="1d",
                currentTradingPeriod=dict(regular=dict(start=int(datetime(2026, 12, 14, 8, tzinfo=UTC).timestamp()),
                                                       end=int(datetime(2026, 12, 14, 16, 30, tzinfo=UTC).timestamp()))))
    quote = dict(zip(listed.feeds.OHLC, ([v] for v in bar("2026-12-14", "live")[1:])))
    payload = json.dumps(dict(chart=dict(result=[dict(meta=meta, timestamp=[int(stamp.timestamp())],
                                                       indicators=dict(quote=[quote]))]))).encode()
    assert engine.observation(spec, now)[0] == FRIDAY
    cache = memory(spec, FRIDAY)
    monkeypatch.setattr(listed, "_get", lambda url: payload)
    item, audit = refresh(cache, spec, "append", now)
    assert item["last"] == FRIDAY and item["status"] == "below_depth"
    assert engine.as_rows(cache.load(item)) == {FRIDAY: tuple(bar(FRIDAY))}


@pytest.mark.parametrize("key", sorted(ZONES))
def test_full_run_long_window_without_timestamps_falls_back_to_the_snapshot(monkeypatch, specs, key):
    # Live shape on a full run in session: a long explicit period returns
    # metadata and an empty quote list, no timestamp column at all.
    spec = specs[key]
    cache = memory(spec, FRIDAY)
    urls = []

    def get(url):
        urls.append(url)
        if "period1=" in url:
            payload = json.loads(chart(key))
            result = payload["chart"]["result"][0]
            del result["timestamp"]
            result["indicators"] = dict(quote=[{}])
            return json.dumps(payload).encode()
        return chart(key)

    monkeypatch.setattr(listed, "_get", get)
    monkeypatch.setattr(listed.listed_archive, "fetch", lambda *args: [])
    item, audit = refresh(cache, spec, "full")
    assert item["last"] == FRIDAY and audit["retained_session"] == FRIDAY
    assert any("period1=" in u for u in urls) and any("range=" in u for u in urls)
    assert engine.as_rows(cache.load(item)) == {FRIDAY: tuple(bar(FRIDAY))}
