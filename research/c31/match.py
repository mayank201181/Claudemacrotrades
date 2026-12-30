"""Point-in-time flow screens and price matching, before any payoff is examined."""
from __future__ import annotations

from dataclasses import dataclass, field
from functools import cached_property

import numpy as np
import pandas as pd

from .observations import Line, KR, TW, JP, ASIA, past_rank
from .prices import BOUNDARY, days, Backward

MIN_AGE = 45
MAX_AGE = 1461
CALIPER = .50
THRESHOLDS = (5, 10)
DIRECTIONS = ("sell", "buy")
KOREA = ("kr_retail_kospi", "kr_inst_kospi")
RUNS = (5, 10, 15, 16, 20)
SCREENS = {"daily": (1,5,20,60), "weekly": (1,4,12,13)}


def group(z):
    """Near-zero bucket, ordinary positive or negative, and big up or down."""
    z = np.asarray(z)
    return np.sign(z)*((np.abs(z) > .25).astype(int) + (np.abs(z) >= 2).astype(int))


def nearest(gate, start, feature, ordinary, candidates, secondary=None, custom=None):
    """One earlier match with replacement. No row of the outcome vector enters."""
    date = np.asarray(gate)
    xs = np.asarray(feature)
    group1 = group(xs)
    use = np.flatnonzero(ordinary & np.isfinite(xs))
    result = np.full(len(xs), -1, dtype=int)
    if len(use) == 0:
        return result
    if secondary is not None:
        group2 = group(secondary)
    dates = date[use]
    for i in np.flatnonzero(candidates & np.isfinite(xs)):
        first = max(date[i]-MAX_AGE, BOUNDARY if date[i] >= BOUNDARY else 0)
        last = min(date[i]-MIN_AGE, start[i]-1)
        if first > last:
            continue
        js = use[np.searchsorted(dates, first):np.searchsorted(dates, last, side="right")]
        if not len(js):
            continue
        dist = np.abs(xs[js]-xs[i])
        ok = (dist <= CALIPER) & (group1[js] == group1[i])
        if secondary is not None:
            diff = np.abs(secondary[js]-secondary[i])
            ok &= (diff <= CALIPER) & (group2[js] == group2[i])
            dist = dist + diff
        if custom is not None:
            ok &= custom(i, js)
        if ok.any():
            # Most recent on an exact tie.
            result[i] = js[::-1][np.where(ok, dist, np.inf)[::-1].argmin()]
    return result


@dataclass
class Design:
    line: Line
    w: int
    f: pd.DataFrame
    reference: np.ndarray
    ordinary: np.ndarray
    extra: dict = field(default_factory=dict)
    members: tuple = ()

    def __post_init__(self):
        self.date = days(self.f.index)
        self.gate = days(self.f.known)
        self.begin = days(self.f.begin)
        self.earlier = days(self.f.begin.shift(self.w))
        self.rank = self.f["rank"].to_numpy()
        self.amount = self.f.total.to_numpy()
        if np.any(np.diff(self.gate) < 0) or np.any(self.gate < self.date):
            raise ValueError(f"noncausal gate {self.line.id}")
        self._cache = {}

    @property
    def key(self):
        return self.line.id

    def backward(self, tape):
        k = (tape.name, id(tape))
        if k not in self._cache:
            self._cache[k] = tape.backward(self.date, self.begin, self.earlier, self.line.freq)
        return self._cache[k]

    def match(self, candidates, *, second=None, ordinary=None):
        return nearest(self.gate, self.begin, self.reference,
                       self.ordinary if ordinary is None else ordinary, candidates, second)

    def tail(self, direction, pct):
        return (self.rank <= pct) if direction == "sell" else (self.rank >= 100-pct)

    @cached_property
    def matches(self):
        return self.match(np.isfinite(self.amount))


