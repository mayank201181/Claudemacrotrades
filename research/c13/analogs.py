"""Replay the default Asset match on all sessions of each public packed book.

A daily reference has a *weekly* comparison series ending on that weekday.
Cache each exact prefix match once. Its eligible continuations end strictly
before the first session of the reference path, even on a full-length tape.
"""
from datetime import date, timedelta
from functools import lru_cache
import json

import numpy as np
import pandas as pd

from analogs import attention as scan, paths, publish, rates
from attention.score import score
from scripts.freshness import is_session
from .screen import candidates


METRICS = {"distance": "Match distance", "turnover": "Episode turnover",
           "dispersion": "Path disagreement"}
LAGS = (1, 4)


def _matches(tape):
    leads = scan._leads(tape)
    means = scan._means(leads)
    eligible = tape.headroom(scan.WINDOW) >= scan.FORWARD
    for t in range(tape.t + 1):
        found = scan._search(leads, eligible, t, means)
        yield scan._match(tape, *found) if found else None


def _weekly_series(tape, matches):
    """Seven weekday grids reproduce scan._weekly, including missing weeks."""
    days = tape.dates.to_numpy(dtype="datetime64[D]")
    grid = np.arange(days[0], days[-1] + 1)
    last = days.searchsorted(grid, side="right") - 1
    for offset in range(7):
        targets, positions = grid[offset::7], last[offset::7]
        observed = days[positions]
        points = [(None, None)]
        for target, stamp, i in zip(targets, observed, positions):
            # An empty week must break comparisons. A holiday still uses the
            # latest *actual* session from the preceding seven calendar days.
            points.append((stamp.item(), matches[i]) if stamp > target - 7 else (target.item(), None))
        yield observed == targets, list(scan._metrics(points))


def rows(series, unit):
    """One strongest measurement per asset/day, before publication limits."""
    if series.count() <= scan.WINDOW:
        return []
    symbol = series.name
    tape = paths.Tape.make(series.to_frame(), {symbol: unit})
    matches = list(_matches(tape))
    best = {}
    for actual, stats in _weekly_series(tape, matches):
        for metric, label in METRICS.items():
            history = [(d, x[metric]) for d, x in stats]
            keep = candidates([v for _, v in history], scan.WEEKS, LAGS, scan.MIN_PRIOR)
            for i in np.flatnonzero(actual & keep):
                day, value = history[i]
                row = score(value, history[max(0, i - scan.WEEKS):i], tab="analogs",
                            item_id=symbol, label=f"{symbol} · {label}", obs_date=day, as_of=day,
                            lags=LAGS, min_n=scan.MIN_PRIOR,
                            x=dict(instrument=symbol, metric=metric, win=str(scan.WINDOW),
                                   method="vol", forward=str(scan.FORWARD)))
                if row and row["signal"]:
                    # attention.score.report breaks score ties on label.
                    key = (-row["score"], row["label"])
                    if day not in best or key < best[day][0]:
                        best[day] = key, row
    return [best[day][1] for day in sorted(best)]


@lru_cache(maxsize=32768)
def _published(cc, day, *, weekly=False):
    """First release-day close or None for prints superseded within a batch.

    A weekly Technicals bar can still be the latest completed week when
    the RBA bundle also contains daily fixings from the following week.
    """
    if cc not in {"JP", "AU", "UK", "EU"}:
        raise ValueError(f"Unknown delayed curve publisher {cc}")
    for wait in range(1, 22):
        when = day + timedelta(days=wait)
        if cc == "EU":
            # The History clock treats this ECB fixing as a next-session print.
            if is_session("XECB", when):
                return when.isoformat()
            continue
        close = pd.Timestamp(when, tz=rates.CLOSE[cc][0]) + pd.Timedelta(hours=17)
        due = rates._published(cc, close)
        if due >= day:
            current = due == day or (weekly and due < day + timedelta(days=7))
            return when.isoformat() if current else None
    raise ValueError(f"Missing {cc} release date")


def replay(ctx):
    index = json.loads((ctx.inputs / "analogs-data/index.json").read_bytes())
    for item in index["universe"]:
        symbol = item["symbol"]
        if not item.get("packed") or symbol in publish.CREDIT or symbol == "BASKET":
            continue
        # prices loads and verifies these same unrestricted books. The
        # rebasing cancels in percentage returns and basis-point changes.
        if symbol not in ctx.prices:
            raise ValueError(f"Missing public Analogs book for {symbol}")
        unit = ctx.units[symbol]
        series = ctx.prices[symbol].loc[:ctx.as_of].rename(symbol)
        cc = symbol[:2] if unit == "bp" else ""
        note = "Daily 120-session match vs prior 156 weeks. Direction-free match metric. Up is favourable."
        if cc in {"JP", "UK"}:
            note += " Enter on the next " + ("Japan" if cc == "JP" else "UK") + " release day."
        elif cc == "EU":
            note += " Enter on the next ECB session."
        elif cc == "AU":
            note += " Latest observation per RBA Friday release, entered on release day."
        for metric in METRICS:
            ctx.map(dict(tab="analogs", id=symbol, x=dict(instrument=symbol, metric=metric)), symbol, note=note)
        for row in rows(series, unit):
            available = row["obs_date"]
            if cc in {"JP", "UK", "AU", "EU"}:
                available = _published(cc, date.fromisoformat(available))
                if not available or available > ctx.as_of:
                    continue
            ctx.emit(row, symbol, available=available, note=note, direction=0)
