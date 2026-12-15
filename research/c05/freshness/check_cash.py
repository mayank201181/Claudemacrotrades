"""Check whether a cash index has a dated OHLC and a close-time metadata quote."""

import datetime as dt
import json
import sys
from pathlib import Path
from urllib.parse import quote, unquote, urlsplit
from zoneinfo import ZoneInfo

from scripts.trendlabels import trendlabels as tl


def inspect(a, obj, at):
    res = obj["chart"]["result"][0]
    meta = res["meta"]
    ts = res["timestamp"]
    tz = ZoneInfo(a["tz"])
    quote_time = dt.datetime.fromtimestamp(meta["regularMarketTime"], tz)
    last = dt.datetime.fromtimestamp(ts[-1], tz)
    q = res["indicators"]["quote"][0]
    after = quote_time >= dt.datetime.combine(last.date(), dt.time.fromisoformat(a["close"]), tz)
    return {
        "retrieved": at,
        "symbol": a["id"],
        "last_stamp": last.isoformat(),
        "last_complete": max(
            dt.datetime.fromtimestamp(s, tz).date().isoformat() for i, s in enumerate(ts) if q["close"][i] is not None
        ),
        "meta_stamp": quote_time.isoformat(),
        "post_cut": after,
        "high_low_match": all(q[k][-1] == meta.get("regularMarketDay" + k.capitalize()) for k in ["high", "low"]),
    }


def main(root):
    assets = {a["sym"]: a for a in tl.ASSETS if a["cls"] == "equities"}
    for f in root.glob("*.json"):
        m = json.loads(f.read_bytes())
        key = unquote(urlsplit(m["url"]).path.rsplit("/", 1)[-1])
        if key in assets:
            print(inspect(assets[key], json.loads(f.with_suffix("").read_bytes()), m["retrieved_utc"]))
    for a in assets.values():
        url = "https://query1.finance.yahoo.com/v8/finance/chart/" + quote(a["sym"]) + "?interval=1d&range=1mo"
        obj = json.loads(tl.http(url, tries=1))
        print(inspect(a, obj, dt.datetime.now(dt.timezone.utc).isoformat()))
        tl.time.sleep(1)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
