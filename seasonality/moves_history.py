"""Movers history. All close arrays and complete paths are private to this process."""
from __future__ import annotations

import math
from dataclasses import dataclass
from functools import lru_cache

import numpy as np

from . import core, moves

LOOKBACKS = (1, 2, 5, 10, 20, None)
NEXT = (1, 2, 5)
MIN_RANK = 120


@dataclass
class Windows:
    """Positions in the tape after removing switches. Invalid readings are NaN, never zero."""
    start: np.ndarray
    move: np.ndarray
    sigma: np.ndarray


@lru_cache(maxsize=262144)
def _sessions(calendar, a, b):
    return moves.sessions_between(calendar, a, b)


def _usual(step, need):
    """At close i include the change ending at i. The tested window has yet to begin."""
    def rolling(values):
        sums = np.cumsum(values)
        sums[need:] -= sums[:-need].copy()
        return sums

    count = rolling(np.isfinite(step))
    live = rolling(step > 1e-9)
    # A local sum avoids losing small changes to a large accumulated prefix (e.g. after a peg).
    samples = np.lib.stride_tricks.sliding_window_view(np.pad(np.nan_to_num(step), (need - 1, 0)), need)
    total = samples.sum(axis=1)
    ok = (count >= moves.MIN_BASE[need]) & (2 * live > count) & (total > 0)
    return np.divide(total, count, out=np.full(len(step), np.nan), where=ok)


def _adjust(series, unit, calendar, rolls, excluded):
    """Remove the return *ending* on a verified switch and remove its session from the clock.

    Scale older closes onto the new basis, leaving the next genuine return intact. Never
    bridge a missing or invalid roll quote. Retain positions of doubtful closes so they
    cannot be replaced by an earlier quote or silently shorten a window.
    """
    d, c = series.d, series.c
    if not len(d) or np.any(d[1:] <= d[:-1]):
        raise ValueError("Need ordered, unique closes")
    days = d.astype(object)
    gaps = np.fromiter((_sessions(calendar, a, b) for a, b in zip(days, days[1:])), int)
    good = ~np.isin(d, np.array(list(excluded), dtype="datetime64[D]"))
    if unit == "%":
        good &= c > 0
    clock = np.r_[0, gaps]
    barrier = np.zeros(len(d), dtype=int)
    if rolls:
        c = c.copy()
        keep = np.ones(len(d), dtype=bool)
        for day in sorted(rolls):
            i = int(d.searchsorted(np.datetime64(day)))
            if not 0 < i < len(d):
                continue
            # A switch that fell in a hole still separates two contracts.
            if d[i] != np.datetime64(day) or not (good[i - 1] and good[i]):
                barrier[i] = 1
            elif unit == "%":
                c[:i] *= c[i] / c[i - 1]
            else:
                c[:i] += c[i] - c[i - 1]
            if d[i] == np.datetime64(day):
                keep[i] = False
                clock[i] = max(0, clock[i] - 1)
        d, c, good = d[keep], c[keep], good[keep]
        clock, barrier = np.cumsum(clock)[keep], np.cumsum(barrier)[keep]
    else:
        clock = np.cumsum(clock)
    return d, c, good, clock, barrier


def measure_all(series: core.Series, calendar="", loose=False, *, unit=None, rolls=(), excluded=()):
    """Vector equivalent of moves.measure on every prefix, plus exact forward sessions.

    The winning row sets the move unit. One nonpositive old oil close must not turn
    a whole percentage history into points. Signed rates and points remain valid.
    """
    unit = unit or series.label
    d, c, good, clock, barrier = _adjust(series, unit, calendar, rolls, excluded)
    end = np.arange(len(d))
    sessions = np.r_[0, np.maximum(1, np.diff(clock))]
    trade_clock = np.cumsum(sessions)
    factor = 100.0 if unit == "bp" and series.meta.get("unit") == "%" else 1.0

    def change(a, b, valid):
        ok = valid & good[a] & good[b] & (barrier[a] == barrier[b])
        with np.errstate(divide="ignore", invalid="ignore", over="ignore"):
            v = (c[b] / c[a] - 1) * 100 if unit == "%" else (c[b] - c[a]) * factor
        return np.where(ok & np.isfinite(v), v, np.nan)

    step = np.abs(change(np.maximum(0, end - 1), end, end > 0))
    if loose:
        step /= np.sqrt(np.maximum(1, sessions))
    usual = {n: _usual(step, n) for n in moves.MIN_BASE}
    result = {}
    for h in moves.HORIZONS:
        if loose:
            # Last print at or before the requested start, with the same grace as windows().
            start = np.searchsorted(trade_clock, trade_clock - h, side="right") - 1
            i = np.maximum(start, 0)
            length = trade_clock - trade_clock[i]
            valid = (start >= 0) & (length <= h + (2 if h >= 5 else 0))
        else:
            i = np.maximum(end - h, 0)
            length = h
            valid = (end >= h) & (clock - clock[i] <= h + int(h >= 5))
        move = change(i, end, valid)
        scale = moves.TO_SD * usual[moves.BASE[h]][i] * np.sqrt(length)
        result[h] = Windows(i, move, move / scale)
    forward = {}
    for h in NEXT:
        j = np.minimum(np.searchsorted(trade_clock, trade_clock + h), len(d) - 1)
        forward[h] = change(end, j, trade_clock[j] - trade_clock == h)
    return d, result, forward


def bands(sigma):
    """Indices 0..11, from <= -5 to >= +5. -1 means no usual day."""
    z = np.asarray(sigma)
    size = np.minimum(np.abs(np.nan_to_num(z)), 5).astype(int)
    return np.where(np.isfinite(z), np.where(z < 0, 5 - size, 6 + size), -1)


def percentile(past, today):
    """Size in the row's own unit, not its sigma. Ignore floating noise on repeated decimal ticks."""
    sample = np.abs(np.asarray(past))
    sample = sample[np.isfinite(sample)]
    if today is None or not math.isfinite(today) or len(sample) < MIN_RANK:
        return None
    delta = sample - abs(today)
    equal = np.abs(delta) <= 1e-12
    return float(100 * (np.count_nonzero((delta < 0) & ~equal) + np.count_nonzero(equal) / 2) / len(sample))


def separate(start, ends):
    """Earliest eligible end wins. Sharing a boundary close is allowed."""
    last, times = -1, 0
    for i, j in zip(start[ends].tolist(), ends.tolist()):
        if i >= last:
            times += 1
            last = j
    return times
