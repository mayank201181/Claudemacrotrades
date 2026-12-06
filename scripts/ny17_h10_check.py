"""Compare the private NY-session panel with same-date H.10 observations, in bp of spot."""
import random
from collections import defaultdict
from datetime import date, timedelta

import numpy as np

from hybrid import ny_fx
from hybrid.cache import read_prices
from hybrid.fx_sources import H10, H10_EXTRA
from vol.sources import fx_universe

SEED = 20261206


def _summary(gaps):
    if not gaps:
        return {"matched": 0, "median_abs_bp": None, "p99_abs_bp": None}
    median, p99 = np.quantile(gaps, (0.5, 0.99))
    return {"matched": len(gaps), "median_abs_bp": float(median), "p99_abs_bp": float(p99)}


def compare_h10(cache, as_of):
    """Return counts, absolute gap statistics, dates and symbols only; never a level."""
    through = date.fromisoformat(str(as_of))
    # Two calendar years ending at the requested close, inclusive.
    try:
        previous = through.replace(year=through.year - 2)
    except ValueError:  # 29 February / a comparison year with 28 days in February.
        previous = through.replace(year=through.year - 2, day=28)
    start = (previous + timedelta(days=1)).isoformat()
    finish = through.isoformat()
    official = {
        s: read_prices(cache / "h10_official", s) for s in H10 | H10_EXTRA
    }
    noon_legs = ny_fx._usd_values(official)
    paired_by_day = defaultdict(list)
    profiles = []
    for symbol in sorted(fx_universe()):
        panel = ny_fx.read_panel(cache, symbol)
        fixes = official[symbol] if symbol in official else ny_fx._cross_close(symbol, noon_legs)
        gaps = []
        for day in sorted(panel.keys() & fixes.keys()):
            bar = panel[day]
            if not (start <= day <= finish) or bar.source == ny_fx.H10:
                continue
            difference = 10000 * abs(bar.close / fixes[day] - 1)
            if not np.isfinite(difference):
                raise ValueError(f"Nonfinite H.10 comparison for {symbol} on {day}")
            gaps.append(difference)
            paired_by_day[day].append((symbol, difference))
        profiles.append({"symbol": symbol, **_summary(gaps)})
    rng = random.Random(SEED)
    sampled = []
    dates = sorted(paired_by_day)
    for day in rng.sample(dates, min(10, len(dates))):
        symbol, gap = rng.choice(paired_by_day[day])
        sampled.append({"date": day, "symbol": symbol, "abs_gap_bp": gap})
    all_gaps = [gap for rows in paired_by_day.values() for _, gap in rows]
    return {
        "start": start, "end": finish,
        "matched_dates": len(dates), "seed": SEED,
        "pooled": _summary(all_gaps), "per_pair": profiles,
        "sample": sampled, "sample_stats": _summary([row["abs_gap_bp"] for row in sampled]),
    }
