"""Walk Hybrid's 1Y contracts forward on public paired daily closes.

The published charts use *today's* calibrated partner strikes. Reusing them
at an old cutoff would leak future moves. Refit on matured windows at each
cutoff, rebuild that cutoff's historical chart at those strikes, then use
the live block intervals, midranks, signal precedence and attention score.
"""
from __future__ import annotations

import ctypes
from collections import defaultdict
from dataclasses import dataclass
from datetime import timedelta
from functools import lru_cache
from itertools import combinations
from heapq import heappush, heapreplace
import json
import os
from pathlib import Path
import subprocess
import tempfile

import numpy as np
import pandas as pd

from attention.hybrid import normalized
from hybrid import attention, evolving, fx_sources, mechanical, scanner, transport
from scripts.freshness import is_session
from .analogs import _published

LAGGED = {"JP10Y", "UK10Y", "AU10Y", "EU2Y", "EU10Y"}
UNPUBLISHED = np.iinfo(np.int32).max


@lru_cache(maxsize=1)
def _kernel():
    work = tempfile.TemporaryDirectory(prefix="c13-hybrid-")
    lib = Path(work.name) / "screen.so"
    subprocess.run([os.environ.get("CXX", "c++"), "-std=c++17", "-O3", "-ffp-contract=off", "-shared", "-fPIC",
                    str(Path(__file__).with_name("hybrid_screen.cpp")), "-o", str(lib)], check=True)
    fn = ctypes.CDLL(str(lib)).screen
    fn.argtypes = [ctypes.c_int] * 6 + [
        scanner.F64_PTR, scanner.F64_PTR, scanner.U8_PTR, scanner.U8_PTR,
        scanner.I32_PTR, scanner.F64_PTR, scanner.F64_PTR, scanner.I32_PTR,
        scanner.I32_PTR, scanner.I32_PTR, scanner.F64_PTR, scanner.F64_PTR]
    fn.restype = ctypes.c_int
    fn.tempdir = work
    return fn


@dataclass
class _Asset:
    days: np.ndarray
    px: np.ndarray
    rate: bool
    groups: np.ndarray
    targets: dict
    available: np.ndarray


def _h10_entries(dates):
    """Map all prints in each H.10 batch to their first possible entry.

    fx_sources.board_release reports a Monday–Friday batch. Use the A55
    schedule (following Monday at 16:15 NY, deferred for Fed holidays).
    The first eligible noon mark is strictly *after* the release date.
    Keep every stamp until _entries selects the latest common observation.
    The other leg may have closed for a holiday or have a shorter batch.
    """
    available = np.empty(len(dates), dtype=np.int32)
    for i, day in enumerate(dates):
        release = day + timedelta(days=7 - day.weekday())
        while not is_session("XFED", release):
            release += timedelta(days=1)
        available[i] = evolving._day(release) + 1
    return available


def _asset(symbol, series, rate, source=""):
    """Same fixed native anchor and sample denominator as scanner._targets."""
    series = series.loc[scanner.START:]
    days = series.index.to_numpy("datetime64[D]").astype(np.int32)
    levels = series.to_numpy(dtype=float)
    if rate:
        levels = levels / 100  # absolute bp to percentage points
    breaks = scanner._coverage_breaks(series, {"symbol": symbol, "incomplete_history": True})
    groups = np.searchsorted(breaks, days, side="right")
    targets = {}
    for t in evolving.TENORS:
        if t >= len(days):
            continue
        covered = groups[t:] == groups[:-t]
        delta = scanner._changes(levels, t, rate)
        valid = covered & scanner._valid_levels(levels[:-t], rate)
        cut = .25 if rate else 5
        count = covered.cumsum()
        hit = np.column_stack([(valid & (d * delta >= cut)).cumsum() for d in (1, -1)])
        targets[t] = np.divide(hit, count[:, None], where=count[:, None] > 0,
                               out=np.full(hit.shape, np.nan))
    available = days
    if symbol in LAGGED:
        # Only the latest observation in a batch can generate a new alert.
        releases = (_published(symbol[:2], day) for day in series.index.date)
        available = np.array([evolving._day(d) if d else UNPUBLISHED for d in releases],
                             dtype=np.int32)
    elif source.startswith("Fed H.10"):
        available = _h10_entries(series.index.date)
    return _Asset(days, levels, rate, groups, targets, available)


