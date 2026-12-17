"""Two disjoint four-week windows. Only aggregate comparisons leave the builder."""
import math

import numpy as np
import pandas as pd

from .engine import CLOCKS, scheduled


def opening(fund, history, rates, cutoff):
    """Last eligible valuation through the opening Friday, converted on its own date."""
    eligible = history.loc[:cutoff]
    if eligible.empty:
        return None
    stamp = eligible.index[-1]
    # A venue holiday can move the valuation back. An unexpected gap or
    # missing FX at the valuation cannot be cured with an older observation.
    due = cutoff
    while not scheduled(fund["origin"], due.date()):
        due -= pd.Timedelta(days=1)
    if stamp < due or (fund.get("prospective") and len(eligible) < 2):
        return None
    ccy = fund["currency"]
    fx = 1. if ccy == "USD" else rates[ccy].get(stamp, np.nan)
    assets = eligible.assets.iloc[-1]
    if not (np.isfinite(assets) and assets > 0 and np.isfinite(fx) and fx > 0):
        return None
    return stamp, assets / fx / 1e9


def number(v):
    return round(float(v), 9) if np.isfinite(v) else None


def change(series):
    """Cash difference requires two complete adjacent four-week windows."""
    if len(series) != 8 or not series.index.equals(pd.date_range(end=series.index[-1], periods=8, freq="W-FRI")):
        return None
    return number(series.iloc[4:].sum(min_count=4) - series.iloc[:4].sum(min_count=4))


def flow_pct(cash, opening_assets):
    """USD net contributions as a percentage of the same basket's opening assets."""
    return number(100 * math.fsum(cash) / math.fsum(opening_assets))


def matched(funds, frames, rates, events, frame, weekly):
    end = weekly.index[-1]
    weeks = pd.date_range(end=end, periods=8, freq="W-FRI")
    days = pd.bdate_range(end=end, periods=40)
    base, mid = end - pd.Timedelta(weeks=8), weeks[3]
    result = dict(base=str(base.date()), prior_end=str(mid.date()), end=str(end.date()), origins={})
    for origin in CLOCKS:
        members = [f for f in funds if f["origin"] == origin and frames[f["id"]].index[0] <= end]
        direct = {f["id"]: f for f in members if f["bucket"] == "us" and f["hedge"] == "no"}
        ids = list(direct)
        starts = {k: frames[k].index[0] for k in ids}
        assets = {d: {k: opening(direct[k], frames[k], rates, d) for k in ids if starts[k] <= d}
                  for d in (base, mid)}
        # Use the producer's daily stripped, converted amounts with true
        # closures at zero. Launches and event exclusions are missing, never 0.
        dollars = frame.reindex(index=days, columns=ids)
        valid = np.isfinite(dollars).all()
        # Relay buckets (MUFG) hide constituent launches and quarantines, so they can
        # never count as the same classes over both periods: they fall under excluded.
        same = [k for k in ids if valid[k] and assets[base].get(k) and assets[mid].get(k)
                and not direct[k].get("relay")]
        entries = [k for k in ids if starts[k] > base]
        excluded = [k for k in ids if k not in same and k not in entries]
        full = change(weekly[origin].reindex(weeks))

        def contribution(subset):
            if full is None:
                return None
            if not subset:
                return 0.
            # Reproduce aggregate(): a quarantined class contributes nothing
            # for the whole event week, even if it has other valid days.
            reason = pd.DataFrame({k: events[k].reindex(days) for k in subset})
            blocked = reason.notna() & ~reason.isin(["", "missing_fx", "baseline"])
            amounts = dollars[subset].resample("W-FRI").sum().mask(blocked.resample("W-FRI").max())
            return change(amounts.sum(axis=1))

        def period(start, cash):
            eligible = assets[start]
            held = [eligible[k] for k in same]
            missing = sum(v is None for v in eligible.values())
            out = dict(missing=missing, open_classes=len(eligible))
            if not held:
                return out
            dates, values = zip(*held)
            total = math.fsum(values)
            amounts = cash[same].sum()
            share = None if missing else number(100 * total / math.fsum(v for _, v in eligible.values()))
            return dict(out, first=str(min(dates).date()), last=str(max(dates).date()),
                        cash=number(math.fsum(amounts)), pct=flow_pct(amounts, values), coverage=share)

        result["origins"][origin] = dict(eligible=len(ids), matched=len(same), entries=len(entries),
            excluded=len(excluded), hedged=sum(f["bucket"] == "us" and f["hedge"] == "yes" for f in members),
            global_count=sum(f["bucket"] == "global" for f in members),
            prior=period(base, dollars.iloc[:20]), latest=period(mid, dollars.iloc[20:]),
            reported_delta=full, entry_delta=contribution(entries), exclusion_delta=contribution(excluded))
    return result
