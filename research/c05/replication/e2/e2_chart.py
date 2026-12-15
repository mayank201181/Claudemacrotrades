"""Compare the shipped private overlay with the public Python ladder on identical histories."""

import argparse
import json
from pathlib import Path
from collections import Counter
import math
import subprocess

import numpy as np
import pandas as pd
from e2_anomalies import flip_distances, SEED
from scripts.trendlabels.trendlabels import ASSETS
from technicals.feeds import assets

RATE = {k for k, (family, _) in assets().items() if family == "Rates" and k != "TLT"}
RATE.update(m["id"] for m in ASSETS if m["cls"] == "rates")
SPREAD = {"US2Y10Y", "US2Y30Y", "US5Y30Y", "US_DE_10Y", "US_JP_2Y", "US_JP_10Y"}
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("cache", type=Path)
parser.add_argument("--chart", type=Path, default=Path("site/technical-charts.js"))
parser.add_argument("--wire", nargs=2, type=Path, metavar=("REPLAY", "SNAPSHOTS"),
                    help="Check assembled summaries against canonical histories instead of sampling prefixes.")
args = parser.parse_args()
rng = np.random.default_rng(SEED)
proc = subprocess.Popen(
    ["node", str(Path(__file__).with_suffix(".cjs")), str(args.chart)],
    stdin=subprocess.PIPE,
    stdout=subprocess.PIPE,
    text=True,
)
counts = Counter()
errors = Counter()
samples = []
delta_error = 0.0


def compare(asset, x, record=None):
    global delta_error
    y = asset in RATE or asset in SPREAD or (record is not None and record["cls"] == "rates")
    d = flip_distances(x, signed=asset in SPREAD, yield_rate=y and asset not in SPREAD)
    if record is not None:
        assert record["flips"] == d, asset
        counts["wire_rows"] += 1
        if len(x) < 21:
            assert not d["up"] and not d["down"]
            counts["too_short"] += 1
            return
    z = x.reindex(columns=["open", "high", "low", "close"])
    # Avoid pandas decimal truncation at exact thresholds by retaining native
    # floating values in the private pipe and turning NaN into null.
    slots = [
        [idx.date().isoformat()] + [val if math.isfinite(val) else None for val in obs]
        for idx, *obs in z.itertuples(name=None)
    ]
    command = json.dumps(dict(bars=slots, unit="bp" if y else "price"), allow_nan=False)
    proc.stdin.write(command + "\n")
    proc.stdin.flush()
    response = json.loads(proc.stdout.readline())
    counts["comparisons"] += 1
    assert [g["side"] for g in response["groups"]] == [1, -1]
    for group in response["groups"]:
        side = {1: "up", -1: "down"}[group["side"]]
        wanted = d[side]
        got = group["rungs"]
        counts["rungs"] += len(wanted)

        def issue(label):
            errors[label] += 1
            if len(samples) < 10:
                samples.append([asset, x.index[-1].date().isoformat(), label])

        if len(wanted) != len(got):
            issue("counts")
            continue
        for w, g in zip(wanted, got):
            names = sorted(
                k.replace(" (C)", "").replace("5/35", "ma5_35").replace("Don", "donchian").replace("MA", "ma")
                for k in g["name"].split(" + ")
            )
            if names != sorted(w["models"]):
                issue("identity_or_order")
            scale = x.close.iloc[-1] / 100
            if w["pct"] is not None:
                err = abs(g["delta"] / scale - w["pct"]) / max(1, abs(w["pct"]))
            else:
                s = []
                for h, l, c, p in zip(
                    x.high.tail(20), x.low.tail(20), x.close.tail(20), x.close.shift().tail(20)
                ):
                    s.append(abs(c - p) if pd.isna(h) else max(h, p) - min(l, p))
                err = abs(g["delta"] / np.mean(s) - w["atr"]) / max(1, abs(w["atr"]))
            delta_error = max(delta_error, err)
            if err > 1e-7:
                issue("distance")
    ts = d["tsmom_12_1"]
    if ts:
        names = {1: "up", 0: "flat", -1: "down"}
        counts["momentum_notes"] += 1
        text = f"{names[ts['sign']]} now, next sign already fixed {names[ts['next_sign']]}."
        if not any(text in t for t in response["notes"]):
            issue("ts_text")


if args.wire:
    from redteam.driver.recompute import replay

    document, _, frames, _, _ = replay(args.cache, *args.wire)
    for row in document["rows"]:
        key = row["asset"]
        if key == "VIX" or key not in frames:
            assert row["flips"] is None
            counts["percentile_only" if key == "VIX" else "unavailable"] += 1
            continue
        counts["series"] += 1
        compare(key, frames[key], row)
else:
    for family in ("tech", "tl1-fixed-v2"):
        for path in sorted((args.cache / family).glob("*.csv")):
            x = pd.read_csv(path, index_col="date", parse_dates=["date"])
            if len(x) < 320:
                continue
            counts["series"] += 1
            for end in [len(x), *(len(x) - rng.choice(np.arange(1, 60), 5, replace=False))]:
                compare(path.stem, x.iloc[max(0, end - 450) : end])
proc.stdin.close()
assert proc.wait() == 0
item = dict(seed=SEED, tests=counts, errors=errors, first=samples, maximum_relative_error=delta_error)
print(json.dumps(item, indent=2))
assert not errors and counts["series"] > 0
