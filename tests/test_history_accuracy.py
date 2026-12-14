"""In-memory publication and read-only replay. No market fixtures."""
from copy import deepcopy
from datetime import date, datetime, timedelta, UTC
import json
import runpy
from pathlib import Path
import re

import pytest

from history import accuracy as a, accuracy_dividends as div
from history.run import refresh
from history.store import pack, unpack


def session_days(n):
    first = date(2026, 2, 2)
    return [str(d) for i in range(2*n) if (d := first+timedelta(days=i)).weekday() < 5][:n]


def book(n=42, previous=None, full=True):
    days = session_days(n)
    data = dict(id="LAB", d=days, c=[10.0]*n, rolls=[], **{k: [None]*n for k in "ohl"})
    spec = dict(id="LAB", calendar="FX", asset_class="Commodities", unit="price", source="EIA")
    meta = dict(spec, first=days[0], last=days[-1], rows=n, sha256="fixture")
    return a.Book({"LAB": spec}, {"LAB": meta}, {"LAB": data}, full=full, previous=previous)


def test_refresh_old_index_first_append_and_ten_day_revision_limit(monkeypatch):
    monkeypatch.delenv("GITHUB_STEP_SUMMARY", raising=False)
    lab = runpy.run_path(str(Path(__file__).with_name("test_history_engine.py")))
    store, provider, now = lab["Memory"](), lab["Lab"](), lab["NOW"]
    def update(mode, run, at):
        refresh(store, [lab["spec"](0)], provider, mode, run, at)
        doc = unpack(store.index)
        assert all(doc["accuracy_report"][k] == store.audit[run]["accuracy"][k]
                   for k in doc["accuracy_report"])
        return doc["series"][0]
    base = update("full", "1-1", now)
    assert base["accuracy"]["checks"]["integrity"]["n"] == base["rows"] > 20
    doc = unpack(store.index)
    del doc["accuracy_report"], doc["series"][0]["accuracy"]
    store.index = pack(doc)
    baseline = update("append", "2-1", now)
    assert baseline["accuracy"]["scope"] == "full"
    assert baseline["sha256"] == base["sha256"]
    provider.changed = True
    after = update("append", "3-1", now+timedelta(days=3))
    log = store.audit["3-1"]
    assert log["rows_revised"] == 10 and log["rows_added"] > 0
    assert after["accuracy"]["checks"]["integrity"]["n"] == 20 + log["rows_added"]
    assert after["accuracy"]["from"] == store.load(base)["d"][-20]
    assert log["accuracy"]["recent"]["integrity"]["sessions"] == 20
    prior = log["accuracy"]["baseline"]
    assert prior["counts"] == store.audit["2-1"]["accuracy"]["counts"]
    assert prior["asof"] == store.audit["2-1"]["asof"]
    update("append", "4-1", now+timedelta(days=4))
    assert store.audit["4-1"]["accuracy"]["baseline"] == prior
    update("full", "5-1", now+timedelta(days=4))
    assert "baseline" not in store.audit["5-1"]["accuracy"]


def test_read_only_metadata_recount_and_no_raw_values(monkeypatch, tmp_path):
    b = book(previous={"LAB":dict(sha256="fixture", accuracy=dict(gaps=999))})
    b.data["LAB"]["c"][-1] = 123456.75
    copy = deepcopy(b.data)
    path = tmp_path / "summary"
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(path))
    series = [dict(b.meta["LAB"])]
    report = a.audit(b, series)
    assert copy == b.data
    rec = series[0]["accuracy"]
    assert rec["checks"]["coverage"]["reason"] == "gap_count"
    assert report["flagged"] == 1 and "123456.75" not in json.dumps([report, rec])
    text = path.read_text()
    assert "| coverage | eia | 1 |" in text and "Last 20 sessions" in text
    assert not re.search(r'LAB|123456|\d{4}-\d\d-|https?://', text)
    b.specs["LAB"]["source"] = "Secret\n| arbitrary | 1 |"
    assert "arbitrary" not in a.summary(b)


def test_duplicate_failures_worst_and_recent_only():
    b = book()
    first, last = b.dates("LAB")[0], b.dates("LAB")[-1]
    for day, gap in ((first, -90), (first, 32), (last, 12)):
        b.record("LAB", "secondary", day, gap, "bp", "close_mismatch")
    b.skip("LAB", "publisher_sample", "publisher_unavailable")
    rec = b.index_record("LAB")
    result = rec["checks"]["secondary"]
    assert result["date"] == first and result["n"] == result["failures"] == 2
    assert b.results(True)["LAB"]["secondary"]["worst"] == 12
    assert a.counts(b.results())["publisher_sample"] == {"covered":0, "sessions":0, "skip":1}
    assert rec["prior"]["secondary"]["worst"] == -90


@pytest.mark.parametrize("full", [True, False])
def test_unseen_publisher_finding_survives_redraw_then_resolves(full):
    b = book()
    date = b.dates("LAB")[-1]
    b.record("LAB", "publisher_sample", date, 10, "bp", "publisher_difference")
    c = book(previous={"LAB":{"accuracy":b.index_record("LAB")}}, full=full)
    c.skip("LAB", "publisher_sample", "publisher_unavailable")
    assert a.flagged(c.index_record("LAB"))
    d = book(previous={"LAB":{"accuracy":c.index_record("LAB")}}, full=full)
    d.record("LAB", "publisher_sample", date)
    assert not a.flagged(d.index_record("LAB"))


