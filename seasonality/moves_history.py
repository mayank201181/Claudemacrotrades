"""Movers history. All close arrays and complete paths are private to this process."""
from __future__ import annotations

import base64
import gzip
import json
import math
import time
import zlib
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from functools import lru_cache

import numpy as np

from . import core, moves

LOOKBACKS = (1, 2, 5, 10, 20, None)
NEXT = (1, 2, 5)
MIN_RANK = 120


@dataclass
class Windows:
    """Positions in the tape after removing switches. Invalid readings are NaN, never zero."""
    start: np.ndarray
    move: np.ndarray
    sigma: np.ndarray


@lru_cache(maxsize=262144)
def _sessions(calendar, a, b):
    return moves.sessions_between(calendar, a, b)


def _usual(step, need):
    """At close i include the change ending at i. The tested window has yet to begin."""
    def rolling(values):
        sums = np.cumsum(values)
        sums[need:] -= sums[:-need].copy()
        return sums

    count = rolling(np.isfinite(step))
    live = rolling(step > 1e-9)
    # Sum each base oldest first, in the same order as measure(). Subtracting a
    # large cumulative prefix can lose small changes, especially after a peg.
    clean = np.nan_to_num(step)
    total = np.zeros_like(clean)
    for lag in range(min(need, len(step)) - 1, -1, -1):
        total[lag:] += clean[:len(step) - lag]
    ok = (count >= moves.MIN_BASE[need]) & (2 * live > count) & (total > 0)
    return np.divide(total, count, out=np.full(len(step), np.nan), where=ok)


def _adjust(series, unit, calendar, rolls, excluded):
    """Remove the return *ending* on a verified switch and remove its session from the clock.

    Scale older closes onto the new basis, leaving the next genuine return intact. Never
    bridge a missing or invalid roll quote. Retain positions of doubtful closes so they
    cannot be replaced by an earlier quote or silently shorten a window.
    """
    d, c = series.d, series.c
    if not len(d) or np.any(d[1:] <= d[:-1]):
        raise ValueError("Need ordered, unique closes")
    days = d.astype(object)
    gaps = np.fromiter((_sessions(calendar, a, b) for a, b in zip(days, days[1:])), int)
    good = ~np.isin(d, np.array(list(excluded), dtype="datetime64[D]"))
    if unit == "%":
        good &= c > 0
    clock = np.r_[0, gaps]
    barrier = np.zeros(len(d), dtype=int)
    if rolls:
        c = c.copy()
        keep = np.ones(len(d), dtype=bool)
        for day in sorted(rolls):
            i = int(d.searchsorted(np.datetime64(day)))
            if not 0 < i < len(d):
                continue
            # A switch that fell in a hole still separates two contracts.
            if d[i] != np.datetime64(day) or not (good[i - 1] and good[i]):
                barrier[i] = 1
            elif unit == "%":
                c[:i] *= c[i] / c[i - 1]
            else:
                c[:i] += c[i] - c[i - 1]
            if d[i] == np.datetime64(day):
                keep[i] = False
                clock[i] = max(0, clock[i] - 1)
        d, c, good = d[keep], c[keep], good[keep]
        clock, barrier = np.cumsum(clock)[keep], np.cumsum(barrier)[keep]
    else:
        clock = np.cumsum(clock)
    return d, c, good, clock, barrier


