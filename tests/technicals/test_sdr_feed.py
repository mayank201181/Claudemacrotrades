"""Synthetic tests for market-date coverage, private replay and price-range isolation."""

from datetime import date
import hashlib

import pandas as pd
import pytest

from technicals import data, real_rates, sdr_feed as feed
from technicals.publish import load_frames


SYMBOL = "USD5YTEST"
SERIES = "USDSOFR"
ASOF = pd.Timestamp("2026-12-05T13:00Z")
LAST = date(2026, 12, 4)


def record(day, n):
    median = 150 + day.toordinal() % 89
    # The first price and the close can lie outside an unweighted decile band.
    return dict(open=median + 9, high=median - 1, low=median - 5,
                close=median, print_count=n, settlement_native=n, settlement_usd=0,
                settlement_undeclared=0)


@pytest.fixture
def asset(monkeypatch):
    monkeypatch.setattr(feed, "ASSETS", {SYMBOL: SERIES})


def save(root, stamp, *, drop=False, thin=False):
    days = feed.sdr_calendars.business_dates("USD", date(2025, 1, 2), LAST)
    rows = {d.isoformat(): record(d, 1 if thin else 7) for d in days}
    rows["2026-11-30"] = record(date(2026, 11, 30), 2)
    rows["2026-11-25"] = dict(record(date(2026, 11, 25), 7), close=None)        # no two late trades agree
    del rows[date(2026, 12, 1).isoformat()]
    if drop:
        rows["2026-12-04"] = record(date(2026, 12, 4), 1)
    series = feed._outputs({SERIES: rows}, date(2025, 1, 1), LAST)
    base = root / "raw" / "sdr-prints" / f"v{feed.sdr_prints.VERSION}"
    output = feed._snapshot_dir(base) / (stamp.strftime("%Y%m%dT%H%M%S") + ".json.gz")
    feed._write_json(output, dict(as_of=stamp.isoformat(), first_report="2025-01-01",
                                  last_report=str(LAST), series=series))
    return rows


def test_native_local_days_and_indicator_ranges(tmp_path, asset):
    source = save(tmp_path, ASOF)
    row, _ = data.get(SYMBOL, tmp_path, ASOF, "replay")
    assert row["status"] == "fresh" and row["expected"] == row["last"] == "2026-12-04"
    assert row["source"] == feed.LABEL and row["bar_type"] == "close-only"
    assert row["instrument_type"] == "sdr_print_median" and row["unit"] == "bp"
    chart = pd.read_csv(tmp_path / "sdr-chart" / (SYMBOL + ".csv"), index_col="date")
    assert list(chart) == feed.COLUMNS
    assert list(chart.loc[["2026-11-25", "2026-11-30", "2026-12-01"], "prints"]) == [7, 2, 0]
    assert chart.loc[["2026-11-25", "2026-11-30", "2026-12-01"], feed.COLUMNS[:4]].isna().all().all()
    assert chart.index[-1] == "2026-12-04" and "2026-11-26" not in chart.index
    active = source["2026-12-04"]
    assert list(chart.loc["2026-12-04"]) == [active[k] for k in feed.COLUMNS[:4]] + [7]
    assert active["open"] > active["high"] and active["close"] > active["high"]
    frames = load_frames(tmp_path, row)
    for frame in frames.values():
        assert frame[["open", "high", "low"]].isna().all().all()
    assert not set(pd.to_datetime(["2026-11-25", "2026-11-30", "2026-12-01"])) & set(frames["D"].index)


def test_a_new_york_day_is_due_with_the_report_of_the_same_date(asset):
    def due(stamp):
        return [str(d.date()) for d in feed.clock(SYMBOL, stamp)]

    assert due("2026-12-22T22:27Z") == ["2026-12-21", "2026-12-18"]     # the report of the 22nd comes after midnight UTC
    assert due("2026-12-23T01:37Z") == ["2026-12-22", "2026-12-18"]
    assert due("2026-12-19T01:37Z") == ["2026-12-18", "2026-12-18"]     # Friday's close also ends the week


def test_the_swap_spread_skips_a_day_without_a_rate(tmp_path, monkeypatch):
    monkeypatch.setattr(feed, "ASSETS", {"USD5YSOFR": SERIES})
    save(tmp_path, ASOF)
    rates = real_rates._swaps(tmp_path, ASOF)
    assert "2026-11-25" not in rates and "2026-11-30" not in rates and "2026-11-27" in rates


def test_cell_stays_stale_for_latest_thin_day_and_refuses_future_snapshot(tmp_path, asset):
    save(tmp_path, ASOF, drop=True)
    row, _ = data.get(SYMBOL, tmp_path, ASOF, "replay")
    assert row["status"] == "stale" and row["last"] == "2026-12-03"
    assert row["expected"] == "2026-12-04" and "print count on 2026-12-04 was 1" in row["reason"]
    newer, _ = data.get(SYMBOL, tmp_path, ASOF + pd.Timedelta(days=3), "replay")
    assert "UTC report coverage ends 2026-12-04" in newer["reason"]
    with pytest.raises(FileNotFoundError):
        feed.prepare(tmp_path, ASOF - pd.Timedelta(minutes=1), mode="replay")


