"""Convert two public FRED indexed tables to compact historical labels.

Use the FRED data URLs in SERIES. Archive the returned public text for
M13009USM156NNBR as ny_disc.txt. For USREC, save the first 39000 characters
as usrec.txt and the continuation requested from offset 38999 as usrec_end.txt.
The FRED page heading and stated range must be present. No rates are exported.
"""
from __future__ import annotations

import argparse
from hashlib import sha256
from pathlib import Path
import re

import pandas as pd

CALENDAR = Path(__file__).with_name("backdrop_calendar.csv")
SERIES = {
    "USREC": ("usrec.txt", "usrec_end.txt"),
    "M13009USM156NNBR": ("ny_disc.txt",),
}


def parse(folder, code):
    url = "https://fred.stlouisfed.org/data/" + code
    pages = [(folder / name).read_text() for name in SERIES[code]]
    if not all(url in page for page in pages) or f"| Series ID | {code} |" not in pages[0]:
        raise ValueError("Unexpected FRED series")
    bounds = re.search(r"\| Date Range \| (\d{4}-\d\d-\d\d) to (\d{4}-\d\d-\d\d)", pages[0])
    dates = pd.date_range(*bounds.groups(), freq="MS")
    pairs = re.findall(r"(\d{4}-\d\d-\d\d)\s*\|\s*([0-9.]+)\s*\|", "\n".join(pages))
    if not pd.DatetimeIndex([day for day, _ in pairs]).equals(dates):
        raise ValueError("Incomplete or duplicate months in " + code)
    return pd.Series([float(v) for _, v in pairs], index=dates, name=code)


def monthly_phase(rates):
    """Three-month change in a completed monthly average, effective next month."""
    if not rates.index.equals(pd.date_range(rates.index.min(), rates.index.max(), freq="MS")):
        raise ValueError("Proxy month gap")
    change = rates.diff(3).dropna().round(8)
    actions = pd.Series("Hold (proxy)", index=change.index)
    actions.loc[change >= .25] = "Hiking (proxy)"
    actions.loc[change <= -.25] = "Cutting (proxy)"
    actions.index = actions.index + pd.offsets.MonthBegin(1)
    return actions


def cycle_flags(regime):
    if not regime.isin([0, 1]).all():
        raise ValueError("Invalid USREC indicator")
    return regime.map({1: "Recession", 0: "Expansion"})


def transitions(folder):
    pieces = []
    for code, files in SERIES.items():
        values = parse(folder, code)
        series = cycle_flags(values) if code == "USREC" else monthly_phase(values)
        dates = series[series.ne(series.shift())].rename("phase").rename_axis("date").reset_index()
        dates["through"] = series.index.max() + pd.offsets.MonthEnd(0)
        dates["series"] = code
        pieces.append(dates)
    return pd.concat(pieces, ignore_index=True)[["series", "date", "phase", "through"]]


def evidence(folder):
    for code, pages in SERIES.items():
        for name in pages:
            data = (folder / name).read_bytes()
            print(code, name, len(data), sha256(data).hexdigest())


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("folder", type=Path)
    cli.add_argument("--write", action="store_true", help="Update the derived calendar")
    args = cli.parse_args()
    calendar = transitions(args.folder)
    evidence(args.folder)
    print(calendar.groupby("series").date.agg(["min", "max", "size"]))
    if args.write:
        calendar.to_csv(CALENDAR, index=False)
