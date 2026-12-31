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


def running_week(frame, cal):
    """The week of the last daily bar as one bar, or None when a session is missing in it."""
    last = frame.index[-1]
    week = last.to_period("W-SUN")
    days = pd.date_range(week.start_time, last)
    due = days[[freshness.is_session(cal, d) for d in days.date]]
    x = frame.loc[week.start_time:last, ["high", "low", "close"]]
    if len(due) == 0 or not due.isin(x.index).all():
        return None
    whole = x.high.notna().all() and x.low.notna().all()
    return pd.DataFrame(dict(high=x.high.max() if whole else float("nan"),
                             low=x.low.min() if whole else float("nan"), close=x.close.iloc[-1]), index=[last])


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
    bars, coverage = m._periods(frame, cal, "W-SUN")
    if len(bars) < 36 or bars.index[-1].date().isoformat() != coverage["due"]:
        return None
    done_hist = m.states_for(asset, cls, bars)
    if not done_hist:
        return None
    done = dict(_frame(done_hist), date=coverage["due"])
    same_week = bars.index[-1].to_period("W-SUN") == frame.index[-1].to_period("W-SUN")
    if same_week:
        now = dict(done, complete=True)
    else:
        week = running_week(frame, cal)
        if week is None:
            return None
        cols = ["high", "low", "close"]
        now_hist = m.states_for(asset, cls, pd.concat([bars[cols], week[cols]]))
        now = dict(_frame(now_hist), date=frame.index[-1].date().isoformat(), complete=False)
    daily = _frame(hist)
    return dict(daily=daily, done=done, now=now, basis=coverage["basis"], read=reading(daily, now),
                week_turning=bool(now["mom"] and done["mom"] and now["mom"] != done["mom"]) or bool(
                    now["complete"] and now["mom_turned"] and now["mom_n"] == 1))
