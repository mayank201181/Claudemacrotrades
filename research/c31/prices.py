"""Dated price transforms and the strict entry clock. No raw candles in reports."""
from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import numpy as np
import pandas as pd

from .markets.instruments import CORE, FULL, FUTURES, MANAGED, category
from .verify_inputs import HERE

LOCAL_RATES = ("KR10", "TW10", "IN10", "HK10", "PH10", "VN10", "FR10")
ORIGIN = np.datetime64("2000-01-01", "D")
BOUNDARY = int((np.datetime64("2019-01-01") - ORIGIN).astype(int))
END = int((np.datetime64("2026-12-31") - ORIGIN).astype(int))
GRID = np.arange(END+1)
LABEL = np.datetime_as_string(ORIGIN + GRID.astype("timedelta64[D]"), unit="D")
YEAR = (ORIGIN + GRID.astype("timedelta64[D]")).astype("datetime64[Y]").astype(int) + 1970
HORIZONS = (1, 5, 10, 20)


def days(values):
    x = np.asarray(values, dtype="datetime64[D]")
    return np.where(np.isnat(x), -9999, (x - ORIGIN).astype(int))


def date_label(day):
    if day < 0:
        return ""
    return LABEL[int(day)] if day <= END else str(ORIGIN+np.timedelta64(int(day), "D"))


def asset_class(name):
    if name in LOCAL_RATES:
        return "yield"
    return category(name)


def floor(name):
    c = asset_class(name)
    if c == "yield":
        return .25
    if c == "FX" and name not in MANAGED:
        return .01
    return .05


def normal(move, group, lower):
    """Today's information is excluded even at an exact source boundary."""
    x = pd.Series(move).abs().rolling(21, min_periods=21).mean().shift(1).to_numpy() * 1.2533
    # Every reset has a missing day-to-day change. Do not count a pre-reset day.
    x[group != np.roll(group, 21)] = np.nan
    return np.maximum(lower, x)


@dataclass
class Forward:
    """Each index is a signal gate date. obs[gate] is return after a later market anchor."""
    obs: np.ndarray
    entry: np.ndarray
    exit: np.ndarray
    fresh: np.ndarray
    scale: np.ndarray
    published: np.ndarray | None = None


@dataclass
class Backward:
    value: np.ndarray
    score: np.ndarray
    day_z: np.ndarray
    previous: np.ndarray
    end: np.ndarray
    strict: np.ndarray


