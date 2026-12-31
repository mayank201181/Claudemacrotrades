"""Frozen events for D17/2. No return or outcome filters in this module."""
from typing import NamedTuple

import numpy as np
import pandas as pd

from t02_hour import CLOCK, EQUITY, FUT


GAP = {"SPX": "ES=F", "NDX": "NQ=F", "EURUSD": "6E=F",
       "USDJPY": "6J=F", "AUDUSD": "6A=F"}
COST = {**dict.fromkeys(EQUITY, 5), "EURUSD": 2, "USDJPY": 2, "AUDUSD": 2,
        "TY": 2, "Gold": 5, "WTI": 10}
HOLDS = (2, 5, 10, 21, 63)
PRIMARY = ("a20x2", "a252x2", "b2x10", "b3x10", "b60", "c0.5", "c1", "c1.5", "d7", "e25")


class Signal(NamedTuple):
    rule: str
    side: pd.Series  # +1 long, -1 short, 0 ordinary, nan ineligible
    clock: str  # open at t, close at t, or next open
    horizons: tuple


def prices(name, gap=False):
    from common import daily
    symbol = GAP.get(name, CLOCK[name][0]) if gap else CLOCK[name][0]
    x = daily(symbol)[["open", "high", "low", "close"]].copy()
    assert x.index.is_monotonic_increasing and x.index.is_unique
    # The vendor prints 0.000783 against 0.007815–0.007863, a decimal error.
    if symbol == "6J=F" and pd.Timestamp("2001-12-17") in x.index:
        row = x.loc["2001-12-17"]
        if row.close < row.low / 2:
            x.loc["2001-12-17"] = np.nan
    # Retain dates. Zero placeholders and sub-zero WTI are not meaningful
    # percentage denominators. A missing close must invalidate crossing paths.
    x = x.where(x > 0)
    if symbol == "6J=F":
        x = (1 / x).rename(columns={"high": "low", "low": "high"})[x.columns]
    return symbol, x


def pullback(c, high, low, lookback, pull):
    """Strict K-session record, then once only a close through prior P-bar low/high."""
    top = c.shift(1).rolling(lookback - 1).max()
    bot = c.shift(1).rolling(lookback - 1).min()
    trigger_l = low.shift(1).rolling(pull).min()
    trigger_s = high.shift(1).rolling(pull).max()
    valid = c.notna() & top.notna() & trigger_l.notna() & trigger_s.notna()
    arrays = [valid, c > top, c < bot, c < trigger_l, c > trigger_s]
    long_arm = short_arm = False
    side = np.full(len(c), np.nan)
    for i, (ok, fresh_h, fresh_l, through_l, through_h) in enumerate(
            zip(*(v.to_numpy() for v in arrays))):
        if not ok:
            long_arm = short_arm = False
            continue
        buy, sell = long_arm and through_l, short_arm and through_h
        assert not (buy and sell)
        side[i] = int(buy) - int(sell)
        long_arm = fresh_h or (long_arm and not buy)
        short_arm = fresh_l or (short_arm and not sell)
    return pd.Series(side, index=c.index)


def signals(name, x, hour, gap=False):
    """Generate event and ordinary dates. Side zero is the comparison set."""
    c, o = x.close, x.open
    valid_range = (x.high > x.low) & c.between(x.low, x.high)
    high, low = x.high.where(valid_range), x.low.where(valid_range)
    width = high - low
    clock = "next_open" if name in FUT else "close"
    if gap:
        tr = (pd.concat([high, c.shift()], axis=1).max(axis=1, skipna=False)
              - pd.concat([low, c.shift()], axis=1).min(axis=1, skipna=False))
        score = (o - c.shift()) / tr.shift().rolling(14).mean()
        for size in (0.5, 1, 1.5):
            side = np.sign(score).where(score.abs() >= size, 0).where(score.notna())
            yield Signal(f"c{size}", side, "open", (0,) + HOLDS)
        return
    for length in (20, 252):
        for depth in (2, 3):
            side = pullback(c, high, low, length, depth)
            yield Signal(f"a{length}x{depth}", side, clock, HOLDS)
    relative = (c - low) / width
    for count in (2, 3):
        roll = relative.rolling(count)
        for pct in (10, 15):
            side = ((roll.min() >= 1 - pct/100).astype(int)
                    - (roll.max() <= pct/100).astype(int)).where(roll.min().notna())
            yield Signal(f"b{count}x{pct}", side, clock, (1,) + HOLDS)
    yield Signal("b60", hour.reindex(x.index), clock, (1,) + HOLDS)
    for k in (7, 6):
        ref = width.shift(2).rolling(k - 1).min()
        nr = width.shift() < ref
        side = ((nr & (c > high.shift())).astype(int)
                - (nr & (c < low.shift())).astype(int))
        side = side.where(ref.notna() & width.shift().notna() & c.notna())
        yield Signal(f"d{k}", side, clock, HOLDS)
    record = high > high.shift().rolling(19).max()
    for pct in (25, 20):
        side = (-(relative <= pct/100).astype(int)).where(record)
        yield Signal(f"e{pct}", side, clock, HOLDS)
