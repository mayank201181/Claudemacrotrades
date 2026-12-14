"""All prices here are generated synthetic fixtures, never publisher data."""
from datetime import UTC, date, datetime, timedelta
from html import escape
import json
from types import SimpleNamespace
from urllib.parse import parse_qs, urlsplit

import pytest

from history import engine, extensions, listed_archive, listed_replacements as listed

END = "2026-12-11"
CTX = SimpleNamespace(now=datetime.fromisoformat(END).replace(hour=22, tzinfo=UTC))


@pytest.fixture(scope="module")
def specs():
    return {s["id"]: s for s in extensions.universe() if s["feed"] == "listed"}


def bar(day, value=10):
    return [day, value, value + 3, value - 2, value + 1]


def naver(days, symbol="KPI200"):
    records = "".join(f'<item data="{d.replace("-", "")}|10|13|8|11|1"/>' for d in days)
    return (f'<protocol><chartdata symbol="{symbol}" name="코스피200" count="{len(days)}" '
            f'timeframe="day">{records}</chartdata></protocol>').encode("euc-kr")


def pse(days, symbol="PSEI"):
    info = dict(name=symbol, full_name="PSEi INDEX", type="index", exchange="PSE")
    rows = [dict(time=int(datetime.fromisoformat(d).replace(tzinfo=UTC).timestamp()), open=10,
                 high=13, low=8, close=11) for d in days]
    return "".join(f'<input id="PSEI-value-{k}" value="{escape(json.dumps([v]))}">'
                   for k, v in (("keys", info), ("values", rows))).encode()


@pytest.mark.parametrize("key,fixture", [("PSEI", pse), ("KOSPI200", naver)])
def test_local_archives_validate_identity_window_and_duplicates(monkeypatch, specs, key, fixture):
    days = ["2026-12-09", "2026-12-10", END]
    monkeypatch.setattr(listed, "_cash", lambda *args: [bar(END)])
    monkeypatch.setattr(listed, "_get", lambda _: fixture(days))
    batch = listed.fetch(CTX, specs[key], days[0], END)
    assert batch["primary"] == [bar(END)]
    assert batch["prefix"] == batch["secondary"] == [bar(d) for d in days]
    item, data, check = engine.merge(specs[key], None, batch, END, full=True)
    assert item["primary_first"] == END and item["prefix_last"] == days[1]
    assert specs[key]["accuracy_reference"] is True
    assert item["prefix_url"] == item["second_source_url"] == listed_archive.ARCHIVES[key][2]
    assert check["prefix_check"]["overlap"] == 1 and not check["mismatches"]
    assert data["d"] == days and all(data["o"]) and item["bar_type"] == "ohlc"
    for body in (fixture(days, "OTHER"), fixture(days * 2)):
        monkeypatch.setattr(listed, "_get", lambda _: body)
        batch = listed.fetch(CTX, specs[key], days[0], END)
        assert "second_unavailable" in batch["warnings"] and not batch["prefix"]
        assert batch["primary"] == [bar(END)]
    monkeypatch.setattr(listed, "_cash", lambda *args: [])
    with pytest.raises(ValueError, match="No eligible primary"):
        listed.fetch(CTX, specs[key], days[0], END)


def test_hstech_price_return_archive_is_close_only(monkeypatch, specs):
    spec = specs["HSTECH"]
    monkeypatch.setattr(listed, "_cash", lambda *args: [bar(END)])
    records = [dict(date=d, close=str(bar(d)[-1])) for d in ("2026-12-10", END)]
    index = dict(indexCode="02083.00", indexName="Hang Seng TECH Index", valueHistory=records)
    monkeypatch.setattr(listed, "_get", lambda _: json.dumps(dict(code="0", data=[index])).encode())
    batch = listed.fetch(CTX, spec, "1800-01-01", END)
    item, data, audit = engine.merge(spec, None, batch, END, full=True)
    assert item["prefix_last"] == "2026-12-10" and item["splice"] == END
    assert data["o"] == [None, bar(END)[1]] and audit["prefix_check"]["overlap"] == 1
    for code in ("12083.00", "22083.00"):
        index["indexCode"] = code
        rejected = listed.fetch(CTX, spec, "1800-01-01", END)
        assert not rejected["prefix"] and "second_unavailable" in rejected["warnings"]


@pytest.mark.parametrize("fault", ["wrong_first_close", "missing_prior", "missing_join", "none"])
def test_snapshot_extension_pins_original_seam(specs, fault):
    spec = specs["PSEI"]
    meta, old, _ = engine.merge(spec, None, dict(primary=[bar("2026-12-10")]), "2026-12-10")
    archive = [bar("2026-12-08"), bar("2026-12-09"), bar("2026-12-10"), bar(END)]
    if fault == "wrong_first_close":
        archive[2] = bar("2026-12-10", 99)
    if fault == "missing_prior":
        archive.pop(1)
    if fault == "missing_join":
        archive.pop(2)
    batch = dict(primary=[bar(END)], prefix=archive, secondary=archive)
    _, daily, _ = engine.merge(spec, old, batch, END, prior_meta=meta)
    assert daily["d"] == ["2026-12-10", END]
    item, data, audit = engine.merge(spec, old, batch, END, full=True, prior_meta=meta)
    if fault == "none":
        assert item["primary_first"] == "2026-12-10" and item["prefix_last"] == "2026-12-09"
        assert data["d"] == [r[0] for r in archive]
        assert audit["prefix_check"]["overlap"] == 2
    else:
        assert "archive_join_unverified" in audit["warnings"]
        assert not item["prefix_last"] and data == daily
        assert (item["status"] == "mismatch") == (fault == "wrong_first_close")
    with pytest.raises(ValueError, match="Wrong archive"):
        engine.merge(dict(spec, symbol="OTHER"), old, batch, END, full=True, prior_meta=meta)


