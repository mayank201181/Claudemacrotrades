"""Local session cutoffs and event-calendar proxies. No inference from the next quote."""
from functools import lru_cache

import exchange_calendars as xc
import holidays
import numpy as np
import pandas as pd

from config import CASH, VENUES, ENERGY, FUTURES, FX, NY, RATES


@lru_cache(None)
def schedule(name):
    """Published calendars when available, rule-based fallbacks otherwise."""
    if name != "NY17":
        try:
            return xc.get_calendar(name, start="1999-12-01", end="2026-12-31").schedule.close
        except (ValueError, KeyError, NotImplementedError):
            pass
    ix = pd.bdate_range("1999-12-01", "2026-12-31")
    if name == "NY17":
        bad = ((ix.month == 1) & (ix.day == 1)) | ((ix.month == 12) & (ix.day == 25))
        ix = ix[~bad]
    elif name in holidays.list_supported_financial():
        closed = holidays.financial_holidays(name, years=range(1999, 2027))
        ix = ix[~ix.isin(pd.to_datetime(list(closed)))]
    return pd.Series(pd.NaT, index=ix, dtype="datetime64[ns, UTC]")


def cash_time(market, idx):
    _, venue, zone, hhmm = CASH[market]
    h, minute = map(int, hhmm.split(":"))
    local = idx + pd.Timedelta(hours=h, minutes=minute)
    if market in {"N225", "TOPIX"}:
        local -= pd.to_timedelta(30 * (idx < "2024-11-05"), unit="min")
    if market in {"KOSPI", "KOSDAQ"}:
        local -= pd.to_timedelta(30 * (idx < "2016-08-01"), unit="min")
    fallback = pd.Series(local.tz_localize(zone).tz_convert("UTC"), index=idx)
    known = schedule(venue).reindex(idx)
    if market == "VIX":
        known += pd.Timedelta(minutes=15)
    # Use explicit historical cut changes if the calendar library applies today's
    # regular time retrospectively. Keep known early closes.
    if market in {"N225", "TOPIX", "KOSPI", "KOSDAQ"}:
        known = known.mask((known - fallback) == pd.Timedelta(minutes=30))
    return known.fillna(fallback)


@lru_cache(None)
def calendar_table(name):
    close = schedule(name)
    idx = close.index
    month = idx.to_period("M")
    eom = np.r_[month[:-1] != month[1:], True]
    second_last = np.roll(eom, -1)
    second_last[-1] = False
    d = pd.DataFrame({"month_end": eom, "quarter_end": eom & idx.month.isin([3, 6, 9, 12]),
                      "penultimate": second_last}, index=idx)
    # Fixed calendar effects, no volume-dependent cutoff.
    yearend = (idx.month == 12) & (idx.day >= 24)
    thanksgiving = (idx.month == 11) & (idx.weekday == 3) & (idx.day >= 22) & (idx.day <= 28)
    thurs = idx[thanksgiving]
    around = idx.isin(thurs.union(thurs + pd.Timedelta(days=1)))
    local = {"XHKG": "Asia/Hong_Kong", "XNYS": NY}
    zone = local.get(name, next((x[2] for x in CASH.values() if x[1] == name), "UTC"))
    time = close.dt.tz_convert(zone)
    minutes = time.dt.hour * 60 + time.dt.minute
    early = minutes < (minutes.groupby(idx.year).transform("median") - 59)
    d["thin"] = yearend | around | early | ((idx.month == 1) & (idx.day <= 2))
    return d


def date_features(market, idx):
    name = VENUES.get(market, "NY17")
    cal = calendar_table(name)
    result = cal.reindex(idx)[["month_end", "quarter_end", "thin"]].astype(float)
    if market in FUTURES:
        from curves import expiries
        result["expiry"] = idx.isin(expiries(market, pd.bdate_range("1999-12-01", "2026-12-31")))
    elif market in {"HSI", "HSCEI"}:
        result["expiry"] = cal.penultimate.reindex(idx).astype(float)
    else:
        # Month pattern only. Do not claim verified rolls or local expiries on
        # exceptional holidays. This is a calendar condition, not an instrument list.
        dow, lo = 4, 15
        if market in {"N225", "TOPIX"}:
            dow, lo = 4, 8
        elif market in {"KOSPI", "KOSDAQ"}:
            dow, lo = 3, 8
        elif market in FX or market in RATES or market in {"TAIEX", "VIX"}:
            dow = 2
        elif market == "ASX200":
            dow = 3
        flag = (idx.weekday == dow) & (idx.day >= lo) & (idx.day < lo + 7)
        if market in FX or market in RATES or market == "ASX200":
            flag &= idx.month.isin([3, 6, 9, 12])
        if market == "NIFTY":
            flag = (idx.weekday == np.where(idx < "2025-09-01", 3, 1)) & (idx.days_in_month - idx.day < 7)
        result["expiry"] = flag
    return result.astype(float)


def reference_end(market):
    """Last expected cash/NY17 session, used only to identify possible staleness."""
    from config import ASOF
    return schedule(VENUES.get(market, "NY17")).loc[:ASOF].index[-1]
