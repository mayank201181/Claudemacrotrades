"""Pre-specified C32 event definitions. No ordering by realised outcomes."""
from __future__ import annotations

from dataclasses import dataclass
from itertools import product

import numpy as np
import pandas as pd

from .instruments import Book, Grid, normal, spec, CUTOFF, SPLIT, energy_usd

TENORS = {"2s5s": ((2, 5), (-1, 1)), "2s10s": ((2, 10), (-1, 1)),
          "5s30s": ((5, 30), (-1, 1)), "2s5s10s": ((2, 5, 10), (-1, 2, -1))}
SPREADS = ("US-DE", "US-JP", "FR-DE", "IT-DE", "ES-DE")
LOCAL = {"US": "SPX", "DE": "DAX", "JP": "NKY", "UK": "FTSE", "AU": "ASX200",
         "FR": "CAC", "ES": "IBEX", "IT": "MIB"}
CORE = (5, 20)
COUNTRIES = ("US", "DE", "UK", "JP", "AU")


@dataclass
class Arm:
    name: str
    sign: int
    grid: Grid
    weights: tuple | np.ndarray
    unit: str
    mode: str = "move"
    stat: np.ndarray | None = None

    def outcomes(self, when, h):
        if self.mode == "auction_stat":
            # Auction-day measurement. Only pre-auction inputs form the trigger.
            return self.stat, np.zeros(len(when)), when, when
        return self.grid.forward(when, h, self.weights, self.mode)


def one(book, key, sign, name=None, mode="move"):
    return Arm(name or key, sign, book.grid(key), (1,), spec(key).unit, mode)


def state(d, lag=1):
    """Two ex ante match dimensions plus era, which is added in inference."""
    pre = d.shift(lag)
    vol = pre.abs().rolling(21).mean()
    long = pre.abs().rolling(126, min_periods=21).mean()
    trend = pre.rolling(20).sum()
    return np.where(trend.isna(), 4, 2 * (vol > long).astype(int) + (trend > 0).astype(int))


def spaced(pos, spacing):
    """Choose dates before joining to any forward horizon."""
    keep = []
    for i in pos:
        if not keep or i - keep[-1] > spacing:
            keep.append(i)
    return np.asarray(keep, dtype=int)


@dataclass
class Test:
    family: str
    market: str
    rule: str
    condition: str
    instruments: tuple
    obs: pd.DatetimeIndex
    date: pd.DatetimeIndex
    z: np.ndarray
    usable: np.ndarray
    firing: np.ndarray
    strata: np.ndarray
    targets: list[Arm]
    horizons: tuple = CORE
    auction: bool = False
    watch: bool = True

    @property
    def key(self):
        return f"{self.family}.{self.market}.{self.rule}"

    def select(self):
        # One observation per information date, including weekly Australian batches.
        current = (~self.date.duplicated(keep="last")) & (self.date <= CUTOFF)
        good = current & np.asarray(self.usable, bool) & np.isfinite(self.z)
        mask = good & np.asarray(self.firing, bool)
        chosen = spaced(np.flatnonzero(mask), 0 if self.auction else 20)
        return good, mask, chosen

    def latest(self):
        good, mask, chosen = self.select()
        current = np.flatnonzero(self.date <= CUTOFF)
        if not len(current):
            return None
        i = current[-1]
        return i, bool(good[i]), bool(mask[i]), bool(i in chosen)


def design(family, label, rule, detail, g, z, usable, mask, bins, targets, **opts):
    return Test(family, label, rule, detail, g.keys, g.days, g.ready, np.asarray(z, float),
                np.asarray(usable, bool), np.asarray(mask, bool), bins, targets, **opts)


def curve_set():
    for cc in COUNTRIES:
        for shape, (tenors, weights) in TENORS.items():
            yield cc + "_" + shape, tuple(cc + str(t) for t in tenors), weights, cc, len(tenors) == 2
    for label in SPREADS:
        a, b = label.split("-")
        yield label + "_10y", (a + "10", b + "10"), (1, -1), a, False


