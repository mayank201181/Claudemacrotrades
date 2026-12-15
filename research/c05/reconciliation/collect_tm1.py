"""Supplement TL1 bars with public TM1 native equity/ETF and US rate inputs.
Never fetches Yahoo daily FX. No connection to the live monitor.
"""
import argparse
import csv
import datetime as dt
import hashlib
import io
import json
import math
import urllib.parse
from pathlib import Path
from zoneinfo import ZoneInfo

from collect_tl1 import Capture, load_publisher

ETFS = dict(WTI="USO", BRENT="BNO", NATGAS="UNG", GOLD="GLD", SILVER="SLV", COPPER="CPER")


def quotes(raw, cutoff, adjusted):
    root = json.loads(raw)["chart"]["result"][0]
    tz = ZoneInfo(root["meta"]["exchangeTimezoneName"])
    close = root["indicators"]["quote"][0]["close"]
    prices = root["indicators"]["adjclose"][0]["adjclose"] if adjusted else close
    factor = 0 if adjusted else 1
    paired = []
    for stamp, c, p in zip(root["timestamp"], close, prices, strict=True):
        d = dt.datetime.fromtimestamp(stamp, tz).date()
        if d > cutoff or c is None or not math.isfinite(c) or c <= 0:
            continue
        if p:
            factor = p/c
        paired.append((d, p, c))
    last = max(i for i, (_, p, _) in enumerate(paired) if p)
    return {d: p if p else c*factor for i, (d, p, c) in enumerate(paired) if p or i > last}


def fetch(repo, labels, cache):
    if cache.resolve().is_relative_to(Path(__file__).resolve().parents[3]) or cache.resolve().is_relative_to(repo.resolve()):
        raise ValueError("Cache must stay outside source checkout")
    tl = load_publisher(repo)
    doc = json.loads(labels.read_text())
    now = dt.datetime.fromisoformat(doc["generated_utc"])
    start = dt.datetime.fromisoformat(doc["run_date"]).replace(tzinfo=dt.UTC)
    start = start.replace(year=start.year-8)
    get = Capture(cache / "raw", tl.UA)
    notes = {}
    for a in tl.ASSETS:
        name = a["id"]
        try:
            if name in ETFS or a["cls"] == "equities":
                sym = ETFS.get(name, a["sym"])
                symbol = urllib.parse.quote(sym)
                url = (f"https://query1.finance.yahoo.com/v8/finance/chart/{symbol}"
                       f"?period1={int(start.timestamp())}&period2={int(now.timestamp())}&interval=1d&events=div%2Csplit")
                bars = quotes(get(url), now.date(), name in ETFS)
            elif a["src"] == "treasury":
                sym = "DGS" + name[3:-1]
                url = f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={sym}&cosd={start.date()}"
                rows = list(csv.reader(io.StringIO(get(url).decode())))
                if rows[0][1] != sym:
                    raise RuntimeError("Unexpected FRED header")
                bars = {dt.date.fromisoformat(d): float(c) for d, c in rows[1:] if c not in ("", ".")
                        and d <= now.date().isoformat()}
            else:
                continue
            if len(bars) < 260:
                raise RuntimeError("Insufficient TM1 bars")
            target = cache / (name + ".csv")
            with target.open("w") as f:
                w = csv.writer(f)
                w.writerow(["date", "close"])
                w.writerows(sorted(bars.items()))
            notes[name] = {"source": sym, "bars": len(bars), "last": max(bars).isoformat(),
                           "sha256": hashlib.sha256(target.read_bytes()).hexdigest()}
            print(name, sym, len(bars), max(bars), flush=True)
        except Exception as e:
            notes[name] = {"error": f"{type(e).__name__} {e}"}
            print(name, notes[name]["error"], flush=True)
    (cache / "manifest.json").write_text(json.dumps(notes, indent=2))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    for key in ["repo", "labels", "cache"]:
        p.add_argument("--" + key, required=True, type=Path)
    fetch(**vars(p.parse_args()))
