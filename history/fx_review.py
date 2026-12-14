"""NY-roll FX diagnostics. Only aggregates in bp leave the private audit.

The prior distribution is evidence of a possible bid spread, not proof of
it. Require corroboration from actual quotes at all three alternate cuts on
the test date too. Never update a stored observation or reprice its legs.
"""
from collections import deque
from datetime import date, timedelta
from functools import lru_cache
from math import floor, isfinite
from statistics import median

from scripts.freshness import is_session


def observed_hours(frame, stop, ny):
    """Capture actual first/last hour inputs *before* quiet-hour fill.

    Presence with None distinguishes a known empty slot from an unavailable
    tape. Preserve only the two endpoints per day in run-local memory.
    """
    slots = {"o": {}, "c": {}}
    # A partial or inverted observation cannot corroborate another venue.
    # Use the same bounds as the daily candle builder. A genuine flat
    # hourly quote remains usable because this runs before any carry.
    valid = (frame[["open", "high", "low", "close"]].notna().all(axis=1)
             & (frame.low > 0) & (frame.high < float("inf"))
             & (frame.low <= frame.open) & (frame.low <= frame.close)
             & (frame.high >= frame.open) & (frame.high >= frame.close))
    local = frame.index.tz_convert(ny)
    for field, hour, column in (("o", 17, "open"), ("c", 16, "close")):
        mask = ((local.hour == hour) & (local.minute == 0) & (local.second == 0)
                & (frame.index + timedelta(hours=1) <= stop))
        for stamp, value in frame[column].where(valid).loc[mask].items():
            day = stamp.tz_convert(ny).date()
            if field == "o":
                day += timedelta(days=1)
            if day.weekday() < 5:
                slots[field][day.isoformat()] = float(value) if _positive(value) else None
    return slots


def _positive(v):
    return type(v) in (float, int) and isfinite(v) and v > 0


def _p90(values):
    ordered = sorted(values)
    pos = .9 * (len(ordered) - 1)
    low = int(pos)
    return ordered[low] + (ordered[min(low+1, len(ordered)-1)] - ordered[low]) * (pos-low)


def _spread(history, gap, field):
    """One-sided allowance after 60 distinct earlier sessions, at most 120.

    Test recurrence beyond rounding and the initial band. Reject a sustained
    scale/side shift whose typical observation already fails that band.
    """
    if len(history) < 60:
        return 0.
    side = 1 if gap > 0 else -1
    if sum(side * g > 0 for g, _ in history) < .75 * len(history):
        return 0.
    excess = [side * g - limit for g, limit in history]
    if median(excess) >= 0 or sum(v > 0 for v in excess) < .1 * len(history):
        return 0.
    # A few bp at the final bid tick. Opening ticks can be farther apart
    # as trading resumes. Never generalise to the opposite sign.
    allowance = max(0., min(3. if field == "c" else 5., _p90(excess)))
    return floor(allowance * 10000) / 10000


@lru_cache(maxsize=1024)
def _sessions(calendar, end):
    if not end:
        return frozenset()
    days = set()
    try:
        last = date.fromisoformat(end)
        for n in range(90):
            day = last - timedelta(days=n)
            if is_session(calendar, day):
                days.add(day.isoformat())
                if len(days) == 20:
                    break
    except (ValueError, KeyError, RuntimeError):
        return frozenset()
    return frozenset(days)


