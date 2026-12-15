"""Distances to next-close trend boundaries, using only completed observations.

All arithmetic in native units stays local. The public result has signed
percent/ATR20 distances, directions, counts and model names only.
"""
from __future__ import annotations

from math import fsum, isclose, isfinite

import numpy as np
import pandas as pd

from .ta_metrics import tr20

PROXY_NOTE = "Price-based model proxy only. Actual CTA holdings and flow are unobserved."
_WINDOWS = (20, 50, 100, 200)
_CHANNELS = (20, 55)


def _moves(x):
    if "close" not in x or x.index.has_duplicates or not x.index.is_monotonic_increasing:
        raise ValueError("Expected ordered, unique completed closes")
    x = x.reindex(columns=["close", "high", "low"]).astype(float)
    bad = np.flatnonzero(~np.isfinite(x.close))
    if bad.size:
        # Never back up over a missing final observation or compress an internal gap.
        x = x.iloc[bad[-1] + 1:]
    return x


def _ma_boundaries(c):
    """Yield model, current difference and equality boundary minus the latest close."""
    # Center on C[t] before summing. This keeps a constant series exactly flat.
    d = c[-max(_WINDOWS):] - c[-1]

    def total(n):
        return fsum(d[-n:])

    for n in _WINDOWS:
        if len(c) >= n:
            # X = (S[n−1]+X)/n. The oldest observation drops out.
            yield f"ma{n}", -total(n)/n, total(n-1)/(n-1)
    if len(c) >= 35:
        # (S[4]+X)/5 = (S[34]+X)/35. No TL1 hysteresis in this model.
        yield "ma5_35", total(5)/5 - total(35)/35, (5*total(34) - 35*total(4))/30


def _channel(x, n, valid):
    """Each close breaks the channel actually knowable a session earlier."""
    # Use the native range only if all N bars then had both extremes.
    # A subsequent gap (or its expiry) must never rewrite an earlier break.
    c = x.close
    basis = "high_low" if valid.iloc[-n:].all() else "close"
    upper = x.high.where(valid).rolling(n).max().fillna(c.rolling(n).max())
    lower = x.low.where(valid).rolling(n).min().fillna(c.rolling(n).min())
    hi, lo = c > upper.shift(), c < lower.shift()
    events = np.flatnonzero(hi | lo)
    state = (1 if hi.iloc[events[-1]] else -1) if events.size else 0
    return basis, state, upper.iloc[-1] - c.iloc[-1], lower.iloc[-1] - c.iloc[-1]


def _scaled(change, scale):
    if not (isfinite(scale) and scale > 0):
        return None
    value = float(change) / scale
    if not isfinite(value):
        return None
    return float(f"{value:.9g}") if value else 0.0


def _rungs(models, distance, tolerance):
    # Compare unrounded boundaries. A model can count at most once per side.
    result = []
    previous = None
    for count, (model, delta) in enumerate(sorted(models.items(), key=lambda p: abs(p[1])), start=1):
        if previous is None or not isclose(delta, previous, rel_tol=1e-14, abs_tol=tolerance):
            previous = delta
            result.append(dict(distance(delta), models=[], count=0))
        rung = result[-1]
        rung["models"].append(model)
        rung["count"] += 1
        rung["cumulative"] = count
    return result


def flip_distances(frame, *, signed=False, yield_rate=False):
    """Immediate strict reversals, nearer first on each side.

    Set signed=True on spreads and yield_rate=True on ordinary yields. Both
    may cross zero. Only a positive outright yield gets a relative percentage.
    A rise is always a rise in the quoted series. ATR20 stays fixed at today's
    TL1 arithmetic value.
    """
    x = _moves(frame)
    c = x.close.to_numpy(dtype=float)
    result = dict(proxy="price_only", up=[], down=[], nearest_up=None, nearest_down=None,
                  states=[], roll_through=[], entries=[], continuation=[], nonpositive=[],
                  tsmom_12_1=None)
    if len(c) < 20:
        return result
    last = float(c[-1])
    valid = np.isfinite(x.high) & np.isfinite(x.low) & (x.high >= x.close) & (x.low <= x.close)
    # A close-only bar contributes the absolute closing move to TL1 ATR.
    # Do not silently repair a malformed pair of reported extremes.
    missing = x.high.isna() & x.low.isna()
    atr = float(tr20(x.tail(21)).iloc[-1]) if (valid | missing).tail(20).all() else np.nan
    pct_base = np.nan if signed or last <= 0 else last/100
    # A zero closing spread can still have floating-point summation error.
    tolerance = 16 * np.finfo(float).eps * float(np.abs(c[-max(_WINDOWS):]).max())
    positive_only = not (signed or yield_rate) and last > 0

    def distance(delta):
        return dict(atr=_scaled(delta, atr), pct=_scaled(delta, pct_base))

    def sign(value):
        return 0 if abs(value) <= tolerance else (1 if value > 0 else -1)

    flips = {1: {}, -1: {}}

    def boundary(model, state, side, delta):
        if positive_only and delta <= -last:
            result["nonpositive"].append(dict(model=model, side=side, **distance(delta)))
        elif not state or state == side:
            kind = "entries" if not state else "continuation"
            result[kind].append(dict(model=model, side=side, **distance(delta)))
        else:
            flips[side][model] = delta

    for model, current, delta in _ma_boundaries(c):
        state = sign(current)
        result["states"].append(dict(model=model, sign=state))
        side = sign(delta)
        if state and state == side:
            # The oldest observation rolling out reverses the sign even if
            # the next close is unchanged. Cancellation can be out of domain.
            outside = positive_only and delta <= -last
            result["roll_through"].append({"model": model, "from": state, "to": -state,
                                            "cancel_in_domain": not outside, **distance(delta)})
            if outside:
                result["nonpositive"].append(dict(model=model, side=side, **distance(delta)))
        elif side:
            boundary(model, state, side, delta)
        elif state:
            boundary(model, state, -state, 0.0)  # strict move beyond a touch
        else:
            boundary(model, state, 1, 0.0)
            boundary(model, state, -1, 0.0)

    for n in _CHANNELS:
        if len(c) < n:
            continue
        model = f"donchian{n}"
        basis, state, upper, lower = _channel(x, n, valid)
        result["states"].append(dict(model=model, sign=state, basis=basis))
        boundary(model, state, 1, upper)
        boundary(model, state, -1, lower)

    if isfinite(atr) or isfinite(pct_base):
        for key, direction in (("up", 1), ("down", -1)):
            rungs = _rungs(flips[direction], distance, tolerance)
            result[key] = rungs
            result["nearest_" + key] = rungs[0] if rungs else None

    if len(c) >= 253:
        # C[t−21] versus C[t−252]. The next close cannot affect this rule
        # until t+22, when the other observation will be C[t−230].
        result["tsmom_12_1"] = dict(
            sign=int(np.sign(c[-22] - c[-253])), next_sign=int(np.sign(c[-21] - c[-252])),
            lag_sessions=21, applies_in=22, **distance(c[-231] - last))
    return result
