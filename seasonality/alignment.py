"""Paired month-end controls for the seasonality drawer. Dates and moves only."""
from __future__ import annotations

from bisect import bisect_right
from calendar import monthrange
from datetime import date
from functools import lru_cache
import json
from pathlib import Path
from statistics import median

from history.publication import policy
from scripts.freshness import ISO, is_session
from . import core, sessions_2027


# QuantLib 1.44 ql/time/calendars, including years omitted inside a table.
# Missing lunar and special holidays otherwise silently become working days.
# See research/c07/g2/verify_calendars.py for the public-source check.
TABLES = {
    'CNY': (2004,2026), 'HKD': (2004,2026), 'CNH': (2004,2026),
    'IDR': (2005,2026), 'INR': (2005,2026), 'KRW': (2004,2050),
    'MYR': (2015,2027), 'PHP': (2020,2027), 'SGD': (2004,2027),
    'THB': (2005,2025), 'TWD': (2002,2026),
}
_BOT = {int(year): frozenset(days.split()) for year, days in
        json.loads(Path(__file__).with_name('bot_holidays.json').read_text()).items()}


@lru_cache(maxsize=2048)
def supported(market, year):
    import holidays
    if year == 2027 and market in sessions_2027.CLOSED:
        return True
    if market == 'THB' and year in _BOT:
        return True
    if market in TABLES:
        start, end = TABLES[market]
        if (market in ('INR', 'SGD') and 2015 <= year <= 2018) or (market == 'SGD' and year == 2011):
            return False
        return start <= year <= end
    if market == 'HUF':
        from technicals.swap_calendar import _exceptions
        return year in _exceptions()[0]
    if market in ('FR', 'DE', 'IT', 'ES', 'COP'):
        book = holidays.country_holidays('CO' if market == 'COP' else market)
    elif market == 'FX' or market in ISO - {'USD'}:
        return True
    else:
        book = holidays.financial_holidays('XSIF' if market == 'USD' else market)
    return (book.start_year or 1) <= year <= (book.end_year or 9999)


@lru_cache(maxsize=4096)
def _month(calendar, year, month):
    parts = calendar.split('+')
    if not all(supported(k, year) for k in parts):
        return ()
    def open_day(market, day):
        if year == 2027 and market in sessions_2027.CLOSED:
            return sessions_2027.is_open(market, day)
        # Bank of Thailand annual circulars and special Bangkok closings.
        if market == 'THB' and year in _BOT:
            return day.weekday() < 5 and day.strftime('%m%d') not in _BOT[year]
        return is_session(market, day)
    dates = (date(year, month, i) for i in range(1, monthrange(year, month)[1] + 1))
    return tuple(day for day in dates if all(open_day(k, day) for k in parts))


def load_india_2027():
    """Run once per live build. A failed or prior-year reply leaves the exchange's circular in force."""
    import requests
    try:
        response = requests.get(sessions_2027.NSE_URL, timeout=10, allow_redirects=False)
        if response.status_code != 200:
            raise ValueError("NSE calendar not returned in full")
        sessions_2027.CLOSED["INR"] = sessions_2027.india_closures(response.json())
    except (requests.RequestException, KeyError, ValueError, TypeError):
        sessions_2027.CLOSED["INR"] = sessions_2027.CLOSED["XNSE"]
    supported.cache_clear()
    _month.cache_clear()


def _offset(calendar, target):
    """Sessions remaining after the last scheduled close on or before target."""
    days = _month(calendar, target.year, target.month)
    n = bisect_right(days, target)
    # A closure at the start of a month could put the roll in the previous
    # month. There is then no in-month anchor for this comparison.
    return (days[n-1], len(days)-n) if n else (None, None)


def year_rolls(s, entries):
    """Bits by lookback slot. Only the first six January targets can roll across a year."""
    rolled = {}
    for k, entry in enumerate(entries):
        if entry.month != 1 or entry.day > 6:
            continue
        mask = 0
        for i in range(core.YEARS):
            target = core.shift_year(entry, i+1)
            index = s.at_or_before(target)
            if index is not None and s.d[index].astype(object).year < target.year:
                mask |= 1 << i
        rolled[str(k)] = mask
    return rolled


def month_end(s: core.Series, entries, asof: date, years=core.YEARS):
    """Compare the scanner's calendar entries with a fixed local session offset.

    A year contributes only with identical horizon coverage on both sides.
    Never search backward for a missing close or forward through a data gap.
    """
    calendar = s.meta.get("calendar")
    if not calendar or not isinstance(calendar, str):
        return {"unavailable": "Unknown session calendar"}
    if (s.meta.get("cadence") or policy(s.meta)[0]) != "daily":
        return {"unavailable": "No continuous daily schedule", "calendar": calendar}

    day_index = {day: i for i,day in enumerate(s.d.astype(object)) if day <= asof}

    @lru_cache(maxsize=None)
    def leg(start):
        if start not in day_index:
            return None
        i = day_index[start]
        ends = [None] * len(core.HORIZONS)
        expected = start
        for n in range(1, max(core.HORIZONS)+1):
            if expected >= asof:
                break
            sessions = _month(calendar, expected.year, expected.month)
            j = bisect_right(sessions, expected)
            if j == len(sessions):
                sessions = _month(calendar, expected.year + (expected.month == 12), expected.month % 12 + 1)
                j = 0
            if not sessions or day_index.get(sessions[j]) != i+n:
                break
            expected = sessions[j]
            if n in core.HORIZONS and (expected-start).days <= 2*n+12:
                move = s.q(s.move(i,i+n))
                if move is not None:
                    ends[core.HORIZONS.index(n)] = [expected.isoformat(), move]
        return dict(start=start.isoformat(), ends=ends)

    def pair(target, left):
        standard, offset = _offset(calendar, target)
        days = _month(calendar, target.year, target.month)
        if not days:
            return dict(target=target.isoformat(), unsupported=True, original=None, aligned=None, left=None)
        matched = days[-1-left] if len(days)>left else None
        original = leg(standard) if standard and (target-standard).days <= 6 else None
        return dict(target=target.isoformat(), left=offset, original=original, aligned=leg(matched))

    rows = []
    try:
        for entry in entries:
            if not _month(calendar, entry.year, entry.month):
                rows.append(dict(entry=entry.isoformat(), unsupported=True, years=[]))
                continue
            reference, left = _offset(calendar, entry)
            if reference is None:
                rows.append(None)
                continue
            rows.append(dict(entry=entry.isoformat(), reference=reference.isoformat(), left=left,
                             years=[pair(core.shift_year(entry,j), left) for j in range(1,years+1)]))
    except (KeyError, ValueError, NotImplementedError):
        return {"unavailable": "Unsupported session calendar", "calendar": calendar}
    return dict(calendar=calendar, entries=rows)


def digest5(control):
    """Five years, five sessions. The pack reads only the first two entries."""
    out = []
    h = core.HORIZONS.index(5)
    for row in control.get("entries", [])[:2]:
        pairs = []
        for y in row["years"][:5] if row else []:
            a, b = y["original"], y["aligned"]
            if a and b and a["ends"][h] and b["ends"][h]:
                pairs.append((a["ends"][h][1], b["ends"][h][1]))
        out.append(dict(entry=row["entry"], left=row["left"], n=len(pairs),
                        medians=[median(x) for x in zip(*pairs)]) if pairs else None)
    return out
