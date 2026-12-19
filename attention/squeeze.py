"""Descriptive CFTC tails against fresh changes in the quoted market.

Inputs travel inside the existing, independently dated C11 files. Neither
a row's score, a signed historical outcome nor a prior flag is an input.
The desk reader runs on the standard library only.
"""
from datetime import UTC, date, datetime, timedelta
import math
from statistics import mean, stdev

from cftc_live.schedule import WIN, expected_report, release_utc, week

from .score import percentile

# Trend quotes first. The sign converts the futures position into the
# direction of a higher quote. A long Treasury future points to lower yields.
PHYSICAL = {"GOLD", "SILVER", "COPPER", "WTI", "BRENT", "NATGAS"}
QUOTES = {
    **{k + "USD": (k, 1) for k in ("EUR", "GBP", "AUD", "NZD")},
    **{"USD" + k: (k, -1) for k in ("JPY", "CAD", "CHF", "MXN", "BRL", "ZAR")},
    **{k: (k, 1) for k in PHYSICAL | {"DXY", "SPX", "NDX", "RTY", "NKY", "VIX"}},
    **{f"UST{n}Y": (f"UST{n}", -1) for n in (2, 5, 10)},
    "UST30Y": ("ULTRA", -1), "XAUUSD": ("GOLD", 1), "XAGUSD": ("SILVER", 1),
}
# On a named CFTC row keep its exact contract. Elsewhere follow the
# representative contracts in Trend's ta_sources.positioning.
CONTRACTS = {k: q for q, (k, _) in QUOTES.items() if q not in {"XAUUSD", "XAGUSD"}}
CONTRACTS.update(BOND="UST30Y", ULTRA10="UST10Y", NKY_JPY="NKY")
MODELS = ("ma20", "ma50", "ma100", "ma200", "ma5_35", "donchian20", "donchian55")
N = WIN["3y"]
BAD = (AttributeError, IndexError, KeyError, TypeError, ValueError, OverflowError)


def _number(v):
    return type(v) in (int, float) and math.isfinite(v)


def _group(key):
    return "mm" if key in PHYSICAL else "lev"


def _position(row, chart, due):
    """Same 156 weekly observations as the CFTC tab, before display rounding."""
    group = _group(row["key"])
    g = row["g"][group]
    dates, values = chart["d"], chart[group]
    if (row["report"] != ("disagg" if group == "mm" else "tff")
            or len(dates) != len(values) or len(values) < N or dates[-1] != row["d"] or row["d"] != due
            or type(g["net"]) is not int or g["net"] != values[-1]
            or any(type(v) is not int for v in values[-N:])
            or any(week(b) != week(a) + 1 for a, b in zip(dates[-N:], dates[1-N:]))):
        return None
    sample = values[-N:]
    net = sample[-1]
    sd = stdev(sample)
    if not sd:
        return None
    z = (net - mean(sample)) / sd
    p = percentile(sample[:-1], net)
    if (not _number(g["p3y"]) or not _number(g["z3y"])
            or g["p3y"] != round(p, 1) or g["z3y"] != round(z, 2)):
        return None
    return dict(obs_date=due, group=group, net_side=(net > 0) - (net < 0), z=z, pctl=p)


def positioning(table, history):
    """One preselected speculative group, even if another group won a C11 seat."""
    meta = table["meta"]
    built = datetime.fromisoformat(meta["generated"])
    due, _ = expected_report(built)
    if not built.tzinfo or not due or meta["report_date"] != due or meta.get("expected_report", due) != due:
        return {}
    result, seen = {}, set()
    for row in table["rows"]:
        try:
            key = row["key"]
            if key not in CONTRACTS:
                continue
            if key in seen:
                result.pop(key, None)
                continue
            seen.add(key)
            if item := _position(row, history[key], due):
                result[key] = item
        except BAD:
            continue
    return result
