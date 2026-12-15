"""US travel-holiday anchors for holiday-shift-adjusted year-on-year comparisons.

A day-of-week aligned comparison (t vs t-364) keeps Mondays against Mondays but lets fixed-date holidays drift: in
one year Christmas is a Thursday, the next a Friday, and every few years the 364-day shift lands a week away from a
floating holiday. Inside a holiday's window the comparator is instead the same offset from the same holiday one year
earlier (Christmas Eve against Christmas Eve, the Sunday after Thanksgiving against the Sunday after Thanksgiving).
Outside every window it stays t-364.
"""
import datetime as dt


def easter(y):
    """Gregorian Easter Sunday (anonymous algorithm)."""
    a, b, c = y % 19, y // 100, y % 100
    d, e = b // 4, b % 4
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = c // 4, c % 4
    l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l) // 451
    mo = (h + l - 7 * m + 114) // 31
    da = (h + l - 7 * m + 114) % 31 + 1
    return dt.date(y, mo, da)


def _nth_weekday(y, month, weekday, n):
    d = dt.date(y, month, 1)
    d += dt.timedelta(days=(weekday - d.weekday()) % 7)
    return d + dt.timedelta(weeks=n - 1)


def _last_weekday(y, month, weekday):
    d = dt.date(y, month + 1, 1) - dt.timedelta(days=1)
    return d - dt.timedelta(days=(d.weekday() - weekday) % 7)


# name: (anchor function, first offset, last offset) in days around the anchor
HOLIDAYS = {
    "Thanksgiving": (lambda y: _nth_weekday(y, 11, 3, 4), -7, 7),
    "Christmas": (lambda y: dt.date(y, 12, 25), -9, 10),  # school-break run-up to New Year weekend
    "Independence Day": (lambda y: dt.date(y, 7, 4), -5, 5),
    "Easter": (easter, -7, 7),
    "Memorial Day": (lambda y: _last_weekday(y, 5, 0), -4, 1),
    "Labor Day": (lambda y: _nth_weekday(y, 9, 0, 1), -4, 1),
}


def comparator(d, lag_years=1):
    """(comparator date, holiday name or None) for date d, lag_years back."""
    for name, (fn, lo, hi) in HOLIDAYS.items():
        for y in (d.year, d.year - 1):  # early January sits in the previous year's Christmas window
            off = (d - fn(y)).days
            if lo <= off <= hi:
                return fn(y - lag_years) + dt.timedelta(days=off), name
    if lag_years == 1:
        return d - dt.timedelta(days=364), None
    # several years back: the same weekday nearest the same calendar date (364*k days drifts k*1.25 days a year)
    try:
        cal = d.replace(year=d.year - lag_years)
    except ValueError:  # 29 February
        cal = d.replace(year=d.year - lag_years, day=28)
    shift = (d.weekday() - cal.weekday() + 3) % 7 - 3
    return cal + dt.timedelta(days=shift), None
