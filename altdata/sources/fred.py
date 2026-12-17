"""FRED public CSV download (no key)."""
import datetime as dt
import io

import pandas as pd

from .http import get


MONTHLY = {"JTSJOL", "ENPLANED", "CES0500000017"}


def fetch(sid, start="2000-01-01"):
    monthly = sid in MONTHLY
    r = get(f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={sid}&cosd={start}",
            **({"timeout": 15, "tries": 2} if monthly else {}))
    df = pd.read_csv(io.StringIO(r.text))
    if monthly and (len(df.columns) != 2 or df.columns[1] != sid or df.columns[0] not in ("observation_date", "DATE")):
        raise ValueError("Unexpected monthly series")
    df.columns = ["date", "v"]
    s = pd.Series(pd.to_numeric(df["v"], errors="coerce").values,
                  index=[dt.date.fromisoformat(str(x)[:10]) for x in df["date"]]).dropna()
    if len(s) < 100:
        raise RuntimeError(f"FRED {sid}: only {len(s)} rows")
    return s.sort_index()
