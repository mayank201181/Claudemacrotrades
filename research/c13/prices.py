"""Daily outcome tapes. Only derived returns leave the temporary work directory."""
from __future__ import annotations

import fcntl
import gzip
from hashlib import sha256
import json
from pathlib import Path
import time
from urllib.parse import quote

import numpy as np
import pandas as pd
import requests

from analogs import packed, publish

OHLC = ["open", "high", "low", "close"]


def analogs(ctx):
    """Read only unrestricted, build-matched public books. No absolute levels needed."""
    root = ctx.inputs / "analogs-data"
    index = json.loads((root / "index.json").read_bytes())
    for item in index["universe"]:
        symbol = item["symbol"]
        if not item.get("packed"):
            continue
        if symbol in publish.CREDIT or symbol == "BASKET" or not publish.SYMBOL.fullmatch(symbol):
            raise ValueError("Not an unrestricted book")
        raw = (root / "assets" / (symbol + ".json")).read_bytes()
        payload = json.loads(raw)
        if sha256(raw).hexdigest() != item["rev"] or payload["cutoff"] != index["cutoff"]:
            raise ValueError("Mixed Analogs editions")
        book = payload["data"]
        if book["legs"] != [symbol]:
            raise ValueError("Mismatched Analog book")
        dates = pd.DatetimeIndex(publish.dates(book["dates"]))
        unit, = book["units"]
        close = packed.decode(book["history"], symbol, unit, len(dates))
        ctx.add_price(symbol, pd.Series(close, index=dates), unit, "Analogs · " + item["source"])


def _chart(ctx, ticker, interval):
    root = ctx.cache / "yahoo" / ctx.as_of
    root.mkdir(parents=True, exist_ok=True)
    path = root / (quote(ticker, safe="") + "-" + interval + ".json.gz")
    # Share the cache across the replay jobs. Serialize access, including
    # requests for aliases, and never retry a denied or rate-limited request.
    with (root / "requests.lock").open("a+") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if not path.exists():
            elapsed = time.time() - path.parent.stat().st_mtime
            if elapsed < .5:
                time.sleep(.5 - max(0., elapsed))
            params = {"interval": interval}
            if interval == "1h":
                params["range"] = "729d"
            else:
                params.update(period1=946684800, period2=int(pd.Timestamp(ctx.as_of, tz="UTC").timestamp())+86400)
            url = "https://query1.finance.yahoo.com/v8/finance/chart/" + quote(ticker, safe="")
            try:
                r = requests.get(url, params=params, headers={"User-Agent": "Mozilla/5.0"},
                                 timeout=25, allow_redirects=False)
                raw = r.content if r.status_code == 200 else json.dumps({"status": r.status_code}).encode()
            except requests.RequestException:
                raw = b'{"status":"connection"}'
            tmp = path.with_suffix(".tmp")
            tmp.write_bytes(gzip.compress(raw, compresslevel=1, mtime=0))
            tmp.replace(path)
    doc = json.loads(gzip.decompress(path.read_bytes()))
    if "status" in doc:
        raise ValueError(f"HTTP {doc['status']}")
    return doc["chart"]["result"][0]


