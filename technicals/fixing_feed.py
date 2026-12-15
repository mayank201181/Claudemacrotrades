"""Official once-daily benchmarks, retaining each fixing as a close only.

ECB spot yields and synchronized US Treasury par-curve slopes are in bp.
EIA observations retain the agency's physical spot price unit. The caller sets
unobserved open/high/low to missing, and applies the applicable service clock.
"""

from __future__ import annotations

import gzip
import hashlib
import io
import os
import threading
from functools import lru_cache
from pathlib import Path
from urllib.parse import urlencode

import pandas as pd
import xlrd
from hybrid import market_sources, transport


ENERGY = {s + "_SPOT": series for s, series in market_sources.ENERGY.items()}
ECB = {"EU2Y", "EU10Y"}
SLOPES = market_sources.SLOPES
SYMBOLS = set(ENERGY) | ECB | set(SLOPES)
# Protect shared Treasury responses when the three slopes refresh concurrently.
_LOCKS = {key: threading.Lock() for key in ("Treasury", *ENERGY, *ECB)}


def _snapshot(directory, stem, url, mode, window, *, fixed=False):
    """Keep versioned originals. A cold run fetches; replay never touches HTTP."""
    directory.mkdir(parents=True, exist_ok=True)
    name = stem + ("_fixed" if fixed else "_" + window)
    path = directory / (name + ".gz")
    lock_key = "Treasury" if stem.startswith("ust") else stem
    with _LOCKS[lock_key]:
        if path.is_file() and not (mode == "refresh" and stem in ECB):
            return gzip.decompress(path.read_bytes())
        if mode == "replay":
            candidates = sorted(directory.glob(stem + "_*.gz"))
            if not fixed:
                candidates = [
                    x for x in candidates if x.stem.rsplit("_", 1)[-1] <= window
                ]
            if not candidates:
                raise FileNotFoundError("Missing frozen official response: " + name)
            return gzip.decompress(candidates[-1].read_bytes())
        payload = _download(url, stem)
        _save_snapshot(path, url, payload)
        return payload


def _download(url, stem):
    payload = transport.get_bytes(url, timeout=35, headers={"User-Agent": "Mozilla/5.0"})
    if payload.lstrip().lower().startswith((b"<!doctype", b"<html")):
        raise ValueError("HTML instead of official observations: " + stem)
    return payload


def _save_snapshot(path, url, payload):
    temp = path.with_suffix(".tmp")
    temp.write_bytes(gzip.compress(payload, compresslevel=5, mtime=0))
    os.replace(temp, path)
    path.with_suffix(".url").write_text(url + "\n")
    path.with_suffix(".sha256").write_text(hashlib.sha256(payload).hexdigest() + "\n")


@lru_cache(maxsize=4)
def _current_us_curve(directory, stem, url, revision):
    # Called under the Treasury lock. A new run rechecks the publisher even
    # within the same half-day. Keep a new disk vintage only for changed bytes.
    directory.mkdir(parents=True, exist_ok=True)
    eligible = sorted(p for p in directory.glob(stem + "_*.gz") if p.stem.rsplit("_", 1)[-1] <= revision)
    previous = gzip.decompress(eligible[-1].read_bytes()) if eligible else None
    try:
        body = _download(url, stem)
        frame = pd.read_csv(io.BytesIO(body), encoding="utf-8-sig")
        frame.columns = [str(col).lower().strip() for col in frame]
        tenors = ["2 yr", "5 yr", "10 yr", "30 yr"]
        if (frame.empty or not {"date", *tenors}.issubset(frame)
                or not frame[tenors].apply(pd.to_numeric, errors="coerce").notna().any().any()):
            raise ValueError("Empty or invalid Treasury curve response")
        pd.to_datetime(frame["date"], format="%m/%d/%Y", errors="raise")
    except (OSError, ValueError, RuntimeError):
        # Cache the failed attempt for this acquisition clock too. Each leg
        # observes the same last valid file, or the same unavailable result.
        return previous
    if body != previous:
        _save_snapshot(directory / f"{stem}_{revision}.gz", url, body)
    return body


def _energy(symbol, directory, now, mode, window):
    name, sector, code, _ = ENERGY[symbol]
    url = f"https://www.eia.gov/dnav/{sector}/hist_xls/{code}d.xls"
    raw = _snapshot(directory, symbol, url, mode, window)
    book = xlrd.open_workbook(file_contents=raw)
    sheet = book.sheet_by_name("Data 1")
    if sheet.cell_value(1, 1).strip().upper() != code:
        raise ValueError("Unexpected EIA XLS Sourcekey for " + symbol)
    rows = {
        pd.Timestamp(xlrd.xldate_as_datetime(d.value, book.datemode)): float(
            value.value
        )
        for d, value in zip(sheet.col(0), sheet.col(1))
        if d.ctype == xlrd.XL_CELL_DATE and value.ctype == xlrd.XL_CELL_NUMBER
    }
    return pd.Series(
        rows, dtype=float
    ), f"EIA {code}, {name}, daily physical spot assessment; close only"


