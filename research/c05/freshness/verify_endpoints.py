"""Compare live vendor daily row to the desk session and re-open timestamps. Never print prices."""

import json
import sys
import urllib.parse
from pathlib import Path

import numpy as np
import pandas as pd
from hybrid import market_sources, transport
from technicals import data, feeds


def chart(symbol, interval):
    url = (
        market_sources.YAHOO
        + urllib.parse.quote(feeds.yahoo_ticker(symbol), safe="")
        + "?"
        + urllib.parse.urlencode({"range": "5d", "interval": interval})
    )
    result = json.loads(transport.get_bytes(url, timeout=15))["chart"]["result"][0]
    idx = pd.to_datetime(result["timestamp"], unit="s", utc=True).tz_convert("America/New_York")
    bars = pd.DataFrame(result["indicators"]["quote"][0], index=idx)[data.OHLC]
    return bars


def compare(symbol, cutoff):
    end = cutoff.tz_convert("America/New_York").floor("h")
    hours = chart(symbol, "60m").dropna()
    days = chart(symbol, "1d").dropna()
    session = hours.loc[(hours.index >= end - pd.Timedelta(hours=23)) & (hours.index < end)]
    event = {
        "source": symbol,
        "retrieved_utc": pd.Timestamp.now(tz="UTC").isoformat(),
        "latest_day": str(days.index[-1].date()),
        "n_hour": len(session),
        "latest_hour": hours.index[-1].isoformat(),
        "session_hours": [s.isoformat() for s in session.index],
    }
    target = end.normalize()
    if target in days.index and len(session):
        expected = days.loc[target]
        observed = pd.Series(
            dict(
                open=session.iloc[0].open,
                high=session.high.max(),
                low=session.low.min(),
                close=session.iloc[-1].close,
            )
        )
        event["day_matches_session"] = {k: bool(np.isclose(expected[k], observed[k], rtol=0.00001)) for k in data.OHLC}
        event["day_matches_reopen_last"] = bool(np.isclose(expected.close, hours.iloc[-1].close, rtol=0.00001))
    return event


if __name__ == "__main__":
    now = pd.Timestamp(json.loads(Path(sys.argv[1]).read_bytes())["snapshot_utc"])
    print(json.dumps([compare(s, now) for s in ["WTI", "DXY", "GOLD_FUT", "BRENT"]], indent=2))
