"""Probe the shaped public windows without saving prices. Requires the C05 baseline PYTHONPATH."""

import datetime as dt
import gzip
import json
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.error import HTTPError

import pandas as pd
from hybrid import official_yields
from technicals import data, feeds


def _stamp(t):
    return pd.Timestamp(t, unit="s", tz="UTC").isoformat() if t else None


def probe(now, root, target, source):
    event = {"source": source, "retrieved_utc": pd.Timestamp.now(tz="UTC").isoformat()}
    try:
        if source == "duka":
            for reason, t in [
                ("desk_cut", now.floor("h") - pd.Timedelta(hours=1)),
                ("last_complete", now.floor("h") - pd.Timedelta(seconds=1)),
                ("latest", pd.Timestamp.now(tz="UTC").floor("h") - pd.Timedelta(hours=1)),
            ]:
                rec = feeds.duka_request("EURUSD", root, int(t.timestamp()), 60)
                end = pd.Timestamp(max(r[0] for r in rec), unit="ms", tz="UTC")
                event[reason] = dict(
                    request=t.isoformat(),
                    end=end.isoformat(),
                    positive_volume=bool(next(r[-1] for r in rec if r[0] == end.timestamp() * 1000) > 0),
                )
        elif source.startswith("yahoo"):
            s = source.split(":")[1]
            hourly = s not in feeds.YAHOO
            feeds.fetch_yahoo(s, root, now, "refresh", hourly)
            path = next((root / "raw" / ("yahoo_hour" if hourly else "yahoo_day") / s).glob("*.gz"))
            result = json.loads(gzip.decompress(path.read_bytes()))["chart"]["result"][0]
            frame, zone = feeds.yahoo_frame(s, root, hourly)
            event.update(
                zone=zone,
                window_end=str(frame.index[-1]),
                latest_complete=str(frame.dropna().index[-1]),
                regular_end=_stamp(result["meta"]["currentTradingPeriod"]["regular"]["end"]),
                last_trade=_stamp(result["meta"]["regularMarketTime"]),
            )
            if hourly:
                log = []
                out = data.ny_daily(frame, s, now, log)
                event.update(
                    daily_end=str(out.index[-1].date()) if len(out) else None,
                    obs_last_session=int(
                        sum(
                            (
                                i + pd.Timedelta(hours=1) <= now
                                and i > now.floor("h") - pd.Timedelta(hours=25)
                                and i.minute == 0
                                and i.second == 0
                            )
                            for i in frame.dropna().index
                        )
                    ),
                )
        else:
            obs, meta = official_yields.observed(source, target - dt.timedelta(days=18), target)
            event.update(provider=meta["provider"], last=max(obs, default=None))
    except HTTPError as exc:
        event.update(error=type(exc).__name__, code=exc.code)
    except Exception as exc:
        event.update(error=type(exc).__name__)
    event["elapsed"] = round((pd.Timestamp.now(tz="UTC") - pd.Timestamp(event["retrieved_utc"])).total_seconds(), 3)
    return event


if __name__ == "__main__":
    idx = json.loads(Path(sys.argv[1]).read_bytes())
    now = pd.Timestamp(idx["snapshot_utc"])
    target = now.date()
    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp)
        sources = [
            "duka",
            "yahoo:EURUSD",
            "yahoo:USDINR",
            "yahoo:WTI",
            "yahoo:DXY",
            "yahoo:NIFTY",
            "yahoo:KOSPI",
            "JP10Y",
            "AU10Y",
            "UK10Y",
            "EU10Y",
            "EU2Y",
        ]
        with ThreadPoolExecutor(5) as pool:
            results = list(pool.map(lambda s: probe(now, root, target, s), sources))
    print(json.dumps(dict(reference=now.isoformat(), events=results), indent=2))
