"""C01 archived hourly FX downloads. Run with the Hybrid/A49 environment.
No price bars are written on this step. Archive paths remain private.
"""
from __future__ import annotations

import argparse
import concurrent.futures as futures
import gzip
import hashlib
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote, urlencode

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from technicals import feeds as f
from hybrid import transport

NOW = pd.Timestamp("2026-12-14T14:50:24Z")
START = pd.Timestamp("2000-01-01T00:00:00Z")
PAIRS = sorted(s for s, (group, _) in f.assets().items()
               if (group == "FX G10" and s != "DXY")
               or s in {"USDSGD", "USDKRW", "USDCNH"})
assert len(PAIRS) == 48


def archive(root: Path, path: str, url: str, headers=None):
    """Keep exact public response bytes in gzip, with request and retrieval receipt."""
    target = root / "raw" / path
    receipt = target.with_suffix(".meta")
    if receipt.exists():
        record = json.loads(receipt.read_text())
        if record["url"] != url:
            raise ValueError(f"Changed request {path}")
        data = gzip.decompress(target.read_bytes())
        if hashlib.sha256(data).hexdigest() != record["body_sha256"]:
            raise ValueError(f"Changed file {path}")
        return data
    target.parent.mkdir(exist_ok=True, parents=True)
    data = transport.get_bytes(url, timeout=60, headers=headers)
    fetched = datetime.now(timezone.utc).isoformat()
    f.rawsave(target, data)
    record = dict(path=target.relative_to(root).as_posix(),
                  sha256=hashlib.sha256(target.read_bytes()).hexdigest(), url=url,
                  body_sha256=hashlib.sha256(data).hexdigest(), retrieved_utc=fetched)
    temp = receipt.with_suffix(".tmp")
    temp.write_text(json.dumps(record, sort_keys=True))
    os.replace(temp, receipt)
    return data


def chart_page(root, s, cut, limit=30000):
    # Same URL as A49 feeds.duka_request. Preserve every unfiltered raw payload.
    q = dict(path="chart/json3", instrument=s[:3] + "/" + s[3:], offer_side="BID",
             interval="1HOUR", time_direction="P", last_update=int(cut)*1000, limit=limit,
             splits="true", stocks="true", jsonp="a45")
    url = f.source_bars.DUKA + urlencode(q)
    body = archive(root, f"duka/{s}/{int(cut)}_{limit}.json.gz", url,
                   {"Referer": "https://freeserv.dukascopy.com/"}).strip()
    if not (body.startswith(b"a45(") and body.endswith(b");")):
        raise ValueError("Invalid Dukascopy chart envelope")
    rows = json.loads(body[4:-2]) or []
    if not isinstance(rows, list):
        raise ValueError("Missing Dukascopy candles")
    return [r for r in rows if isinstance(r, list) and len(r) == 6]


def chart(root, s):
    cut = int(NOW.floor("h").timestamp()) - 3600
    pages = 0
    while pages < 40:
        rows = chart_page(root, s, cut)
        if not rows:
            break
        pages += 1
        earliest = min(int(r[0]) for r in rows) // 1000
        print(s, "chart", pages, len(rows), str(pd.Timestamp(earliest, unit="s", tz="UTC")),
              flush=True)
        if earliest > cut:
            raise ValueError("Non-advancing cursor")
        if earliest <= START.timestamp():
            break
        cut = earliest - 1
    return pages


def yahoo(root, s):
    ticker = quote(f.yahoo_ticker(s), safe="")
    url = f.market_sources.YAHOO + ticker + "?interval=60m&range=730d"
    body = archive(root, f"yahoo_hour/{s}/{NOW:%Y%m%dT%H%M}_backfill.json.gz", url,
                   {"User-Agent": "Mozilla/5.0"})
    r = json.loads(body)["chart"]["result"][0]
    if not f.yahoo_matches(s, r["meta"]):
        raise ValueError("Yahoo ticker mismatch")
    print(s, "yahoo", len(r["timestamp"]), flush=True)


def backfill(root, provider, symbols):
    def one(s):
        path = root / "raw" / "status" / provider / (s + ".json")
        path.parent.mkdir(exist_ok=True, parents=True)
        try:
            {"chart": chart, "yahoo": yahoo}[provider](root, s)
            reason = ""
        except Exception as exc:
            reason = f"{type(exc).__name__}: {exc}"
            print(s, provider, reason, flush=True)
        path.write_text(json.dumps(dict(asset=s, provider=provider, reason=reason)) + "\n")
    with futures.ThreadPoolExecutor(2) as pool:
        list(pool.map(one, symbols))


def cli():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path, required=True)
    p.add_argument("--provider", choices=["chart", "yahoo"], required=True)
    p.add_argument("--symbols", choices=PAIRS, nargs="+", default=PAIRS)
    args = p.parse_args()
    backfill(args.root, args.provider, args.symbols)


if __name__ == "__main__":
    cli()
