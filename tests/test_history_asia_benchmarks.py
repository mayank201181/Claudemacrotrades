"""Synthetic benchmark workbooks only. Never contact a publisher during pytest."""
from collections import Counter
from datetime import date
from types import SimpleNamespace

import pytest
import xlrd

from history import asia_benchmarks as hk, catalog, curves, engine


def test_only_verified_benchmark_routes():
    for key in ("HK5Y", "HK10Y"):
        spec = hk.route(key)
        assert spec["unit"] == "bp" and spec["bar_type"] == "close" and spec["calendar"] == "HKD"
        assert spec["source_url"] == "https://www.hkgb.gov.hk/en/statistics/closing.html"
        assert key[2:-1] + "-year" in spec["symbol"] and "16:00" in spec["source_note"]
    for key in ("AU30Y", "NZ2Y", "NZ5Y", "NZ10Y", "NO2Y"):
        assert hk.route(key) is None and hk.BLOCKED[key]
    assert hk.route("HK2Y") is None


class Sheet:
    """Subset of the xlrd interface used by the three layouts."""
    def __init__(self, cells):
        self.cells = cells

    @property
    def nrows(self):
        return 1 + max(i for i, j in self.cells)

    def cell_value(self, i, j):
        value = self.cells.get((i, j), "")
        if isinstance(value, date):
            return (value - date(1899, 12, 30)).days
        return value

    def cell_type(self, i, j):
        value = self.cells.get((i, j), "")
        return {date: xlrd.XL_CELL_DATE, str: xlrd.XL_CELL_TEXT, float: xlrd.XL_CELL_NUMBER}[type(value)]

    def row_values(self, i):
        return [self.cell_value(i, j) for j in range(16)]


def generated(stamp, tenor):
    return float(date.fromisoformat(stamp).day + tenor) / 8


@pytest.fixture
def fixture(monkeypatch):
    sheets = {
        hk.LEGACY: Sheet({(3, 13): "(percent per annum)", (10, 8): "Closing Reference Rates",
                          (14, 3): "5-year**", (14, 10): "5-year**", (14, 11): "10-year**"}),
        hk.ARCHIVE: Sheet({(4, 0): "HKD-denominated bonds", (4, 15): "(percent per annum)",
                           (11, 10): "Closing Reference Pricings", (15, 4): "5-year",
                           (15, 11): "5-year", (15, 13): "10-year"}),
        hk.DAILY: Sheet({(0, 0): "Daily HKD Institutional Government Bond Closing Reference Pricings",
                         (2, 0): "Benchmark issues", (4, 0): "Tenor", (9, 0): "Date",
                         (4, 5): "5-year", (4, 9): "10-year", (8, 6): "Yield", (8, 10): "Yield",
                         (9, 6): "(%)", (9, 10): "(%)"}),
    }
    for url, day_col, col, tenor, row, boundary in (
            (hk.LEGACY, 0, 10, 5, 20, "2024-12-03"), (hk.LEGACY, 0, 11, 10, 22, "2025-01-14"),
            (hk.ARCHIVE, 2, 11, 5, 20, "2024-12-04"), (hk.ARCHIVE, 2, 13, 10, 21, "2025-01-15"),
            (hk.DAILY, 0, 6, 5, 12, "2025-01-16"), (hk.DAILY, 0, 10, 10, 12, "2025-01-16")):
        sheet = sheets[url]
        sheet.cells[row, day_col] = date.fromisoformat(boundary)
        sheet.cells[row, col] = generated(boundary, tenor)
        if url == hk.DAILY:
            sheet.cells[row, col-1] = generated(boundary, tenor+1)  # the price, never the yield
    for j in (0, 10):  # identical duplicate in the prior programme's archive
        sheets[hk.LEGACY].cells[21, j] = sheets[hk.LEGACY].cells[20, j]

    requests, cache = Counter(), {}

    def download(url, timeout, headers):
        requests[url] += 1
        assert "Mozilla" not in headers["User-Agent"]
        return url

    def once(key, load):
        if key not in cache:
            cache[key] = load()
        return cache[key]

    def workbook(file_contents, **_):
        return SimpleNamespace(datemode=0, sheet_by_name=lambda name: sheets[file_contents],
                               release_resources=lambda: None)

    monkeypatch.setattr(hk.transport, "get_bytes", download)
    monkeypatch.setattr(hk.xlrd, "open_workbook", workbook)
    return sheets, SimpleNamespace(once=once), requests


