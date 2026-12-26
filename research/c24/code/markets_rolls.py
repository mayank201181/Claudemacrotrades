"""Calendar only. No observations, volume, volatility, events or signals."""
from functools import lru_cache

import exchange_calendars as xc
import numpy as np
import pandas as pd

FUTURES = ('BRENT', 'WTI', 'NATGAS', 'TTF', 'GOLD', 'SILVER', 'COPPER')


@lru_cache
def _calendar(venue):
    rules = xc.get_calendar(venue).regular_holidays
    closed = rules.holidays('1999-01-01', '2029-12-31')
    return np.busdaycalendar(holidays=closed.to_numpy(dtype='datetime64[D]'))


def _business(d, n, calendar, roll='forward'):
    day = np.datetime64(d, 'D')
    return pd.Timestamp(np.busday_offset(day, n, roll=roll, busdaycal=calendar))


@lru_cache
def planned_rolls(symbol):
    """Estimated incoming leg, following the C23 and Analogs expiry rules.

    Apply only regular public holiday rules here. In particular don't move
    a historical signal to match an unexpected closure or a change of volume.
    The date of an actual adjustment is reported separately.
    """
    if symbol not in FUTURES:
        return pd.DatetimeIndex([])
    us, uk = _calendar('XNYS'), _calendar('XLON')
    out = []
    for month in pd.period_range('1999-12', '2027-12', freq='M'):
        first = (month+1).start_time
        if symbol == 'WTI':
            anchor = month.start_time + pd.Timedelta(days=24)
            expiry = _business(anchor, -3, us, 'backward')
        elif symbol == 'BRENT':
            if first < pd.Timestamp('2016-02-01'):
                expiry = _business(first - pd.Timedelta(days=14), -2, us)
            else:
                expiry = _business(first, -1, us)
                if expiry.month == 12 and expiry.day == 31:
                    expiry = _business(expiry, -1, us)
        elif symbol == 'TTF':
            # NYMEX Dutch TTF calendar-month gas. Two UK working days
            # before delivery. The generic updates on the next US session.
            expiry = _business(first, -2, uk)
        elif symbol == 'GOLD' and first >= pd.Timestamp('2020-06-01'):
            if month.month not in (1, 3, 5, 7, 11):
                continue
            expiry = _business(first, -2, us)
        else:
            # NYMEX gas, nearby silver, copper and earlier gold.
            expiry = _business(first, -3, us)
        out.append(_business(expiry + pd.Timedelta(days=1), 0, us))
    x = pd.DatetimeIndex(out)
    return x[(x.year >= 2000) & (x.year <= 2027)]
