"""Refresh C09 from signed inputs and write the two bundle artifacts. See README.md."""
from __future__ import annotations

import argparse
import csv
import io
import json
import os
import sys
from collections import defaultdict
from dataclasses import fields
from datetime import date, datetime, timedelta
from pathlib import Path
from tempfile import NamedTemporaryFile
from zoneinfo import ZoneInfo

import exchange_calendars as xc

if __package__:
    from . import compact, markets, snapshot
else:
    import compact
    import markets
    import snapshot

FROZEN = Path(__file__).resolve().parent / "frozen"
NY = ZoneInfo("America/New_York")


def schedule(now, as_of=None):
    """Last completed New York session and one decision per month, including today."""
    local = now.astimezone(NY)
    limit = local.date() - timedelta(days=local.hour < 17)
    if as_of and as_of > limit:
        raise ValueError("Requested close has not finished")
    limit = as_of or limit
    if limit < snapshot.CUT:
        raise ValueError("The C09 daily series starts on 2026-12-16")
    cal = xc.get_calendar("XNYS", start="2026-01-01", end=limit + timedelta(days=35))
    index = cal.sessions[cal.sessions.date <= limit]
    dates = list(index.date)
    last = dates[-1]
    prior = {d.strftime("%Y-%m"): d for d in dates if d >= snapshot.FIRST_END}
    days = list(prior.values())
    partial = cal.next_session(index[-1]).month == last.month
    return days, dates, partial


def read(path):
    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def csv_text(columns, rows):
    out = io.StringIO()
    writer = csv.DictWriter(out, fieldnames=columns, lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return out.getvalue()


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile("w", encoding="utf-8", newline="", dir=path.parent, delete=False) as f:
        f.write(text)
    os.replace(f.name, path)


def inputs(cache):
    tapes, states = defaultdict(list), {}
    for folder in (FROZEN, cache):
        releases = folder / "releases.csv"
        if releases.exists():
            for r in read(releases):
                report = snapshot.Report(**{**r, "month": date.fromisoformat(r["month"]),
                                            "available": date.fromisoformat(r["available"]),
                                            "direction": int(r["direction"]), "eligible": int(r["eligible"])})
                if folder != FROZEN and (report.available <= snapshot.CUT or report.signal not in tapes):
                    raise ValueError("Cached release outside the C09 extension")
                tape = tapes[report.signal]
                if tape and (report.available <= tape[-1].available or report.month <= tape[-1].month):
                    raise ValueError("Unordered or duplicate assessment")
                tape.append(report)
        path = folder / "markets.json"
        if path.exists():
            for stamp, flags in json.loads(path.read_text(encoding="utf-8")).items():
                day = date.fromisoformat(stamp)
                if folder != FROZEN and day <= snapshot.CUT:
                    raise ValueError("Cached close overlaps the C09 archive")
                states[day] = markets.checked(day, flags)
    return tapes, states


def save_inputs(cache, tapes, states):
    rows = (vars(r) for key in sorted(tapes) for r in tapes[key] if r.available > snapshot.CUT)
    signed = {str(d): markets.checked(d, m) for d, m in states.items() if d > snapshot.CUT}
    write(cache / "releases.csv", csv_text([f.name for f in fields(snapshot.Report)], rows))
    write(cache / "markets.json", json.dumps(signed, sort_keys=True, indent=2) + "\n")


def run(cache, out, *, as_of=None, offline=False, now=None):
    now = now or datetime.now(NY)
    days, sessions, partial = schedule(now, as_of)
    questions = read(FROZEN / "odds_map.csv")
    samples = {(s["id"], s["status"]): s for s in read(FROZEN / "analogues.csv")}
    tapes, states = inputs(cache)
    if not offline and max(states) > days[-1]:
        raise ValueError("Cannot refresh over a newer cached session")
    if not offline and days[-1] > snapshot.CUT:
        if __package__:
            from .sources import update
        else:
            from sources import update
        update(questions, days, now, tapes, states)
    for d in days:
        if d not in states:
            raise ValueError(f"No completed SPX input for {d}")
    rows = [snapshot.observe(q, days, sessions, states, tapes, samples, partial) for q in questions]
    rows.sort(key=lambda r: (snapshot.ORDER.index(r["status"]), int(r["rank"])))
    if len(rows) != 20 or len({r["id"] for r in rows}) != 20:
        raise ValueError("Incomplete C09 map")
    body = csv_text(snapshot.COLUMNS, rows)
    markdown = compact.build(questions, list(csv.DictReader(io.StringIO(body))))
    if not offline:
        save_inputs(cache, tapes, states)
    write(out / "odds_now.csv", body)
    write(out / "odds_now.md", markdown)
    return rows


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--cache", type=Path, required=True, help="Public, signed input directory")
    ap.add_argument("--out", type=Path, required=True, help="Output directory")
    ap.add_argument("--as-of", type=date.fromisoformat, help="Last permitted date in New York (YYYY-MM-DD)")
    ap.add_argument("--offline", action="store_true", help="Read only the local clocks and close flags")
    args = ap.parse_args()
    try:
        rows = run(**vars(args))
    except (OSError, ValueError) as exc:
        print(f"C09 refresh failed: {exc}", file=sys.stderr)
        return 1
    print(f"C09 {rows[0]['as_of']} close, {len(rows)} rows, "
          f"{sum(r['status'] == 'unknown' for r in rows)} unknown")
    return 0


if __name__ == "__main__":
    sys.exit(main())
