"""US Treasury daily par yields. Source dates are New York observations."""
import os
import time
from pathlib import Path

import pandas as pd
import requests


def curve_url(year):
    return ("https://home.treasury.gov/resource-center/data-chart-center/"
            f"interest-rates/daily-treasury-rates.csv/{year}/all?"
            f"type=daily_treasury_yield_curve&field_tdr_date_value={year}&page&_format=csv")


def treasury(start=1999, cutoff="2026-12-14"):
    """Column names '2 Yr' and '10 Yr' in percent, indexed by observation date."""
    cache = Path(os.environ.get("D01_WORK", "/tmp/d01")) / "cache"
    cache.mkdir(exist_ok=True, parents=True)
    frames = []
    for year in range(start, pd.Timestamp(cutoff).year + 1):
        path = cache / f"treasury-{year}.csv"
        if not path.exists():
            time.sleep(0.8)
            response = requests.get(curve_url(year), timeout=45, allow_redirects=False)
            response.raise_for_status()
            if response.status_code != 200 or b'"2 Yr"' not in response.content[:512]:
                raise ValueError(f"Missing Treasury CSV for {year}")
            path.write_bytes(response.content)
        frame = pd.read_csv(path, usecols=["Date", "2 Yr", "10 Yr"])
        frame["Date"] = pd.to_datetime(frame["Date"], format="%m/%d/%Y")
        if len(frame) == 0 or not frame["Date"].dt.year.eq(year).all():
            raise ValueError(f"Unexpected Treasury date coverage in {path.name}")
        frames.append(frame.set_index("Date"))
    return pd.concat(frames, verify_integrity=True).sort_index().loc[:cutoff].astype(float)


if __name__ == "__main__":
    yields = treasury()
    print(yields.groupby(yields.index.year).count())
    print(yields.tail())
