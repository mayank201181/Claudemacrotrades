"""Public USD translation inputs for the Asia flows tab. Never use them as FX outcomes."""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import hashlib
import json
from pathlib import Path
import time

import requests

from asiaflows import build, sources
from .verify_inputs import HERE, WORK, STATE

UTC = dt.timezone.utc


def retrieve(root, ccy, sym, now):
    """Preserve the actual Yahoo response and receipt outside git, with a dated filename."""
    rows, bars = [], []
    for interval, query in [
        ("1d", f"period1=946684800&period2={int(now.timestamp())}&interval=1d"),
        ("60m", "range=730d&interval=60m"),
    ]:
        base = root / (ccy + "_" + interval)
        path, meta = base.with_suffix(".json"), base.with_suffix(".receipt")
        url = f"https://query1.finance.yahoo.com/v8/finance/chart/{sym}?{query}"
        if not (path.exists() and meta.exists()):
            for attempt in range(3):
                r = requests.get(url, headers=sources.UA, timeout=60)
                if r.status_code not in {500, 502, 503, 504}:
                    break
                time.sleep(2 ** attempt)
            r.raise_for_status()
            receipt = dict(ccy=ccy, interval=interval, url=url, retrieved_utc=dt.datetime.now(UTC).isoformat(),
                           sha256=hashlib.sha256(r.content).hexdigest())
            path.write_bytes(r.content)
            meta.write_text(json.dumps(receipt))
        raw = path.read_bytes()
        record = json.loads(meta.read_bytes())
        if record["sha256"] != hashlib.sha256(raw).hexdigest() or record["url"] != url:
            raise ValueError(f"wrong {path} archive")
        doc = json.loads(raw)["chart"]["result"][0]
        g = doc["meta"]
        if (g.get("symbol") not in (sym, "USD"+sym) or
                g.get("dataGranularity") not in (("60m", "1h") if interval == "60m" else ("1d",))):
            raise ValueError(f"wrong asset or frequency for {sym}")
        bars.append(doc)
        rows.append(record)
    # Match production cut at the last fully completed NY day. Suppress the
    # holiday quote even when a vendor carries a flat Christmas or New Year bar.
    values = sources.completed_fx(*bars, now, require_hourly=True)
    values = {d: v for d, v in values.items() if d[5:] not in ("12-25", "01-01")}
    if not values:
        raise ValueError("no completed quotes for " + ccy)
    for row in rows:
        row.update(first=min(values), last=max(values), combined_n=len(values))
    return values, rows


def obtain(state, work=WORK, receipt=None):
    """Quote cache keyed by state cut. Requires no dashboard JSON or live user session."""
    now = dt.datetime.fromisoformat(state["built_at"]).astimezone(UTC)
    cache = Path(work) / "conversion" / now.strftime("%Y%m%dT%H%M%SZ")
    cache.mkdir(exist_ok=True, parents=True)
    fx, rows = {}, []
    for ccy, sym in build.FX_SYM.items():
        fx[ccy], trace = retrieve(cache, ccy, sym, now)
        rows.extend(trace)
    if receipt:
        with Path(receipt).open("w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
            w.writeheader()
            w.writerows(rows)
    return fx


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--work", type=Path, default=WORK)
    p.add_argument("--receipt", type=Path, default=HERE/"conversion_sources.csv")
    a = p.parse_args()
    histories = obtain(json.loads((a.work/STATE).read_bytes()), a.work, a.receipt)
    for currency, series in histories.items():
        print(currency, len(series), min(series), max(series))
