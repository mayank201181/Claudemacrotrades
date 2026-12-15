"""Check close and rollover mismatches for bounded Yahoo requests. Prints dates, counts and comparisons only."""

import concurrent.futures as cf
import json
import sys
from pathlib import Path
from urllib.parse import quote, urlencode

import numpy as np
import pandas as pd
from hybrid import market_sources, transport
from technicals import data, feeds


def call(s, interval, until, days=12):
    params = dict(
        period1=int((until - pd.Timedelta(days=days)).timestamp()),
        period2=int(until.timestamp()),
        interval=interval,
    )
    url = market_sources.YAHOO + quote(feeds.yahoo_ticker(s), safe="") + "?" + urlencode(params)
    obj = json.loads(transport.get_bytes(url, timeout=20))["chart"]["result"][0]
    meta = obj["meta"]
    idx = pd.to_datetime(obj["timestamp"], unit="s", utc=True).tz_convert("America/New_York")
    return pd.DataFrame(obj["indicators"]["quote"][0], index=idx)[data.OHLC], pd.Timestamp(
        meta["regularMarketTime"], unit="s", tz="UTC"
    ).isoformat()


def probe(s, cut):
    t = pd.Timestamp.now(tz="UTC")
    out = {"symbol": s, "retrieved_utc": t.isoformat()}
    try:
        hrs, mt = call(s, "60m", cut)
        win = hrs.loc[(hrs.index >= cut - pd.Timedelta(hours=24)) & (hrs.index < cut)]
        out["hourly"] = {
            "n": len(win),
            "valid": len(win.dropna()),
            "first": win.index[0].isoformat(),
            "end": win.index[-1].isoformat(),
            "last_date": hrs.index[-1].isoformat(),
        }
        out["last_trade"] = mt
        if s in feeds.YAHOO:
            post, _ = call(s, "60m", t)
            for label, end in [("bounded", cut), ("latest", t)]:
                days, _ = call(s, "1d", end)
                day = days.iloc[-1]
                out[label] = {
                    "latest_date": days.index[-1].isoformat(),
                    "has_close": bool(pd.notna(day.close)),
                    "close_matches_completed": bool(np.isclose(day.close, win.close.iloc[-1], rtol=1e-5)),
                    "close_matches_live": bool(np.isclose(day.close, post.close.iloc[-1], rtol=1e-5)),
                }
    except Exception as exc:
        out["error"] = type(exc).__name__
    return out


if __name__ == "__main__":
    now = (
        pd.Timestamp(json.loads(Path(sys.argv[1]).read_bytes())["snapshot_utc"])
        .tz_convert("America/New_York")
        .floor("h")
    )
    with cf.ThreadPoolExecutor(2) as pool:
        print(
            json.dumps(
                list(
                    pool.map(
                        lambda s: probe(s, now),
                        ["WTI", "DXY", "AUDUSD", "USDINR", "GOLD_FUT", "COPPER", "NATGAS", "SILVER_FUT", "BRENT"],
                    )
                ),
                indent=2,
            )
        )
