"""Asia flows scanner. The live rows and the replay use the very same decisions.

History owns the flows, clocks, returns and ordinary-day matches. Only the
scoring pass may look up what happened to a newly issued row.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
import math

import numpy as np

from . import build, history as h


@dataclass(frozen=True)
class Rule:
    share: int = 70
    minimum: int = 30
    # None selects the live rule. The research grid fixes one floor at a time.
    floor: int | None = None


@dataclass(frozen=True)
class Flag:
    i: int
    tier: str
    floor: int
    n: int
    hits: int
    older: int
    direction: int
    normal: float
    p: float
    median: float
    mean: float


@dataclass(frozen=True)
class Result:
    tier: str
    flow: str
    known: int
    window: str
    market: str
    horizon: int
    floor: int
    side: str
    normal: float
    value: float | None  # signed, in units of the usual absolute move at issue
    usual_hit: bool | None
    matched_hit: bool | None

    @property
    def week(self):
        return (self.known - 1) // 7  # ordinal 1 is a Monday


def binomial(n, k, p):
    """Exact one-sided P(X >= k). Here k/n exceeds p, so terms decrease."""
    if k == 0 or p == 1:
        return 1.
    if p == 0:
        return 0.
    term = math.exp(math.lgamma(n+1) - math.lgamma(k+1) - math.lgamma(n-k+1)
                    + k * math.log(p) + (n-k) * math.log1p(-p))
    total = term
    for j in range(k, n):
        term *= (n-j) / (j+1) * p / (1-p)
        total += term
        if term <= 1e-16 * total:
            break
    return total


def separate(ends, length, move):
    """Chronological, disjoint flow slots AND non-overlapping returns.

    Tape.after has nondecreasing exit availability. The cases knowable at
    any earlier date are therefore exactly a prefix of this selection.
    """
    first_end = first_entry = 0
    keep = []
    for i, entry, exit_ in zip(ends.tolist(), move.start[ends].tolist(), move.end[ends].tolist()):
        if i >= first_end and entry >= first_entry:
            keep.append(i)
            first_end, first_entry = i + length, exit_
    return np.asarray(keep, dtype=int)


def counts(values):
    return np.r_[0, (values > 0).cumsum()], np.r_[0, (values < 0).cumsum()]


class Look:
    """One flow window × market × horizon, including every release date."""

    def __init__(self, study, asset, horizon, cut, *, shifted=None):
        self.study, self.asset, self.horizon = study, asset, horizon
        tape = study.tapes[asset]
        move = self.move = study.moves[asset][{2: 1, 5: 2}[horizon]]
        gate = study.gate
        # Count sessions through release without clipping to the final tape
        # observation (Tape.after clips missing future endpoints for indexing).
        self.entry = tape.days.searchsorted(gate, side="right")
        valid = np.isfinite(move.value) & (move.available <= cut)
        raw = move.value
        if shifted is not None:
            donor = tape.after(shifted, horizon)
            valid &= np.isfinite(donor.value) & (donor.available <= cut)
            raw = donor.value
        # History measures local strength. All scanner directions are USD/local.
        self.values = np.where(valid, -raw if asset == "fx" else raw, np.nan)
        complete = np.isfinite(study.amount)
        ends = np.flatnonzero(complete & valid)
        if len(ends):
            ends = ends[np.r_[True, np.diff(gate[ends]) != 0]]
        self.normal = self.values[ends]
        self.normal_n = move.available[ends].searchsorted(gate, side="right")
        self.up, self.down = counts(self.normal)
        self.absolute = np.r_[0., np.abs(self.normal).cumsum()]
        # The tab shows the latest flow end in a Friday / holiday batch.
        self.events = (complete & (study.size >= 1) & (study.amount != 0)
                       & (gate <= cut) & np.r_[np.diff(gate) != 0, True])
        self.cases = {}
        for side in (1, -1):
            eligible = complete & (study.amount * side > 0) & valid
            for floor in (1, 2, 3):
                ids = np.flatnonzero(eligible & (study.size >= floor))
                self.cases[side, floor] = separate(ids, study.length, move)

    def _samples(self, rule):
        """Choose by size and number alone. Never retry after a failed test."""
        for side in (1, -1):
            left = self.events & (self.study.amount * side > 0) & (self.normal_n >= 120)
            for floor in ((3, 2, 1) if rule.floor is None else (rule.floor,)):
                cases = self.cases[side, floor]
                ids = np.flatnonzero(left & (self.study.size >= floor))
                if not len(ids):
                    continue
                n = self.move.available[cases].searchsorted(self.study.gate[ids], side="right")
                if floor != 1 and rule.floor is None:
                    ok = n >= rule.minimum
                    ids, n = ids[ok], n[ok]
                left[ids] = False
                if len(ids):
                    yield floor, cases, ids, n

    def flags(self, rule=Rule()):
        result = []
        for floor, cases, ids, n in self._samples(rule):
            values = self.values[cases]
            up, down = counts(values)
            rising = up[n] > down[n]
            hits = np.maximum(up[n], down[n])
            half = n // 2
            older = np.where(rising, up[half], down[half])
            recent = hits - older
            m = self.normal_n[ids]
            wins = np.where(rising, self.up[m], self.down[m])
            # Integer cross-products keep exact boundary observations.
            ok = ((100 * hits >= rule.share * n) & (10 * (hits*m - n*wins) >= n*m)
                  & (self.absolute[m] > 0))
            halves = ((5*older >= 3*half) & (5*recent >= 3*(n-half))
                      & (older*m > wins*half) & (recent*m > wins*(n-half)))
            main = n >= rule.minimum
            thin = (rule.floor is None) & (n >= 10) & ~main
            for j in np.flatnonzero(ok & ((main & halves) | thin)):
                count, hit = int(n[j]), int(hits[j])
                normal = float(wins[j] / m[j])
                p = binomial(count, hit, normal)
                if main[j] and p > .05:
                    continue
                direction = 1 if rising[j] else -1
                signed = direction * values[:count]
                mean, median = float(signed.mean()), float(np.median(signed))
                if mean <= 0 or median < .25 * self.absolute[m[j]] / m[j]:
                    continue
                result.append(Flag(int(ids[j]), "main" if main[j] else "thin", floor, count, hit,
                                   int(older[j]), direction, normal, p, median, mean))
        return sorted(result, key=lambda row: row.i)

    def first(self, flags):
        """Reserve the first look before reading its outcome, even if missing."""
        end = entry = 0
        for row in flags:
            if row.i >= end and self.entry[row.i] >= entry:
                yield row
                end = row.i + self.study.length
                entry = self.entry[row.i] + self.horizon

    def score(self, key, flags):
        study = self.study
        window = str(study.length) + ("w" if study.weekly else "d")
        market = "Currency" if self.asset == "fx" else "Yield" if h.REFERENCE[key] in h.YIELDS else "Index"
        for row in self.first(flags):
            i = row.i
            side = "Buying" if study.amount[i] > 0 else "Selling"
            value = usual_hit = matched_hit = None
            if np.isfinite(self.values[i]):
                m = self.normal_n[i]
                value = float(row.direction * self.values[i] / (self.absolute[m] / m))
                usual_hit = bool(self.values[i] * (1 if self.up[m] >= self.down[m] else -1) > 0)
                _, pairs = study.paired(np.array([i]), self.values, self.move.available)
                if len(pairs):
                    matched_hit = bool(self.values[pairs[0]] * row.direction > 0)
            yield Result(row.tier, key, int(study.gate[i]), window, market, self.horizon, row.floor,
                         side, row.normal, value, usual_hit, matched_hit)


def looks(studies, cut, *, shift=None):
    """Iterate over the same in-memory Studies built for the history sheets."""
    for key, windows in studies.items():
        for study in windows:
            shifted = None if shift is None else shift(study.gate)
            for asset in study.moves:
                for horizon in (2, 5):
                    yield key, Look(study, asset, horizon, cut, shifted=shifted)


def tally(rows):
    """A compact scorecard. The record is never part of the page copy."""
    sample = [r for r in rows if r.value is not None]
    n = len(sample)
    return dict(n=n, weeks=len({r.week for r in sample}), hits=sum(r.value > 0 for r in sample),
                normal=math.fsum(r.normal for r in sample) / n if n else None,
                usual_hits=sum(r.usual_hit for r in sample), unscored=len(rows)-n)


def record(rows):
    return {tier: tally([r for r in rows if r.tier == tier]) for tier in ("main", "thin")}


# Public labels mirror the existing history sheet, including proxy markets.
SUBJECTS = {
    "kr_foreign_kospi": ("Foreigners", "KOSPI shares"),
    "kr_foreign_kosdaq": ("Foreigners", "KOSDAQ shares"),
    "kr_retail_kospi": ("Korean individuals", "KOSPI shares"),
    "kr_inst_kospi": ("Korean institutions", "KOSPI shares"),
    "kr_res_us_equity": ("Korean investors", "US stocks and ETFs"),
    "tw_foreign": ("Foreigners", "Taiwanese shares"),
    "hk_southbound": ("Mainland investors", "Hong Kong shares through Stock Connect"),
    "vn_foreign": ("Foreigners", "Vietnamese shares on HOSE"),
    "ph_foreign": ("Foreigners", "Philippine shares"),
    "in_fpi_equity": ("Foreign portfolio investors", "Indian shares"),
    "in_fpi_debt": ("Foreign portfolio investors", "Indian debt"),
    "jp_nonres_equity": ("Foreigners", "Japanese shares and funds"),
    "jp_nonres_bonds": ("Foreigners", "Japanese long bonds"),
    "jp_res_equity": ("Japanese residents", "foreign shares and funds"),
    "jp_res_bonds": ("Japanese residents", "foreign long bonds"),
}
NAMES = dict(N225="Nikkei 225", SPX="S&P 500", HSI="Hang Seng", NIFTY="Nifty 50", PSEI="PSEi",
             VNINDEX="VN-Index", IN10="India's 10Y yield", JP10Y="Japan's 10Y yield", US10Y="the US 10Y yield")
LIMIT = 40_000


def chance(look, rng):
    """Expected thin rows for this current look, whether or not it passed.

    Draw n times from the normal distribution of realised moves (including
    flats). Reapply both directional gates and the two size gates together.
    """
    i = len(look.events) - 1
    m = look.normal_n[i]
    if not look.events[i] or m < 120 or look.absolute[m] <= 0:
        return 0.
    # A thin row can only come from the 1x fallback.
    cases = look.cases[int(np.sign(look.study.amount[i])), 1]
    n = look.move.available[cases].searchsorted(look.study.gate[i], side="right")
    if not 10 <= n < 30:
        return 0.
    draws = rng.choice(look.normal[:m], size=(8192, n))
    mean, median = draws.mean(axis=1), np.median(draws, axis=1)
    total = 0
    for sign, wins in ((1, look.up[m]), (-1, look.down[m])):
        hits = (draws * sign > 0).sum(axis=1)
        passed = ((10*hits >= 7*n) & (10*(hits*m - n*wins) >= n*m)
                  & (mean*sign > 0) & (median*sign >= .25 * look.absolute[m] / m))
        total += int(passed.sum())
    return total / len(draws)


def public_row(key, look, flag, currency):
    study, i = look.study, flag.i
    side = int(np.sign(study.amount[i]))
    ids = look.cases[side, flag.floor][:flag.n]
    market = "USD/" + currency if look.asset == "fx" else h.REFERENCE[key]
    moves = look.values[ids]
    # Convert each log move to an ordinary percentage before averaging.
    signed = flag.direction * (moves if market in h.YIELDS else 100 * np.expm1(moves / 100))
    worst = int(signed.argmin())

    def average(values):
        return h.number(values.mean(), 4) if len(values) else None

    return dict(id=key, as_of=h.iso(study.flow.days[i]), known=h.iso(study.gate[i]), window=study.length,
                sum=h.number(study.amount[i], 2), size=h.number(study.size[i], 6), side="buy" if side > 0 else "sell",
                floor=flag.floor, market=market, next=look.horizon, direction=flag.direction, n=flag.n, hits=flag.hits,
                normal=h.number(flag.normal, 6), halves=[flag.older, flag.hits-flag.older],
                median=h.number(np.median(signed), 4), gain=average(signed[signed > 0]), loss=average(signed[signed < 0]),
                worst=h.number(signed[worst], 4), worst_date=h.iso(study.gate[ids[worst]]), p=float(f"{flag.p:.7g}"))


def current(study, panel, built, cut):
    if not panel or panel.get("error") or panel.get("overdue") or study.gate[-1] > cut:
        return False
    if panel.get("as_of") != h.iso(study.flow.days[-1]) or not np.isfinite(study.amount[-1]):
        return False
    # Match the tab's publisher clocks, including each Indian report. One
    # malformed or missing deadline should suppress only the affected flow.
    deadlines = [panel["next_print_at"]] if panel.get("next_print_at") else []
    if panel.get("cash_share") is not None:
        deadlines.append(panel.get("cash_expires_at"))
    if panel["id"].startswith("in_fpi_"):
        report = panel["id"].replace("in_fpi_", "in_")
        deadlines.extend(c.get("expires_at") for c in panel.get("context") or []
                         if isinstance(c, dict) and c.get("id") == report)
    try:
        if any(datetime.fromisoformat(stamp) <= built for stamp in deadlines):
            return False
    except (ValueError, TypeError):
        return False
    w = study.length
    key = {1: "last", 5: "sum_short", 4: "sum_mid", 20: "sum_mid", 13: "sum_long", 60: "sum_long"}[w]
    return (panel.get(key) == h.number(study.amount[-1], 2)
            and (not study.weekly or w != 1 or panel.get("sum_short") == panel.get("last")))


def make_scan(edition, studies):
    built = datetime.fromisoformat(edition["built_at"])
    cut = built.astimezone(build.SGT).date().toordinal()
    panels = {p["id"]: p for p in edition["series"]}
    currencies = {s["id"]: s["ccy"] for s in build.SERIES}
    rng = np.random.default_rng(20261227)
    doc = dict(version=1, built_at=edition["built_at"], main=[], thin=[], looks=0, chance=0.)
    rows = []
    for key, look in looks(studies, cut):
        flags = look.flags()
        rows.extend(look.score(key, flags))
        if not current(look.study, panels.get(key), built, cut):
            continue
        doc["looks"] += 1
        doc["chance"] += chance(look, rng)
        if flags and flags[-1].i == len(look.events) - 1:
            flag = flags[-1]
            doc[flag.tier].append(public_row(key, look, flag, currencies[key]))
    doc["chance"] = h.number(doc["chance"], 4)
    doc["record"] = record(rows)
    return doc


def encode(doc):
    data = h.json_bytes(doc)
    if len(data) >= LIMIT and (doc["main"] or doc["thin"]):
        # On a busy day share field names. No ranking cutoff or dropped rows.
        fields = list((doc["main"] or doc["thin"])[0])
        packed = {key: [[row[f] for f in fields] for row in doc[key]] for key in ("main", "thin")}
        data = h.json_bytes({**doc, **packed, "rowFields": fields})
    if len(data) >= LIMIT:
        raise ValueError("Asia flows scan must be under 40 KB")
    return data


def sentence(row):
    who, what = SUBJECTS[row["id"]]
    verb = "bought" if row["side"] == "buy" else "sold"
    v = abs(row["sum"])
    amount = f"{v/1000:,.2f}".rstrip("0").rstrip(".") + "bn" if v >= 1000 else f"{v:,g}m"
    unit = "week" if row["id"].startswith("jp_") else "day"
    span = str(row["window"]) + " " + unit + ("s" if row["window"] != 1 else "")
    market = NAMES.get(row["market"], row["market"])
    action = "rose" if row["direction"] == 1 else "fell"
    when = date.fromisoformat(row["as_of"]).strftime("%d %b %Y").lstrip("0")
    if row["known"] != row["as_of"]:
        when += ", released " + date.fromisoformat(row["known"]).strftime("%d %b %Y").lstrip("0")
    return (f"{who} {verb} USD {amount} of {what} over {span} ({row['size']:.1f}x usual, to {when}) — "
            f"after similar flows of at least {row['floor']}x usual, {market} {action} over the next "
            f"{row['next']} sessions from the first close after release in {row['hits']} of {row['n']} "
            f"separate cases ({row['hits']/row['n']:.0%}, normally {row['normal']:.0%}).")


def writer_text(doc):
    parts, lines = ["Background only"], []
    for tier, label in (("main", "Main"), ("thin", "Thin list")):
        r = doc["record"][tier]
        if r["n"]:
            parts.append(f"{label} test {r['hits']/r['n']:.1%} right vs {r['normal']:.1%} normally "
                         f"({r['hits']} of {r['n']})")
        else:
            parts.append(f"{label} test has no completed rows")
        for row in doc[tier]:
            lines.append(("Thin list · " if tier == "thin" else "") + sentence(row))
    expected = doc["chance"]
    estimate = "fewer than 0.1" if 0 < expected < .1 else f"about {expected:.1f}"
    parts.append(f"Chance alone would give {estimate} thin rows today")
    if not lines:
        parts.append("No rows today.")
    return "\n".join([" · ".join(parts), *lines]) + "\n"
