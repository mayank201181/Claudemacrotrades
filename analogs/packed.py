"""One rebased history per unrestricted market, shared by all selected windows.

Quantise endpoint *levels* independently. Rounding daily increments instead
would accumulate drift on long paths. No opening quote or absolute level is
needed to recover a percentage move or a change in basis points.
"""
from __future__ import annotations

from base64 import b64decode, b64encode

import numpy as np

from .paths import HORIZONS, RISK, _dates


CODECS = {"%": ("log", 1e-8), "bp": ("bp", 1e-6)}


def compact(book, series):
    """Replace redundant drawing strips. Keep exact original ranks and marks."""
    if book["legs"] != [series.name] or book["dates"] != _dates(series.index):
        raise ValueError("History and chart differ")
    codec, step = CODECS[book["units"][0]]
    x = series.to_numpy(dtype=float)
    if not len(x) or not np.isfinite(x).all():
        raise ValueError("Incomplete history")
    history = dict(codec=codec, step=step)
    if codec == "log":
        if np.any(x == 0) or (series.name != "WTI" and np.any(x < 0)):
            raise ValueError("Invalid price")
        if np.any(x < 0):
            history["negative"] = np.flatnonzero(x < 0).tolist()
        x = np.log(np.abs(x))
    code = np.rint((x-x[-1])/step)
    if np.max(np.abs(code)) > np.iinfo(np.int32).max:
        raise ValueError("History exceeds int32 range")
    history["data"] = b64encode(code.astype("<i4").tobytes()).decode("ascii")
    traces = {}
    for key, trace in book["traces"].items():
        strip, = trace["legs"]
        past = trace["past"]
        tail = len(b64decode(strip["data"], validate=True))//2 - past - 1
        traces[key] = dict(past=past, tail=tail, legs=[dict(sigma=strip["sigma"], moves=strip["moves"])])
    return dict(book, history=history, traces=traces)


def decode(history, symbol, unit, count):
    """Reverse the browser encoding for publication checks."""
    codec, step = CODECS[unit]
    if (not {"codec", "step", "data"} <= history.keys() <= {"codec", "step", "data", "negative"}
            or history["codec"] != codec or history["step"] != step):
        raise ValueError("Unexpected history format")
    code = np.frombuffer(b64decode(history["data"], validate=True), "<i4")
    if not len(code) or len(code) != count or code[-1] != 0:
        raise ValueError("Bad history length or reference")
    levels = code * step
    if codec == "log":
        levels = np.exp(levels)
    if "negative" in history:
        neg = history["negative"]
        if (symbol != "WTI" or codec != "log" or not isinstance(neg, list) or not neg
                or not all(type(i) is int and 0 <= i < count for i in neg)
                or neg != sorted(set(neg))):
            raise ValueError("Invalid negative observations")
        levels[neg] *= -1
    return levels


def check_trace(levels, i, strip, tail, unit):
    """Recompute the 60-close vol and each forward mark from packed data."""
    if (set(strip) != {"sigma", "moves"} or i < RISK or strip["sigma"] <= 0
            or set(strip["moves"]) != {str(h) for h in HORIZONS if h <= tail}):
        raise ValueError("Invalid packed trace")
    risk = levels[i-RISK:i+1]
    changes = np.diff(risk)
    tolerance = 2e-6
    if unit == "%":
        changes *= 100 / abs(risk[:-1])
        # Two independently rounded log levels, converted back to percent.
        tolerance *= max(1., np.max(abs(risk[1:]/risk[:-1])))
    if not abs(np.std(changes, ddof=1)-strip["sigma"]) <= tolerance:
        raise ValueError("Volatility and history disagree")
    for h, move in strip["moves"].items():
        a, b = levels[i], levels[i+int(h)]
        predicted = b-a if unit == "bp" else (b-a)*100/abs(a)
        tolerance = 2e-6 if unit == "bp" else 1e-6 + 1.1e-6*abs(b/a)
        if not abs(predicted-move) <= tolerance:
            raise ValueError("Move and history disagree")
