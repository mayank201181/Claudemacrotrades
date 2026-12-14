"""A snapshot can move to the new session before that session has closed."""
from datetime import UTC, date, datetime, timedelta
import json
from pathlib import Path
import runpy
from types import SimpleNamespace
from urllib.parse import parse_qs, urlsplit

import pytest

from history import engine, extensions, listed_replacements as listed, run, sources, store

MONDAY = datetime(2026, 12, 14, 0, 23, tzinfo=UTC)
FRIDAY = "2026-12-11"
THURSDAY = "2026-12-10"
DAYS = ("2006-01-03", "2015-01-02") + tuple(
    d.isoformat() for n in reversed(range(33))
    if listed.is_session("XKRX", d := date.fromisoformat(FRIDAY) - timedelta(days=n))
)


@pytest.fixture(scope="module")
def spec():
    return next(s for s in extensions.universe() if s["id"] == "KOSPI200")


def fake(day, *, shift=0):
    # Entirely synthetic. Both publishers normally agree on close but have
    # different intraday ranges, to catch any overwrite of the stored candle.
    unit = len(day) + shift
    return [day, unit, unit * 2, unit // 2, unit + 1]


def yahoo(*, empty, symbol="^KS200"):
    stamp = int(MONDAY.timestamp())
    regular = dict(start=stamp-60, end=stamp+60)
    meta = dict(symbol=symbol, shortName="KOSPI 200 Index", exchangeName="KSC",
                exchangeTimezoneName="Asia/Seoul", instrumentType="INDEX",
                dataGranularity="1d", currentTradingPeriod=dict(regular=regular))
    row = dict(meta=meta, indicators=dict(quote=[{}]))
    if not empty:
        row["timestamp"] = [stamp]
        live = fake(MONDAY.date().isoformat(), shift=len("forming"))
        row["indicators"]["quote"] = [dict(zip(listed.feeds.OHLC, ([v] for v in live[1:])))]
    return json.dumps(dict(chart=dict(error=None, result=[row]))).encode()


def archive(url, *, skip="", disagree=False):
    parsed = urlsplit(url)
    query = parse_qs(parsed.query)
    assert parsed.netloc == "fchart.stock.naver.com"
    assert query["symbol"] == ["KPI200"]
    first, last = query["startTime"][0], query["endTime"][0]
    rows = []
    for d in DAYS:
        day = d.replace("-", "")
        if day < first or day > last or d == skip:
            continue
        raw = fake(d, shift=int(disagree and d == FRIDAY))
        raw[2] += 1
        record = "|".join(map(str, [day, *raw[1:], len(day)]))
        rows.append(f'<item data="{record}"/>')
    return (f'<protocol><chartdata symbol="KPI200" name="코스피200" count="{len(rows)}" '
            f'timeframe="day">{"".join(rows)}</chartdata></protocol>').encode("euc-kr")


def memory(spec, day):
    memory = runpy.run_path(str(Path(__file__).with_name("test_history_engine.py")))["Memory"]()
    meta, prior, _ = engine.merge(spec, None, dict(primary=[fake(day)]), day)
    payload = store.pack(prior)
    meta.update(sha256=store.digest(payload), bytes=len(payload), status="failed")
    memory.files[meta["sha256"]] = payload
    memory.index = store.pack(dict(series=[meta]))
    return memory


@pytest.mark.parametrize("mode", ["append", "full"])
@pytest.mark.parametrize("empty", [True, False])
def test_restore_on_monday_and_recheck_without_repeated_backfill(monkeypatch, spec, mode, empty):
    cache = memory(spec, FRIDAY)
    urls = []

    def get(url):
        urls.append(url)
        return yahoo(empty=empty) if "yahoo" in url else archive(url)

    provider = SimpleNamespace(prepare=lambda *a: SimpleNamespace(now=MONDAY), fetch=sources.fetch)
    monkeypatch.setattr(listed, "_get", get)
    for step in range(2):
        urls.clear()
        run_id = f"91-{step+1}"
        result = run.refresh(cache, [spec], provider, "append" if step else mode, run_id, MONDAY)
        assert not result["failed"] and not result["stale"]
        item = store.unpack(cache.index)["series"][0]
        rows = engine.as_rows(cache.load(item))
        assert tuple(rows) == DAYS and item["first"] == "2006-01-03"
        assert item["prefix"] == item["checked"] == "Naver Finance"
        assert item["last"] == item["primary_first"] == FRIDAY and item["prefix_last"] == THURSDAY
        assert rows[FRIDAY] == tuple(fake(FRIDAY)) and item["source"] == "Yahoo Finance"
        audit = cache.audit[run_id]["series"][0]
        assert audit["rechecked_stored_session"] == FRIDAY
        assert audit["added"] == (0 if step else len(DAYS)-1) and audit["revised"] == 0
        assert sum("naver" in url for url in urls) == (1 if step else 3)


@pytest.mark.parametrize("problem", ["late", "no_overlap", "missing_prior", "mismatch", "misidentified"])
def test_unsafe_anchor_never_extends_the_native_file(monkeypatch, spec, problem):
    day = THURSDAY if problem == "late" else FRIDAY
    cache = memory(spec, day)
    skip = FRIDAY if problem == "no_overlap" else THURSDAY if problem == "missing_prior" else ""

    def get(url):
        if "yahoo" in url:
            return yahoo(empty=True, symbol="^KS11" if problem == "misidentified" else "^KS200")
        return archive(url, skip=skip, disagree=problem == "mismatch")

    provider = SimpleNamespace(prepare=lambda *a: SimpleNamespace(now=MONDAY), fetch=sources.fetch)
    monkeypatch.setattr(listed, "_get", get)
    if problem in ("late", "no_overlap", "misidentified"):
        # The standard writer refuses to publish when every feed fails.
        with pytest.raises(RuntimeError, match="No valid primary"):
            run.refresh(cache, [spec], provider, "full", "91-1", MONDAY)
    else:
        run.refresh(cache, [spec], provider, "full", "91-1", MONDAY)
        assert "archive_join_unverified" in cache.audit["91-1"]["series"][0]["warnings"]
    item = store.unpack(cache.index)["series"][0]
    assert not item["prefix"] and item["rows"] == 1
    assert engine.as_rows(cache.load(item)) == {day: tuple(fake(day))}
    if problem == "mismatch":
        assert item["status"] == "mismatch"


def test_seoul_after_close_uses_new_native_when_restoring_prefix(spec):
    now = MONDAY.replace(hour=22, minute=7)
    monday = now.date().isoformat()
    cache = memory(spec, FRIDAY)
    actual = fake(monday)

    def provider(ctx, request, start, end):
        assert start == run.FIRST and end == monday
        assert request["stored_ks200_day"] == FRIDAY
        history = [fake(day) for day in (*DAYS, monday)]
        return dict(primary=[actual], prefix=history, secondary=history)

    api = SimpleNamespace(prepare=lambda *args: None, fetch=provider)
    run.refresh(cache, [spec], api, "append", "91-2", now)
    item = store.unpack(cache.index)["series"][0]
    assert item["last"] == monday and item["primary_first"] == FRIDAY
    assert item["prefix_last"] == THURSDAY and item["rows"] == len(DAYS) + 1
    audit = cache.audit["91-2"]["series"][0]
    assert audit["prefix_check"]["overlap"] == 2 and not audit["revised"]
    assert "rechecked_stored_session" not in audit
