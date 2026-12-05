"""A52(b). Freeze 5 FX and 5 cash-index draws before capturing independent OHLC.

Run from the repository root with PYTHONPATH=. and the A49 private cache.
The raw directory must be private. The report contains only relative differences.
A fresh --freeze refuses to overwrite an existing sample.
"""

import argparse
import asyncio
import csv
import hashlib
import json
import random
from datetime import date, datetime, timedelta
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

import pandas as pd

from hybrid.market_sources import INDEX
from a51_public_comparison import fetch_chart

SEED = 20261205
START, END = "2025-12-01", "2026-11-30"
FIELDS = ("open", "high", "low", "close")
G10_USD = (
    "EURUSD",
    "GBPUSD",
    "AUDUSD",
    "NZDUSD",
    "USDJPY",
    "USDCHF",
    "USDCAD",
    "USDSEK",
    "USDNOK",
)
NY = ZoneInfo("America/New_York")


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def frame(directory, asset):
    return pd.read_csv(
        directory / "bars" / (asset + ".csv"), index_col="date"
    ).sort_index()


def freeze(directory, path):
    rng = random.Random(SEED)
    with (directory / "coverage.csv").open() as f:
        metadata = {row["asset"]: row for row in csv.DictReader(f)}
    eligible = {
        "FX": sorted(
            s for s in G10_USD if metadata[s]["source"].startswith("Dukascopy BID")
        ),
        "Index": sorted(
            s
            for s in INDEX
            if metadata[s]["source"].startswith("Yahoo chart")
            and metadata[s]["instrument_type"] == "index"
            and metadata[s]["asset_class"] == "Indices"
        ),
    }
    sample = []
    for group, assets in eligible.items():
        for asset in rng.sample(assets, 5):
            sessions = (
                frame(directory, asset).loc[START:END].dropna(subset=list(FIELDS)).index
            )
            session = rng.choice(list(sessions))
            sample.append(
                dict(
                    group=group,
                    asset=asset,
                    date=session,
                    primary=metadata[asset]["source"],
                    vendor=(
                        "OANDA:" + asset if group == "FX" else str(INDEX[asset][2])
                    ),
                )
            )
    with path.open("x") as f:
        json.dump(
            dict(seed=SEED, first=START, last=END, eligible=eligible, sample=sample),
            f,
            indent=2,
        )


def index_url(row):
    day = date.fromisoformat(row["date"])
    q = {
        "start-date": str(day - timedelta(days=3)),
        "end-date": str(day + timedelta(days=3)),
        "time-frame": "Daily",
        "add-missing-rows": "false",
    }
    return (
        "https://api.investing.com/api/financialdata/historical/"
        + row["vendor"]
        + "?"
        + urlencode(q)
    )


def capture(row, output):
    if row["group"] == "FX":
        asyncio.run(fetch_chart(row["vendor"], output))
        return
    req = Request(
        index_url(row),
        headers={
            "User-Agent": "Mozilla/5.0",
            "Domain-Id": "www",
            "Origin": "https://www.investing.com",
            "Referer": "https://www.investing.com/",
        },
    )
    with urlopen(req, timeout=40) as response:
        output.write_bytes(response.read())


def external(row, path):
    raw = json.loads(path.read_text())
    session = date.fromisoformat(row["date"])
    if row["group"] == "FX":
        series = []
        for item in raw["p"][1]["s1"]["s"]:
            ts, o, h, lo, c = item["v"][:5]
            local = datetime.fromtimestamp(ts, NY)
            if local.date() + timedelta(days=1) == session:
                if local.hour != 17:
                    raise ValueError("OANDA session does not start in 17:00 NY hour")
                series.append((o, h, lo, c))
        (bars,) = series
        return list(map(float, bars))
    (bars,) = [r for r in raw["data"] if r["rowDateTimestamp"][:10] == row["date"]]
    return [
        float(bars[key])
        for key in ("last_openRaw", "last_maxRaw", "last_minRaw", "last_closeRaw")
    ]


def compare(directory, sample_file, private_refs, output, chart_responses=None):
    sample = json.loads(sample_file.read_text())
    rows = []
    for item in sample["sample"]:
        ref = private_refs / (item["asset"] + ".json")
        if not ref.exists():
            capture(item, ref)
        other = external(item, ref)
        primary = frame(directory, item["asset"]).loc[item["date"], list(FIELDS)]
        chart_meta = {}
        if chart_responses is not None:
            path = chart_responses / (item["asset"] + ".json")
            payload = json.loads(path.read_text())
            if payload["asset"] != item["asset"] or payload["frame"] != "D":
                raise ValueError("Chart response asset or frame differs from freeze")
            (day,) = [r for r in payload["bars"] if r[0] == item["date"]]
            observed = day[1:5]
            if len(observed) != len(FIELDS):
                raise ValueError("Selected chart candle is incomplete")
            error = max(abs(left - right) for left, right in zip(primary, observed))
            if error > 1e-9:
                raise ValueError(f"Chart OHLC differs from A51 by {error}")
            primary = observed
            chart_meta = {
                "chart_build": payload["build"],
                "chart_sha256": digest(path),
                "chart_a51_max_abs_difference": error,
            }
        differences = dict(
            zip(FIELDS, [abs(v - w) / abs(w) for v, w in zip(primary, other)])
        )
        tolerance = 0.001 if item["group"] == "FX" else 0.0025
        where = (
            "https://www.tradingview.com/chart/?symbol="
            + item["vendor"].replace(":", "%3A")
            if item["group"] == "FX"
            else index_url(item)
        )
        rows.append(
            {
                **item,
                **chart_meta,
                "independent_url": where,
                "ref_sha256": digest(ref),
                "convention": (
                    "Dukascopy bid and OANDA unsmoothed midpoint via TradingView. Both use the 17:00 NY roll. OANDA reports a 16:59–17:05 daily trading break."
                    if item["group"] == "FX"
                    else "Yahoo exchange-session cash index and Investing.com historical cash-index session; vendor opening ticks and revisions can differ."
                ),
                **{
                    field + "_difference_pct": round(100 * v, 9)
                    for field, v in differences.items()
                },
                "tolerance_pct": 100 * tolerance,
                "all_ohlc_pass": max(differences.values()) <= tolerance,
            }
        )
    with output.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=rows[0])
        w.writeheader()
        w.writerows(rows)
    n = sum(r["all_ohlc_pass"] for r in rows)
    print(
        f"{n}/{len(rows)} candles pass all four OHLC bounds. Frozen sample {digest(sample_file)}"
    )
    return n == len(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--private", type=Path, required=True)
    parser.add_argument("--reference-raw", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument(
        "--chart-responses",
        type=Path,
        help="Private directory of complete signed-in D JSON chart responses, {asset}.json.",
    )
    parser.add_argument("--freeze", action="store_true")
    args = parser.parse_args()
    if args.reference_raw.resolve().is_relative_to(Path(__file__).resolve().parents[2]):
        parser.error("Store raw independent feeds outside the public repository.")
    args.reference_raw.mkdir(mode=0o700, parents=True, exist_ok=True)
    path = args.reference_raw / "sample.json"
    if args.freeze:
        freeze(args.private, path)
    elif not compare(
        args.private, path, args.reference_raw, args.output, args.chart_responses
    ):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
