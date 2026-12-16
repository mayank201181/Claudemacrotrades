"""Taiwan Power Company. Adapted from open datasets 24945 and 25850, OGDL Taiwan v1.
Reserve MW / reserve ratio = system instantaneous peak MW (estimated due to rounding).
https://data.gov.tw/dataset/24945 and https://data.gov.tw/dataset/25850
"""
import csv
import datetime as dt
import io
import math
import re

import pandas as pd

from .http import get

BASE = "https://service.taipower.com.tw/data/opendata/apply/file/"
ARCHIVE = BASE + "d006004/001.csv"  # three previous calendar years
CURRENT = BASE + "d006002/001.csv"  # year to yesterday
ZONE = dt.timezone(dt.timedelta(hours=8))


def parse(raw):
    rows = csv.reader(io.StringIO(raw.decode("utf-8-sig")))
    if next(rows, None) != ["日期", "備轉容量(萬瓩)", "備轉容量率(%)"]:
        raise ValueError("Taipower reserve columns or units changed")
    out = {}
    for stamp, reserve, pct in rows:
        if not re.fullmatch(r"[0-9]{8}", stamp):
            raise ValueError("Taipower expected YYYYMMDD")
        d = dt.datetime.strptime(stamp, "%Y%m%d").date()
        mw, rate = float(reserve) * 10, float(pct) / 100
        if d in out or not math.isfinite(mw) or not math.isfinite(rate) or mw <= 0 or rate <= 0:
            raise ValueError("Taipower duplicate date or invalid reserve")
        peak = mw / rate
        if not 10000 <= peak <= 100000:
            raise ValueError("Taipower implied peak outside supported MW range")
        out[d] = round(peak, 1)
    return out


def combine(archive, current, today):
    # At New Year the two files can roll on different days. Never bridge a missing year or
    # forward-fill a gap into the daily comparisons. Accept identical overlap only.
    if any(archive[d] != current[d] for d in archive.keys() & current.keys()):
        raise ValueError("Taipower conflicting files")
    data = {**archive, **current}
    if len(data) < 1095 or (max(data) - min(data)).days + 1 != len(data) or max(data) >= today:
        raise ValueError("Taipower requires three years of consecutive completed days")
    return pd.Series(data, dtype=float).sort_index()


def fetch():
    old = parse(get(ARCHIVE, timeout=15, tries=2).content)
    new = parse(get(CURRENT, timeout=15, tries=2).content)
    return combine(old, new, dt.datetime.now(ZONE).date())
