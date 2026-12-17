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


# Lunar New Year (first day of the first lunar month). Asian shipping, factory output and Hong Kong arrivals
# collapse for two to four weeks around it, and it moves by up to 19 days between years.
LNY = {2017: dt.date(2017, 1, 28), 2018: dt.date(2018, 2, 16), 2019: dt.date(2019, 2, 5), 2020: dt.date(2020, 1, 25),
       2021: dt.date(2021, 2, 12), 2022: dt.date(2022, 2, 1), 2023: dt.date(2023, 1, 22), 2024: dt.date(2024, 2, 10),
       2025: dt.date(2025, 1, 29), 2026: dt.date(2026, 2, 17), 2027: dt.date(2027, 2, 6), 2028: dt.date(2028, 1, 26)}


def lny(y):
    return LNY[y]


# Holiday sets by economy. PLAIN: no window, every day against t-364 (shipping lanes, chokepoints). ASIA: Lunar New
# Year (-21 to +35 days: factories close before, ports refill after) and China's October Golden Week.
PLAIN = {}
ASIA = {
    "Lunar New Year": (lny, -21, 35),
    "Golden Week": (lambda y: dt.date(y, 10, 1), -3, 9),
}


# Use the main festival day in India. Dates can vary regionally.
# https://www.timeanddate.com/holidays/india/diwali
_DIWALI = {
    2018: (11, 7), 2019: (10, 27), 2020: (11, 14), 2021: (11, 4),
    2022: (10, 24), 2023: (11, 12), 2024: (10, 31), 2025: (10, 20),
    2026: (11, 8), 2027: (10, 29), 2028: (10, 17),
}
INDIA = {"Diwali": (lambda y: dt.date(y, *_DIWALI[y]), -5, 5)}
# Showa Day through the substitute holiday after Children's Day.
JAPAN = {"Japan Golden Week": (lambda y: dt.date(y, 4, 29), 0, 7)}


def comparator(d, lag_years=1, table=None):
    """(comparator date, holiday name or None) for date d, lag_years back. table: holiday set (default US travel)."""
    table = HOLIDAYS if table is None else table
    for name, (fn, lo, hi) in table.items():
        for y in (d.year, d.year - 1):  # early January sits in the previous year's Christmas window
            try:
                off = (d - fn(y)).days
                if lo <= off <= hi:
                    return fn(y - lag_years) + dt.timedelta(days=off), name
            except KeyError:  # outside the lunar table: fall back to the plain comparison
                break
    if lag_years == 1:
        return d - dt.timedelta(days=364), None
    # several years back: the same weekday nearest the same calendar date (364*k days drifts k*1.25 days a year)
    try:
        cal = d.replace(year=d.year - lag_years)
    except ValueError:  # 29 February
        cal = d.replace(year=d.year - lag_years, day=28)
    shift = (d.weekday() - cal.weekday() + 3) % 7 - 3
    return cal + dt.timedelta(days=shift), None


def _australia_day(y):
    d = dt.date(y, 1, 26)
    return d + dt.timedelta(days=7 - d.weekday()) if d.weekday() >= 5 else d


# NSW public holiday windows for the NSW1 grid. Includes ACT demand,
# but does not attempt to adjust for additional ACT-only holidays.
# https://www.nsw.gov.au/about-nsw/public-holidays
NSW = {
    "Christmas / New Year": (lambda y: dt.date(y, 12, 25), -2, 9),
    "Australia Day": (_australia_day, -1, 1),
    "Easter": (easter, -2, 1),
    "Anzac Day": (lambda y: dt.date(y, 4, 25), 0, 0),
    "King's Birthday": (lambda y: _nth_weekday(y, 6, 0, 2), -2, 0),
    "Labour Day": (lambda y: _nth_weekday(y, 10, 0, 1), -2, 0),
}


def gaps(table, years):
    missing = []
    for name, (fn, _, _) in (table or {}).items():
        for year in sorted(years):
            try:
                fn(year)
            except KeyError:
                missing.append(f"{name} {year}")
    return missing


def calendar_note(spec, last):
    table = spec.get("params", {}).get("holidays")
    if table is None:
        return {"daily": "US travel holidays", "weekly": "52 weeks", "level": "No holiday shift"}[spec["kind"]]
    label = "Weekday only"
    if table is ASIA or "Lunar New Year" in table:
        label = "Regional Lunar New Year (Singapore anchor)"
        if "Golden Week" in table:
            label += " and China October Golden Week"
        if spec["country"] == "KOR":
            label += ". Korean Seollal differs in 2027 and 2028. No local override"
    elif table is NSW:
        label = "NSW public holidays (excludes ACT-only holidays)"
    elif table:
        label = ", ".join(table)
    if spec["kind"] == "weekly":
        label += ". Nearest matching week-end"
    missing = gaps(table, {last.year-1, last.year, last.year+1})
    if missing:
        label += ". Missing anchors for " + ", ".join(missing) + ". Affected dates revert to weekday matching"
    return label
