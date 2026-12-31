"""Movers history. All close arrays and complete paths are private to this process."""
from __future__ import annotations

import base64
import gzip
import json
import math
import time
from collections import Counter
from dataclasses import dataclass, replace
from datetime import date
from pathlib import Path
from sys import float_info

import numpy as np

from . import core, moves, moves_feeds as feeds

LOOKBACKS = (1, 2, 5, 10, 20, None)
NEXT = (1, 2, 5)
MIN_RANK = 120
VERSION = 2  # The unchanged v1 ranks get an optional cache of this year's round steps.
PRECISION = .001  # moves.json and event moves are published to three decimal places


def _adjust(series, unit, calendar, rolls, excluded, sessions=None):
    """Remove the return *ending* on a verified switch and remove its session from the clock.

    Chain new contracts onto the earlier basis. Even a common multiplier from a
    FUTURE roll can otherwise round a past 2σ event below the threshold. Never
    bridge an invalid roll quote or silently shorten a window at a doubtful close.
    """
    d, c = series.d, series.c
    if not len(d) or np.any(d[1:] <= d[:-1]):
        raise ValueError("Need ordered, unique closes")
    good = ~moves.rejected(d, excluded)
    if unit == "%":
        good &= c > 0
    clock = moves.session_clock(d, calendar) if sessions is None else sessions.copy()
    barrier = np.zeros(len(d), dtype=int)
    if rolls:
        adjustment = np.ones(len(d)) if unit == "%" else np.zeros(len(d))
        keep = np.ones(len(d), dtype=bool)
        for day in sorted(rolls):
            i = int(d.searchsorted(np.datetime64(day)))
            if not 0 < i < len(d):
                continue
            # A switch that fell in a hole still separates two contracts.
            if d[i] != np.datetime64(day) or not (good[i - 1] and good[i]):
                barrier[i] = 1
            elif unit == "%":
                adjustment[i] = c[i - 1] / c[i]
            else:
                adjustment[i] = c[i - 1] - c[i]
            if d[i] == np.datetime64(day):
                keep[i] = False
                clock[i] = max(0, clock[i] - 1)
        c = c * adjustment.cumprod() if unit == "%" else c + adjustment.cumsum()
        d, c, good = d[keep], c[keep], good[keep]
        clock, barrier = np.cumsum(clock)[keep], np.cumsum(barrier)[keep]
    else:
        clock = np.cumsum(clock)
    return d, c, good, clock, barrier


@dataclass
class Tape:
    """Private arrays, including the exact close at which each outcome is observable."""
    days: np.ndarray
    windows: dict
    forward: dict
    targets: dict
    clock: np.ndarray
    unit: str


def measurements(series: core.Series, calendar="", loose=False, *, unit=None, rolls=(), excluded=(), raw_only=False, sessions=None,
                 horizons=moves.HORIZONS):
    """Vector equivalent of moves.measure on every prefix, plus exact forward sessions.

    The winning row sets the move unit. One nonpositive old oil close must not turn
    a whole percentage history into points. Signed rates and points remain valid.
    """
    unit = unit or series.label
    d, c, good, clock, barrier = _adjust(series, unit, calendar, rolls, excluded, sessions)
    end = np.arange(len(d))
    factor = 100.0 if unit == "bp" and series.meta.get("unit") == "%" else 1.0
    switches = moves.switch_blocks(d, rolls) if rolls else None

    def change(a, b, valid):
        ok = valid & good[a] & good[b] & (barrier[a] == barrier[b])
        with np.errstate(divide="ignore", invalid="ignore", over="ignore"):
            v = (c[b] / c[a] - 1) * 100 if unit == "%" else (c[b] - c[a]) * factor
        if switches is not None:
            # At a seam the same quote on two bases can differ by round-off alone.
            flat = (switches[a] != switches[b]) & np.isclose(c[a], c[b], rtol=1e-14, atol=0)
            v[flat] = 0
        return np.where(ok & np.isfinite(v), v, np.nan)

    result, trade_clock = moves.rolling(clock, loose, change, ~good, switches, raw_only=raw_only, horizons=horizons)
    if raw_only:
        return d, result
    forward, targets = {}, {}
    for h in NEXT:
        j = np.minimum(np.searchsorted(trade_clock, trade_clock + h), len(d) - 1)
        forward[h] = change(end, j, trade_clock[j] - trade_clock == h)
        targets[h] = j
    return Tape(d, result, forward, targets, trade_clock, unit)


def measure_all(series: core.Series, calendar="", loose=False, *, unit=None, rolls=(), excluded=(), targets=None, horizons=moves.DAILY):
    tape = measurements(series, calendar, loose, unit=unit, rolls=rolls, excluded=excluded, horizons=horizons)
    if targets is not None:
        targets.update(tape.targets)
    return tape.days, tape.windows, tape.forward


def bands(sigma):
    """Indices 0..11, from <= -5 to >= +5. -1 means no usual day."""
    z = np.asarray(sigma)
    size = np.minimum(np.abs(np.nan_to_num(z)), 5).astype(int)
    return np.where(np.isfinite(z), np.where(z < 0, 5 - size, 6 + size), -1)


def round_step(target, tick=PRECISION):
    """Closest round step in linear distance. On a tie prefer the smaller legal step."""
    floor = max(PRECISION, tick)
    power = 10.0 ** math.floor(math.log10(max(target, floor)))
    choices = (k * power for k in (1, 2, 2.5, 5, 10))
    return min((x for x in choices if x >= floor - 1e-12), key=lambda x: round(abs(x - target) / power, 12))


def _valid_step(x):
    return (type(x) in (int, float) and PRECISION <= x <= float_info.max
            and math.isclose(x, round_step(x), rel_tol=1e-12))


