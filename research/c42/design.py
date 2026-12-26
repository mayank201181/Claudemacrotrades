"""All target definitions, response lanes and eligible matches are fixed here."""
from dataclasses import dataclass, field
from functools import cached_property

import numpy as np

from inference import find_matches
from name_day import ASIA, CLASS, NAMES
from panel import COL, HORIZONS, MARKETS

LAGS = [*ASIA, "KOSPI", "TAIEX", "COPPER", "DE2Y", "DE10Y", "GB10Y"]
# Canonical shock predicts: Asian currency value vs USD, Asia tech, copper, European yield.
# The quoted USD pairs have the opposite sign from Asian currency value.
FOLLOW = dict(zip(NAMES, [(1,1,1,1), (-1,-1,1,1), (-1,-1,-1,1), (-1,-1,-1,1),
                          (-1,-1,-1,-1), (-1,-1,-1,-1), (-1,-1,-1,1), (1,1,1,1), (1,1,1,1)]))
VALUE = "normal days"
RATE = "share"


def lag_direction(name, ticker):
    a, eq, cu, rate = FOLLOW[name]
    return -a if ticker in ASIA else eq if ticker in ("KOSPI", "TAIEX") else cu if ticker == "COPPER" else rate


@dataclass
class Channel:
    value: np.ndarray
    known: np.ndarray
    year: np.ndarray
    hurdle: np.ndarray
    gross: np.ndarray
    cost: np.ndarray
    delayed: np.ndarray
    opened: np.ndarray
    delay_year: np.ndarray
    market: str = ""
    direction: int = 0


@dataclass
class Test:
    test: str
    family: int
    kind: str
    target: str
    h: int
    unit: str
    claim: str
    parts: list = field(default_factory=list)

    def entries(self):
        if not self.parts:
            return np.zeros((0, 6))
        flat = np.concatenate(self.parts)
        return flat[np.argsort(flat[:, 0], kind="stable")]