def _ecb(symbol, directory, now, mode, window):
    key = "B.U2.EUR.4F.G_N_A.SV_C_YM.SR_" + symbol[2:]
    # dataonly retains the full verified series key, observation date and value.
    params = {
        "startPeriod": "2000-01-01",
        "endPeriod": str(now.date()),
        "format": "csvdata",
        "detail": "dataonly",
    }
    url = (
        "https://data-api.ecb.europa.eu/service/data/YC/"
        + key
        + "?"
        + urlencode(params)
    )
    raw = _snapshot(directory, symbol, url, mode, window)
    frame = pd.read_csv(io.BytesIO(raw))
    if set(frame["KEY"].dropna()) != {"YC." + key}:
        raise ValueError("Unexpected ECB series key for " + symbol)
    values = pd.Series(
        pd.to_numeric(frame["OBS_VALUE"], errors="coerce").to_numpy() * 100,
        index=pd.to_datetime(frame["TIME_PERIOD"]),
    )
    return (
        values,
        f"ECB YC.{key}, euro-area AAA continuously compounded spot yield in bp; close only",
    )


def _treasury(symbol, directory, now, mode, window, *, start_year=1990, end_year=None):
    # The straight tenors and the spreads read identical columns of identical
    # private Treasury snapshots. A blank leg can never produce a dated spread.
    codes = SLOPES.get(symbol, (symbol,))
    columns = [v[2:-1] + " yr" for v in codes]
    pieces = []
    # All legs must exist on the same publisher row. The discontinued 30-year
    # observations in 2002–06 stay absent, without interpolation or proxies.
    last_year = min(now.year, end_year or now.year)
    if symbol in SLOPES and end_year is None:
        from scripts.freshness import DAY, prior_close
        from .data import clock

        # Revalidate December until the first close of the new year falls due.
        last_year = prior_close(clock(symbol, now)[0].date() + DAY, "XSIF", "daily").year
    segments = ["1990-2023"] if start_year <= 2023 else []
    for segment in [*segments, *range(max(2024, start_year), last_year + 1)]:
        url = market_sources.TREASURY + "par-yield-curve-rates-" + str(segment) + ".csv"
        stem = "ust" + str(segment)
        if segment == now.year or (symbol in SLOPES and segment == last_year and end_year is None):
            revision = window + "-" + now.strftime("%H%M%S%f")
            if mode == "replay":
                data = _snapshot(directory, stem, url, mode, revision)
            else:
                with _LOCKS["Treasury"]:
                    data = _current_us_curve(directory, stem, url, revision)
                if data is None:
                    raise ValueError("No valid current-year Treasury snapshot")
        else:
            data = _snapshot(directory, stem, url, mode, window, fixed=True)
        frame = pd.read_csv(io.BytesIO(data), encoding="utf-8-sig")
        frame.columns = [c.lower().strip() for c in frame]
        if not {"date", *columns}.issubset(frame):
            raise ValueError("Treasury archive lacks requested dates/tenors")
        legs = frame[columns].apply(pd.to_numeric, errors="coerce")
        values = legs.iloc[:, 0] if len(codes) == 1 else legs.iloc[:, 0] - legs.iloc[:, 1]
        values = values * 100
        values.index = pd.to_datetime(frame["date"], format="%m/%d/%Y")
        pieces.append(values)
    return pd.concat(pieces), f"US Treasury same-date par curve {' minus '.join(columns)}, bp; close only"


def treasury_leg(symbol, root, now, start, end):
    from hybrid.official_yields import TREASURY_PROVIDER

    now = pd.Timestamp(now).tz_convert("UTC")
    window = now.strftime("%Y%m%d") + ("a" if now.hour < 18 else "b")
    values, _ = _treasury(symbol, Path(root) / "raw" / "fixings", now, "refresh", window,
                          start_year=start.year, end_year=end.year)
    values = values.sort_index().loc[str(start):str(end)].dropna()
    if values.index.has_duplicates:
        raise ValueError(f"Duplicate US Treasury session for {symbol}")
    # The official-close interface shared with Hybrid returns percent.
    return {stamp.date().isoformat(): value / 100 for stamp, value in values.items()}, {"provider": TREASURY_PROVIDER}


def get_closes(symbol, root, now, mode):
    now = pd.Timestamp(now)
    if now.tzinfo is None:
        raise ValueError("Timezone-aware observation clock required")
    now = now.tz_convert("UTC")
    if mode not in {"refresh", "backfill", "replay"}:
        raise ValueError("Unknown fixing mode " + mode)
    # Distinguish both scheduled refreshes; reuse the same snapshot per slot.
    window = now.strftime("%Y%m%d") + ("a" if now.hour < 18 else "b")
    directory = Path(root) / "raw" / "fixings"
    if symbol in ECB:
        values, description = _ecb(symbol, directory, now, mode, window)
    elif symbol in ENERGY:
        values, description = _energy(symbol, directory, now, mode, window)
    elif symbol in SLOPES:
        values, description = _treasury(symbol, directory, now, mode, window)
    else:
        raise KeyError(symbol)
    values = values.dropna().sort_index()
    if values.index.has_duplicates:
        raise ValueError("Duplicate dates in official fixing " + symbol)
    values = (
        values.loc["2000-01-01" : str(now.date())].rename("close").rename_axis("date")
    )
    if values.empty:
        raise ValueError("No valid published fixing: " + symbol)
    return values, description
