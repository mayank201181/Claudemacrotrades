"""Descriptive C23 card panels. The pure daily core is in stay.py.

Only completed historical episodes enter these lists. No raw series is
written. The daily entry and the later retrospective end are separate dates.
"""
from __future__ import annotations

from bisect import bisect_left
from collections import Counter
import csv
from dataclasses import dataclass
from math import ceil, sqrt
from pathlib import Path
from statistics import StatisticsError, correlation
from sys import intern

import numpy as np

import stay
import roll_cards

OUT = Path(__file__).resolve().parents[1]
CUT = "2026-12-24"
FUTURES = {"SILVER_FUT", "GOLD_FUT", "COPPER", "WTI", "BRENT", "NATGAS"}
REGIME = ("vix", "dollar", "dxy", "curve_level", "curve_slope")
FIELDS = (REGIME + tuple(k + "_date" for k in REGIME) + ("curve_base_date",) +
          tuple(k + "_source" for k in REGIME))
MISSING = dict(vix="no VIX reading", dollar="no dollar reading", dxy="no DXY reading",
               curve_level="no curve reading",
               curve_slope="no curve slope reading")
H = (2, 5, 10, 20)
OFF = 2  # first-hit path unavailable


def records(path):
    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


@dataclass
class RegimeRows:
    """One tuple per actual close. Create labelled dictionaries only for published cases."""
    labels: list

    def __getitem__(self, i):
        return dict(zip(FIELDS, self.labels[i]))

    def __len__(self):
        return len(self.labels)


def _regimes(path, days):
    states = []
    with path.open(encoding="utf-8", newline="") as f:
        for day, row in zip(days, csv.DictReader(f), strict=True):
            if (row["date"] != day or any((row[k + "_date"] or "") > day for k in REGIME)
                    or (row["curve_base_date"] or "") > day):
                raise ValueError(f"{path.name}: regime dates do not match market cut")
            states.append(tuple(intern(row[k]) if row[k] else MISSING.get(k) for k in FIELDS))
    return RegimeRows(states)


def _measurements(close, value, unit, future, blocks):
    """All dates use their own known scale. No horizon wraps the sample."""
    v = np.asarray(value, dtype=float)
    blocks = np.asarray(blocks, dtype=np.int32)
    n = len(v)
    divisor = np.ones(n) if unit == "bp" else np.abs(np.asarray(close) if future else v) / 100
    divisor[divisor == 0] = np.nan
    changes = np.diff(v)
    sd = np.full(n, np.nan)
    sd[60:] = np.lib.stride_tricks.sliding_window_view(changes, 60).std(axis=1, ddof=1)
    sd[sd <= 0] = np.nan
    sd[60:][blocks[60:] != blocks[:-60]] = np.nan
    move, sigma, hits = {}, {}, {}
    for h in H:
        moves = np.full(n, np.nan)
        block = np.lib.stride_tricks.sliding_window_view(v, h+1)
        complete = np.isfinite(block).all(axis=1) & (blocks[h:] == blocks[:-h])
        moves[:-h] = np.where(complete, v[h:] - v[:-h], np.nan)
        move[h] = moves / divisor
        sigma[h] = moves / (sd * sqrt(h))
    for h in (10, 60):
        path = np.lib.stride_tricks.sliding_window_view(v[1:], h) - v[:-h, None]
        distance = sd[:-h, None] * sqrt(10)
        ok = np.isfinite(path).all(axis=1) & np.isfinite(distance[:, 0]) & (blocks[h:] == blocks[:-h])
        touch = np.abs(path) >= distance
        first = path[np.arange(len(path)), touch.argmax(axis=1)]
        hits[h] = np.full(n, OFF, dtype=np.int8)
        hits[h][:-h] = np.where(ok, np.where(touch.any(axis=1), np.sign(first), 0), OFF)
    return move, sigma, hits, divisor


