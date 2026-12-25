"""C08 addendum · terminal contracts on the original, unfilled market calendars."""
from __future__ import annotations

from functools import lru_cache
from itertools import product
import sys

import numpy as np
import pandas as pd

from panel import LOCAL, wide
from positioning import FX
from regimes import CURRENCIES
from snapshots import REPO

sys.path.insert(0, str(REPO))
from hybrid import scanner, evolving

TENORS = (21, 63)
SIDES = tuple(product((1, -1), repeat=2))


def symbol(pair, driver):
    _, index, rate = LOCAL[CURRENCIES[pair]]
    if driver == "spread":
        return rate+"-US2Y" if rate else "unavailable"
    return index if driver == "local_equity" else driver


@lru_cache(128)
def levels(name):
    if name == "unavailable":
        x = pd.Series(index=pd.DatetimeIndex([]), dtype=float)
    elif name.endswith("-US2Y"):
        z = wide("markets")
        x = z[name.split("-")[0]] - z.US2Y
    else:
        x = wide("fx" if name in FX else "markets")[name]
    x = x[x.index.weekday < 5].dropna().sort_index()
    if not x.index.is_unique or not np.isfinite(x).all():
        raise ValueError(name)
    return x


def coverage(days, tenor):
    """C08 gap and density on the exact observation calendar, including endpoints."""
    d = days.to_numpy(dtype="datetime64[D]")
    segment = np.r_[0, (np.diff(d).astype(int) > 7).cumsum()][:len(d)]
    gap_ok = segment[tenor:] == segment[:-tenor]
    weekdays = np.busday_count(d[:-tenor], d[tenor:]+np.timedelta64(1, "D"))
    return segment, gap_ok & (5*(tenor+1) >= 4*weekdays)


def moves(values, t, rate):
    if not rate and (values <= 0).any():
        raise ValueError("Nonpositive percentage-move input")
    return scanner._changes(values, t, rate)


def native_target(anchor, t, is_rate=False):
    v = anchor.to_numpy(float)
    groups, good = coverage(anchor.index, t)
    good &= (v[:-t] != 0) & (v[t:] != 0)
    if not good.any():
        return (np.nan, np.nan)
    # Use the unmodified Hybrid target whenever the C08 coverage filter agrees.
    if np.array_equal(good, groups[t:] == groups[:-t]):
        z = scanner._targets(v, t, is_rate, groups)
        return tuple(z[i] for i in ((0, 2) if is_rate else (1, 3)))
    d = moves(v, t, is_rate)[good]
    cut = scanner._sizes(is_rate)[0 if is_rate else 1] / (100 if is_rate else 1)
    return tuple(float((s*d >= cut).mean()) for s in (1, -1))


def windows(first, second, t, rate_a=False, rate_b=False):
    """Positions are relative to actual common dates, not calendar-filled rows."""
    if t not in TENORS:
        raise ValueError(t)
    common = first.index.intersection(second.index).sort_values()
    x, y = (v.reindex(common).to_numpy(float) for v in (first, second))
    if any(not np.isfinite(v).all() for v in (x, y)):
        raise ValueError("Missing common prices")
    _, ok = coverage(common, t)
    for v in (x, y):
        ok &= (v[:-t] != 0) & (v[t:] != 0)
    ids = np.flatnonzero(ok)
    if len(ids) < 50:
        ids = ids[:0]
    idx = common[ids]
    start = pd.DataFrame({"expiry": common[ids+t], "obs_ix": ids}, index=idx)
    data = []
    for leg, v, rate in (("a", x, rate_a), ("b", y, rate_b)):
        d = moves(v, t, rate)[ids]
        data.append(d)
        if not len(ids):
            vol = np.array([], dtype=float)
        else:
            daily = moves(v, 1, rate)
            vol = np.lib.stride_tricks.sliding_window_view(daily, t)[ids].std(axis=1, ddof=1)
            if not np.isfinite(vol).all():
                raise ValueError("Undefined within-window volatility")
        start["v_"+leg] = vol
    return start, data[0], data[1]


def make_contracts(first, second, tenor, rate_a=False, rate_b=False):
    base, x, y = windows(first, second, tenor, rate_a, rate_b)
    result = {}
    ka = float(scanner._sizes(rate_a)[0 if rate_a else 1])
    for sign, target in zip((1, -1), native_target(first, tenor, rate_a)):
        preferred, strike = evolving._calibrate(y, np.ones(len(y), bool), rate_b, target)
        kb = np.nan if strike is None else float(strike)
        for direction in (1, -1):
            q = base.copy(deep=False)
            q["a"] = sign*x >= ka/(100 if rate_a else 1)
            q["b"] = direction*y >= kb/(100 if rate_b else 1)
            q.attrs.update(strike_a=ka, strike_b=kb, target_a=target,
                           preferred_b=preferred, unit_b="bp" if rate_b else "%")
            result[sign, direction] = q
    return result


@lru_cache(6)
def contracts(pair, driver, tenor):
    if pair not in FX:
        raise KeyError(pair)
    b = symbol(pair, driver)
    return make_contracts(levels(pair), levels(b), tenor,
                          rate_b=(driver in ("US2Y", "spread")))


@lru_cache(3)
def recovery_contracts(index_name, pair, tenor):
    return make_contracts(levels(index_name), levels(pair), tenor)
