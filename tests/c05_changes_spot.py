"""Offline event replay over a public TL1 subset, using C05 E1, E3, E5 and E7.

Run from an integrated checkout with the research/c05 acquired inputs:
PYTHONPATH=. python tests/c05_changes_spot.py CACHE_DIR SNAPSHOT_DIR
Historical slices test event wiring. They are not as-published price vintages.
Only counts are printed.
"""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import UTC, datetime, time
import json
from pathlib import Path

import pandas as pd

from scripts import freshness
from scripts.trendlabels import breadth, changes, divergence, ta_metrics as metrics, ta_summary
from technicals import comparisons, feeds


def crossed(prior, now):
    def bucket(x):
        if x is None:
            return None
        return 1 if x >= 95 else -1 if x <= 5 else 0
    return bool(bucket(now) and bucket(prior) is not None and bucket(prior) != bucket(now))


def consecutive(row, state):
    name = row["asset"]
    old, cur = state[name][-2:]
    calendar = "FX" if row["cls"] in metrics.FX else metrics.calendar_for(name)
    return (freshness.is_session(calendar, cur["date"])
            and old["date"] == freshness.prior_close(cur["date"], calendar, "daily"))


def expected(rows, state, frames):
    events = set()
    for row in rows:
        name = row["asset"]
        f = frames[name]
        old, cur = state[name][-2:]
        window = f.loc[f.index[-1] - pd.Timedelta(weeks=52):]
        closing = window[["high", "low"]].isna().any().any()
        for field, fn in (("high", max), ("low", min)):
            x = window["close" if closing else field]
            if fn(x.iloc[:-1]) != fn(x):
                events.add((name, "new_"+field, None))
        if not consecutive(row, state):
            continue
        for key in ("primary", "short"):
            if old[key] and old[key] == -cur[key]:
                events.add((name, key+"_flip", None))
        if old["mom"] != cur["mom"] and cur["mom"] * cur["short"] == -2:
            events.add((name, "momentum_turn", None))
        for length, value in row["extension"].items():
            if crossed(value["prior_pct"], value["pct"]):
                events.add((name, "extension", length))
        if row.get("confluence") and abs(row["confluence"]["change_1"]) > 1:
            events.add((name, "confluence", None))
        d = row["divergence"] or {}
        for horizon in ("1d", "5d"):
            leg = d.get(horizon)
            if leg and leg["flag"]:
                events.add((name, "divergence", horizon))
    return events


def run(cache, snapshots, count):
    release = json.loads((snapshots / "trend-data/labels.json").read_text())
    now = datetime.fromisoformat(release["generated_utc"])
    all_frames = {}
    groups = {}
    inventory = feeds.assets()
    for path in sorted((cache / "tl1").glob("*.csv")):
        name = path.stem
        f = pd.read_csv(path, index_col="date", parse_dates=["date"], float_precision="round_trip")
        key = metrics.TECH_ID.get(name, name)
        category = inventory[key][0]
        if category == "Rates":
            f *= 100
        all_frames[name] = f
        groups[name] = metrics.group(key, category)
    all_states = {s: metrics.states_for(s, groups[s], f) for s, f in all_frames.items()}
    all_ext = {s: {str(n): metrics.extension(f, n) for n in (20, 100, 200)} for s, f in all_frames.items()}
    counts = Counter()
    last = all_frames["EURUSD"].index[-count:]
    for d in last:
        stamp = min(datetime.combine(d.date(), time.max, UTC), now).isoformat()
        frames = {s: f.loc[:d] for s, f in all_frames.items()}
        states = {s: [x for x in rows if x["date"] <= d.date()] for s, rows in all_states.items()}
        behind = {s: int(f.index[-1] != d) for s, f in frames.items()}
        b = breadth.build_breadth(frames, groups, stamp, states=states, behind=behind)["breadth"]
        selected = {s: groups[s] for s in ("GBPUSD", "EURUSD", "USDCAD", "AUDJPY", "USDJPY", "NDX")}
        div = divergence.build_divergence(frames, selected, stamp, behind=behind)
        rows = []
        for name, frame in frames.items():
            if behind[name]:
                continue
            clock = dict(as_of=stamp, last_bar_date=d.date().isoformat(), sessions_behind=0)
            row = dict(**clock, asset=name, cls=groups[name], technical_id=metrics.TECH_ID.get(name, name),
                       status="fresh", range52=metrics.year_range(frame), extension={}, divergence=div.get(name))
            for key, series in all_ext[name].items():
                ext = series.loc[:d]
                row["extension"][key] = dict(atr=float(ext.iloc[-1]), pct=metrics.rank(ext)[0],
                                             prior_pct=metrics.rank(ext.iloc[:-1])[0])
            if name in ("EURUSD", "SPX"):
                c = comparisons.study_comparison(frame, "D")
                row["confluence"] = dict(**clock, matched=True, net=c["net"], change_1=c["change_1"],
                                         prior_date=c["prior_date"])
            rows.append(row)
        want = expected(rows, states, frames)
        for cls, aggregate in b.items():
            cohort = [r for r in rows if r["cls"] == cls]
            if any(not consecutive(r, states)
                   or states[r["asset"]][-2]["date"].isoformat() != aggregate["prior_date"] for r in cohort):
                continue
            for key in ("primary_up", "short_up", "turned_week"):
                m = aggregate[key]
                if (not aggregate["partial"] and not m["prior_partial"] and m["n"] == aggregate["n_members"]
                        and crossed(m["prior_pct5y"], m["pct5y"])):
                    want.add((cls, "breadth", key))
        result = changes.build_changes(dict(as_of=stamp, rows=rows, breadth=b), states)
        ta_summary.guard(result)
        got = {(e["asset"] or e["cls"], e["kind"], e["measure"]) for e in result}
        assert got == want and len(got) == len(result), (d.date(), got ^ want)
        assert all(e["last_bar_date"] == d.date().isoformat() and e["as_of"] == stamp
                   and not e["sessions_behind"] and e["rank"] == i for i, e in enumerate(result, 1))
        assert len(changes.changes_text(result).encode()) <= 2000
        counts.update(e["kind"] for e in result)
    if count >= 60:
        assert set(counts) == set(changes.PRIORITY), counts
    print(json.dumps(dict(sessions=len(last), assets=len(groups), event_checks=counts), sort_keys=True))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("cache", type=Path)
    p.add_argument("snapshots", type=Path)
    p.add_argument("--count", type=int, default=60)
    args = p.parse_args()
    run(args.cache, args.snapshots, args.count)
