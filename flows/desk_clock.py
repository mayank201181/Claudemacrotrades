"""Yahoo DX-Y.NYB on the desk clock. No FX proxy or futures roll."""
import exchange_calendars as xc
import pandas as pd

from drivers_live.build import completed_day, YAHOO
from scripts.freshness import symbol_calendar, is_session
from technicals.data import WEEK_CALENDARS

# Product-specific ICE notices. The generic ICE exchange calendar marks
# these Good Fridays as closed, though USDX had shortened sessions.
# https://www.ice.com/publicdocs/futures_us/exchange_notices/ICE_Futures_US_2021_GoodFriday_Holiday_20210217.pdf
# https://www.ice.com/publicdocs/futures_us/exchange_notices/ICE_Futures_US_2023_GoodFriday_Holiday_20230213.pdf
# https://www.ice.com/publicdocs/futures_us/exchange_notices/ICE_Futures_US_2026_GoodFridayHoliday_20260202.pdf
USDX_SHORT = pd.to_datetime(['2021-04-02', '2023-04-07', '2026-04-03'])


def completed_dxy(daily, now, meta=None):
    """Daily timestamp index must already be labelled in exchange-local dates."""
    if YAHOO['DXY'][1] != 'DX-Y.NYB' or (meta and meta.get('symbol') != YAHOO['DXY'][1]):
        raise ValueError('Expected Yahoo DX-Y.NYB')
    idx = daily.index
    if not isinstance(idx, pd.DatetimeIndex) or idx.tz or not idx.equals(idx.normalize()):
        raise ValueError('Expected exchange-local calendar dates')
    end = completed_day('DXY', now, meta)
    cal = symbol_calendar('DXY', 'drivers')
    result = daily[~daily.index.duplicated(keep='last')].sort_index()
    result = result[[d.date() <= end and is_session(cal, d.date()) for d in result.index]]
    if result.empty or not result.between(0, float('inf'), inclusive='neither').all():
        raise ValueError('Invalid cash index')
    return result


def ice_endpoints(lower, upper):
    """Friday labels and required local close dates, even in shortened weeks."""
    name = WEEK_CALENDARS['DXY']
    if name != 'ICE':
        raise ValueError('DXY week calendar changed')
    # Unlike a generic business-day fallback, a missing calendar should fail.
    start = pd.Timestamp(lower.year, 1, 1) - pd.Timedelta(days=7)
    end = pd.Timestamp(upper.year, 12, 31)
    ice = xc.get_calendar(name, start=start, end=end).sessions.union(USDX_SHORT)
    ice = ice[(ice >= lower) & (ice <= upper)]
    return pd.Series(ice, index=ice).resample('W-FRI').last()


def ice_weekly_close(daily):
    """No carry from Thursday when the required ICE Friday is missing."""
    if daily.empty:
        return pd.Series(dtype=float)
    lower = daily.index.min()
    upper = daily.index.max() + pd.Timedelta(days=4 - daily.index.max().weekday())
    required = ice_endpoints(lower, upper)
    return daily.reindex(required.values).set_axis(required.index)
