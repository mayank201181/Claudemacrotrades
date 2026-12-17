"""Calendar-year direction through the same completed 4H bar as the fixed vote."""

from functools import lru_cache

import exchange_calendars as xc
import numpy as np
import pandas as pd

from .data import CLOCKS, WEEK_CALENDARS

NY = "America/New_York"
HOUR = pd.Timedelta(hours=1)
# Maximum calendar-day roll over *scheduled* closures. A missing print never
# permits an extra roll. Allow for the longer local exchange holiday periods.
TOLERANCE = {"FX": 3, "CMES": 4, "ICE": 4, "XTKS": 7, "XKRX": 7, "XSHG": 10,
             "XHKG": 7, "XTAI": 10, "XSES": 7, "XBKK": 7}


@lru_cache(maxsize=96)
def _schedule(venue, year):
    start, end = f"{year-2}-12-01", f"{year}-12-31"
    if venue == "FX":
        from scripts.freshness import is_session
        days = pd.DatetimeIndex([t for t in pd.bdate_range(start, end) if is_session("FX", t.date())])
    else:
        closes = xc.get_calendar(venue, start=start, end=end).schedule["close"]
        if venue != "ICE":
            return closes
        days = closes.index
    # DXY uses the desk's NY 17:00 cut on ICE trading days.
    return pd.Series((days + 17 * HOUR).tz_localize(NY).tz_convert("UTC"), index=days)


def compare(asset, symbol, hours, bars, fixed):
    """Use only input hours through the last completed grid end, never a live quote.

    Session dates belong to the venue, not the NY grid or UTC date. For cash
    markets the last candle can be short (e.g. a half hour to the bell).
    """
    first = bars.index[-1513] if len(bars) > 1512 else None
    result = {"fixed": fixed, "fixed_start_utc": first.isoformat() if first is not None else None}
    if first is not None:
        result["fixed_days"] = (bars.index[-1].tz_convert(NY).date() - first.tz_convert(NY).date()).days
    venue = "FX" if symbol.endswith("=X") else "CMES" if symbol.endswith("=F") else WEEK_CALENDARS.get(asset)
    if not venue or hours.empty or hours.index.has_duplicates or not hours.index.is_monotonic_increasing:
        return dict(result, missing="calendar or ordered hours unavailable")
    zone = CLOCKS.get(asset, (NY,))[0]
    local = hours.index[-1].tz_convert(zone).tz_localize(None)
    if venue in ("FX", "CMES", "ICE"):
        local += 7 * HOUR  # 17:00 start belongs to the next session
    end = local.normalize()
    target = end - pd.DateOffset(years=1)
    limit = TOLERANCE.get(venue, 5)
    result.update(venue=venue, end=str(end.date()), anniversary=str(target.date()), tolerance=limit)
    try:
        schedule = _schedule(venue, end.year)
    except (KeyError, ValueError, xc.errors.InvalidCalendarName):
        return dict(result, missing="calendar unavailable")
    if end not in schedule.index:
        return dict(result, missing="end session unverified")
    eligible = schedule.loc[target - pd.Timedelta(days=limit):target]
    if eligible.empty:
        return dict(result, missing="no session in tolerance")
    start = eligible.index[-1]
    bell = eligible.iloc[-1]
    due = schedule.loc[start:end]
    bells = pd.DatetimeIndex(due[due <= bars.index[-1]])
    # A print must straddle the scheduled close. One missing last hour
    # invalidates that date, even if an earlier print exists on the day.
    ix = hours.index.searchsorted(bells, side="left") - 1
    seen = (ix >= 0) & (hours.index[ix] + HOUR >= bells) & np.isfinite(hours.close.to_numpy()[ix])
    result.update(expected_start=str(start.date()), observed=int(seen.sum()), scheduled=len(bells))
    if not len(seen) or not seen[0]:
        return dict(result, missing="no closing hour")
    if schedule.loc[end] <= bars.index[-1] and not seen[-1]:
        return dict(result, missing="end closing hour absent")
    change = bars.close.iat[-1] - hours.close.iat[ix[0]]
    if not np.isfinite(change):
        return dict(result, missing="invalid change")
    direction = "bull" if change > 0 else "bear" if change < 0 else "neutral"
    return dict(result, start=str(start.date()), start_utc=bell.isoformat(), days=(end - start).days,
                direction=direction, disagrees=direction != fixed if fixed is not None else None)
