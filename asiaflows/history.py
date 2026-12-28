"""Asia flows history. Raw market observations live only in memory.

The historical seed uses only the daily USD amounts and publication dates
from C31. Live rows always win. All windows are indexed by their last report.
"""
from __future__ import annotations

import argparse
import base64
import bisect
import csv
import gzip
import io
import json
import math
import re
import subprocess
import time
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from itertools import pairwise
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.parse import quote, urlencode
from zipfile import ZipFile
from zoneinfo import ZoneInfo

import numpy as np
import requests

from . import build, context, sources

SEED = Path(__file__).with_name("history_seed")
LOOKBACKS = {"1Y": 1, "2Y": 2, "5Y": 5, "10Y": 10, "20Y": 20, "Max": None}
WINDOWS = {"daily": (1, 5, 20, 60), "weekly": (1, 4, 13)}
EDGES = (.5, 1., 2., 3.)
MIN_SIDE = 60
SOURCES = {
    "KRX": "KRX investor archive", "TW-old": "TWSE via FinMind", "TW-ex": "TWSE combined category",
    "TW-all": "TWSE including foreign dealers", "NSDL-layout": "NSDL equity route archive",
    "IN-equity": "NSDL equity total archive", "IN-debt": "NSDL/CDSL direct debt archive",
}
REFERENCE = {
    "kr_foreign_kospi": "KOSPI", "kr_retail_kospi": "KOSPI", "kr_inst_kospi": "KOSPI",
    "kr_foreign_kosdaq": "KOSDAQ", "kr_res_us_equity": "SPX", "tw_foreign": "TAIEX",
    "hk_southbound": "HSI", "vn_foreign": "VNINDEX", "ph_foreign": "PSEI",
    "in_fpi_equity": "NIFTY", "in_fpi_debt": "IN10", "jp_nonres_equity": "N225",
    "jp_nonres_bonds": "JP10Y", "jp_res_equity": "SPX", "jp_res_bonds": "US10Y",
}
TICKERS = dict(KOSPI="^KS11", KOSDAQ="^KQ11", TAIEX="^TWII", HSI="^HSI", SPX="^GSPC",
               NIFTY="^NSEI", N225="^N225", US10Y="^TNX", VNINDEX="^VNINDEX.VN", PSEI="PSEI.PS")
# Conservative local completion times. A finished Asian session can precede
# today's NY cutoff. US benchmarks and all FX remain on the NY17 cut.
LOCAL_CUTS = {
    "KOSPI": ("Asia/Seoul", 1600), "KOSDAQ": ("Asia/Seoul", 1600),
    "TAIEX": ("Asia/Taipei", 1400), "HSI": ("Asia/Hong_Kong", 1630),
    "N225": ("Asia/Tokyo", 1600), "JP10Y": ("Asia/Tokyo", 1100),
    "PSEI": ("Asia/Manila", 1600), "VNINDEX": ("Asia/Bangkok", 1530),
    "NIFTY": ("Asia/Kolkata", 1600), "IN10": ("Asia/Kolkata", 1730),
}
YIELDS = {"IN10", "JP10Y", "US10Y"}
# C31 estimated round trips, in percentage points or basis points for yields.
COST = dict(KOSPI=.20, KOSDAQ=.25, TAIEX=.20, HSI=.20, PSEI=.40, VNINDEX=.40, SPX=.12,
            NIFTY=.20, N225=.12, IN10=1., JP10Y=.50, US10Y=.50)
CHART = {"JP10Y": "CRV_JP_GOV_10Y", "US10Y": "CRV_US_GOV_10Y", "IN10": None, "VNINDEX": None}
H10 = {"KO": "KRW", "TA": "TWD", "IN": "INR", "JA": "JPY", "HK": "HKD"}
NY_START = "2024-03-13"
LIMIT = 100_000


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


def venue_days(src, start, stop, closed):
    """The tab's expected sessions up to, but excluding, stop."""
    calendars = build.VENUE[src][0]
    calendars = (calendars,) if isinstance(calendars, str) else calendars
    for day in build.weekdays(start, stop - timedelta(days=1)):
        if str(day) not in closed and context._open(day, *calendars):
            yield day


def join_rows(key, live, source, seed=SEED, *, closed=()):
    """Join once, before the first live date. A live gap must stay a gap."""
    if not live:
        raise ValueError("No published flows")
    rows, sources = [], []
    path = seed / (key + ".csv")
    if path.exists():
        with path.open(newline="") as stream:
            previous = None
            reader = csv.reader(stream)
            if next(reader) != ["date", "usd_mn", "known", "source"]:
                raise ValueError("Invalid seed header")
            for day, value, known, code in reader:
                if day >= live[0][0]:
                    break
                if code != previous:
                    sources.append(f"{SOURCES[code]} from {day}.")
                    previous = code
                rows.append((day, float(value) if value else None, known))
    if rows:
        # A truncated live prefix must not make the first new row consecutive
        # with an old seed row. Missing slots do not carry a flow or a price.
        src = next(s["src"] for s in build.SERIES if s["id"] == key)
        begin = date.fromisoformat(rows[-1][0]) + timedelta(days=1)
        for day in venue_days(src, begin, date.fromisoformat(live[0][0]), closed):
            rows.append((str(day), None, str(day)))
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
    """Each group holds its peak end, count, first end and last end."""
    peaks = []
    for side in (-1, 1):
        last = -length
        for end in np.flatnonzero((size[:-1] >= 2) & (np.sign(amount[:-1]) == side)):
            if end - last >= length:
                peaks.append([end, 1, end, end])
            else:
                peaks[-1][1] += 1
                peaks[-1][3] = end
                if size[end] > size[peaks[-1][0]]:
                    peaks[-1][0] = end
            last = end
    return sorted(peaks, reverse=True)


