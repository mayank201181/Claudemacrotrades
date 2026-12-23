"""Official daily FX references for pairs without continuous public hourly bars.

ECB euro reference rates (about 14:10 Frankfurt, published about 16:00) carry
every pair to the latest TARGET day. USD pairs divide two rates from the same
table. Federal Reserve H.10 noon New York rates add the years before the ECB
quoted a currency. The two join only on a date where they agree.
"""
from __future__ import annotations

from io import BytesIO
from pathlib import Path
import xml.etree.ElementTree as ET
from zipfile import BadZipFile, ZipFile

import numpy as np
import pandas as pd

from . import fx, rates


ECB = "https://www.ecb.europa.eu/stats/eurofxref/eurofxref-hist.zip"
H10 = "https://www.federalreserve.gov/datadownload/Output.aspx?rel=H10&filetype=zip"
PAIRS = ("USDKRW", "USDCNY", "USDINR", "USDIDR", "USDMYR", "USDPHP", "USDBRL",
         "EURKRW", "EURINR", "EURBRL")
# USDCNY starts with the ECB: earlier years were an administered rate with one-day resets.
FED = {"USDKRW": "RXI_N.B.KO", "USDINR": "RXI_N.B.IN",
       "USDMYR": "RXI_N.B.MA", "USDBRL": "RXI_N.B.BZ"}
JOIN_TOLERANCE = .005
JOIN_DAYS = 60


def _ecb(raw):
    with ZipFile(BytesIO(raw)) as archive:
        name, = archive.namelist()
        table = pd.read_csv(BytesIO(archive.read(name)), na_values=["N/A"], index_col="Date")
    table.index = pd.to_datetime(table.index, format="%Y-%m-%d")
    if table.index.has_duplicates:
        raise ValueError("Repeated ECB reference date")
    return table.sort_index()


def _h10(raw):
    """Business-day series only. The publisher marks closed days with a status, not a rate."""
    wanted, out = {name: pair for pair, name in FED.items()}, {}
    with ZipFile(BytesIO(raw)) as archive, archive.open("H10_data.xml") as body:
        for _, node in ET.iterparse(body):
            if not node.tag.endswith("}Series"):
                continue
            pair = wanted.get(node.get("SERIES_NAME"))
            if pair:
                rows = {o.get("TIME_PERIOD"): float(o.get("OBS_VALUE")) for o in node
                        if o.tag.endswith("}Obs") and o.get("OBS_STATUS") == "A"}
                out[pair] = pd.Series(rows, dtype=float).rename(index=pd.Timestamp).sort_index()
            node.clear()
    if out.keys() != FED.keys():
        raise ValueError("Missing H.10 currency")
    return out


def _join(recent, earlier):
    """Use the earlier publisher only up to the first early date where both agree."""
    both = pd.concat([recent.iloc[:JOIN_DAYS], earlier], axis=1, join="inner").dropna()
    agree = both.index[(both.iloc[:, 0] / both.iloc[:, 1] - 1).abs() <= JOIN_TOLERANCE]
    if not len(agree):
        return recent, False
    cut = agree[0]
    return pd.concat([earlier[earlier.index < cut], recent[recent.index >= cut]]), True


def collect(cache: Path, now: pd.Timestamp, *, offline=False) -> dict[str, dict]:
    """Return observed reference dates only. A missing publisher leaves a stated reason."""
    now = pd.Timestamp(now).tz_convert("UTC")
    root = Path(cache).resolve() / "reference" / now.strftime("%Y%m%dT%H%M%SZ")
    if root.is_relative_to(Path(__file__).resolve().parents[1]):
        raise ValueError("Keep the raw FX cache outside the checkout")
    refused = (OSError, ValueError, KeyError, TypeError, BadZipFile, ET.ParseError, rates.SourceError)
    issue, table, noon = "", None, {}
    try:
        table = _ecb(rates._read(root, ECB, offline).read())
    except refused as exc:
        issue = f"ECB reference rates unavailable ({exc if isinstance(exc, rates.SourceError) else type(exc).__name__})"
    if table is not None:
        try:
            noon = _h10(rates._read(root, H10, offline).read())
        except refused as exc:
            print(f"H.10 history unavailable ({type(exc).__name__}); ECB dates only")
    expected = fx.expected_dates(now)
    out = {}
    for pair in PAIRS:
        base, quote = pair[:3], pair[3:]
        x, source = pd.Series(index=pd.DatetimeIndex([]), dtype=float), "ECB reference rate · about 14:10 Frankfurt"
        reason = issue
        if table is not None:
            if quote not in table or (base == "USD" and "USD" not in table):
                reason = "Currency missing from the ECB table"
            else:
                x = (table[quote] / table["USD"] if base == "USD" else table[quote]).dropna()
                if pair in noon:
                    x, joined = _join(x, noon[pair])
                    if joined:
                        source += ", Federal Reserve H.10 noon New York before it"
                x = x.loc[:expected]
                if not np.isfinite(x).all() or (x <= 0).any():
                    x, reason = x.iloc[:0], "Invalid reference rate"
        out[pair] = dict(name=f"{base}/{quote}", group="FX", unit="%", calendar="FX", expected=expected,
                         source=source, series=x.astype(float).rename(pair))
        if x.empty:
            out[pair]["issue"] = reason or "No published observations"
    return out
