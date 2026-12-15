"""Check alternative public cash-index clocks without promoting mismatched auctions.
All outputs here are private cold-run inputs outside the checkout.
"""
import argparse
import datetime as dt
import gzip
import hashlib
import json
import sys
import time
import urllib.parse
from pathlib import Path

import numpy as np
import pandas as pd

from collect_tl1 import Capture
from tl1_check import read_bars


def check(c, published):
    # A checksum of recent closes: exact A51 RSI14 at the published rounding,
    # both raw SMA directions, and both time-in-state counts.
    diff = c.diff().iloc[1:]
    def wilder(y):
        v = y.iloc[:14].mean()
        for n in y.iloc[14:]:
            v += (n-v)/14
        return v
    up, down = wilder(diff.clip(lower=0)), wilder((-diff).clip(lower=0))
    result = {"rsi_match":bool(round(100*up/(up+down),6) == published["rsi"]["D"][0])}
    for fast, slow in [(5,35),(50,200)]:
        k = f"sma{fast}{slow}"
        s = np.sign(c.rolling(fast).mean()-c.rolling(slow).mean())
        result[k+"_match"] = published[k]["D"][1] == {-1:"bear",1:"bull",0:"neutral"}[s.iat[-1]]
        result[k+"_duration"] = published[k]["D"][5] == int(s.eq(s.iat[-1]).iloc[::-1].cumprod().sum())
    return result


def hourly(a, symbol, get, until):
    from history.listed_replacements import CASH
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{urllib.parse.quote(symbol)}?range=730d&interval=1h"
    raw = json.loads(get(url))["chart"]["result"][0]
    meta = raw["meta"]
    expected = ("^AXJO", "S&P/ASX 200 [XJO]", "ASX") if a == "ASX200" else CASH[a]
    identity = meta["symbol"], meta["shortName"], meta["exchangeName"]
    if meta["instrumentType"] != "INDEX" or identity != expected or meta["dataGranularity"] != "1h":
        raise ValueError("Index feed identity or frequency")
    frame = pd.DataFrame(raw["indicators"]["quote"][0], index=pd.to_datetime(raw["timestamp"], unit="s", utc=True))
    # A cash auction can be missing from the last hourly bucket. Never infer a synthetic quote.
    frame.index = frame.index.tz_convert(meta["exchangeTimezoneName"])
    return frame.close.dropna().groupby(frame.index[frame.close.notna()].strftime("%Y-%m-%d")).last().loc[:until]


def run(repo, cache, data):
    if cache.resolve().is_relative_to(Path(__file__).resolve().parents[3]) or cache.resolve().is_relative_to(repo.resolve()):
        raise ValueError("Keep prices outside the checkout")
    sys.path.insert(0, str(repo))
    from hybrid import market_sources
    from history import metal_bid

    folder = cache/"supplemental"
    get = Capture(folder/"raw", {"User-Agent":"Mozilla/5.0"})
    receipts = {}
    for item in json.loads((data/"indicators.json").read_text())["assets"]:
        asset, last = item["id"], item["daily"]
        path = cache/"tech"/(asset+".csv")
        if not last:
            continue
        x = read_bars(path).close if path.exists() else pd.Series(dtype=float)
        if len(x)>=35 and x.index[-1]==last:
            continue
        c = pd.Series(dtype=float)
        try:
            if asset in ("XAUUSD", "XAGUSD"):
                bars = {}
                lo = (pd.Timestamp(last)-pd.DateOffset(years=3)).date()
                def bid(url):
                    p = folder/"raw"/hashlib.sha256(url.encode()).hexdigest()
                    if not p.exists():
                        p.write_bytes(metal_bid.direct(url))
                    return p.read_bytes()
                metal_bid.chart(asset, lo, dt.date.fromisoformat(last), time.monotonic()+60, bid, bars)
                c = pd.Series({k.isoformat():v for k,v in sorted(bars.items())}, dtype=float)
                source = "Dukascopy BID, New York 17:00"
            elif asset in ("SET", "FTXIN9", "HSTECH", "CSI300"):
                c = hourly(asset, market_sources.INDEX[asset][1], get, last)
                source = "Yahoo hourly cash quote"
            elif asset in market_sources.INDEX and len(x) >= 200:
                path = next((cache/"native/raw/yahoo_day"/asset).glob("*.json.gz"))
                meta = json.loads(gzip.decompress(path.read_bytes()))["chart"]["result"][0]["meta"]
                if meta["symbol"] != market_sources.INDEX[asset][1] or meta["instrumentType"]!="INDEX":
                    raise ValueError("Daily index identity")
                stamp = pd.Timestamp(meta["regularMarketTime"], unit="s", tz="UTC").tz_convert(meta["exchangeTimezoneName"])
                if stamp.date().isoformat() == last:
                    c = x.copy()
                    c.loc[last] = meta["regularMarketPrice"]
                    source = "Yahoo same-date regular quote"
                elif asset=="ASX200":
                    hours = hourly(asset, meta["symbol"], get, last)
                    c = x.copy()
                    c.loc[last] = hours.loc[last]
                    source = "Yahoo cash final hour"
            if c.empty:
                continue
            assert c.index.is_monotonic_increasing and c.index.is_unique and np.isfinite(c).all()
            published = json.loads((data/"indicator-assets"/(asset+".json")).read_text())["rows"]
            verify = check(c,published) if len(c)>=200 else {}
            receipt = dict(source=source, n=len(c), first=c.index[0], last=c.index[-1],
                           accepted=bool(verify and all(verify.values()) and c.index[-1]==last), **verify)
            c.to_frame("close").to_csv(folder/(asset+".csv"),index_label="date")
        except Exception as e:
            receipt = {"error":type(e).__name__ + " " + str(e)[:100]}
        receipts[asset] = receipt
        print(asset, receipt, flush=True)
    (folder/"manifest.json").write_text(json.dumps(receipts,indent=2))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    for key in ["repo", "cache", "data"]:
        p.add_argument("--" + key, required=True, type=Path)
    run(**vars(p.parse_args()))
