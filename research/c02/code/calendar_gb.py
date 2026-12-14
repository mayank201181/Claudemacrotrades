"""Read the pinned GBP event archive. No network or use of survey forecasts.

The 'actual' field is a secondary proxy for the release-day print, not a
timestamped ONS vintage. 'Previous' can be revised, held unchanged or stale.
Keep it separate from the actuals: it belongs to a *later* news release.
"""

from pathlib import Path

import pandas as pd

# Exact title -> (key, lag in months from reference end to release, suffix).
# Average Earnings Index 3m/y includes bonuses and must never stand in for
# regular pay. In Oct 2023 AWE came out a week before the unemployment rate.
_EVENTS = {
    "Claimant Count Change": ("claimant", 1, "K"),
    "Unemployment Rate": ("lfs", 2, "%"),
    "Average Earnings Index 3m/y": ("awe_total", 2, "%"),
    "HMRC Payrolls Change": ("hmrc", 1, "K"),
    "CPI y/y": ("cpi_yoy", 1, "%"),
    "Core CPI y/y": ("core_yoy", 1, "%"),
}


def read_calendar(path: Path | str) -> dict[str, pd.Series]:
    """Return reported changes (thousands) or rates (%) by last reference month.

    *_revised is the 'previous' field of the subsequent release, with the
    *same reference dating* as the actual. Release month therefore equals
    row month + lag + 1 for those diagnostic-only series. LFS preserves the
    experimental headline for the Aug-Nov 2023 reference endpoints.
    """
    events = pd.read_csv(
        path,
        header=None,
        names=["utc", "currency", "impact", "event", "actual", "forecast", "previous"],
        usecols=["utc", "currency", "event", "actual", "previous"],
        dtype=str,
        keep_default_na=False,
    )
    output = {}
    for title, (key, lag, suffix) in _EVENTS.items():
        rows = events.loc[events.currency.eq("GBP") & events.event.eq(title)]
        releases = pd.DatetimeIndex(pd.to_datetime(rows.utc, utc=True))
        months = releases.tz_localize(None).to_period("M")
        start = "2026-11" if key == "hmrc" else "2007-01"
        if not months.equals(pd.period_range(start, "2026-11", freq="M")):
            raise ValueError(f"Unexpected coverage, order or duplicates for {title}")
        for field, offset, name in (("actual", 0, key), ("previous", 1, key + "_revised")):
            raw = rows[field]
            if not raw.str.fullmatch(r"[+-]?\d+(?:\.\d+)?" + suffix).all():
                raise ValueError(f"Missing or malformed {field} for {title}")
            data = raw.str[:-1].astype(float).to_numpy()
            index = (months - lag - offset).rename("reference_end")
            output[name] = pd.Series(data, index=index, name=name)
    return output