def _tick(series, unit, last):
    """Infer the observed quote grid through year-end, converted to the move unit.

    A fund's adjusted or an unrounded series need not have a coarser grid
    than the publication precision. Never publish the underlying quote.
    """
    start, end = _year_bounds(last)
    c = series.c[(series.d >= start) & (series.d < end)]
    if len(c) < 2:
        c = series.c[:-1]
    if unit == "%":
        c = c[c > 0]
    if not len(c):
        return PRECISION
    tick = series.meta.get("tick_size")
    if not isinstance(tick, (int, float)) or not math.isfinite(tick) or tick <= 0:
        # Observe the grid on single changes, not on h-day sums. Avoid treating
        # one isolated large change in a young issue as its minimum tick.
        diffs = np.abs(np.diff(c))
        diffs = diffs[diffs > 1e-9]
        if len(diffs) < 3:
            return PRECISION
        tick = np.gcd.reduce(np.rint(diffs * 1e6).astype(np.int64)) / 1e6
    if unit == "%":
        tick *= 100 / c[-1]
    elif unit == "bp" and series.meta.get("unit") == "%":
        tick *= 100
    return max(PRECISION, float(tick))


def _year_bounds(last):
    return np.datetime64(date(last.year - 10, 1, 1)), np.datetime64(date(last.year, 1, 1))


def size_step(days, move, last, tick=PRECISION):
    """Use the ten complete years to last December, even for the 1Y view.

    A new listing with no prior-year windows starts from its available past.
    The ranks file freezes that first estimate until the next January.
    """
    start, end = _year_bounds(last)
    sample = np.abs(move[(days >= start) & (days < end) & np.isfinite(move)])
    if not len(sample):
        sample = np.abs(move[(days < np.datetime64(last)) & np.isfinite(move)])
    target = float(np.percentile(sample, 99)) / 5 if len(sample) else 0
    return round_step(target, tick)


def size_bands(move, step):
    """Mirror edges away from zero. Absorb only floating error at exact decimal ticks."""
    x = np.asarray(move)
    quotient = x / step
    nearest = np.rint(quotient)
    on_edge = (nearest != 0) & (np.abs(x - nearest * step) <= 1e-12)
    return bands(np.where(on_edge, nearest, quotient))


def _tails(b):
    return ((b >= 0) & (b <= 2)) | (b >= 9)


def percentile(past, today):
    """Size in the row's own unit, not its sigma. Ignore floating noise on repeated decimal ticks."""
    sample = np.abs(np.asarray(past))
    sample = sample[np.isfinite(sample)]
    if today is None or not math.isfinite(today) or len(sample) < MIN_RANK:
        return None
    delta = sample - abs(today)
    equal = np.abs(delta) <= 1e-12
    return float(100 * (np.count_nonzero((delta < 0) & ~equal) + np.count_nonzero(equal) / 2) / len(sample))


def separate(start, ends):
    """Earliest eligible end wins. Sharing a boundary close is allowed."""
    last, times = -1, 0
    for i, j in zip(start[ends].tolist(), ends.tolist()):
        if i >= last:
            times += 1
            last = j
    return times


# Five-point spacing through 90, one point through 100. No dates on the grid.
GRID = (*range(0, 90, 5), *range(90, 101))


def _number(x, places=3):
    if x is None or not math.isfinite(x):
        return None
    y = round(float(x), places)
    return int(y) if y.is_integer() else y


def _median(values):
    """Partition a private copy to find the central order statistics."""
    if not len(values):
        return None
    lo, hi = (len(values) - 1) // 2, len(values) // 2
    values.partition((lo, hi))
    return _number((values[lo] + values[hi]) * .5)


def _summary(window, ends, forward, normalized):
    """Days, times, then median, cases, continued, median σ and σ cases per next horizon."""
    if not len(ends):
        return []
    out = [len(ends), separate(window.start, ends)]
    signs = np.sign(window.move[ends])
    for n in NEXT:
        values = forward[n][ends]
        complete = np.isfinite(values)
        v = values[complete]
        same = np.count_nonzero(signs[complete] * v > 0)
        z = normalized[n][ends]
        z = z[np.isfinite(z)]
        out.extend((_median(v), len(v), int(same), _median(z), len(z)))
    return out


EMPTY = [0, 0, *([None, 0, 0, None, 0] * len(NEXT))]


def _table(window, band, size, ends, forward, normalized, days):
    def rows(groups):
        bins = groups[ends]
        return [_summary(window, ends[bins == k], forward, normalized) for k in range(12)]

    samples = np.abs(window.move[ends])
    q = [] if len(ends) < MIN_RANK else [_number(x, 4) for x in np.percentile(samples, GRID)]
    # Use the denominator that was known just before each historical move.
    usual = window.base[window.start[ends]]
    span = []
    if np.any(np.isfinite(usual)):
        peak = np.nanargmax(usual)
        span = [_number(np.nanmin(usual), 6), _number(usual[peak], 6), str(days[ends[peak]])[:7]]
    return dict(b=rows(band), s=rows(size), u=int(np.count_nonzero(band[ends] < 0)),
                a=_summary(window, ends, forward, normalized) or EMPTY, q=q, span=span)


def _today(row, captured, excluded, *, starts=None):
    """The actual contract/print used by this edition, before display rounding."""
    s, calendar, loose, doubt = captured
    bases = {}
    if starts is None:
        starts = {}
    raw = moves.measure(s, calendar, loose, excluded=doubt | moves.quarantined(s.meta), starts=starts, bases=bases)
    if row["last"] != str(s.d[-1]) or row["unit"] != s.label:
        raise ValueError("Row and captured closes disagree")
    out = {}
    values = row["move"] + row.get("m34", [])
    sigmas = row["sigma"] + row.get("s34", [])
    for k, h in enumerate(moves.DAILY[:len(values)]):
        pair = raw[h]
        if pair and not excluded.intersection((str(s.d[starts[h]]), row["last"])):
            move, sigma = pair
            if _number(move) == values[k] and _number(sigma, 2) == sigmas[k]:
                out[h] = move, sigma, bases[h]
    return out


RECENT = 90  # 60 selected dates, their 20-session starts and room for gaps.


