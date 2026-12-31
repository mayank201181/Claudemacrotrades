"""Daily against weekly for the Trend tab (owner's ask, 31 Dec 2026): is the daily turning with the weekly, or against it?

Both frames use the same TL1 rules (tl.compute), only the bar differs. The weekly is read twice:
- done: the last COMPLETED week, which cannot change any more;
- now: the running week up to the last daily close, what a chart screen shows on a Wednesday. It can still flip before Friday.
Ages count bars of the frame, 1 = the bar of the turn. No price is published, only states, ages and dates.

read (d = daily momentum side, w = weekly trend, m = weekly momentum side, running week):
  with      d turned to the side of w within the last FRESH sessions (a pullback in the weekly trend is ending)
  against   d turned away from w within the last FRESH sessions
  agree     d, w and m on one side, no fresh daily turn
  both      d and m both against w (the weekly itself is losing momentum)
  pullback  d against w, m still with it
  lagging   d with w, m still against it
"""
from __future__ import annotations

import pandas as pd

from scripts import freshness
from . import ta_metrics as m

FRESH = 3
RECENT = 5  # weeks, the momentum rule's own window


def side(x):
    return 1 if x > 0 else -1 if x < 0 else 0


def turn_age(values):
    """(side, bars on this side, did the start lie inside the history). A neutral start is not a turn."""
    signs = [side(v) for v in values]
    if not signs or not signs[-1]:
        return 0, None, False
    n = 1
    while n < len(signs) and signs[-n - 1] == signs[-1]:
        n += 1
    return signs[-1], n, n < len(signs) and signs[-n - 1] == -signs[-1]


def weeks(frame, cal):
    """Weekly bars from every observed session, the running week included, as a chart screen draws them.

    Returns (bars dated by their last session, is the last week complete, sessions missing in the last RECENT weeks).
    A missing session does not drop the week: skipping it would splice two distant weeks together. It is counted
    instead, so the page can mark the row. A first week that starts late is dropped."""
    key = frame.index.to_period("W-SUN")
    start, last = key[0].start_time, frame.index[-1]
    span = pd.date_range(start, key[-1].end_time.normalize())
    due = span[[freshness.is_session(cal, d) for d in span.date]]
    ranged = frame.high.notna() & frame.low.notna()
    bars = frame.groupby(key).agg(high=("high", "max"), low=("low", "min"), close=("close", "last"))
    bars.loc[~ranged.groupby(key).all(), ["high", "low"]] = float("nan")
    bars.index = pd.DatetimeIndex(frame.index.to_series().groupby(key).last())
    if (due[due <= key[0].end_time] < frame.index[0]).any():
        bars = bars.iloc[1:]
    recent = due[(due > key[-1].start_time - pd.Timedelta(weeks=RECENT - 1) - pd.Timedelta(days=1)) & (due <= last)]
    return bars, not (due > last).any(), int((~recent.isin(frame.index)).sum())


def _frame(hist):
    trend, trend_n, trend_turned = turn_age([h["short"] for h in hist])
    mom, mom_n, mom_turned = turn_age([h["mom"] for h in hist])
    return dict(trend=trend, trend_n=trend_n, trend_turned=trend_turned,
                mom=mom, mom_n=mom_n, mom_turned=mom_turned, step=hist[-1]["mom"])


def reading(daily, week):
    d, w, mo = daily["mom"], week["trend"], week["mom"]
    if not (d and w and mo):
        return None
    if daily["mom_turned"] and daily["mom_n"] <= FRESH:
        return "with" if d == w else "against"
    if d == w:
        return "agree" if mo == w else "lagging"
    return "pullback" if mo == w else "both"


def two_frames(asset, cls, frame, hist, *, calendar=None):
    if frame.empty or not hist:
        return None
    cal = calendar or ("FX" if cls in m.FX else m.calendar_for(asset))
    bars, complete, missing = weeks(frame, cal)
    if len(bars) < 37:
        return None
    states = m.states_for(asset, cls, bars)  # causal: the last completed week is the row before the running one
    if len(states) < 2:
        return None
    now = dict(_frame(states), date=frame.index[-1].date().isoformat(), complete=complete)
    done = now if complete else dict(_frame(states[:-1]), date=bars.index[-2].date().isoformat(), complete=True)
    daily = _frame(hist)
    turning = now["mom_turned"] and now["mom_n"] == 1
    return dict(daily=daily, done=done, now=now, missing=missing, read=reading(daily, now), week_turning=bool(turning))
