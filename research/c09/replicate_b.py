"""Independent discovery checks for C09. No imports from the sweep implementation.

All functions operate on pre-partitioned inputs. Date matching is done directly
at each observation. Exact odds use the independent A2 combinatorial engine.
"""
from __future__ import annotations

import csv
import gzip
import hashlib
import json
from calendar import monthrange
from functools import cache
from bisect import bisect_left, bisect_right
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import date
from fractions import Fraction
from math import fsum, sqrt
from pathlib import Path
from statistics import fmean, stdev

import numpy as np

from replicate import BASE, CUT, DAY, HERE, Reading, conditional_counts, load, month


def segments(records):
    buffer = []
    for r in records:
        if buffer and month(r.ref) != month(buffer[-1].ref) + 1:
            yield buffer
            buffer = []
        buffer.append(r)
    if buffer:
        yield buffer


def transform(segment, name):
    """Recompute signal values and clocks without filling missing months."""
    length = {"level": 1, "d3": 4, "d6": 7, "d12": 13,
              "diffusion": 7, "z36": 37, "slope": 4}[name]
    for k in range(length, len(segment)+1):
        data = segment[k-length:k]
        x = [r.value for r in data]
        if name == "level":
            value = x[0]
        elif name in ("d3", "d6", "d12"):
            value = x[-1] - x[0]
        elif name == "diffusion":
            value = 100 * sum(b > a for a, b in zip(x, x[1:])) / 6
        elif name == "z36":
            scale = stdev(x[:-1])
            if not scale:
                continue
            value = (x[-1] - fmean(x[:-1])) / scale
        else:
            value = fmean(x[1:]) - fmean(x[:-1])
        yield Reading(data[-1].ref, max(r.released for r in data), value,
                      all(r.dated for r in data))


def turns(segment, rule):
    """Release-clock confirmations for one continuous transformed segment."""
    if rule in ("mean", "50"):
        memory = 36 if rule == "mean" else 0
        for i in range(memory+1, len(segment)):
            data = segment[i-memory-1:i+1]
            x = [r.value for r in data]
            a = round(x[-2] - (fmean(x[:-2]) if memory else 50), 10)
            b = round(x[-1] - (fmean(x[1:-1]) if memory else 50), 10)
            yield data, int(a <= 0 < b) - int(a >= 0 > b)
        return

    flank = 2 if rule == "C08" else int(rule[2:])
    last = {}
    smooth = [round(fmean(r.value for r in segment[i-2:i+1]), 10)
              for i in range(2, len(segment))]
    for i in range(flank, len(smooth)-flank):
        left, right, centre = smooth[i-flank:i], smooth[i+1:i+flank+1], smooth[i]
        if rule == "C08":
            side = int(centre < min(left + right)) - int(centre > max(left + right))
        else:
            bottom = centre < min(left) and centre <= min(right) and centre < max(right)
            top = centre > max(left) and centre >= max(right) and centre > min(right)
            side = int(bottom) - int(top)
            if side:
                permitted = (not last or (last.get(side, -100) < last.get(-side, -100)
                             and i - last[-side] >= flank
                             and i - last.get(side, -100) >= max(15, 2 * flank)))
                if permitted:
                    last[side] = i
                else:
                    side = 0
        yield segment[i-flank:i+flank+3], side


def assessments(records, feature, rule):
    table = {}
    for raw in segments(records):
        for continuous in segments(transform(raw, feature)):
            for used, signed in turns(continuous, rule):
                known = max(r.released for r in used)
                if (known - used[-1].ref).days <= 125:
                    table[known] = signed
    return table


@dataclass(frozen=True)
class Movement:
    first: date
    last: date
    move: float
    days: int | None


def market_returns(grid, observations, horizon, side, is_rate=False):
    """Take the first session > decision and h more. Missing paths stay missing."""
    sessions = sorted(observations)
    result = {}
    for t in grid:
        a = bisect_right(sessions, t)
        b = a + horizon
        if b >= len(sessions) or (sessions[a] - t).days > 7:
            continue
        days = sessions[a:b+1]
        if any((d2 - d1).days > 7 for d1, d2 in zip(days, days[1:])):
            continue
        if len(days) * 5 < 4 * np.busday_count(days[0], days[-1] + DAY):
            continue
        start, end = observations[days[0]], observations[days[-1]]
        if not is_rate and start <= 0:
            raise ValueError("Price return requires a strictly positive initial close")
        change = 100 * (end - start) / (1 if is_rate else start)
        first = next(((d - days[0]).days for d in days[1:]
                      if (observations[d] - start) * side > 0), None)
        result[t] = Movement(days[0], days[-1], change, first)
    return result


def match_months(grid, changes):
    ordered = sorted(changes)
    for t in grid:
        k = bisect_left(ordered, t) - 1
        if k >= 0 and changes[ordered[k]]:
            yield t, (t.month, changes[ordered[k]])


def previous_turns(grid, tape, direction, window):
    lo, hi = window
    need = 5 if (lo, hi) == (30, 180) else 7
    calendar = sorted(tape)
    for t in grid:
        a = bisect_left(calendar, t-hi*DAY)
        b = bisect_right(calendar, t-lo*DAY)
        if b-a >= need:
            yield t, any(tape[d] == direction for d in calendar[a:b])


def first_months(grid, active, cooldown):
    """A failed return window never moves a signal to a later month."""
    kept, previous = set(), None
    previous_month = None
    for t in grid:
        if t in active:
            if previous_month != month(t)-1 and (previous is None or (t - previous).days > cooldown):
                kept.add(t)
                previous = t
            previous_month = month(t)
    return kept


def components(events, radius):
    last = None
    for t in sorted(events):
        if last is None or (t - last).days > radius:
            yield t
        last = t