def curves(book):
    """A positive slope move steepens. Positive fly means a cheaper belly."""
    for label, legs, w, cc, slope in curve_set():
        g = book.grid(*legs)
        d = g.changes(w)
        level = pd.Series(g.level.to_numpy() @ w, index=g.days).round(7)
        vol = normal(d, .50)
        joint = g.delta.mean(axis=1, skipna=False)

        def targets(side, rate):
            return [Arm("curve", -side, g, w, "bp"), one(book, cc + "10", -rate),
                    one(book, LOCAL[cc], -rate), one(book, "USD9", rate if cc == "US" else -rate)]

        for k in (1, 5, 20):
            z = d.rolling(k).sum() / vol
            broad = joint.rolling(k).sum().round(8)
            eligible = g.history(max(22, k)) & z.notna()
            bins = state(d, k)
            for side in (1, -1):
                if slope:
                    for bias, rate in (("bear", 1), ("bull", -1)):
                        word = "steepening" if side > 0 else "flattening"
                        rule = f"{k}d_{bias}_{word}"
                        mask = (z * side >= 2) & (broad * rate > 0)
                        yield design("curve", label, rule, f"{k}-session {bias} {word}",
                                     g, z, eligible, mask, bins, targets(side, rate))
                else:
                    word = "widening" if side > 0 else "narrowing"
                    yield design("curve", label, f"{k}d_{word}", f"{k}-session {word}",
                                 g, z, eligible, z * side >= 2, bins, targets(side, side))
        for years in (1, 5, 10):
            n = 252 * years
            prior = level.shift().rolling(n)
            z = (level - prior.mean()) / prior.std().clip(lower=.50)
            low, high = prior.quantile(.05), prior.quantile(.95)
            valid = g.history(n) & (high > low)
            for side, which in ((1, "high"), (-1, "low")):
                mask = level.ge(high) if side > 0 else level.le(low)
                yield design("curve", label, f"{years}y_{which}", f"{which} 5% of {years}y range",
                             g, z, valid, mask, state(d), targets(side, side))


def auction_z(values, floor):
    previous = values.rolling("365D", closed="left", min_periods=4)
    return (values - previous.mean()) / previous.std().clip(lower=floor)


def auction_tests(book, raw):
    for name, auctions in raw.groupby("market", sort=True):
        g = book.grid(name)
        bids = auctions.set_index("date").sort_index()
        dates = pd.DatetimeIndex(bids.index)
        d = g.delta.iloc[:, 0]
        # Last already public quote by the preceding evening, including T+1 releases.
        before = g.ready.searchsorted(dates, side="left") - 1
        prior = np.maximum(before, 0)
        runup = (d.rolling(5).sum() / normal(d, .50)).to_numpy()[prior]
        valid = (before >= 22) & ((dates - g.days[prior]).days <= 9) & g.history(22).to_numpy()[prior]
        match_ok = valid.copy()
        if name in {"JP20", "JP40"}:
            # Old CMTs are useful as responses but were not published in real
            # time. A 22-session pre-sale scale must itself be post-launch.
            valid &= g.days[np.maximum(prior - 22, 0)] >= pd.Timestamp("2010-07-01")
            match_ok &= g.days[np.maximum(prior - 131, 0)] >= pd.Timestamp("2010-07-01")
        runup[~valid] = np.nan
        pre_state = np.where(match_ok, state(d)[prior], 4)
        runup_state = np.where(match_ok, state(d, 5)[prior], 4)
        for metric in ["cover", "tail"]:
            if bids[metric].count() == 0:
                continue
            z = auction_z(bids[metric], .05 if metric == "cover" else .10).to_numpy()
            for side, direction in ((1, "strong"), (-1, "weak")):
                # Demand is stronger with high cover or a short tail.
                high = side * (1 if metric == "cover" else -1)
                text = f"{direction} {metric} versus prior year"
                yield Test("auction", name, f"{metric}_{direction}", text, (name,), dates, dates, z,
                           np.isfinite(z), z * high >= 2, pre_state,
                           [one(book, name, -side)], (1, 2, 5, 10, 20), True)
            for s, tag in ((1, "concession"), (-1, "rally")):
                a = Arm(metric + "_z", s if metric == "cover" else -s, g, (1,), "z", "auction_stat", z)
                yield Test("supply", name, f"{tag}_{metric}", f"5-session {tag} before auction",
                           (name,), dates, dates, runup, np.isfinite(runup), s * runup >= 2,
                           runup_state, [a], (0,), True, False)


