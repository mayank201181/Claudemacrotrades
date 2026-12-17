"""Validate EIA weekly release dates and the current-week product supplied lines."""
from __future__ import annotations

import argparse
import datetime as dt
import re
import subprocess
from concurrent.futures import ThreadPoolExecutor

import pandas as pd

from alt_sources import BASE, eia_archive_fetch, eia_data, eia_release_plan

FOLDER = BASE / "weekly_eia"


def extract(day):
    pdf = FOLDER / f"{day}.pdf"
    if not pdf.exists():
        return None
    raw = subprocess.check_output(["pdftotext", "-layout", "-f", "1", "-l", "1", pdf, "-"]).decode()
    title = re.search(r"U.S. Petroleum Balance Sheet, Week Ending (\d+/\d+/\d{4})", raw)
    if not title or "Products Supplied" not in raw:
        return None
    date = dt.datetime.strptime(title[1], "%m/%d/%Y").date()
    if date.weekday() != 4 or not 3 <= (day - date).days <= 12:
        return None
    rows = raw.split("Products Supplied", 1)[1]
    result = {"date": date, "available": day}
    labels = {"gasoline": "Finished Motor Gasoline", "jet": "Kerosene-Type Jet Fuel", "petroleum": "Total"}
    for key, name in labels.items():
        m = re.search(r"(?m)^\s*\(\d+\)\s*" + name + r"\d*[ .]+([\d,]+)\s+(?:R\s+)?([\d,]+)\s+", rows)
        if not m:
            return None
        result[key] = int(m[1].replace(",", ""))
        result[key + "_prev"] = int(m[2].replace(",", ""))
    return result


def build(fetch=False):
    if fetch:
        eia_archive_fetch()
    dates = eia_release_plan()
    with ThreadPoolExecutor(max_workers=3) as pool:
        records = list(pool.map(extract, sorted(dates)))
    first = pd.DataFrame([r for r in records if r is not None])
    assert not first.date.duplicated().any()
    first.to_csv(BASE / "eia_weekly.csv", index=False)
    print(len(first), first.date.min(), first.date.max(), "missing", len(dates)-len(first))
    print("missed publication dates", sorted(set(dates)-set(first.available))[:12])
    for label, series in [("jet","WKJUPUS2w"), ("gasoline","WGFUPUS2w"), ("petroleum",None)]:
        x = first.set_index("date")[label]
        nxt = first.set_index("date")[label+"_prev"]
        nxt.index -= dt.timedelta(days=7)
        cmp = pd.concat({"advance":x,"next":nxt},axis=1).dropna()
        print(label,"matches next week",int(cmp.advance.eq(cmp.next).sum()),"/",len(cmp))
        if series:
            y = eia_data(series)
            y.index = y.index.date
            overlap = pd.concat({"advance":x,"current":y},axis=1).dropna()
            print(label,"matches final",int(overlap.advance.eq(overlap.current).sum()),"/",len(overlap))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fetch", action="store_true")
    build(fetch=parser.parse_args().fetch)
