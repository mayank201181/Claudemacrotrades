"""Taiwan MOEA nominal export orders. Adapted from data.gov.tw/dataset/6845, OGDL Taiwan v1.
Use the Gregorian reference month end, not the release date. The publication calendar:
https://www.moea.gov.tw/MNS/dos_e/content/Content.aspx?menu_id=6747
"""
import calendar
import csv
import datetime as dt
import io
import math
import pathlib
import re

import pandas as pd

from .http import get

URL = "https://service.moea.gov.tw/EE520/opendata/b.csv"
SEED = pathlib.Path(__file__).with_name("moea_orders_seed.csv")  # the same official file, saved 28 Dec 2026
ZONE = dt.timezone(dt.timedelta(hours=8))


def parse(raw):
    rows = csv.reader(io.StringIO(raw.decode("utf-8-sig")))
    if next(rows, None) != ["統計項目", "資料期(民國年)", "統計值(美元)", "計量單位(美元)",
                            "統計值(新台幣)", "計量單位(新台幣)"]:
        raise ValueError("MOEA orders columns changed")
    out = {}
    for series, stamp, usd, unit, _, _ in rows:
        if series != "外銷訂單金額" or unit != "百萬美元" or not re.fullmatch(r"[0-9]{5}", stamp):
            raise ValueError("Unexpected MOEA series, date or units")
        y, m = int(stamp[:3]) + 1911, int(stamp[3:])
        d = dt.date(y, m, calendar.monthrange(y, m)[1])
        amount = float(usd)
        if d in out or not math.isfinite(amount) or amount <= 0:
            raise ValueError("Duplicate month or invalid export orders")
        out[d] = amount
    return pd.Series(out, dtype=float).sort_index()


def validate(data, today):
    if len(data) < 36 or max(data.index) >= today:
        raise ValueError("MOEA orders require three years of completed months")
    first, last = data.index[0], data.index[-1]
    if (last.year - first.year) * 12 + last.month - first.month + 1 != len(data):
        raise ValueError("Gap in MOEA monthly history")
    return data


def fetch():
    data = parse(get(URL, timeout=15, tries=2).content)
    return validate(data, dt.datetime.now(ZONE).date())


def seed():
    """The saved copy of the official file: MOEA has refused GitHub's addresses (403) since late December 2026."""
    return validate(parse(SEED.read_bytes()), dt.datetime.now(ZONE).date())
