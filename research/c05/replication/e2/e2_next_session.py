"""Independent C05 E2 walk-forward test using the following observed bar as perturbation.
No price or raw history is output. Provide the cache path including tech, tl1-fixed-v2 and ratios directories.
"""

import argparse
import json
import numpy as np
import pandas as pd
from e2_anomalies import flip_distances, SEED
from collections import Counter
from pathlib import Path
from scripts.trendlabels.trendlabels import ASSETS
from scripts.trendlabels import ratio_rows as rr
from technicals.feeds import assets
from statistics import fmean

RATE = {k for k, (family, _) in assets().items() if family == "Rates" and k != "TLT"}
RATE.update(m["id"] for m in ASSETS if m["cls"] == "rates")

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("cache", type=Path)
BASE = parser.parse_args().cache
SPREAD = {"US2Y10Y", "US2Y30Y", "US5Y30Y", "US_DE_10Y", "US_JP_2Y", "US_JP_10Y"}
SAMPLE = 60
stats = Counter()
err = Counter()
target = []
maximum = Counter()


def bad(asset, day, model, kind):
    err[kind] += 1
    if len(target) < 60:
        target.append(dict(asset=asset, day=day, model=model, error=kind))


def tol(x):
    return 64 * np.finfo(float).eps * max(abs(x))


def sign(x, t):
    return 0 if abs(x) <= t else 1 if x > 0 else -1


def model_margin(close, m):
    if m == "ma5_35":
        return fmean(close[-5:]) - fmean(close[-35:])
    n = int(m[2:])
    return close[-1] - fmean(close[-n:])


def ch_state(c, h, l, n):
    for j in range(len(c) - 1, n - 1, -1):
        top, low, value = h[j - n : j], l[j - n : j], c[j - n : j]
        use = (np.isfinite(top + low) & (value <= top) & (value >= low)).all()
        if c[j] > max((h if use else c)[j - n : j]):
            return 1
        if c[j] < min((l if use else c)[j - n : j]):
            return -1
    return 0


def normalize(c, h, l):
    if not len(c):
        return np.nan
    if (np.isnan(h) ^ np.isnan(l)).any():
        return np.nan
    true = []
    for j in range(-20, 0):
        if np.isnan(h[j]):
            true.append(abs(c[j] - c[j - 1]))
        else:
            true.append(max(h[j] - l[j], abs(h[j] - c[j - 1]), abs(l[j] - c[j - 1])))
    return fmean(true)


