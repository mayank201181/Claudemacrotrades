"""Verify provider index identities and split basis of native Yahoo ETF candles.

Run from the integrated repo root:
  PYTHONPATH=. python tests/source_identity.py --raw path/to/raw [--refresh]

Snapshots retain the instrument subdocument and full-page SHA256. The source
webpage can contain transient session state, which is unnecessary to replay.
"""
import argparse
from datetime import datetime, timezone
import gzip
import hashlib
import json
from pathlib import Path
import re
from urllib.parse import urlencode

import pandas as pd
import requests


INDEX = {
    "SET": ("thailand-set", "38015", False),
    "CSI300": ("csi300", "940801", False),
    "HSTECH": ("hang-seng-tech", "1164092", False),
    "FTXIN9": ("ftse-china-a50", "28930", False),
    "MOVE": ("ice-bofaml-move", "1164091", False),
    # Independent labelled CFD; excluded as a replacement for the ICE cash DXY.
    "DXY": ("usdollar", "942611", True),
}
FUNDS = ("EWZ", "GLD", "TLT", "USO")


def check_identity(raw, refresh):
    directory = raw / "identity"
    directory.mkdir(parents=True, exist_ok=True)
    for symbol, (slug, expected, is_cfd) in INDEX.items():
        path = directory / f"{symbol}.json"
        if refresh:
            url = f"https://www.investing.com/indices/{slug}-historical-data"
            r = requests.get(url, headers={"User-Agent": "Mozilla/5.0"}, timeout=30)
            r.raise_for_status()
            script = re.search(r'<script[^>]*id="__NEXT_DATA__"[^>]*>(.*?)</script>', r.text, re.S)
            state = json.loads(script[1])["props"]["pageProps"]["state"]
            if isinstance(state, str):
                state = json.loads(state)
            live = state["indexStore"]["instrument"]
            data = {k: live[k] for k in ("base", "name", "exchange")}
            data.update(source=url, source_sha256=hashlib.sha256(r.content).hexdigest())
            path.write_text(json.dumps(data, indent=2))
        record = json.loads(path.read_text())
        assert record["base"]["id"] == expected and record["base"]["type"] == "index"
        assert record["base"]["isCfd"] is is_cfd and record["base"]["path"].rstrip("/").endswith("/" + slug)
        print(symbol, expected, record["name"]["fullName"], "CFD" if is_cfd else "native index")


def corporate_actions(raw, refresh):
    directory = raw / "corporate_actions"
    directory.mkdir(parents=True, exist_ok=True)
    for symbol in FUNDS:
        path = directory / (symbol + ".json.gz")
        if refresh:
            params = {"period1": 946684800, "period2": int(datetime.now(timezone.utc).timestamp()),
                      "interval": "1d", "events": "div,splits"}
            url = "https://query1.finance.yahoo.com/v8/finance/chart/" + symbol + "?" + urlencode(params)
            r = requests.get(url, headers={"User-Agent": "Mozilla/5.0"}, timeout=30)
            r.raise_for_status()
            path.write_bytes(gzip.compress(r.content, mtime=0))
            path.with_name(symbol + ".url").write_text(url + "\n")
        chart = json.loads(gzip.decompress(path.read_bytes()))["chart"]["result"][0]
        assert chart["meta"]["symbol"] == symbol
        zone = chart["meta"]["exchangeTimezoneName"]
        dates = pd.to_datetime(chart["timestamp"], unit="s", utc=True).tz_convert(zone).normalize()
        quote = pd.DataFrame(chart["indicators"]["quote"][0], index=dates)
        events = chart.get("events", {})
        for split in events.get("splits", {}).values():
            ex_date = pd.Timestamp(split["date"], unit="s", tz="UTC").tz_convert(zone).normalize()
            ratio = quote.open.loc[ex_date] / quote.close.shift().loc[ex_date]
            print(symbol, ex_date.date(), split["splitRatio"], "split-day open / previous close", round(ratio, 6))
        print(symbol, "distributions", len(events.get("dividends", {})))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--raw", type=Path, required=True)
    parser.add_argument("--refresh", action="store_true")
    args = parser.parse_args()
    check_identity(args.raw, args.refresh)
    corporate_actions(args.raw, args.refresh)
