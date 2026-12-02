"""Query frequency of a directional or near-flat state for two chosen instruments."""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

import numpy as np
import pandas as pd

if __package__:
    from . import engine
else:
    import engine


STATES = ("down", "flat", "up")


def state_matches(z, state):
    if state == "down":
        return z < -engine.FLAT_Z
    if state == "up":
        return z > engine.FLAT_Z
    return np.abs(z) <= engine.FLAT_Z


def current_state(z):
    return next(state for state in STATES if state_matches(z, state))


def history_summary(dates, a_hits, b_hits):
    n = len(dates)
    a_count = int(a_hits.sum())
    b_count = int(b_hits.sum())
    both = int((a_hits & b_hits).sum())
    return {"first_end": engine.iso(dates[0]) if n else None,
            "last_end": engine.iso(dates[-1]) if n else None,
            "n": n, "a_count": a_count, "b_count": b_count, "joint_count": both,
            "a_pct": engine.rate(a_count, n), "b_pct": engine.rate(b_count, n),
            "joint_pct": engine.rate(both, n), "b_given_a_pct": engine.rate(both, a_count),
            "independent_pct": engine.rounded(100 * a_count * b_count / n**2) if n else None}


def query(raw_dir, sources, as_of, a, b, months, a_state, b_state):
    if a == b:
        raise ValueError("Select two distinct symbols.")
    with Path(sources).open(newline="", encoding="utf-8-sig") as f:
        roster = {r["symbol"]: r for r in csv.DictReader(f)}
    for sym in (a,b):
        if sym not in roster:
            raise ValueError(f"{sym} is absent from {sources}.")
    raw_dir = Path(raw_dir)
    left = engine.load_series(raw_dir, roster[a], as_of)
    right = engine.load_series(raw_dir, roster[b], as_of)
    empty = np.array([], dtype=bool)
    empty_summary = history_summary(np.array([], dtype=int), empty, empty)
    result = {"as_of": as_of, "a": a, "b": b, "months": months, "a_state": a_state,
              "b_state": b_state, "flat_abs_z_max": engine.FLAT_Z, "status": "missing_series",
              "current": None, "full": empty_summary, "recent_3y": empty_summary}
    if left is None or right is None:
        return result
    shared, li, ri = np.intersect1d(left.dates, right.dates, assume_unique=True, return_indices=True)
    result["status"] = "no_valid_window"
    if not len(shared):
        return result
    end_dates = pd.DatetimeIndex(shared.astype("datetime64[D]"))
    target = (end_dates - pd.DateOffset(months=months)).to_numpy("datetime64[D]").astype(int)
    start_idx = np.maximum(shared.searchsorted(target, side="right") - 1, 0)
    start_dates = shared[start_idx]
    aligned = ((start_dates <= target) & (target - start_dates <= engine.MAX_DATE_LAG)
               & (start_dates >= engine.STUDY_START))
    a_move, za, valid_a = engine.get_window(left, li[start_idx], li, months)
    b_move, zb, valid_b = engine.get_window(right, ri[start_idx], ri, months)
    valid = aligned & valid_a & valid_b
    if not valid.any():
        return result
    dates, starts, a_move, za, b_move, zb = (
        arr[valid] for arr in (shared, start_dates, a_move, za, b_move, zb))
    a_hits = state_matches(za, a_state)
    b_hits = state_matches(zb, b_state)
    cutoff = pd.Timestamp(as_of)
    age = (cutoff - pd.Timestamp(engine.iso(dates[-1]))).days
    result["status"] = ("insufficient_history" if len(dates) - 1 < engine.MIN_HIST else
                        "stale" if age > engine.MAX_DATE_LAG else "current")
    result["current"] = {"start":engine.iso(starts[-1]), "end":engine.iso(dates[-1]),
                         "age_days":age, "a_state":current_state(za[-1]), "b_state":current_state(zb[-1]),
                         "matches":bool(a_hits[-1] and b_hits[-1]), "move_a":engine.rounded(a_move[-1]),
                         "unit_a":left.unit, "move_b":engine.rounded(b_move[-1]), "unit_b":right.unit,
                         "z_a":engine.rounded(za[-1]), "z_b":engine.rounded(zb[-1])}
    historic = dates[:-1]
    recent_start = (cutoff - pd.DateOffset(years=3)).to_datetime64().astype("datetime64[D]").astype(int)
    recent = int(historic.searchsorted(recent_start))
    result["full"] = history_summary(historic, a_hits[:-1], b_hits[:-1])
    result["recent_3y"] = history_summary(historic[recent:], a_hits[recent:-1], b_hits[recent:-1])
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw", type=Path, required=True)
    parser.add_argument("--sources", type=Path, required=True)
    parser.add_argument("--as-of", required=True)
    parser.add_argument("--a", required=True)
    parser.add_argument("--b", required=True)
    parser.add_argument("--months", type=int, choices=engine.MONTHS, required=True)
    parser.add_argument("--a-state", choices=STATES, required=True)
    parser.add_argument("--b-state", choices=STATES, required=True)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    answer = query(args.raw, args.sources, args.as_of, args.a, args.b, args.months,
                   args.a_state, args.b_state)
    output = json.dumps(answer, indent=2, ensure_ascii=False, allow_nan=False) + "\n"
    if args.out:
        args.out.write_text(output, encoding="utf-8")
    else:
        print(output, end="")


if __name__ == "__main__":
    main()