def measure_all(series: core.Series, calendar="", loose=False, *, unit=None, rolls=(), excluded=(), targets=None):
    """Vector equivalent of moves.measure on every prefix, plus exact forward sessions.

    The winning row sets the move unit. One nonpositive old oil close must not turn
    a whole percentage history into points. Signed rates and points remain valid.
    """
    unit = unit or series.label
    d, c, good, clock, barrier = _adjust(series, unit, calendar, rolls, excluded)
    end = np.arange(len(d))
    sessions = np.r_[0, np.maximum(1, np.diff(clock))]
    trade_clock = np.cumsum(sessions)
    factor = 100.0 if unit == "bp" and series.meta.get("unit") == "%" else 1.0

    def change(a, b, valid):
        ok = valid & good[a] & good[b] & (barrier[a] == barrier[b])
        with np.errstate(divide="ignore", invalid="ignore", over="ignore"):
            v = (c[b] / c[a] - 1) * 100 if unit == "%" else (c[b] - c[a]) * factor
        return np.where(ok & np.isfinite(v), v, np.nan)

    step = np.abs(change(np.maximum(0, end - 1), end, end > 0))
    if loose:
        step /= np.sqrt(np.maximum(1, sessions))
    usual = {n: _usual(step, n) for n in moves.MIN_BASE}
    result = {}
    for h in moves.HORIZONS:
        if loose:
            # Last print at or before the requested start, with the same grace as windows().
            start = np.searchsorted(trade_clock, trade_clock - h, side="right") - 1
            i = np.maximum(start, 0)
            length = trade_clock - trade_clock[i]
            valid = (start >= 0) & (length <= h + (2 if h >= 5 else 0))
        else:
            i = np.maximum(end - h, 0)
            length = h
            valid = (end >= h) & (clock - clock[i] <= h + int(h >= 5))
        move = change(i, end, valid)
        scale = moves.TO_SD * usual[moves.BASE[h]][i] * np.sqrt(length)
        result[h] = Windows(i, move, move / scale)
    forward = {}
    for h in NEXT:
        j = np.minimum(np.searchsorted(trade_clock, trade_clock + h), len(d) - 1)
        forward[h] = change(end, j, trade_clock[j] - trade_clock == h)
        if targets is not None:
            targets[h] = j
    return d, result, forward


def bands(sigma):
    """Indices 0..11, from <= -5 to >= +5. -1 means no usual day."""
    z = np.asarray(sigma)
    size = np.minimum(np.abs(np.nan_to_num(z)), 5).astype(int)
    return np.where(np.isfinite(z), np.where(z < 0, 5 - size, 6 + size), -1)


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


def _summary(window, ends, forward):
    """Days, separate times, then (median, completed, continued) for 1, 2 and 5 days."""
    if not len(ends):
        return []
    out = [len(ends), separate(window.start, ends)]
    signs = np.sign(window.move[ends])
    for n in NEXT:
        values = forward[n][ends]
        complete = np.isfinite(values)
        v = values[complete]
        same = np.count_nonzero(signs[complete] * v > 0)
        median = None
        if len(v):
            # v is a private copy. Partition it in place for the two central order statistics.
            lo, hi = (len(v) - 1) // 2, len(v) // 2
            v.partition((lo, hi))
            median = _number((v[lo] + v[hi]) * .5)
        out.extend((median, len(v), int(same)))
    return out


def _table(window, band, ends, forward):
    samples = np.abs(window.move[ends])
    q = [] if len(ends) < MIN_RANK else [_number(x, 4) for x in np.percentile(samples, GRID)]
    bins = band[ends]
    return dict(b=[_summary(window, ends[bins == k], forward) for k in range(12)], u=int(np.count_nonzero(bins < 0)),
                a=_summary(window, ends, forward) or [0, 0, *([None, 0, 0] * 3)], q=q)


def _today(row, captured, excluded):
    """The actual contract/print used by this edition, before display rounding."""
    s, calendar, loose, _ = captured
    raw = moves.measure(s, calendar, loose)
    starts = moves.windows(s, calendar, loose)
    if row["last"] != str(s.d[-1]) or row["unit"] != s.label:
        raise ValueError("Row and captured closes disagree")
    out = {}
    for k, h in enumerate(moves.HORIZONS):
        pair = raw[h]
        if pair and not excluded.intersection((str(s.d[starts[h][0]]), row["last"])):
            move, sigma = pair
            if _number(move) == row["move"][k] and _number(sigma, 2) == row["sigma"][k]:
                out[h] = pair
    return out