class Tape:
    def __init__(self, name, quotes, cost, *, reference=False):
        self.name = name
        self.kind = asset_class(name)
        self.unit = "bp" if self.kind == "yield" else "%"
        self.cost = float(cost)
        isfx = self.kind == "FX"
        q = quotes.copy()
        if isfx and not reference:
            # An opening at London midnight is never an NY17 mark. Intraday
            # final quotes are observations as of the cut, age is tracked.
            q = q[q.clock.str.startswith("NY")]
        if q.index.has_duplicates or not q.index.is_monotonic_increasing or q.empty:
            raise ValueError(f"empty, duplicate or unordered price history {name}")
        self.d = days(q.index)
        self.available = self.d.copy()
        if "available" in q:
            self.available = np.maximum(self.d, days(pd.to_datetime(q.available)))
        self.available = np.maximum.accumulate(self.available)
        self.c = q.close.to_numpy(dtype=float)
        if np.any(~np.isfinite(self.c)):
            raise ValueError(f"invalid quote for {name}")
        self.ref = q.front.to_numpy(float) if "front" in q else self.c
        self.group = (q.source.ne(q.source.shift()) | q.index.to_series().diff().dt.days.gt(7)).cumsum().to_numpy()
        self.strict = np.ones(len(q), dtype=bool)
        if isfx:
            self.strict = ((q.clock == "NY17") & (q.stale == 0)).to_numpy() if not reference else np.zeros(len(q),bool)
        self.stale = q.stale.to_numpy(bool) if "stale" in q else np.zeros(len(q),bool)
        if self.kind == "yield" or name in FUTURES:
            self.value = self.c
        else:
            if np.any(self.c <= 0):
                raise ValueError(f"nonpositive {name} cannot be logged")
            self.value = (-100 if isfx and name.startswith("USD") else 100)*np.log(self.c)
        idx = np.arange(len(q))
        self.change = self.diff(idx-1, idx)
        self.vol = normal(self.change, self.group, floor(name))
        self.z = self.change / self.vol
        self.bad = np.r_[0, np.cumsum(~self.strict)]
        self.last = str(q.index[-1].date())
        self.first = str(q.index[0].date())

    def diff(self, i, j):
        valid = (i >= 0) & (j > i) & (j < len(self.d)) & (i < len(self.d))
        a, b = np.clip(i, 0, len(self.d)-1), np.clip(j, 0, len(self.d)-1)
        val = self.value[b]-self.value[a]
        if self.name in FUTURES:
            val = 100 * val / np.maximum(np.abs(self.ref[a]), 1)
        return np.where(valid & (self.group[a] == self.group[b]), val, np.nan)

    def backward(self, dates, start, earlier, freq):
        """Pre-window and flow-window changes. No as-of carry for a missing daily close."""
        k, j, i = (self.d.searchsorted(x, side="right")-1 for x in (dates, start, earlier))
        tolerance = {"daily": 0, "weekly": 5, "monthly": 7, "joint": 3}[freq]
        ki, ji, ii = [np.maximum(x, 0) for x in (k, j, i)]
        ok = (dates-self.d[ki] <= tolerance) & (start-self.d[ji] <= max(3, tolerance)) & (j >= 0)
        cur = np.where(ok, self.diff(j, k), np.nan)
        prev = np.where(ok & (earlier-self.d[ii] <= max(3, tolerance)), self.diff(i, j), np.nan)
        # Use the 21 moves preceding the first session *inside* the window.
        scale = self.vol[np.minimum(ji+1, len(self.d)-1)] * np.sqrt(np.maximum(1, k-j))
        return Backward(cur, cur/scale, np.where(ok, self.z[ki], np.nan), prev,
                        np.where(np.isfinite(cur), self.d[ki], -1),
                        np.isfinite(cur) & (self.bad[ki+1] == self.bad[ji]))

    @lru_cache(maxsize=512)
    def future(self, h, through=END):
        """First complete local close strictly AFTER the NY gate, then h market sessions."""
        grid = GRID if through == END else np.arange(through+1)
        i = self.d.searchsorted(grid, side="right")
        j = i + h
        a, b = (np.minimum(x, len(self.d)-1) for x in (i, j))
        valid = ((j < len(self.d)) & (self.d[a] - grid <= 7)
                 & (self.d[b] - self.d[a] <= int(np.ceil(1.7*h))+5))
        x = np.where(valid, self.diff(i, j), np.nan)
        strict = np.isfinite(x) & (self.bad[b+1] == self.bad[a])
        return Forward(x, np.where(valid, self.d[a], -1), np.where(valid, self.d[b], -1),
                    strict, self.vol[a]*np.sqrt(h), self.available[b])


def load_panel(work, asof, *, core=False, optional=False):
    fees = pd.read_csv(HERE/"markets"/"costs.csv").set_index("market")
    if fees.index.has_duplicates:
        raise ValueError("duplicate cost")
    out = {}
    for k in [*(CORE if core else FULL), *LOCAL_RATES]:
        fn = Path(work) / "panel" / (k + ".csv")
        if not fn.exists() and optional:
            continue
        q = pd.read_csv(fn, index_col="date", parse_dates=["date"], float_precision="round_trip")
        q = q.loc[q.index <= asof]
        if "available" in q:
            available = pd.to_datetime(q.available)
            q = q[available.isna() | (available <= asof)]
        if q.empty and optional:
            continue
        out[k] = Tape(k, q, fees.loc[k, "cost"])
    return out