def _entries(days, groups, released):
    """Use the first common close on or after both legs become observable."""
    pos = days.searchsorted(released)
    eligible = pos < len(days)
    pos = np.minimum(pos, len(days) - 1)
    for segments in groups:
        eligible &= segments[pos] == segments
    # If several old observations surface on one session, the latest wins.
    active = np.flatnonzero(eligible)
    eligible[active[:-1][np.diff(pos[active]) == 0]] = False
    return pos, eligible


@lru_cache(maxsize=1)
def _calendar(last):
    first = evolving._day(scanner.START)
    dates = pd.date_range(scanner.START, last)
    prior = (dates - pd.DateOffset(years=1)).to_numpy("datetime64[D]").astype(np.int32)
    mstart, mend, _ = evolving._month_bounds(last)
    return first, prior, mstart, mend


def _screen(t, rates, moves, valid, entry, start, targets, drho, months, lo, hi, floor):
    """Bound the score using only the paired sample through each date."""
    n = len(valid)
    if (targets.shape != (n, 2) or lo.shape != hi.shape or lo.ndim != 1 or
            any(a.shape != (n,) for a in (*moves, valid, entry, start, drho, months, floor))):
        raise ValueError("Hybrid scan requires aligned arrays")
    # Restrict every index passed across the ctypes boundary. Only months
    # ending before a contract's cutoff may enter its historical rank.
    if (np.any((start < 0) | (start > np.arange(1, n+1))) or
            np.any((months < 0) | (months > len(lo))) or
            np.any((lo < 0) | (lo > hi)) or np.any(np.diff(hi) < 0) or
            np.any(np.r_[0, hi][months] > valid.cumsum())):
        raise ValueError("Invalid Hybrid prefix bounds")
    out = np.empty((2*n, 20), dtype=float)
    count = _kernel()(n, t, *rates, evolving.SEED, evolving.DRAW_COUNT, *moves,
                      valid.astype(np.uint8), entry.astype(np.uint8), start.astype(np.int32),
                      targets, drho, lo.astype(np.int32), hi.astype(np.int32),
                      months.astype(np.int32), floor, out)
    return out[:count]


def _evaluate(ti, anchor, partner, adir, rho, stats):
    """Apply exactly the same rounding as the Evolving shards."""
    cells = []
    for values, corr in zip((stats[6:11], stats[11:16]), rho):
        n, na, nc, nj = map(int, values[:4])
        cells.append(dict(n=n, a=na, c=nc, j=nj, effJ=evolving._float(values[4]),
                          stale=0, rho=evolving._float(corr)))
    cells[1].update(zip(("exclo", "exchi", "jointlo", "jointhi"),
                        map(evolving._float, stats[16:])))
    ranks = [float(q) if np.isfinite(q) else None for q in stats[4:6]]
    return attention.evaluate(anchor, adir, partner, ti, *cells, *ranks)