def published(src, day, report=None):
    """C31 release gates are whole dates. No same-day close is a forward entry."""
    if src == "nsdl":
        if not report or report <= day:
            raise ValueError("Missing NSDL report date")
        return report
    d = date.fromisoformat(day)
    if src == "ph":
        return str(d + timedelta(days=(4 - d.weekday()) % 7))
    if src == "ksd":
        return "2026-12-01" if day == "2026-11-26" else str(d + timedelta(days=1))
    if src == "mof":
        if d.weekday() != 5:
            raise ValueError("Expected a Saturday")
        while True:
            week = [d + timedelta(days=n) for n in range(2, 7)]
            opened = [t for t in week if context._open(t, "XJPX")]
            if len(opened) >= 4:
                return str(opened[3])
            d += timedelta(weeks=1)
    return day


def live_flows(spec, panel, state, conversion):
    """Rebuild the older USD amounts and take the tab's actual recent USD rows.

    Repeated conversions can differ near feed revisions and the rolling hourly
    boundary. The chart tail, including any holes, is authoritative throughout.
    """
    src, end = spec["src"], panel["as_of"]
    hist = panel["hist"]
    if not hist["d"] or hist["d"][-1] != end or len(hist["d"]) != len(hist["v"]):
        raise ValueError("Mismatched chart tail")
    raw = state["raw"]
    reports = {context.trade_day(r) if src == "nsdl" else r: r for r in sorted(raw[src])}
    if len(reports) != len(raw[src]):
        raise ValueError("Ambiguous trading dates")
    amounts = dict(build.to_usd(spec, raw, conversion))
    start = hist["d"][0]
    past = {d: amounts.get(r) for d, r in reports.items() if d < start}
    closed = set(state["closed_days"].get(src, ()))
    if past and not any(v is not None for v in past.values()):
        raise ValueError("Missing historical conversions")
    if past and src != "nsdl":
        # Same venue calendar as build.align, cached by venue and year.
        a, b = date.fromisoformat(min(past)), date.fromisoformat(start)
        if src == "mof":
            expected = (a + timedelta(weeks=i) for i in range((b-a).days // 7))
        else:
            expected = venue_days(src, a, b, closed)
        for day in expected:
            past.setdefault(str(day), None)
    rows = sorted(past.items()) + list(zip(hist["d"], hist["v"]))
    source = {"kospi": "KRX via Naver", "kosdaq": "KRX via Naver",
              "ksd": "Korea Securities Depository settlements via Gorapick"}.get(src, spec["source"])
    result = join_rows(spec["id"], [(d, v, published(src, d, reports.get(d))) for d, v in rows],
                       source, closed=closed)
    actual = [window(result.values, w, spec["freq"] == "weekly")[0][-1] for w in (1, panel["n_short"],
                                                                                  panel["n_mid"], panel["n_long"])]
    if [number(x, 2) for x in actual] != [panel[k] for k in ("last", "sum_short", "sum_mid", "sum_long")]:
        raise ValueError("Flow totals disagree with the live tab")
    return result


def number(x, digits=3):
    if x is None or not math.isfinite(x):
        return None
    result = round(float(x), digits)
    return int(result) if result.is_integer() else result


@dataclass
class Move:
    value: np.ndarray
    start: np.ndarray
    end: np.ndarray
    available: np.ndarray


class Tape:
    """One confidential array of dated closes. Never bridge a clock change or long gap."""

    def __init__(self, rows, kind="index", *, availability=None, breaks=()):
        if not rows:
            raise ValueError("Empty market history")
        keys = sorted(rows)
        self.days = np.array([ordinal(d) for d in keys])
        self.available = np.maximum.accumulate([ordinal((availability or {}).get(d, d)) for d in keys])
        raw = np.asarray([rows[d] for d in keys], dtype=float)
        if not np.isfinite(raw).all() or (kind != "yield" and min(raw) <= 0) or np.any(self.available < self.days):
            raise ValueError("Invalid market observation")
        self.level = raw if kind == "yield" else np.log(raw) * (-100 if kind == "fx" else 100)
        reset = np.r_[True, np.diff(self.days) > 7]
        for boundary in breaks:
            i = self.days.searchsorted(ordinal(boundary))
            if i < len(self.days):
                reset[i] = True
        self.group = reset.cumsum()
        steps = np.abs(np.diff(self.level, prepend=self.level[0]))
        # The scale at j uses 21 consecutive steps THROUGH j, preceding the window.
        valid = _rolling(~reset, 21) == 21
        floor = .25 if kind == "yield" else .05
        # A difference of two long floating-point prefix sums can change the
        # nearest match for near-identical bond moves. Sum just these 21 steps.
        trailing = np.convolve(steps, np.ones(21))[:len(steps)]
        self.scale = np.where(valid, np.maximum(floor, (trailing / 21) * 1.2533), np.nan)
        self.links = {}

    def _move(self, i, j, ok):
        valid = ok & (j > i) & (self.group[i] == self.group[j])
        return Move(np.where(valid, self.level[j] - self.level[i], np.nan), i, j, self.available[j])

    def during(self, days, begin, weekly):
        """C31 backward window. The base is the close *before* the first flow."""
        end, start = [self.days.searchsorted(d, side="right") - 1 for d in (days, begin)]
        j, i = np.maximum(end, 0), np.maximum(start, 0)
        ok = ((start >= 0) & (days - self.days[j] <= (5 if weekly else 0))
              & (begin - self.days[i] <= (5 if weekly else 3)))
        move = self._move(i, j, ok)
        return move, move.value / (self.scale[i] * np.sqrt(np.maximum(j - i, 1)))

    def after(self, known, horizon):
        entry = self.days.searchsorted(known, side="right")
        i = np.minimum(entry, len(self.days) - 1)
        j = np.minimum(entry + horizon, len(self.days) - 1)
        ok = ((entry + horizon < len(self.days)) & (self.days[i] - known <= 7)
              & (self.days[j] - self.days[i] <= math.ceil(1.7 * horizon) + 5))
        return self._move(i, j, ok)

    def disclose(self, move, k):
        """Prevent chains of event returns from revealing a daily price path.

        Share one graph across windows, matched days and lines using this tape.
        Never publish a link that would connect 21 consecutive market closes.
        Aggregate statistics still include the observation.
        """
        if k < 0 or not np.isfinite(move.value[k]):
            return None
        i, j = int(move.start[k]), int(move.end[k])
        left, right = self.links.get(i, {i}), self.links.get(j, {j})
        if left is not right:
            group = left | right
            if len(group) >= 21 and any(all(t + a in group for a in range(1, 21))
                                        for t in group if t - 1 not in group):
                return None
            for t in group:
                self.links[t] = group
        return number(move.value[k], 2)


def ordinary(amount, weekly=False):
    """C31 uses the central half of the expanding SIGNED dollar distribution."""
    seen = []
    mask = np.zeros(len(amount), dtype=bool)
    for i, value in enumerate(amount):
        if not math.isfinite(value):
            continue
        lo, hi = bisect.bisect_left(seen, value), bisect.bisect_right(seen, value)
        n = len(seen)
        mask[i] = n >= (52 if weekly else 60) and n <= 2 * (lo + hi) <= 3 * n
        seen.insert(hi, value)
    return mask


def match(gate, begin, score, amount, weekly=False):
    """C31 nearest earlier ordinary flow, with replacement. No outcomes here."""
    eligible = np.flatnonzero(ordinary(amount, weekly) & np.isfinite(score))
    dates = gate[eligible]
    bucket = np.sign(score) * ((np.abs(score) > .25).astype(int) + (np.abs(score) >= 2))
    split = ordinal("2019-01-01")
    lo = dates.searchsorted(np.maximum(gate - 1461, np.where(gate >= split, split, 0)))
    hi = dates.searchsorted(np.minimum(gate - 45, begin - 1), side="right")
    matches = np.full(len(score), -1, dtype=int)
    for i in np.flatnonzero(np.isfinite(score) & np.isfinite(amount) & (lo < hi)):
        candidates = eligible[lo[i]:hi[i]][::-1]  # prefer the most recent exact tie
        diff = np.abs(score[candidates] - score[i])
        ok = (bucket[candidates] == bucket[i]) & (diff <= .5)
        if ok.any():
            matches[i] = candidates[np.where(ok, diff, np.inf).argmin()]
    return matches


def verdict(cases, controls, cost):
    """Paired resampling of separate cases, fixed seed, 90% percentile interval."""
    if len(cases) < 10:
        return None
    delta = np.median(cases) - np.median(controls)
    if abs(delta) <= cost:
        return "none"
    rng = np.random.default_rng(20261227)
    draws = rng.integers(0, len(cases), size=(999, len(cases)))
    gaps = np.median(cases[draws], axis=1) - np.median(controls[draws], axis=1)
    low, high = np.quantile(gaps, [.05, .95])
    return "higher" if low > 0 else "lower" if high < 0 else "none"


def median(x):
    return number(np.median(x)) if len(x) else None


def frequency(mask):
    return number(100 * np.mean(mask), 2) if len(mask) else None


def anniversary(end, years):
    d = date.fromordinal(int(end))
    try:
        return d.replace(year=d.year - years).toordinal()
    except ValueError:  # 29 February
        return d.replace(year=d.year - years, day=28).toordinal()


def following(flow, gate):
    """As in C31, use the next five report periods after the publication date."""
    end = flow.days.searchsorted(gate, side="right") + 4
    j = np.minimum(end, len(flow.days) - 1)
    sums, _ = window(flow.values, 5)
    return np.where(end == j, sums[j], np.nan), flow.known[j]


class Study:
    """One flow window. Matching is frozen before any forward returns are read."""

    def __init__(self, flow, length, weekly, index, fx, cost):
        self.flow, self.length, self.cost = flow, length, cost
        self.weekly = weekly
        self.amount, self.size = window(flow.values, length, weekly)
        self.band = bands(self.amount, self.size)
        begin = np.zeros_like(flow.days)
        begin[length:] = flow.days[:-length]
        self.tapes, self.moves = {"ix": index, "fx": fx}, {}
        score = np.full(len(begin), np.nan)
        gate = flow.known
        for key, tape in self.tapes.items():
            if tape is None:
                continue
            during, z = tape.during(flow.days, begin, weekly)
            self.moves[key] = [during]
            if key == "ix":
                score = z
                # A late-published bond fixing cannot be used to find a match early.
                gate = np.maximum.accumulate(np.maximum(gate, np.where(np.isfinite(z), during.available, 0)))
        self.gate = gate
        self.pair = match(gate, begin, score, self.amount, weekly)
        for key, moves in self.moves.items():
            moves.extend(self.tapes[key].after(gate, n) for n in (2, 5))
        self.next_flow, self.flow_exit = following(flow, gate)

    def paired(self, cases, values, available):
        """Only completed pairs. Never pick a new control because an outcome is absent."""
        j = self.pair[cases]
        ok = (j >= 0) & np.isfinite(values[j]) & (available[j] < self.gate[cases])
        return cases[ok], j[ok]

    def summary(self, ends, total):
        times = separate(ends, self.length)
        # A single Friday batch must not weight the same exit five times.
        releases = times[np.r_[True, np.diff(self.gate[times]) != 0]] if len(times) else times
        row = dict(days=len(ends), share=number(100 * len(ends) / total, 3) if total else None,
                   times=len(times), verdict=None)
        for key in self.tapes:
            row[key] = []
            if key not in self.moves:
                row[key] = [[None, None, 0, None, None, 0, None] for _ in range(3)]
                continue
            for period, move in enumerate(self.moves[key]):
                v = move.value
                sample = releases if period else times
                valid = sample[np.isfinite(v[sample])]
                i, j = self.paired(valid, v, move.available)
                row[key].append([median(v[valid]), frequency(v[valid] > 0), len(valid),
                                 median(v[j]), frequency(v[j] > 0), len(j), median(v[i])])
                if key == "ix" and period == 2:
                    row["verdict"] = verdict(v[i], v[j], self.cost)
        f = self.next_flow
        valid = releases[np.isfinite(f[releases]) & (self.amount[releases] != 0)]
        i, j = self.paired(valid, f, self.flow_exit)
        row["same"] = [len(valid), frequency(f[valid] * self.amount[valid] > 0),
                       len(j), frequency(f[j] * self.amount[i] > 0)]
        return row

    def table(self, start):
        amount = self.amount
        pct, n = percentile(self.size, amount, start)
        dollar_pct, dollar_n = percentile(amount, amount, start)
        ends = np.flatnonzero(np.isfinite(amount[start:-1])) + start
        return dict(first=iso(self.flow.days[start]), pct=pct, n=n, dollar_pct=dollar_pct, dollar_n=dollar_n,
                    b=[self.summary(ends[self.band[ends] == b], len(ends)) for b in range(10)],
                    all=self.summary(ends, len(ends)))

    def event(self, peak, count, first, last):
        """Dates 0–1 identify the peak window. Overlaps also carry the full span."""
        days = self.flow.days
        j = self.pair[peak]
        actual, matched, marks = [], [], []
        for key, tape in self.tapes.items():
            if tape is None:
                actual.extend([None] * 3)
                matched.extend([None] * 2)
                marks.append(None)
                continue
            moves = self.moves[key]
            actual.extend(tape.disclose(m, peak) for m in moves)
            matched.extend(tape.disclose(m, j) if j >= 0 and m.available[j] < self.gate[peak] else None
                           for m in moves[1:])
            mark = tape.days[moves[0].end[peak]]
            marks.append(iso(mark) if self.weekly and 0 < days[peak] - mark <= 5 else None)
        event = [iso(days[peak]), iso(days[peak-self.length+1]), number(self.amount[peak], 2),
                 number(self.size[peak], 4), count, *actual, iso(days[j]) if j >= 0 else None, *matched]
        if count > 1:
            return event + marks + [iso(days[first - self.length + 1]), iso(days[last])]
        return event + marks if any(marks) else event

    def payload(self):
        days = self.flow.days
        looks, cache = {}, {}
        for label, years in LOOKBACKS.items():
            start = days.searchsorted(anniversary(days[-1], years)) if years else 0
            if start not in cache:
                cache[start] = self.table(start)
            looks[label] = cache[start]
        # If a dense run needs a break for price privacy, retain its biggest peaks first.
        peaks = sorted(episodes(self.amount, self.size, self.length), key=lambda t: -self.size[t[0]])
        events = sorted((self.event(*group) for group in peaks), reverse=True)
        during = [t.disclose(self.moves[k][0], len(days) - 1) if t and np.isfinite(self.amount[-1]) else None
                  for k, t in self.tapes.items()]
        return dict(sum=number(self.amount[-1], 2), size=number(self.size[-1], 6),
                    band=int(self.band[-1]) if self.band[-1] >= 0 else None, looks=looks, events=events, during=during)


def detail(spec, flow, index, fx, price_notes=(), *, studies=None):
    key, ccy = spec["id"], spec["ccy"]
    ref = REFERENCE[key]
    weekly = spec["freq"] == "weekly"
    doc = dict(version=1, id=key, as_of=iso(flow.days[-1]), known=iso(flow.known[-1]), first=iso(flow.days[0]),
               gaps=int(np.sum(~np.isfinite(flow.values))), sources=flow.sources + list(price_notes),
               index=ref, unit="bp" if ref in YIELDS else "%", fx=ccy,
               index_first=iso(index.days[0]) if index else None, noon_first=None, ny_first=None,
               chart=dict(index=CHART.get(ref, ref), fx=None if ccy == "VND" else "USD" + ccy), windows={})
    if fx:
        split = fx.days.searchsorted(ordinal(NY_START))
        if split:
            doc["noon_first"] = iso(fx.days[0])
        if split < len(fx.days):
            doc["ny_first"] = iso(fx.days[split])
    for n in reversed(WINDOWS[spec["freq"]]):
        study = Study(flow, n, weekly, index, fx, COST[ref])
        doc["windows"][str(n)] = study.payload()
        if studies is not None:
            studies.append(study)
    return doc


def rank(doc):
    return dict(as_of=doc["as_of"], first=doc["first"], windows={n: dict(sum=w["sum"], size=w["size"],
                pct={label: look["pct"] for label, look in w["looks"].items()}) for n, w in doc["windows"].items()})


def json_bytes(obj):
    return json.dumps(obj, ensure_ascii=False, allow_nan=False, separators=(",", ":")).encode()


def encode(doc):
    data = json_bytes(doc)
    if len(data) > 26_000:
        packed = base64.b64encode(gzip.compress(data, compresslevel=9, mtime=0)).decode("ascii")
        data = json_bytes(dict(version=1, id=doc["id"], as_of=doc["as_of"], gzip=packed))
    if len(data) > LIMIT:
        raise ValueError("Flow history exceeds 100 KB")
    return data


# Public downloads only. No quote cache, no price logging, no shipping raw arrays.
def fetch(url, limit=12_000_000, headers=None, alternate=None):
    """One retry for transport failures or a transient server error."""
    for attempt in range(2):
        try:
            with requests.get(alternate if attempt and alternate else url, headers=headers or sources.UA,
                              stream=True, allow_redirects=False, timeout=(4, 12)) as response:
                if response.status_code in (500, 502, 503, 504) and not attempt:
                    continue
                if response.status_code != 200:
                    raise ValueError("Market source unavailable")
                data = bytearray()
                for part in response.iter_content(64 * 1024):
                    data.extend(part)
                    if len(data) > limit:
                        raise ValueError("Oversized response")
                return bytes(data)
        except (requests.Timeout, requests.ConnectionError, requests.exceptions.ChunkedEncodingError):
            if attempt:
                raise


def yahoo(symbol, cut, hourly=False):
    end = int(datetime.combine(cut + timedelta(days=1), datetime.min.time(), timezone.utc).timestamp())
    query = "interval=1h&range=729d" if hourly else f"interval=1d&period1=946684800&period2={end}"
    if hourly and symbol.endswith("=X"):
        query = "range=730d&interval=60m"  # Same translation history as the tab and C31.
    base = "https://query1.finance.yahoo.com/v8/finance/chart/"
    url = base + quote(symbol, safe="=") + "?" + query
    alternate = base + "USD" + symbol + "?" + query if symbol in build.FX_SYM.values() else None
    result = json.loads(fetch(url, alternate=alternate))["chart"]["result"][0]
    meta = result["meta"]
    aliases = {symbol, "USD" + symbol} if symbol.endswith("=X") else {symbol}
    intervals = ("1h", "60m") if hourly else ("1d",)
    if meta["symbol"] not in aliases or meta["dataGranularity"] not in intervals:
        raise ValueError("Unexpected instrument or interval")
    return result


# The two cash indices lack a full-length daily feed. Keep C31's pinned
# archives and extend only beyond their last date, using the final local bar.
ARCHIVES = {
    "PSEI": "https://raw.githubusercontent.com/alhtb/Stock-Market-Wizard/bc61ecd94cff3fa62d160edf8258bf1c9ef8f96c/data/PSEi.csv",
    "VNINDEX": "https://raw.githubusercontent.com/Nguyentandat29112005/VNINDEX/51f36b63153805b144ade73af89e503cd2dc27fe/DuLieuLichSu%20VN%20Index%20-%20Ngay.csv",
    "IN10": "https://raw.githubusercontent.com/aswinv90/indian-market-historical-data/c9df03b57263497ff7125e2aa8f61a7a27e457fb/data/MACRO/in10y_bond_yield.csv",
}
RBI = "https://raw.githubusercontent.com/indiamacrofinance/indiamacrofinance/main/data/"
MOF = "https://www.mof.go.jp/english/policy/jgbs/reference/interest_rate/"
JGB_EARLY = "https://raw.githubusercontent.com/DarshitSarda/Global_Macro_Pulse/72e82880e2f2bcba8a46f4c1befe9dff2f46251a/rates/GJGB10_Index.xlsx"
JGB_CASH = {
    "2006-02-07": "https://raw.githubusercontent.com/detsubh/tail-risk-intercon/837c4324202d56de2c185bc655ef9ac1747eeac7/Japan%2010-Year%20Bond%20Yield%20Historical%20Data.csv",
    "2023-11-01": "https://raw.githubusercontent.com/conquerv0/PortfolioAgent/bd5433a6e403572a9f457c5306a1f809c5c7bfac/data/Government%20Bond%20Yield%20Data/Japan%2010-Year%20Bond%20Yield%20Historical%20Data.csv",
}
JGB_OFFICIAL = "2025-03-31"


def records(url, japanese=False):
    text = fetch(url).decode("cp932" if japanese else "utf-8-sig")
    lines = io.StringIO(text)
    if japanese:
        next(lines)
    return csv.DictReader(lines)


def japan_archive(calendar):
    """Use C31's contemporary JGB benchmarks on the ministry's session dates."""
    import openpyxl
    book = openpyxl.load_workbook(io.BytesIO(fetch(JGB_EARLY)), read_only=True, data_only=True)
    try:
        source = book.active.iter_rows(max_col=2, values_only=True)
        if next(source)[1] != "GJGB10 Index":
            raise ValueError("Unexpected JGB series")
        rows = {}
        for d, v in source:
            if isinstance(d, datetime) and v is not None:
                day = str(d.date())
                if day in calendar and day < min(JGB_CASH):
                    rows[day] = round(float(v) * 100, 7)
    finally:
        book.close()
    for start, end in pairwise([*JGB_CASH, JGB_OFFICIAL]):
        cash = {}
        for r in records(JGB_CASH[start]):
            day = str(datetime.strptime(r["Date"], "%m/%d/%Y").date())
            if start <= day < end and day in calendar:
                cash[day] = r
        previous = None
        for day, r in sorted(cash.items()):
            value = round(float(r["Price"]) * 100, 7)
            if r["High"] != r["Low"] or value != previous:
                rows[day] = value
            previous = value
    return rows


def japan_yield(cut):
    rows, releases, calendar = {}, {}, set()
    for file in ("historical/jgbcme_all.csv", "jgbcme.csv"):
        for r in records(MOF + file, japanese=True):
            if not re.fullmatch(r"\d{4}/\d{1,2}/\d{1,2}", r["Date"]) or r["10Y"] in ("", "-"):
                continue
            d = datetime.strptime(r["Date"], "%Y/%m/%d").date()
            if d.year < 2000 or d >= cut:
                continue
            if str(d) < JGB_OFFICIAL:
                calendar.add(str(d))
                continue
            # MoF constant maturity is released the following Tokyo banking day.
            release = d + timedelta(days=1)
            while not context._open(release, "XJPX"):
                release += timedelta(days=1)
            if release <= cut:
                rows[str(d)] = round(float(r["10Y"]) * 100, 7)
                releases[str(d)] = str(release)
    rows.update(japan_archive(calendar))
    return Tape(rows, "yield", availability=releases, breaks=[*JGB_CASH, JGB_OFFICIAL])


def india_yield(cut):
    rows, releases = {}, {}
    for r in records(ARCHIVES["IN10"]):
        d = date.fromisoformat(r["Date"])
        if d <= cut and context._open(d, "XNSE"):
            rows[str(d)] = round(float(r["Close"]) * 100, 5)
    last = max(rows)
    revisions = list(records(RBI + "revisions/gsec_10y_yield.csv"))
    for r in records(RBI + "series/gsec_10y_yield.csv"):
        day, vintage, value = r["period"], r["vintage"], r["value"]
        if day <= last or day >= str(cut):
            continue
        if not r["note"].startswith("benchmark "):
            raise ValueError("Unexpected India rate series")
        for rev in reversed(revisions):
            if rev["period"] != day:
                continue
            if vintage != rev["new_vintage"] or float(rev["new_value"]) != float(value):
                raise ValueError("Unknown India rate vintage")
            # A superseded date before the trade is not a usable first print.
            if day < rev["old_vintage"] < vintage:
                vintage, value = rev["old_vintage"], rev["old_value"]
        if day < vintage <= str(cut):
            rows[day] = round(float(value) * 100, 5)
            releases[day] = vintage
    return Tape(rows, "yield", availability=releases, breaks=[min(releases)] if releases else [])


def index_tape(name, cut):
    if name == "JP10Y":
        return japan_yield(cut)
    if name == "IN10":
        return india_yield(cut)
    hourly = name in ARCHIVES
    data = yahoo(TICKERS[name], cut, hourly)
    if data["meta"]["instrumentType"] != "INDEX":
        raise ValueError("Expected a cash index")
    tz = ZoneInfo(data["meta"]["exchangeTimezoneName"])
    if name in LOCAL_CUTS and tz.key != LOCAL_CUTS[name][0]:
        raise ValueError("Unexpected venue clock")
    q = data["indicators"]["quote"][0]
    rows, breaks = {}, []
    if hourly:
        fmt = "%m/%d/%Y" if name == "PSEI" else "%Y-%m-%d"
        archive = {datetime.strptime(r["Date"], fmt).date(): r for r in records(ARCHIVES[name])}
        for d, r in sorted(archive.items()):
            if d <= cut and d.weekday() < 5:
                close = float(r["Price"].replace(",", ""))
                if rows and r["High"] == r["Low"] and close == rows[next(reversed(rows))]:
                    continue  # holiday carry in the archive
                rows[str(d)] = close
        last = max(rows)
    for i, stamp in enumerate(data["timestamp"]):
        local = datetime.fromtimestamp(stamp, tz)
        day = local.date()
        close = q["close"][i]
        if day > cut or day.weekday() >= 5 or close is None:
            continue
        value = round(close * 100, 4) if name in YIELDS else close
        if hourly:
            if str(day) <= last or (local.hour, local.minute) != (14, 30 if name == "PSEI" else 0):
                continue
            if not breaks:
                breaks.append(str(day))
        elif (rows and not q["volume"][i] and q["high"][i] == q["low"][i]
              and value == rows[next(reversed(rows))]):
            continue
        if str(day) in rows:
            raise ValueError("Duplicate index session")
        rows[str(day)] = value
    return Tape(rows, "yield" if name in YIELDS else "index", breaks=breaks)


def noon_rates():
    """Fed H.10 noon New York. Other fixes cannot stand in for an absent currency."""
    data = fetch("https://www.federalreserve.gov/datadownload/Output.aspx?rel=H10&filetype=zip")
    result = {}
    with ZipFile(io.BytesIO(data)) as archive, archive.open("H10_data.xml") as xml:
        for _, node in ET.iterparse(xml):
            if not node.tag.endswith("}Series"):
                continue
            key = node.get("SERIES_NAME", "").removeprefix("RXI_N.B.")
            if key in H10:
                result[H10[key]] = {o.get("TIME_PERIOD"): float(o.get("OBS_VALUE")) for o in node
                                    if o.tag.endswith("}Obs") and o.get("OBS_STATUS") == "A"
                                    and "2000-01-01" <= o.get("TIME_PERIOD") < NY_START}
            node.clear()
    return result


def fx_inputs(ccy, now):
    """Daily opens may translate a flow. Only completed intraday quotes give NY moves."""
    symbol = build.FX_SYM[ccy]
    cut = now.date()
    hourly = yahoo(symbol, cut, hourly=True)
    daily = yahoo(symbol, cut)
    native = sources.completed_fx({"indicators": {"quote": [{}]}}, hourly, now, require_hourly=True)
    rates = sources.completed_fx(daily, hourly, now, require_hourly=True)
    conversion = {d: v for d, v in rates.items() if d[5:] not in ("01-01", "12-25")}
    ny = {d: v for d, v in native.items() if d >= NY_START and d in conversion}
    if not ny:
        raise ValueError("Missing New York closes")
    return conversion, ny


def currency_tape(noon, ny):
    available = {d: iso(ordinal(d) + 14) for d in noon}
    return Tape({**noon, **ny}, "fx", availability=available, breaks=[NY_START])


def price_cut(now, market=None):
    zone, cutoff = LOCAL_CUTS.get(market, ("America/New_York", 1700))
    local = now.astimezone(ZoneInfo(zone))
    return local.date() - timedelta(days=int(local.hour * 100 + local.minute < cutoff))



def bid_closes(ccy, now):
    """C31 uses completed Dukascopy bid bars for HKD and JPY."""
    end = datetime.combine(price_cut(now) + timedelta(days=1), datetime.min.time(), timezone.utc)
    query = urlencode(dict(path="chart/json3", instrument="USD/" + ccy, offer_side="BID", interval="1HOUR",
                           time_direction="P", last_update=int(end.timestamp()) * 1000, limit=30000,
                           splits="true", stocks="true", jsonp="a45"))
    origin = "https://freeserv.dukascopy.com/"
    data = fetch(origin + "2.0/index.php?" + query, headers={**sources.UA, "Referer": origin}).strip()
    if not (data.startswith(b"a45(") and data.endswith(b");")):
        raise ValueError("Unexpected hourly response")
    bars = [(r[0] // 1000, r[4]) for r in json.loads(data[4:-2]) if len(r) == 6 and r[5] > 0]
    hourly = {"timestamp": [t for t, _ in bars], "indicators": {"quote": [{"close": [c for _, c in bars]}]}}
    rates = sources.completed_fx({"indicators": {"quote": [{}]}}, hourly, now, require_hourly=True)
    return {d: v for d, v in rates.items() if d >= NY_START and d[5:] not in ("01-01", "12-25")}


@dataclass
class Markets:
    conversions: dict
    indices: dict
    currencies: dict
    fx_sources: dict


def load_markets(now):
    """Fetch each series once. Sharing tapes also shares the disclosure guard."""
    cut = price_cut(now)
    ccys = sorted({s["ccy"] for s in build.SERIES})
    jobs, results = {}, {}
    with ThreadPoolExecutor(max_workers=6) as pool:
        jobs[pool.submit(noon_rates)] = "noon"
        for ccy in ccys:
            jobs[pool.submit(fx_inputs, ccy, now)] = ccy
        for name in sorted(set(REFERENCE.values())):
            jobs[pool.submit(index_tape, name, price_cut(now, name))] = name
        for job in as_completed(jobs):
            try:
                results[jobs[job]] = job.result()
            except Exception as exc:
                print(f"History source unavailable for {jobs[job]} ({type(exc).__name__})")
    indices, currencies, conversions, providers = {}, {}, {}, {}
    recent = (cut - timedelta(days=12)).isoformat()
    for name in set(REFERENCE.values()):
        tape = results.get(name)
        if tape and iso(tape.days[-1]) >= recent:
            indices[name] = tape
    for ccy in ccys:
        conversion, ny = results.get(ccy, ({}, {}))
        conversions[ccy] = conversion
        noon = results.get("noon", {}).get(ccy, {})
        provider = "Yahoo Finance"
        if ccy in ("HKD", "JPY"):
            try:
                bids = bid_closes(ccy, now)
                if bids and max(bids) >= max(ny, default=recent) and min(bids) <= min(ny, default=NY_START):
                    ny, provider = bids, "Dukascopy bids"
            except Exception:
                pass  # Same NY clock from Yahoo. Label the source on the sheet.
        if ny and max(ny) >= recent and (noon or ccy not in H10.values()):
            try:
                currencies[ccy] = currency_tape(noon, ny)
            except ValueError:
                print(f"Invalid currency history for {ccy}")
                continue
            providers[ccy] = ("Federal Reserve H.10, then " if noon else "") + provider + "."
    return Markets(conversions, indices, currencies, providers)


def market_notes(spec, markets):
    name, ccy = REFERENCE[spec["id"]], spec["ccy"]
    source = {
        "PSEI": "PSEi cash archive and Yahoo Finance",
        "VNINDEX": "VN-Index cash archive and Yahoo Finance",
        "JP10Y": "GJGB10, cash benchmarks from 7 Feb 2006 and MoF constant maturity from 31 Mar 2025",
        "IN10": "Indian market archive and RBI via India Macro Finance",
        "US10Y": "Yahoo Finance, Cboe 10-year yield",
    }.get(name, "Yahoo Finance")
    notes = []
    if spec["src"] in ("kospi", "kosdaq"):
        notes.append("Includes Nextrade from 4 Mar 2025.")
    elif spec["src"] == "ksd":
        notes.append("All US stocks to 16 Nov 2026, top 50 thereafter. 26 Nov is a monthly residual.")
    elif spec["src"] == "mof" and spec["id"].startswith("jp_res_"):
        notes.append("US market proxy. This report does not give destinations or hedge ratios.")
    if name in markets.indices:
        notes.append(f"{name} from {source} through {iso(markets.indices[name].days[-1])}.")
    else:
        notes.append(f"{name} moves unavailable.")
    if ccy in markets.currencies:
        notes.append(f"{ccy} through {iso(markets.currencies[ccy].days[-1])} via {markets.fx_sources[ccy]}")
    else:
        notes.append(f"{ccy} moves unavailable.")
    return notes


def history_for(spec, panel, state, markets, *, studies=None):
    flow = live_flows(spec, panel, state, markets.conversions)
    index = markets.indices.get(REFERENCE[spec["id"]])
    fx = markets.currencies.get(spec["ccy"])
    return detail(spec, flow, index, fx, market_notes(spec, markets), studies=studies)


def filenames():
    yield "flows_rank.json"
    for key in REFERENCE:
        yield f"flows_history/{key}.json"


def replace(path, data):
    """The job may hit its time limit during any line. Never expose a partial JSON."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
        tmp.write(data)
    Path(tmp.name).replace(path)


def previous(name, git):
    if git:
        return subprocess.check_output(["git", "show", "FETCH_HEAD:" + name], stderr=subprocess.DEVNULL, timeout=3)
    return fetch(build.PREV_URL.rsplit("/", 1)[0] + "/" + name, limit=LIMIT)


def restore(out, git):
    """Recover only our named public files before doing any price work."""
    def one(name):
        try:
            data = previous(name, git)
            if len(data) > LIMIT:
                return
            payload = json.loads(data)
            if payload.get("version") != 1:
                return
            if name == "flows_rank.json":
                if not isinstance(payload.get("lines"), dict):
                    return
            elif payload.get("id") != Path(name).stem or not ordinal(payload["as_of"]):
                return
            replace(out / name, data)
        except Exception:
            # Normal on the first deployment, or for a line that never built.
            return
    with ThreadPoolExecutor(max_workers=6) as pool:
        list(pool.map(one, filenames()))


def clear_scan(out):
    """The scanner has no carry. Leave the dated history independent of it."""
    for name in ("flows_scan.json", "flows_scan.txt"):
        try:
            (out / name).unlink(missing_ok=True)
        except OSError as exc:
            print(f"Could not clear {name} ({type(exc).__name__})")


def publish(out, edition, state, markets):
    """Errors are local. An old detail keeps its date, even when today's rank is usable."""
    clear_scan(out)
    studies = {}
    path = out / "flows_rank.json"
    ranks = json.loads(path.read_bytes())["lines"] if path.exists() else {}
    panels = {r["id"]: r for r in edition["series"]}
    for spec in build.SERIES:
        key, ccy = spec["id"], spec["ccy"]
        panel = panels.get(key)
        if not panel or panel.get("error"):
            continue
        try:
            target = out / "flows_history" / (key + ".json")
            windows = []
            doc = history_for(spec, panel, state, markets, studies=windows)
            complete = REFERENCE[key] in markets.indices and ccy in markets.currencies
            if complete or not target.exists():
                replace(target, encode(doc))
            else:
                print(f"Keeping the dated history for {key} because market data is incomplete")
            ranks[key] = rank(doc)
            # Checkpoint the small index as we go in case the runner times out.
            replace(path, json_bytes(dict(version=1, lines=ranks)))
            studies[key] = windows
        except Exception as exc:
            print(f"Keeping prior history for {key} ({type(exc).__name__})")

    # Optional, current-edition only. All history checkpoints are complete
    # before importing the scanner. Never carry either file from a prior run.
    try:
        if not any(s.moves for windows in studies.values() for s in windows):
            return
        from . import scan
        doc = scan.make_scan(edition, studies)
        blob = scan.encode(doc)
        replace(out / "flows_scan.txt", scan.writer_text(doc).encode())
        replace(out / "flows_scan.json", blob)
    except Exception as exc:
        clear_scan(out)
        print(f"Asia flows scanner unavailable ({type(exc).__name__})")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=Path("out"))
    parser.add_argument("--carry", choices=("git", "public"), help="restore the last public supplement first")
    args = parser.parse_args()
    started = time.monotonic()
    # Clear even if validation, carry recovery or market loading stops early.
    clear_scan(args.out)
    if args.carry:
        restore(args.out, args.carry == "git")
    edition = json.loads((args.out / "asiaflows.json").read_bytes())
    state = build._parse_previous((args.out / "asiaflows_state.json").read_bytes())
    if edition["built_at"] != state["built_at"]:
        raise ValueError("Mismatched editions")
    markets = load_markets(datetime.fromisoformat(edition["built_at"]))
    publish(args.out, edition, state, markets)
    print(f"Asia flow histories finished in {time.monotonic() - started:.1f}s")


if __name__ == "__main__":
    main()
