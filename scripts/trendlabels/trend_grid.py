"""Trend grid fields (owner's layout, 18 Dec 2026): one sortable row per market on the Trend tab.

Everything comes from the same per-bar TL1 states the labels use (tl.compute), so the grid can never disagree
with the 20/100 and 5/35 arrows. Public output is unit-free (ATR multiples, percentiles, counts) plus a percent
or basis-point move; no level, average or extreme is published.

- mom: the owner's two plain tests on the last close, combined into one ladder.
    +2 above MA5 and above the prior 5-day high, +1 above MA5 inside the range,
    -1 below MA5 inside the range, -2 below MA5 and below the prior 5-day low, 0 exactly on MA5.
  MA5 includes the last close, so a close beyond the prior 5-day high is always above MA5 (no mixed case).
  This is the raw test. TL1's mom_state keeps its ATR band and stickiness, so the two can differ.
- gaps: (MA20 - MA100) / ATR20 and (MA5 - MA35) / ATR20 now, and the percentile of the absolute gap among every
  earlier bar of the same market (a stretch rank: p100 = the widest gap on record, either direction).
- flips: the level that flips each trend if the market trades there and holds it, ATR20 at today's value.
    A one-close flip of a slow cross needs tens of ATR (the new close weighs 1/20 against 1/100), so the desk
    reads the held level instead, over the fast average's length:
    5/35, held 5 sessions with the TL1 band b:  X - (S30 + 5X)/35 = -s*b*ATR  ->  X = (S30 - 35*s*b*ATR)/30
    20/100, held 20 sessions:                   X = (S80 + 20X)/100           ->  X = S80/80
  (S30, S80 = the sums of the latest 30 and 80 closes.) A trend can only flip against its current sign. When the
  level is already on the far side (holding today's close flips it), the move is reported as 0 with now=True.
"""
from __future__ import annotations

from math import fsum, isfinite

PCT_WINDOW = 1260  # about 5 years of bars, as the extension ranks use


def _rank_abs(values, x):
    vals = [abs(v) for v in values if v is not None and isfinite(v)]
    if not vals or x is None or not isfinite(x):
        return None, len(vals)
    ax = abs(x)
    below = sum(v < ax for v in vals)
    ties = sum(v == ax for v in vals)
    return round(100 * (below + 0.5 * ties) / len(vals), 1), len(vals)


def _gap(h, a, b):
    ma, mb, atr = h.get(f"ma{a}"), h.get(f"ma{b}"), h.get("atr")
    if ma is None or mb is None or not atr:
        return None
    return (ma - mb) / atr


def _round(x, dp):
    return None if x is None or not isfinite(x) else round(x, dp)


def _move(delta, atr, level, bp_scale):
    """Signed move in ATR20 and in percent (or bp for yields and spreads)."""
    out = dict(atr=_round(delta / atr, 2) if atr else None)
    if bp_scale:
        out["bp"] = _round(delta * bp_scale, 1)
    elif level and level > 0:
        out["pct"] = _round(100 * delta / level, 2)
    else:
        out["pct"] = None
    return out


def mom_ladder(h):
    c, ma5, hi5, lo5 = h.get("level"), h.get("ma5"), h.get("hi5"), h.get("lo5")
    if c is None or ma5 is None:
        return None
    if hi5 is not None and c > hi5:
        return 2
    if lo5 is not None and c < lo5:
        return -2
    return 1 if c > ma5 else -1 if c < ma5 else 0


def grid_fields(hist, closes, *, band, bp_scale=None):
    """hist: tl.compute rows (oldest first); closes: the same bars' closes, oldest first."""
    if not hist:
        return None
    last = hist[-1]
    atr, c = last.get("atr"), last.get("level")
    out = dict(mom=mom_ladder(last), gaps={}, flips={})
    window = hist[-PCT_WINDOW - 1:-1]
    for a, b in ((20, 100), (5, 35)):
        now = _gap(last, a, b)
        pct, n = _rank_abs([_gap(h, a, b) for h in window], now)
        out["gaps"][f"{a}_{b}"] = dict(atr=_round(now, 2), pct=pct, n=n)
    if not atr or c is None:
        return out
    x = [float(v) for v in closes]
    if len(x) >= 100 and last.get("primary"):
        p = last["primary"]
        delta = fsum(x[-80:]) / 80 - c
        now = delta * -p < 0
        out["flips"]["20_100"] = dict(to=-p, now=now, hold=20, **_move(0.0 if now else delta, atr, c, bp_scale))
    if len(x) >= 35 and last.get("short"):
        s = last["short"]
        delta = (fsum(x[-30:]) - 35 * s * band * atr) / 30 - c
        now = delta * -s < 0
        out["flips"]["5_35"] = dict(to=-s, now=now, hold=5, **_move(0.0 if now else delta, atr, c, bp_scale))
    return out
