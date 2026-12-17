"""Strictly backward-looking policy, risk and surprise scales used in both products."""
from __future__ import annotations

from bisect import bisect_left
from collections import defaultdict
from dataclasses import dataclass
from datetime import UTC, datetime
from math import isfinite
from statistics import median, stdev

import numpy as np
from numpy.lib.stride_tricks import sliding_window_view

from c03io import iso, require, when
from design import COUNTRY

DAY = 86400
CYCLE = {1: "hiking", 0: "hold", -1: "cutting", 9: ""}
VOL = {1: "vix_high", 0: "vix_low", 9: ""}
BASIS = datetime(1970, 1, 1, tzinfo=UTC)


def sec(s):
    return int(when(s).timestamp())


def utc(s):
    return iso(datetime.fromtimestamp(int(s), tz=UTC))


def minus_years(t, n=3):
    try:
        return t.replace(year=t.year - n)
    except ValueError:  # Feb 29
        return t.replace(year=t.year - n, day=28)


def scale_asof(t, history):
    """The current observation is always excluded, even in a preloaded list."""
    start = minus_years(t)
    first = bisect_left(history, (start,))
    last = bisect_left(history, (t,))
    sample = [x for _, x in history[first:last]]
    return len(sample), stdev(sample) if len(sample) >= 8 else None


def tallies(values):
    return float(median(values[-252:])) if len(values) >= 252 else None


@dataclass
class Series:
    clock: np.ndarray
    x: np.ndarray

    @classmethod
    def make(cls, pairs):
        pairs = sorted(pairs)
        times = np.array([p[0] for p in pairs], dtype=np.int64)
        x = np.array([p[1] for p in pairs], dtype=np.float64)
        require(np.all(np.isfinite(x)) and np.all(np.diff(times) > 0), "Invalid observation or duplicate clock")
        return cls(times, x)

    def before(self, t):
        return np.searchsorted(self.clock, t, side="left") - 1

    def clip(self, end):
        idx = self.clock.searchsorted(end, side="left")
        return Series(self.clock[:idx], self.x[:idx])


EMPTY = Series.make([])


def tape(rows, end=None):
    """At development time provide no future observations to feature or window code."""
    pairs = defaultdict(list)
    for row in rows:
        ts = sec(row["obs_utc"])
        if end is not None and ts >= end:
            continue
        asset = row["asset"]
        field = "cycle_value" if asset.endswith("_POLICY") else "linked_value"
        x = float(row.get(field) or row["value"])
        require(isfinite(x) and (x > 0 or asset.endswith(("_2Y", "_10Y", "_POLICY"))),
                f"Invalid daily mark on {asset}")
        pairs[asset].append((ts, x))
    return {k: Series.make(v) for k, v in pairs.items()}


class States:
    def __init__(self, book):
        self.policy = {cc: book.get(cc + "_POLICY", EMPTY) for cc in COUNTRY}
        self.vix = book.get("VIX", EMPTY)
        self.vix_med = np.full(len(self.vix.x), np.nan)
        if len(self.vix.x) >= 252:
            self.vix_med[251:] = np.median(sliding_window_view(self.vix.x, 252), axis=1)

    def policy_state(self, cc, t):
        """Exclude every policy observation on the UTC announcement day."""
        rates = self.policy[cc]
        at = np.asarray(t, dtype=np.int64) // DAY * DAY
        past = at - 183 * DAY
        if not len(rates.clock):
            return np.full_like(at, 9)
        i, j = rates.before(at), rates.before(past)
        ok = ((j >= 0) & (at - rates.clock[i] <= 14 * DAY) &
              (past - rates.clock[j] <= 14 * DAY))
        if cc == "JP":
            # WS_CBPOL D:JP has no target from Apr 4 2013 to Sep 20 2016.
            # A missing target is neither a stale fix nor a zero rate.
            lo, hi = sec("2013-04-04T00:00:00Z"), sec("2016-09-21T00:00:00Z")
            ok &= ~(((at > lo) & (at <= hi)) | ((past > lo) & (past <= hi)))
        net = (rates.x[i] - rates.x[j]) * 100
        return np.where(ok, (net >= 1 - 1e-8).astype(int) - (net <= -1 + 1e-8).astype(int), 9)

    def risk_state(self, t):
        at = np.asarray(t, dtype=np.int64)
        if not len(self.vix.clock):
            return np.full_like(at, 9)
        i = self.vix.before(at)
        ok = (i >= 251) & (at - self.vix.clock[i] <= 7 * DAY)
        return np.where(ok, (self.vix.x[i] > self.vix_med[i]).astype(int), 9)

    def snapshot(self, cc, ts):
        at = ts // DAY * DAY
        past = at - 183 * DAY
        series = self.policy[cc]
        i, j = series.before(at), series.before(past)
        h = self.vix.before(ts)
        cycle = CYCLE[int(self.policy_state(cc, ts))]
        risk = VOL[int(self.risk_state(ts))]
        return dict(
            policy=cycle, policy_as_of=utc(series.clock[i]) if i >= 0 else None,
            policy_base_as_of=utc(series.clock[j]) if j >= 0 else None,
            policy_change_bp=round((series.x[i]-series.x[j])*100, 6) if cycle else None,
            vix_regime=risk, vix_as_of=utc(self.vix.clock[h]) if h >= 0 else None,
            vix=float(self.vix.x[h]) if h >= 0 else None,
            vix_median_252=float(self.vix_med[h]) if h >= 251 else None,
        )
