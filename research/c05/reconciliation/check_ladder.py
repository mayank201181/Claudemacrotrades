"""Simultaneous shocks, independent of algebraic root solving.

Apply one candidate next close strictly between each two quoted rungs and
beyond the outermost. Check the whole set of models reversed at that point.
"""
import argparse
import json
import math
from collections import Counter
from pathlib import Path
from statistics import fmean

import numpy as np
import pandas as pd

from scripts.trendlabels.flip_distances import flip_distances
from check_summary import panel

SEED = 20261215
CURVES = {"US2Y10Y", "US5Y30Y", "US2Y30Y"}


def verify(name, x, yield_rate, signed, counts):
    if len(x) < 21:
        return
    doc = flip_distances(x, yield_rate=yield_rate, signed=signed)
    c, h, l = (x[k].to_numpy() for k in ("close", "high", "low"))
    valid = np.isfinite(h) & np.isfinite(l) & (h >= c) & (l <= c)
    price = c[-1]
    atr = fmean(max(c[i-1], h[i] if valid[i] else c[i])-min(c[i-1], l[i] if valid[i] else c[i])
                for i in range(-20, 0))
    state = {r["model"]: r["sign"] for r in doc["states"]}
    rolls = {r["model"] for r in doc["roll_through"]}
    counts["frames"] += 1
    if doc["tsmom_12_1"]:
        lag = doc["tsmom_12_1"]
        assert lag["sign"] == np.sign(c[-22]-c[-253])
        assert lag["next_sign"] == np.sign(c[-21]-c[-252])
        # Vary the next close, then append the 21 excluded observations.
        if lag["atr"] is not None and atr > 0:
            candidate = price + lag["atr"]*atr
            for side in (-1, 1):
                eps = 1e-6*max(abs(candidate-price), abs(price), atr)
                tape = np.concatenate([c, [candidate+side*eps], np.repeat(price, 21)])
                assert np.sign(tape[-22]-tape[-253]) == side
                counts["deferred"] += 1
    ordinary = not (yield_rate or signed) and price > 0

    def new_state(q):
        results = {}
        for k, old in state.items():
            if k == "ma5_35":
                total5 = math.fsum(c[-4:])+q
                total35 = math.fsum(c[-34:])+q
                results[k] = np.sign(total5*7-total35)
            elif k.startswith("ma"):
                n = int(k[2:])
                results[k] = np.sign((n-1)*q-math.fsum(c[-n+1:]))
            else:
                n = int(k.removeprefix("donchian"))
                upper, lower = (h, l) if valid[-n:].all() else (c, c)
                results[k] = 1 if q > max(upper[-n:]) else -1 if q < min(lower[-n:]) else old
        return results

    def units(r):
        if r["pct"] is not None:
            value = price*r["pct"]/100
            if r["atr"] is not None:
                assert math.isclose(value, atr*r["atr"], rel_tol=2e-8, abs_tol=1e-9)
            return value
        return r["atr"]*atr

    for key, sign in (("up", 1), ("down", -1)):
        expected = set()
        for j, rung in enumerate(doc[key]):
            expected.update(rung["models"])
            root = units(rung)
            assert sign*root >= 0
            if j+1 == len(doc[key]):
                increment = 1e-6*max(abs(root), atr, abs(price))
            else:
                increment = abs(units(doc[key][j+1])-root)/2
                if increment < 1e-8*max(abs(price), atr):
                    counts["near_coincident_skipped"] += 1
                    continue
            q = price + root + sign*increment
            if ordinary and q <= 0:
                q = (price+root)/2
            new = new_state(q)
            changed = {k for k, old in state.items() if old and old*new[k] == -1 and k not in rolls}
            assert changed == expected, (name, str(x.index[-1]), key, j, changed, expected)
            assert len(changed) == rung["cumulative"]
            counts["shocked_rungs"] += 1
            counts["model_comparisons"] += len(state)


def run(cache, data, demo, out):
    p, _ = panel(cache, data, demo)
    counts = Counter()
    for name, x in p.frames.items():
        is_rate = p.classes[name] == "rates"
        signed = name in CURVES
        for offset in range(min(len(x), 60)):
            verify(name, x.iloc[:len(x)-offset], is_rate and not signed, signed, counts)
    assert counts["frames"] >= 30*60
    rng = np.random.default_rng(SEED)
    synthetic = Counter()
    for i in range(600):
        signed, spread = bool(i % 2), bool(i % 3)
        n = rng.integers(55, 600)
        c = np.cumsum(rng.integers(-8, 8, size=n).astype(float))/100
        if not signed:
            c = np.exp(c)
        width = 0 if i % 7 == 0 else abs(rng.standard_normal())/100
        f = pd.DataFrame(dict(close=c, high=c+width, low=c-width))
        f.iloc[rng.choice(n, replace=False, size=10), 1:] = np.nan
        verify(str(i), f, signed and not spread, signed and spread, synthetic)
    result = dict(as_of=p.as_of, actual=counts, synthetic=synthetic, seed=SEED)
    out.write_text(json.dumps(result, indent=2, sort_keys=True)+"\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for key in ("cache", "data", "demo", "out"):
        parser.add_argument("--"+key, required=True, type=Path)
    run(**vars(parser.parse_args()))