def _privacy_blocks(windows, forward, targets, stop):
    """A persistent trend can put *every* day in a tail, disclosing a daily path.

    Count all endpoints across all five horizons, including next moves and today's
    already public windows. Split dense runs long enough to rank (half a short
    series, minimum a month). Do not publish a move that bridges the split, even
    via a longer horizon. Dates and aggregate statistics still cover every event.
    """
    used = np.zeros(len(forward[1]), dtype=bool)
    events = np.zeros_like(used)
    reserved = {len(used) - 1}
    for w in windows.values():
        tail = np.flatnonzero(np.abs(w.sigma[:stop]) >= 3)
        events[tail] = True
        used[w.start[tail]] = True
        reserved.add(int(w.start[-1]))
    used |= events
    used[list(reserved)] = True
    for h in NEXT:
        used[targets[h][events & np.isfinite(forward[h])]] = True
    limit = min(MIN_RANK, max(21, len(used) // 2))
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
    return np.cumsum(split)


def detail(row, line, captured):
    """Build one public sheet and its small table entry, using eligible past ends only."""
    s = line.series
    if str(s.d[-1]) != row["last"]:
        raise ValueError("History does not end on this close")
    excluded = line.doubt | line.quarantine
    today = _today(row, captured, excluded)
    targets = {}
    d, windows, forward = measure_all(s, line.calendar, line.loose, unit=row["unit"], rolls=line.rolls,
                                      excluded=excluded, targets=targets)
    last = s.d[-1].astype(object)
    starts = [int(d.searchsorted(np.datetime64(core.shift_year(last, years)))) if years else 0 for years in LOOKBACKS]
    # Even if a bad endpoint was removed, the cutoff remains the actual row date.
    stop = int(d.searchsorted(s.d[-1]))
    days = d.astype(str)
    price = row["unit"] == "%"
    left = dict(doubt=len(line.doubt), quarantine=len(line.quarantine), roll=s.n - len(d),
                price=int(np.count_nonzero(s.c <= 0)) if price else 0)
    doc = dict(version=1, id=row["id"], name=row["name"], group=row["group"], unit=row["unit"], asof=row["last"],
               first=str(days[0]), source=list(line.source), left=left, chart=line.chart,
               move=row["move"], sigma=row["sigma"], band=[], h=[])
    if line.chart and line.chart_first and line.chart_first > doc["first"]:
        doc["chartFirst"] = line.chart_first
    if line.chart and line.chart_last and line.chart_last < doc["asof"]:
        doc["chartLast"] = line.chart_last
    block = _privacy_blocks(windows, forward, targets, stop)
    if block[-1]:
        doc["source"].append("A few event values are hidden to keep the daily series private.")
    rank = dict(first=doc["first"], last=row["last"], move=row["move"], p=[])
    one = windows[1]
    # Measure a retracement in the same units as the initial move, including a price's changed base.
    retrace = forward[1] * (1 + one.move / 100 if price else 1)
    giveback = -np.sign(one.move) * retrace
    # Exactly 80% must stay unflagged, even after converting two percentage changes.
    check = (np.abs(one.sigma) >= 5) & (giveback - .8 * np.abs(one.move) > 1e-12)
    for h in moves.HORIZONS:
        current, z = today.get(h, (None, None))
        doc["band"].append(int(bands(z)) if z is not None else None)
        w, tables, ranks, events = windows[h], [], [], []
        band = bands(w.sigma)
        eligible = np.flatnonzero(np.isfinite(w.move[:stop]))
        for start in starts:
            ends = eligible[eligible.searchsorted(start):]
            # Reuse identical tables on young contracts. Max still means all dates held.
            if not tables or tables[-1]["a"][0] != len(ends):
                table = _table(w, band, ends, forward)
                p = percentile(w.move[ends], current)
            tables.append(table)
            # A displayed 90th or 99th must actually have reached that threshold.
            ranks.append(None if p is None else math.floor(p))
        for j in np.flatnonzero(np.abs(w.sigma[:stop]) >= 3):
            mask = block[j] != block[w.start[j]]
            after = [None if block[j] != block[targets[n][j]] else _number(forward[n][j]) for n in NEXT]
            events.append([str(days[j]), str(days[w.start[j]]), int(band[j]), None if mask else _number(w.move[j]),
                           None if mask else _number(w.sigma[j], 2), *after, int(check[j])])
        doc["h"].append(dict(tables=tables, events=events))
        rank["p"].append(ranks)
    return doc, rank


# Limits apply to the actual bytes the artifact will publish, including any base64 wrapper.
MAX_DETAIL = 60_000
MAX_INDEX = 150_000
MAX_TOTAL = 12_000_000
EPOCH = date(1970, 1, 1)


def _json(obj):
    return json.dumps(obj, separators=(",", ":"), allow_nan=False, ensure_ascii=False).encode()


def _packed(doc, scale):
    """Store identical next moves once per event date, even if all five horizons qualify.

    A row starts with calendar days since the previous event (initially 1970-01-01),
    next 1/2/5 and the print flag. Each following quartet holds horizon*12+band,
    calendar days back to the start, move and hundredths of sigma.
    """
    def tick(x):
        return None if x is None else round(x * scale)

    by_day = {}
    for i, h in enumerate(doc["h"]):
        for end, start, band, move, sigma, a, b, c, check in h["events"]:
            day = date.fromisoformat(end)
            if day not in by_day:
                by_day[day] = [tick(a), tick(b), tick(c), check]
            age = (day - date.fromisoformat(start)).days
            by_day[day].extend((i * 12 + band, age, tick(move), None if sigma is None else round(sigma * 100)))
    previous, packed = EPOCH, []
    for day, values in sorted(by_day.items()):
        packed.append([(day - previous).days, *values])
        previous = day
    return dict(doc, h=[dict(tables=h["tables"]) for h in doc["h"]], packed=packed, scale=scale)


def encode(doc):
    """JSON for short histories. Compress only derived data, never the private tape."""
    raw = _json(doc)
    if len(raw) <= 26_000:
        return raw
    for scale in (1000, 100, 10):
        # Long JGB histories can have thousands of tail dates but quote in tenths of
        # a bp. Drop the two trailing zeros only when every move, including each next
        # move, survives exactly. Sigma always keeps its independent hundredths.
        if scale == 10 and any(v is not None and round(v, 1) != v
                               for h in doc["h"] for e in h["events"] for v in (e[3], *e[5:8])):
            break
        packed = _json(_packed(doc, scale))
        if scale == 10:
            # A filtered deflate stream suits these small signed deltas. Keep the
            # same gzip framing so existing viewers can open the denser sheet.
            encoder = zlib.compressobj(level=9, wbits=31, memLevel=7, strategy=zlib.Z_FILTERED)
            zipped = encoder.compress(packed) + encoder.flush()
        else:
            zipped = gzip.compress(packed, compresslevel=6, mtime=0)
        body = _json(dict(version=1, id=doc["id"], asof=doc["asof"], gzip=base64.b64encode(zipped).decode("ascii")))
        if len(body) <= MAX_DETAIL:
            return body
    raise ValueError("History detail exceeds publication budget")


def unavailable(row):
    """A failed history never removes a row or leaves a stale percentile behind."""
    first = row["last"]
    empty = dict(b=[[] for _ in range(12)], u=0, a=[0, 0, *([None, 0, 0] * 3)], q=[])
    doc = dict(version=1, id=row["id"], name=row["name"], group=row["group"], unit=row["unit"],
               first=first, asof=first, unavailable=True, source=["History is unavailable for this close."],
               left=dict(doubt=0, quarantine=0, roll=0, price=0), chart=None,
               move=row["move"], sigma=row["sigma"], band=[None] * len(moves.HORIZONS),
               h=[dict(tables=[empty] * len(LOOKBACKS), events=[]) for _ in moves.HORIZONS])
    return doc, dict(first=first, last=first, move=row["move"], p=[[None] * len(LOOKBACKS) for _ in moves.HORIZONS])


def publish(out: Path, rows, captured, history, older):
    """Build and size-check the entire supplement in memory. Publish the index last."""
    from . import moves_sources
    from .build import slug

    start = time.monotonic()
    lines = moves_sources.prepare(rows, captured, history, older)
    files, ranks = {}, {}
    failed = 0
    for row in rows:
        sid = row["id"]
        key = slug(sid)
        if key in files or not key or sid in ranks:
            raise ValueError("Ambiguous Movers id")
        try:
            if time.monotonic() - start > 175:
                raise TimeoutError
            doc, rank = detail(row, lines[sid], captured[id(row)])
            body = encode(doc)
        except Exception as exc:  # noqa: BLE001 - safely isolate a missing or malformed market
            failed += 1
            print(f"Movers history: {key} unavailable ({type(exc).__name__})")
            doc, rank = unavailable(row)
            body = _json(doc)
        files[key] = body
        ranks[sid] = dict(rank, slug=key)
    index = _json(dict(version=1, rows=ranks))
    total = len(index) + sum(map(len, files.values()))
    if len(index) >= MAX_INDEX or total > MAX_TOTAL or any(len(b) > MAX_DETAIL for b in files.values()):
        raise ValueError("Movers publication exceeds budget")
    directory = out / "moves_history"
    directory.mkdir(parents=True, exist_ok=True)
    for key, data in files.items():
        (directory / f"{key}.json").write_bytes(data)
    (out / "moves_rank.json").write_bytes(index)
    print(f"Movers history: {len(files)} files, {failed} unavailable, {total} bytes in {time.monotonic() - start:.1f}s")
