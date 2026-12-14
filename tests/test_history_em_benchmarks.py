"""A64. Synthetic TPEx layout only, with no reports or market history in Git."""
import json
from contextlib import contextmanager
from datetime import date, timedelta
from types import SimpleNamespace

import pytest
import requests

from history import catalog, em_benchmarks as em, sources
from history.feed_tapes import NoPrints


LAST = date(2026, 12, 11)
LABEL = LAST.strftime("%Y/%m/%d")
EARLIER = (LAST - timedelta(days=1)).strftime("%Y/%m/%d")


def routed():
    return [{**spec, **override} for spec in catalog.universe()
            if (override := em.route(spec["id"]))]


def test_legacy_maturities_are_disjoint_from_gaps():
    rows = routed()
    assert {s["id"] for s in rows} == {"TW2Y", "TW5Y", "TW10Y", "TW30Y"}
    for s in rows:
        assert s["calendar"] == "TWD" and s["unit"] == "bp" and s["bar_type"] == "close"
        assert s["source_url"] == em.PAGE and s["symbol"] == "BDdys100:" + s["id"][2:]
    assert len(em.BLOCKED) == 14 and all(em.BLOCKED.values())
    assert all(em.route(k) is None for k in (*em.BLOCKED, "TW20Y", "MX2Y", "TWD5Y"))


@pytest.fixture()
def panel(monkeypatch):
    # Noon reference, stale carried yield and actual average differ deliberately.
    data = {3: ["Year", "Bond", "Average Yield(%)", "", "", "", "", "",
                "Trading Value (NTD$)", "Last Trading Date"]}
    for i, year in enumerate((2, 5, 10, 20, 30), 4):
        data[i] = [year, f"A0000{i}", i / 4, None, None, None, i, None,
                   0 if i == 5 else 1, EARLIER if i == 5 else LABEL]
    sheet = SimpleNamespace(row_values=data.__getitem__, cell_value=lambda i, j: "日期 Date：" + LABEL)

    @contextmanager
    def workbook(**kwargs):
        yield SimpleNamespace(sheet_by_name={"BDdys100": sheet}.__getitem__)

    monkeypatch.setattr(em.xlrd, "open_workbook", workbook)
    return data


def test_actual_traded_yield_only_and_bp_once(panel):
    result = em._parse(b"", LAST)
    assert 5 not in result
    assert result[2] == panel[4][2] * 100
    assert result[10] != panel[6][6] * 100
    with pytest.raises(ValueError, match="identity"):
        em._parse(b"", LAST - timedelta(days=1))


@pytest.mark.parametrize("row,col,value", [
    (3, 2, "Average Price"), (4, 0, 5), (4, 2, float("nan")), (4, 9, EARLIER),
    (4, 1, "corporate"), (4, 8, -1),
])
def test_wrong_units_duplicate_maturity_or_stale_dated_trade_rejected(panel, row, col, value):
    panel[row][col] = value
    with pytest.raises(ValueError):
        em._parse(b"", LAST)


def test_listing_binds_report_month_and_file(monkeypatch):
    path = f"/storage/bond_zone/tradeinfo/govbond/{LAST:%Y/%Y%m}/BDdys100.{LAST:%Y%m%d}-E.xls"
    entry = [LABEL, path]
    body = {"date": "20261231", "stat": "ok", "tables": [{
        "fields": ["Date", "Daily Benchmarks Yield Download (XLS)"], "data": [entry]}]}
    monkeypatch.setattr(em, "_get", lambda url: json.dumps(body).encode())
    month = LAST.replace(day=1)
    assert em._files(month) == {LAST: em.HOST + path}
    for bad in ("https://example.org/report.xls", path.replace("BDdys100", "BDdys020"),
                path.replace("20261211", "20261210")):
        entry[1] = bad
        with pytest.raises(ValueError, match="listing"):
            em._files(month)


