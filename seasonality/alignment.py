"""Paired month-end controls for the seasonality drawer. Dates and moves only."""
from __future__ import annotations

from bisect import bisect_right
from calendar import monthrange
from datetime import date
from functools import lru_cache
from statistics import median

from history.publication import policy
from scripts.freshness import is_session
from . import core


@lru_cache(maxsize=4096)
def _month(calendar, year, month):
    dates = (date(year, month, i) for i in range(1, monthrange(year, month)[1] + 1))
    return tuple(day for day in dates if is_session(calendar, day))


def _offset(calendar, target):
    """Sessions remaining after the last scheduled close on or before target."""
    days = _month(calendar, target.year, target.month)
    n = bisect_right(days, target)
    # A closure at the start of a month could put the roll in the previous
    # month. There is then no in-month anchor for this comparison.
    return (days[n-1], len(days)-n) if n else (None, None)


def month_end(s: core.Series, entries, asof: date, years=core.YEARS):
    """Compare the scanner's calendar entries with a fixed local session offset.

    A year contributes only with identical horizon coverage on both sides.
    Never search backward for a missing close or forward through a data gap.
    """
    calendar = s.meta.get("calendar")
    if not calendar or not isinstance(calendar, str):
        return {"unavailable": "Unknown session calendar"}
    if (s.meta.get("cadence") or policy(s.meta)[0]) != "daily":
        return {"unavailable": "No continuous daily schedule", "calendar": calendar}

    day_index = {day: i for i,day in enumerate(s.d.astype(object)) if day <= asof}

    @lru_cache(maxsize=None)
    def leg(start):
        if start not in day_index:
            return None
        i = day_index[start]
        ends = [None] * len(core.HORIZONS)
        expected = start
        for n in range(1, max(core.HORIZONS)+1):
            if expected >= asof:
                break
            sessions = _month(calendar, expected.year, expected.month)
            j = bisect_right(sessions, expected)
            if j == len(sessions):
                sessions = _month(calendar, expected.year + (expected.month == 12), expected.month % 12 + 1)
                j = 0
            if not sessions or day_index.get(sessions[j]) != i+n:
                break
            expected = sessions[j]
            if n in core.HORIZONS and (expected-start).days <= 2*n+12:
                move = s.q(s.move(i,i+n))
                if move is not None:
                    ends[core.HORIZONS.index(n)] = [expected.isoformat(), move]
        return dict(start=start.isoformat(), ends=ends)

    def pair(target, left):
        standard, offset = _offset(calendar, target)
        days = _month(calendar, target.year, target.month)
        matched = days[-1-left] if len(days)>left else None
        original = leg(standard) if standard and (target-standard).days <= 6 else None
        return dict(target=target.isoformat(), left=offset, original=original, aligned=leg(matched))

    rows = []
    try:
        for entry in entries:
            reference, left = _offset(calendar, entry)
            if reference is None:
                rows.append(None)
                continue
            rows.append(dict(entry=entry.isoformat(), reference=reference.isoformat(), left=left,
                             years=[pair(core.shift_year(entry,j), left) for j in range(1,years+1)]))
    except (KeyError, ValueError, NotImplementedError):
        return {"unavailable": "Unsupported session calendar", "calendar": calendar}
    return dict(calendar=calendar, entries=rows)


def digest5(control):
    """Five years, five sessions. The pack reads only the first two entries."""
    out = []
    h = core.HORIZONS.index(5)
    for row in control.get("entries", [])[:2]:
        pairs = []
        for y in row["years"][:5] if row else []:
            a, b = y["original"], y["aligned"]
            if a and b and a["ends"][h] and b["ends"][h]:
                pairs.append((a["ends"][h][1], b["ends"][h][1]))
        out.append(dict(entry=row["entry"], left=row["left"], n=len(pairs),
                        medians=[median(x) for x in zip(*pairs)]) if pairs else None)
    return out