def _pair(symbols, assets, last, floors=None, structural=False, covered_slots=None):
    """Keep the best orientation per unordered pair, expiry day and tenor."""
    days, i, j = np.intersect1d(*(s.days for s in assets), assume_unique=True, return_indices=True)
    if len(days) < min(evolving.TENORS) + 50:
        return
    indices = (i, j)
    px = [s.px[k] for s, k in zip(assets, indices)]
    groups = [s.groups[k] for s, k in zip(assets, indices)]
    released = np.maximum(*(s.available[k] for s, k in zip(assets, indices)))
    sessions, eligible = _entries(days, groups, released)
    rates = [s.rate for s in assets]
    usable = [scanner._valid_levels(p, r) for p, r in zip(px, rates)]
    first, prior, mstart, mend = _calendar(last)
    recent_start = prior[days - first]
    corr = evolving._corr_series(days, *px, *groups, *rates, i, j)
    rf, _ = evolving._corr(corr, np.full_like(days, first), days)
    rr, _ = evolving._corr(corr, recent_start, days)
    for ti, t in enumerate(evolving.TENORS):
        if len(days) < t + 50:
            continue
        covered = (groups[0][:-t] == groups[0][t:]) & (groups[1][:-t] == groups[1][t:])
        start, end = days[:-t][covered], days[t:][covered]
        cutoff = recent_start[t:][covered]
        recent = np.minimum(start.searchsorted(cutoff), np.arange(1, len(end)+1))
        # 6M can never fit two 126-session samples inside the 1Y cohort.
        if not np.any(np.arange(1, len(end)+1) - recent >= 2*t):
            continue
        entry = [v[:-t][covered] for v in usable]
        valid = entry[0] & entry[1] & (usable[0][t:] & usable[1][t:])[covered]
        changes = [scanner._changes(p, t, r)[covered] for p, r in zip(px, rates)]
        chart_end = end[valid].searchsorted(mend, side="right")
        chart_start = np.minimum(start[valid].searchsorted(mstart), chart_end)
        rfull, rrecent = rf[t:][covered], rr[t:][covered]
        # Use the expanding matched daily correlation. Today's published
        # relationship labels would see future data at historical cutoffs.
        # The same-curve >.90 rule is a subset of the absolute >.80 rule.
        linked = np.logical_or(structural, np.abs(rfull) > .80)
        # All score inputs stop at the observation. Compete for the top
        # slots only on the entry date, never on an unpublished fixing day.
        session = sessions[t:][covered]
        slots = days[session] - first
        floor = np.zeros(len(end)) if floors is None else floors[linked.astype(int), slots]
        floor[~eligible[t:][covered]] = 101.
        if covered_slots and t in covered_slots:
            floor[np.isin(slots, covered_slots[t])] = 101.
        if np.all(floor > 100):
            continue
        months = mend.searchsorted(end)
        drho = np.where((rfull*rrecent < 0) & (np.abs(rrecent) >= .19999), rrecent-rfull, 0.)
        best = {}
        for order, anchor in enumerate(symbols):
            other = 1 - order
            x, y = changes[order], changes[other]
            is_rate, y_rate = rates[order], rates[other]
            target = assets[order].targets[t][indices[order][t:][covered] - t]
            records = _screen(t, (is_rate, y_rate), (x, y), valid, entry[other],
                              recent, target, drho, months, chart_start, chart_end, floor)
            for stats in records:
                pos, side, bdir = map(int, stats[:3])
                adir = (1, -1)[side]
                row = _evaluate(ti, anchor, symbols[other], adir,
                                (rfull[pos], rrecent[pos]), stats)
                if not row or row["score"] < floor[pos]:
                    continue
                row.update(a=anchor, b=symbols[other], adir="up" if adir > 0 else "down",
                           bdir="up" if bdir > 0 else "down", amove=25 if is_rate else 5,
                           bmove=float(stats[3]), cohort="1Y", end=scanner._iso(end[pos]),
                           obs_slot=int(end[pos]-first), slot=int(slots[pos]), session=int(session[pos]),
                           related=bool(linked[pos]))
                # build() scans "_down" before "_up" and breaks ties on anchor.
                key = (row["score"], anchor, -adir)
                if pos not in best or key > best[pos][0]:
                    best[pos] = key, row
                    # The other orientation must tie or beat this result.
                    # This local floor never changes other pairs or dates.
                    floor[pos] = row["score"]
        for pos in sorted(best):
            yield best[pos][1]


