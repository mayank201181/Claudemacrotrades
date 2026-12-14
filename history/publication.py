"""Publication deadlines for History. Never move the acquisition cutoff back.

The age of a quote and the age of an overdue publication are separate. All
differences use the series' business sessions, including the browser forecast.
"""
from datetime import date, timedelta
from functools import lru_cache

from scripts.freshness import is_session, lag, prior_close

DAY = timedelta(days=1)
PRINT_SOURCES = frozenset({
    "DTCC FX ATM estimate", "DTCC public CFTC Part 43",
    "DTCC SDR 5Y median", "DTCC CFTC FX forward prints", "Taipei Exchange (TPEx)",
})
NEXT_SESSION = frozenset({
    "AsianBondsOnline", "Bank Negara Malaysia", "BNM", "Bank of Canada",
    "Bank of England", "ECB", "ECB AAA spot curve", "FRED", "Japan MoF",
    "Norges Bank", "RBA",
})
# Dates of *release*, from https://www.eia.gov/petroleum/supply/weekly/schedule.php
# Check the next year's holiday list before expiry. Default to Wednesday so an
# unknown delay is flagged for review, never granted an extra week.
THURSDAYS = frozenset(date.fromisoformat(d) for d in (
    "2026-01-22", "2026-02-19", "2026-05-28", "2026-09-10", "2026-10-15", "2026-11-12",
    "2027-01-21", "2027-02-18", "2027-06-03", "2027-07-08", "2027-09-09", "2027-10-14",
))


def policy(item):
    """Return cadence and ordinary daily lag. Anything unlisted is due at close."""
    source, key = item.get("source"), item.get("id", "")
    if source in PRINT_SOURCES:
        return "print", 0
    if key.startswith("FWD_") and key.endswith("_B"):
        return "archive", 0
    if source in {"SNB", "Bank of Italy"}:
        return "monthly", 0
    if source == "Sveriges Riksbank" and key in {"FR5Y", "FR10Y", "UK5Y", "UK10Y"}:
        return "daily", 1
    if source == "EIA":
        return "weekly", 0
    if source == "Bank of England via FRED" or (source == "RBA" and key.startswith("CRV_AU_GOV_")):
        return "daily", 2
    # Same-day publications and synchronous Treasury-only spreads stay T+0.
    if key in {"IORB", "T10YIE", "MY3M"}:
        return "daily", 0
    # The cross-market spreads wait for the slower MoF or ECB observation.
    return "daily", int(source in NEXT_SESSION or key in {"DIFF_EUR", "DIFF_JPY"})


@lru_cache(maxsize=512)
def allowance(calendar, session, cadence, normal):
    if cadence == "weekly":
        # The last Tuesday included in an EIA release due by this session.
        wed = session - (session.weekday() - 2) % 7 * DAY
        if wed + DAY in THURSDAYS and session == wed:
            wed -= 7 * DAY
        due = prior_close(wed, calendar, "daily")
    elif cadence == "monthly":
        # SNB rendeiduebd contains daily observations in monthly batches.
        # First Swiss banking day, through the previous Swiss market close.
        first = session.replace(day=1)
        # BDS daily BTP observations are published in a monthly batch
        # around the 15th. Use the first Italian session on/after the 15th.
        release = first.replace(day=15) if calendar == "IT" else first
        while not is_session("IT" if calendar == "IT" else "CHF", release):
            release += DAY
        if session < release:
            first = (first - DAY).replace(day=1)
        due = prior_close(first, calendar, "daily")
    else:
        return normal
    return lag(calendar, due, session)


def annotate(item, expected, forward, *, now=None):
    calendar = item["calendar"]
    session = date.fromisoformat(expected)
    cadence, ordinary = policy(item)
    age = lag(calendar, date.fromisoformat(item["last"]), session) if item["last"] else 0
    normal = allowance(calendar, session, cadence, ordinary)
    future = []
    for _ in forward:
        # Walk the local session calendar. UTC timestamps can land on another day.
        session += DAY
        while not is_session(calendar, session):
            session += DAY
        future.append(allowance(calendar, session, cadence, ordinary))
    # Archives cannot age beyond their scheduled end, but a truncated
    # archive still misses its final fixing. Only verified prints are sparse.
    overdue = 0 if cadence == "print" else max(0, age - normal)
    item.update(expected=expected, next=forward, raw_lag=age, normal_lag=normal,
                cadence=cadence, allowances=future, stale=overdue)
    if now is not None:
        # Outages retain yesterday's shard, never yesterday's release forecast.
        item.pop("release", None)
        if forward:
            from .release_clock import forecast
            release = forecast(item, now)
            if release:
                item.update(release=release, stale=max(0, age - release["lag"]))
    elif item.get("release"):
        # Diagnostics can regrade a previously stored clock at its own cutoff.
        item["stale"] = max(0, age - item["release"]["lag"])
    return item
