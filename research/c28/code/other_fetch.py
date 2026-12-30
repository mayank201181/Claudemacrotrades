"""C28 source cache and exchange reader. Raw responses stay outside the repo.

Adapted from C13 prices._chart / yahoo on main and C23 source_fetch.get
and yahoo at b4c4555ac7683de6496729f564091696234231bc. No data branches.
"""
from __future__ import annotations

from datetime import datetime, timezone
from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path
import sys
from time import monotonic, sleep
from urllib.parse import quote, urlencode, urlsplit

import pandas as pd
import requests

OUT = Path(__file__).resolve().parents[1]
REPO = OUT.parents[1]
sys.path.insert(0, str(REPO))
from technicals.feeds import YAHOO

WORK = Path(os.environ.get("C28_WORK", "/workspace/scratch/c28")).resolve()
if WORK == REPO or REPO in WORK.parents:
    raise ValueError("Set C28_WORK outside the checkout")
RAW = WORK / "raw" / "other"
BARS = WORK / "bars"
START = pd.Timestamp("2000-01-01")
DAY = pd.Timestamp("2026-12-25")
TICKERS = {symbol: YAHOO.get(symbol) for symbol in (
    "SPX NDX RUT SX5E DAX FTSE N225 TOPIX KOSPI TAIEX HSI HSCEI CSI300 "
    "NIFTY STI ASX200 JCI BOVESPA BRENT WTI NATGAS TTF SILVER COPPER VIX"
).split()}
TICKERS.update(RUT=YAHOO["RTY"], SILVER=YAHOO["SILVER_FUT"], TTF="TTF=F",
               JCI="^JKSE", TOPIX="^TOPX", SOX="^SOX", US10Y="^TNX", US5Y="^FVX", US30Y="^TYX")
CLOCK, RECEIPTS = {}, {}
SESSION = requests.Session()
SESSION.headers["User-Agent"] = "Mozilla/5.0"


def get(url):
    """Digest-checked immutable copy. Rate-limit first fetches and cache refusals."""
    host = urlsplit(url).hostname
    path = RAW / host / sha256(url.encode()).hexdigest()
    path.parent.mkdir(parents=True, exist_ok=True)
    info = path.with_suffix(".json")
    if info.exists() and path.exists():
        meta = json.loads(info.read_text())
        raw = path.read_bytes()
        if meta["url"] != url or sha256(raw).hexdigest() != meta["sha256"]:
            raise ValueError("Cache digest mismatch")
    else:
        for attempt in range(3):
            delay = CLOCK.get(host, 0.) - monotonic()
            if delay > 0:
                sleep(delay)
            CLOCK[host] = monotonic() + (1.15 if host.startswith("query") else .45)
            try:
                r = SESSION.get(url, timeout=60, allow_redirects=False)
            except requests.RequestException:
                if attempt < 2:
                    sleep(2 ** attempt)
                    continue
                raise
            if r.status_code < 500:
                break
            if attempt < 2:
                sleep(2 ** attempt)
        raw = r.content
        meta = dict(url=url, status=r.status_code, sha256=sha256(raw).hexdigest(),
                    retrieved_utc=datetime.now(timezone.utc).isoformat(timespec="seconds"))
        if r.status_code != 429:
            tmp = path.with_suffix(f".{os.getpid()}.tmp")
            tmp.write_bytes(raw)
            tmp.replace(path)
            info.write_text(json.dumps(meta))
    RECEIPTS[url] = meta
    if meta["status"] == 429:
        raise RuntimeError(host + " HTTP 429. Respect provider limit before retry")
    if meta["status"] != 200:
        raise ValueError(f'{host} HTTP {meta["status"]}')
    return raw


def yahoo_url(symbol, hourly=False, start=START, day=DAY):
    if hourly:
        start = max(start, pd.Timestamp("2025-05-01"))
    params = {"interval": "1h" if hourly else "1d", "period1": int(start.timestamp()),
              "period2": int(day.timestamp()) + 86400}
    return ("https://query1.finance.yahoo.com/v8/finance/chart/" +
            quote(symbol, safe="") + "?" + urlencode(params))


def chart(symbol, **kwargs):
    url = yahoo_url(symbol, **kwargs)
    doc = json.loads(get(url))["chart"]["result"][0]
    meta = doc["meta"]
    if symbol.upper() != meta["symbol"].upper():
        raise ValueError("Ticker mismatch")
    if not doc.get("timestamp"):
        raise ValueError(symbol + " metadata only")
    t = pd.to_datetime(doc["timestamp"], unit="s", utc=True)
    local = t.tz_convert(meta["exchangeTimezoneName"]).tz_localize(None)
    if kwargs.get("hourly"):
        if meta["dataGranularity"] not in {"60m", "1h"}:
            raise ValueError("Not an hourly series")
        ix = local
    else:
        if meta["dataGranularity"] != "1d":
            raise ValueError("Not a daily series")
        ix = local.normalize()
    x = pd.DataFrame(doc["indicators"]["quote"][0], index=ix).astype(float)
    x = x[~x.index.duplicated(keep="last")].sort_index()
    x = x.loc[(x.index >= START) & (x.index < DAY + pd.Timedelta(days=1))]
    return x.dropna(subset=["close"]), meta, url


def probe(symbols):
    for symbol in symbols:
        try:
            x, m, _ = chart(symbol)
            print(symbol, m.get("shortName"), m["instrumentType"], m["exchangeTimezoneName"],
                  len(x), str(x.index.min())[:10], str(x.index.max())[:10], flush=True)
        except (ValueError, KeyError, TypeError, IndexError) as err:
            print(symbol, str(err)[:100], flush=True)


if __name__ == "__main__":
    probe(TICKERS.values())
