"""EIA Weekly Petroleum Status Report history files (public domain), released Wednesday 10:30 New York for the week
ending the previous Friday (a holiday moves it a day). Product supplied = refinery and import disappearance, the
standard proxy for demand."""
import datetime as dt
import io

import pandas as pd

from .http import get


def fetch(code):
    r = get(f"https://www.eia.gov/dnav/pet/hist_xls/{code}w.xls")
    df = pd.read_excel(io.BytesIO(r.content), sheet_name="Data 1", skiprows=2, header=0)
    df = df.iloc[:, :2].dropna()
    df.columns = ["date", "v"]
    s = pd.Series(pd.to_numeric(df["v"], errors="coerce").values, index=[pd.Timestamp(x).date() for x in df["date"]])
    s = s.dropna()
    if len(s) < 500:
        raise RuntimeError(f"EIA {code}: only {len(s)} weeks")
    return s.sort_index()
