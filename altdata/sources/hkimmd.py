"""Hong Kong Immigration Department open data: daily passenger traffic by control point, arrivals and departures,
split into Hong Kong residents, Mainland visitors and other visitors (data.gov.hk, no key). Published the next day."""
import datetime as dt
import io

import pandas as pd

from .http import get

URL = "https://www.immd.gov.hk/opendata/eng/transport/immigration_clearance/statistics_on_daily_passenger_traffic.csv"


def fetch(column="Mainland Visitors", direction="Arrival"):
    df = pd.read_csv(io.StringIO(get(URL, timeout=90).content.decode("utf-8-sig")))
    df.columns = [c.strip() for c in df.columns]
    dcol = next(c for c in df.columns if c.lower().startswith("date"))
    acol = next(c for c in df.columns if "arrival" in c.lower() or "departure" in c.lower())
    vcol = next(c for c in df.columns if c.lower() == column.lower())
    df = df[df[acol].astype(str).str.strip().str.lower() == direction.lower()]
    df["d"] = pd.to_datetime(df[dcol], format="%d-%m-%Y").dt.date
    # Preserve a reported zero. A day without any numeric control point is a gap.
    s = pd.to_numeric(df[vcol], errors="coerce").groupby(df["d"]).sum(min_count=1).dropna().astype(float)
    if len(s) < 700:
        raise RuntimeError(f"HK immigration: only {len(s)} days")
    return s.sort_index()
