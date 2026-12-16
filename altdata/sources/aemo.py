"""NSW1 daily mean TOTALDEMAND (MW), AEMO aggregated price and demand.

NEM settlement intervals end in fixed AEST (UTC+10). Midnight closes the
preceding day. The public monthly CSV extends at day end. Use only settled
TRADE intervals, never estimates or partial days. Source and attribution:
https://www.aemo.com.au/energy-systems/electricity/national-electricity-market-nem/data-nem/aggregated-data
"""
import datetime as dt
import io
import time
from concurrent.futures import ThreadPoolExecutor

import pandas as pd

from .http import get

URL = ("https://www.aemo.com.au/aemo/data/nem/priceanddemand/"
       "PRICE_AND_DEMAND_{month:%Y%m}_NSW1.csv")
AEST = dt.timezone(dt.timedelta(hours=10))


def pct_start(today=None):
    """Two full calendar years, plus the current year to date."""
    today = today or dt.datetime.now(AEST).date()
    return dt.date(today.year - 2, 1, 1)


def parse(text, month):
    """Return full calendar days only. Reject a duplicate even if identical."""
    step = 5 if month >= dt.date(2021, 10, 1) else 30
    df = pd.read_csv(io.StringIO(text), dtype=str)
    if df.empty or not (df.REGION.eq("NSW1") & df.PERIODTYPE.eq("TRADE")).all():
        raise ValueError("AEMO: wrong region, interval type or empty CSV")
    t = pd.to_datetime(df.SETTLEMENTDATE, format="%Y/%m/%d %H:%M:%S") - pd.Timedelta(minutes=step)
    if (t.isna().any() or t.duplicated().any() or not t.eq(t.dt.floor(f"{step}min")).all()
            or not (t.dt.year.eq(month.year) & t.dt.month.eq(month.month)).all()):
        raise ValueError("AEMO: duplicate, off-grid or wrong-month timestamp")
    mw = pd.to_numeric(df.TOTALDEMAND, errors="raise")
    if not ((mw > 0) & (mw < float("inf"))).all():
        raise ValueError("AEMO: invalid NSW1 demand")
    days = mw.groupby(t.dt.date).agg(["mean", "size"])
    return days.loc[days["size"] == 1440 // step, "mean"]


def fetch(today=None):
    today = today or dt.datetime.now(AEST).date()
    end = today - dt.timedelta(days=1)
    # Seed the 91-day YoY before the first percentile observation. No request
    # for the new month at midnight on its first day.
    start = pct_start(today) - dt.timedelta(days=455)
    months = pd.date_range(start.replace(day=1), end, freq="MS").date
    deadline = time.monotonic() + 100

    def load(month):
        if time.monotonic() >= deadline:
            raise TimeoutError("AEMO: fetch budget exceeded")
        return parse(get(URL.format(month=month), timeout=12, tries=1).text, month)

    # Bound the queue and stop starting requests after a failure.
    with ThreadPoolExecutor(max_workers=4) as pool:
        series = []
        for i in range(0, len(months), 4):
            series.extend(pool.map(load, months[i:i + 4]))
    s = pd.concat(series).sort_index()
    if (s.empty or s.index[-1] > end or s.index[0] != months[0]
            or len(s) != (s.index[-1] - months[0]).days + 1):
        raise ValueError("AEMO: missing day, future data or short history")
    return s.astype(float)
