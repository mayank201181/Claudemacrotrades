"""D01 daily exchange marks for the 14 December 2026 close.

The daily endpoint can append a live US futures trade from the new
session to the prior day's bar. Use
the 16:55–17:00 NY bar for that final observation and keep it explicit.
"""
import json
import os
import time
from pathlib import Path
from urllib.parse import quote

import pandas as pd
import requests

CUT = pd.Timestamp("2026-12-14")
CACHE = Path(os.environ.get("D01_WORK", "/tmp/d01")) / "cache"
NY_HALT = {"CL=F", "BZ=F", "GC=F", "DX-Y.NYB"}
CASH = {"^GSPC"}
# The intraday endpoint has limited retention. Keep this single reference
# observation per series (the closing bar, raw Close rounded to tick size).
# Observed on 2026-12-15 00:20 UTC via the 5m chart, NOT the live quote.
AT_HALT = {"CL=F": 77.31, "BZ=F": 84.52, "GC=F": 3686.50, "DX-Y.NYB": 105.916}


def url(symbol, intraday=False):
    base = "https://query1.finance.yahoo.com/v8/finance/chart/" + quote(symbol, safe="")
    if intraday:
        return base + "?interval=5m&range=1d"
    return base + "?period1=915148800&period2=1797292800&interval=1d"


def _load(symbol, intraday=False):
    if symbol not in CASH | NY_HALT:
        raise ValueError(symbol)
    CACHE.mkdir(exist_ok=True, parents=True)
    name = symbol + (".m.raw" if intraday else ".raw")
    path = CACHE / name
    if not path.exists():
        time.sleep(1.1)
        r = requests.get(url(symbol, intraday), timeout=40, allow_redirects=False,
                         headers={"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) D01-Research/1.0"})
        r.raise_for_status()
        if r.status_code != 200 or not r.json()["chart"]["result"]:
            raise ValueError(f"Unavailable {name}")
        path.write_bytes(r.content)
    data = json.loads(path.read_bytes())["chart"]["result"][0]
    meta = data["meta"]
    if meta["symbol"] != symbol or meta["dataGranularity"] != ("5m" if intraday else "1d"):
        raise ValueError(f"Unexpected series for {name}")
    idx = pd.to_datetime(data["timestamp"], utc=True, unit="s").tz_convert(meta["exchangeTimezoneName"])
    close = pd.Series(data["indicators"]["quote"][0]["close"], index=idx, dtype=float, name=symbol)
    return meta, close


def daily(symbol):
    """Daily price index / unadjusted nearby future. Local session dates."""
    meta, close = _load(symbol)
    close.index = close.index.tz_localize(None).normalize()
    close = close.loc[:CUT].dropna()
    if symbol in NY_HALT:
        close = close.loc[close.index < CUT].copy()
        if (CACHE / f"{symbol}.m.raw").exists():
            _, intraday = _load(symbol, True)
            value = intraday.loc["2026-12-14 16:55:00"]
            if abs(value - AT_HALT[symbol]) > 0.0005:
                raise ValueError("Unexpected last NY bar")
        close.loc[CUT] = AT_HALT[symbol]
    elif CUT not in close.index:
        zone = meta["exchangeTimezoneName"]
        stamp = pd.Timestamp(meta["regularMarketTime"], unit="s", tz=zone)
        new_session = pd.Timestamp(meta["currentTradingPeriod"]["regular"]["start"], unit="s", tz=zone)
        if stamp.date() == CUT.date() and new_session.date() > stamp.date():
            close.loc[CUT] = meta["regularMarketPrice"]
    if not close.index.is_unique or close.index.max() != CUT or not close.index.is_monotonic_increasing:
        raise ValueError(f"Missing or duplicate prices for {symbol}")
    return close


if __name__ == "__main__":
    for sym in sorted(CASH | NY_HALT):
        px = daily(sym)
        print(sym, px.index.min().date(), len(px), px.tail(2).to_dict(), url(sym))
