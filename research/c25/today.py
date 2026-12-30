"""Five-session census. Similarity and empirical odds use earlier completed episodes only."""
import json

import numpy as np
import pandas as pd

from config import ASOF, CORE, EXTRA, FX, OUT, TICKER, UNIVERSE
from clocks import reference_end
from outcomes import P, discrete_walk, walk
from panel import STATES


def val(v, digits=6):
    return round(float(v), digits) if np.isfinite(v) else None


def interval(rate, n):
    if not n:
        return None
    z = 1.959964
    a = 1 + z*z/n
    b = rate + z*z/(2*n)
    d = z * np.sqrt(rate*(1-rate)/n + z*z/(4*n*n))
    return [val((b-d)/a), val((b+d)/a)]


def tags(row):
    d = {}
    for key, (yes, no) in STATES.items():
        flag = row["finish_close" if key == "finish" else key]
        if np.isfinite(flag):
            d[key] = yes if flag == 1 else no
        elif key == "finish" and np.isfinite(row.location) and row.available_utc <= row.close_utc:
            d[key] = "middle"
        elif key == "company" and row.peers >= 5:
            d[key] = "some"
        else:
            d[key] = None
    d.update(linked_seen=int(row.peers), linked_same=int(row.peer_same),
             scheduled_names=row.event_name or None, official_names=row.action_name or None)
    if row.available_utc > row.close_utc and np.isfinite(row.location):
        d["finish_at_session_end"] = "extreme" if row.location >= .9 else (
            "gave-half" if row.location <= .5 else "middle")
    return d


def nearest(e, i, candidates, close, opening):
    if not len(candidates):
        return []
    target = e.iloc[i]
    subset = e.iloc[candidates]
    distance = np.abs(subset.z - target.z) + np.abs(np.log(subset.match_scale / target.match_scale))
    for k in ("trend", "vix_high", "scheduled", "action", "company", "breakout", "finish_close"):
        if np.isfinite(target[k]):
            distance += .25 * np.where(subset[k].notna(), subset[k].ne(target[k]), .5)
    order = pd.DataFrame({"d": distance, "day": subset.day}).sort_values(
        ["d", "day"], ascending=[True, False], kind="stable")
    out, used = [], []
    for j in order.index:
        old = e.iloc[j]
        if any(abs(old.day-d) <= 10 for d in used):
            continue
        item = {"date": old.date.date().isoformat(), "z": val(old.z), "distance": val(distance.at[j]),
                "source": old.source, "round_trip_N": val(old.cost)}
        for clock, y in [("close", close), ("next_open", opening)]:
            numbers = {str(h): val(y.raw[j, P[f"mean_{h}"]]) for h in [1, 2, 5, 10]}
            hits = {k: val(y.raw[j, P[k]]) for k in ("full", "half", "one")}
            item[clock] = {"signed_N": numbers, "hit": hits,
                           "rv10_to_prior": val(1 + y.raw[j, P["rv_prior_10"]])}
        out.append(item)
        used.append(old.day)
        if len(out) == 5:
            break
    return out


def odds(e, i, past, y, close_grid, completed):
    row = e.iloc[i]
    monitored = past[np.isfinite(y.raw[past, P["full"]])]
    is_path = len(monitored) > 0
    if not is_path:
        monitored = past[completed[past]]
    band = monitored[e.band.to_numpy()[monitored] == row.band]
    source = band if len(band) >= 20 else monitored
    n = len(source)
    answers = {"monitoring": "OHLC" if is_path else "closes only, lower bound",
               "cohort": "same side and size" if len(band) >= 20 else "same side, all sizes",
               "n": n, "thin": n < 20, "band_n": len(band)}
    for name, factor in (("full", 1.), ("half", .5), ("one", 0.)):
        threshold = abs(row.z) * factor if factor else 1.
        ds = np.abs(e.z.to_numpy()[source]) * factor if factor else np.ones(n)
        if is_path:
            hit = y.raw[source, P[name]]
            rw = walk(ds, 10)
            here = walk(threshold, 10)
        else:
            sign = 1 if name == "one" else -1
            hit = ((sign * close_grid[source]) >= ds[:, None]).any(axis=1)
            rw = discrete_walk(ds)
            here = discrete_walk(threshold)
        ratio = np.mean(hit) if n else np.nan
        answers[name] = {"hits": int(hit.sum()), "rate": val(ratio), "wilson_95": interval(ratio, n),
                         "walk_at_current_z": val(here), "walk_on_same_cases": val(np.mean(rw)) if n else None}
    return answers