@dataclass
class Comparison:
    observed: int
    anchors: list[date]
    outcomes: dict[date, bool]
    strata: dict[date, tuple]

    def margins(self):
        populations = defaultdict(list)
        multiplicity = Counter(self.strata[t] for t in self.anchors)
        for t, hit in self.outcomes.items():
            k = self.strata[t]
            if k in multiplicity:
                populations[k].append(hit)
        return {k: (len(v), sum(v), multiplicity[k]) for k, v in populations.items()}

    def estimates(self):
        anchors = self.anchors
        n = len(anchors)
        hits = sum(self.outcomes[t] for t in anchors)
        result = dict(observed=self.observed, pool=len(self.outcomes), n=n, hits=hits)
        if not n:
            return result, {}
        groups = self.margins()
        counts, mean, variance = conditional_counts(groups.values())
        exact = Fraction(sum(counts[hits:]), sum(counts))
        probabilities = {k: Fraction(h, size) for k, (size, h, _) in groups.items()}
        residuals = {t: self.outcomes[t] - probabilities[self.strata[t]] for t in anchors}
        lift = sum(residuals.values()) / n
        multiyear = Counter()
        years = defaultdict(set)
        for t in self.outcomes:
            years[self.strata[t]].add(t.year)
        for k, (size, _, chosen) in groups.items():
            if size > chosen and len(years[k]) > 1:
                multiyear[k] += chosen
        block = defaultdict(Fraction)
        for t, residual in residuals.items():
            block[(t - BASE).days // 270] += residual - lift
        assert sum(block.values()) == 0
        scale = sqrt(max(sum(b ** 2 for b in block.values()), variance))
        rankable = n >= 10 and multiyear.total() >= 5
        result.update(hit=hits/n, base=sum(self.outcomes.values()) / len(self.outcomes),
                      matched=float(mean/n), lift=float(lift), p=float(exact),
                      score=float(lift*n/(n+10)) if rankable else None,
                      se=scale/n, t=float(lift)*n/scale if n > 1 and scale else None,
                      free=multiyear.total())
        return result, {k: float(v) / scale for k, v in block.items()} if n > 1 and scale else {}


def prospective(grid, pulse, state, path, side, strata, cooldown):
    coverage = pulse.keys() & state.keys()
    active = {d for d in coverage if pulse[d] and state[d]}
    starts = first_months(grid, active, cooldown)
    usable = coverage & path.keys() & strata.keys()
    observed = len(active & usable)
    y = {d: path[d].move * side > 0 for d in usable}
    return Comparison(observed, sorted(starts & usable), y, strata)


def retrospective(events, pulse, strata, cooldown):
    usable = strata.keys() & pulse.keys()
    selected = set(events) & usable
    y = {d: pulse[d] for d in usable}
    return Comparison(len(selected), list(components(selected, cooldown)), y, strata)


def random_stream(*fields):
    from hashlib import sha256
    digest = sha256("|".join(("20261217", "C09", *fields)).encode()).digest()
    return np.random.Generator(np.random.PCG64(int.from_bytes(digest[:8], "little")))


def offsets(name, count):
    uniform = random_stream("Bshift", name).random(1000)
    if count >= 48:
        return 24 + np.floor(uniform * (count - 47)).astype(int)
    if count <= 1:
        return np.zeros(len(uniform), dtype=int)
    feasible = [n for n in range(24, 24 + count) if n % count]
    return np.array([feasible[int(u * len(feasible))] for u in uniform])


def rotated(grid, tape, direction, window, shifts):
    """Evaluate each rotation on the same ordered clock, without moving dates."""
    calendar = sorted(tape)
    x = [int(tape[d] == direction) for d in calendar]
    if not x:
        return np.zeros((len(grid), len(shifts)), dtype=bool)
    prefix = np.cumsum([0, *x, *x])
    lagged = len(x) - np.asarray(shifts) % len(x)
    lo, hi = window
    reach = {(bisect_left(calendar, d-hi*DAY), bisect_right(calendar, d-lo*DAY))
             for d in grid}
    hit = {(a, b): prefix[b+lagged] > prefix[a+lagged]
           for a, b in reach if b-a >= (5 if window == (30, 180) else 7)}
    absent = np.zeros(len(shifts), dtype=bool)
    rows = np.empty((len(grid), len(shifts)), dtype=bool)
    for i, d in enumerate(grid):
        rows[i] = hit.get((bisect_left(calendar, d-hi*DAY), bisect_right(calendar, d-lo*DAY)), absent)
    return rows


def event_null(grid, comparison, shifted):
    """Event anchors stay fixed. Recompute hit and control counts at each offset."""
    n = len(comparison.anchors)
    rank = comparison.estimates()[0].get("score")
    if rank is None:
        return np.full(shifted.shape[1], np.nan)
    indices = {t: i for i, t in enumerate(grid)}
    by_bucket = defaultdict(list)
    multiplicity = Counter(comparison.strata[t] for t in comparison.anchors)
    for d in comparison.outcomes:
        key = comparison.strata[d]
        if key in multiplicity:
            by_bucket[key].append(indices[d])
    hits = shifted[[indices[d] for d in comparison.anchors]].sum(axis=0)
    controls = sum(multiplicity[k] * shifted[idx].mean(axis=0) for k, idx in by_bucket.items())
    return (hits - controls) / (n + 10)


def forward_null(grid, comparison, shifted, state, cooldown):
    """Rotate signals through the whole decision calendar, then apply the return mask."""
    m = shifted.shape[1]
    starts = np.zeros_like(shifted)
    last = np.full(m, -10**9, dtype=np.int64)
    preceding = np.zeros(m, dtype=bool)
    for i, t in enumerate(grid):
        active = shifted[i] & bool(state.get(t))
        if not i or month(t) - month(grid[i-1]) != 1:
            preceding[:] = False
        fresh = active & ~preceding & (t.toordinal() - last > cooldown)
        starts[i] = fresh
        last[fresh] = t.toordinal()
        preceding = active
    positions = defaultdict(list)
    for i, d in enumerate(grid):
        if d in comparison.outcomes:
            positions[comparison.strata[d]].append(i)
    n, free = np.zeros(m), np.zeros(m)
    advantage = np.zeros(m)
    for ids in positions.values():
        y = [comparison.outcomes[grid[i]] for i in ids]
        k = starts[ids].sum(axis=0)
        n += k
        if len({grid[i].year for i in ids}) > 1:
            free += np.where(k < len(ids), k, 0)
        advantage += starts[[i for i, good in zip(ids, y) if good]].sum(axis=0) - k * fmean(y)
    return np.where((n >= 10) & (free >= 5), advantage / (n + 10), np.nan)


def residual_draws(terms):
    """Use one multinomial count matrix across all independently checked rows."""
    n = 1 + (CUT - BASE).days // 270
    weights = random_stream("B").multinomial(n, [1/n]*n, size=2000)
    return np.array([sum((weights[:, k] - 1) * v for k, v in row.items())
                     if row else np.full(2000, np.nan) for row in terms])


def permuted_state(grid, state, family, year, symbol, draws=1000):
    """Relabel intact year-length blocks only among monthly observations."""
    rng = random_stream("Bstate", family, str(year), symbol)
    locations = [i for i, d in enumerate(grid) if d in state]
    actual = [state[grid[i]] for i in locations]
    chunks = [actual[j:j+12] for j in range(0, len(actual), 12)]
    matrix = np.zeros((len(grid), draws), dtype=bool)
    for b in range(draws):
        order = rng.permutation(len(chunks))
        matrix[locations, b] = [flag for j in order for flag in chunks[j]]
    return matrix


def local_extremes(series, depth):
    """Drawdown episode dates from unfilled observed sessions."""
    history, drawdowns = [], {"peak": {}, "trough": {}, "stabilisation": {}}
    prior = top = low = None
    for d in sorted(series):
        if not prior or (d-prior).days > 30:
            top, low, history = d, None, []
        if low is not None:
            if series[d] <= series[low]:
                low = d
            if len(history) == 20 and series[d] > max(history):
                drawdowns["trough"][low] = d
                drawdowns["stabilisation"][d] = d
                top, low = d, None
        elif series[d] >= series[top]:
            top = d
        elif series[d] <= series[top] * (1-depth):
            drawdowns["peak"][top] = d
            low = d
        prior, history = d, history[-19:] + [series[d]]
    return drawdowns


def move_extremes(series, threshold, rate=False):
    """Eligible weekdays and confirmed FX, yield or commodity reversals."""
    from math import log

    sessions = sorted(t for t in series if t.weekday() < 5)
    endpoints, extrema = set(), {"peak": {}, "trough": {}}
    if not sessions:
        return endpoints, extrema
    clock = {i: d for i, d in enumerate(sessions)}
    # Weekday ordinals give direct access to k weekdays ago, without inserting quotes.
    ordinals = [d.toordinal() - 2 * ((d.toordinal()-1)//7) for d in sessions]
    pos = dict(zip(ordinals, range(len(sessions))))
    x = [series[d] if rate else log(series[d]) for d in sessions]
    sigma, delta = {}, {}
    first = last = 0
    pending = None
    for i, d in enumerate(sessions):
        if i and (d-sessions[i-1]).days > 7:
            first, pending = i, None
        if i and ordinals[i-1] + 1 == ordinals[i]:
            delta[i] = x[i]-x[i-1]
        if (d-sessions[0]).days >= 365:
            a = bisect_right(sessions, d-365*DAY)
            moves = [delta[j] for j in range(a,i+1) if j in delta]
            if len(moves) >= 126 and min(moves) < max(moves):
                sd = np.std(moves, ddof=1)
                if sd > 0:
                    sigma[i] = sd
        options = []
        for horizon in (21, 42, 63):
            j = pos.get(ordinals[i]-horizon)
            if j not in sigma or j < first or 5*(i-j+1) < 4*(horizon+1):
                continue
            endpoints.add(d)
            if j < last:
                continue
            z = (x[i]-x[j])/(sqrt(horizon)*sigma[j])
            if ((z >= threshold and x[i] == max(x[j:i+1])) or
                    (z <= -threshold and x[i] == min(x[j:i+1]))):
                options.append((abs(z), -horizon, 1 if z > 0 else -1, sigma[j]))
        if pending is not None:
            k, sign, fixed = pending
            retracement = sign*(x[k]-x[i])
            age = ordinals[i]-ordinals[k]
            if age <= 21 and retracement >= fixed*sqrt(21):
                extrema["peak" if sign == 1 else "trough"][clock[k]] = d
                last, pending = i, None
                continue
            if age >= 21 or retracement <= 0:
                pending = None
        if options and pending is None:
            _, _, sign, fixed = max(options)
            pending = i, sign, fixed
    return endpoints, extrema


def price_conditions(series, days=None):
    """Session observations only. Regime boundaries are evaluated at the close."""
    turns = {}
    previous = None
    history = []
    for d in sorted(series):
        if previous is None or (d-previous).days > 7:
            peak, history = series[d], []
        previous = d
        value = series[d]
        peak = max(peak, value)
        state = {"dd" + str(k): value <= (1-k/100)*peak for k in (10, 15, 20)}
        if len(history) == 252 and (days is None or d in days):
            high_vol = value > np.quantile(history, .80)
            state.update(high=bool(high_vol), low=not high_vol)
        history = history[-251:] + [value]
        if len(history) >= 200 and (days is None or d in days):
            bull = value > fmean(history[-200:])
            state.update(bull=bull, bear=not bull)
        turns[d] = state
    return turns


def completed_months(series, start, through=CUT):
    last = {}
    for d in sorted(series):
        if start <= d and month(d) < month(through):
            last[month(d)] = d
    return list(last.values())


def available(grid, values, max_days):
    """Use published closes on decision days, expiring after max_days inclusive."""
    dates = sorted(values)
    for d in grid:
        k = bisect_right(dates, d)-1
        if k >= 0 and (d-dates[k]).days <= max_days:
            yield d, values[dates[k]]


def realised_volatility(series, lookback, rate=False):
    from math import log
    vols = {}
    history, prev = [], None
    for d in sorted(series):
        if prev is None or (d-prev).days > 7:
            history = []
        elif rate:
            history.append(series[d]-series[prev])
        else:
            history.append(log(series[d]/series[prev]))
        if len(history) == lookback:
            vols[d] = stdev(history)*sqrt(252.)
            history.pop(0)
        prev = d
    return vols


def fold_inputs(records, start, end):
    return [r for r in records if start <= r.ref <= end and start <= r.released <= end]


def precomputed(tape, start, end):
    """A pinned C08 assessment must have seven underlying months within scope."""
    return {t: row[1] for t, row in tape.items()
            if start <= t <= end and month(start) + 6 <= month(row[0]) <= month(end)}


WINDOWS = ((30, 180), (30, 270), (60, 365), (90, 450))
FAMILIES = {
    "spx": ("bull", "bear", "dd10", "dd15", "dd20"),
    "fed": ("hiking", "cutting", "pause"),
    "vix": ("high_vix", "low_vix"),
    "ip": ("ip_pos", "ip_nonpos"),
    "slope": ("slope_pos", "slope_nonpos"),
    "ma": ("above_ma", "below_ma"),
    "rv": ("high_rv", "low_rv"),
}


@dataclass(frozen=True)
class Question:
    cell: int
    batch: int
    sources: tuple
    window: tuple[int, int]
    state: str
    target: object
    start: date

    def state_key(self):
        family, = [key for key, words in FAMILIES.items() if self.state in words]
        symbol = self.target.instrument if family in ("rv", "ma") else "USA"
        return family, self.start.year, symbol


def questions(folder, cells):
    """Resolve compressed menu offsets directly and reject holdout members."""
    import pandas as pd

    grid = pd.read_csv(folder / "grid.csv.gz")
    signal = {s.signal: s for s in pd.read_csv(folder / "signals.csv").itertuples()}
    target = {t.target: t for t in pd.read_csv(folder / "targets.csv").itertuples()}
    menu = {(v.menu, v.slot): v.target for v in pd.read_csv(folder / "menus.csv").itertuples()}
    assert grid.first_cell.tolist() == [0, *grid["size"].cumsum().tolist()[:-1]]
    for cell in cells:
        row = grid.iloc[int(grid.first_cell.searchsorted(cell, side="right")) - 1]
        slot = cell - row.first_cell
        assert 0 <= slot < row["size"]
        outcome = target[menu[row.menu, slot]]
        legs = [(signal[row.signal], int(row.side))]
        if row.confirm >= 0:
            legs.append((signal[row.confirm], int(row.side2)))
        for country in [s.economy for s, _ in legs] + [outcome.economy]:
            assert country == "USA" or not hashlib.sha256(("C09|" + country).encode()).digest()[0] % 2
        year = 1970 if outcome.economy == "USA" or row.state != "all" else 1900
        if outcome.instrument in ("US2Y", "US10Y") or row.state.startswith("slope_"):
            year = 1976
        first = max([date(year, 1, 1)] + [date.fromisoformat(s.discovery_start) for s, _ in legs])
        yield Question(cell, row.batch, tuple(legs), WINDOWS[row.window], row.state, outcome, first)


def yield_clock(observed):
    result, last = {}, BASE
    for d in sorted(observed):
        last = max(last, d + (14 if d.year < 1990 else 1)*DAY)
        result[last] = observed[d]
    return result


def fed_policy(grid, folder):
    announcements = {}
    for rec in load(folder / "policy_moves.csv"):
        if rec["economy"] == "USA" and rec["eligible"] == "1":
            d = date.fromisoformat(rec["published"])
            if int(rec["move"]):
                announcements[d] = "hiking" if int(rec["move"]) > 0 else "cutting"
            elif rec["clock"] == "close":
                end = d
    states = {}
    for d in grid:
        changes = [p for p in announcements if p <= d]
        if not changes or d > end:
            continue
        last = max(changes)
        year, m = divmod(month(last) + 6, 12)
        pause = date(year, m + 1, min(last.day, monthrange(year, m + 1)[1]))
        states[d] = "pause" if d >= pause else announcements[last]
    return states


def regime(question, grid, prices, ip, fed):
    """prices is a callable returning unfilled observations by ticker in this fold."""
    state = question.state
    if state == "all":
        return dict.fromkeys(grid, True)
    family, _, symbol = question.state_key()
    if family == "fed":
        return {d: fed[d] == state for d in grid if d in fed}
    if family == "ip":
        readings = [v for v in ip if v.ref >= question.start and v.released >= question.start]
        raw = {v.released: v for v in sorted(readings, key=lambda v: v.ref)}
        return {d: (v.value > 0) == (state == "ip_pos") for d, v in available(grid, raw, 125)
                if (d-v.ref).days <= 125}
    if family == "slope":
        short, long = prices("US2Y"), prices("US10Y")
        combined = {d: (long[d] > short[d]) == (state == "slope_pos")
                    for d in long.keys() & short.keys()}
        return dict(available(grid, yield_clock(combined), 7))
    if family == "spx":
        market, flag = prices("SPX"), state
    elif family == "vix":
        market, flag = prices("VIX"), state.split("_")[0]
    elif family == "ma":
        market, flag = prices(symbol), ("bull" if state == "above_ma" else "bear")
    else:
        market = realised_volatility(prices(symbol), 20, question.target.family == "yield")
        flag = state.split("_")[0]
    # For the own market only, the latest local close can precede the US observation.
    dates = {d: d for d in market}
    if symbol in ("US2Y", "US10Y"):
        dates = yield_clock(dates)
    delay = 7 if family in ("rv", "ma") else 0
    selected = dict(available(grid, dates, delay))
    values = price_conditions(market, set(selected.values()))
    return {d: values[close][flag] for d, close in selected.items() if flag in values[close]}


def combine(grid, sources, tapes, window):
    """Compute signal intersections before applying calendar or return masks."""
    assessment = {}
    rows = None
    for signal, side in sources:
        tape = tapes[signal.signal]
        known = dict(previous_turns(grid, tape, side, window))
        if rows is None:
            assessment = known
        else:
            assessment = {d: assessment[d] and known[d] for d in assessment.keys() & known.keys()}
        matrix = rotated(grid, tape, side, window, offsets(signal.series, len(tape)))
        if rows is None:
            rows = matrix
        else:
            rows &= matrix
    return assessment, rows


def estimate(question, grid, changes, tapes, events=None, state=None, moves=None):
    """Scalar observed reconstruction plus synchronized shift and state placebo vectors."""
    a, b = question.window
    separation = max(270, b-a)
    phase = dict(match_months(grid, changes))
    observed, shifted = combine(grid, question.sources, tapes, question.window)
    state_scores = np.full(1000, np.nan)
    if question.target.mode == "event":
        assert question.state == "all" and events is not None
        comparison = retrospective(events, observed, phase, separation)
        rotations = event_null(grid, comparison, shifted)
    else:
        assert moves is not None and state is not None
        comparison = prospective(grid, observed, state, moves, question.target.sign, phase, separation)
        rotations = forward_null(grid, comparison, shifted, state, separation)
        if question.state != "all":
            randomized = permuted_state(grid, state, *question.state_key())
            state_scores = forward_null(grid, comparison, randomized, observed, separation)

    result, blocks = comparison.estimates()
    result = dict(cell=question.cell, **result)
    if question.state != "all" and result.get("score") is not None:
        count = np.count_nonzero(state_scores >= result["score"] - 1e-12)
        result["state_p"] = (count + 1) / 1001
        result["n_state"] = int(np.isfinite(state_scores).sum())
    return result, blocks, rotations, state_scores


def audit_cells(folder):
    """Deterministic, metadata-only sample, selected before opening B outcomes."""
    import pandas as pd
    grid = pd.read_csv(folder / "grid.csv.gz")
    signals = pd.read_csv(folder / "signals.csv").set_index("signal")
    options = pd.read_csv(folder / "menus.csv").merge(pd.read_csv(folder / "targets.csv"))
    menus = {m: x for m, x in options.groupby("menu")}
    mode = grid.menu.map(options.groupby("menu")["mode"].first())
    months = grid.signal.map(signals.n)
    length_ok = (months >= 120) & ((grid.confirm < 0) | (grid.confirm.map(signals.n) >= 120))
    sample = set()
    chooser = random_stream("replicator", "audit")
    # The three named anchors retain the mid window on discovery dates.
    for series, side, target in (("PMI_USA", 1, 3), ("curve2", 1, 18), ("IP_USA", -1, 54)):
        (sig,) = signals.index[(signals.series == series) & (signals["transform"] == "level")
                                & (signals.rule == "C08")]
        row = grid[(grid.signal == sig) & (grid.side == side) & (grid.batch == 1)
                   & (mode == "event") & (grid.window == 1)].squeeze()
        sample.add(int(row.first_cell) + int(menus[row.menu].query("target == @target").slot.item()))
    counts = Counter()
    states = Counter()
    for (batch, table), records in grid.groupby([grid.batch, mode]):
        # Six of each mode when available, else twelve. Reserve two draws in
        # each batch without any signal history screen.
        trials = 6 if batch <= 10 else 12
        for j in range(trials):
            pool = records
            if j < trials * 5 // 6:
                longer = records[length_ok.loc[records.index]]
                if len(longer):
                    pool = longer
            state = min(sorted(pool.state.unique()), key=lambda s: states[s])
            states[state] += 1
            pool = pool[pool.state == state]
            while True:
                row = pool.iloc[chooser.integers(len(pool))]
                menu = menus[row.menu]
                family = min(sorted(menu.family.unique()), key=lambda f: counts[f])
                eligible = menu[menu.family == family]
                slot = int(eligible.iloc[chooser.integers(len(eligible))].slot)
                cell = int(row.first_cell) + slot
                if cell not in sample:
                    sample.add(cell)
                    counts[family] += 1
                    break
    assert len(sample) == 195
    return sorted(sample)


def verify_discovery(work):
    audit = json.loads((HERE / "grid_receipt.json").read_text())
    assert audit["commit"] == "8a0b5f4bd4e482542ac1605c17759f73d12b8a85"
    for fn in ("grid.json", "grid.csv.gz", "grid.md", "targets.csv", "menus.csv", "signals.csv",
               "common_signals.csv", "discovery_clocks.csv.gz", "common_clocks.csv.gz",
               "manifest_b.json", "audit_cells.csv"):
        assert hashlib.sha256((HERE / fn).read_bytes()).hexdigest() == audit["sha256"][fn], fn
    design = json.loads((HERE / "grid.json").read_text())
    for fn, digest in design["input_hashes"].items():
        assert hashlib.sha256((work / "inputs" / fn).read_bytes()).hexdigest() == digest, fn
    c08 = json.loads((HERE / "manifest.json").read_text())["c08_sha256"]
    for fn in ("events/equity.csv", "events/macro.csv", "events/policy.csv", "events/fx.csv",
               "lead_calendar.csv.gz", "policy_moves.csv", "phase_changes.csv.gz"):
        source = work / "research" / "c08" / fn
        assert hashlib.sha256(source.read_bytes()).hexdigest() == c08[fn], fn


def selected_clocks(plan):
    """Read only sampled series. Independently check clock fingerprints and cardinalities."""
    needed = {(s.signal, q.start.year) for q in plan for s, _ in q.sources}
    descriptors = {(int(r["signal"]), int(r["discovery_start"][:4])): r
                   for fn in ("signals.csv", "common_signals.csv") for r in load(HERE / fn)}
    start = {s.signal: int(s.discovery_start[:4]) for q in plan for s, _ in q.sources}
    used = {str(s) for s, year in needed}
    clocks = {k: {} for k in needed}
    for fn in ("discovery_clocks.csv.gz", "common_clocks.csv.gz"):
        with gzip.open(HERE / fn, "rt") as stream:
            next(stream)
            for line in stream:
                if line.split(",", 1)[0] not in used:
                    continue
                key, *year, ref, when, direction, eligible = line.strip().split(",")
                idx = int(key)
                label = idx, int(year[0]) if year else start[idx]
                if label in clocks:
                    rec = clocks[label]
                    d, m = date.fromisoformat(when), date.fromisoformat(ref)
                    assert d not in rec and label[1] <= m.year and label[1] <= d.year and d <= CUT
                    rec[d] = m, int(direction), int(eligible)
    for key, rec in clocks.items():
        lines = ("month,available,direction,eligible\n" +
                 "".join(f"{m},{d},{a},{b}\n" for d, (m, a, b) in sorted(rec.items())))
        assert len(rec) == int(descriptors[key]["n"])
        assert hashlib.sha256(lines.encode()).hexdigest() == descriptors[key]["clock_sha256"], key
    return {key: {d: v[1] for d, v in rec.items()} for key, rec in clocks.items()}


def original_histories(plan, work):
    """Read only the source rows required for the checked discovery dates."""
    columns = {
        "curve2": ("T10Y2YM", 1), "curve3m": ("T10Y3MM", 1), "curve1": ("T10Y1YM", 1),
        "curve5s30s": ("T30Y5YM", 1), "real5": ("FII5", 1), "real10": ("FII10", 1),
        "baa": ("BAA10YM", -1),
    }
    source = work / "inputs"
    bounds = defaultdict(dict)
    for q in plan:
        for s, _ in q.sources:
            key = (s.origin if s.origin != "joint" or q.start.year == 1970 else "joint_1976")
            bounds[key][s.series] = min(q.start, bounds[key].get(s.series, CUT))
    result = defaultdict(list)
    bounds["usmacro"]["IP_USA"] = date(1970, 1, 1)
    for fn, wanted in bounds.items():
        if fn in ("yields", "c08_alt", "c08_classic"):
            continue
        for r in load(source / f"{fn}.csv"):
            name = r["series"]
            if name in wanted and r["date"] >= wanted[name].isoformat():
                ref, known = date.fromisoformat(r["date"]), date.fromisoformat(r["available"])
                if wanted[name] <= known <= CUT:
                    result[fn, name].append(Reading(ref, known, float(r["value"]), r["eligible"] == "1"))
    raw, avail = load(source / "yields.csv"), load(source / "yields_available.csv")
    for data, when in zip(raw, avail, strict=True):
        assert data["date"] == when["date"]
        month_start = date.fromisoformat(data["date"])
        ref = (month_start + 32*DAY).replace(day=1) - DAY
        for series, start in bounds["yields"].items():
            key, orientation = columns.get(series, (series, 1))
            if ref >= start and data[key] and when[key]:
                announced = date.fromisoformat(when[key])
                if start <= announced <= CUT:
                    value = orientation * float(data[key])
                    result["yields", series].append(Reading(ref, announced, value, True))
    for values in result.values():
        values.sort(key=lambda r: r.ref)
        assert len({month(x.ref) for x in values}) == len(values)
    return result


def audit_clocks(plan, work, tapes, histories):
    keys = {(s.signal, q.start.year): s for q in plan for s, _ in q.sources}
    frozen = defaultdict(dict)
    starts = {s.series: int(s.discovery_start[:4]) for s in keys.values()}
    for r in load(work / "research" / "c08" / "lead_calendar.csv.gz"):
        name = r["series"]
        if name in starts and int(r["month"][:4]) >= starts[name]:
            frozen[name][date.fromisoformat(r["available"])] = (date.fromisoformat(r["month"]),
                                                                 int(r["direction"]))
    counts = Counter()
    failures = []
    for key, s in keys.items():
        start = date(key[1], 1, 1)
        if s.transform == "level" and s.rule == "C08" and s.series in frozen:
            regenerated = precomputed(frozen[s.series], start, CUT)
            counts["pinned"] += 1
        else:
            origin = "joint_1976" if s.origin == "joint" and key[1] == 1976 else s.origin
            raw = fold_inputs(histories[origin, s.series], start, CUT)
            regenerated = assessments(raw, s.transform, s.rule)
            counts["regenerated"] += 1
        counts["assessments"] += len(regenerated)
        if regenerated != tapes[key]:
            points = set(regenerated) | set(tapes[key])
            unequal = [d for d in points if regenerated.get(d) != tapes[key].get(d)]
            failures.append((key, s.series, s.transform, s.rule,
                             len(regenerated), len(tapes[key]), len(unequal), str(min(unequal))))
    print("Release clock checks", dict(counts), "differences", len(failures))
    return failures


def raw_sessions(work, plan):
    directory = work / "inputs"
    names = {q.target.instrument: q.target.economy for q in plan
             if q.target.family not in ("macro", "policy")}
    names.update({k: "USA" for k in ("US2Y", "US10Y", "VIX", "SPX")})
    requested = set(names)
    result = defaultdict(dict)
    for filename in ("cash", "neer", "fx", "broad"):
        with (directory / (filename + ".csv")).open() as stream:
            rows = csv.reader(stream)
            fields = next(rows)
            indices = {}
            for j, title in enumerate(fields):
                ticker = "NEER_" + title if filename == "neer" else title
                if ticker not in names:
                    continue
                start = 1970 if names[ticker] == "USA" else 1900
                if ticker in ("US2Y", "US10Y"):
                    start = 1976
                indices[j] = (ticker, date(start, 1, 1))
                requested.remove(ticker)
            for row in rows:
                d = date.fromisoformat(row[0])
                for j, (symbol, start) in indices.items():
                    if start <= d <= CUT and row[j]:
                        assert d not in result[symbol]
                        result[symbol][d] = float(row[j])
    assert not requested, requested
    return result


def c08_key(target):
    old = "fx" if target.family == "sigma20" else target.family
    return target.economy, old, target.instrument, target.event


class DiscoveryData:
    def __init__(self, work, plan):
        self.root = work / "research" / "c08"
        self.tapes = selected_clocks(plan)
        source = original_histories(plan, work)
        differences = audit_clocks(plan, work, self.tapes, source)
        assert not differences, differences
        self.ip = source["usmacro", "IP_USA"]
        self.bars = raw_sessions(work, plan)
        self.pack = json.loads(gzip.decompress((HERE / "c08_support.json.gz").read_bytes()))
        assert self.pack["origin"] == BASE.isoformat() and self.pack["cut"] == CUT.isoformat()
        assert self.pack["fields"][0] == "candidates"
        months = self.pinned(("USA", "equity10", "SPX", "stabilisation"))
        self.observations = completed_months(months, date(1928, 1, 1))
        assert [d for d in self.observations if d.year >= 1970] == completed_months(
            self.bars["SPX"], date(1970, 1, 1))
        self.fed = fed_policy(self.observations, self.root)
        economies = {q.target.economy for q in plan}
        self.phases = defaultdict(dict)
        for record in load(self.root / "phase_changes.csv.gz"):
            if record["economy"] in economies:
                self.phases[record["economy"]][date.fromisoformat(record["date"])] = record["phase"]
        required = {}
        for q in plan:
            if q.target.mode == "event":
                key = c08_key(q.target)
                required[key] = min(required.get(key, CUT), q.start)
        self.dated = defaultdict(dict)
        for group in ("equity", "policy", "fx", "macro"):
            for event in load(self.root / "events" / (group + ".csv")):
                key = tuple(event[k] for k in ("economy", "family", "instrument", "event"))
                if key in required and event["date"] >= required[key].isoformat():
                    day, known = date.fromisoformat(event["date"]), date.fromisoformat(event["known"])
                    if known <= CUT:
                        self.dated[key][day] = known

    @cache
    def pinned(self, key):
        from base64 import b64decode
        route = "|".join((*key, "0"))
        if route not in self.pack["routes"]:
            return None
        digest = self.pack["routes"][route][0]
        encoded = self.pack["masks"][digest]
        assert digest == hashlib.sha256(encoded.encode()).hexdigest()
        flags = np.unpackbits(np.frombuffer(b64decode(encoded), dtype=np.uint8))
        return {BASE + int(offset)*DAY for offset in np.nonzero(flags)[0]}

    @cache
    def market_events(self, symbol, family):
        series = self.bars[symbol]
        if family.startswith("equity"):
            return set(series), local_extremes(series, int(family[6:])/100)
        assert family.startswith("sigma")
        return move_extremes(series, int(family[5:])/10, symbol in ("US2Y", "US10Y"))

    def calendar(self, question):
        target = question.target
        key = c08_key(target)
        dates = self.pinned(key)
        if dates is not None:
            events = self.dated[key]
        else:
            dates, candidates = self.market_events(target.instrument, target.family)
            events = candidates[target.event]
        complete = {d for d in events if question.start <= d <= CUT}
        return sorted(complete.union(d for d in dates if question.start <= d <= CUT)), complete

    @cache
    def sliced(self, symbol, start):
        return {t: x for t, x in self.bars[symbol].items() if t >= start}

    @cache
    def path(self, ticker, start, horizon, direction, is_yield):
        grid = [d for d in self.observations if d >= start]
        return market_returns(grid, self.sliced(ticker, start), horizon, direction, is_yield)

    def check(self, question):
        target = question.target
        phases = self.phases[target.economy]
        tapes = {s.signal: self.tapes[s.signal, question.start.year] for s, _ in question.sources}
        if target.mode == "event":
            calendar, events = self.calendar(question)
            return estimate(question, calendar, phases, tapes, events=events)
        grid = [d for d in self.observations if d >= question.start]
        state = regime(question, grid, lambda name: self.sliced(name, question.start), self.ip, self.fed)
        moves = self.path(target.instrument, question.start, target.horizon,
                          target.sign, target.family == "yield")
        return estimate(question, grid, phases, tapes, state=state, moves=moves)


def record_audit(directory, estimates):
    """Seal private numeric checks without reading or importing any sweep estimates."""
    info, residuals, rotations, states = zip(*estimates)
    directory.mkdir(parents=True, exist_ok=True)
    fields = list(dict.fromkeys(k for row in info for k in row))
    individual = directory / "independent.csv"
    with individual.open("x", newline="") as output:
        writer = csv.DictWriter(output, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        writer.writerows(info)
    curves = directory / "independent.npz"
    with curves.open("xb") as output:
        np.savez_compressed(output, cell=[r["cell"] for r in info], shift=np.vstack(rotations),
                            boot=residual_draws(residuals), state=np.vstack(states))
    for file in (Path(__file__), individual, curves):
        print(hashlib.sha256(file.read_bytes()).hexdigest(), file.name)


def comparison_empty(grid, strata, state, moves):
    absent = prospective(grid, {}, state, moves, 1, strata, 270)
    summary, weights = absent.estimates()
    return not weights and not summary["n"] and not summary["hits"] and not summary["pool"]


def checks():
    """Synthetic boundary checks, including missing-month and state handling."""
    def successive(k):
        y, m = divmod(k, 12)
        return date(2000+y, m+1, 1)

    records = [Reading(successive(i+1)-DAY, successive(i+1), math_value, True)
               for i, math_value in enumerate([1, 1, 0, 0, 0, 1, 1, 1])]
    assert list(assessments(records, "level", "C08").values()) == [1, 0]
    assert assessments(records[:3] + records[4:], "level", "C08") == {}
    constant = [Reading(successive(i+1)-DAY, successive(i+1), 1., True) for i in range(41)]
    assert assessments(constant, "z36", "mean") == {}
    last = constant[-1]
    continuous = constant[:-1] + [Reading(last.ref, last.released, 1.00000000001, True)]
    assert list(assessments(continuous, "level", "mean").values())[-1] == 0
    assert list(assessments(records, "diffusion", "50").values()) == [0]
    t = successive(30)
    points = {t - k*DAY: int(k == 180) for k in (30, 60, 90, 120, 180)}
    assert dict(previous_turns([t], points, 1, (30, 180))) == {t: True}
    assert not dict(previous_turns([t+DAY], points, 1, (30, 180)))
    dates = [t+i*DAY for i in range(80) if (t+i*DAY).weekday() < 5]
    trial = {d: i+1. for i, d in enumerate(dates)}
    short = market_returns([t], trial, 21, 1)[t]
    assert short.first == dates[1] and short.last == dates[22]
    assert short.days == (dates[2] - dates[1]).days
    missing = {d: trial[d] for d in dates[:4]+dates[12:]}
    assert not market_returns([t], missing, 21, 1)

    assert not assessments(fold_inputs(records, records[2].ref, CUT), "level", "C08")
    assert precomputed({records[7].released: (records[7].ref, 1, 1)}, records[1].ref, CUT)
    assert not precomputed({records[7].released: (records[7].ref, 1, 1)}, records[2].ref, CUT)
    shocks = [t+i*DAY for i in range(920) if (t+i*DAY).weekday() < 5]
    path = {d: 1. + .001 * (i % 2) for i, d in enumerate(shocks)}
    path[shocks[350]] = 1.5
    support, reversals = move_extremes(path, 2.5)
    assert shocks[350] in support and reversals["peak"][shocks[350]] == shocks[351]
    assert reversals["peak"] == move_extremes(path, 2, rate=True)[1]["peak"]
    assert shocks[290] in support and shocks[280] not in support
    states = price_conditions(path)
    assert states[shocks[350]]["bull"] and states[shocks[350]]["high"]
    assert states[shocks[351]]["dd20"] and states[shocks[351]]["bear"]
    assert states[shocks[350]]["high"] and not states[shocks[351]]["high"]
    restart = price_conditions({d: path[d] for i, d in enumerate(shocks) if i <= 350 or i > 360})
    assert not restart[shocks[361]]["dd10"] and "bull" not in restart[shocks[361]]
    path[shocks[380]] = 1.03
    drawdowns = local_extremes(path, 0.15)
    assert drawdowns["peak"][shocks[350]] == shocks[351]
    assert drawdowns["trough"][shocks[378]] == shocks[380]
    assert drawdowns["stabilisation"][shocks[380]] == shocks[380]

    # The onset from the left edge is censored. Its follower must stay suppressed.
    grid = [successive(i) for i in range(300)]
    known = {d: True for d in grid}
    outcomes = {d: Movement(d, d, (-1.)**(i//5), None) for i, d in enumerate(grid[1:])}
    pulses = {d: i in (0, 1, 5, 10, 11, 25) for i, d in enumerate(grid)}
    strata = dict(match_months(grid, {grid[0]-DAY: "A", grid[20]: "B"}))
    assert strata[grid[20]][1] == "A" and strata[grid[21]][1] == "B"
    sample = prospective(grid, pulses, known, outcomes, 1, strata, 270)
    assert sample.anchors == [grid[10], grid[25]] and sample.observed == 5
    assert list(components([t+i*DAY for i in (0, 270, 540, 811)], 270)) == [t, t+811*DAY]
    tape = {d: int(i % 16 == 3) for i, d in enumerate(grid)}
    changes = np.array([0, 24, 56, 64, 77, 128, 201])
    window = (30, 270)
    ref = dict(previous_turns(grid, tape, 1, window))
    shifted = rotated(grid, tape, 1, window, changes)
    history = prospective(grid, ref, known, outcomes, 1, strata, 270)
    events = grid[12::15]
    retrospective_history = retrospective(events, ref, strata, 270)
    scores = forward_null(grid, history, shifted, known, 270)
    event_scores = event_null(grid, retrospective_history, shifted)
    assert np.isfinite(scores).all() and np.isfinite(event_scores).all()
    for i, lag in enumerate(changes):
        moved = {d: tape[grid[(j-lag) % len(grid)]] for j, d in enumerate(grid)}
        fires = dict(previous_turns(grid, moved, 1, window))
        assert shifted[:, i].tolist() == [fires.get(t, False) for t in grid]
        forward = prospective(grid, fires, known, outcomes, 1, strata, 270)
        baseline = retrospective(events, fires, strata, 270)
        assert abs(scores[i] - forward.estimates()[0]["score"]) < 1e-12
        assert abs(event_scores[i] - baseline.estimates()[0]["score"]) < 1e-12
    for i, d in enumerate(grid):
        if i % 18 == 0:
            continue
        known[d] = i % 7 in (0, 3, 4)
    del known[grid[5]]
    flags = permuted_state(grid, known, "synthetic", 1970, "USA", len(changes))
    assert not flags[5].any() and (flags.sum(axis=0) == sum(known.values())).all()
    comp = prospective(grid, ref, known, outcomes, 1, strata, 270)
    nominal = {d: True for d in known}
    rerandom = forward_null(grid, comp, flags, ref, 270)
    for i in range(len(changes)):
        model = {d: bool(flags[j, i]) for j, d in enumerate(grid) if d in nominal}
        new_result = prospective(grid, ref, model, outcomes, 1, strata, 270)
        expected = new_result.estimates()[0].get("score")
        assert (np.isnan(rerandom[i]) and expected is None) or abs(rerandom[i] - expected) < 1e-12
    draws = residual_draws([history.estimates()[1], retrospective_history.estimates()[1]])
    assert draws.shape == (2, 2000) and (draws.std(axis=1) > 0).all()
    from types import SimpleNamespace
    legs = ((SimpleNamespace(series="one", signal=0), 1),
            (SimpleNamespace(series="two", signal=1), -1))
    include = {0: tape, 1: {d: -1 for d in grid}}
    target = SimpleNamespace(mode="forward", sign=1)
    test = Question(0, 11, legs, window, "bull", target, date(1970, 1, 1))
    policies = {grid[0]-DAY: "A", grid[20]: "B"}
    measured, block, roll, permute = estimate(test, grid, policies, include,
                                               state=known, moves=outcomes)
    assert measured["n"] == len(comp.anchors)
    assert block == comp.estimates()[1]
    assert roll.shape == permute.shape == (1000,)
    assert comparison_empty(grid, strata, known, outcomes)
    # Last available close and expiry dates are inclusive.
    assert dict(available(grid[:2], {grid[0]-7*DAY: 1}, 7)) == {grid[0]: 1}
    assert not dict(available(grid[:2], {grid[0]-8*DAY: 1}, 7))
    assert completed_months(grid, grid[2], grid[5]) == grid[2:5]
    vol = realised_volatility(trial, 21)
    assert min(vol) == dates[21] and min(vol.values()) > 0
    assert dates[15] not in realised_volatility(missing, 5)
    for length in (2, 13, 47, 48, 49, 90, 1000):
        shifts = offsets("synthetic", length)
        assert shifts.min() >= 24 and (shifts % length != 0).all()
        if length >= 48:
            assert shifts.max() <= length - 24


def run(work, destination, cells=None):
    verify_discovery(work)
    if cells is None:
        cells = [int(r["cell"]) for r in load(HERE / "audit_cells.csv")]
        assert cells == audit_cells(HERE)
    plan = list(questions(HERE, cells))
    discovery = DiscoveryData(work, plan)
    record_audit(destination, (discovery.check(q) for q in plan))


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work", type=Path, help="Root of restricted source staging tree")
    parser.add_argument("--save", type=Path, help="New directory for private numeric checks")
    options = parser.parse_args()
    checks()
    print("Synthetic independent B checks passed")
    if options.work or options.save:
        if not (options.work and options.save):
            parser.error("Discovery audit requires both --work and --save")
        run(options.work, options.save)