def _privacy_blocks(windows, forward, targets, tails, days, own, line, starts, late):
    """A persistent trend can put *every* day in a tail, disclosing a daily path.

    Count all endpoints across all published horizons, including next moves and today's
    already public windows. Split dense runs long enough to rank (half a short
    series, minimum a month). Do not publish a move that bridges the split, even
    via a longer horizon. Dates and aggregate statistics still cover every event.
    """
    used = np.zeros(len(forward[1]), dtype=bool)
    events = np.zeros_like(used)
    reserved = {len(used) - 1}
    for h, w in windows.items():
        tail = tails[h]  # union of the two tails, including moves without a usual day
        events[tail] = True
        used[w.start[tail]] = True
        reserved.add(int(w.start[-1]))
    used |= events
    used[list(reserved)] = True
    for h in NEXT:
        used[targets[h][events & np.isfinite(forward[h])]] = True
    # Leave space for a late settlement added to the current publication.
    limit = min(MIN_RANK, max(21, len(used) // 2)) - int(late)
    # Reserve the whole recent interval before encoding any history event.
    # A delivery can print on a date removed from the roll-adjusted history.
    # Count that date too, without raising the limit of the original tape.
    books = own.meta.get("_books", {})
    recent = [own.d[-RECENT:], *(np.asarray(b[0][-RECENT:], "datetime64[D]") for b in books.values())]
    timeline = np.unique(np.concatenate([days, *recent]))
    timeline = timeline[timeline <= own.d[-1]]
    positions = timeline.searchsorted(days)
    reserved = set(positions[list(reserved)])
    # A current single-delivery move can start elsewhere than the front-month window.
    for start in starts.values():
        reserved.add(int(timeline.searchsorted(own.d[start])))
    dense = np.zeros(len(timeline), dtype=bool)
    dense[positions] = used
    dense[-RECENT:] = True
    used = dense
    gaps = np.r_[-1, np.flatnonzero(~used), len(used)]
    split = np.zeros_like(used)
    for k in np.flatnonzero(np.diff(gaps) > limit):
        # Cut from the right so the edition's own already public moves stay together.
        left, right = gaps[k], gaps[k + 1]
        while right - left > limit:
            i = min(right - limit + 1, min(reserved))
            if i <= left + 1:
                break
            split[i] = True
            right = i
    # Even below the month minimum, avoid exposing the entire life of a
    # new series. Isolate a close outside the already public latest windows.
    if len(used) < limit:
        for i in range(len(used)):
            if i not in reserved:
                split[i:i+2] = True
                break
    # Very short tapes can have a public 20d link wider than the permitted
    # dense run. Isolate its old endpoint so no other release can extend it.
    if len(used) - min(reserved) >= limit:
        left = len(used) - limit + 1
        while left < len(used) and len(used) - left + sum(i < left for i in reserved) >= limit:
            left += 1
        split[left] = True
        for i in reserved:
            if i < left:
                split[i:i+2] = True
    # No new links outside the reserved interval, or across *any* sheet cut.
    line.cuts = tuple(str(d) for d in timeline[split])
    line.floor = str(timeline[-min(RECENT, len(timeline))])
    return np.cumsum(split)[positions]


def comparison(values, current):
    """Use precisely the same earlier finite ends for the average and percentile."""
    sample = np.abs(values[np.isfinite(values)])
    p = percentile(sample, current)
    return (math.floor(p) if p is not None else None,
            _number(sample.mean(), 6) if len(sample) else None)


def detail(row, line, captured, *, fixed=(), averages=None):
    """Build one public sheet and its small table entry, using eligible past ends only."""
    s = line.series
    if str(s.d[-1]) != row["last"]:
        raise ValueError("History does not end on this close")
    excluded = line.doubt | line.quarantine
    raw_starts = {}
    today = _today(row, captured, excluded, starts=raw_starts)
    targets = {}
    horizons = moves.DAILY if averages is not None else moves.HORIZONS
    d, windows, forward = measure_all(s, line.calendar, line.loose, unit=row["unit"], rolls=line.rolls,
                                      excluded=excluded, targets=targets, horizons=horizons)
    last = s.d[-1].astype(object)
    starts = [int(d.searchsorted(np.datetime64(core.shift_year(last, years)))) if years else 0 for years in LOOKBACKS]
    # Even if a bad endpoint was removed, the cutoff remains the actual row date.
    stop = int(d.searchsorted(s.d[-1]))
    days = d.astype(str)
    price = row["unit"] == "%"
    left = dict(doubt=len(line.doubt), quarantine=len(line.quarantine), roll=s.n - len(d),
                price=int(np.count_nonzero(s.c <= 0)) if price else 0)
    doc = dict(version=VERSION, id=row["id"], name=row["name"], group=row["group"], unit=row["unit"], asof=row["last"],
               first=str(days[0]), source=list(line.source), left=left, chart=line.chart,
               move=row["move"], sigma=row["sigma"], band=[], h=[])
    if averages is not None:
        doc.update(move=row["move"] + row["m34"], sigma=row["sigma"] + row["s34"])
        averages.update(first=doc["first"], last=row["last"], m34=row["m34"], p34=[], long=[])
    if line.chart and line.chart_first and line.chart_first > doc["first"]:
        doc["chartFirst"] = line.chart_first
    if line.chart and line.chart_last and line.chart_last < doc["asof"]:
        doc["chartLast"] = line.chart_last
    # Today and the previous calendar year may have different vol regimes.
    # One step per market and horizon is shared by all six lookbacks.
    tick = _tick(s, row["unit"], last)
    steps, groups, tails = {}, {}, {}
    for k, (h, w) in enumerate(windows.items()):
        cached = fixed[k] if k < len(fixed) else None
        step = cached if _valid_step(cached) else None
        steps[h] = step or size_step(d, w.move, last, tick)
        band, size = bands(w.sigma), size_bands(w.move, steps[h])
        groups[h] = band, size
        tails[h] = np.flatnonzero(_tails(band[:stop]) | _tails(size[:stop]))
    normalized = {h: forward[h] / (moves.TO_SD * windows[h].base) for h in NEXT}
    late = row["group"] in ("Bonds", "Rates") and row["name"].startswith(("Japan ", "Germany ", "France", "Spain", "Italy"))
    block = _privacy_blocks(windows, forward, targets, tails, d, captured[0], line, raw_starts, late)
    if block[-1]:
        doc["source"].append("A few event values are hidden to keep the daily series private.")
    rank = dict(first=doc["first"], last=row["last"], move=row["move"], p=[])
    one = windows[1]
    # Measure a retracement in the same units as the initial move, including a price's changed base.
    retrace = forward[1] * (1 + one.move / 100 if price else 1)
    giveback = -np.sign(one.move) * retrace
    # Exactly 80% must stay unflagged, even after converting two percentage changes.
    check = (np.abs(one.sigma) >= 5) & (giveback - .8 * np.abs(one.move) > 1e-12)
    for h in horizons:
        current, z, usual = today.get(h, (None, None, None))
        doc["band"].append(int(bands(z)) if z is not None else None)
        w, tables, ranks, events, means = windows[h], [], [], [], []
        band, size = groups[h]
        current_size = int(size_bands(current, steps[h])) if current is not None else None
        eligible = np.flatnonzero(np.isfinite(w.move[:stop]))
        for start in starts:
            ends = eligible[eligible.searchsorted(start):]
            # Reuse identical tables on young contracts. Max still means all dates held.
            if not tables or tables[-1]["a"][0] != len(ends):
                table = _table(w, band, size, ends, forward, normalized, days)
                p, mean = comparison(w.move[ends], current)
            tables.append(table)
            # A displayed 90th or 99th must actually have reached that threshold.
            ranks.append(p)
            means.append(mean)
        for j in tails[h]:
            mask = block[j] != block[w.start[j]]
            after = [None if block[j] != block[targets[n][j]] else _number(forward[n][j]) for n in NEXT]
            events.append([str(days[j]), str(days[w.start[j]]), int(band[j]), None if mask else _number(w.move[j]),
                           None if mask else _number(w.sigma[j], 2), *after, int(check[j]), int(size[j])])
        doc["h"].append(dict(step=steps[h], sizeBand=current_size, usual=_number(usual, 6),
                             tables=tables, events=events))
        if averages is not None:
            averages["long"].append(means)
        if h in moves.HORIZONS:
            rank["p"].append(ranks)
        else:
            averages["p34"].append(ranks)
    return doc, rank


# Limits apply to the actual bytes the artifact will publish, including any base64 wrapper.
MAX_DETAIL = 180_000
MAX_INDEX = 200_000
MAX_TOTAL = 25_000_000
MAX_SECONDS = 300


def _json(obj):
    return json.dumps(obj, separators=(",", ":"), allow_nan=False, ensure_ascii=False).encode()


def _columns(doc):
    """One copy of each date and its next moves. No non-event dates or quote fields.

    Date columns are days since the preceding event (initially first), a bit
    per horizon plus the check flag, and the three next moves. Event columns
    are the pair of unrounded bands, days back, move and sigma, in date order.
    """
    by_day = {}
    for i, horizon in enumerate(doc["h"]):
        for end, start, band, move, z, a, b, c, check, size in horizon["events"]:
            day = date.fromisoformat(end)
            row = by_day.setdefault(day, [check << len(doc["h"]), a, b, c, []])
            row[0] |= 1 << i
            row[4].append(((band + 1) * 12 + size, (day - date.fromisoformat(start)).days, move, z))
    prior = date.fromisoformat(doc["first"])
    dates, events = [], []
    for day, (mask, a, b, c, values) in sorted(by_day.items()):
        dates.append(((day - prior).days, mask, a, b, c))
        events.extend(values)
        prior = day
    return dates, events


def _integers(values, scale=None):
    """Unsigned variable-length integers. Signed columns reserve zero for missing."""
    data = bytearray()
    for value in values:
        n = value
        if scale:
            if value is None:
                n = 0
            else:
                tick = round(value * scale)
                n = 2 * tick + 1 if tick >= 0 else -2 * tick
        while n >= 128:
            data.append(128 | (n & 127))
            n >>= 7
        data.append(n)
    return data


def _packed(doc, dates, events, scale, zscale):
    headers = [{k: v for k, v in h.items() if k != "events"} for h in doc["h"]]
    header = dict(doc, h=headers, count=len(dates), scale=scale, zscale=zscale)
    data = bytearray(_json(header) + b"\n")
    if dates:
        delta, mask, a, b, c = zip(*dates)
        band, age, move, z = zip(*events)
        data.extend(_integers(delta))
        data.extend(mask)
        for column in (a, b, c):
            data.extend(_integers(column, scale))
        data.extend(band)
        data.extend(_integers(age))
        data.extend(_integers(move, scale))
        data.extend(_integers(z, zscale))
    return data


def encode(doc):
    """Short sheets are plain JSON. Long ones store only the same derived fields.

    For exceptionally large sheets only the event readings are rounded, at
    most to tenths and never past a band step. Band membership and all
    summaries are unchanged. The reader displays the stored precision.
    """
    raw = _json(doc)
    if len(raw) <= 26_000:
        return raw
    dates, events = _columns(doc)
    step = min(h["step"] for h in doc["h"])
    for scale, zscale in ((1000, 100), (100, 100), (100, 10), (10, 100), (10, 10), (1000, 10)):
        if step * scale < 1:
            continue
        packed = _packed(doc, dates, events, scale, zscale)
        zipped = gzip.compress(packed, compresslevel=6, mtime=0)
        body = _json(dict(version=VERSION, id=doc["id"], asof=doc["asof"], gzip=base64.b64encode(zipped).decode("ascii")))
        if len(body) <= MAX_DETAIL:
            return body
    raise ValueError("History detail exceeds publication budget")


def unavailable(row):
    """A failed history never removes a row or leaves a stale percentile behind."""
    first = row["last"]
    empty = dict(b=[[] for _ in range(12)], s=[[] for _ in range(12)], u=0, a=EMPTY, q=[], span=[])
    doc = dict(version=VERSION, id=row["id"], name=row["name"], group=row["group"], unit=row["unit"],
               first=first, asof=first, unavailable=True, source=["History is unavailable for this close."],
               left=dict(doubt=0, quarantine=0, roll=0, price=0), chart=None,
               move=row["move"], sigma=row["sigma"], band=[None] * len(moves.HORIZONS),
               h=[dict(step=None, sizeBand=None, usual=None, tables=[empty] * len(LOOKBACKS), events=[]) for _ in moves.HORIZONS])
    return doc, dict(first=first, last=first, move=row["move"], p=[[None] * len(LOOKBACKS) for _ in moves.HORIZONS])


def _previous_steps(out, read):
    """Recover annual steps separately from ranks. Late rows can lose a rank but keep their step."""
    def local():
        return (out / "moves_rank.json").read_bytes()

    def published():
        return read(feeds.PUBLISHED + "moves_rank.json", timeout=8, waits=(0, 1))

    for load in (published, local) if read else (local,):
        try:
            index = json.loads(load())
            if index.get("version") == 1 and isinstance(index.get("steps"), dict):
                return index["steps"]
        except (*feeds.FAILED, AttributeError):
            continue
    return {}


def save_averages(out, edition, rows):
    doc = dict(version=1, asof=edition["asof"], built_at=edition["built_at"],
               horizons=moves.DAILY, lookbacks=LOOKBACKS, rows=rows)
    moves.check_price_free(doc)
    (out / "moves_avg.json").write_bytes(_json(doc))


def _five(doc):
    return dict(doc, **{k: doc[k][:len(moves.HORIZONS)] for k in ("move", "sigma", "band", "h")})


def publish(out: Path, rows, captured, history, older, *, read=None, stamp=None):
    """Build and size-check the entire supplement in memory. Publish the index last."""
    from . import moves_sources
    from .build import slug

    start = time.monotonic()
    lines = moves_sources.prepare(rows, captured, history, older)
    prior = _previous_steps(out, read)
    files, ranks, steps, averages, fallback = {}, {}, {}, {}, {}
    failed = 0
    for row in rows:
        sid = row["id"]
        key = slug(sid)
        if key in files or not key or sid in ranks:
            raise ValueError("Ambiguous Movers id")
        if time.monotonic() - start > MAX_SECONDS - 5:
            raise TimeoutError("Movers supplement exceeded build time")
        anchor = [row["last"][:4], row["unit"]]
        previous = prior.get(sid)
        fixed = []
        if isinstance(previous, list) and previous[:2] == anchor and len(previous) == 2 + len(moves.HORIZONS):
            fixed = [x if _valid_step(x) else None for x in previous[2:]]
            steps[sid] = [*anchor, *fixed]
        try:
            extra = {} if stamp and "m34" in row else None
            doc, rank = detail(row, lines[sid], captured[id(row)], fixed=fixed, averages=extra)
            try:
                body = encode(doc)
            except ValueError:
                if extra is None:
                    raise
                doc = _five(doc)
                body = encode(doc)
            if extra is not None:
                if len(doc["h"]) == len(moves.DAILY):
                    fallback[key] = encode(_five(doc))
                averages[sid] = dict(extra, sheet34=len(doc["h"]) == len(moves.DAILY))
            steps[sid] = [*anchor, *(h["step"] if h["tables"][-1]["a"][0] else old
                                     for h, old in zip(doc["h"], fixed or [None] * len(moves.HORIZONS)))]
        except Exception as exc:  # noqa: BLE001 - safely isolate a missing or malformed market
            failed += 1
            lines.pop(sid, None)  # No card can point at a sheet that failed to build.
            print(f"Movers history: {key} unavailable ({type(exc).__name__})")
            doc, rank = unavailable(row)
            body = _json(doc)
        files[key] = body
        ranks[sid] = dict(rank, slug=key)
    index = _json(dict(version=1, rows=ranks, steps=steps))
    total = len(index) + sum(map(len, files.values()))
    # Only retry the largest sheets if the combined budget is exceeded.
    # The first five columns keep the same privacy cuts as the longer format.
    if total > MAX_TOTAL and averages:
        for sid in sorted(averages, key=lambda k: -len(files[ranks[k]["slug"]])):
            if total <= MAX_TOTAL or time.monotonic() - start >= MAX_SECONDS - 5:
                break
            if not averages[sid]["sheet34"]:
                continue
            key = ranks[sid]["slug"]
            short = fallback[key]
            if len(short) < len(files[key]):
                total -= len(files[key]) - len(short)
                files[key] = short
                averages[sid]["sheet34"] = False
    if len(index) >= MAX_INDEX or total > MAX_TOTAL or any(len(b) > MAX_DETAIL for b in files.values()):
        raise ValueError("Movers publication exceeds budget")
    directory = out / "moves_history"
    directory.mkdir(parents=True, exist_ok=True)
    for key, data in files.items():
        (directory / f"{key}.json").write_bytes(data)
    (out / "moves_rank.json").write_bytes(index)
    if stamp:
        save_averages(out, stamp, averages)
    print(f"Movers history: {len(files)} files, {failed} unavailable, {total} bytes, "
          f"largest {max(map(len, files.values()), default=0)}, ranks {len(index)} in {time.monotonic() - start:.1f}s")
    return lines


# ---- Follow-through scanner. The same iteration issues the last card and scores historical dates. ----
@dataclass(frozen=True)
class Rule:
    floor: float = 2
    minimum: int = 30
    share: int = 70
    simple: bool = False  # rules 1–3 only, for the replay control


@dataclass
class Outcomes:
    """By start date: move and σ. By finish date: cumulative counts for normal."""
    move: np.ndarray
    sigma: np.ndarray
    total: np.ndarray
    up: np.ndarray
    down: np.ndarray
    later: np.ndarray  # the same length, but starting at the next close

    @classmethod
    def at_close(cls, tape, k, *, shifted=None):
        move = tape.forward[k]
        sigma = move / (moves.TO_SD * tape.windows[k].base)
        if shifted is not None:  # Replay only. Move and its contemporaneous scale travel together.
            available = (shifted >= 0) & np.isfinite(move)
            move = np.where(available, move[shifted], np.nan)
            sigma = np.where(available, sigma[shifted], np.nan)

        def completed(mask):
            return np.bincount(tape.targets[k][mask], minlength=len(move)).cumsum()

        later = np.full(len(move), np.nan)
        later[:-1] = np.where(np.diff(tape.clock) == 1, move[1:], np.nan)
        return cls(move, sigma, completed(np.isfinite(move)), completed(move > 0), completed(move < 0), later)


@dataclass
class Card:
    """Unrounded and prior-only. Actual subsequent returns are looked up separately."""
    i: int
    h: int
    k: int
    tier: str
    direction: int
    floor: float
    n: int
    hits: int
    normal: float
    older: int
    recent: int
    median: float
    mean: float
    gain: float | None
    loss: float | None
    worst: float
    worst_i: int
    later: int      # of the same cases, wins counted from the next close (shown, never a gate)
    later_n: int
    age: int = 1


def separate_cases(start, events, target, valid):
    """An oldest-first selection is prefix-stable. The next start may share the boundary close."""
    eligible = events[valid[events]]
    keep = []
    last = -1
    for i, a, b in zip(eligible.tolist(), start[eligible].tolist(), target[eligible].tolist()):
        if a >= last:
            keep.append(i)
            last = b
    return np.asarray(keep, dtype=int)


def _passes(n, wins, normal_wins, total, older, rule):
    """All rate gates use integer counts, including exact ties at the cut-offs."""
    if n < 10 or 100 * wins < rule.share * n:
        return False
    if rule.simple:
        return True
    if 10 * (wins * total - normal_wins * n) < n * total:
        return False
    if n < rule.minimum:
        return True
    for hits, size in ((older, n // 2), (wins - older, n - n // 2)):
        if 5 * hits < 3 * size or hits * total <= normal_wins * size:
            return False
    # P[Binomial(n,p) >= wins], inclusive. Imported only by the optional scanner.
    from scipy.special import betainc
    return betainc(wins, n - wins + 1, normal_wins / total) <= .05


def _sizes(outcomes, cases, direction):
    after = direction * outcomes.later[cases]
    later = int(np.count_nonzero(after > 0)), int(np.count_nonzero(np.isfinite(after)))
    values = direction * outcomes.sigma[cases]
    valid = np.isfinite(values)
    z = values[valid]
    if not len(z):
        return math.nan, math.nan, None, None, math.nan, -1, *later
    gains, losses = z[z > 0], z[z < 0]
    worst = int(z.argmin())
    return (float(np.median(z)), float(z.mean()), float(gains.mean()) if len(gains) else None,
            float(losses.mean()) if len(losses) else None, float(z[worst]), int(cases[valid][worst]), *later)


def _thin_chance(outcomes, complete, n, t):
    """Expected thin rows for one look under random draws from this market's prior outcomes.

    Preserve flats and the empirical size distribution. Apply the size tests as well as both
    directional share tests. Summing expectations across looks needs no independence assumption.
    """
    pool = np.flatnonzero(complete)
    rng = np.random.default_rng(20261227)
    draw = rng.choice(pool, (4096, n))
    raw, z = outcomes.move[draw], outcomes.sigma[draw]
    usable = np.isfinite(z).any(axis=1)
    if not usable.any():
        return 0.
    raw, z = raw[usable], z[usable]
    med, avg = np.nanmedian(z, axis=1), np.nanmean(z, axis=1)
    count = 0
    for sign, normal in ((1, outcomes.up[t]), (-1, outcomes.down[t])):
        hits = np.sum(sign * raw > 0, axis=1)
        count += np.count_nonzero((10 * hits >= 7 * n) & (10 * (hits * len(pool) - normal * n) >= n * len(pool))
                                  & (sign * med * moves.TO_SD >= .25) & (sign * avg > 0))
    return count / len(draw)


def _candidates(tape, h, k, events, outcomes, rule, chance, starts):
    """One sign at a time. Search completed endpoints, never merely past event dates."""
    w, target = tape.windows[h], tape.targets[k]
    valid = np.isfinite(outcomes.move)
    large = events[np.abs(w.sigma[events]) >= 3]
    high = separate_cases(w.start, large, target, valid)
    enough = np.searchsorted(target[high], events, side="right") >= rule.minimum
    use_high = (np.abs(w.sigma[events]) >= 3) & enough
    low = high if rule.floor == 3 else separate_cases(w.start, events, target, valid)
    for floor, cases, dates in ((3, high, events[use_high]), (rule.floor, low, events[~use_high])):
        if len(cases) < 10 or not len(dates):
            continue
        n = np.searchsorted(target[cases], dates, side="right")
        if starts is not None:
            # Count exposure from the first look with enough cases, even if it failed the rate tests.
            for tier, mask in (("thin", (n >= 10) & (n < rule.minimum)), ("main", n >= rule.minimum)):
                if mask.any():
                    day = str(tape.days[dates[mask.argmax()]])
                    starts[tier] = min(day, starts.get(tier, day))
        if chance is not None and dates[-1] == len(tape.days) - 1 and 10 <= n[-1] < rule.minimum:
            chance.append(_thin_chance(outcomes, valid & (target <= dates[-1]), int(n[-1]), dates[-1]))
        changes = outcomes.move[cases]
        for direction, overall in ((1, outcomes.up), (-1, outcomes.down)):
            wins = np.r_[0, np.cumsum(direction * changes > 0)]
            ok = (n >= 10) & (100 * wins[n] >= rule.share * n)
            # Several consecutive closes often have exactly the same completed cases.
            sizes = {}
            for t, count in zip(dates[ok].tolist(), n[ok].tolist()):
                hits, older = int(wins[count]), int(wins[count // 2])
                usual, total = int(overall[t]), int(outcomes.total[t])
                if not _passes(count, hits, usual, total, older, rule):
                    continue
                if count not in sizes:
                    sizes[count] = _sizes(outcomes, cases[:count], direction)
                med, avg, *rest = sizes[count]
                if rule.simple or (med * moves.TO_SD >= .25 and avg > 0):
                    tier = "main" if count >= rule.minimum else "thin"
                    yield Card(t, h, k, tier, direction, floor, count, hits, usual / total,
                               older, hits - older, med, avg, *rest)


def scan(tape, k, *, rule=Rule(), outcomes=None, chance=None, starts=None):
    """Issue every daily card, including open ones. Repeats are determined BEFORE scoring."""
    outcomes = outcomes or Outcomes.at_close(tape, k)
    for h, w in tape.windows.items():
        for sign in (1, -1):
            events = np.flatnonzero(sign * w.sigma >= rule.floor)
            if not len(events):
                continue
            previous = None
            cards = _candidates(tape, h, k, events, outcomes, rule, chance, starts)
            for card in sorted(cards, key=lambda c: c.i):
                if (previous and previous.direction == card.direction and previous.tier == card.tier
                        and tape.clock[card.i] - tape.clock[previous.i] == 1):
                    card.age = previous.age + 1
                yield card
                previous = card


@dataclass(frozen=True)
class Result:
    """Private scoring row. No event log is included in the public record."""
    date: str
    sid: str
    group: str
    tier: str
    h: int
    k: int
    first: bool
    continued: bool
    hit: bool
    normal: float
    sigma: float
    undone: bool
    later: bool | None = None  # the same call, entered at the next close


def giveback(move, next_move, unit):
    """Post-event diagnostic only. Rebase the next percentage change to the original start."""
    back = next_move * (1 + move / 100 if unit == "%" else 1.)
    return -np.sign(move) * back - .8 * abs(move) > 1e-12


def score(sid, group, tape, card, outcomes, *, favorite=False):
    """Score AFTER issuance. A missing endpoint cannot promote the second day to first."""
    i = card.i
    if not np.isfinite(outcomes.move[i]):
        return None
    direction, normal = card.direction, card.normal
    if favorite:
        direction = 1 if outcomes.up[i] >= outcomes.down[i] else -1
        normal = max(outcomes.up[i], outcomes.down[i]) / outcomes.total[i]
    move = tape.windows[card.h].move[i]
    return Result(str(tape.days[i]), sid, group, card.tier, card.h, card.k, card.age == 1,
                  bool(direction * move > 0), bool(direction * outcomes.move[i] > 0), float(normal),
                  float(direction * outcomes.sigma[i]), bool(giveback(move, tape.forward[1][i], tape.unit)),
                  bool(direction * outcomes.later[i] > 0) if np.isfinite(outcomes.later[i]) else None)


def _week(day):
    # 1 Jan of year 1 was a Monday. No split at the calendar-year boundary.
    return (date.fromisoformat(day).toordinal() - 1) // 7


def _intervals(weeks, draws):
    """Sample whole active Monday–Sunday weeks, keeping every card and its own baseline together."""
    if len(weeks) < 2 or not draws:
        return dict(hit95=None, edge95=None, mean95=None)
    rng = np.random.default_rng(20261227)
    results = []
    for offset in range(0, draws, 128):
        indices = rng.integers(len(weeks), size=(min(128, draws - offset), len(weeks)))
        n, hits, expected, total, scaled = weeks[indices].sum(axis=1).T
        results.append(np.array([hits / n, (hits - expected) / n,
                                 np.divide(total, scaled, out=np.full_like(total, np.nan), where=scaled > 0)]))
    return {key: np.nanpercentile(samples, [2.5, 97.5]).tolist() if np.isfinite(samples).any() else None
            for key, samples in zip(("hit95", "edge95", "mean95"), np.hstack(results))}


def summary(rows, start, end, *, draws=2000):
    """Matched normal is card weighted. Frequency includes idle weeks. No missing scale becomes a zero."""
    n = len(rows)
    by_week = {}
    sizes = []
    for row in rows:
        block = by_week.setdefault(_week(row.date), [0., 0., 0., 0., 0.])
        block[0] += 1
        block[1] += row.hit
        block[2] += row.normal
        if math.isfinite(row.sigma):
            block[3] += row.sigma
            block[4] += 1
            sizes.append(row.sigma)
    weeks = np.asarray(list(by_week.values()))
    z = np.array(sizes)
    hits = int(weeks[:, 1].sum()) if n else 0
    normal = float(weeks[:, 2].sum() / n) if n else None
    span = _week(end) - _week(start) + 1
    return dict(n=n, hits=hits, rate=hits / n if n else None, normal=normal,
                since=min((r.date for r in rows), default=None), weeks=len(weeks), perWeek=n / span if span > 0 else 0,
                scaled=len(z), median=float(np.median(z)) if len(z) else None, mean=float(z.mean()) if len(z) else None,
                gain=float(z[z > 0].mean()) if (z > 0).any() else None,
                loss=float(z[z < 0].mean()) if (z < 0).any() else None, worst=float(z.min()) if len(z) else None,
                **_intervals(weeks, draws))


def breakdown(rows, start, end, *, draws=2000):
    """One tier, first issues only. Each dimension partitions the same sample."""
    groups = sorted({r.group for r in rows})
    for label, values, attr in (("next", (2, 5), "k"), ("move", moves.HORIZONS, "h"),
                                ("group", groups, "group"), ("continued", (True, False), "continued")):
        for key in values:
            yield label, key, summary([r for r in rows if getattr(r, attr) == key], start, end, draws=draws)
    for year in range(int(start[:4]), int(end[:4]) + 1):
        part = [r for r in rows if r.date.startswith(str(year))]
        yield "year", year, summary(part, max(start, f"{year}-01-01"), min(end, f"{year}-12-31"), draws=draws)


# ---- Optional scanner output. Only aggregates and today's cards leave here. ----
MAX_SCAN = 40_000
SCAN_SECONDS = 240


def _rounded(stats):
    """Keep counts and dates exact, ratios to five places and no non-finite JSON values."""
    return {key: [_number(x, 5) for x in value] if isinstance(value, list) else
            _number(value, 5) if isinstance(value, float) else value for key, value in stats.items()}


def next_close(rows, start, end):
    """Score the same calls from the following close.

    A spread or cross whose two closes were taken at different times "reverses" the next day. Nobody
    could have dealt at that close, so the page leads with this count.
    """
    stats = _rounded(summary([replace(r, hit=r.later) for r in rows if r.later is not None], start, end, draws=0))
    return {f: stats[f] for f in ("n", "hits", "normal", "weeks", "since")}


def scan_record(results, starts, asof):
    """Rescore the actual input universe. Headlines stay readable even when the long tables are compressed."""
    fields = ("n", "weeks", "perWeek", "hits", "normal", "scaled", "median", "mean", "gain", "loss", "worst",
              "hit95", "edge95", "mean95")

    def values(stats):
        rounded = _rounded(stats)
        return [rounded[f] for f in fields]

    def frequent(sample):
        return sorted(Counter(r.sid for r in sample).items(), key=lambda pair: (-pair[1], pair[0]))[:10]

    table = {"fields": fields}
    record = dict(allDays={}, tradable={}, since2010={}, tradable2010={}, nextClose={}, start=starts)
    for tier in ("main", "thin"):
        first_day = starts.get(tier, asof)
        daily = [r for r in results if r.tier == tier]
        first = [r for r in daily if r.first]
        record["allDays"][tier] = _rounded(summary(daily, first_day, asof))
        detail = table[tier] = dict(withoutGivebacks={}, top={}, tradable2010={})
        for key, cutoff, exclude_vol in (("all", first_day, False), ("tradable", first_day, True),
                                         ("since2010", "2010-01-01", False),
                                         ("tradable2010", "2010-01-01", True)):
            subset = [r for r in first if r.date >= cutoff and (not exclude_vol or r.group != "Vol")]
            start = max(first_day, cutoff)
            section = record if key == "all" else record[key]
            section[tier] = _rounded(summary(subset, start, asof))
            # Reporting only. Never feed this next-day test back into the comparison set or today's list.
            kept = [r for r in subset if not r.undone]
            detail["withoutGivebacks"][key] = values(summary(kept, start, asof))
            detail["top"][key] = dict(all=frequent(subset), withoutGivebacks=frequent(kept))
            if key == "tradable2010":
                for group in sorted({r.group for r in subset}):
                    sample = [r for r in subset if r.group == group]
                    detail[key][group] = values(summary(sample, start, asof))
        # What the page prints. Volatility indices keep their own line and stay out of the total.
        recent = [r for r in first if r.date >= "2010-01-01" and r.later is not None]
        since = max(first_day, "2010-01-01")
        record["nextClose"][tier] = dict(
            tradable2010=next_close([r for r in recent if r.group != "Vol"], since, asof),
            kinds={group: next_close([r for r in recent if r.group == group], since, asof)
                   for group in sorted({r.group for r in recent})})
        for group, key, stats in breakdown(first, first_day, asof):
            if stats["n"]:
                detail.setdefault(group, {})[str(key)] = values(stats)
    # A century of year rows would otherwise crowd out the cards. Only the labelled aggregates are encoded.
    record["breakdownGzip"] = base64.b64encode(gzip.compress(_json(table), mtime=0)).decode("ascii")
    return record


def _public_card(row, tape, card):
    from scipy.special import betainc

    j = moves.HORIZONS.index(card.h)
    return dict(id=row["id"], h=card.h, k=card.k, move=row["move"][j], sigma=row["sigma"][j],
                direction=card.direction, floor=card.floor, fallback=bool(card.floor == 2 and
                    abs(tape.windows[card.h].sigma[card.i]) >= 3),
                n=card.n, hits=card.hits, normal=_number(card.normal, 6), older=card.older, recent=card.recent,
                median=_number(card.median), gain=_number(card.gain), loss=_number(card.loss),
                worst=_number(card.worst), worstDate=str(tape.days[card.worst_i]), later=card.later, laterN=card.later_n, age=card.age,
                p=float(betainc(card.hits, card.n - card.hits + 1, card.normal)))


def _scan_market(row, line, captured, asof, results, starts, cards):
    s = line.series
    if str(s.d[-1]) > asof:  # A daytime rerun can already have a later Asian close.
        through = int(s.d.searchsorted(np.datetime64(asof), side="right"))
        if not through:
            return
        s = core.Series(s.meta, s.d[:through], s.c[:through])
    excluded = line.doubt | line.quarantine
    tape = measurements(s, line.calendar, line.loose, unit=row["unit"], rolls=line.rolls, excluded=excluded)
    live = row["last"] == asof == str(tape.days[-1]) and not row.get("behind")
    checked, chance = 0, []
    if live:
        # The sheet's joined history is for comparisons. The actual signal is always the
        # edition's unrounded reading, even for a commodity with a longer front archive.
        today = _today(row, captured, excluded)
        for h, w in tape.windows.items():
            move, sigma, _ = today.get(h, (None, None, None))
            w.move[-1], w.sigma[-1] = move, sigma
            checked += sigma is not None
    group = {"Bonds": "Rates", "FX crosses": "FX"}.get(row["group"], row["group"])
    for k in (2, 5):
        outcomes = Outcomes.at_close(tape, k)
        for card in scan(tape, k, outcomes=outcomes, chance=chance if live else None, starts=starts):
            if live and card.i == len(tape.days) - 1:
                cards[card.tier].append(_public_card(row, tape, card))
            elif result := score(row["id"], group, tape, card, outcomes):
                results.append(result)
    if checked:
        cards["coverage"][row["id"]] = [checked, _number(sum(chance), 6)]


def scan_bytes(edition, lines, captured):
    """Pure in-memory build. No raw data, histories, input metadata or source notes in the payload."""
    asof = edition["asof"]
    cards = dict(version=1, asof=asof, built_at=edition["built_at"], main=[], thin=[], coverage={})
    results, starts = [], {}
    for row in edition["rows"]:
        if row["id"] in lines:
            _scan_market(row, lines[row["id"]], captured[id(row)], asof, results, starts, cards)
    cards["record"] = scan_record(results, starts, asof)
    moves.scan_totals(cards)
    body = _json(cards)
    if len(body) >= MAX_SCAN and (cards["main"] or cards["thin"]):
        # On clustered days spend the bytes on cards, not repeated field names. No rows are dropped.
        fields = cards["cardFields"] = list((cards["main"] or cards["thin"])[0])
        for tier in ("main", "thin"):
            cards[tier] = [[row[field] for field in fields] for row in cards[tier]]
        body = _json(cards)
    if len(body) >= MAX_SCAN:
        raise ValueError("Movers scan exceeds budget")
    return body


def _scan_worker(buffer, edition, lines, captured):
    try:
        data = scan_bytes(edition, lines, captured)
        buffer[:len(data)] = data
    except Exception as exc:  # noqa: BLE001 - never let an input exception echo prices to Actions
        print(f"Movers scan unavailable ({type(exc).__name__})", flush=True)


def publish_scan(out, edition, lines, captured):
    """A hung or failed scanner must not touch the edition, ranks or sheets.

    History runs on Linux. Fork after the input threads have joined so the private
    arrays and object identities stay in memory. The child has no output path.
    """
    import multiprocessing

    path = out / "moves_scan.json"
    path.unlink(missing_ok=True)
    start = time.monotonic()
    ctx = multiprocessing.get_context("fork")
    buffer = ctx.RawArray("c", MAX_SCAN)
    worker = ctx.Process(target=_scan_worker, args=(buffer, edition, lines, captured), daemon=True)
    worker.start()
    try:
        worker.join(max(0, SCAN_SECONDS - (time.monotonic() - start)))
        if worker.is_alive() or time.monotonic() - start >= SCAN_SECONDS:
            raise TimeoutError("Movers scan exceeded build time")
        if worker.exitcode or not buffer.value:
            raise ValueError("Movers scan failed")
        path.write_bytes(buffer.value)
        print(f"Movers scan: {len(buffer.value)} bytes in {time.monotonic() - start:.1f}s")
    finally:
        if worker.is_alive():
            worker.kill()
            worker.join()
        worker.close()