def test_calendar_splice_correct_units_boundaries_and_shared_reads(fixture):
    sheets, ctx, requests = fixture
    specs = {s["id"]: s for s in catalog.universe()}
    for key, tenor in (("HK5Y", 5), ("HK10Y", 10)):
        spec = {**specs[key], **hk.route(key)}
        batch = hk.fetch(ctx, spec, "2000-01-01", "2025-01-16")
        assert not batch["secondary"] and not batch["prefix"] and not batch["rolls"]
        assert batch["primary"] == [[d, None, None, None, generated(d, tenor)*100]
                                    for d in (*hk.HANDOVER[key], "2025-01-16")]
        bounded = hk.fetch(ctx, spec, *hk.HANDOVER[key])
        assert bounded["primary"] == batch["primary"][:2]
    assert requests == Counter(sheets.keys())


@pytest.mark.parametrize("url,i,j,bad", [
    (hk.DAILY, 8, 6, "Price"), (hk.DAILY, 0, 0, "Daily RMB Institutional Government Bond Closing"),
    (hk.ARCHIVE, 11, 10, "Indicative Reference Pricings"), (hk.ARCHIVE, 15, 11, "7-year"),
    (hk.LEGACY, 21, 10, float("nan")), (hk.LEGACY, 21, 10, generated("2024-12-03", 7)),
    (hk.LEGACY, 21, 0, date(2024, 12, 4)),
])
def test_reject_wrong_table_conflicts_and_shifted_handover(fixture, url, i, j, bad):
    sheets, ctx, _ = fixture
    sheets[url].cells[i, j] = bad
    with pytest.raises(ValueError):
        hk.fetch(ctx, {"id": "HK5Y"}, "2000-01-01", "2025-01-16")


@pytest.fixture
def hk10(monkeypatch):
    spec = next(row for row in curves.universe() if row["id"] == "CRV_HK_GOV_10Y")
    ref = {**next(row for row in catalog.universe() if row["id"] == "HK10Y"), **hk.route("HK10Y")}
    spec.update(hk_reference=ref, second=ref["source"], second_symbol=ref["symbol"],
                second_feed=ref["feed"], prefix=ref["source"],
                prefix_url=ref["source_url"], prefix_note=ref["source_note"])
    days = [date(2026, 12, d).isoformat() for d in range(7, 12)]
    adb = {days[-1]: generated(days[-1], 10)}
    official = {d: generated(d, 10) * 100 for d in days}
    monkeypatch.setattr(curves, "_read", lambda *args: adb)

    def benchmark(ctx, data, start, end):
        assert data == ref
        return dict(primary=[[d, None, None, None, n] for d, n in official.items()], warnings=[])

    monkeypatch.setattr(hk, "fetch", benchmark)
    return spec, days, adb, official


@pytest.mark.parametrize("gap,eligible", [(2, True), (-2, True), (2.01, False), (-2.01, False)])
def test_hk10_splice_tolerance_and_never_replace_adb(hk10, gap, eligible):
    spec, days, adb, official = hk10
    official[days[-1]] += gap
    feed = curves.fetch(None, spec, days[0], days[-1])
    assert feed["secondary"][-1][-1] == official[days[-1]] / 100
    item, shard, audit = engine.merge(spec, None, feed, days[-1], full=True)
    assert shard["c"][-1] == adb[days[-1]]
    assert audit["overlap"] == 1 and audit["mismatches"] == int(not eligible)
    if eligible:
        assert item["prefix_last"] == days[-2] and item["splice"] == days[-1]
        assert shard["d"] == days and audit["prefix_check"]["overlap"] == 1
    else:
        assert not item["prefix_last"] and shard["d"] == days[-1:]
        assert "hkgb_boundary_mismatch" in audit["warnings"]


@pytest.mark.parametrize("missing,reason", [(-1, "hkgb_boundary_no_overlap"), (-2, "hkgb_boundary_gap")])
def test_hk10_absent_boundary_retains_secondary_for_audit(hk10, missing, reason):
    spec, days, _, official = hk10
    del official[days[missing]]
    feed = curves.fetch(None, spec, days[0], days[-1])
    assert not feed["prefix"] and len(feed["secondary"]) == len(official)
    assert reason in feed["warnings"]


@pytest.mark.parametrize("breach", [True, False])
def test_hk10_prior_boundary_checked_and_missing_adb_days_stay_missing(hk10, breach):
    spec, days, adb, official = hk10
    date0 = days[2]
    first = generated(date0, 10)
    old = dict(primary=[[date0, None, None, None, first]])
    prior, shard, _ = engine.merge(spec, None, old, date0, full=True)
    spec["hk_boundary"] = (date0, first)
    official[date0] += 3 if breach else 1
    feed = curves.fetch(None, spec, days[0], days[-1])
    item, data, audit = engine.merge(spec, shard, feed, days[-1], full=True, prior_meta=prior)
    assert bool(item["prefix_last"]) is not breach
    assert data["d"] == ([] if breach else days[:2]) + [date0, days[-1]]
    assert data["c"][-2:] == [first, adb[days[-1]]]
    assert ("hkgb_boundary_mismatch" in audit["warnings"]) is breach
