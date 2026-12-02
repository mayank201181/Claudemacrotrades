"""Clean one series, then build common-fixing FX crosses on observed dates."""
from __future__ import annotations

import csv
import hashlib
from pathlib import Path
import numpy as np
import pandas as pd

# Both components below have the same Federal Reserve H.10 fixing convention.
CROSSES = (
    "CADJPY", "EURJPY", "AUDJPY", "GBPJPY", "SGDJPY", "EURGBP", "EURAUD",
    "EURCHF", "EURCAD", "AUDNZD", "AUDSGD", "EURMXN", "EURZAR", "GBPCHF",
)
META = ("symbol", "name", "asset_class", "unit", "provider", "ticker", "url",
        "fix_time", "timezone", "notes", "first_date", "last_date", "rows", "sha256")


def read_series(directory: Path, symbol: str) -> pd.Series:
    """Loader boundary for a database adapter. Return observed date → close."""
    table = pd.read_csv(Path(directory) / (symbol + ".csv"), usecols=["date", "close"],
                        dtype={"date": str}, float_precision="round_trip")
    dates = pd.to_datetime(table["date"], format="%Y-%m-%d", errors="raise")
    result = pd.Series(pd.to_numeric(table["close"], errors="raise").values, index=dates, name=symbol)
    result = result.dropna().astype("float64").sort_index()
    if not result.index.is_unique or not np.isfinite(result).all() or result.empty:
        raise ValueError(f"{symbol}: duplicate date, non-finite level, or empty input")
    return result


def usd_per_currency(currency, series):
    if currency + "USD" in series:
        return series[currency + "USD"], currency + "USD", False
    inverse = "USD" + currency
    return 1.0 / series[inverse], inverse, True


def derive_cross(symbol, series):
    a, sym_a, inv_a = usd_per_currency(symbol[:3], series)
    b, sym_b, inv_b = usd_per_currency(symbol[3:], series)
    common = a.index.intersection(b.index)
    return (a.loc[common] / b.loc[common]).rename(symbol), (sym_a, sym_b), (inv_a, inv_b)


def first_value(row, *keys):
    return next((str(row[k]).strip() for k in keys if row.get(k) and str(row[k]).strip()), "")


def normalize(row):
    return {
        "symbol": first_value(row, "symbol"), "name": first_value(row, "name", "symbol"),
        "asset_class": first_value(row, "asset_class"),
        "unit": first_value(row, "unit"), "provider": first_value(row, "provider"),
        "ticker": first_value(row, "ticker", "provider_symbol"), "url": first_value(row, "url"),
        "fix_time": first_value(row, "fix_time", "session"), "timezone": first_value(row, "timezone"),
        "notes": first_value(row, "notes"),
    }


def write_series(series, meta, days_dir):
    path = days_dir / (series.name + ".csv")
    series.index.name = "date"
    series.rename("close").to_csv(path, date_format="%Y-%m-%d", lineterminator="\n")
    meta.update(first_date=str(series.index[0].date()), last_date=str(series.index[-1].date()),
                rows=len(series), sha256=hashlib.sha256(path.read_bytes()).hexdigest())
    return meta


def prepare(raw, source_paths, days_dir, output_sources, as_of):
    days_dir.mkdir(exist_ok=True, parents=True)
    meta = []
    series = {}
    for source_file in source_paths:
        with open(source_file, newline="") as stream:
            for original in csv.DictReader(stream):
                row = normalize(original)
                sym = row["symbol"]
                if sym in CROSSES:
                    continue  # Always reconstruct crosses from their base observations.
                if sym in series:
                    raise ValueError(f"Repeated source symbol {sym}")
                data = read_series(raw, sym).loc["2003-01-01":as_of]
                if data.empty:
                    raise ValueError(f"No observations for {sym} through {as_of}")
                if row["asset_class"].lower() == "fx" and (data <= 0).any():
                    raise ValueError(f"Invalid FX quote for {sym}")
                series[sym] = data
                meta.append(write_series(data, row, days_dir))
    by_symbol = {row["symbol"]: row for row in meta}
    for sym in CROSSES:
        cross, (leg_a, leg_b), inversions = derive_cross(sym, series)
        left, right = by_symbol[leg_a], by_symbol[leg_b]
        if left["fix_time"] != right["fix_time"] or left["timezone"] != right["timezone"]:
            raise ValueError(f"Mismatched fixing conventions for {sym}: {leg_a} and {leg_b}")
        def representation(leg, inverse):
            return f"(1/{leg})" if inverse else leg
        arithmetic = representation(leg_a, inversions[0]) + " / " + representation(leg_b, inversions[1])
        row = dict(symbol=sym, name=sym[:3] + "/" + sym[3:], asset_class="fx", unit="pct",
                   provider="Calculated cross", ticker=arithmetic, url=left["url"] + " | " + right["url"],
                   fix_time=left["fix_time"], timezone=left["timezone"],
                   notes=f"Same-date observed inputs {leg_a} and {leg_b}. Reconstructed at their common fixing.")
        meta.append(write_series(cross, row, days_dir))
    if len(meta) != 60:
        raise ValueError(f"Expected 60 instruments, received {len(meta)}")
    with open(output_sources, "w", newline="") as stream:
        w = csv.DictWriter(stream, META, lineterminator="\n")
        w.writeheader()
        w.writerows(sorted(meta, key=lambda row: row["symbol"]))
    return meta