class Design:
    def __init__(self, p, labels, targets, drop=None):
        self.p, self.l, self.targets, self.drop = p, labels, targets, drop
        self.ok = labels.active
        self.tests = {}
        self.bank = []
        self.keys = {}
        self.idx = np.arange(p.n)
        self.blank = np.full(p.n, np.nan)
        self.event_tests()
        self.follow_tests()
        self.run_tests()
        self.split_tests()
        self.big_tests()

    def available(self, ticker):
        return CLASS.get(ticker, "rates") != self.drop

    def test(self, key, *args):
        if key in self.tests:
            raise ValueError(key)
        self.tests[key] = Test(key, *args)
        return self.tests[key]

    def channel(self, key, x):
        if key not in self.keys:
            self.keys[key] = len(self.bank)
            self.bank.append(x)
        return self.keys[key]

    def simple(self, key, values, hurdle=0., known=None, year=None):
        v = np.asarray(values, dtype=float)
        if np.isscalar(hurdle):
            hurdle = np.full(self.p.n, hurdle, dtype=float)
        a = self.blank
        return self.channel(key, Channel(v, self.idx if known is None else known,
                                         self.p.year if year is None else year,
                                         hurdle, a, a, a, a, a))

    def market(self, ticker, h, side, hit=False):
        key = ticker, h, side, hit
        if key in self.keys:
            return self.keys[key]
        p, j = self.p, COL[ticker]
        gross = side*p.y[h][:,j]
        fee = p.cost[:,j]
        v = np.where(np.isfinite(gross), (gross > 0).astype(float), np.nan) if hit else gross-fee
        return self.channel(key, Channel(v, p.known[h][:, j], p.end_year[h][:, j],
                                         np.full(p.n, .5 if hit else 0.), gross, fee,
                                         side*p.delayed[h][:,j], side*p.opened[h][:,j],
                                         p.delay_year[h][:,j], ticker, side))

    def link(self, test, idx, signal, pool, shock, lead=-1, lag=None):
        """One previous control per start. Partial rows stay visible as unpaired."""
        channel = self.bank[idx]
        valid = self.ok & np.isfinite(channel.value) & np.isfinite(shock) & (shock != 0)
        if lag is not None:
            valid &= np.isfinite(lag) & (np.abs(lag)<1.)
        i = np.flatnonzero(signal & valid)
        if not len(i):
            return
        j = find_matches(self.p.split, i, pool & valid, channel.known, shock, lag)
        coords = np.column_stack((i, j, np.full(len(i), idx), np.full(len(i), lead),
                                  shock[i], shock[np.maximum(j,0)]))
        coords[j<0,5] = np.nan
        test.parts.append(coords)

    def prevalence(self, v):
        early = self.p.early
        return np.where(early, v[early & self.ok].mean(), v[~early & self.ok].mean())

    def event_tests(self):
        # A date can admit several labels. Never duplicate its score.
        rule, km = self.l.name, self.l.stat
        for group, accepted in self.targets.items():
            if group == "calendar":
                tests = [self.test("1/rules_minus_clusters", 1, "calendar", "rule less cluster",
                                   0, "share gap", "Rules could identify more event days than clusters.")]
            else:
                tests = []
            options = ("rule", "cluster") if group in ("calendar", *NAMES) else ("rule",)
            for model in options:
                tests.append(self.test(f"2/{model}/{group}", 2, group, model, 0, RATE,
                                       f"The {model} label could be more frequent on {group} dates."))
            valid = np.array([bool(s) for s in accepted])
            sets = sorted(set(accepted)-{frozenset()}, key=lambda s: sorted(s))
            for names in sets:
                hit = np.isin(rule, list(names)).astype(float)
                stat = np.isin(km, list(names)).astype(float)
                active = np.array([s == names for s in accepted])
                # No label was announced to the classifier. Match dates without
                # this event type on the maximum available absolute market z.
                for test in tests:
                    a = hit-stat if test.family == 1 else hit if test.target=="rule" else stat
                    idx = self.simple((test.target, names), a, 0. if test.family == 1 else self.prevalence(a))
                    self.link(test, idx, active, ~valid, self.l.peak)

    def follow_tests(self):
        l = self.l
        for h in HORIZONS:
            buckets = {}
            for kind in ("pooled", *NAMES):
                for ticker in ("leader", "Asian_FX", *LAGS):
                    text = ("The leader could continue." if ticker=="leader"
                            else f"{ticker} could catch up in the predicted direction.")
                    buckets[kind,ticker] = self.test(f"3/{kind}/{ticker}/{h}", 3, kind, ticker, h, VALUE, text)
            for kind in NAMES:
                treated = l.name == kind
                pool = l.named & ~treated
                for leader in np.unique(l.lead[treated]):
                    orig = treated & (l.lead == leader)
                    shock = l.z[:,leader]
                    m = MARKETS[leader]
                    for side in (-1, 1):
                        mask = orig & (np.sign(shock) == side)
                        self.link(buckets[kind,"leader"], self.market(m,h,side), mask, pool, shock, leader)
                    for ticker in LAGS:
                        if ticker == m or not self.available(ticker):
                            continue
                        lag = self.p.latest[:,COL[ticker]]
                        for polarity in (-1, 1):
                            mask = orig & (l.side==polarity)
                            if not mask.any():
                                continue
                            side = lag_direction(kind, ticker)*polarity
                            self.link(buckets[kind,ticker], self.market(ticker,h,side),
                                      mask, pool, shock, leader, lag)
                for m in ASIA:
                    buckets[kind,"Asian_FX"].parts.extend(buckets[kind,m].parts)
                for m in ("leader", "Asian_FX", *LAGS):
                    buckets["pooled",m].parts.extend(buckets[kind,m].parts)

    def run_tests(self):
        p, l = self.p, self.l
        for length in (3, 5, 10):
            group = {}
            for name in ("pooled", *NAMES):
                group[name] = self.test(f"4/{name}/{length}", 4, name, "continue run", length, RATE,
                                        f"A run reaching day {length} could be more likely to continue.")
            for name in NAMES:
                flag = l.name==name
                nxt = np.r_[flag[1:].astype(float), np.nan]
                nxt[p.split-1] = np.nan
                idx = self.simple(("run", name), nxt, self.prevalence(flag), self.idx+1,
                                  np.r_[p.year[1:], np.nan])
                self.link(group[name], idx, flag & (l.age==length),
                          flag & (l.age==1), l.peak)
                group["pooled"].parts.extend(group[name].parts)

    def split_tests(self):
        p = self.p
        for rate, other, relation in (("US10Y", "SPX", 1), ("REAL10", "GOLD", -1)):
            key = rate + "_" + other
            tests = [self.test("5/"+key+"/"+t, 5, key, t, 5, RATE if t=="winner" else VALUE, text)
                     for t,text in (("winner", "The rate signal could win more five-day disagreements."),
                                    (other, f"{other} could move towards the yield signal."),
                                    (rate, f"{rate} could move towards the {other} signal."))]
            if not self.available(rate) or not self.available(other):
                continue
            a, b = p.z[:,COL[rate]], relation*p.z[:,COL[other]]
            ok = np.isfinite(a+b)
            conflict = ok & (a*b<0) & (np.abs(a)>=.75) & (np.abs(b)>=.75)
            for side in (-1,1):
                orig = conflict & (np.sign(a) == side)
                x = self.market(other, 5, side*relation)
                y = self.market(rate, 5, -side)
                # Heading towards the other market's day-zero signal is
                # resolution. Both and neither score half in the head-to-head.
                r, s = self.bank[x], self.bank[y]
                w = np.where(np.isfinite(r.gross+s.gross),
                             .5 + .5*(r.gross>0) - .5*(s.gross>0), np.nan)
                i = self.simple(("split",key,side), w, .5, np.maximum(r.known,s.known),
                                np.maximum(r.year,s.year))
                self.link(tests[0], i, orig, ok & ~conflict, a, COL[rate])
                self.link(tests[1], x, orig, ok & ~conflict, a, COL[rate])
                self.link(tests[2], y, orig, ok & ~conflict, relation*b, COL[other])

    def big_tests(self):
        for h in HORIZONS:
            for metric in ("reversal", "net_fade"):
                all_m = {}
                for m in ("pooled", *CLASS):
                    text = ("Big unnamed moves could reverse more frequently." if metric=="reversal"
                            else "A reversal after a big unnamed move could cover the round trip.")
                    all_m[m] = self.test(f"6/{m}/{metric}/{h}", 6, metric, m, h,
                                         RATE if metric=="reversal" else VALUE, text)
                    if m == "pooled" or not self.available(m):
                        continue
                    z = self.l.z[:,COL[m]]
                    for side in (-1,1):
                        big = z*side >= 2.
                        idx = self.market(m,h,-side,metric=="reversal")
                        self.link(all_m[m], idx, big & (self.l.name=="unnamed"),
                                  big & self.l.named, z, COL[m])
                    all_m["pooled"].parts.extend(all_m[m].parts)

    @cached_property
    def values(self):
        return np.ascontiguousarray([c.value for c in self.bank], dtype=float)
