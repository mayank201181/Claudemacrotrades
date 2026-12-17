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
def _schedule(venue, year, asset=None):
    start, end = f"{year-2}-12-01", f"{year}-12-31"
    if venue == "FX":
        from scripts.freshness import is_session
        days = pd.DatetimeIndex([t for t in pd.bdate_range(start, end) if is_session("FX", t.date())])
    else:
        closes = xc.get_calendar(venue, start=start, end=end).schedule["close"]
        # The last Yahoo hour can START at the close of continuous trading.
        # See the exchange notices and independent checks in research/c07/g1.
        if asset == "ASX200":
            # XASX marks 16:00 or 14:10. Include the auction and, from SR15,
            # the post-close period trading at the auction price.
            end = closes.dt.floor("h") + pd.Timedelta(minutes=11)
            return end + (end.index >= "2025-06-23") * pd.Timedelta(minutes=10, seconds=30)
        if asset == "VIX":
            # C1 RTH ends at 16:15 or 13:15 ET. Normal spot dissemination
            # includes the final 16:15:15 tick.
            regular = closes.dt.tz_convert(NY).dt.hour.eq(16)
            return closes + pd.Timedelta(minutes=15) + regular * pd.Timedelta(seconds=15)
        if venue != "ICE":
            return closes
        days = closes.index
    # DXY uses the desk's NY 17:00 cut on ICE trading days.
    return pd.Series((days + 17 * HOUR).tz_localize(NY).tz_convert("UTC"), index=days)


def compare(asset, symbol, hours, bars, fixed, now=None):
    """Use only input hours through the last completed grid end, never a live quote.

    Session dates belong to the venue, not the NY grid or UTC date. For cash
    markets the last candle can be short (e.g. a half hour to the bell).
    """
    first = bars.index[-1513] if len(bars) > 1512 else None
    result = {"fixed": fixed, "fixed_start_utc": first.isoformat() if first is not None else None}
    if first is not None:
        result["fixed_days"] = (bars.index[-1].tz_convert(NY).date() - first.tz_convert(NY).date()).days
    venue = "FX" if symbol.endswith("=X") else "CMES" if symbol.endswith("=F") else WEEK_CALENDARS.get(asset)
    if hours.empty or hours.index.has_duplicates or not hours.index.is_monotonic_increasing:
        return dict(result, blocked=True, missing="missing, repeated or unordered hours")
    if not venue:
        return dict(result, missing="calendar unavailable")
    zone = CLOCKS.get(asset, (NY,))[0]
    local = hours.index[-1].tz_convert(zone).tz_localize(None)
    if venue in ("FX", "CMES", "ICE"):
        local += 7 * HOUR  # 17:00 start belongs to the next session
    end = local.normalize()
    target = end - pd.DateOffset(years=1)
    limit = TOLERANCE.get(venue, 5)
    result.update(venue=venue, end=str(end.date()), anniversary=str(target.date()), tolerance=limit)
    try:
        wall = (bars.index[-1] if now is None else now).tz_convert(NY).tz_localize(None)
        grid = (wall - HOUR).floor("4h") + HOUR
        session = (grid + 6 * HOUR).normalize()  # 17:00 grid end still belongs to this day
        schedule = _schedule(venue, max(end.year, session.year), asset if asset in {"ASX200", "VIX"} else None)
    except (KeyError, ValueError, xc.errors.InvalidCalendarName):
        return dict(result, missing="calendar unavailable")
    # A fresh quote cannot fill a missing terminal candle or an entire grid
    # block. Roll only across scheduled FX closures, including the weekend.
    due_grid = grid.tz_localize(NY, ambiguous=False)
    if venue == "FX":
        if session not in schedule.index:
            due_grid = schedule.loc[:session].iloc[-1]
        if bars.index[-1] != due_grid or hours.index[-1] + HOUR != due_grid:
            return dict(result, blocked=True, missing="end closing hour absent")
    elif ((schedule > bars.index[-1]) & (schedule <= due_grid)).any():
        return dict(result, blocked=True, missing="end session absent")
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
    if asset in {"ASX200", "VIX"}:
        seen &= hours.index[ix] >= bells.floor("h")
    result.update(expected_start=str(start.date()), observed=int(seen.sum()), scheduled=len(bells))
    if schedule.loc[end] <= bars.index[-1] and len(seen) and not seen[-1]:
        return dict(result, blocked=True, missing="end closing hour absent")
    if not len(seen) or not seen[0]:
        return dict(result, missing="no closing hour")
    change = bars.close.iat[-1] - hours.close.iat[ix[0]]
    if not np.isfinite(change):
        return dict(result, missing="invalid change")
    direction = "bull" if change > 0 else "bear" if change < 0 else "neutral"
    return dict(result, start=str(start.date()), start_utc=bell.isoformat(), days=(end - start).days,
                direction=direction, disagrees=direction != fixed if fixed is not None else None)
