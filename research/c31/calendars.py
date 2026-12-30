"""Information cutoffs, independent of outcomes. Date means end of day in New York."""
from __future__ import annotations

import calendar
import datetime as dt
from functools import lru_cache

import holidays
import pandas as pd

from .verify_inputs import HERE

DAY = dt.timedelta(days=1)
# Pre-specified seasonal screens only. Payment months, not company ex-dates.
DIV = dict(KR=(4,), TW=(7, 8), JP=(6, 12), HK=(6, 7), VN=(6, 7),
           IN=(7, 8), PH=(4, 5))
VENUES = dict(KR="XKRX", JP="XJPX", TW="XTAI", IN="XNSE", VN="XSTC", PH="XPHS", HK="XHKG")


@lru_cache(maxsize=None)
def nontrading(venue, year):
    return frozenset(holidays.financial_holidays(venue, years=year))


def exchange_open(day, venue):
    return day.weekday() < 5 and day not in nontrading(venue, day.year)


@lru_cache(maxsize=None)
def jp_estimate(week):
    """Fourth Tokyo business day. Leave short publication weeks for the next batch."""
    if week.weekday() != 5:
        raise ValueError("Expected the MOF week ending Saturday")
    opens = [week + i*DAY for i in range(2, 7) if exchange_open(week + i*DAY, "XJPX")]
    if len(opens) < 4:
        return jp_estimate(week + 7*DAY)
    return opens[3]


def published(src, day, report=None):
    """First calendar day by whose end we allow a screen to use the observation."""
    if src == "mof":
        return jp_estimate(day)
    if src == "nsdl":
        if report is None or report <= day:
            raise ValueError("NSDL report must follow trading day")
        return report
    if src == "ph":
        return day + DAY * ((4 - day.weekday()) % 7)
    if src == "ksd":
        # The November residual needs the entire month's settlements.
        return max(day + DAY, dt.date(2026, 12, 1)) if day == dt.date(2026, 11, 26) else day + DAY
    return day


def _adjacent(day, venue, other_closed):
    # Weekend alone does not flag either session. Explicit exceptional closures count.
    for step in [-DAY, DAY]:
        d = day + step
        while d.weekday() >= 5:
            d += step
        if not exchange_open(d, venue) or (step < dt.timedelta(0) and d.isoformat() in other_closed):
            return True
    return False


@lru_cache(maxsize=1)
def implementations():
    a = pd.read_csv(HERE / "msci_dates.csv")
    dates = [dt.date.fromisoformat(s) for s in a["effective_close"]]
    return {(d.year, d.month): d for d in dates}


def flags(market, dates, freq="daily", closures=()):
    """Event date screen. A weekly observation represents its five working dates."""
    scheduled = implementations()
    venue = VENUES[market]
    other_closed = set(closures)
    out = []
    for ts in dates:
        end = ts.date()
        if freq == "monthly":
            start = end.replace(day=1)
        elif freq == "weekly":
            start = end - 5*DAY
        else:
            start = end
        days = [start + i*DAY for i in range((end-start).days+1) if (start+i*DAY).weekday() < 5]
        seasonal = end.month in DIV[market]
        msci = proxy = closure = False
        for d in days:
            verified = scheduled.get((d.year, d.month))
            if verified:
                # Map an offshore rebalance to the last local open on or before it.
                while not exchange_open(verified, venue) or verified.isoformat() in other_closed:
                    verified -= DAY
                msci |= d == verified
            elif d.month in (2, 5, 8, 11):
                eom = calendar.monthrange(d.year, d.month)[1]
                proxy |= d.day > eom-7
            closure |= (not exchange_open(d, venue) or _adjacent(d, venue, other_closed))
            if market == "HK":
                closure |= (not exchange_open(d, "XSHG") or _adjacent(d, "XSHG", ()))
        out.append((seasonal, msci or proxy, closure, proxy))
    return pd.DataFrame(out, index=dates, columns=["dividend", "msci", "holiday", "msci_proxy"])


def previous_cut(when, days):
    """No price on the signal date enters the forward return."""
    return pd.DatetimeIndex(days).searchsorted(when, side="right")