def test_frozen_and_revisable_breaches():
    b = book()
    dates = b.dates("LAB")
    for day, magnitude in [(dates[0], 2), (dates[-1], 20)]:
        b.record("LAB", "secondary", day, magnitude, "%", "close_mismatch")
    c = book(previous={"LAB":{"accuracy":b.index_record("LAB")}}, full=False)
    c.skip("LAB", "secondary", "no_overlap")
    d = book(previous={"LAB":{"accuracy":c.index_record("LAB")}}, full=False)
    d.record("LAB", "secondary", dates[-1])
    assert d.index_record("LAB")["prior"]["secondary"]["date"] == dates[0]
    e = book(previous={"LAB":{"accuracy":d.index_record("LAB")}})
    for day in dates:
        e.record("LAB", "secondary", day)
    assert not a.flagged(e.index_record("LAB"))


def test_top_ten_absolute_gaps_and_window():
    b = book()
    for i, stamp in enumerate(b.dates("LAB")):
        b.triangle("LAB", stamp, (i-50)*(-1)**i, "other_spread")
    assert [abs(t["bp"]) for t in b.top()] == list(range(50,40,-1))
    assert [abs(t["bp"]) for t in b.top(True)] == list(range(28,18,-1))
    for code, gap in (("injected", 1), ("secondary", float("nan"))):
        with pytest.raises(ValueError):
            b.record("LAB", code, "2026-01-01", gap)


def test_ex_date_requires_right_listing_currency_and_positive_amount(monkeypatch):
    def events(amount=1, symbol="SPY", currency="USD"):
        data = dict(meta=dict(symbol=symbol, instrumentType="ETF", exchangeTimezoneName="America/New_York",
                              currency=currency), events={"dividends":{"a":dict(
                    date=int(datetime(2026,2,3,1,tzinfo=UTC).timestamp()), amount=amount)}})
        return json.dumps({"chart":{"result":[data]}})
    assert div._events(events(), "SPY") == {"2026-02-02":1}
    for payload in (events(-1), events(symbol="ALT"), events(currency="EUR")):
        with pytest.raises(ValueError):
            div._events(payload,"SPY")
    b = book()
    monkeypatch.setattr(div, "FUNDS", {"LAB":"SPY"})
    b.specs["LAB"].update(feed="yahoo", symbol="SPY")
    def offline(*args, **kwargs):
        raise TimeoutError()
    monkeypatch.setattr(div.transport, "get_bytes", offline)
    div.load(b)
    assert not b.dividends


def test_recent_means_venue_sessions_not_last_twenty_prints():
    b = book()
    days = b.dates("LAB")
    b.meta["LAB"]["expected"] = days[-1]
    d = a.Book(b.specs, b.meta, b.data)
    d.record("LAB", "iv_band", days[0], 1, "vol_pt", "iv_range")
    d.record("LAB", "iv_band", days[-1])
    assert d.results()["LAB"]["iv_band"]["status"] == "fail"
    assert d.results(True)["LAB"]["iv_band"]["status"] == "pass"
    b.meta["LAB"]["expected"] = "2026-12-11"
    d = a.Book(b.specs, b.meta, b.data)
    d.record("LAB", "iv_band", days[-1])
    assert d.results(True)["LAB"]["iv_band"]["status"] == "skip"


def test_audit_exception_never_blocks_receipt_or_index(monkeypatch):
    # Codex P1 on #424: checks only flag. A failing check must not stop publication.
    monkeypatch.delenv("GITHUB_STEP_SUMMARY", raising=False)
    lab = runpy.run_path(str(Path(__file__).with_name("test_history_engine.py")))
    store, provider, now = lab["Memory"](), lab["Lab"](), lab["NOW"]
    def boom(*args, **kwargs):
        raise RuntimeError("synthetic check failure")
    monkeypatch.setattr(a, "check", boom)
    refresh(store, [lab["spec"](0)], provider, "full", "9-1", now)
    doc = unpack(store.index)
    assert "accuracy_report" not in doc
    assert all("accuracy" not in s for s in doc["series"])
    assert doc["series"][0]["rows"] > 0
    assert store.audit["9-1"]["accuracy"] == {"error": "RuntimeError"}


def test_carried_prior_count_does_not_ratchet_across_runs():
    # An older worst date that is no longer re-tested plus a sealed breach used
    # to add their counts on every run until the ingest refused n > 100,000.
    prev, seen = None, []
    for run in range(6):
        b = book(previous=prev)
        days = b.dates("LAB")
        for i, day in enumerate(days):
            if run and i == 0:
                continue
            b.record("LAB", "jumps", day, (9.0 if i == 0 else 5.0) if i < 2 else None, "%", "unconfirmed_move")
        rec = b.index_record("LAB")
        prev = {"LAB": {"accuracy": rec}}
        seen.append((rec["prior"]["jumps"]["n"], rec["prior"]["jumps"]["failures"]))
    assert len(set(seen)) == 1 and seen[0][0] <= 42


def test_inflated_prior_count_is_capped_by_sessions_tested_now():
    b = book()
    days = b.dates("LAB")
    for i, day in enumerate(days):
        b.record("LAB", "jumps", day, 9.0 if i == 0 else None, "%", "unconfirmed_move")
    rec = b.index_record("LAB")
    rec["prior"] = {"jumps": dict(rec["checks"]["jumps"], n=91297, failures=469)}
    c = book(previous={"LAB": {"accuracy": rec}})
    for day in days[1:]:
        c.record("LAB", "jumps", day)
    prior = c.index_record("LAB")["prior"]["jumps"]
    assert prior["n"] == 41 and prior["failures"] == 41
