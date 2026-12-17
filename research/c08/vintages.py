"""Data requests used for monthly US first-release research, with a local replay.

If direct HTTP is unavailable, send the printed URLs through the public text reader,
save returned CSV text in .cache/classic/vintage/ (one or many responses per file).
Do not replace a missing first print with a later revision.
"""
from __future__ import annotations

import argparse
import re
from concurrent.futures import ThreadPoolExecutor

import pandas as pd
import requests

from snapshots import CACHE, END

FRED = "https://fred.stlouisfed.org/graph/fredgraph.csv?id="
VINT = "https://alfred.stlouisfed.org/graph/alfredgraph.csv?id="
REL = "https://alfred.stlouisfed.org/release/downloaddates?ff=txt&rid="
RAW = CACHE / "classic"
V = RAW / "vintage"
V.mkdir(exist_ok=True, parents=True)
CAL = {"PAYEMS": 50, "PERMIT": 27}


def calendar(code):
    text = (RAW / (str(code) + ".txt")).read_text()
    return pd.DatetimeIndex(sorted(set(re.findall(r"(?m)^\d{4}-\d{2}-\d{2}$", text))))


def targets():
    for code, cal in CAL.items():
        dates = calendar(cal)
        # More than one release per month is common. Retain all, including reschedules.
        for d in dates[(dates <= END) & (dates.year >= (1964 if code == "PAYEMS" else 1995))]:
            start = (d.to_period("M") - 16).start_time
            yield f"{VINT}{code}&vintage_date={d.date()}&cosd={start.date()}"


def download(url):
    file = V / (url.split("?id=")[1].split("&cosd=")[0].replace("&vintage_date=", "_") + ".txt")
    if not file.exists():
        r = requests.get(url, timeout=35)
        r.raise_for_status()
        file.write_text(r.text)


def parse():
    # Parse explicitly stamped tables only. Keep matched denominator within vintage.
    requested = {(c, d) for c, num in CAL.items() for d in calendar(num)}
    rows = []
    for f in sorted(V.glob("*.txt")):
        s = f.read_text().replace("\r", "")
        for m in re.finditer(r"observation_date,(PAYEMS|PERMIT)_(\d{8})\n((?:\d{4}-\d\d-\d\d,[\d.]*\n?)+)", s):
            sym, stamp, data = m.groups()
            d = pd.to_datetime(stamp, format="%Y%m%d")
            if (sym, d) not in requested or d > END:
                continue
            obs = {pd.Timestamp(k): float(n) for k, n in (r.split(",") for r in data.splitlines()) if n and n != "."}
            if not obs:
                continue
            # A catch-up bulletin can issue two months together. The first
            # recoverable vintage is left-censored, so keep its newest only.
            for ref in sorted(obs):
                earlier = ref - pd.DateOffset(years=1)
                if earlier not in obs or not 0 < (d.to_period('M') - ref.to_period('M')).n <= 4:
                    continue
                rows.append([sym, ref, d, obs[ref], obs[earlier]])
    r = pd.DataFrame(rows, columns=["series", "date", "available", "value", "base"])
    r = r.drop_duplicates().sort_values(["series", "available", "date"])
    if r.duplicated(["series", "date", "available"]).any():
        raise ValueError("Disagreeing archived response")
    first_new = r.groupby("series").apply(
        lambda q: q[q.available.eq(q.available.min())].date.max(), include_groups=False)
    r = r[r.date >= r.series.map(first_new)]
    first = r.drop_duplicates(["series", "date"], keep="first")
    assert (first.available > first.date + pd.offsets.MonthEnd(0)).all()
    assert first.groupby("series").date.apply(lambda x: x.is_monotonic_increasing).all()
    first.to_csv(RAW / "first.csv", index=False)
    print(first.groupby("series").date.agg(["min", "max", "size"]))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["urls", "fetch", "parse"])
    a = parser.parse_args()
    if a.action == "urls":
        print("\n".join(targets()))
    elif a.action == "fetch":
        with ThreadPoolExecutor(max_workers=3) as pool:
            list(pool.map(download, targets()))
    else:
        parse()
