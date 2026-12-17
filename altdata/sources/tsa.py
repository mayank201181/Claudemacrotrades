"""TSA checkpoint travel numbers: people screened nationally per day, published each morning (US Eastern) for the
previous day, with weekend days posted on Monday. One table per year at tsa.gov/travel/passenger-volumes[/YYYY].
Never revised in practice; not seasonally adjusted."""
import datetime as dt
import re

import pandas as pd

from .http import get

URL = "https://www.tsa.gov/travel/passenger-volumes"
ROW = re.compile(r"<td[^>]*>\s*(\d{1,2})/(\d{1,2})/(\d{4})\s*</td>\s*<td[^>]*>\s*([\d,]+)\s*</td>", re.S)


def parse(html):
    out = {}
    for m, d, y, n in ROW.findall(html):
        day = dt.date(int(y), int(m), int(d))
        if day in out:
            raise ValueError(f"Ambiguous TSA date {day}")
        out[day] = float(n.replace(",", ""))
    return out


def fetch(today=None):
    today = today or dt.date.today()
    rows = parse(get(URL).text)
    for y in range(2019, today.year):
        prior = parse(get(f"{URL}/{y}").text)
        if any(rows[d] != prior[d] for d in rows.keys() & prior.keys()):
            raise ValueError("Conflicting TSA year tables")
        rows.update(prior)
    if len(rows) < 2000:
        raise RuntimeError(f"TSA tables parsed only {len(rows)} days")
    return pd.Series(rows).sort_index()
