"""Independent indicator replay for C23 cards."""

import csv
import json
from collections import Counter
from math import isclose
from os import environ
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
WORK = Path(environ["C23_WORK"])


def ma(x, period, alpha=None):
    good = np.flatnonzero(np.isfinite(x))
    if len(good) < period:
        return x * float("nan")
    seed = good[period - 1]
    vals = x.copy()
    vals.iloc[:seed] = np.nan
    vals.iloc[seed] = x.iloc[good[:period]].mean()
    return (
        vals.ewm(adjust=False, ignore_na=True, alpha=alpha or 2 / (period + 1)).mean().where(np.isfinite(x))
    )


def line(b):
    c = b.close
    d = c.diff()
    g = ma(d.clip(lower=0), 14, 1 / 14)
    u = ma(-d.clip(upper=0), 14, 1 / 14)
    rsi = 100 - 100 / (1 + g / u)
    rsi.loc[g + u == 0] = 50
    tr = np.maximum(b.high, c.shift()) - np.minimum(b.low, c.shift())
    tr = tr.where((b.high > b.low) & (c >= b.low) & (c <= b.high))
    atr = pd.Series(np.nan, index=tr.index)
    ix = np.flatnonzero(tr.notna().to_numpy())
    if len(ix):
        for ids in np.split(ix, np.flatnonzero(np.diff(ix) > 3) + 1):
            atr.iloc[ids] = ma(tr.iloc[ids], 14, 1 / 14)
    macd = ma(c, 12) - ma(c, 26)
    line = macd / atr
    signal = ma(macd, 9) / atr
    recent = line.shift().rolling(756, min_periods=681)
    q05 = recent.quantile(0.05)
    q95 = recent.quantile(0.95)
    q95.iloc[:756] = q05.iloc[:756] = np.nan
    return pd.DataFrame(
        dict(
            rsi=rsi,
            macd_atr=line,
            signal_atr=signal,
            macd_p05=q05,
            macd_p95=q95,
            rsi_side=(rsi <= 30 + 1e-12).astype(int) - (rsi >= 70 - 1e-12).astype(int),
            macd_side=(line <= q05 + 1e-12).astype(int) - (line >= q95 - 1e-12).astype(int),
        )
    )


def runs(f, blocks, side):
    where = np.flatnonzero(f == side)
    if not len(where):
        return []
    split = np.flatnonzero((np.diff(where) > 3) | (np.diff(blocks[where]) != 0)) + 1
    return [
        ix
        for ix in np.split(where, split)
        if ix[-1] == len(f) - 1 or (ix[-1] + 3 < len(f) and blocks[ix[-1]] == blocks[ix[-1] + 3])
    ]


def same(x, y, msg):
    if isinstance(y, float) and np.isnan(y):
        y = None
    if isinstance(y, float):
        assert x is not None and isclose(x, y, rel_tol=1e-7, abs_tol=1e-8), (x, y, msg)
    else:
        assert x == y, (x, y, msg)


def check(meta, cards, counts):
    m = meta["market"]
    frame = pd.read_csv(WORK / "bars" / f"{m}.csv", float_precision="round_trip")
    frame["block"] = (
        frame.segment.ne(frame.segment.shift()) | pd.to_datetime(frame.date).diff().dt.days.gt(30)
    ).cumsum()
    blocks = frame.block.to_numpy()
    today = frame.iloc[-1]
    price = False
    lastpos = {}
    for w in [63, 126, 252, 504, 1260]:
        last = frame.close.tail(w)
        pos = (today.close - last.min()) / (last.max() - last.min()) if last.min() < last.max() else np.nan
        if pos <= 0.1 + 1e-12 or pos >= 0.9 - 1e-12:
            price = True
        lastpos[str(w)] = pos
    lines = pd.concat([line(part) for _, part in frame.groupby("block")])
    q = lines.iloc[-1]
    same(m in cards, bool(price or q.rsi_side != 0 or q.macd_side != 0), m + " eligibility")
    counts["fresh"] += 1
    if m not in cards:
        return
    row = cards[m]
    counts["flagged"] += 1
    for k, v in lastpos.items():
        same(row["positions"][k], v, m + " " + k)
    for k in ["macd_atr", "signal_atr", "macd_p05", "macd_p95"]:
        same(row["macd"][k], q[k], m + " " + k)
    same(row["rsi"]["value"], q.rsi, m + " RSI")
    delta = frame.close - frame.close.rolling(5).mean()
    rel = np.where(delta > 1e-12, "above", np.where(delta < -1e-12, "below", "at"))
    same(row["ma5"]["side"], rel[-1], m + " MA5")
    start = np.flatnonzero((rel != rel[-1]) | (blocks != blocks[-1]))
    i = max((start[-1] + 1 if len(start) else 0), 4)
    same(row["ma5"]["since"], frame.date.iloc[i], m + " MA5 since")
    for k in ["rsi", "macd"]:
        side = int(q[k + "_side"])
        state = row[k]
        same(state["side"], {1: "low", -1: "high", 0: None}[side], m + " " + k + " side")
        if not side:
            continue
        counts[k] += 1
        r = runs(lines[k + "_side"].to_numpy(), blocks, side)
        a = r[-1][0]
        n = len(frame) - a
        same(state["age"], n, m + " " + k + " age")
        same(state["start"], frame.date.iloc[a], m + " " + k + " start")
        same(state["closes_outside"], n - len(r[-1]), m + " " + k + " off")
        same(state["prior_n"], len(r) - 1, m + " " + k + " completed")
        same(state["prior_reached"], sum(z[-1] - z[0] + 1 >= n for z in r[:-1]), m + " " + k + " reached")
        same(state["rank"], 1 + sum(z[-1] - z[0] + 1 > n for z in r[:-1]), m + " " + k + " rank")
        signal = row if row["past_signal"] == k else state
        for which, start in [(signal, "0000"), (signal["since_2000"], "2000")]:
            past = [z for z in r[:-1] if frame.date.iloc[z[0]] >= start]
            at = [z for z in past if z[-1] - z[0] + 1 >= n]
            show = at or sorted(past, key=lambda z: (z[0] - z[-1], -z[0]))[:5]
            same(len(which["past"]), len(show), m + " " + k + " " + start + " n")
            for z, case in zip(show, which["past"]):
                same(case["start"], frame.date.iloc[z[0]], m + " " + k + " prior start")
                same(case["end"], frame.date.iloc[z[-1]], m + " " + k + " prior end")
                same(case["confirmed_on"], frame.date.iloc[z[-1] + 3], m + " " + k + " prior exit")
                threshold = z[z >= z[0] + n - 1]
                same(
                    case["entry"],
                    frame.date.iloc[threshold[0]] if len(threshold) else None,
                    m + " " + k + " prior hit",
                )
                counts["history"] += 1
    return True


if __name__ == "__main__":
    doc = json.loads((ROOT / "today.json").read_text())
    cards = {r["market"]: r for r in doc["markets"]}
    meta = list(csv.DictReader((ROOT / "data_sources.csv").open()))
    counts = Counter()
    for m in meta:
        if m["status"] in ("use", "range_only") and m["end"] == doc["as_of"]:
            check(m, cards, counts)
    print("Verified", dict(counts))