def design(line, w, panel, *, raw_tab=False):
    f = line.window(w, raw_tab=raw_tab)
    ordinary = f["rank"].between(25, 75).to_numpy()
    ref = panel.get(line.reference)
    if ref is not None:
        back = ref.backward(days(f.index), days(f.begin), days(f.begin.shift(w)), line.freq)
        feature = back.score
        # A published curve can lag its observation date. Missing reference
        # prices cannot delay an otherwise observable raw screen.
        index = np.maximum(0, ref.d.searchsorted(days(f.index), side="right")-1)
        valid = np.isfinite(feature)
        gate = np.maximum(days(f.known), np.where(valid, ref.available[index], -1))
        f["known"] = pd.to_datetime(np.maximum.accumulate(gate), unit="D", origin="2000-01-01")
    else:
        feature = np.full(len(f), np.nan)
    return Design(line, w, f, feature, ordinary)


def regional(collection, w, *, pair=False, japan=False):
    """One common trade date and one gate. No carry of a closed country's flow."""
    names = tuple([KR, TW] if pair else ASIA)
    members = [collection[k, w] for k in names]
    r = pd.concat([d.f["rank"].rename(d.key) for d in members], axis=1)
    v = pd.concat([d.f.total.rename(d.key) for d in members], axis=1)
    g = pd.concat([d.f.known.rename(d.key) for d in members], axis=1)
    z = pd.concat([pd.Series(d.reference, index=d.f.index, name=d.key) for d in members], axis=1)
    start = pd.concat([d.f.begin.rename(d.key) for d in members], axis=1)
    minimum = 2 if pair else 6
    if japan:
        # The same reporting week and a separately published Japanese observation.
        # Retain the last common daily close of the week. No next week's flow is imported.
        jp = collection["jp_nonres_equity", 1]
        eligible = r.dropna().index
        choose = pd.Series(eligible, index=eligible.to_period("W-SAT")).groupby(level=0).max()
        chosen = choose.to_numpy()
        for arr, a in [(r, jp.f["rank"]), (v, jp.f.total), (g, jp.f.known),
                       (z, pd.Series(jp.reference, index=jp.f.index)), (start, jp.f.begin)]:
            x = a.copy()
            x.index = x.index.to_period("W-SAT")
            arr[jp.key] = x.reindex(arr.index.to_period("W-SAT")).to_numpy()
        r = r.reindex(chosen)
        minimum += 1
        names += (jp.key,)
    r = r.dropna(thresh=minimum)
    v, g, z, start = (x.reindex(r.index) for x in (v, g, z, start))
    if pair:
        key = "kr_tw"
        # The two tests explicitly require two extremes, not just one enormous print.
        overall = np.where((r.max(axis=1) <= 10) & (v.max(axis=1) < 0), r.max(axis=1),
                           np.where((r.min(axis=1) >= 90) & (v.min(axis=1) > 0), r.min(axis=1), 50.))
        ordinary = (r.ge(25) & r.le(75)).all(axis=1).to_numpy()
        overall = np.where(ordinary | (overall != 50), overall, np.nan)
        rank = overall
        count = np.arange(len(r))
    else:
        key = "asia7" if japan else "asia6"
        rank, count = past_rank(r.mean(axis=1))
        rank[count < (26 if japan else 60)] = np.nan
        ordinary = (rank >= 25) & (rank <= 75)
    flow = v.sum(axis=1, min_count=minimum)
    f = pd.DataFrame(dict(flow=flow, total=flow, known=g.max(axis=1), begin=start.min(axis=1),
                          rank=rank, past=count, pct=rank, run=0), index=r.index)
    f.known = f.known.cummax()
    line = Line(key, "KR", "joint", "joint", 1, f)
    feature = z.mean(axis=1).where(z.notna().all(axis=1)).to_numpy()
    return Design(line, w, f, feature, ordinary, {"raw_ranks": r}, names)


