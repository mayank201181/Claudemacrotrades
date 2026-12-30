"""Validate the ingredients of the fixed L2 and L3 events against archived closes.

Recheck only observations in the original windows. The first SPX high and
the DXY impulse horizon are given. No search for another extreme, no new
episode boundaries and no use of the macro signals or the validation panel.
"""

from __future__ import annotations

import argparse
from bisect import bisect_left, bisect_right
from collections import Counter, defaultdict
import csv
from datetime import date, timedelta
import io
import json
import math
from pathlib import Path
from statistics import stdev

from path_check import HERE, checked, comparisons, originals, read

DAY = timedelta(days=1)
parse = date.fromisoformat


def stock(series, sessions, start, breach, bottom):
    """Starting at the archived peak, test the drawdown, low and first recovery."""
    peak = series[start]
    i = sessions.index(start)
    j = sessions.index(breach)
    assert j >= 19 and i < j < len(sessions) - 1
    if any(series[d] >= peak or series[d] <= 0.9 * peak for d in sessions[i + 1 : j]):
        return "high_or_breach"
    if series[breach] > 0.9 * peak:
        return "depth"
    if min(sessions[j:], key=lambda d: (series[d], -d.toordinal())) != bottom:
        return "trough"
    for pos in range(j + 1, len(sessions)):
        if series[sessions[pos]] > max(series[d] for d in sessions[pos - 20 : pos]):
            return "same" if pos == len(sessions) - 1 else "earlier"
    return "no_recovery"


def previous(d):
    return d - (3 if d.weekday() == 0 else 1) * DAY


def scale(series, sessions, start):
    # Returns label their later endpoint. The left side of the 365-day
    # interval is open. Never bridge a missing weekday or introduce a session.
    available = set(sessions)
    moves = [
        math.log(series[d]) - math.log(series[previous(d)])
        for d in sessions
        if start - 365 * DAY < d <= start and previous(d) in available
    ]
    assert len(moves) >= 126
    return stdev(moves)


def dollar(series, dates, start, peak, horizon, sigma):
    """Check only this impulse, up to and including its published recognition."""
    rising = [d for d in dates if d <= peak]
    assert rising[0] == start and rising[-1] == peak and 5 * len(rising) >= 4 * (horizon + 1)
    if math.log(series[peak] / series[start]) < 2 * sigma * math.sqrt(horizon):
        return "size", None
    if series[peak] < max(series[d] for d in rising):
        return "higher", None
    for day in dates[len(rising) :]:
        reversal = math.log(series[peak] / series[day])
        if reversal <= 0:
            return "cancelled", day
        if reversal >= sigma * math.sqrt(21):
            return ("same", None) if day == dates[-1] else ("earlier", day)
    return "short", None


def fixed_events(work, lead):
    """Bind every eligible event in its existing A2 episode, including later dates."""
    pins = json.loads((HERE / "manifest.json").read_bytes())["c08_sha256"]
    primary = json.loads((HERE / "primary_receipt.json").read_bytes())["sha256"]
    path = checked(HERE / "episodes.csv", primary["episodes.csv"])
    episodes = [r for r in read(path) if r["lead"] == lead]
    file, family, symbol, label = (
        ("events/equity.csv", "equity10", "SPX", "stabilisation")
        if lead == "L2"
        else ("events/fx.csv", "fx", "DXY", "peak")
    )
    table = [
        r
        for r in read(checked(work / "research" / "c08" / file, pins[file]))
        if (r["economy"], r["family"], r["instrument"]) == ("USA", family, symbol)
    ]
    links = {(r["episode"], r["event"]): r for r in table} if lead == "L2" else {}
    for episode in episodes:
        anchor, end = episode["event"], episode["cluster_end"]
        event = sorted(
            (r for r in table if r["event"] == label and anchor <= r["date"] <= end), key=lambda r: r["date"]
        )
        assert len(event) == int(episode["events"]) and event[0]["date"] == anchor and event[-1]["date"] == end
        for r in event:
            if lead == "L2":
                peak = links[r["episode"], "peak"]
                bottom = links[r["episode"], "trough"]
                assert r["date"] == r["known"] == bottom["known"]
                assert peak["date"] >= "1976-06-01"
                r = dict(r, start=peak["date"], breach=peak["known"], bottom=bottom["date"])
            yield anchor, r