def process(asset, x):
    seen = 0
    signed = asset in SPREAD
    yld = asset in RATE and not signed
    mode = dict(signed=signed, yield_rate=yld)
    c_all = x.close.to_numpy()
    h_all = x.high.to_numpy()
    l_all = x.low.to_numpy()
    for i in range(max(253, len(x) - SAMPLE), len(x)):
        c, h, l = [v[:i] for v in (c_all, h_all, l_all)]
        if not np.isfinite(c).all():
            stats["missing"] += 1
            continue
        observed = x.index[i].date().isoformat()

        def fail(m, kind):
            bad(asset, observed, m, kind)

        new = c_all[i]
        last = c[-1]
        scale = normalize(c, h, l)
        result = flip_distances(x.iloc[:i], **mode)
        json.dumps(result, allow_nan=False)
        if any(result[f"nearest_{side}"] != next(iter(result[side]), None) for side in ("up", "down")):
            fail("all", "nearest")
        seen += 1
        stats["spread_cuts" if signed else "yield_cuts" if yld else "price_cuts"] += 1
        stats["cuts"] += 1
        if i % 10 == 0:
            scaled = flip_distances(x.iloc[:i] * 100, **mode)
            stats["rebase"] += 1
            if scaled["states"] != result["states"]:
                fail("all", "scaled_states")
            if [v["models"] for side in ("up", "down") for v in scaled[side]] != [
                v["models"] for side in ("up", "down") for v in result[side]
            ]:
                fail("all", "scaled_rungs")

        ladders = {}
        for side, direction in (("up", 1), ("down", -1)):
            prior = 0
            number = 0
            for item in result[side]:
                stats["rungs"] += 1
                if (signed or last <= 0) and item["pct"] is not None:
                    fail("all", "signed_pct")
                if item["count"] != len(item["models"]):
                    fail("all", "count")
                number += item["count"]
                if item["cumulative"] != number:
                    fail("all", "cumulative")
                if scale and item["atr"] is None:
                    fail("all", "missing_atr")
                    continue
                distance = scale * item["atr"] if scale else item["pct"] * last / 100
                if direction * distance < prior:
                    fail("all", "wrong_side")
                prior = direction * distance
                if not signed and last > 0:
                    mismatch = abs(distance - item["pct"] * last / 100) / scale
                    maximum["pct_atr_gap"] = max(maximum["pct_atr_gap"], float(mismatch))
                    if mismatch > 2e-6:
                        fail("all", "unit")
                for key in item["models"]:
                    stats["counted_flips"] += 1
                    if key in ladders:
                        fail(key, "duplicate")
                    ladders[key] = (direction, distance)
        automatic = {r["model"]: r for r in result["roll_through"]}
        blocked = {r["model"]: r for r in result["nonpositive"]}
        for state in result["states"]:
            m = state["model"]
            s = state["sign"]
            if m.startswith("ma"):
                stats["ma_checks"] += 1
                tolerance = tol(c[-200:])
                now = sign(model_margin(c, m), tolerance)
                nxt = sign(model_margin(c_all[: i + 1], m), tolerance)
                flat = sign(model_margin(np.append(c, last), m), tolerance)
                if s != now:
                    fail(m, "sign")
                if m in automatic:
                    stats["roll_through"] += 1
                    if not (flat == -s == automatic[m]["to"] and automatic[m]["from"] == s):
                        fail(m, "roll")
                    boundary = scale * automatic[m]["atr"]
                elif m in blocked:
                    stats["nonpositive"] += 1
                    if flat == -s and s:
                        fail(m, "roll_excluded")
                    if signed or blocked[m]["pct"] > -100:
                        fail(m, "nonpositive")
                    continue
                elif m in ladders:
                    direction, boundary = ladders[m]
                    if direction != -s:
                        fail(m, "rung_state")
                else:
                    if s:
                        fail(m, "missing_ma")
                    stats["neutral"] += 1
                    continue
                # With next close at the published threshold, compare signs just above and below.
                e = max(2.0e-8 * abs(boundary), 2.0e-8 * scale, 2000 * tolerance)
                for way in (-1, 1):
                    margin = model_margin(np.r_[c[-200:], last + boundary + way * e], m)
                    if sign(margin, tolerance) != way:
                        fail(m, "wrong_boundary")
                actual = new - last
                if abs(actual - boundary) > e and sign(actual - boundary, e) != nxt:
                    fail(m, "wrong_next")
            else:
                stats["channel_checks"] += 1
                n = int(m[8:])
                valid = np.isfinite(h + l) & (l <= c) & (c <= h)
                basis = valid[-n:].all()
                if basis != (state["basis"] == "high_low"):
                    fail(m, "basis")
                upper, lower = (h, l) if basis else (c, c)
                now = ch_state(c, h, l, n)
                if now != s:
                    fail(m, "channel_sign")
                if s:
                    if m not in ladders:
                        fail(m, "missing_channel")
                        continue
                    direction, boundary = ladders[m]
                    edge = max(upper[-n:]) if now == -1 else min(lower[-n:])
                    if direction != -now or abs((edge - last) - boundary) > 2e-8 * max(scale, abs(boundary)):
                        fail(m, "channel_edge")
                    if direction * (new - edge) > 0:
                        stats["channel_crossed"] += 1
                        # The next print belongs to a potentially different information regime.
                        tomorrow = flip_distances(x.iloc[: i + 1], **mode)
                        future = next(k for k in tomorrow["states"] if k["model"] == m)
                        if future["sign"] != direction:
                            fail(m, "channel_roll_basis")
                elif m in ladders:
                    fail(m, "neutral_channel")
        ts = result["tsmom_12_1"]
        if ts:
            stats["tsmom"] += 1
            if signed and ts["pct"] is not None:
                fail("ts", "signed_pct")
            if ts["sign"] != np.sign(c[i - 22] - c[i - 253]) or ts["next_sign"] != np.sign(
                c[i - 21] - c[i - 252]
            ):
                fail("ts", "sign")
            if abs(scale * ts["atr"] - (c[i - 231] - last)) > 2.0e-8 * max(scale, abs(c[i - 231] - last)):
                fail("ts", "ts_atr")
            if i + 21 < len(c_all):
                stats["ts_observed"] += 1
                fm = c_all[: i + 22]
                real = np.sign(fm[-22] - fm[-253])
                delta = new - last - scale * ts["atr"]
                if abs(delta) > 2e-8 * max(scale, abs(new - last)) and np.sign(delta) != real:
                    fail("ts", "delayed_observed")
    return seen


for folder in ("tech", "tl1-fixed-v2"):
    for p in sorted((BASE / folder).glob("*.csv")):
        f = pd.read_csv(p, index_col="date", parse_dates=["date"])
        if len(f) < 254:
            stats["too_short"] += 1
            continue
        if process(p.stem, f):
            stats["files"] += 1

# Additional ratio rows via local, cache-only replay.

live = json.loads((BASE / "tl1-fixed-v2/labels.json").read_text())
bodies = {}
for f in (BASE / "ratios").glob("*.bin"):
    url = json.loads(f.with_suffix(".json").read_text())["url"]
    bodies[url] = f.read_bytes()


def read(url):
    if url not in bodies:
        raise FileNotFoundError("no original response in local archive")
    return bodies[url]


frames, labels = {}, {}
for a in live["rows"]:
    key = a["asset"]
    bars = pd.read_csv(BASE / "tl1-fixed-v2" / (key + ".csv"), index_col="date", parse_dates=["date"])
    labels[key] = dict(a, level=bars.close.iloc[-1])
    if a["cls"] == "rates":
        bars = bars * 100
    frames[key] = bars
for key in ("VIX", "US2Y10Y", "US5Y30Y"):
    frames[key] = pd.read_csv(BASE / "tech" / (key + ".csv"), index_col="date", parse_dates=["date"])
for key in rr.SPECS:
    try:
        panel, due = rr._synthetic(
            key, frames, labels, pd.Timestamp(live["generated_utc"]).to_pydatetime(), read
        )
    except FileNotFoundError:
        stats["unavailable_ratios"] += 1
        continue
    process(key, panel)
    stats["ratio_series"] += 1
out = dict(seed=SEED, stats=stats, maximum=maximum, errors=err, first=target)
assert stats["files"] and not err, target[:3]
print(json.dumps(out, indent=2, sort_keys=True))
