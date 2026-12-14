"""First due date and subsequent publication events, independently of market closes.

Use named local time zones. A release can precede today's market close or
follow it. The acquisition cutoff remains the last completed market session.
See release_times.md for series-specific publication evidence and assumptions.
"""
from datetime import UTC, date, datetime, time, timedelta
from functools import lru_cache
from zoneinfo import ZoneInfo

from scripts.freshness import is_session, lag, prior_close

DAY = timedelta(days=1)
# Announced BoE pause. The reopening release contains all intervening
# business dates, which remain sessions for both raw lag and coverage.
BOE_LAST, BOE_RETURN = date(2026, 12, 18), date(2027, 1, 4)
BY_ID = {
    "ESTR": ("Europe/Brussels", 8, 0),
    "SONIA": ("Europe/London", 10, 0),  # free database, second London business day
    "SOFR": ("America/New_York", 8, 0),
    "SOFR99": ("America/New_York", 8, 0),
    "CORRA": ("America/Toronto", 9, 0),
    "MYOR": ("Asia/Kuala_Lumpur", 10, 0),
    "AUON": ("Australia/Sydney", 9, 20),
    "SELIC": ("America/Sao_Paulo", 19, 0),
}
BY_SOURCE = {
    "Japan MoF": ("Asia/Tokyo", 9, 30),
    "ECB": ("Europe/Brussels", 12, 0),
    "ECB AAA spot curve": ("Europe/Brussels", 12, 0),
    "Bank of England": ("Europe/London", 12, 0),
    "Bank of Canada": ("America/Toronto", 10, 0),
    "Norges Bank": ("Europe/Oslo", 9, 0),
    "SNB": ("Europe/Zurich", 14, 30),
}


def _release(day, schedule):
    zone, hour, minute = schedule
    if zone == "America/Sao_Paulo" and day.month == 12:
        if day.day == 24 or day == prior_close(date(day.year + 1, 1, 1), "BRL", "daily"):
            hour, minute = 13, 30
    return datetime.combine(day, time(hour, minute), ZoneInfo(zone)).astimezone(UTC)


def _effective(calendar, d, ordinary):
    for _ in range(ordinary):
        d = prior_close(d, calendar, "daily")
    return d


def _swiss_month(d):
    """The portal publishes the previous month on the first Swiss banking day."""
    release = d.replace(day=1)
    while not is_session("CHF", release):
        release += DAY
    return release, prior_close(d.replace(day=1), "XSWX", "daily")


@lru_cache(maxsize=128)
def _project(calendar, session, now, forward, schedule, ordinary, monthly):
    if not schedule:
        # No asserted clock for this publisher. Preserve the observed desk
        # cadence and advance at the local close of the releasing session.
        return _effective(calendar, session, ordinary), tuple((t, i+1) for i,t in enumerate(forward))

    events = []
    if monthly:
        month = (session.replace(day=1) - DAY).replace(day=1)
        for _ in range(4):
            release, due = _swiss_month(month)
            events.append((_release(release, schedule), due))
            month = (month + 31*DAY).replace(day=1)
    else:
        # Account for a same-day release still pending after the raw close.
        day = prior_close(session, calendar, "daily")
        boe_curves = schedule == BY_SOURCE["Bank of England"]
        if boe_curves and BOE_LAST < day < BOE_RETURN:
            day = BOE_LAST
        while len(events) < len(forward) + 2:
            events.append((_release(day, schedule), _effective(calendar, day, ordinary)))
            day = BOE_RETURN if boe_curves and day == BOE_LAST else day + DAY
            while not is_session(calendar, day):
                day += DAY

    due = max(d for stamp, d in events if stamp <= now and d <= session)
    horizon = datetime.fromisoformat(forward[-1])
    # Number of observation sessions newly due since the index was written,
    # not the number of calendar days or the number of publication events.
    upcoming = tuple((stamp.isoformat().replace("+00:00", "Z"), lag(calendar, due, d))
                     for stamp, d in events if now < stamp <= horizon and d > due)
    return due, upcoming


def forecast(item, now):
    """Return None for non-clocked calendars, including sparse trade tapes."""
    key, source = item["id"], item["source"]
    monthly = source == "SNB"
    if not monthly and not (item["cadence"] == "daily" and (item["normal_lag"] or key == "SELIC")):
        return None
    schedule = BY_ID.get(key) or BY_SOURCE.get(source)
    calendar = item["calendar"]
    session = date.fromisoformat(item["expected"])
    due, events = _project(calendar, session, now, tuple(item["next"]), schedule,
                           item["normal_lag"], monthly)
    return dict(due=due.isoformat(), lag=lag(calendar, due, session), at=list(events))