def comparison(work):
    alt = defaultdict(dict)
    for sym, src, x in comparisons(work):
        if sym in ("DXY", "SPX"):
            alt[sym][src] = (x, min(x), max(x))
    market = originals(work)
    for lead, sym in [("L2", "SPX"), ("L3", "DXY")]:
        series = market[sym]
        dates = sorted(series)
        for anchor, row in fixed_events(work, lead):
            start, event, end = map(parse, (row["start"], row["date"], row["known"]))
            j = bisect_left(dates, start)
            finish = bisect_right(dates, end)
            path = dates[j:finish]
            assert path[0] == start and path[-1] == end and event in path
            if lead == "L2":
                breach, bottom = map(parse, (row["breach"], row["bottom"]))
                first = min(j, bisect_left(dates, breach) + 1 - 20)
                required = dates[first:finish]
                assert max((v - u).days for u, v in zip(required, required[1:])) <= 30
                assert stock(series, required, start, breach, bottom) == "same"
            else:
                horizon = int(row["horizon"])
                weekdays = [
                    start + n * DAY for n in range((end - start).days + 1) if (start + n * DAY).weekday() < 5
                ]
                assert weekdays[horizon] == event and 1 <= len(weekdays) - horizon - 1 <= 21
                assert max((v - u).days for u, v in zip(path, path[1:])) <= 7
                first = bisect_left(dates, previous(start - 364 * DAY))
                required = dates[first:finish]
                sigma = scale(series, required, start)
                assert dollar(series, path, start, event, horizon, sigma) == ("same", None)
            for name, (x, a, b) in sorted(alt[sym].items()):
                if end < a or start > b:
                    continue
                missing = sum(d not in x for d in required)
                rec = dict(
                    lead=lead,
                    anchor=anchor,
                    event=event,
                    known=end,
                    source=name,
                    start=start,
                    breach=row.get("breach"),
                    trough=row.get("bottom"),
                    weekdays=row.get("horizon"),
                    required=len(required),
                    missing=missing,
                    check="missing",
                    conflict=None,
                    fixed_sigma=None,
                    peak_gap_bp=None,
                    original_reversal=None,
                    archive_reversal=None,
                    original_at_conflict=None,
                    archive_at_conflict=None,
                )
                if lead == "L2":
                    if not missing:
                        rec["check"] = stock(x, required, start, breach, bottom)
                elif all(d in x for d in path):
                    rec["peak_gap_bp"] = round(10000 * (x[event] / series[event] - 1), 4)
                    rec["fixed_sigma"] = dollar(x, path, start, event, horizon, sigma)[0]
                    rec["original_reversal"] = round(
                        math.log(series[event] / series[end]) / (math.sqrt(21) * sigma), 6
                    )
                    if missing or a > start - 365 * DAY:
                        rec["check"] = "lookback"
                    else:
                        other = scale(x, required, start)
                        rec["check"], rec["conflict"] = dollar(x, path, start, event, horizon, other)
                        rec["archive_reversal"] = round(
                            math.log(x[event] / x[end]) / (math.sqrt(21) * other), 6
                        )
                        if conflict := rec["conflict"]:
                            rec["original_at_conflict"] = round(
                                math.log(series[event] / series[conflict]) / (math.sqrt(21) * sigma), 6
                            )
                            rec["archive_at_conflict"] = round(
                                math.log(x[event] / x[conflict]) / (math.sqrt(21) * other), 6
                            )
                yield rec


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--work", type=Path, required=True)
    p.add_argument("--write", action="store_true")
    args = p.parse_args()
    out = list(comparison(args.work))
    f = io.StringIO()
    writer = csv.DictWriter(f, fieldnames=out[0], lineterminator="\n")
    writer.writeheader()
    writer.writerows(out)
    path = HERE / "event_marks.csv"
    if args.write:
        path.write_bytes(f.getvalue().encode())
    else:
        assert path.read_bytes() == f.getvalue().encode()
    print("Fixed-date comparisons", dict(Counter((r["lead"], r["check"]) for r in out)))


if __name__ == "__main__":
    main()
