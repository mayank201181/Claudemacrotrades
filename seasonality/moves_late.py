"""Attention > Moves: Eurex's settlements on days they come after the morning build.

The build asks Eurex about 07:20 Singapore time. When the day's settlements are not out by then, Germany shows the
Bundesbank's midday fixing and France, Italy and Spain the session before. moves_late.yml runs this on the published
files until Eurex has the settlements, and then puts those rows into the same edition. No other row is touched.

    python -m seasonality.moves_late FOLDER         (a copy of the seasonality-data branch, changed in place)

It ends with 0 when the edition has every settlement of its day, and with 75 while Eurex still lacks some.
"""
from __future__ import annotations

import json
import sys
import time
from datetime import date, timedelta
from pathlib import Path

from scripts.freshness import is_session

from . import moves, moves_feeds as feeds

WAIT = 75


def missing(doc, kept):
    """(the last Eurex session up to the edition's day, the markets without its settlement)"""
    day = date.fromisoformat(doc["asof"])
    while not is_session("XETR", day):
        day -= timedelta(days=1)
    return str(day), {p for p in feeds.EUREX if str(day) not in kept["moves"].get(p, {}).get("front", {})}


def add(doc, kept):
    """The same edition with the rows that the settlements in kept now make."""
    asof = date.fromisoformat(doc["asof"])
    rows = [r for x in feeds.kept_rows(kept, asof) if x[6] == "XETR" for r in moves.single(asof, *x)]
    new = moves.edition(doc["rows"] + rows, doc["missing"], doc["asof"])
    known = {(x["group"], x["name"]) for part in ("rows", "late", "short") for x in new[part]}
    for part in ("late", "short"):          # the published file holds only the names of these
        new[part] += [x for x in doc[part] if (x["group"], x["name"]) not in known]
    return new


def main(folder, read=feeds.settlements, refresh=feeds.refresh, pause=feeds.PAUSE):
    doc, kept = (json.loads((folder / name).read_text()) for name in ("moves.json", "moves_kept.json"))
    day, before = missing(doc, kept)
    if not before:
        print(f"Moves: the edition has the settlements of {day}")
        return 0
    try:
        out = day in read(min(before))[0]
    except feeds.FAILED as exc:
        print(f"Moves: Eurex did not answer ({type(exc).__name__})")
        return WAIT
    if out:
        time.sleep(pause)
        refresh(kept)
    left = missing(doc, kept)[1]
    if left != before:
        moves.save(folder, add(doc, kept), kept)
    print(f"Moves: {len(before - left)} of {len(before)} settlements of {day} added")
    return WAIT if left else 0


if __name__ == "__main__":
    sys.exit(main(Path(sys.argv[1])))