@dataclass
class Tape:
    market: str
    meta: dict
    unit: str
    facts: dict
    states: dict
    days: list
    close: list
    values: list
    regimes: RegimeRows
    paired: dict
    move: dict
    sigma: dict
    hits: dict
    divisor: np.ndarray
    block: str
    segments: list
    blocks: list
    proxy: list
    atr_method: str
    adjusted: Tape | None = None
    brent_dates: tuple = ()

    def sample(self, since):
        start = bisect_left(self.days, since) if since else 0
        return self.days[start], list(dict.fromkeys(self.segments[start:]))

    def idx(self, day):
        i = bisect_left(self.days, day)
        if i >= len(self.days) or self.days[i] != day:
            raise ValueError(f"{self.market} missing date {day}")
        return i

    def native(self, i, j):
        if self.blocks[i] != self.blocks[j] or any(v is None for v in self.values[min(i,j):max(i,j)+1]):
            return np.nan
        return (self.values[j] - self.values[i]) / self.divisor[i]


def read_tapes(work):
    """One pass through market tapes and the day's release-aligned regimes."""
    work, out = Path(work), {}
    for meta in records(OUT / "data_sources.csv"):
        if meta["status"] not in ("use", "range_only"):
            continue
        market = meta["market"]
        bars = records(work / "bars" / f"{market}.csv")
        if (bars[-1]["date"] != meta["end"] or meta["end"] > CUT or len(bars) != int(meta["n"])
                or bars[0]["date"] != meta["start"] or market in out):
            raise ValueError(f"{market} inconsistent bars and receipt")
        atr_rows = records(work / "atr" / f"{market}.csv")
        if len(atr_rows) != len(bars) or any(a["date"] != b["date"] for a, b in zip(atr_rows, bars)):
            raise ValueError(f"{market} ATR dates differ from close dates")
        segments = [b["segment"] for b in bars]
        proxy = [a["is_proxy"] in ("1", "1.0", "True") for a in atr_rows]
        atr = [a["atr"] for a in atr_rows]
        facts, states, days, close, values = stay._study(
            [(b["date"], b["close"]) for b in bars], CUT,
            [b["high"] for b in bars], [b["low"] for b in bars],
            [b["value"] if meta["status"] == "use" else None for b in bars],
            segments, atr, proxy)
        blocks, _ = stay.boundaries(days, segments)
        regimes = _regimes(work / "regimes" / f"{market}.csv", days)
        unit = "bp" if meta["unit"] == "bp" else "%"
        move, sigma, hits, divisor = _measurements(close, values, unit, market in FUTURES, blocks)
        stop = bisect_left(days, CUT)
        paired = {(days[i-1], days[i]): values[i] - values[i-1]
                  for i in range(max(1, stop-756), stop)
                  if values[i] is not None and values[i-1] is not None and blocks[i] == blocks[i-1]}
        out[market] = Tape(market, meta, unit, facts, states, days, close, values, regimes,
                           paired, move, sigma, hits, divisor, bars[-1].get("clock") or meta["session"],
                           segments, blocks, proxy, atr_rows[-1]["method"])
        roll_cards.prepare(out[market], bars)
    return out


def _numeric(x):
    return float(x) if np.isfinite(x) else None


def annotate(tape, case):
    """Attach exact endpoint dates, signed native moves and both regime cuts."""
    start, entry = tape.idx(case["start"]), case["entry"]
    i = tape.idx(entry) if entry else None
    result = dict(case, unit=tape.unit, source=tape.segments[start],
                  start_regime={k: tape.regimes[start][k] for k in REGIME},
                  regime=tape.regimes[i] if i is not None else None)
    result["moves"] = {str(h): _numeric(tape.move[h][i]) if i is not None else None for h in H}
    result["move_dates"] = {str(h): tape.days[i+h] if i is not None and i+h < len(tape.days) and tape.blocks[i] == tape.blocks[i+h] else None
                            for h in H}
    if i is None:
        # A shorter episode has no N-entry. Make the fallback explicitly ex post.
        end = tape.idx(case["end"])
        c = tape.idx(case["confirmed_on"])
        result["last_inside_regime"] = tape.regimes[end]
        result["confirmation_regime"] = tape.regimes[c]
        result["from_last_inside_ex_post"] = {str(h): _numeric(tape.move[h][end]) for h in H}
        result["from_third_outside"] = {str(h): _numeric(tape.move[h][c]) for h in H}
    roll_cards.annotate(tape, result, i)
    return result


def _case(tape, key, side, age, run):
    flags = tape.states[key][0]
    case = stay.occurrence(tape.days, tape.close, tape.values, side, flags, run, age,
                           tape.blocks, tape.proxy if key[1] else None)
    return dict(market=tape.market, **annotate(tape, case))


