"""US par Treasury and TIPS constant maturities. Signed whole bp internally.

Treasury's two CSV families and FRED's DFII10 / T10YIE are quoted in percent.
A breakeven needs both legs on the observation date. Never fill holidays or
substitute a nearby maturity when the historical 20Y or 30Y node is absent.
"""
from __future__ import annotations

import csv
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from io import StringIO
from urllib.error import HTTPError

from .market_sources import TREASURY

TENORS = (5, 7, 10, 20, 30)
FRED = "https://fred.stlouisfed.org/graph/fredgraph.csv?id="


def _bp(cell):
    if cell.strip().upper() in ("", "NA", "N/A", "."):
        return None
    try:
        x = Decimal(cell.strip()) * 100
    except InvalidOperation as exc:
        raise ValueError("Unexpected US yield field") from exc
    if not x.is_finite() or abs(x) > 3000 or x != x.to_integral_value():
        raise ValueError("Invalid percent quote or resolution")
    return int(x)


def _csv(raw):
    rows = csv.reader(StringIO(raw.decode("utf-8-sig")))
    header = [v.strip().lower() for v in next(rows, [])]
    if not header or len(set(header)) != len(header):
        raise ValueError("Missing or duplicate rate column")
    return header, rows


def fred(raw, symbol, end):
    """Read a single named daily FRED series, ignoring flagged holidays."""
    header, rows = _csv(raw)
    if header[0] not in ("observation_date", "date") or header[1:] != [symbol.lower()]:
        raise ValueError("Wrong FRED series")
    out = {}
    for day, cell in rows:
        parsed = date.fromisoformat(day)
        if day != parsed.isoformat():
            raise ValueError("Invalid FRED observation date")
        if parsed <= end and (bp := _bp(cell)) is not None:
            if day in out:
                raise ValueError("Duplicate FRED observation")
            out[day] = bp
    return out


def treasury(get, real, start, end):
    """Select each archive once, validate par vs real and retain labelled nodes."""
    first = max(start.year, 2003 if real else 1990)
    panel = {t: {} for t in TENORS}
    seen = set()
    if first > end.year:
        return panel
    years = (["2003-2023" if real else "1990-2023"] if first <= 2023 else [])
    years.extend(range(max(first, 2024), end.year + 1))
    stem = "par-real" if real else "par"
    for period in years:
        try:
            raw = get(f"{TREASURY}{stem}-yield-curve-rates-{period}.csv")
        except (FileNotFoundError, HTTPError) as exc:
            # A new year's file can be absent until the first release. Keep
            # the previous observed dates, never bridge a missing interior year.
            if period == end.year and getattr(exc, "code", 404) == 404 and seen:
                break
            raise
        header, rows = _csv(raw)
        if header[0] != "date" or ("2 yr" in header) == real:
            raise ValueError("Wrong Treasury curve family")
        columns = {t: header.index(f"{t} yr") for t in TENORS}
        for row in rows:
            if not row:
                continue
            day = datetime.strptime(row[0], "%m/%d/%Y").date()
            if not start <= day <= end:
                continue
            valid_year = day.year == period if isinstance(period, int) else day.year <= 2023
            if day in seen or not valid_year:
                raise ValueError("Unexpected Treasury observation date")
            seen.add(day)
            for t, j in columns.items():
                if (bp := _bp(row[j])) is not None:
                    panel[t][day.isoformat()] = bp
    return panel


def breakeven(nominal, real):
    return {day: level - real[day] for day, level in nominal.items() if day in real}


def ten_year(tips, inflation, nominal, real):
    """Prefer the FRED pair, then use matched Treasury legs. Omit conflicts."""
    out = {}
    for day in sorted((tips.keys() & inflation.keys()) | (nominal.keys() & real.keys())):
        r = tips.get(day, real.get(day))
        b = inflation[day] if day in inflation else nominal[day] - real[day]
        if real.get(day, r) != r or nominal.get(day, r + b) != r + b:
            continue
        source = "FRED" if day in tips and day in inflation else "US Treasury"
        out[day] = [r, b, source]
    return out