def energy(book):
    book.marks["TTF_USD"] = energy_usd(book.marks["TTF"], book.marks["EURUSD"])
    combos = [
        ("Brent-WTI", ("BRN", "WTI"), (1, -1), "$/bbl", "BRNspot"),
        ("TTF-Henry", ("TTF_USD", "NG"), (1, -1), "$/MMBtu", "NGspot"),
        ("gasoline", ("RB", "WTI"), (42, -1), "$/bbl", "WTIspot"),
        ("distillate", ("HO", "WTI"), (42, -1), "$/bbl", "WTIspot"),
        ("321", ("RB", "HO", "WTI"), (28, 14, -1), "$/bbl", "WTIspot"),
    ]
    for root, rank in [("BRN", "12"), ("WTI", "12"), ("NG", "12"), ("TTF", "12"),
                       ("WTI", "4"), ("NG", "4"), ("TTF", "4")]:
        a = root + ("1" if rank == "12" else "")
        b = root + rank
        combos.append((f"{root}_1v{rank}", (a, b), (1, -1), spec(a).unit, root + "spot"))
    for label, legs, w, unit, spot in combos:
        g = book.grid(*legs)
        d = g.changes(w)
        floor = {"$/bbl": .05, "$/MMBtu": .005, "EUR/MWh": .05}[unit]
        z = d / normal(d, floor)
        raw = pd.Series(g.level.to_numpy() @ w, index=g.days)
        eligible = g.history(22) & z.notna()
        curve = "_1v" in label
        for s, word in ((1, "jump"), (-1, "collapse")):
            targets = [Arm("spread", -s, g, w, unit)]
            for key, weight in zip(legs, w):
                targets.append(one(book, key, -s * int(np.sign(weight))))
            spot_sign = -s if curve or label == "Brent-WTI" else s
            targets.append(one(book, spot, spot_sign))
            if label == "Brent-WTI":
                targets.append(one(book, "WTIspot", s))
            if label == "TTF-Henry":
                targets.append(one(book, "TTFspot", -s))
            mask = z * s >= 2
            if curve:
                mask &= raw.gt(0) if s > 0 else (raw - d).gt(0)
            desc = word + (" in or into backwardation" if curve and s > 0 else
                           " from backwardation" if curve else "")
            yield design("energy", label, word, desc, g, z, eligible, mask, state(d), targets)
            if curve:
                # Subset exactly crossing flat. Never substitute M4 for M12.
                edge = (raw - d).le(0) if s > 0 else raw.le(0)
                tag = "into_backwardation" if s > 0 else "out_of_backwardation"
                yield design("energy", label, tag, tag.replace("_", " "), g, z,
                             eligible, mask & edge, state(d), targets)


def gap_data(g, a, b, sign, rescale):
    """Twenty-session gap scaled by twenty-one earlier daily innovations.

    Mixed units use ex ante risk parity. No post-window hedge ratio is fitted.
    """
    x, y = g.changes(a), g.changes(b)
    fa = .1
    fb = .5 if spec(g.keys[-1]).unit == "bp" else .04
    ratio = (normal(x, fa) / normal(y, fb)).shift(19) if rescale else pd.Series(1., index=g.days)
    # At t the start is t-20. The scale uses t-40,...,t-20 inclusive.
    w = np.array(a)[None, :] - sign * ratio.to_numpy()[:, None] * np.array(b)[None, :]
    sample = np.column_stack([(x.shift(i) - sign * ratio * y.shift(i)).abs().to_numpy()
                              for i in range(20, 41)])
    sigma = np.maximum(1.2533 * sample.mean(axis=1), .05)
    z = (x.rolling(20).sum() - sign * ratio * y.rolling(20).sum()) / (np.sqrt(20) * sigma)
    return x, y, z, w


def links(book):
    # A, B, usual sign, risk-scale B, screen for twenty consecutive dislocations.
    pairs = [
        ("GOLD-real", ("GOLD", "REAL10"), (1, 0), (0, 1), -1, True),
        ("GOLD-USD", ("GOLD", "USD9"), (1, 0), (0, 1), -1, True),
        ("gold-silver", ("GOLD", "SILVER"), (1, 0), (0, 1), 1, False),
        ("copper-gold", ("COPPER", "GOLD"), (1, 0), (0, 1), 1, False),
        ("CuAu-yield", ("COPPER", "GOLD", "US10"), (1, -1, 0), (0, 0, 1), 1, True),
        ("SOX-SPX", ("SOX", "SPX"), (1, 0), (0, 1), 1, False),
        ("KOSPI-SOX", ("KOSPI", "SOX"), (1, 0), (0, 1), 1, False),
        ("TAIEX-SOX", ("TAIEX", "SOX"), (1, 0), (0, 1), 1, False),
        ("HSCEI-CSI", ("HSCEI", "CSI300"), (1, 0), (0, 1), 1, False),
        ("equal-cap", ("SPXEW", "SPX"), (1, 0), (0, 1), 1, False),
        ("banks-Bund", ("SX7P", "DE10", "DE2"), (1, 0, 0), (0, 1, -1), 1, True),
        ("bankETF-Bund", ("EXV1", "DE10", "DE2"), (1, 0, 0), (0, 1, -1), 1, True)
    ]
    for label, legs, a, b, sign, rescale in pairs:
        g = book.grid(*legs)
        x, y, z, w = gap_data(g, a, b, sign, rescale)
        metal = legs[0] in ("GOLD", "COPPER")
        group = "metal" if metal else "equity"
        valid = g.history(41) & z.notna()
        bins = state(x, 20)
        rho = x.rolling(20).corr(y)
        broken = (rho * sign < 0).rolling(20).min().eq(1)
        for s, word in ((1, "ahead"), (-1, "behind")):
            targets = [Arm("gap", -s, g, w, "%")]
            if label == "CuAu-yield":
                targets.append(Arm("CuAu", -s, book.grid("COPPER", "GOLD"), (1, -1), "%"))
                targets.append(one(book, "US10", sign * s))
            else:
                targets.append(one(book, legs[0], -s))
                if label in ("banks-Bund", "bankETF-Bund"):
                    targets.append(Arm("DE2s10s", sign*s, book.grid("DE10", "DE2"), (1, -1), "bp"))
                else:
                    targets.append(one(book, legs[1], sign * s))
            yield design(group, label, word, f"{legs[0]} {word} by two normal months", g, z,
                         valid, z * s >= 2, bins, targets)
            if metal:
                yield design(group, label, "broken_" + word, f"20 days of opposite correlation, A {word}",
                             g, z, valid, broken & (s * z > 0), bins, targets)

    # One composite signal, both inverse macro links move against gold.
    g = book.grid("GOLD", "REAL10", "USD9")
    x, r, u = [g.delta[k] for k in g.keys]
    sx = normal(x, .10).shift(19)
    p = .5 * sx / normal(r, .5).shift(19)
    q = .5 * sx / normal(u, .04).shift(19)
    w = np.column_stack([np.ones(len(x)), p, q])
    d = x.rolling(20).sum() + p * r.rolling(20).sum() + q * u.rolling(20).sum()
    old = np.column_stack([(x.shift(i) + p * r.shift(i) + q * u.shift(i)).abs() for i in range(20, 41)])
    z = d / (np.maximum(old.mean(axis=1) * 1.2533, .05) * np.sqrt(20))
    for s, word in ((1, "ahead"), (-1, "behind")):
        yield design("metal", "gold-macro", word, f"gold {word} versus both usual drivers", g, z,
                     g.history(41) & z.notna(), z * s >= 2, state(x, 20),
                     [Arm("gap", -s, g, w, "%"), *[one(book, key, -s) for key in g.keys]])


