"""Optional check of the missing Dukascopy daily bids. No dataset is changed."""
from fetch import fetch, ROOT
from market_access import DUKA
import pandas as pd
import lzma, struct


def missing():
    days = pd.read_csv(ROOT/'daily.csv', parse_dates=['date'])
    windows = pd.concat([days.iloc[i:i+10] for i in days.index[days.episode == 1]])
    return windows[windows.low.isna()]


def retry(year):
    url = f"{DUKA}{year}/BID_candles_day_1.bi5"
    name = f"episode_daily_{year}.bi5"
    raw = fetch(name, url, retries=2, timeout=50)
    if not raw:
        print("Unavailable", url)
        return None
    bars = pd.DataFrame(list(struct.iter_unpack(">IIIIIf", lzma.decompress(raw))),
                        columns=["sec", "open", "close", "low", "high", "vol"])
    bars.index = pd.Timestamp(year, 1, 1) + pd.to_timedelta(bars.pop("sec"), unit="s")
    bars = bars.loc[(bars.vol>0)&(bars.index.dayofweek<5),["open","close","low","high"]] / 1000
    assert bars.index.is_unique and bars.index.is_monotonic_increasing
    print(year, len(bars), bars.head())
    return bars


if __name__ == "__main__":
    for year in missing().date.dt.year.unique():
        retry(year)