def make_today(x, events, e, close, opening):
    past_exit = x.available_utc.shift(-10).array[events]
    resolved = np.isfinite(close.raw[:, P["mean_10"]])
    grid = np.stack([((x.close.shift(-h) - x.close) / x.normal).to_numpy()[events] * e.sign.to_numpy()
                     for h in range(1, 11)], axis=1)
    census, signals = [], []
    for m in UNIVERSE:
        rows = x.loc[x.market.eq(m)].tail(5)
        last = rows.iloc[-1]
        ref = reference_end(m)
        lag = max(0, (ref - last.date).days)
        loc = np.flatnonzero(e.market.eq(m).to_numpy() & e.date.isin(rows.date).to_numpy())
        census.append({"market": m, "quote": TICKER[m], "tier": last.tier,
                       "dates_screened": [str(t.date()) for t in rows.date],
                       "scorable": int(rows.z.notna().sum()), "hits": len(loc),
                       "last_close_date": str(last.date.date()), "source": last.source,
                       "calendar_reference": str(ref.date()), "stale_by_calendar_days": lag,
                       "last_close_utc": last.close_utc.isoformat(),
                       "public_by_utc": last.available_utc.isoformat(),
                       "quote_age_hours_at_cut": val(last.age_hours)})
        for i in loc:
            row = e.iloc[i]
            prior = np.flatnonzero(resolved & (past_exit < row.close_utc) &
                                   e.market.eq(m).to_numpy() & e.sign.eq(row.sign).to_numpy()
                                   & e.basis.eq(row.basis).to_numpy())
            signals.append({"market": m, "quote": TICKER[m], "tier": row.tier,
                            "date": str(row.date.date()), "z": val(row.z), "band": row.band,
                            "clock_utc": row.close_utc.isoformat(), "public_by_utc": row.available_utc.isoformat(),
                            "last_close_date": str(last.date.date()), "stale_by_calendar_days": lag,
                            "source": row.source, "quote_age_hours_at_cut": val(row.age_hours),
                            "floor_used": bool(row.floor_used), "round_trip_N": val(row.cost),
                            "kind": tags(row), "nearest": nearest(e, i, prior, close, opening),
                            "ten_sessions_from_big_close": odds(e, i, prior, close, grid, resolved)})
    out = {"as_of": "2026-12-26", "latest_possible_session": ASOF,
           "scope": {"requested": len(CORE), "extra_indices": len(EXTRA), "screened": len(census)},
           "reading": [
               "Every big close in the last five observed sessions of each series, including stale and proxy histories.",
               "Estimate from the event close, not a residual probability from today. Positive N follows the move.",
               "Same market, sign and observation basis. Earlier cases must already have finished ten sessions.",
               "Wilson intervals describe case counts, not independence across overlapping windows.",
               "OHLC uses a continuous walk with pre-event N. Closes-only rows use a discrete walk and are not barrier quotes.",
               "Null means unobserved. Fixings, delayed releases and sparse FX are history, not executable marks.",
               "Calendar lag is measured in days from a local exchange or weekday proxy, not a valuation-day override."],
           "signals": sorted(signals, key=lambda q: (q["date"], q["market"]), reverse=True),
           "coverage": census}
    (OUT / "today.json").write_text(json.dumps(out, indent=2, allow_nan=False, ensure_ascii=False) + "\n")
    return out
