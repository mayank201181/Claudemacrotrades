"""Asia flows history. Raw market observations live only in memory.

The historical seed uses only the daily USD amounts and publication dates
from C31. Live rows always win. All windows are indexed by their last report.
"""
from __future__ import annotations

import bisect
import csv
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path

import numpy as np

SEED = Path(__file__).with_name("history_seed")
LOOKBACKS = {"1Y": 1, "2Y": 2, "5Y": 5, "10Y": 10, "20Y": 20, "Max": None}
WINDOWS = {"daily": (1, 5, 20, 60), "weekly": (1, 4, 13)}
EDGES = (.5, 1., 2., 3.)
MIN_SIDE = 60
SOURCES = {"KRX": "KRX investor archive"}


def ordinal(day):
    return date.fromisoformat(day).toordinal()


def iso(number):
    return date.fromordinal(int(number)).isoformat()


@dataclass
class Flows:
    days: np.ndarray
    known: np.ndarray
    values: np.ndarray
    sources: list[str]


def join_rows(key, live, source, seed=SEED):
    """Join once, before the first live date. A live gap must stay a gap."""
    if not live:
        raise ValueError("No published flows")
    rows, sources = [], []
    path = seed / (key + ".csv")
    if path.exists():
        with path.open(newline="") as stream:
            previous = None
            for day, value, known, code in csv.reader(stream):
                if day == "date":
                    continue
                if day >= live[0][0]:
                    break
                if code != previous:
                    sources.append(f"{SOURCES[code]} from {day}.")
                    previous = code
                rows.append((day, float(value) if value else None, known))
    sources.append(f"{source} from {live[0][0]}.")
    rows.extend(live)
    days = np.array([ordinal(d) for d, _, _ in rows])
    known = np.array([ordinal(g) for _, _, g in rows])
    values = np.array([x for _, x, _ in rows], dtype=float)
    if np.any(np.diff(days) <= 0) or np.any(known < days) or np.any(np.isinf(values)):
        raise ValueError("Invalid dates or amounts")
    return Flows(days, np.maximum.accumulate(known), values, sources)


def _rolling(a, length):
    """Trailing sum including this slot, with shorter prefixes at the left."""
    total = np.cumsum(a)
    total[length:] -= total[:-length].copy()
    return total


def window(values, length, weekly=False):
    """USD mn and size relative to the prior year of same-length sums.

    Work in hundredths of a million so repeated dollar amounts really tie.
    The denominator's last end is i-length, never i-1 for a multi-day flow.
    Missing windows consume slots in the year but contribute no observations.
    """
    v = np.asarray(values, dtype=float)
    valid = np.isfinite(v)
    whole = _rolling(valid, length) == length
    cents = _rolling(np.where(valid, np.rint(v * 100), 0).astype(np.int64), length)
    amount = np.where(whole, cents / 100, np.nan)
    span, minimum = (52, 30) if weekly else (250, 120)
    count = _rolling(whole, span)
    total = _rolling(np.where(whole, np.abs(cents), 0), span)
    size = np.full(len(v), np.nan)
    base = total[:-length]
    n = count[:-length]
    np.divide(np.abs(cents[length:]) * n, base, out=size[length:],
              where=whole[length:] & (n >= minimum) & (base > 0))
    return amount, size


def percentile(values, amounts, start=0):
    """Absolute midrank of the last reading versus *earlier* windows on its side."""
    side = np.sign(amounts[-1])
    sample = values[start:-1]
    sample = np.abs(sample[(np.sign(amounts[start:-1]) == side) & np.isfinite(sample)])
    n = len(sample) if side in (-1, 1) else 0
    if n < MIN_SIDE or not np.isfinite(values[-1]):
        return None, n
    x = abs(values[-1])
    return 100 * (int(np.sum(sample < x)) + .5 * int(np.sum(sample == x))) / n, n


def bands(amount, size):
    """Five ascending sell bands, then five buy bands. Zero has no side."""
    b = np.searchsorted(EDGES, size, side="right") + 5 * (amount > 0)
    return np.where(np.isfinite(size) & np.isfinite(amount) & (amount != 0), b, -1)


def separate(ends, length):
    """Oldest qualifying report first. A shared session disqualifies a window."""
    last, result = -length, []
    for end in ends:
        if end - last >= length:
            result.append(end)
            last = end
    return np.asarray(result, dtype=int)


def episodes(amount, size, length):
    """Group overlapping >=2x windows on the same side. Keep the earliest peak on ties."""
    peaks = []
    for side in (-1, 1):
        last = -length
        for end in np.flatnonzero((size[:-1] >= 2) & (np.sign(amount[:-1]) == side)):
            if end - last >= length:
                peaks.append([end, 1])
            else:
                peaks[-1][1] += 1
                if size[end] > size[peaks[-1][0]]:
                    peaks[-1][0] = end
            last = end
    return sorted(peaks, reverse=True)
