"""FRED public CSV download (no key)."""
import datetime as dt
import io

import pandas as pd

from .http import get


def fetch(sid, start="2000-01-01"):
    r = get(f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={sid}&cosd={start}")
    df = pd.read_csv(io.StringIO(r.text))
    df.columns = ["date", "v"]
    s = pd.Series(pd.to_numeric(df["v"], errors="coerce").values,
                  index=[dt.date.fromisoformat(str(x)[:10]) for x in df["date"]]).dropna()
    if len(s) < 100:
        raise RuntimeError(f"FRED {sid}: only {len(s)} rows")
    return s.sort_index()
