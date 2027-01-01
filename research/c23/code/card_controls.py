"""Day N comparators for the individual market on each active card clock.

The grid uses all stays with observable outcomes. This supplemental view
uses just the earlier completed stays in the card's two-group history.
"""
from __future__ import annotations

from bisect import bisect_left

import numpy as np
import pandas as pd

from card_groups import H
from panel import match_bins


def cells(tape):
    """The same expanding, pre-entry terciles used by the B control panel."""
    frame = pd.DataFrame(dict(value=tape.values, close=tape.close, block=tape.blocks))
    frame["vol"] = frame.value.groupby(frame.block).diff().rolling(60).std()
    frame.loc[frame.vol <= 0, "vol"] = np.nan
    return match_bins(frame)


def summary(x, y, side, w=None):
    if not len(x):
        return dict(n=0, bounce=None, continuation=None, mean=None, mean_sigma=None)

    def rate(a):
        return round(float(np.average(a, weights=w)), 9)

    return dict(n=len(x), bounce=rate(side*x > 0), continuation=rate(side*x < 0),
                mean=rate(x), mean_sigma=rate(y))


def compare(tape, cell, group, since):
    """Each entry carries equal mass. Matched days within a cell share its mass."""
    clock, margin, age = group["signal"], group["margin"], group["age"]
    side = 1 if group["side"] == "low" else -1
    flags, runs = tape.states[clock, margin]
    # Oscillators have no price window, so show the main 252-session price control.
    outside = flags if clock.isdigit() else tape.states["252", .5][0]
    off_zone = np.fromiter((x == 0 for x in outside), bool)
    cutoff = bisect_left(tape.days, since) if since else 0
    prior = np.arange(len(tape.days)) >= cutoff
    first, days = [], []
    for a, b, c in runs[side]:
        if c is None or a < cutoff or b-a+1 < age:
            continue
        hits = [j for j in range(a+age-1, b+1) if flags[j] == side]
        first.append(hits[0])
        days.extend(hits)
    assert len(first) == group["reached"]["n"]
    first, days = np.asarray(first, int), np.asarray(days, int)
    details = {}
    for h in H:
        move, z = tape.move[h], tape.sigma[h]
        ok = prior & np.isfinite(move) & np.isfinite(z)
        a, d = first[ok[first]], days[ok[days]]
        actual = summary(move[a], z[a], side)
        target = group["conditional_on_reaching"][str(h)]
        assert actual["n"] == target["n"]
        if len(a):
            assert abs(actual["bounce"] - target["bounce_share"]) <= 1e-8
        available = np.flatnonzero(ok & off_zone & (cell >= 0))
        sizes = np.bincount(cell[available], minlength=9)
        kept = a[(cell[a] >= 0) & (sizes[cell[a]] > 0)]
        mass = np.bincount(cell[kept], minlength=9)
        chosen = available[mass[cell[available]] > 0]
        w = mass[cell[chosen]] / sizes[cell[chosen]]
        assert np.isclose(w.sum(), len(kept))
        details[str(h)] = dict(
            normal=summary(move[ok], z[ok], side),
            matched=summary(move[chosen], z[chosen], side, w),
            reached_with_match=summary(move[kept], z[kept], side),
            qualifying_days=summary(move[d], z[d], side))
    return details


def add(doc, tapes):
    from regime_views import active_panels
    doc["method"]["comparators"] = (
        "In groups, benchmarks at that exact age for the same market and history. "
        "normal covers all valid days. matched uses off-zone days for the same range "
        "(252 for oscillator clocks) with the same two expanding terciles. Each covered "
        "survivor receives equal mass. reached_with_match restricts survivors to that coverage. "
        "qualifying_days counts all inside closes from N in the same completed stays. "
        "Means keep the sign of the quote. n counts dates in each population. "
        "Ordinary-day rates remain descriptive even if no stay reached N.")
    for row in doc["markets"]:
        tp = tapes[row["market"]]
        bins = cells(tp)
        for panel, _, _ in active_panels(row):
            for period, since in ((panel, None), (panel["since_2000"], "2000-01-01")):
                group = period["groups"]
                group["comparators"] = compare(tp, bins, group, since)
