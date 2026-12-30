"""Supplement to cash DXY, not an index print. Adapt D16 t04_prices.minute_fx to all six legs."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.request import Request, urlopen
import os

import numpy as np
import pandas as pd

CACHE = Path(__file__).resolve().parents[1] / ".cache/dollar_basket"
WEIGHTS = {
    "EURUSD": (-.576, "9cf33603df4a6c66573fca4ffbeee03e5557c64c"),
    "USDJPY": ( .136, "4b79b8f4e6b74e295e4ba61a9d6f5c9cc0900cf5"),
    "GBPUSD": (-.119, "8d799c3d364597a6d1c4d706ca4b9953d18ade67"),
    "USDCAD": ( .091, "5684f716c4bfcdd82b01cdc08105ba4d4a43ba64"),
    "USDSEK": ( .042, "b2b598403db291e62e87396217b53871e6cb4a50"),
    "USDCHF": ( .036, "406ce0b11ef2cc83d2b7b5ebd7e422b9212867c7"),
}


def source(sym, day):
    base = f"OANDA_{sym}_{sym}"
    end = day + pd.offsets.MonthEnd(0)
    name = f"{base}_1_{day:%Y-%m}-01_to_{end:%Y-%m-%d}.parquet"
    url = f"https://raw.githubusercontent.com/bunqii/{base}/{WEIGHTS[sym][1]}/1/{name}"
    return name, url


def download(pair):
    name, url = source(*pair)
    CACHE.mkdir(exist_ok=True, parents=True)
    path = CACHE / name
    if path.exists():
        return path
    for trial in range(3):
        try:
            with urlopen(Request(url, headers={"User-Agent":"Mozilla/5.0"}), timeout=20) as r:
                raw = r.read()
            if raw[:4] != b"PAR1" or raw[-4:] != b"PAR1":
                raise ValueError("invalid parquet")
            tmp = path.with_suffix(f".{os.getpid()}.part")
            tmp.write_bytes(raw)
            tmp.replace(path)
            return path
        except (OSError, ValueError) as exc:
            if trial == 2:
                print(f"missing {name}: {exc}", flush=True)
    return None


def prefetch(dates):
    work = [(s, d) for s in WEIGHTS for d in pd.DatetimeIndex(dates).to_period("M").unique().to_timestamp()]
    with ThreadPoolExecutor(max_workers=5) as pool:
        list(pool.map(download, work))


def basket(dates, start="08:30", minutes=60):
    """Return signed-as-quoted spot basket and individual percentage changes in bp, NY local time."""
    dates = pd.DatetimeIndex(dates)
    prefetch(dates)
    df = pd.DataFrame(index=dates, columns=list(WEIGHTS), dtype=float)
    for d in dates:
        anchor = d + pd.Timedelta(start + ":00")
        end = anchor + pd.Timedelta(minutes=minutes)
        for sym in WEIGHTS:
            p = CACHE/source(sym,d)[0]
            if not p.exists():
                continue
            x = pd.read_parquet(p, columns=["time","volume","low","high","close"])
            ix = pd.to_datetime(x.time, utc=True, unit="s").dt.tz_convert("America/New_York").dt.tz_localize(None)
            x.index = ix + pd.Timedelta(minutes=1)
            x = x[x.volume.gt(0) & x.close.between(x.low, x.high) & x.low.gt(0)]
            x = x[~x.index.duplicated(keep=False)].sort_index().loc[anchor:end]
            if len(x) >= 1 + int(np.ceil(minutes*.75)) and anchor in x.index and end in x.index:
                df.loc[d, sym] = (x.close[end] / x.close[anchor] - 1)*1e4
    powers = pd.Series({sym:w for sym,(w,rev) in WEIGHTS.items()})
    df["basket_bp"] = np.expm1(np.log1p(df/1e4).mul(powers,axis=1).sum(axis=1,min_count=6))*1e4
    return df