def test_one_panel_per_run_no_print_distinct_from_failed_fetch(monkeypatch):
    calls = []
    def quiet(first, last):
        calls.append((first, last))
        return {last: {}}
    monkeypatch.setattr(em, "_panel", quiet)
    for full, days in ((True, 183), (False, 35)):
        first = "1800-01-01" if full else str(LAST - timedelta(days=100))
        ctx = sources.Context([], first, str(LAST), full)
        for spec in routed():
            with pytest.raises(NoPrints):
                em.fetch(ctx, spec, first, str(LAST))
        assert calls[-1] == (LAST - timedelta(days=days-1), LAST)
    assert len(calls) == 2

    def offline(first, last):
        raise requests.Timeout()
    monkeypatch.setattr(em, "_panel", offline)
    with pytest.raises(requests.Timeout):
        em.fetch(sources.Context([], first, str(LAST), False), routed()[0], first, str(LAST))


def test_absent_newest_report_fails_closed(monkeypatch):
    monkeypatch.setattr(em, "_files", lambda month: {LAST-timedelta(days=1): "file"})
    with pytest.raises(ValueError, match="Latest"):
        em._panel(LAST-timedelta(days=1), LAST)


def test_shared_files_filter_dates_and_remain_close_only(monkeypatch):
    days = [LAST - timedelta(days=n) for n in (2, 1, 0)]
    monkeypatch.setattr(em, "_files", lambda month: {d: str(d) for d in days})
    fetched = []
    monkeypatch.setattr(em, "_get", lambda url: fetched.append(url))
    monkeypatch.setattr(em, "_parse", lambda raw, d: {term: d.day + term for term in em.TERMS.values()})
    ctx = sources.Context([], str(days[1]), str(LAST), False)
    for spec in routed():
        rows = em.fetch(ctx, spec, str(days[1]), str(LAST))["primary"]
        assert rows == [[str(d), None, None, None, d.day + em.TERMS[spec["id"]]] for d in days[1:]]
    assert sorted(fetched) == [str(d) for d in days]


def test_revisions_require_complete_input_but_old_download_gap_is_reported(monkeypatch):
    first = LAST - timedelta(days=50)
    spec = routed()[0]
    monkeypatch.setattr(em, "_files", lambda month: {first: "archive", LAST: "recent"})
    def download(url):
        if url == "archive":
            raise requests.Timeout()
        return b"fixture"
    monkeypatch.setattr(em, "_get", download)
    monkeypatch.setattr(em, "_parse", lambda raw, d: {em.TERMS[spec["id"]]: d.day})
    def fetch():
        ctx = sources.Context([], str(first), str(LAST), True)
        return em.fetch(ctx, spec, str(first), str(LAST))
    packet = fetch()
    assert packet["primary"][0][0] == str(LAST)
    assert str(first) in packet["warnings"][0]
    monkeypatch.setattr(em, "_parse", lambda raw, d: {})
    with pytest.raises(ValueError, match="Incomplete TPEx"):
        fetch()
    first = LAST - timedelta(days=10)
    with pytest.raises(requests.Timeout):
        fetch()


def test_tpex_reads_latest_directory_before_old_timeout(monkeypatch):
    first = date(2026, 9, 1)
    calls = []

    def listing(month):
        calls.append(month.month)
        if month.month == 10:
            raise requests.Timeout()
        return {LAST if month.month == 12 else month: "sample"}

    monkeypatch.setattr(em, "_files", listing)
    monkeypatch.setattr(em, "_get", lambda url: b"")
    monkeypatch.setattr(em, "_parse", lambda raw, d: {2: d.day})
    panel = em._panel(first, LAST)
    assert calls == [12, 11, 10]
    assert panel[LAST] and panel[date(2026, 10, 31)] is None
    assert all(d >= date(2026, 10, 31) for d in panel)


def test_archive_access_denial_cannot_be_masked_as_a_gap(monkeypatch):
    def listing(month):
        if month.month == 10:
            response = requests.Response()
            response.status_code = 403
            raise requests.HTTPError(response=response)
        return {LAST: "file"}
    monkeypatch.setattr(em, "_files", listing)
    monkeypatch.setattr(em, "_get", lambda url: b"")
    monkeypatch.setattr(em, "_parse", lambda raw, d: {2: d.day})
    with pytest.raises(requests.HTTPError):
        em._panel(date(2026, 9, 1), LAST)