class Review:
    """One directly observed cross. Make no claims from unmatched closes."""

    def __init__(self, book, key, legs, base, category):
        self.keys = (key, *legs)
        self.base = base
        self.onshore = category == "ndf_spread"
        self.feeds = [book.specs.get(k, {}).get("feed") for k in self.keys]
        self.bid = all(f == "duka" for f in self.feeds)
        self.basis = "bid" if self.bid else "hourly" if all(f == "nyhour" for f in self.feeds) else "mixed"
        self.eligible = (self.bid and not self.onshore and
                         all(book.specs[k].get("second_feed") == "nyhour" for k in self.keys))
        self.cuts = [getattr(book, "fx_cuts", {}).get(k, {}) for k in self.keys]
        self.journal = {r["date"] for k in self.keys for r in book.meta.get(k, {}).get("quarantine", ())}
        meta = book.meta.get(key, {})
        self.calendar = meta.get("calendar") or book.specs[key].get("calendar") or "FX"
        self.sessions = _sessions(self.calendar, meta.get("expected") or book.asof)
        self.warm = deque(maxlen=120)
        self.output = dict(pair=key, left=legs[0] or "", right=legs[1] or "", basis=self.basis, base=base)

    def begin(self, field):
        self.field = field
        self.warm.clear()
        self.gaps = []
        self.before = self.confirmed = self.carry = 0
        self.extension = 0.
        self.outlier = self.disagrees = False

    def carried(self, day):
        for f, cuts in zip(self.feeds, self.cuts):
            if f == "nyhour" and cuts.get(self.field, {}).get(day, 1) is None:
                self.carry += day in self.sessions
                return True
        return False

    def corroborated(self, day, quotes, limit):
        # Require three independently observed inputs. Do not use a different
        # publication hour or a held quote as supporting evidence.
        other = [slots.get(self.field, {}).get(day) for slots in self.cuts]
        if not all(_positive(v) for v in other):
            return None
        if any(abs(10000*(v/ref - 1)) > min(self.base, 10) for v, ref in zip(quotes, other)):
            return False
        direct, a, b = other
        left = 1 / a if self.keys[1].startswith("USD") else a
        right = 1 / b if self.keys[2].startswith("USD") else b
        return abs(10000 * (direct * right / left - 1)) <= limit

    def observe(self, day, gap, limit, quotes, reason, *, scored):
        bad = abs(gap) > limit
        evidence = None
        extra = 0.
        eligible = (self.eligible and day not in self.journal and abs(gap) <= 1000
                    and is_session(self.calendar, date.fromisoformat(day)))
        if scored and bad and eligible:
            evidence = self.corroborated(day, quotes, limit)
            if evidence and reason in {"g10_spread", "other_spread"}:
                candidate = _spread(self.warm, gap, self.field)
                if abs(gap) <= limit + candidate:
                    extra = candidate
        if scored and day in self.sessions:
            self.gaps.append(abs(gap))
            self.before += bad
            self.confirmed += extra > 0
            self.extension = max(self.extension, extra)
            self.disagrees |= bad and (evidence is False or reason in {
                "direct_gap", "quote_leg_gap", "base_leg_gap"})
            self.outlier |= abs(gap) > 1000
        if eligible:
            self.warm.append((gap, limit))
        return limit + extra

    def finish(self):
        g = self.gaps
        n = len(g)
        flagged = self.before - self.confirmed
        if not n:
            cause = "no_overlap"
        elif not flagged:
            cause = "recurrent_spread" if self.confirmed else "within_band"
        elif self.outlier:
            cause = "scale_or_symbol"
        elif self.disagrees:
            cause = "alternate_disagrees"
        elif self.onshore:
            cause = "onshore"
        elif self.basis == "mixed":
            cause = "mixed_cut"
        else:
            cause = "review_gap"
        self.output["close" if self.field == "c" else "open"] = dict(
            n=n, median=round(median(g), 4) if n else None, p90=round(_p90(g), 4) if n else None,
            max=round(max(g), 4) if n else None, before=self.before, flagged=flagged, carry=self.carry,
            confirmed=self.confirmed, extension=round(self.extension, 4), cause=cause)


def offline(root, output):
    """Replay a local export of history/v1. No Blob, network or credentials.

    Offline shards contain no alternate hourly feed. Report the original
    limit, without new exceptions or assumptions about quiet-hour activity.
    """
    import csv
    import os
    import re
    from pathlib import Path
    from technicals.chart_archive import private_dir
    from . import accuracy_fx, extensions
    from .accuracy import Book
    from .store import digest, unpack

    root, output = Path(root).resolve(strict=True), Path(output)
    private_dir(root)
    private_dir(output.parent)
    if output.suffix.lower() != ".csv" or output.exists() or output.is_symlink():
        raise ValueError("Choose an unused private CSV destination")

    def read(relative):
        target = (root / relative).resolve(strict=True)
        if not target.is_relative_to(root) or not target.is_file():
            raise ValueError("Unexpected private file")
        return target.read_bytes()

    index = unpack(read("index.gz"))
    lookup = {s["id"]: s for s in extensions.universe() if s["feed"] in ("duka", "nyhour")}
    specs, meta, data = {}, {}, {}
    for row in index["series"]:
        key = row["id"]
        if key not in lookup:
            continue
        spec = lookup[key]
        if key in specs or any(row[k] != spec[k] for k in ("source", "unit", "symbol")):
            raise ValueError("Duplicate or incompatible FX series")
        meta[key], specs[key] = row, spec
        if not row["rows"]:
            continue
        sha = row["sha256"]
        if not re.fullmatch("[a-f0-9]{64}", sha):
            raise ValueError("Invalid FX shard reference")
        body = read(f"series/{key}/{sha}.gz")
        if len(body) != row["bytes"] or digest(body) != sha:
            raise ValueError("FX shard integrity failure")
        item = unpack(body)
        if (item["id"] != key or item["d"] != sorted(set(item["d"])) or
                any(len(item[c]) != row["rows"] for c in "dohlc") or
                item["d"][0] != row["first"] or item["d"][-1] != row["last"]):
            raise ValueError("FX coverage mismatch")
        data[key] = item

    book = Book(specs, meta, data, full=False, asof=index["asof"])
    accuracy_fx.run(book)
    if not book.fx_review:
        raise ValueError("No direct crosses to assess")
    fields = ("pair", "left", "right", "basis", "base")
    stats = ("n", "median", "p90", "max", "before", "cause")
    with os.fdopen(os.open(output, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600),
                   "w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f)
        writer.writerow([*fields, "scope", *(k + "_" + h for k in ("close", "open") for h in stats)])
        for r in book.fx_review:
            writer.writerow([*(r[x] for x in fields), "stored endpoints only, no alternate or activity proof",
                             *(r[k][h] for k in ("close", "open") for h in stats)])


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=offline.__doc__)
    parser.add_argument("--root", required=True, help="Private directory containing index.gz and series/")
    parser.add_argument("--out", required=True, help="Unused CSV path outside all Git worktrees")
    args = parser.parse_args()
    try:
        offline(args.root, args.out)
    except Exception:
        raise SystemExit("Private FX review unavailable. Check the local export, digests and destination.") from None