def absorption(d, collection):
    f = d.f
    retail, inst = (collection[k, d.w].f.total.reindex(f.index).to_numpy() for k in KOREA)
    net = d.amount
    residual = -(retail+inst+net)
    signed = -np.sign(net)
    r, i = retail*signed, inst*signed
    good = np.isfinite(residual) & (net != 0)
    takes = .5*np.abs(net)
    who = np.select([~good, (r >= takes) & (r > i), (i >= takes) & (i > r)],
                    ["unobserved", "retail", "institution"], "split_or_other")
    return dict(retail=retail, institution=inst, other=residual, who=who)


def confirmed_flips(runs, cutoff, direction):
    prior = np.r_[0, runs[:-1]]
    side = -1 if direction == "sell" else 1
    return (side * prior >= cutoff) & (side * runs == -1)


@dataclass
class Screen:
    family: str
    name: str
    direction: str
    mask: np.ndarray
    control: np.ndarray
    threshold: int = 0
    subset: str = "all"


def screens(d, panel, collection):
    """Masks, never forward prices. Separate tests stay in one inference family."""
    line = d.line
    w = d.w
    ismonthly = line.freq == "monthly"
    joint = line.freq == "joint"
    for direction in DIRECTIONS:
        for q in THRESHOLDS:
            mask = d.tail(direction, q)
            family = "joint" if joint else "monthly" if ismonthly else "tail"
            yield Screen(family, f"p{q}", direction, mask, d.matches, q)
        if joint or ismonthly:
            continue
        if w == 1:
            runs = d.f.run.to_numpy()
            side = -1 if direction == "sell" else 1
            for length in RUNS:
                yield Screen("streak", f"reached_{length}", direction,
                             runs == side*length, d.matches, length)
                yield Screen("turn", f"first_opposite_{length}", direction,
                             confirmed_flips(runs, length, direction), d.matches, length)
        if w not in SCREENS[line.freq]:
            continue
        tail = d.tail(direction, 10)
        signed_tail = tail & (d.amount * (-1 if direction=="sell" else 1) > 0)
        either = (d.rank <= 10) | (d.rank >= 90)
        opts = line.special
        if "clear" not in d.extra:
            d.extra["clear"] = {}
            for k in ("dividend", "msci", "holiday", "any"):
                tag = opts.any(axis=1) if k == "any" else opts[k]
                tag = tag.rolling(w, min_periods=1).max().astype(bool).to_numpy()
                ctrl = d.match(either & ~tag, ordinary=d.ordinary & ~tag)
                d.extra["clear"][k] = tag, ctrl
        for k, (tag, ctrl) in d.extra["clear"].items():
            yield Screen("calendar", "ex_"+k, direction, tail & ~tag, ctrl, 10, "exclude_"+k)
            yield Screen("calendar", "on_"+k, direction, tail & tag, d.matches, 10, "only_"+k)
        if line.fx_sign:
            if "fx" not in d.extra:
                fx = d.backward(panel[line.home[0]])
                d.extra["fx"] = fx, d.match(either, second=fx.score)
            fx, paired = d.extra["fx"]
            expected = (-1 if direction == "sell" else 1)*line.fx_sign
            opposite = fx.value * expected <= 0
            yield Screen("divergence", "holds_or_opposes", direction, signed_tail & opposite,
                         paired, 10, "price_and_currency")
            yield Screen("divergence", "moves_with", direction, signed_tail & (fx.value * expected > 0),
                         paired, 10, "price_and_currency")
        if d.key == KR:
            if "absorption" not in d.extra:
                d.extra["absorption"] = absorption(d, collection)
            who = d.extra["absorption"]["who"]
            for group_id in ("retail", "institution", "split_or_other"):
                keep = signed_tail & (who == group_id)
                yield Screen("absorber", group_id, direction, keep, d.matches, 10, group_id)
            # Direct contrast: other foreign tails of like size category and index state.
            inst = signed_tail & (who == "institution")
            retail = signed_tail & (who == "retail")
            yield Screen("absorber", "institution_minus_retail", direction,
                         inst, d.match(inst, ordinary=retail), 10, "other_tail")