def test_new_failed_depth_gate_suppresses_prior_release(tmp_path, asset):
    save(tmp_path, ASOF)
    previous, _ = data.get(SYMBOL, tmp_path, ASOF, "replay")
    assert previous["rows"]
    later = ASOF + pd.Timedelta(hours=1)
    save(tmp_path, later, thin=True)
    meta, _ = data.get(SYMBOL, tmp_path, later, "replay")
    assert meta["status"] == "unavailable" and meta["rows"] == 0
    assert all(f is None for f in load_frames(tmp_path, meta).values())


def test_rejected_report_keeps_last_verified_version(tmp_path, monkeypatch):
    raw = tmp_path / "zips"
    raw.mkdir()
    directory = tmp_path / "reports"
    directory.mkdir()
    path = raw / "2026-12-01.zip"
    path.write_bytes(b"synthetic-report")
    day = date(2026, 12, 1)
    record = dict(version=feed.sdr_prints.VERSION, date=str(day), roots=[], updates=[], trades=[], evidence={})
    monkeypatch.setattr(feed.sdr_prints, "parse_archive", lambda p: dict(record))
    assert feed._update_report((day, directory, raw)) == (day, "verified")
    before = feed._document(directory, day)
    assert before["source_sha256"] == hashlib.sha256(path.read_bytes()).hexdigest()
    path.write_bytes(b"different-synthetic-report")
    monkeypatch.setattr(feed.sdr_prints, "parse_archive", lambda p: {**record, "date": "2026-11-30"})
    assert feed._update_report((day, directory, raw)) == (day, "ValueError")
    assert feed._document(directory, day) == before


def test_gap_in_reports_never_becomes_a_zero_day(tmp_path, monkeypatch, asset):
    from datetime import timedelta

    first = feed.FIRST_REPORT
    # Represent two years without storing a price or opening real outer ZIPs.
    base = tmp_path / "private"
    directory = base / "reports"
    directory.mkdir(parents=True)
    until = date(2026, 12, 4)
    missing = date(2026, 11, 25)
    for d in feed._days(first, until):
        if d != missing:
            (directory / f"{d}.json.gz").touch()
    monkeypatch.setattr(feed, "_update_report", lambda task: (task[0], "absent"))
    ends = []
    def capture(directory, first, last, zip_dir):
        ends.append(last)
        return {SERIES: {}}
    monkeypatch.setattr(feed, "_aggregate", capture)
    receipt = feed._read_json(feed._refresh(base, ASOF, None, None, 1, False))
    assert ends == [missing - timedelta(days=1)]
    assert receipt["last_report"] == "2026-11-24"
    assert all(row[0] < str(missing) for row in receipt["series"][SERIES]["records"])


def test_a_cold_build_starts_behind_the_reports_dtcc_has_dropped(tmp_path, monkeypatch):
    base, until = tmp_path / "private", date(2026, 12, 4)
    (base / "reports").mkdir(parents=True)
    for d in feed._days(feed.FIRST_REPORT, until):
        if d > date(2024, 12, 20) or d.weekday() >= 5:      # weekend files outlive the weekdays between them
            (base / "reports" / f"{d}.json.gz").touch()
    monkeypatch.setattr(feed, "_update_report", lambda task: (task[0], "absent"))
    monkeypatch.setattr(feed, "_aggregate", lambda directory, first, last, zip_dir: {SERIES: {}})
    receipt = feed._read_json(feed._refresh(base, ASOF, None, None, 1, False))
    assert (receipt["first_report"], receipt["last_report"]) == ("2024-12-21", str(until))
    (base / "reports" / "2025-06-05.json.gz").unlink()      # an interior hole is no expiry
    with pytest.raises(ValueError, match="first missing 2025-06-05"):
        feed._refresh(base, ASOF, None, None, 1, False)


def test_multiple_symbols_share_one_concurrent_refresh(tmp_path, monkeypatch):
    from threading import Event

    symbols = ["TESTFIRST", "ORDINARY", "TESTSECOND"]
    ordinary_ready = Event()
    acquisitions = []
    modes = {}
    monkeypatch.setattr(feed, "ASSETS", {symbols[0]: SERIES, symbols[2]: SERIES})

    def warm(root, now, *, mode):
        acquisitions.append(mode)
        assert ordinary_ready.wait(timeout=5)

    def collect(symbol, root, now, mode):
        modes[symbol] = mode
        if symbol == "ORDINARY":
            ordinary_ready.set()
        return {"asset": symbol, "reason": ""}, []

    monkeypatch.setattr(feed, "prepare", warm)
    monkeypatch.setattr(data, "get", collect)
    rows = data.run(tmp_path, ASOF, "refresh", symbols=symbols, workers=1)
    assert acquisitions == ["refresh"]
    assert modes == {"ORDINARY": "refresh", "TESTFIRST": "replay", "TESTSECOND": "replay"}
    assert [row["asset"] for row in rows] == symbols