def stock_bond(book):
    g = book.grid("SPX", "US10")
    x, y = g.delta.SPX, -g.delta.US10
    rho = x.rolling(60).corr(y)
    for side, word in ((1, "positive"), (-1, "negative")):
        crossing = (rho * side > 0) & (rho.shift() * side <= 0)
        yield design("joint", "stock-bond", word, f"60-day correlation turns {word}",
                     g, rho, g.history(61) & rho.notna(), crossing, state(x),
                     [Arm("future_rho", side, g, (1, -1), "rho", "rho"),
                      one(book, "SPX", -side), one(book, "US10", -1), one(book, "GOLD", side)])
    # Standardise each leg on its own clean sessions before intersecting dates.
    g = book.grid("SPX", "US10", "GOLD")
    z = {}
    for key, direction in zip(g.keys, (-1, 1, -1)):
        series = book.grid(key).delta[key]
        z[key] = direction * series / normal(series, spec(key).floor)
    all_down = pd.DataFrame(z).reindex(g.days).min(axis=1, skipna=False)
    yield design("joint", "three-down", "one_normal", "stocks, bonds and gold all lose over one normal day",
                 g, all_down, all_down.notna(), all_down.gt(1), state(g.delta.SPX),
                 [one(book, "SPX", 1), one(book, "US10", -1), one(book, "GOLD", 1)])


def credit(book):
    g = book.grid("HY", "VIX")
    x, y = g.delta.HY, g.delta.VIX
    zs = x / normal(x, 1.)
    for s, tag in ((1, "HY_wider"), (-1, "HY_tighter")):
        mask = (x * s > 0) & (y * s < 0)
        # Hypothesis: credit leads. The alternative is an OAS reversal.
        yield design("credit", "HY-VIX", tag, "credit widens as VIX falls" if s == 1
                     else "credit tightens as VIX rises", g, zs, zs.notna(), mask, state(x),
                     [one(book, "SPX", -s), one(book, "VIX", s), one(book, "HY", s)])
    g = book.grid("MOVE", "VIX")
    m, v = g.level.MOVE, g.level.VIX
    mh, vl = m.shift().rolling(252), v.shift().rolling(252)
    z = (m - mh.mean()) / mh.std().clip(lower=.50)
    yield design("credit", "MOVE-VIX", "high_low", "MOVE top tenth and VIX bottom quarter",
                 g, z, g.history(252), (m >= mh.quantile(.90)) & (v <= vl.quantile(.25)),
                 state(g.delta.MOVE),
                 [one(book, "VIX", 1), one(book, "MOVE", -1), one(book, "SPX", -1),
                  one(book, "HY", 1), one(book, "SPX", 1, "stock_risk", "risk"),
                  one(book, "US10", 1, "rate_risk", "risk")])


def all_tests(book, auctions):
    yield from curves(book)
    yield from auction_tests(book, auctions)
    yield from energy(book)
    yield from links(book)
    yield from stock_bond(book)
    yield from credit(book)
