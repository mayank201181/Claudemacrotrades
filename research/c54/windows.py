"""FX returns and controls on the global NY session grid. All marks are log bp."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from .design import COST, DAYS, FIRST, FLOOR, HORIZONS, PEERS, TARGETS, N
from .notices import blocked


def lagged(x, k):
    """At d return x[d-k]. No circular endpoints for any measured quantity."""
    x = np.asarray(x)
    y = np.full(x.shape, np.nan)
    if k > 0:
        y[k:] = x[:-k]
    elif k < 0:
        y[:k] = x[-k:]
    else:
        y[:] = x
    return y


def normal(px):
    x = pd.Series(px).diff().abs()
    raw = 1.2533 * x.rolling(21, min_periods=21).mean().shift(1)
    return raw.clip(lower=FLOOR).to_numpy(), raw.lt(FLOOR).to_numpy()


def return_window(px, h):
    px = np.asarray(px)
    return px - lagged(px, 1) if h == 0 else lagged(px, -h) - px


def vol(px):
    daily = pd.Series(px).diff()
    # Sample dispersion in annualised percentage points. The news return is neither leg.
    v = daily.rolling(20, min_periods=20).std(ddof=1) * np.sqrt(252) / 100
    return v.shift(1).to_numpy(), v.shift(-20).to_numpy()


def band(high, low, scale):
    known = np.isfinite(high + low + scale)
    return np.select(
        [~known, (high <= scale) & (high <= low), low <= scale], [9, 1, -1], default=0
    ).astype("int8")


def label_trend(x, side):
    if not np.isfinite(x):
        return "unknown"
    return "with" if x * side > 0 else "against" if x * side < 0 else "flat"


def outcome(gross, den, trend, side):
    if not np.isfinite(gross + den + trend) or trend == 0:
        return ""
    if abs(gross) < den:
        return "pause"
    return "carry" if gross * side * trend > 0 else "turn"


def controls(trend, banned, start=FIRST):
    """Nearest past same-trend days, excluding ±20 around any rule and the right edge."""
    a = np.full((len(trend), 10), -1, dtype=int)
    index = np.arange(len(trend))
    for k in (-1, 0, 1):
        side = np.sign(trend) == k
        pool = index[side & ~banned & (index >= start)]
        if not len(pool):
            continue
        pick = index[side & (index >= start)]
        latest = pick - 64
        for j in range(a.shape[1]):
            i = np.searchsorted(pool, latest, side="right") - 1
            candidate = pool[i]
            ok = (i >= 0) & (candidate >= pick - 756)
            a[pick[ok], j] = candidate[ok]
            latest = np.where(ok, candidate - 21, -1)
    return a


def peer_roster(markets, lag):
    """One fixed equal-weight roster per anchor. Never shrink it after the move."""
    seen = markets.diff().notna().rolling(21).sum().shift(lag)
    return (markets.shift(lag).notna() & seen.ge(20)).to_numpy()


def weighted(values, roster):
    """Return NaN for missing required legs, irrespective of how many others survive."""
    n = roster.sum(axis=1)
    with np.errstate(invalid="ignore", divide="ignore"):
        return np.where(n >= 2, np.where(roster, values, 0.0).sum(axis=1) / n, np.nan)


def relative_scale(px, other, roster):
    daily = pd.Series(px).diff().to_numpy()
    peer_d = other.diff().to_numpy()
    raw = (
        sum(
            np.abs(lagged(daily, j) - weighted(lagged(peer_d, j), roster))
            for j in range(1, 22)
        )
        * 1.2533
        / 21
    )
    return np.maximum(raw, FLOOR), raw < FLOOR


def codes(labels):
    return (labels == "quorum").to_numpy()


@dataclass
class Measure:
    change: np.ndarray
    cost: np.ndarray
    scale: np.ndarray
    floor: np.ndarray
    synthetic: np.ndarray
    pre: np.ndarray | None = None
    post: np.ndarray | None = None

    def paired(self, d, side, choices):
        dates = choices[d]
        dates = dates[dates >= 0]
        dates = dates[np.isfinite(self.change[dates] + self.cost[dates])]
        if len(dates):
            gross = side * self.change[dates]
            return (
                dates,
                gross.mean(),
                self.cost[dates].mean(),
                (gross - self.cost[dates]).mean(),
            )
        return dates, np.nan, np.nan, np.nan


class Paths:
    """A fixed price clock, target and information guard. Rows correspond to DAYS."""

    def __init__(self, tape, rules, book, c, lag):
        self.book, self.c, self.lag = book, c, lag
        self.source = "ny17" if book == "ny17" else ("fed" if c == "TWD" else "ecb")
        data = tape[self.source].reindex(DAYS)
        self.px = data[c].to_numpy()
        self.level = lagged(self.px, lag)
        self.t60 = self.level - lagged(self.px, lag + 60)
        self.scale, self.floor = normal(self.px)
        self.norm_state = lagged(self.scale, lag - 1)
        year = pd.Series(self.px).rolling(252, min_periods=220)
        self.high = lagged(year.max(), lag) - self.level
        self.low = self.level - lagged(year.min(), lag)
        self.place = band(self.high, self.low, self.norm_state)
        dollar = tape["ny17"].DXY.to_numpy()
        self.dollar = lagged(dollar, lag) - lagged(dollar, lag + 20)
        self.choices = controls(self.t60, blocked(rules, c))
        # Never count onshore and offshore RMB as two peers or hedge one with the other.
        universe = (
            PEERS if book == "ny17" else ["CNY" if x == "CNH" else x for x in PEERS]
        )
        self.peers = [
            v
            for v in universe
            if v != c and v in data and not (v == "CNH" and c == "CNY")
        ]
        other = data[self.peers]
        self.other = other.to_numpy()
        self.roster = peer_roster(other, lag)
        self.peer_n = self.roster.sum(axis=1)
        self.single_cost = np.full(N, COST[c])
        self.cross_cost = COST[c] + weighted(
            np.array([COST[v] for v in self.peers]), self.roster
        )
        self.rel_scale, self.rel_floor = relative_scale(self.px, other, self.roster)
        self.source_labels = (
            tape["labels"][c].to_numpy()
            if book == "ny17"
            else np.where(np.isfinite(self.px), self.source, "")
        )
        self.q = np.zeros(N, dtype=bool)
        self.qpeer = np.zeros(self.other.shape, dtype=bool)
        if book == "ny17":
            self.q = codes(tape["labels"][c])
            self.qpeer = codes(tape["labels"][self.peers])
        self.measures = {}
        for h in HORIZONS:
            self.measures["usd_" + str(h)] = self.fx(h, False)
            self.measures["basket_" + str(h)] = self.fx(h, True)
        before, after = vol(self.px)
        # 20 returns on each side omit D0, but require the full D-21 to D+20 price grid.
        seen = (
            pd.Series(self.q, dtype=float)
            .rolling(42, min_periods=1)
            .max()
            .shift(-20)
            .eq(1)
            .to_numpy()
        )
        self.measures["rv_20"] = self.volatility(before, after, seen)
        if c == "CNH" and book == "ny17":
            iv = tape["iv"].CNH.reindex(DAYS).to_numpy()
            self.measures["iv_20"] = self.volatility(
                lagged(iv, 1), lagged(iv, -20), np.zeros(N, bool)
            )

    @staticmethod
    def volatility(pre, post, seen):
        return Measure(
            pre - post,
            np.zeros(N),
            np.full(N, np.nan),
            np.zeros(N, bool),
            seen,
            pre,
            post,
        )

    def fx(self, h, relative):
        raw = return_window(self.px, h)
        start = 1 if not h else 0
        q = (lagged(self.q, start) == 1) | (lagged(self.q, -h) == 1)
        if not relative:
            return Measure(raw, self.single_cost, self.scale, self.floor, q)
        qlegs = (lagged(self.qpeer, start) == 1) | (lagged(self.qpeer, -h) == 1)
        change = raw - weighted(return_window(self.other, h), self.roster)
        return Measure(
            change,
            self.cross_cost,
            self.rel_scale,
            self.rel_floor,
            q | (qlegs & self.roster).any(axis=1),
        )

    def basket(self, d):
        return "|".join(c for c, m in zip(self.peers, self.roster[d]) if m)

    def point(self, d, h, relative=False):
        """D0 to identical elapsed age, including the zero-age boundary."""
        end = d + h
        if d >= N or end >= N or h < 0:
            return np.nan
        ret = self.px[end] - self.px[d]
        if relative:
            m = self.roster[d]
            if m.sum() < 2:
                return np.nan
            ret -= np.mean(self.other[end, m] - self.other[d, m])
        return float(ret)


def build(tape, rules):
    return {
        (book, c, lag): Paths(tape, rules, book, c, lag)
        for book in ("ny17", "reference")
        for c in TARGETS
        if book == "ny17" or c != "CNH"
        for lag in (1, 2)
    }


def assignments(events, book):
    z = events[
        (events.day >= FIRST) & (events.day < N) & events.ccy.isin(TARGETS)
    ].copy()
    z["pair"] = z.ccy
    if book == "ny17":
        extra = z[z.ccy.eq("CNH")].copy()
        extra["pair"] = "CNY"
        z = pd.concat([z, extra])
    else:
        z.loc[z.ccy.eq("CNH"), "pair"] = "CNY"
    z["pool"] = z.pair.ne("CNY") if book == "ny17" else True
    return z.sort_values(["day", "pair"]).reset_index(drop=True)
