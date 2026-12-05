"""Private close-only par-swap fixings. Archive validated observations outside Git."""

from __future__ import annotations

import math
from pathlib import Path
from tempfile import NamedTemporaryFile

import pandas as pd
import xlrd

from hybrid import transport


SWAPS = {"HUF5YIRS": "HUF 5Y IRS · MNB BIRS vs 6M BUBOR · 11:00 Budapest fixing"}
CLOCKS = {"HUF5YIRS": ("Europe/Budapest", 11, 0)}
BIRS_URL = "https://www.mnb.hu/letoltes/birs.xls"
BIRS_SOURCE = "Magyar Nemzeti Bank (MNB), 11:00 Budapest BIRS 5Y mid-swap fixing vs 6M BUBOR, bp; close only"
BIRS_INCEPTION = pd.Timestamp("2006-11-15")


def _birs_observations(raw):
    """Select the labelled tenor in each year sheet. The error log is not a rate sheet."""
    book = xlrd.open_workbook(file_contents=raw)
    years = sorted(int(name) for name in book.sheet_names() if len(name) == 4 and name.isdigit())
    if not years or years != list(range(BIRS_INCEPTION.year, years[-1] + 1)):
        raise ValueError("Incomplete MNB BIRS annual workbook")
    observations = {}
    for year in years:
        sheet = book.sheet_by_name(str(year))
        # Older sheets have one Hungarian header; newer ones also have an English header.
        columns = {
            col for row in range(min(2, sheet.nrows)) for col, value in enumerate(sheet.row_values(row))
            if str(value).strip().casefold() in {"5 év", "5 years"}
        }
        if len(columns) != 1:
            raise ValueError(f"Missing or ambiguous MNB BIRS 5Y column in {year}")
        column = columns.pop()
        observed = False
        for day, rate in zip(sheet.col(0), sheet.col(column)):
            if day.ctype != xlrd.XL_CELL_DATE or rate.ctype in (xlrd.XL_CELL_EMPTY, xlrd.XL_CELL_BLANK):
                continue
            stamp = pd.Timestamp(xlrd.xldate_as_datetime(day.value, book.datemode))
            if stamp != stamp.normalize() or rate.ctype != xlrd.XL_CELL_NUMBER or not math.isfinite(rate.value):
                raise ValueError(f"Invalid MNB BIRS dated observation in {year}")
            bp = rate.value * 100  # Source workbook uses percentage points, including legitimate zero/negative rates.
            if stamp in observations and observations[stamp] != bp:
                raise ValueError("Conflicting MNB BIRS observations at annual-sheet boundary")
            observations[stamp] = bp
            observed = True
        if not observed:
            raise ValueError(f"No MNB BIRS observations in {year}")
    values = pd.Series(observations, dtype=float, name="close").sort_index().rename_axis("date")
    if values.index[0] != BIRS_INCEPTION:
        raise ValueError("MNB BIRS inception does not match")
    return values


def _read_snapshot(path):
    frame = pd.read_csv(path, parse_dates=["date"], index_col="date")
    series = frame["close"]
    if (list(frame.columns) != ["close"] or series.empty or series.index[0] != BIRS_INCEPTION
            or not series.index.is_monotonic_increasing or series.index.has_duplicates
            or not series.map(math.isfinite).all()):
        raise ValueError("Invalid private MNB BIRS snapshot")
    return series


def _write_snapshot(path, values):
    with NamedTemporaryFile(dir=path.parent, delete=False) as stream:
        temp = Path(stream.name)
    try:
        values.to_csv(temp, compression={"method": "gzip", "mtime": 0})
        temp.replace(path)
    finally:
        temp.unlink(missing_ok=True)


def get_closes(symbol, root, now, mode):
    """Return a dated Series in bp; replay is offline and uses an as-of snapshot only."""
    if symbol not in SWAPS:
        raise KeyError(symbol)
    now = pd.Timestamp(now)
    if now.tzinfo is None or mode not in {"backfill", "refresh", "replay"}:
        raise ValueError("A timezone-aware fixing clock and valid mode are required")
    zone, hour, minute = CLOCKS[symbol]
    local = now.tz_convert(zone)
    cutoff = local.tz_localize(None).normalize()
    if (local.hour, local.minute) < (hour, minute):
        cutoff -= pd.Timedelta(days=1)
    directory = Path(root) / "raw" / "swaps" / symbol
    directory.mkdir(parents=True, exist_ok=True)
    utc = now.tz_convert("UTC")
    path = directory / utc.strftime("%Y%m%dT%H%M%S.csv.gz")
    previous = max((p for p in directory.glob("*.csv.gz") if p.name <= path.name), default=None)
    cached = _read_snapshot(previous) if previous else None
    if mode == "replay":
        if cached is None:
            raise FileNotFoundError("Missing frozen MNB BIRS snapshot for the requested time")
        return cached.loc[:cutoff], BIRS_SOURCE
    if cached is not None:
        # Re-fetch at the second scheduled slot so an MNB refixing is visible that evening.
        prior_utc = pd.to_datetime(previous.name[:15], format="%Y%m%dT%H%M%S", utc=True)
        same_slot = prior_utc.date() == utc.date() and (prior_utc.hour < 18) == (utc.hour < 18)
        if previous == path or (same_slot and cached.index[-1] >= cutoff):
            return cached.loc[:cutoff], BIRS_SOURCE
    try:
        values = _birs_observations(transport.get_bytes(BIRS_URL, timeout=20)).loc[:cutoff]
        if values.empty or (cached is not None and not cached.index.isin(values.index).all()):
            raise ValueError("MNB BIRS response would discard observed history")
    except (OSError, ValueError, RuntimeError, xlrd.XLRDError):
        if cached is None:
            raise
        return cached.loc[:cutoff], BIRS_SOURCE + "; last verified private snapshot"
    _write_snapshot(path, values)
    return values, BIRS_SOURCE
