"""Attention > Moves: closes of the edition's day that are posted only after the morning build.

The build runs about 07:20 Singapore time. Japan's finance ministry posts its yields at 08:30. Eurex's settlements can be
late too (22 December 2026): Germany then shows the Bundesbank's midday fixing, and France, Italy and Spain the session
before. moves_late.yml runs this on the published files until both have the day, and puts those rows into the same
edition. No other row is touched.

    python -m seasonality.moves_late FOLDER         (a copy of the seasonality-data branch, changed in place)

It ends with 0 when the edition has every close of its day, and with 75 while some are still to come.
"""
from __future__ import annotations

import json
import sys
import time
from datetime import date, timedelta
from pathlib import Path

from scripts.freshness import is_session

from . import moves, moves_extremes as extremes, moves_feeds as feeds

WAIT = 75


def session(calendar, doc):
    """The calendar's last session up to the edition's day."""
    day = date.fromisoformat(doc["asof"])
    while not is_session(calendar, day):
        day -= timedelta(days=1)
    return day


def missing(doc, kept):
    """(the last Eurex session up to the edition's day, the markets without its settlement)"""
    day = str(session("XETR", doc))
    return day, {p for p in feeds.EUREX if day not in kept["moves"].get(p, {}).get("front", {})}


def euro(doc, kept, read, refresh, pause, captured=None):
    """(rows of the markets that Eurex settles, when it has added a settlement to kept; whether some are missing)"""
    day, before = missing(doc, kept)
    if not before:
        return [], False
    try:
        out = day in read(min(before))[0]
    except feeds.FAILED as exc:
        print(f"Moves: Eurex did not answer ({type(exc).__name__})")
        return [], True
    if out:
        time.sleep(pause)
        refresh(kept)
    left = missing(doc, kept)[1]
    print(f"Moves: {len(before - left)} of {len(before)} settlements of {day} added")
    asof = date.fromisoformat(doc["asof"])
    older = {name: extremes.climbed(rungs) for name, rungs in kept.get("older", {}).items()}
    return [r for x in feeds.kept_rows(kept, asof) if x[6] == "XETR" for r in moves.single(asof, *x, older=older, captured=captured)
            if left != before], bool(left)


def japan(doc, read, captured=None):
    """(Japan's yields and curves, when the finance ministry has the day; whether it is still to come)"""
    day, old = session("JPY", doc), {r["id"]: r for r in doc["rows"]}
    if all(r["last"] >= str(day) for sid, r in old.items() if sid.startswith("CRV_JP_GOV_")):
        return [], False
    try:
        history = read(day)
    except feeds.FAILED as exc:
        print(f"Moves: Japan's finance ministry did not answer ({type(exc).__name__})")
        return [], True
    names = moves.universe()
    found = [(sid, *names[sid], *x) for sid, x in history.items()]
    found += [(meta["id"], "Rates", name, meta, d, c) for meta, name, d, c, _ in moves.slopes(history)]
    print(f"Moves: {len(found)} rows of Japan for {day}")
    return [r for sid, *x in found for r in moves.single(date.fromisoformat(doc["asof"]), sid, *x, "JPY",
                                                         captured=captured, doubt=old.get(sid, {}).get("disputed", ()))], not found


def add(doc, rows):
    """The same edition with these rows in it."""
    new = moves.edition(doc["rows"] + rows, doc["missing"], doc["asof"])
    known = {(x["group"], x["name"]) for part in ("rows", "late", "short") for x in new[part]}
    for part in ("late", "short"):          # the published file holds only the names of these
        new[part] += [x for x in doc[part] if (x["group"], x["name"]) not in known]
    return new


def drop_ranks(folder, doc):
    """Late rows lack the private path for an exact new rank. Keep only unchanged readings."""
    path = folder / "moves_rank.json"
    if not path.exists():
        return
    try:
        ranks = json.loads(path.read_text())
        by_id = ranks["rows"]
        good = {row["id"]: r for row in doc["rows"] if (r := by_id.get(row["id"]))
                and r["last"] == row["last"] and r["move"] == row["move"]}
        if len(good) != len(by_id):
            ranks["rows"] = good
            path.write_text(json.dumps(ranks, separators=(",", ":"), allow_nan=False))
    except (ValueError, OSError, KeyError, TypeError, AttributeError):
        # A bad optional file cannot block the settlement. The browser repeats the match.
        print("Movers ranks unavailable for late closes")


