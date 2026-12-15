"""Date-only vendor response and cut diagnostics. No private history needed."""

import json
import sys
import tempfile
import urllib.parse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pandas as pd
from hybrid import market_sources, transport
from technicals import data, feeds


def inspect(ref, source):
    event = {"source": source, "retrieved_utc": pd.Timestamp.now(tz="UTC").isoformat()}
    end = ref.floor("h")
    try:
        if source.startswith("duka:"):
            symbol = source.split(":")[1]
            with tempfile.TemporaryDirectory() as d:
                root = Path(d)
                rows = feeds.duka_request(symbol, root, int(end.timestamp()) - 1, 108)
                if not rows:
                    return {**event, "no_rows": True}
                hours = feeds.duka_frame(symbol, root)
                event.update(duka_last=hours.index[-1].isoformat())
                session = data.ny_daily(hours, symbol, ref, [])
                event.update(last_roll=str(session.index[-1].date()) if len(session) else None)
        else:
            symbol = source.split(":")[1]
            sym = feeds.yahoo_ticker(symbol)
            hourly = symbol not in feeds.YAHOO
            query = {"range": "1mo", "interval": "60m" if hourly else "1d"}
            url = market_sources.YAHOO + urllib.parse.quote(sym, safe="") + "?" + urllib.parse.urlencode(query)
            result = json.loads(transport.get_bytes(url, timeout=15))["chart"]["result"][0]
            stamp = pd.to_datetime(result["timestamp"], unit="s", utc=True)
            hours = pd.DataFrame(result["indicators"]["quote"][0], index=stamp)[data.OHLC]
            if not hourly:
                meta = result["meta"]
                event["period"] = {
                    k: pd.Timestamp(v, unit="s", tz="UTC").isoformat()
                    for k, v in meta["currentTradingPeriod"]["regular"].items()
                    if k in ("start", "end")
                }
                event["match_meta"] = {
                    k: bool(hours.iloc[-1][k] == meta.get(field))
                    for k, field in zip(
                        ["close", "high", "low"],
                        ["regularMarketPrice", "regularMarketDayHigh", "regularMarketDayLow"],
                    )
                }
                event["bars"] = {t.isoformat(): list(hours.columns[r.notna()]) for t, r in hours.tail(4).iterrows()}
                return event
        exp = pd.date_range(end - pd.Timedelta(hours=24), periods=24, freq="h")
        missing = exp.difference(hours.index)
        nulls = exp.intersection(hours[hours.isna().any(axis=1)].index)
        event.update(missing=[t.isoformat() for t in missing], nulls=[t.isoformat() for t in nulls])
    except Exception as e:
        event["error"] = type(e).__name__
    return event


if __name__ == "__main__":
    idx = json.loads(Path(sys.argv[1]).read_bytes())
    now = pd.Timestamp(idx["snapshot_utc"])
    with ThreadPoolExecutor(4) as pool:
        results = list(
            pool.map(
                lambda s: inspect(now, s),
                [
                    "duka:EURUSD",
                    "duka:GBPUSD",
                    "duka:USDSGD",
                    "duka:USDINR",
                    "duka:USDCNH",
                    "yahoo:EURUSD",
                    "yahoo:USDINR",
                    "yahoo:KOSPI",
                    "yahoo:NIFTY",
                    "yahoo:DXY",
                    "yahoo:WTI",
                    "yahoo:BRENT",
                    "yahoo:GOLD_FUT",
                ],
            )
        )
    print(json.dumps(results, indent=2))
