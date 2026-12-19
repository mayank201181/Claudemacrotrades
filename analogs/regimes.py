"""Past-only volatility states shared by the weekly atlas and monthly C13 replay.

The existing rebased VIX book preserves order. The rebased 10y book preserves
bp differences. Neither absolute levels nor today's regimes are required.
"""
from __future__ import annotations

from base64 import b64encode
from datetime import date
from functools import lru_cache

import exchange_calendars as xc
import holidays
import numpy as np
import pandas as pd
from pandas.tseries.holiday import USFederalHolidayCalendar

from . import packed

AXES = ("VIX", "US10Y")
UNITS = ("%", "bp")


@lru_cache(maxsize=8)
def _sessions(symbol, start, end):
    if symbol == "VIX":
        # Same session calendar as analogs.markets.VO.
        return xc.get_calendar("XNYS", start=start, end=end).sessions
    days = pd.bdate_range(start, end)
    closed = holidays.financial_holidays("XSIF", years=range(start.year, end.year+1))
    # SIFMA's published calendar has a shorter history than Treasury par.
    # Treat unverified weekday gaps as missing, never interpolate a yield.
    earlier = USFederalHolidayCalendar().holidays(start, end)
    earlier = earlier[earlier.year < closed.start_year]
    return days.difference(earlier).difference(pd.to_datetime(list(closed)))


def terciles(series, symbol):
    """States stamped at each completed observation. Zero means unavailable."""
    if symbol == "US10Y":
        # As in C15, use 21 daily yield changes, never a % change in yield.
        # Reindexing before diff makes a missed session break the full RV window.
        changes = series.diff().round(6)
        series = changes.rolling(21).std(ddof=1).round(8)
    # Thresholds exclude the observation being classified. Ties are middle.
    window = pd.api.indexers.VariableOffsetWindowIndexer(index=series.index,
                                                        offset=pd.DateOffset(years=3))
    prior = series.rolling(window, closed="left", min_periods=660)
    low, high = prior.quantile(1/3), prior.quantile(2/3)
    full = series.notna() & low.notna() & high.notna()
    if full.any():
        full &= series.index >= series.first_valid_index() + pd.DateOffset(years=3)
    return pd.Series(np.select([~full, series < low, series > high], [0, 1, 3], 2),
                     index=series.index, dtype="uint8")


def calendar(books, as_of):
    """One byte per possible case date. Each nibble is zero or 4*(state-1)+age.

    Keep the actual source date recoverable. Only use the preceding scheduled
    session, at most four days old, even on an earlier-closing Asian market.
    """
    from .publish import dates

    end = pd.Timestamp(as_of)
    codes, stamps = [], {}
    for symbol, unit in zip(AXES, UNITS):
        book = books.get(symbol)
        if book is None:
            continue
        if book.get("legs") != [symbol] or book.get("units") != [unit]:
            raise ValueError("Wrong volatility source or units")
        index = pd.DatetimeIndex(dates(book["dates"])).as_unit("ns")
        values = packed.decode(book["history"], symbol, unit, len(index))
        # Before Treasury par the book uses an H.15 archive with a different
        # publication clock. No as-of regime from that part of the tape.
        s = pd.Series(values, index=index).loc["1990-01-01":end]
        if len(s) < 661 or not np.isfinite(s).all() or (symbol == "VIX" and (s <= 0).any()):
            continue
        sessions = _sessions(symbol, s.index[0], end)
        state = terciles(s.reindex(sessions), symbol)
        # No forward filling of a missing expected session or an invalid state.
        if not state.any():
            continue
        stamps[symbol] = str(state[state != 0].index[-1].date())
        codes.append((symbol, state))
    if not codes:
        return None
    days = pd.date_range(min(s.index[0] for _, s in codes), end)
    data = np.zeros(len(days), dtype=np.uint8)
    for symbol, state in codes:
        i = state.index.searchsorted(days, side="left") - 1
        age = (days - state.index[i]).days.to_numpy()
        bucket = state.to_numpy()[i].astype(int)
        labels = np.where((i >= 0) & (age <= 4) & (bucket > 0), (bucket-1)*4+age, 0)
        data |= labels.astype(np.uint8) << (4 * AXES.index(symbol))
    return dict(first=str(days[0].date()), through=as_of, observed=stamps,
                codes=b64encode(data.tobytes()).decode("ascii"))


def by_date(calendar):
    """Day → (VIX, 10y RV) bucket. Unknown inputs never imply calm."""
    from base64 import b64decode
    from datetime import timedelta
    start = date.fromisoformat(calendar["first"])
    codes = b64decode(calendar["codes"], validate=True)
    return {(start+timedelta(days=i)).isoformat(): ((v % 16 + 3)//4, (v//16 + 3)//4)
            for i, v in enumerate(codes)}


def summarize(tags, moves, *, digits=3):
    """Pair each independent tercile count with its median signed endpoint."""
    out = []
    for axis in range(2):
        for level in (1, 2, 3):
            sample = [v for tag, v in zip(tags, moves, strict=True) if tag[axis] == level]
            out.extend([len(sample), round(float(np.median(sample)), digits) if sample else None])
    return out


def basket_line(book, states):
    """One fixed comparison for the desk, identical to Basket → SPX → 120 → vol → +60."""
    from .publish import dates
    refs = book["groups"].get("120", {}).get("vol", {}).get("60", {}).get("refs", [])
    if not refs:
        return None
    lookup, days = by_date(states), dates(book["dates"])
    tags, moves = [], []
    for pos, _, tail in refs:
        if tail < 60:
            continue
        strip = book["traces"][str(pos)]["legs"][0]
        tags.append(lookup.get(str(days[pos]), (0, 0)))
        moves.append(strip["moves"]["60"] / (strip["sigma"] * np.sqrt(60)))
    if not moves:
        return None
    return dict(day=str(days[-1]), n=len(moves), median=round(float(np.median(moves)), 9),
                split=summarize(tags, moves, digits=9))
