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
        if path.is_file():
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
        payload = transport.get_bytes(
            url, timeout=35, headers={"User-Agent": "Mozilla/5.0"}
        )
        if payload.lstrip().lower().startswith((b"<!doctype", b"<html")):
            raise ValueError("HTML instead of official observations: " + stem)
        temp = path.with_suffix(".tmp")
        temp.write_bytes(gzip.compress(payload, compresslevel=5, mtime=0))
        os.replace(temp, path)
        path.with_suffix(".url").write_text(url + "\n")
        path.with_suffix(".sha256").write_text(
            hashlib.sha256(payload).hexdigest() + "\n"
        )
        return payload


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


def _treasury(symbol, directory, now, mode, window):
    long_code, short_code = SLOPES[symbol]
    columns = [v[2:-1] + " yr" for v in (long_code, short_code)]
    pieces = []
    # All legs must exist on the same publisher row. The discontinued 30-year
    # observations in 2002–06 stay absent, without interpolation or proxies.
    for segment in ["1990-2023", *range(2024, now.year + 1)]:
        url = market_sources.TREASURY + "par-yield-curve-rates-" + str(segment) + ".csv"
        data = _snapshot(
            directory,
            "ust" + str(segment),
            url,
            mode,
            window,
            fixed=(segment != now.year),
        )
        frame = pd.read_csv(io.BytesIO(data), encoding="utf-8-sig")
        frame.columns = [c.lower().strip() for c in frame]
        if not {"date", *columns}.issubset(frame):
            raise ValueError("Treasury archive lacks requested dates/tenors")
        legs = frame[columns].apply(pd.to_numeric, errors="coerce")
        spread = (legs.iloc[:, 0] - legs.iloc[:, 1]) * 100
        spread.index = pd.to_datetime(frame["date"], format="%m/%d/%Y")
        pieces.append(spread)
    return (
        pd.concat(pieces),
        f"US Treasury same-date par curve {columns[0]} minus {columns[1]}, bp; close only",
    )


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
