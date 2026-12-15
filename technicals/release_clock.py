"""Dates for the actual bars behind both Technicals views.

The input deadline is already localized by data.clock or the fixing adapter.
Keep that deadline distinct from the desk's separate SGT prior-close ledger.
"""

from datetime import date

import pandas as pd

from scripts.freshness import DAY, lag, prior_close, symbol_calendar
from .data import EXCHANGES, exchange_calendar


CLOCK_KEYS = ("as_of", "last_bar_date", "sessions_behind")


def due(asset, expected, observed):
    """Adjust a weekday cutoff for a holiday without discarding an actual quote."""
    if not expected:
        return None
    cutoff = date.fromisoformat(expected)
    if observed and observed > expected:
        raise ValueError(f"{asset}: bar after acquisition cutoff")
    market = symbol_calendar(asset, "technicals")
    last = prior_close(cutoff + DAY, market, "daily")
    return max(last.isoformat(), observed or "")


def row_clock(as_of, asset, observed, expected):
    behind = None
    if observed and expected:
        if observed > expected or observed > as_of:
            raise ValueError(f"{asset}: bar after acquisition cutoff")
        behind = lag(symbol_calendar(asset, "technicals"), date.fromisoformat(observed),
                     date.fromisoformat(expected))
    return dict(as_of=as_of, last_bar_date=observed or None, sessions_behind=behind)


def clock_matches(row, expected):
    # A boolean must not pass as an integer, or a float as a count.
    return all(type(row.get(k)) is type(v) and row.get(k) == v and k in row
               for k, v in expected.items())


def completed_week(asset, week, daily, as_of):
    """A W-FRI label can follow as_of only for a verified exchange holiday."""
    if week is None or week <= as_of:
        return True
    if not daily or daily > as_of or asset not in EXCHANGES:
        return False
    friday = pd.Timestamp(week)
    if friday.weekday() != 4:
        return False
    cal = exchange_calendar(EXCHANGES[asset], friday.year)
    return cal.date_to_session(friday, direction="previous") == pd.Timestamp(daily)
