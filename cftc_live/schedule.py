"""CFTC COT release schedule (standard library only, so the desk-health watchdog can import it).

Until 8 Dec 2026: Tuesday positions released Friday. From 14 Dec 2026 (twice weekly): Monday positions released
Wednesday, Wednesday positions released Friday. All 15:30 New York.
"""
import datetime as dt

SEMIWEEKLY_FROM = dt.date(2026, 12, 14)  # first Monday report, released Wed 16 Dec 2026
# Release dates the CFTC moved for US holidays beyond the normal two-day lag (CFTC release schedule page, Dec 2026:
# Dec 16, 18, 23, 30; Jan 04* 2027). Wed 23 Dec positions: Fri 25 Dec holiday, out Wed 30 Dec; Wed 30 Dec positions:
# Fri 1 Jan holiday, out Mon 4 Jan. Other holidays fall inside the page's LATE grace.
RELEASE_SHIFT = {dt.date(2026, 12, 23): dt.date(2026, 12, 30), dt.date(2026, 12, 30): dt.date(2027, 1, 4)}


def release_utc(pos):
    """Release time (UTC) of the report for position date pos, or None if pos is not a report day. 20:30 UTC is
    15:30 New York in winter (19:30 in summer; 20:30 is used all year, so the check is never early)."""
    if pos >= SEMIWEEKLY_FROM:
        if pos.weekday() not in (0, 2):
            return None
        rel = RELEASE_SHIFT.get(pos, pos + dt.timedelta(days=2))
    else:
        if pos.weekday() != 1:
            return None
        rel = pos + dt.timedelta(days=3)
    return dt.datetime.combine(rel, dt.time(20, 30), dt.timezone.utc)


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