@pytest.mark.parametrize("key", ["TOPIX", "XAUUSD", "XAGUSD"])
def test_repair_inserts_only_missing_primary_sessions_on_identical_full(specs, key):
    spec = specs[key]
    days = [f"2026-10-{n:02}" for n in range(1, 28) if date(2026, 10, n).weekday() < 5]
    raw = [bar(d, i + 4) for i, d in enumerate(days)]
    meta, prior, _ = engine.merge(spec, None, dict(primary=raw[:1] + raw[3:]), days[-1])
    batch = dict(primary=[bar(days[0], 99), raw[1], raw[-1]], secondary=[raw[2]])
    for full, origin in [(False, meta), (True, dict(meta, symbol="OTHER")), (True, None)]:
        _, file, _ = engine.merge(spec, prior, batch, days[-1], full=full, prior_meta=origin)
        assert file == prior
    _, file, audit = engine.merge(spec, prior, batch, days[-1], full=True, prior_meta=meta)
    assert file["d"] == days[:2] + days[3:]
    assert file["c"][0] == prior["c"][0]
    assert audit["recovered_internal_rows"] == audit["added"] == 1 and not audit["revised"]


def test_topix_resume_checks_exchange_sessions_and_older_gaps():
    old = [date(2025, 12, 23) + timedelta(days=n) for n in range(40)]
    stored = [d.isoformat() for d in old if listed.is_session("XJPX", d)]
    windows = list(listed._topix_windows(old[0], old[-1], stored))
    assert len(windows) == 1 and {d.isoformat() for d in windows[0][2]} == set(stored[-10:])
    assert "2026-01-01" not in stored
    stored.pop(1)
    latest, hole = listed._topix_windows(old[0], old[-1], stored)
    assert hole[0] == hole[1] == date(2025, 12, 24)
    assert max(hole[2]) < min(latest[2])


def test_topix_full_can_continue_after_six_minutes_and_keeps_prior_page(monkeypatch):
    dates = [date(2026, 12, 30) - timedelta(days=n) for n in range(40)]
    sessions = [d for d in dates if listed.is_session("XJPX", d)]
    requests = []

    def request(url, page):
        requests.append(page)
        if page == 3:
            raise TimeoutError
        first = (page - 1) * 20
        return {day: bar(day.isoformat()) for day in sessions[first:first + 20]}, True

    clock = iter([0, 1, 400, 450])
    monkeypatch.setattr(listed, "time", SimpleNamespace(monotonic=lambda: next(clock)))
    monkeypatch.setattr(listed, "_topix_page", request)
    monkeypatch.setattr(listed.transport.SHARED, "pause", lambda _: None)
    warnings = []
    rows = listed._topix(date(1800, 1, 1), dates[0], warnings)
    assert len(rows) == len(sessions) > 20
    assert requests == [1, 2, 3] and warnings == ["archive_unavailable"]


def test_full_topix_pages_reach_inception_and_resume_around_holes(monkeypatch):
    calls = []

    def page(url, number):
        calls.append(url)
        query = parse_qs(urlsplit(url).query)
        first, last = (date.fromisoformat(query[key][0]) for key in ("from", "to"))
        window = [last - timedelta(days=i) for i in range((last - first).days + 1)]
        days = [d for d in window if listed.is_session("XJPX", d)]
        part = days[(number - 1) * 20:number * 20]
        return {d: bar(d.isoformat()) for d in part}, len(days) > number * 20

    monkeypatch.setattr(listed, "_topix_page", page)
    monkeypatch.setattr(listed.transport.SHARED, "pause", lambda _: None)
    warnings = []
    lo, hi = date(1800, 1, 1), date.fromisoformat(END)
    rows = listed._topix(lo, hi, warnings)
    assert len(rows) == 8820 and rows[0][0] == "1991-01-04" and rows[-1][0] == END
    assert len(calls) >= 441 and not warnings
    stored = [r[0] for r in rows]
    missing = [stored.pop(i) for i in (100, 300)]
    calls.clear()
    retry = listed._topix(lo, hi, warnings, stored)
    assert [r[0] for r in retry] == missing + stored[-10:]
    assert len(calls) == 3 and not warnings


def test_yahoo_daily_explicit_backfill_rejects_coarser_bars(monkeypatch):
    def wrong_frequency(url):
        assert "period1=0" in url and "interval=1d" in url
        symbol, name, venue = listed.CASH["HSTECH"]
        meta = dict(symbol=symbol, shortName=name, exchangeName=venue, instrumentType="INDEX",
                    dataGranularity="1mo")
        return json.dumps(dict(chart=dict(result=[dict(meta=meta)]))).encode()
    monkeypatch.setattr(listed, "_get", wrong_frequency)
    with pytest.raises(ValueError, match="frequency"):
        listed._cash("HSTECH", date(1800, 1, 1), CTX.now.date(), CTX.now)
