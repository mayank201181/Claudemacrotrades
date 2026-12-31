"""The day Yahoo's front-month future changes contract, from each exchange's own expiry rule.

Yahoo removes an expired contract, so history.sources._switch can only confirm the latest roll of a front month. The rest
come from the rule for the last trading day: the front's close is on the next contract from the session after it.

Checked on 27 December 2026, on Yahoo's daily fronts since 2000 and never by looking for a price jump:
- EIA's first and second contracts to April 2024: crude followed the expired contract on its last day and the next one
  the day after at 266 of 275 expiries, natural gas at 250 of 271. The median front move that day was 3.3% for gas, against 2.2% on one contract.
- The other roots, by volume: Yahoo's volume jumps to the next contract on the last trading day itself, one row before the
  price, at the median expiry of every root below. Dutch gas is on the next contract from the first session of the delivery month.
Cocoa could not be checked, so it has no rule here.
"""
from __future__ import annotations

from datetime import date, timedelta
from functools import lru_cache

import numpy as np

from scripts.freshness import is_session

ALL = "FGHJKMNQUVXZ"
# root: (delivery months in the front, how the last trading day is counted, how many business days)
#   before  n business days before the first day of the delivery month
#   end     the n-th last business day of the delivery month
#   mid     the business day before the 15th of the delivery month
RULES = dict(
    CL=(ALL, "crude", 0), BZ=(ALL, "brent", 0), NG=(ALL, "before", 3), HO=(ALL, "before", 1), RB=(ALL, "before", 1),
    # Quarterly Treasury futures and KC wheat. Use the exchange expiry
    # calendar, without inspecting the magnitudes of intraday changes.
    ZT=("HMUZ", "end", 1), ZF=("HMUZ", "end", 1), ZB=("HMUZ", "end", 8), ZN=("HMUZ", "end", 8),
    KE=("HKNUZ", "mid", 0),
    TTF=(ALL, "month", 0), SB=("HKNV", "before", 1), GC=(ALL, "end", 3), SI=(ALL, "end", 3), HG=(ALL, "end", 3),
    PL=(ALL, "end", 3), PA=(ALL, "end", 3), ZW=("HKNUZ", "mid", 0), ZC=("HKNUZ", "mid", 0), ZO=("HKNUZ", "mid", 0),
    ZS=("FHKNQUX", "mid", 0), ZM=("FHKNQUVZ", "mid", 0), ZL=("FHKNQUVZ", "mid", 0), ZR=("FHKNUX", "mid", 0),
    KC=("HKNUZ", "end", 9), CT=("HKNVZ", "end", 17), OJ=("FHKNUX", "end", 15))


def _open(day, calendar="XNYS"):
    return day.weekday() < 5 and is_session(calendar, day)


def _back(day, n, calendar="XNYS"):
    """The n-th business day before day."""
    while n:
        day -= timedelta(days=1)
        n -= _open(day, calendar)
    return day


@lru_cache(maxsize=8192)
def last_trade(root, year, month):
    """Last trading day of the delivery, by today's rule and, for Brent, the one in force before March 2016."""
    _, rule, n = RULES[root]
    first = date(year, month, 1)
    before = (first - timedelta(days=1)).replace(day=1)
    if rule == "month":
        return first - timedelta(days=1)
    if rule == "before":
        return _back(first, n)
    if rule == "end":
        return _back(date(year + month // 12, month % 12 + 1, 1), n)
    if rule == "mid":
        return _back(date(year, month, 15), 1)
    if rule == "crude":     # three business days before the 25th, or before the last business day ahead of it
        day = before.replace(day=25)
        return _back(day if _open(day) else _back(day, 1), 3)
    if (year, month) >= (2016, 3):
        return _back(before, 1, "XLON")
    return _back(first - timedelta(days=14), 1, "XLON")


def switches(root, days):
    """Sessions of days (ordered, unique) whose close is the first on a new contract."""
    if root not in RULES or len(days) < 2:
        return set()
    days = np.asarray(days, dtype="datetime64[D]")
    first, last = days[0].astype(object), days[-1].astype(object)
    out = set()
    for year in range(first.year, last.year + 2):
        for month in (ALL.index(m) + 1 for m in RULES[root][0]):
            if not first.year - 1 < year or (year, month) > (last.year + (last.month + 2) // 12, (last.month + 2) % 12 + 1):
                continue
            i = int(days.searchsorted(np.datetime64(last_trade(root, year, month)), side="right"))
            if 0 < i < len(days):
                out.add(str(days[i]))
    return out
