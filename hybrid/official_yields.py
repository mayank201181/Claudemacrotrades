"""Dated domestic-currency official yields, in percent, shared by the desk feeds."""
from __future__ import annotations

from datetime import date, datetime
from io import BytesIO
import math
from zipfile import BadZipFile, ZipFile

from openpyxl import load_workbook
from openpyxl.utils.exceptions import InvalidFileException

from . import market_sources, transport

TREASURY_PROVIDER = "US Treasury par curve, indicative bid near 15:30 New York"
BOE_PAR = "Bank of England published nominal par yield (IUDMNPY)"
BOE_FITTED = "10Y par calculated from Bank of England closing nominal spot curve"
BOE_BOOK = "https://www.bankofengland.co.uk/-/media/boe/files/statistics/yield-curves/latest-yield-curve-data.zip"
US = frozenset({"US2Y", "US5Y", "US10Y", "US30Y"})
ECB = frozenset({"EU2Y", "EU10Y"})
# The Bundesbank's daily BBSSY benchmark quotation is fixed near noon. It
# remains a separate series for existing callers; it is not an EOD fallback.
SUPPORTED = US | ECB | {"UK10Y", "AU10Y", "JP10Y"}


def _bounded(values, start, end):
    first, last = start.isoformat(), end.isoformat()
    return {day: value for day, value in values.items()
            if first <= day <= last and math.isfinite(value)}


def _workbook_par(body, start, end):
    with ZipFile(BytesIO(body)) as archive:
        name, = [n for n in archive.namelist() if n.startswith("GLC Nominal") and n.endswith(".xlsx")]
        book = load_workbook(BytesIO(archive.read(name)), data_only=True, read_only=True)
    try:
        rows = book["4. spot curve"].values
        # BoE expresses its spot rates in percent, continuously compounded.
        # For semiannual unit coupons the par coupon is 2(1-D10)/sum(D).
        tenors = tuple(k / 2 for k in range(1, 21))
        head = next((r for r in rows if str(r[0]).strip() == "years:"), ())
        if head[1:21] != tenors:
            raise ValueError("Unrecognised BoE nominal curve maturities")
        values = {}
        for row in rows:
            if not isinstance(row[0], datetime) or not start <= row[0].date() <= end:
                continue
            yields = row[1:21]
            if any(type(r) not in (int, float) or not math.isfinite(r) for r in yields):
                continue
            discounts = [math.exp(-t * r / 100) for t, r in zip(tenors, yields)]
            values[row[0].date().isoformat()] = 200 * (1 - discounts[-1]) / sum(discounts)
        return values
    finally:
        book.close()


def _uk(start, end):
    try:
        values, meta = market_sources._boe(start, end)
        values = _bounded(values, start, end)
    except (OSError, RuntimeError, ValueError, KeyError):
        values, meta = {}, {}
    meta.update(provider=BOE_PAR, default_source=BOE_PAR, ticker="IUDMNPY",
                fixing="BoE published 10-year nominal gilt par yield, percent")
    if max(values, default="") >= end.isoformat():
        return values, meta
    try:
        workbook = _workbook_par(transport.get_bytes(BOE_BOOK, timeout=20), start, end)
    except (OSError, RuntimeError, ValueError, KeyError, SyntaxError, BadZipFile, InvalidFileException):
        workbook = {}
    # Only extend the published series past its last dated observation.
    # A subsequent IADB publication supersedes the workbook estimate.
    last = max(values, default="")
    extra = {d: rate for d, rate in workbook.items() if d > last}
    if extra:
        values.update(extra)
        meta.update(provider=BOE_FITTED, ticker="BoE nominal spot curve, semiannual 10Y par",
                    url=BOE_BOOK, fixing="Semiannual par computed from 0.5–10Y closing spot nodes, percent",
                    observation_sources=dict.fromkeys(extra, BOE_FITTED))
    return values, meta


def observed(symbol: str, start: date, end: date):
    """Return eligible observation dates and the convention of the newest value."""
    if symbol == "UK10Y":
        return _uk(start, end)
    if symbol in US:
        rows, meta = market_sources._treasury(symbol, start, end)
        provider = TREASURY_PROVIDER
    elif symbol in ECB:
        rows, meta = market_sources._ecb(symbol, start, end)
        provider = "ECB AAA euro-area zero-coupon curve"
    elif symbol == "JP10Y":
        rows, meta = market_sources._mof(start, end)
        provider = "Japan MOF 15:00 JST constant-maturity JGB curve"
    elif symbol == "AU10Y":
        rows, meta = market_sources._rba(start, end)
        provider = "RBA F2 interpolated Australian government closing yield"
    else:
        raise ValueError(f"No official end-of-day series configured for {symbol}")
    return _bounded(rows, start, end), {**meta, "provider": provider}