def reissue_averages(folder, before, after, captured):
    """Keep matched rows. A new settlement has only its own tape in this job."""
    from . import moves_dates, moves_history as history

    if not (folder / "moves_avg.json").exists():
        return
    prior = moves_dates.averages(folder, before)
    old = {r["id"]: r for r in before["rows"]}
    fresh = {}
    for row in after["rows"]:
        sid = row["id"]
        if row == old.get(sid) and sid in prior:
            fresh[sid] = prior[sid]
        elif id(row) in captured:
            s, calendar, loose, doubt = captured[id(row)]
            excluded = doubt | moves.quarantined(s.meta)
            sample = history.measurements(s, calendar, loose, excluded=excluded, raw_only=True, horizons=moves.DAILY)
            current = history._today(row, captured[id(row)], excluded)
            raw = [current.get(h, (None,))[0] for h in moves.DAILY]
            first, ranks, means = moves_dates._ranks(sample, row["last"], raw)
            fresh[sid] = dict(first=first, last=row["last"], m34=row["m34"], p34=ranks[len(moves.HORIZONS):],
                              long=means, sheet34=False)
    history.save_averages(folder, after, fresh)


def drop_cards(folder, before, after):
    """No tape is available here. Reissue only unchanged rows of this exact build."""
    path = folder / "moves_scan.json"
    if not path.exists():
        return
    try:
        scan = json.loads(path.read_text())
        if (scan["version"] != 1 or scan["asof"] != before["asof"] or scan["built_at"] != before["built_at"]):
            raise ValueError("Wrong scan edition")
        old = {r["id"]: r for r in before["rows"]}
        same = {r["id"] for r in after["rows"] if r == old.get(r["id"])}
        key = scan["cardFields"].index("id") if "cardFields" in scan else "id"
        for tier in ("main", "thin"):
            scan[tier] = [c for c in scan[tier] if c[key] in same]
        scan["coverage"] = {sid: v for sid, v in scan["coverage"].items() if sid in same}
        moves.scan_totals(scan)
        scan["built_at"] = after["built_at"]
        path.write_text(json.dumps(scan, separators=(",", ":"), allow_nan=False, ensure_ascii=False))
    except (ValueError, OSError, KeyError, TypeError, AttributeError, IndexError, OverflowError):
        # A missing file is safer than a partial record. The page checks both stamps and current moves too.
        try:
            path.unlink(missing_ok=True)
        except OSError:
            print("Movers scan unavailable for late closes")


def main(folder, read=feeds.settlements, refresh=feeds.refresh, pause=feeds.PAUSE, tokyo=feeds.japan):
    doc, kept = (json.loads((folder / name).read_text()) for name in ("moves.json", "moves_kept.json"))
    captured = {}
    got = [japan(doc, tokyo, captured), euro(doc, kept, read, refresh, pause, captured)]
    rows, left = [r for x, _ in got for r in x], any(x for _, x in got)
    if rows:
        updated = add(doc, rows)
        moves.save(folder, updated, kept)
        drop_ranks(folder, updated)
        drop_cards(folder, doc, updated)
        try:
            reissue_averages(folder, doc, updated, captured)
        except Exception as exc:  # noqa: BLE001 - never delay a close for an optional supplement
            print(f"Movers averages unavailable for late closes ({type(exc).__name__})")
            (folder / "moves_avg.json").unlink(missing_ok=True)
        try:
            from . import moves_dates

            moves_dates.late(folder, doc, updated, captured)
        except Exception as exc:  # noqa: BLE001 - stale dates must never block a settlement
            print(f"Movers dates unavailable for late closes ({type(exc).__name__})")
            try:
                (folder / "moves_dates.json").unlink(missing_ok=True)
            except OSError:
                pass  # The reader also checks both edition stamps.
        from . import moves_closes
        moves_closes.send("late", folder, updated, captured, doc)
    if not left:
        print(f"Moves: the edition of {doc['asof']} is complete")
    return WAIT if left else 0


if __name__ == "__main__":
    sys.exit(main(Path(sys.argv[1])))