def yahoo(ctx, ticker, interval="1d", *, volume=False):
    """Unadjusted local-session OHLC or start-stamped UTC hourly bars. No daily FX."""
    if interval not in ("1d", "1h") or (interval == "1d" and ticker.endswith("=X")):
        raise ValueError("Use completed hourly sessions for FX")
    try:
        result = _chart(ctx, ticker, interval)
        meta = result["meta"]
        got = meta["symbol"].upper()
        pair = ticker.removesuffix("=X")
        if got != ticker.upper() and not (
                ticker.endswith("=X") and pair.startswith("USD") and got == pair[3:] + "=X"
                and any(meta.get(k, "").replace("/", "") == pair for k in ("shortName", "longName"))):
            raise ValueError("Mismatched symbol")
        dates = pd.to_datetime(result["timestamp"], unit="s", utc=True)
        quote = pd.DataFrame(result["indicators"]["quote"][0], index=dates)
        frame = quote[OHLC].astype(float)
        if volume:
            # An absent volume is unknown. Only an explicit zero identifies an untraded mark.
            frame["volume"] = pd.to_numeric(quote.get("volume", np.nan), errors="coerce")
        if interval == "1d":
            frame.index = dates.tz_convert(meta["exchangeTimezoneName"]).tz_localize(None).normalize()
            frame = frame.loc[:ctx.as_of]
        else:
            end = pd.Timestamp(ctx.as_of, tz="America/New_York") + pd.Timedelta(hours=17)
            frame = frame.loc[dates + pd.Timedelta(hours=1) <= end]
        frame = frame.replace([np.inf, -np.inf], np.nan).dropna(subset=OHLC)
        frame = frame.loc[~frame.index.duplicated(keep="first")].sort_index()
        return frame[(frame.low <= frame[["open", "close"]].min(axis=1)) &
                     (frame.high >= frame[["open", "close"]].max(axis=1))]
    except (OSError, ValueError, IndexError, KeyError, TypeError) as exc:
        ctx.missing.add(f"Yahoo {ticker} {interval} ({exc if isinstance(exc, ValueError) else 'invalid chart'})")
        columns = [*OHLC, "volume"] if volume else OHLC
        return pd.DataFrame(columns=columns, index=pd.DatetimeIndex([]), dtype=float)


def _fixings(ctx):
    """Independent, dated reference fixings where a public NY-roll tape is unavailable."""
    from hybrid import fx_sources, transport

    def on_denied(delay, reason):
        if getattr(reason, "code", None) in (401, 403, 429, 451):
            raise reason

    root = ctx.cache / "reference" / ctx.as_of
    root.mkdir(parents=True, exist_ok=True)
    with transport.SHARED.on_backoff(on_denied):
        for key in ("USDKRW", "USDINR", "USDMYR", "USDBRL", "USDCNY", "ECB"):
            if key in ctx.prices or (key == "ECB" and {"USDIDR", "USDPHP"} <= ctx.prices.keys()):
                continue
            path = root / (key + ".json")
            try:
                if path.exists():
                    data = json.loads(path.read_bytes())
                elif key == "ECB":
                    fx = fx_sources.ecb_all("2000-01-01", ctx.as_of)
                    data = {"USD" + k: fx[k] for k in ("IDR", "PHP")}
                else:
                    data = {key: fx_sources.archive(key, "2000-01-01", ctx.as_of)}
                for symbol, values in data.items():
                    if symbol in ctx.prices:
                        continue
                    if not values or min(values.values()) <= 0:
                        raise ValueError("Invalid fixing series")
                    source = "ECB EXR cross fix" if key == "ECB" else "Fed H.10 noon NY fix"
                    tape = pd.Series(values, dtype=float).sort_index()
                    tape.index = pd.to_datetime(tape.index)
                    ctx.add_price(symbol, tape, "%", source)
                if not path.exists():
                    path.write_text(json.dumps(data, allow_nan=False, sort_keys=True))
            except (ValueError, OSError, RuntimeError, KeyError) as exc:
                ctx.missing.add(f"{key} reference fix ({type(exc).__name__})")


def supplement(ctx):
    """Use exact reciprocals for currency-long outcomes, never negate spot returns."""
    _fixings(ctx)
    for key in ("EU10Y", "EU2Y", "UK10Y", "DE10Y", "DE2Y"):
        asset = "tech:" + key
        if key not in ctx.prices and asset in ctx.prices:
            ctx.add_price(key, ctx.prices[asset], "bp", ctx.sources[asset])
    for symbol in sorted(ctx.prices):
        if len(symbol) == 6 and symbol.startswith("USD") and symbol[3:] + "USD" not in ctx.prices:
            if (ctx.prices[symbol] <= 0).any():
                raise ValueError("Cannot invert non-positive FX")
            ctx.add_price(symbol[3:] + "USD", 1 / ctx.prices[symbol], "%", "1 / " + ctx.sources[symbol])