class _Leaders:
    """One independent publication per date, including the separate related list."""

    def __init__(self, meta, last):
        self.symbols = sorted(meta)
        self.rank = {s: -i for i, s in enumerate(self.symbols)}
        n = len(_calendar(last)[1])
        self.floors = np.zeros((2, n))
        self.heaps = [[[] for _ in range(n)] for _ in range(2)]

    def fill(self):
        """Only rerun pair/tenor/dates that can still add a publication."""
        self.floors[1] = 101.  # All related scores were considered on the first pass.
        covered = defaultdict(dict)
        for slot, heap in enumerate(self.heaps[0]):
            if len(heap) == attention.TOP:
                self.floors[0, slot] = 101.
                continue
            self.floors[0, slot] = 0.
            # An underfilled date retained *every* winner above the initial
            # floor. Its other orientations cannot displace that contract.
            for item in heap:
                a, b, t = item[1:4]
                pair = tuple(sorted((self.symbols[-a], self.symbols[-b])))
                covered[pair].setdefault(-t, []).append(slot)
        return covered

    def offer(self, row, related):
        lane, slot = int(related), row["slot"]
        heap = self.heaps[lane][slot]
        limit = attention.TOP_RELATED if related else attention.TOP
        # The first four values mirror sorted(..., key=(-score,a,b,tenor)).
        item = (row["score"], self.rank[row["a"]], self.rank[row["b"]], -row["tenor"],
                row["signal"], row["adir"], row["bdir"], row["amove"], row["bmove"],
                row["pj"], row["px"], row["drho"], row["session"], row.get("obs_slot", slot))
        if len(heap) < limit:
            heappush(heap, item)
        elif item[:4] > heap[0][:4]:
            heapreplace(heap, item)
        if len(heap) == limit:
            self.floors[lane, slot] = heap[0][0]

    def rows(self):
        origin = evolving._day(scanner.START)
        for slot, heaps in enumerate(zip(*self.heaps)):
            day = scanner._iso(origin+slot)
            for lane, heap in enumerate(heaps):
                for item in sorted(heap, reverse=True):
                    score, a, b, tenor, sig, ad, bd, am, bm, pj, px, drho, session, obs = item
                    yield dict(a=self.symbols[-a], b=self.symbols[-b], adir=ad, bdir=bd,
                               amove=am, bmove=bm, tenor=-tenor, cohort="1Y", signal=sig,
                               score=score, pj=pj, px=px, drho=drho, end=scanner._iso(origin+obs),
                               available=day, session=session,
                               related=bool(lane))


def _universe(ctx):
    data = json.loads((ctx.inputs / "hybrid-data" / "hybrid.json").read_bytes())
    meta = {r["symbol"]: r for r in data["universe"]}
    return meta, mechanical._underlyings(meta)


def _targets(ctx, meta):
    # Hybrid COPPER is CPER. The Technicals/Analogs symbol COPPER is HG.
    # Hybrid uses raw front energy, not the linked WTI and gas curves.
    aliases = {"RTY": "RUT", "N225": "NKY", "COPPER": "CPER"}
    out = {}
    for symbol, info in meta.items():
        key = aliases.get(symbol, symbol)
        native = "tech:" + ("CPER" if symbol == "COPPER" else symbol.removesuffix("_FUT"))
        if symbol == "MOVE":
            # History rejects ^MOVE because its vendor identity is unrelated.
            continue
        if "hybrid:" + symbol in ctx.prices:
            key = "hybrid:" + symbol
        elif symbol.endswith("_FUT") or info["unit"] == "bp" or key not in ctx.prices:
            if native in ctx.prices:
                key = native
        if info["unit"] == "bp" and ctx.sources.get(key, "").startswith("Analogs"):
            # Preserve the original replay universe. A yield rebased to its
            # final quote is not an as-of observation of the level.
            continue
        if key in ctx.prices and ctx.units[key] == info["unit"]:
            out[symbol] = key
    return out


def _assets(ctx, meta, targets):
    return {s: _asset(s, ctx.prices[k], meta[s]["unit"] == "bp", ctx.sources[k])
            for s, k in targets.items()}


def _scan(leaders, assets, underlyings, last, pairs, *, covered=None):
    for a, b in pairs:
        structural = bool(mechanical.reasons(a, b, underlyings=underlyings))
        done = None if covered is None else covered.get(tuple(sorted((a, b))))
        for rec in _pair((a, b), (assets[a], assets[b]), last, leaders.floors, structural, done):
            leaders.offer(rec, rec["related"])


