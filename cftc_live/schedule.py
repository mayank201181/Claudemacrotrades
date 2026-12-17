"""CFTC COT release schedule (standard library only, so the desk-health watchdog can import it).

Until 8 Dec 2026: Tuesday positions released Friday. From 14 Dec 2026 (twice weekly): Monday positions released
Wednesday, Wednesday positions released Friday. All 15:30 New York.
"""
import datetime as dt
from zoneinfo import ZoneInfo

SEMIWEEKLY_FROM = dt.date(2026, 12, 14)  # first Monday report, released Wed 16 Dec 2026
NY = ZoneInfo("America/New_York")
WIN = {"1y": 52, "3y": 156, "5y": 260}  # one chart point per Monday–Sunday week
# CFTC tentative dates, through 2027. Mirror in site/cftc.js.
# https://www.cftc.gov/MarketReports/CommitmentsofTraders/ReleaseSchedule/index.htm
RELEASE_SHIFT = {
    dt.date(2026, 12, 23): dt.date(2026, 12, 30), dt.date(2026, 12, 30): dt.date(2027, 1, 4),
    dt.date(2027, 6, 16): dt.date(2027, 6, 21), dt.date(2027, 11, 10): dt.date(2027, 11, 15),
    dt.date(2027, 11, 24): dt.date(2027, 11, 29), dt.date(2027, 12, 22): dt.date(2027, 12, 27),
}


def week(d):
    day = dt.date.fromisoformat(d)
    return (day.toordinal() - 1) // 7  # Monday = day 1


def release_utc(pos):
    """15:30 New York converted to UTC, or None for a non-report day or unannounced holiday move."""
    if pos >= SEMIWEEKLY_FROM:
        if pos.weekday() not in (0, 2) or pos == dt.date(2027, 12, 29):  # no 31 Dec release listed
            return None
        rel = RELEASE_SHIFT.get(pos, pos + dt.timedelta(days=2))
    else:
        if pos.weekday() != 1:
            return None
        rel = pos + dt.timedelta(days=3)
    return dt.datetime.combine(rel, dt.time(15, 30), NY).astimezone(dt.timezone.utc)


def expected_report(now):
    """Newest position date whose release time has passed: Tuesday (released Friday) before 14 Dec 2026, then
    Monday (released Wednesday) and Wednesday (released Friday). Returns (date, release time) as ISO strings."""
    now = now.astimezone(dt.timezone.utc)
    d = now.date()
    for back in range(0, 21):
        pos = d - dt.timedelta(days=back)
        rel = release_utc(pos)
        if rel and rel <= now:
            return pos.isoformat(), rel.isoformat()
    return None, None
