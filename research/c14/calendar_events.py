"""Frozen public schedule known before each C13 observation day, never the eventual outcome."""
from datetime import date, timedelta
import json
from pathlib import Path

from attention.score import session_age
from .calendar_markets import BANK, banks_for

PIN = Path(__file__).with_name("calendar.json")


def _range(start, stop):
    while start <= stop:
        yield start.isoformat()
        start += timedelta(days=1)


def load(path=PIN):
    """Index every as-known flag before looking at observations or any returns."""
    data = json.loads(Path(path).read_text(encoding="utf8"))
    monitored = set()
    index = {}
    for bank, kind, first, last in data["monitored"]:
        if bank not in BANK or kind not in {"meeting", "data"} or first > last:
            raise ValueError(f"Bad monitoring window for {bank} {first}..{last}")
        for day in _range(date.fromisoformat(first), date.fromisoformat(last)):
            monitored.add((bank, kind, day))
    for bank, kind, known, when, label, source, retired in data["dates"]:
        at = date.fromisoformat(when)
        if not (source and label and bank in BANK and known < when and kind in {"meeting", "data"}
                and (not retired or known < retired <= when)):
            raise ValueError(f"Bad as-of record for {bank} {when}")
        start = max(date.fromisoformat(known), at - timedelta(days=16))
        stop = min(at, date.fromisoformat(retired) if retired else at)
        for day in _range(start, stop - timedelta(days=1)):
            if session_age(day, at) > 10:
                continue
            key = bank, kind, day
            index.setdefault(key, set()).add((when, label))
    return monitored, index


def events_for(mapping, cal, day, after=None):
    """First post-entry item published by day. Absence requires all issuers monitored."""
    monitored, index = cal
    banks = banks_for(mapping)
    out = {}
    for kind in ("meeting", "data"):
        keys = [(cc, kind, day) for cc in banks]
        absent = False if keys and all(key in monitored for key in keys) else None
        out[kind] = min((event for key in keys for event in index.get(key, ())
                         if event[0] > (after or day)), default=absent)
    return out