def _crosses(ctx, meta):
    """Where Analogs lacks a public tape, cross two same-day H.10 noon fixes."""
    needed = [s for s in ("EURBRL", "EURINR", "EURKRW") if s in meta
              and s not in ctx.prices
              and ctx.sources.get("USD" + s[3:], "").startswith("Fed H.10")]
    if not needed:
        return

    def stop(_, reason):
        if getattr(reason, "code", None) in (401, 403, 429, 451):
            raise reason

    path = ctx.cache / ("hybrid-h10-" + ctx.as_of + ".json")
    try:
        if path.exists():
            data = json.loads(path.read_bytes())
        else:
            with transport.SHARED.on_backoff(stop):
                data = fx_sources.archive("EURUSD", scanner.START, ctx.as_of)
            if not data or min(data.values()) <= 0:
                raise ValueError("Missing or invalid H.10 EURUSD")
            path.write_text(json.dumps(data, sort_keys=True, allow_nan=False))
        eur = pd.Series(data, dtype=float).sort_index()
        eur.index = pd.to_datetime(eur.index)
        for sym in needed:
            series = (eur * ctx.prices["USD" + sym[3:]]).dropna()
            ctx.add_price("hybrid:" + sym, series, "%", "Fed H.10 noon NY cross fix")
    except (KeyError, OSError, RuntimeError, ValueError) as exc:
        ctx.missing.add(f"Hybrid synchronous H.10 EUR crosses ({type(exc).__name__})")


def _record(ctx, rec, targets, *, emit):
    """Map either an observed historical contract or a current edition identity."""
    row = normalized(rec)
    x = row["x"]
    a, b = (targets.get(rec[k], rec[k]) for k in ("a", "b"))
    note = "1Y related" if rec.get("related") else "1Y"
    if any(ctx.sources.get(k, "").startswith("Fed H.10") for k in (a, b)):
        note += " · latest common observation per Fed H.10 batch, first common fixing after release"
    elif {rec["a"], rec["b"]} & LAGGED:
        note += " · first common close after both releases, latest observation per batch"
    if emit:
        legs = ((a, x["adir"], rec["amove"]), (b, x["bdir"], rec["bmove"]))
        row["x"]["drho"] = rec.get("drho")
        when = rec["available"]
        ctx.emit(row, a, role="leg_a", direction=x["adir"], note=note, available=when)
        ctx.emit(row, b, role="leg_b", direction=x["bdir"], note=note, available=when)
        ctx.emit(row, row["id"], role="joint", direction=x["direction"], legs=legs,
                 note=note + " · both signed strikes on common sessions", available=when)
    else:
        ctx.map(row, a, role="leg_a", note=note)
        ctx.map(row, b, role="leg_b", note=note)
        ctx.map(row, row["id"], role="joint", note=note + " · both signed strikes on common sessions")


def _publish(ctx, targets, leaders):
    doc = json.loads((ctx.inputs / "hybrid-data" / "evolving" / "attention" / "1Y.json").read_bytes())
    for rec in doc["rows"] + doc["related_rows"]:
        _record(ctx, rec, targets, emit=False)
    # One event per pair, including across signs, tenors and changes of
    # related status. The session index counts observed common closes.
    last = {}
    for rec in leaders.rows():
        pair = mechanical.key(rec["a"], rec["b"])
        if rec["session"] - last.get(pair, -10) >= 10:
            last[pair] = rec["session"]
            _record(ctx, rec, targets, emit=True)


def replay(ctx):
    """Recreate each day's published 1Y top 200 plus separate related 40."""
    meta, underlyings = _universe(ctx)
    _crosses(ctx, meta)
    targets = _targets(ctx, meta)
    for symbol in sorted(set(meta) - set(targets)):
        ctx.missing.add(f"Hybrid {symbol} verified daily closes")
    assets = _assets(ctx, meta, targets)
    leaders = _Leaders(meta, ctx.as_of)
    # Processing order only affects how early the score bounds can prune.
    pairs = sorted(combinations(sorted(assets), 2),
                   key=lambda pair: sum(meta[s]["asset_class"] == "fx" for s in pair))
    # Most dates have 200 unrelated rows above 60. Compute those first,
    # then fill only dates that need lower-scoring records. This is just
    # a search order. The final publication has no lower score limit.
    leaders.floors[0] = 60.
    _scan(leaders, assets, underlyings, ctx.as_of, pairs)
    _scan(leaders, assets, underlyings, ctx.as_of, pairs, covered=leaders.fill())
    _publish(ctx, targets, leaders)