def same_class(tapes, own):
    return [tp for tp in tapes.values() if tp.meta["asset_class"] == own.meta["asset_class"]
            and tp.unit == own.unit]


def neighbors(tapes, own):
    """Closest historical co-movers. Use both dates to match across holidays."""
    result = []
    for peer in same_class(tapes, own):
        if peer.market == own.market:
            continue
        dates = sorted(own.paired.keys() & peer.paired.keys())
        if len(dates) < 252:
            continue
        try:
            rho = correlation([own.paired[d] for d in dates], [peer.paired[d] for d in dates])
        except StatisticsError:
            continue
        if rho > 0:
            result.append((rho, peer.market, len(dates)))
    return sorted(result, key=lambda r: (-r[0], r[1]))


def relatives(tapes, ranked, key, side, age, since=None):
    """At most one case for each distinct qualifying relative."""
    s = 1 if side == "low" else -1
    found = []
    for rho, market, n in ranked:
        tp = tapes[market]
        runs = tp.states[key][1][s]
        record = next((r for r in reversed(runs) if r[2] is not None and r[1] - r[0] + 1 >= age
                       and (not since or tp.days[r[0]] >= since)), None)
        if record is None:
            continue
        found.append(dict(correlation=rho, aligned_changes=n, **_case(tp, key, s, age, record)))
        if len(found) == 5:
            break
    return found


def past(tape, key, side, age, since=None):
    """Historical card list for either date range, including unequal-age fallback."""
    s = 1 if side == "low" else -1
    completed = [r for r in tape.states[key][1][s]
                 if r[2] is not None and (not since or tape.days[r[0]] >= since)]
    reached = [r for r in completed if r[1] - r[0] + 1 >= age]
    show = reached or sorted(completed, key=lambda r: (r[0] - r[1], -r[0]))[:5]
    cases = [_case(tape, key, s, age, r) for r in show]
    return cases, "reached_age" if reached else "five_longest"


def _summary(x, side):
    """Signed in the quotation. The worst continuation after a high is a rise."""
    valid = x[np.isfinite(x)]
    if not len(valid):
        return dict(median=None, mean=None, worst=None, n=0)
    return dict(median=float(np.median(valid)), mean=float(valid.mean()),
                worst=float(valid.min() if side == 1 else valid.max()), n=len(valid))


def _tail(x, side):
    ordered = np.sort(x[np.isfinite(x)] * side)
    size = ceil(len(ordered) * .1)
    return float(ordered[:size].mean() * side) if size else None


def _paths(rows, side, at):
    return {str(h): _summary(np.asarray([tp.move[h][i] for tp, i in rows[at]], dtype=float), side)
            for h in H}


def _rate(k, n):
    return k / n if n else None


def _binary(yes):
    return dict(n=len(yes), count=int(sum(yes)), share=_rate(int(sum(yes)), len(yes)))


def _first(reached, h, side):
    hits = [int(t.hits[h][i]) for t, i in reached if t.hits[h][i] != OFF]
    return dict(n=len(hits), bounce_first=_rate(hits.count(side), len(hits)),
                continuation_first=_rate(hits.count(-side), len(hits)),
                neither=_rate(hits.count(0), len(hits)))


def _monthly(anchors):
    counts = Counter(t.days[i][:7] for t, i in anchors)
    return dict(months=len(counts), effective_n=(len(anchors)**2 / sum(c*c for c in counts.values())
                                                  if counts else 0))


def _odds(reached, side):
    """Conditional on reaching the age. Shorter stays cannot enter these odds."""
    result = {}
    for h in H:
        x = np.asarray([tp.move[h][i] for tp, i in reached], dtype=float)
        z = np.asarray([tp.sigma[h][i] for tp, i in reached], dtype=float)
        comparable = np.isfinite(x) & np.isfinite(z)
        x, z = x[comparable], z[comparable]
        n = len(x)
        bounce, go = side * x > 0, side * x < 0
        result[str(h)] = dict(
            n=n, bounce_share=_rate(int(bounce.sum()), n), continuation_share=_rate(int(go.sum()), n),
            flat_share=_rate(int((x == 0).sum()), n),
            bounce=_summary(x[bounce], side), continuation=_summary(x[go], side),
            bounce_sigma=_summary(z[bounce], side), continuation_sigma=_summary(z[go], side),
            mean=float(x.mean()) if n else None, mean_sigma=float(z.mean()) if n else None,
            worst_tenth_mean=_tail(x, side), worst_tenth_mean_sigma=_tail(z, side))
    for h in (10, 60):
        result[f"first_hit_{h}"] = _first(reached, h, side)
    return result


