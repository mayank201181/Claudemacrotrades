"""Use two existing, digest-checked public books from the same C13 capture."""
from __future__ import annotations

from datetime import datetime
from hashlib import sha256
import json
from zoneinfo import ZoneInfo

from analogs import publish, regimes

NY = ZoneInfo("America/New_York")


def known(event):
    """Use the public day before a holiday entry roll, including the CFTC lag."""
    day = event.public_day
    if not day or day > event.available:
        return None
    if event.stamp:
        # A Tokyo session or a Globex label can be ahead of New York.
        # Use only the session strictly before the bar's NY calendar date.
        try:
            stamp = datetime.fromisoformat(event.stamp)
        except (TypeError, ValueError):
            return None
        if stamp.tzinfo is None:
            return None
        day = min(day, stamp.astimezone(NY).date().isoformat())
    return day


def calendar(ctx):
    """No extra downloads. A missing optional history cannot stop C13."""
    root = ctx.inputs / "analogs-data"
    try:
        index = json.loads((root / "index.json").read_bytes())
    except (OSError, ValueError):
        return None
    books = {}
    for symbol, unit in zip(regimes.AXES, regimes.UNITS):
        try:
            item, = (r for r in index["universe"] if r["symbol"] == symbol)
            raw = (root / "assets" / (symbol + ".json")).read_bytes()
            doc = json.loads(raw)
            if (sha256(raw).hexdigest() != item["rev"] or doc["id"] != "assets/"+symbol
                    or doc["cutoff"] != index["cutoff"] or doc["schema"] != publish.SCHEMA
                    or doc["data"]["units"] != [unit] or item["last"] > item["expected"]
                    or item["last"] > index["as_of"]):
                raise ValueError("Mismatched regime input")
            publish.check_book(item, doc["data"])
            books[symbol] = doc["data"]
        except (OSError, ValueError, KeyError, IndexError, TypeError, OverflowError):
            ctx.missing.add(symbol + " regime history")
    return regimes.calendar(books, ctx.as_of)
