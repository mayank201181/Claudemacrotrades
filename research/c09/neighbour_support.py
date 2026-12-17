"""Describe the frozen B neighbourhoods. Reuses the public-data discovery replay.

Reconstructs the same 23 groups and prints member-level support. No new triggers,
target outcomes, ranks, grades or transfer comparisons are computed here.
"""
from __future__ import annotations

import argparse
from collections import defaultdict
import csv
from hashlib import sha256
from pathlib import Path
import json

import numpy as np
import pandas as pd

from replay_blocks import EPISODE
from replay_full import FORMAT, HERE, digest

ANCHORS = {"L1": 45691, "L2": 92478, "L3": 328}
WINDOWS = ("30-180", "30-270", "60-365", "90-450")


def read(name):
    with (HERE/(name+".csv")).open(newline="") as f:
        return list(csv.DictReader(f))


def groups(members):
    """Keep each (series, side) pair intact if the two sources swap order."""
    signals = read("signals")
    targets = read("targets")
    menus = defaultdict(list)
    for r in read("menus"):
        bucket = menus[int(r["menu"])]
        assert int(r["slot"]) == len(bucket)
        bucket.append(targets[int(r["target"])])
    plan = pd.read_csv(HERE / "grid.csv.gz")
    first = plan.first_cell.to_numpy()

    def source(q):
        legs = [(signals[q.signal]["series"], q.side)]
        if q.confirm >= 0:
            legs.append((signals[q.confirm]["series"], q.side2))
        return tuple(sorted(legs)), q.state

    def asset(r):
        family = r["family"].rstrip("0123456789")
        return r["economy"], r["mode"], family, r["instrument"], r["event"], r["sign"]

    keep = defaultdict(dict)
    for key, cell in members.items():
        q = plan.iloc[first.searchsorted(cell, side="right")-1]
        target = menus[q.menu][cell-q.first_cell]
        assert asset(target) not in keep[source(q)]
        keep[source(q)][asset(target)] = key
    result = defaultdict(list)
    for q in plan.itertuples(index=False):
        match = keep.get(source(q))
        if not match:
            continue
        for slot, target in enumerate(menus[q.menu]):
            key = match.get(asset(target))
            if not key:
                continue
            cell = q.first_cell+slot
            sig = signals[q.signal]
            other = signals[q.confirm] if q.confirm >= 0 else {}
            result[key].append(dict(id=key, cell=cell, anchor=cell == members[key],
                signal=q.signal, transform=sig["transform"], rule=sig["rule"],
                confirm=q.confirm, second_transform=other.get("transform", ""),
                second_rule=other.get("rule", ""), window=WINDOWS[q.window],
                target=target["instrument"], horizon=int(target["horizon"]),
                family=target["family"]))
    assert set(result) == set(members)
    return result


def support(work):
    proof = json.loads((HERE / "archive_audit.json").read_text())
    observations = work / "observed" / "rows.bin"
    tape = work / "blocks" / "episodes.bin"
    assert digest(observations) == proof["observed_digest"]
    assert digest(tape) == proof["bootstrap_replay"]["sha256"]["episodes.bin"]
    cells = np.memmap(observations, mode="r", dtype=FORMAT)
    panel = np.memmap(tape, mode="r", dtype=EPISODE)
    offsets = np.r_[0, np.cumsum(cells["n"], dtype=np.int64)]
    assert len(cells) == proof["cells"] and offsets[-1] == len(panel)
    ordered = read("odds_map")
    keys = {**ANCHORS, **{q["id"]: int(q["cell"]) for q in ordered}}
    screens = groups(keys)
    result = []
    for key, anchor in keys.items():
        original = frozenset(panel[offsets[anchor]:offsets[anchor+1]]["day"].tolist())
        assert len(original) == cells[anchor]["n"]
        for r in screens[key]:
            i = r["cell"]
            row = cells[i]
            dates = panel[offsets[i]:offsets[i+1]]["day"]
            overlap = len(original.intersection(dates.tolist()))
            n = int(row["n"])
            assert len(set(dates.tolist())) == n
            rate = row["hits"]/n if n else np.nan
            matched = row["expected"]/n if n else np.nan
            result.append(dict(**r, n=n, multiyear=int(row["multi"]), hits=int(row["hits"]),
                hit_rate=rate, matched=matched, lift_pp=100*(rate-matched),
                measurable=n >= 2 and row["multi"] > 0, rankable=bool(row["rankable"]),
                positive=bool(n and rate-matched > 1e-12), overlap_dates=overlap,
                union_dates=n+len(original)-overlap, date_jaccard=overlap/(n+len(original)-overlap),
                calendar_sha256=sha256(dates.astype("<u2").tobytes()).hexdigest()))
    return pd.DataFrame(result)


def summarize(data):
    public = {q["id"]: q for q in read("shortlist")}
    events = {q["lead"]: q for q in read("anchor_neighbours") if q["dimension"] == "all"}
    summaries = []
    for key, rows in data.groupby("id", sort=False):
        a = rows[rows.anchor]
        assert len(a) == 1
        selected = a.iloc[0]
        nearby = rows[~rows.anchor & rows.measurable]
        strong = nearby[nearby.rankable]
        if key in ANCHORS:
            check = events[key]
            assert len(nearby)+1 == int(check["measured"])
            assert nearby.positive.sum()+1 == int(check["measured_n_positive"])
        else:
            check = public[key]
            assert int(check["n_episodes"]) == selected.n and int(check["hits"]) == selected.hits
            assert abs(float(check["lift_pp"])-selected.lift_pp) < 1e-10
            assert (len(nearby), nearby.positive.sum()) == (int(check["neighbours"]), int(check["agree"]))
            assert (len(strong), strong.positive.sum()) == (int(check["rankable_neighbours"]),
                                                          int(check["rankable_agree"]))
        fixed = nearby[(nearby.signal == selected.signal) & (nearby.confirm == selected.confirm)]
        other = nearby[~nearby.index.isin(fixed.index)]
        splits = {}
        for horizon in (21, 63, 126):
            sub = nearby[nearby.horizon == horizon]
            if len(sub):
                splits[f"h{horizon}_median_pp"] = sub.lift_pp.median()
                splits[f"h{horizon}_positive"] = sub.positive.sum()
                splits[f"h{horizon}_n"] = len(sub)
        summaries.append(dict(id=key, cell=selected.cell, selected_lift_pp=selected.lift_pp,
             neighbours=len(nearby), positive=nearby.positive.sum(),
             rankable=len(strong), rankable_positive=strong.positive.sum(),
             fixed_filter=len(fixed), fixed_positive=fixed.positive.sum(),
             other_filter=len(other), other_positive=other.positive.sum(),
             distinct_filters=len(rows[rows.measurable][["signal", "confirm"]].drop_duplicates()),
             distinct_neighbour_calendars=nearby.calendar_sha256.nunique(),
             identical_to_selected=(nearby.calendar_sha256 == selected.calendar_sha256).sum(),
             median_date_jaccard=nearby.date_jaccard.median(),
             p25_pp=nearby.lift_pp.quantile(.25), median_pp=nearby.lift_pp.median(),
             p75_pp=nearby.lift_pp.quantile(.75), **splits))
    return pd.DataFrame(summaries)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work", type=Path, required=True)
    args = parser.parse_args()
    rows = support(args.work)
    summary = summarize(rows)
    summary.to_csv(HERE / "neighbour_support.csv", index=False, float_format="%.12g")
    rows.to_csv(HERE / "neighbour_cells.csv", index=False, float_format="%.12g")
    print(len(rows), "published rows,", len(summary), "fixed groups")
