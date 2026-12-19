"""Weekly changes in COT nets. Chart levels still use each week's final print."""
from datetime import date, timedelta
from math import isfinite
from statistics import stdev

from .schedule import SEMIWEEKLY_FROM, WIN, week

N = WIN["3y"]
START = SEMIWEEKLY_FROM.isoformat()
MAX_LAG = 4


def label(day):
    dow = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")[date.fromisoformat(day).weekday()]
    if day < START:
        return "weekly"
    if week(day) == week(START):
        return f"{dow} vs Tue (transition only)"
    return f"{dow} vs {dow}"


def matched(day, prior):
    """A missing Monday cannot be replaced by the previous Wednesday, or vice versa."""
    if not prior or week(day) - week(prior) != 1:
        return False
    if day < START:
        return True
    return prior >= START and date.fromisoformat(day) - date.fromisoformat(prior) == timedelta(weeks=1)


def week_slots(dates, values, n=N, extra=None):
    """One slot per calendar week, to and including the current report.

    After the switch retain only the current weekday. Empty slots separate
    the old weekly sample so no 1–4w difference can straddle the change.
    Missing observations stay empty. No lag can silently stretch.
    """
    end = week(dates[-1])
    start = end - n + 1
    cut = week(START)
    slots = [None] * n
    dow = date.fromisoformat(dates[-1]).weekday()
    supplement = ((d, v) for d, v in (extra or {}).items()
                  if START <= d < dates[-1] and d not in dates)
    for source in (zip(dates[-2*n:], values[-2*n:]), supplement):
        for day, value in source:
            w = week(day)
            if (start <= w <= end and (w < cut or date.fromisoformat(day).weekday() == dow)
                    and value is not None and isfinite(value)):
                slots[w-start] = value
    if start < cut <= end:
        slots[cut-start:cut-start] = [None] * MAX_LAG
    return slots


def baseline(dates, prior, lag):
    """Label the actual date, including a Monday no longer in the weekly chart."""
    if prior[-lag] is None:
        return None
    if dates[-1] < START:
        return dates[-1-lag]
    return (date.fromisoformat(dates[-1]) - timedelta(weeks=lag)).isoformat()


def replaced(dates, values, weekly):
    """Only the derived nets a 1-per-week chart omits, on today's weekday."""
    if dates[-1] < START:
        return {}
    keep = set(weekly)
    dow = date.fromisoformat(dates[-1]).weekday()
    return {dates[i]: int(values[i]) for i in range(max(0, len(dates)-2*N), len(dates)-1)
            if i not in keep and dates[i] >= START and date.fromisoformat(dates[i]).weekday() == dow
            and values[i] is not None and isfinite(values[i])}


def deltas(slots, lag):
    return [b-a for a, b in zip(slots, slots[lag:]) if a is not None and b is not None]


def classify(net, prior):
    """Sign flip, then largest 1–3w change relative to strictly prior same-lag changes."""
    if prior[-1] is not None and net * prior[-1] < 0:
        return "FLIP", 1 if net > 0 else -1, 1, None
    largest, weeks = 0, None
    for lag in (1, 2, 3):
        if prior[-lag] is None:
            continue
        history = deltas(prior, lag)
        if len(history) < 10:
            continue
        sd = stdev(history)
        if sd and abs((net - prior[-lag]) / sd) > abs(largest):
            largest, weeks = (net - prior[-lag]) / sd, lag
    if abs(largest) >= 2:
        signal, side = ("SURGE", 1) if largest > 0 else ("DROP", -1)
        return signal, side, weeks, largest
    return None
