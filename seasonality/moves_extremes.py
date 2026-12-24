"""Attention > Moves: since when a market's last close is its highest or its lowest.

Asked for by the daily themes page (24 December 2026): a new high or low of three months, a year or many years is news
in any market. Each row of moves.json that is at one carries "extreme", and the others carry nothing:

    side    "high" or "low"
    since   the last earlier close beyond this one. With record: true there is none, and since is the first close held
    before  the session, earlier than this one, that last closed at such a high or low; null when none is known. Next to
            the market's previous session it tells the tenth day in a row from the first
    day     the close it is said of, only when that is not the row's own "last"
    basis   "front month" (commodity futures are compared as they are quoted, not adjusted for the roll), "this contract"
            (one delivery month and its own life only) or "price" (a fund without its dividends)

Three months are 91 calendar days, about 63 sessions, with at least 45 closes in them. A close that only equals an older
one does not end the claim. Dates and a side only: never a level.

A row read from a short source (an exchange's last months, daily changes in yield) is continued into the past with
History's longer series of the same market, set level with it on the latest days both have.
"""
from __future__ import annotations

import numpy as np

SPAN = np.timedelta64(91, "D")
ENOUGH = 45                             # closes in those days
HOLE = np.timedelta64(30, "D")          # a longer silence hides closes: the history starts after it
LEVEL_DAYS = 20                         # latest common days on which two sources are set level
LADDER_DAYS = np.timedelta64(300, "D")
# Commodity futures: their front month in History
FRONTS = dict(CL="WTI", BZ="BRENT", NG="NATGAS", RB="RBOB", HO="ULSD", TTF="TTF", GC="GOLD_FUT", SI="SILVER_FUT", HG="COPPER",
              PL="PLAT", PA="PALL", ZW="WHEAT", ZC="CORN", ZS="SOY", ZM="SOYMEAL", ZL="SOYOIL", ZR="RICE", ZO="OATS",
              SB="SUGAR", CC="COCOA", KC="COFFEE", CT="COTTON", OJ="OJ")


def unbroken(days, values):
    """The closes after the last long silence."""
    holes = np.flatnonzero(np.diff(days) > HOLE)
    first = holes[-1] + 1 if len(holes) else 0
    return days[first:], values[first:]


def line(series):
    """(days, values) of a core.Series; interest rates in bp whatever the unit of their source."""
    return unbroken(series.d, series.c * (100.0 if series.label == "bp" and series.meta.get("unit") == "%" else 1.0))


def continued(own, older, ratio):
    """own with the days of older before its first one. Unchanged when the two do not run together."""
    if older is None or not len(older[0]) or older[0][0] >= own[0][0]:
        return own
    _, i, j = np.intersect1d(own[0], older[0], return_indices=True)
    a, b = own[1][i][-LEVEL_DAYS:], older[1][j][-LEVEL_DAYS:]
    if len(a) < LEVEL_DAYS // 2:
        return own
    apart = a / b if ratio else a - b
    shift = float(np.median(apart))
    if np.median(np.abs(apart - shift)) > (0.01 if ratio else 10):
        return own
    past = older[0] < own[0][0]
    return (np.concatenate([older[0][past], own[0]]),
            np.concatenate([older[1][past] * shift if ratio else older[1][past] + shift, own[1]]))


def extreme(days, values):
    """{side, since, record, before} of the last close, or None within its range of the last three months."""
    def months(j):
        """Place of the first close in the three months up to j; None when the history does not reach that far."""
        k = int(np.searchsorted(days, days[j] - SPAN, side="right"))
        return k if days[0] <= days[j] - SPAN and j - k >= ENOUGH else None

    n = len(days) - 1
    k = months(n) if n > 0 else None
    if k is None:
        return None
    high, low = (all(s * values[k:n] <= s * values[n]) for s in (1, -1))
    if high == low:                     # inside the range, or a rate that did not move at all
        return None
    sign = 1 if high else -1
    beyond = np.flatnonzero(sign * values[:n] > sign * values[n])
    out = dict(side="high" if high else "low", since=str(days[beyond[-1]] if len(beyond) else days[0]), before=None)
    if not len(beyond):
        out["record"] = True
    for j in range(n - 1, 0, -1):
        k = months(j)
        if k is None:
            break
        if all(sign * values[k:j] <= sign * values[j]):
            out["before"] = str(days[j])
            break
    return out


def mark(series, older=None, other=None, basis=""):
    """What a row says of its last close. other: (days, values) to look at instead of the row's own closes."""
    own = line(series)
    if other is not None:
        days, values = other
    else:
        days, values = continued(own, older, series.label == "%")
    got = extreme(days, values)
    if got and days[-1] != own[0][-1]:
        got["day"] = str(days[-1])
    if got and basis:
        got["basis"] = basis
    return got


def longest(lines):
    """{name: (days, values)}: the longest history of each market in [(name, days, values)], and of the euro spreads."""
    out = {}
    for name, days, values in lines:
        if name not in out or days[0] < out[name][0][0]:
            out[name] = days, values
    bund = out.get("Germany 10Y yield")
    for country in ("France", "Italy", "Spain"):
        if bund and (bond := out.get(f"{country} 10Y yield")):
            days, i, j = np.intersect1d(bond[0], bund[0], return_indices=True)
            out.setdefault(f"{country}-Germany 10Y spread", (days, bond[1][i] - bund[1][j]))
    return out


def ladder(days, values):
    """What a later run needs of a long history, as [day, bp against its last day]: every close of the last 300 days, and
    before that only those that no later one has passed, upwards or downwards."""
    recent = int(np.searchsorted(days, days[-1] - LADDER_DAYS))
    keep = set(range(recent, len(days)))
    for sign in (1, -1):
        best = -np.inf
        for i in range(recent - 1, -1, -1):
            if sign * values[i] > best:
                best = sign * values[i]
                keep.add(i)
    return [[str(days[i]), round(float(values[i] - values[-1]), 2)] for i in sorted(keep)]


def climbed(rungs):
    """(days, values) of a ladder."""
    return np.array([d for d, _ in rungs], dtype="datetime64[D]"), np.array([v for _, v in rungs], dtype=float)
