"""Business dates used for the swap-print density test and local spot-start limit.

Use the currency settlement or fixing calendar in QuantLib where available.
For markets represented by a local exchange calendar, the exchange is named in
the coverage ledger. CNH uses Hong Kong, separately from the onshore interbank
calendar. HUF uses MNB's published VIBER banking calendar (working Saturdays).
All dates are local to the underlying interest rate, including USD-settled swaps.
"""
from datetime import UTC, date, datetime, time, timedelta
from functools import lru_cache
from zoneinfo import ZoneInfo

import QuantLib as ql

from . import swap_calendar

# Source: QuantLib ql/time/calendars, release pinned in technicals/requirements.txt.
# New Zealand BKBM uses Wellington business days. The US SOFR calendar follows
# US government securities business days, including the SOFR Good Friday rule.
_MARKETS = {
    "AUD": (ql.Australia, ql.Australia.Settlement),
    "BRL": (ql.Brazil, ql.Brazil.Settlement),
    "CAD": (ql.Canada, ql.Canada.Settlement),
    "CHF": (ql.Switzerland,),
    "CLP": (ql.Chile,),
    "CZK": (ql.CzechRepublic,),
    "DKK": (ql.Denmark,),
    "CNH": (ql.HongKong,),
    "CNY": (ql.China, ql.China.IB),
    "EUR": (ql.TARGET,),
    "GBP": (ql.UnitedKingdom, ql.UnitedKingdom.Settlement),
    "HKD": (ql.HongKong,),
    "IDR": (ql.Indonesia,),
    "INR": (ql.India,),
    "ILS": (ql.Israel, ql.Israel.Settlement),
    "JPY": (ql.Japan,),
    "KRW": (ql.SouthKorea, ql.SouthKorea.Settlement),
    "MXN": (ql.Mexico,),
    "MYR": (ql.Malaysia,),
    "NOK": (ql.Norway,),
    "NZD": (ql.NewZealand, ql.NewZealand.Wellington),
    "PHP": (ql.Philippines,),
    "PLN": (ql.Poland, ql.Poland.Settlement),
    "SEK": (ql.Sweden,),
    "SGD": (ql.Singapore,),
    "THB": (ql.Thailand,),
    "TRY": (ql.Turkey,),
    "TWD": (ql.Taiwan,),
    "USD": (ql.UnitedStates, ql.UnitedStates.SOFR),
    "ZAR": (ql.SouthAfrica,),
}
ZONES = {
    "AUD": "Australia/Sydney", "BRL": "America/Sao_Paulo", "CAD": "America/Toronto",
    "CHF": "Europe/Zurich", "CNH": "Asia/Hong_Kong", "CNY": "Asia/Shanghai",
    "EUR": "Europe/Brussels", "GBP": "Europe/London", "HKD": "Asia/Hong_Kong",
    "HUF": "Europe/Budapest", "IDR": "Asia/Jakarta", "INR": "Asia/Kolkata",
    "JPY": "Asia/Tokyo", "KRW": "Asia/Seoul", "MXN": "America/Mexico_City",
    "MYR": "Asia/Kuala_Lumpur", "NOK": "Europe/Oslo", "NZD": "Pacific/Auckland",
    "PHP": "Asia/Manila", "SEK": "Europe/Stockholm", "SGD": "Asia/Singapore",
    "THB": "Asia/Bangkok", "TRY": "Europe/Istanbul", "TWD": "Asia/Taipei",
    "USD": "America/New_York", "ZAR": "Africa/Johannesburg",
    "CLP": "America/Santiago", "COP": "America/Bogota", "CZK": "Europe/Prague",
    "DKK": "Europe/Copenhagen", "ILS": "Asia/Jerusalem", "PLN": "Europe/Warsaw",
}
DAY = timedelta(days=1)
CLOSE = time(17)          # local. The day's rate comes from the trades before it


@lru_cache(maxsize=None)
def _market(currency):
    constructor, *args = _MARKETS[currency]
    return constructor(*args)


def calendar_name(currency):
    if currency == "MYR":
        return "Kuala Lumpur / BNM replacement holidays"
    if currency == "COP":
        return "Colombia national banking weekdays"
    return "MNB VIBER" if currency == "HUF" else _market(currency).name()


@lru_cache(maxsize=512)
def _year_dates(currency, year):
    first, last = date(year, 1, 1), date(year, 12, 31)
    if currency == "HUF":
        import pandas as pd
        return frozenset(swap_calendar.sessions(pd.Timestamp(first), pd.Timestamp(last)).date)
    if currency == "COP":
        # Colombian financial-market business days exclude nationwide public
        # holidays, including those transferred to Monday under Ley Emiliani.
        import holidays
        closed = holidays.country_holidays("CO", years=year)
        return frozenset(day for offset in range((last - first).days + 1)
                         if (day := first + offset * DAY).weekday() < 5 and day not in closed)
    dates = _market(currency).businessDayList(ql.Date.from_date(first), ql.Date.from_date(last))
    sessions = frozenset(d.to_date() for d in dates)
    if currency == "MYR" and year == 2026:
        # BNM Act 369 replacement for the overlapping May 31 / June 1 holidays.
        # https://www.bnm.gov.my/events/calendar-of-events/?year=2026
        return sessions - {date(2026, 6, 2)}
    return sessions


def is_business_day(currency, day):
    return day in _year_dates(currency, day.year)


def business_dates(currency, start, end):
    """Inclusive ordered local sessions, retaining valid working weekends."""
    return tuple(sorted(d for year in range(start.year, end.year + 1)
                        for d in _year_dates(currency, year) if start <= d <= end))


@lru_cache(maxsize=100_000)
def add_business_days(currency, day, n):
    """Advance n sessions; n=0 returns the input unchanged."""
    step = DAY if n >= 0 else -DAY
    for _ in range(abs(n)):
        day += step
        while not is_business_day(currency, day):
            day += step
    return day


def full_local_dates(currency, first_utc_report, last_utc_report):
    """Inclusive range of local dates that whole UTC reports cover, the last one at least until its close."""
    zone = ZoneInfo(ZONES[currency])
    first = datetime.combine(first_utc_report, time.min, UTC).astimezone(zone)
    stop = datetime.combine(last_utc_report + DAY, time.min, UTC).astimezone(zone)
    return (first.date() + (DAY if first.time() != time.min else timedelta()),
            stop.date() - (DAY if stop.time() < CLOSE else timedelta()))