def test_latest_report_and_entire_revision_window_mandatory(monkeypatch):
    earliest = LAST - timedelta(days=em.REFRESH_DAYS - 1)
    monkeypatch.setattr(em, "_files", lambda month: {LAST: "new", earliest: "early"})

    def get(url):
        if url == "early":
            raise requests.Timeout()
        return b""

    monkeypatch.setattr(em, "_get", get)
    monkeypatch.setattr(em, "_parse", lambda raw, d: {2: d.day})
    with pytest.raises(requests.Timeout):
        em._panel(date(2026, 10, 1), LAST)


def test_tpex_retries_timeout_only_and_names_network_failures(monkeypatch):
    from history.diagnostics import failure_code
    attempts = []
    denied = requests.Response()
    denied.status_code = 403

    def download(url, timeout, headers, allow_redirects):
        assert not allow_redirects and timeout[1] > 14 and 'MacroDesk' in headers['User-Agent']
        attempts.append(url)
        if len(attempts) == 1:
            raise requests.Timeout()
        return denied

    monkeypatch.setattr(em.requests, "get", download)
    monkeypatch.setattr(em.time, "sleep", lambda n: None)
    with pytest.raises(requests.HTTPError) as refused:
        em._get(em.PAGE)
    assert attempts == [em.PAGE, em.PAGE]
    assert failure_code(refused.value) == "http_403"
    assert failure_code(requests.ConnectTimeout()) == "timeout"
    assert failure_code(requests.ReadTimeout()) == "timeout"
    assert failure_code(requests.ConnectionError()) == "network"


def test_archive_deadline_never_truncates_the_revision_window(monkeypatch):
    earliest = LAST - timedelta(days=em.REFRESH_DAYS - 1)
    old = date(2026, 10, 31)
    monkeypatch.setattr(em, "ARCHIVE_SECONDS", 0)
    monkeypatch.setattr(em, "_files", lambda month: {LAST: "file", earliest: "file"})
    monkeypatch.setattr(em, "_get", lambda url: b"")
    monkeypatch.setattr(em, "_parse", lambda raw, d: {2: d.day})
    panel = em._panel(date(2026, 9, 1), LAST)
    assert panel == {LAST: {2: LAST.day}, earliest: {2: earliest.day}, old: None}


def test_archive_timeout_next_to_denial_still_surfaces_denial(monkeypatch):
    old = date(2026, 10, 30)
    files = {LAST: "new", old: "timeout", old - timedelta(days=1): "refusal"}
    monkeypatch.setattr(em, "_files", lambda month: files)

    def fetch(url):
        if url == "timeout":
            raise requests.Timeout()
        if url == "refusal":
            denied = requests.Response()
            denied.status_code = 403
            raise requests.HTTPError(response=denied)
        return b""

    monkeypatch.setattr(em, "_get", fetch)
    monkeypatch.setattr(em, "_parse", lambda raw, d: {2: d.day})
    with pytest.raises(requests.HTTPError):
        em._panel(date(2026, 9, 1), LAST)


@pytest.mark.parametrize("width,year", [(8, 2007), (10, 2010), (10, 2015)])
def test_legacy_tpex_workbooks_bind_transaction_date_and_exclude_carried_rows(panel, monkeypatch, width, year):
    day = LAST.replace(year=year)
    text = day.strftime("%Y / %m / %d")
    panel[3][1] = "Securities"
    panel[3][8:] = ["Amount", "Last Trade Date"]
    for n in range(4, 9):
        if n != 5:
            panel[n][-1] = text
    if year < 2012:
        panel[8] = ["Footnote"] + [""] * 9
    if width == 8:
        for row in panel.values():
            del row[6:8]
    with em.xlrd.open_workbook() as book:
        sheet = book.sheet_by_name(em.REPORT)
        monkeypatch.setattr(sheet, "cell_value", lambda i, j: "日期 Date：" + text)
    expected = {2, 10, 20} if year < 2012 else {2, 10, 20, 30}
    assert em._parse(b"", day).keys() == expected
    panel[4][-1] = EARLIER
    with pytest.raises(ValueError, match="transaction"):
        em._parse(b"", day)
    panel[3][-2] = "Noon reference"
    with pytest.raises(ValueError, match="identity"):
        em._parse(b"", day)


