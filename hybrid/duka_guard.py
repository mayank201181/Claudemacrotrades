"""Shared pre-storage checks for Dukascopy candles. Receipts contain no quotes."""
from contextlib import contextmanager
from functools import lru_cache
import logging
from contextvars import ContextVar
from datetime import date, datetime, timedelta, timezone
import json
import math
from pathlib import Path
from zoneinfo import ZoneInfo

from .cache import atomic_text

NY = ZoneInfo("America/New_York")
UTC = timezone.utc
# Gross identity and unit bounds, deliberately much wider than a trading range.
# A wrong instrument can have a perfectly normal range and a nonzero volume.
LEVELS = {"USDCNH": (3, 15), "AUDCNH": (1, 12), "SGDCNH": (1, 15),
          "EURCNH": (2, 25), "GBPCNH": (2, 30), "CNHJPY": (3, 60)}
SOURCES = {"chart", "bi5", "stored", "derived"}
REASONS = {"level", "range", "bounds", "jump", "invalid"}
ACTIONS = {"quarantine", "verified_bi5", "verified_yahoo", "verified_cross",
           "verified_chart", "kept_verified"}
_EVENTS = ContextVar("duka_events", default=None)


def session(stamp):
    """Map interval start in UTC to its NY-roll session. Sunday evening is Monday."""
    local = stamp.astimezone(NY)
    return (local.date() + timedelta(days=int(local.hour >= 17))).isoformat()


def reason(symbol, op, hi, lo, cl, previous=None):
    """Independent of the quote side. Never scale, clamp or fix a suspect quote."""
    if not all(isinstance(x, (float, int)) and not isinstance(x, bool)
               and math.isfinite(x) and x > 0 for x in (op, hi, lo, cl)):
        return "invalid"
    if not lo <= min(op, cl) <= max(op, cl) <= hi:
        return "bounds"
    band = LEVELS.get(symbol)
    if band and (lo < band[0] or hi > band[1]):
        return "level"
    # Reject extraordinary spans, not ordinary spreads. Give metals and
    # non-CNH crosses room for genuine dislocations. Flag gross level resets
    # even for a one-tick candle with no range.
    limit = 1.12 if band else 1.6 if symbol in {"XAUUSD", "XAGUSD"} else 1.35
    if hi > lo * limit:
        return "range"
    if previous and previous > 0 and max(op / previous, previous / op) > (1.25 if band else 2):
        return "jump"
    return ""


@contextmanager
def capture():
    """Use one context per worker. Only the first rejection and final disposition survive."""
    events = []
    token = _EVENTS.set(events)
    try:
        yield events
    finally:
        _EVENTS.reset(token)
        if _EVENTS.get() is not None:
            for row in events:
                note(row["id"], row["date"], row["reason"], row["source"], row["action"])


@lru_cache(maxsize=20)
def _notice(source, reason):
    # Standalone decoders may run without a private archive. One diagnostic
    # per class, with neither sessions nor observations in a public log.
    logging.getLogger(__name__).warning("Dukascopy candle excluded (%s, %s)", source, reason)


def note(symbol, day, reason, source, action="quarantine"):
    events = _EVENTS.get()
    if reason not in REASONS or source not in SOURCES or action not in ACTIONS:
        raise ValueError("Invalid quarantine category")
    if events is None:
        if action == "quarantine":
            _notice(source, reason)
        return
    day = date.fromisoformat(str(day)).isoformat()
    for row in events:
        if row["id"] == symbol and row["date"] == day:
            if action != "quarantine":
                row["action"] = action
            return
    events.append(dict(id=symbol, date=day, reason=reason, source=source, action=action))


def ledger(root, symbol):
    return Path(root) / "duka_quarantine" / (symbol + ".json")


@contextmanager
def record(root, symbol):
    """Keep date-only findings in the encrypted private cache across refreshes."""
    path = ledger(root, symbol)
    with capture() as events:
        if path.exists():
            for row in json.loads(path.read_text()):
                if row["id"] != symbol:
                    raise ValueError("Invalid private quarantine ledger")
                note(symbol, row["date"], row["reason"], row["source"], row["action"])
        before = [r.copy() for r in events]
        try:
            yield events
        finally:
            if events != before:
                atomic_text(path, lambda f: json.dump(events, f, sort_keys=True))


def chart(symbol, rows, *, daily=False, placeholders=False):
    """Validate chart/json3, dropping impossible candles before any raw cache write.

    Walk forward regardless of API order. Compare the open against the last
    accepted quote only over nearby hours. A bad quote never resets the anchor.
    """
    active, inactive = [], {}
    for i, row in enumerate(rows or []):
        if not isinstance(row, (list, tuple)) or len(row) != 6:
            continue
        stamp, *_, volume = row
        if (not isinstance(stamp, (float, int)) or not 0 <= stamp < 1e13
                or stamp % 3600000):
            continue
        if placeholders:
            inactive[i] = [stamp, 0, 0, 0, 0, 0]
        if not isinstance(volume, (float, int)) or not math.isfinite(volume) or volume <= 0:
            continue
        active.append((stamp, i, row))
    previous, last = None, None
    good = set()
    for stamp, i, row in sorted(active):
        check = previous if symbol and last is not None and stamp - last <= 72*3600000 else None
        problem = reason(symbol, *row[1:5], previous=check)
        if problem:
            t = datetime.fromtimestamp(stamp / 1000, UTC)
            note(symbol, t.date() if daily else session(t), problem, "chart")
            continue
        good.add(i)
        last, previous = stamp, row[4]
    return [row if i in good else inactive[i] for i, row in enumerate(rows or ())
            if i in good or i in inactive]


def stored(symbol, day, values):
    """Recheck CNH after a private cache restore, including close-only records."""
    if symbol not in LEVELS:
        return True
    op, hi, lo, cl = values
    problem = reason(symbol, *((cl,)*4 if op is hi is lo is None else values))
    if problem:
        note(symbol, day, problem, "stored")
    return not problem
