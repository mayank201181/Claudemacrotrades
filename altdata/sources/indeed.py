"""Indeed Hiring Lab job postings index (CC BY 4.0, github.com/hiring-lab/job_postings_tracker): daily, seasonally
adjusted, 1 Feb 2020 = 100; a 7-day trailing average of postings on Indeed, updated about weekly."""
import datetime as dt
import io

import pandas as pd

from .http import get

RAW = "https://raw.githubusercontent.com/hiring-lab/job_postings_tracker/master/{c}/aggregate_job_postings_{c}.csv"


def fetch(country, variable="total postings"):
    df = pd.read_csv(io.StringIO(get(RAW.format(c=country)).text))
    df = df[df["variable"] == variable]
    s = pd.Series(pd.to_numeric(df["indeed_job_postings_index_SA"], errors="coerce").values,
                  index=[dt.date.fromisoformat(x) for x in df["date"]]).dropna()
    if len(s) < 500:
        raise RuntimeError(f"Indeed {country}: only {len(s)} days")
    return s.sort_index()