def test_tpex_resumption_only_skips_shared_interior_and_still_reads_last_trade(monkeypatch):
    first = date(2024, 1, 1)
    anchor = date(2026, 7, 1)
    prior = {s["id"]: dict(s, first=str(first), last=str(LAST), rows=len(s), status="ok") for s in routed()}
    prior["TW30Y"].update(last=str(anchor))
    prior["TW2Y"].update(first=str(first - timedelta(days=90)))
    window = em.covered(prior)
    assert window == (first, anchor)
    prior["TW30Y"].update(status="failed")
    assert em.covered(prior) is None
    calls = []

    def directory(month):
        calls.append(month)
        return {LAST if month.month == LAST.month and month.year == LAST.year else month: "file"}

    monkeypatch.setattr(em, "_files", directory)
    monkeypatch.setattr(em, "_get", lambda url: b"")
    monkeypatch.setattr(em, "_parse", lambda raw, d: {2: d.day})
    older = date(2023, 12, 1)
    result = em._panel(older, LAST, resume=window)
    assert {older, anchor, LAST} <= result.keys()
    assert not any(first <= month < anchor for month in calls)


def test_tpex_full_writer_uses_archive_once_and_keeps_sparse_prints(monkeypatch):
    from datetime import UTC, datetime
    from history import extensions
    from history.run import refresh
    from history.store import unpack

    calls = []
    earlier = LAST.replace(year=2015)

    def snapshot(first, last, *, resume=None):
        calls.append((first, last, resume))
        return {earlier: {term: earlier.day + term for term in em.TERMS.values()}, last: {2: last.day}}

    class Store:
        index = None
        shards = {}

        def transfer(self, payload=None, **kwargs):
            if payload is None:
                return self.index
            if "previous" in kwargs:
                self.index = payload
            if "id" in kwargs:
                self.shards[kwargs["id"]] = unpack(payload)

        def load(self, item):
            return self.shards[item["id"]]

    store = Store()
    monkeypatch.setattr(em, "_panel", snapshot)
    specs = [s for s in extensions.universe() if s["id"] in em.TERMS]
    now = datetime(2026, 12, 13, tzinfo=UTC)
    summary = refresh(store, specs, sources, "full", "1-1", now)
    assert summary["failed"] == 0
    assert calls == [(em.ARCHIVE_FIRST, LAST, None)]
    assert all(shard["d"][0] == str(earlier) for shard in store.shards.values())
    assert store.shards["TW30Y"]["d"] == [str(earlier)]
    assert store.shards["TW2Y"]["d"][-1] == str(LAST)


@pytest.mark.parametrize("key", ["SET", "FTXIN9"])
def test_cash_snapshot_below_depth_until_a_second_distinct_date(key):
    from history import engine, extensions
    spec = next(s for s in extensions.universe() if s["id"] == key)
    yesterday = LAST - timedelta(days=1)
    snapshot = {"primary": [[str(yesterday), None, None, None, yesterday.day]]}
    old, shard, _ = engine.merge(spec, None, snapshot, str(LAST), full=True)
    assert old["status"] == "below_depth" and old["rows"] == 1
    assert engine.freshness(old, str(LAST), [])["stale"] == 1
    again, _, _ = engine.merge(spec, shard, snapshot, str(LAST), prior_meta=old)
    assert again["status"] == "below_depth"
    today = {"primary": [[str(LAST), None, None, None, LAST.day]]}
    item, data, _ = engine.merge(spec, shard, today, str(LAST), prior_meta=old)
    assert item["status"] == "ok" and data["d"] == [str(yesterday), str(LAST)]


@pytest.mark.parametrize("code", [525, 522])
def test_old_month_cloudflare_origin_error_ends_scan_at_a_logged_boundary(monkeypatch, code):
    def listing(month):
        if month.month == 10:
            response = requests.Response()
            response.status_code = code
            raise requests.HTTPError(response=response)
        return {LAST if month.month == 12 else month: "sample"}
    monkeypatch.setattr(em, "_files", listing)
    monkeypatch.setattr(em, "_get", lambda url: b"")
    monkeypatch.setattr(em, "_parse", lambda raw, d: {2: d.day})
    panel = em._panel(date(2026, 9, 1), LAST)
    assert panel[LAST] and panel[date(2026, 10, 31)] is None