def groups(tapes, market, signal, side, age, by_class=False, *, m=.5, since=None):
    """Owner's retrospective duration split and distinct forward comparison."""
    if side not in ("low", "high") or age < 1:
        raise ValueError("invalid card side or age")
    if isinstance(since, int):
        since = f"{since}-01-01"
    key = (str(signal), m if str(signal).isdigit() else None)
    own, s = tapes[market], 1 if side == "low" else -1
    universe = same_class(tapes, own) if by_class else [own]
    early, confirmed, reached, examples = [], [], [], []
    gaps = []
    start_years, sources = [], {}
    early_proxy = reached_proxy = 0
    further, entire = [], []
    ended, known, record = ({5: [], 10: []} for _ in range(3))
    for tp in universe:
        sample, labels = tp.sample(since)
        start_years.append(int(sample[:4]))
        sources.update(dict.fromkeys(labels))
        flags, runs = tp.states[key]
        extreme = min if s == 1 else max
        for a, b, c in runs[s]:
            if c is None or (since and tp.days[a] < since):
                continue
            proxy = int(bool(key[1]) and any(tp.proxy[a:c+1]))
            if b - a + 1 < age:
                early_proxy += proxy
                early.append((tp, b))
                confirmed.append((tp, c))
                roll_cards.warning(gaps, tp, a, b, "last_inside", b)
                roll_cards.warning(gaps, tp, a, b, "confirmation", c)
                continue
            i = next(t for t in range(a+age-1, b+1) if flags[t] == s)
            reached.append((tp, i))
            reached_proxy += proxy
            if len(reached) <= 4:
                examples.append((tp, (a, b, c)))
            past_record = extreme(tp.close[a:i+1])
            j = extreme(range(i, b+1), key=tp.close.__getitem__)
            past_j = extreme(range(a, b+1), key=tp.close.__getitem__)
            roll_cards.warning(gaps, tp, a, b, "reached", i, j)
            further.append(tp.native(i, j))
            entire.append(tp.native(i, past_j))
            for h in (5, 10):
                ended[h].append(b <= i+h)
                known[h].append(c <= i+h)
                if i+h < len(tp.days) and tp.blocks[i] == tp.blocks[i+h]:
                    future_record = extreme(tp.close[i+1:i+h+1])
                    record[h].append(s * future_record < s * past_record)
    n = len(early) + len(reached)
    anchors = dict(early=early, confirmed=confirmed, reached=reached)
    before = dict(n=len(early), using_proxy=early_proxy, share=_rate(len(early), n), **_monthly(early),
                  by_confirmation_month=_monthly(confirmed),
                  from_last_inside_ex_post=_paths(anchors, s, "early"),
                  from_third_outside=_paths(anchors, s, "confirmed"))
    survived = dict(n=len(reached), using_proxy=reached_proxy, share=_rate(len(reached), n), **_monthly(reached),
                    from_age=_paths(anchors, s, "reached"),
                    further_to_extreme=_summary(np.asarray(further), s),
                    whole_stay_extreme=_summary(np.asarray(entire), s))
    if len(reached) < 5:
        survived["cases"] = [_case(tp, key, s, age, r) for tp, r in examples]
    odds = _odds(reached, s)
    for h in (5, 10):
        odds[str(h)].update(ended=_binary(ended[h]), confirmed=_binary(known[h]),
                            new_record=_binary(record[h]))
    result = dict(scope=own.meta["asset_class"] if by_class else market, unit=own.unit,
                start_year=min(start_years), sources=sorted(sources) if by_class else list(sources), margin=key[1],
                using_proxy=early_proxy+reached_proxy, signal=key[0], side=side, age=age,
                completed=n, ended_before=before,
                reached=survived, conditional_on_reaching=odds)
    if any(tp.brent_dates for tp in universe):
        result.update(brent_switch_flag=bool(gaps), brent_switches=gaps)
    return result
