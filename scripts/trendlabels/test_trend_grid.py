import datetime as dt
import math
import random

from scripts.trendlabels import trendlabels as tl
from scripts.trendlabels.trend_grid import grid_fields, mom_ladder


def _bars(n=400, seed=7, drift=0.0004):
    rnd = random.Random(seed)
    c, out, d = 100.0, [], dt.date(2024, 1, 1)
    for i in range(n):
        c *= math.exp(drift + rnd.gauss(0, 0.006))
        hi, lo = c * (1 + abs(rnd.gauss(0, 0.003))), c * (1 - abs(rnd.gauss(0, 0.003)))
        out.append((d + dt.timedelta(days=i), c, hi, lo))
    return out


def _held(bars, x, days, a):
    nxt = bars + [(bars[-1][0] + dt.timedelta(days=k + 1), x, x, x) for k in range(days)]
    return tl.compute(a, nxt)[0][-1]


def test_held_flip_levels_match_a_recomputed_path():
    a = {"id": "T", "cls": "equities"}
    checked = 0
    for seed in range(8):
        bars = _bars(seed=seed, drift=0.001 * (1 if seed % 2 else -1))
        hist = tl.compute(a, bars)[0]
        closes = [b[1] for b in bars]
        g = grid_fields(hist, closes, band=tl.BAND["equities"])
        last, c = hist[-1], closes[-1]
        f = g["flips"]["20_100"]
        assert set(g["gaps"]) == {"20_100", "5_35"} and 0 <= g["gaps"]["5_35"]["pct"] <= 100
        if f["now"]:
            continue
        x = sum(closes[-80:]) / 80
        eps = c * 1e-7
        assert _held(bars, x - f["to"] * eps, 20, a)["primary"] == last["primary"]
        assert _held(bars, x + f["to"] * eps, 20, a)["primary"] == -last["primary"]
        assert (f["atr"] > 0) == (f["to"] > 0) and abs(f["pct"] - 100 * (x / c - 1)) < 0.01
        checked += 1
    assert checked >= 3


def test_mom_ladder():
    base = dict(level=10, ma5=9, hi5=11, lo5=8)
    assert mom_ladder(base) == 1
    assert mom_ladder({**base, "level": 12}) == 2
    assert mom_ladder({**base, "level": 8.5}) == -1
    assert mom_ladder({**base, "level": 7}) == -2
    assert mom_ladder({**base, "level": 9}) == 0


def test_bp_units_for_yields():
    a = {"id": "Y", "cls": "rates"}
    bars = [(d, c / 25, h / 25, l / 25) for d, c, h, l in _bars(seed=3)]
    hist = tl.compute(a, bars)[0]
    g = grid_fields(hist, [b[1] for b in bars], band=0.25, bp_scale=100)
    f = g["flips"]["5_35"]
    assert "bp" in f and "pct" not in f
