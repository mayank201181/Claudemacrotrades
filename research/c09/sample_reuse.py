"""Count reused clocks, episode calendars and matched records without changing any family.

Inputs are the public, signed discovery replays only. Equalities of date sets
and matched records use exact variable-length bytes. No price input required.
"""
from __future__ import annotations

import argparse
import io
from pathlib import Path

import numpy as np
import pandas as pd

from audit_archive import read_replay
from replay_blocks import EPISODE, N
from replay_full import FORMAT, HERE, check


def frame(name):
    return pd.read_csv(HERE / name)


def design():
    """Key by economic source and signed clock including the effective partition."""
    plan, menus, assets = map(frame, ("grid.csv.gz", "menus.csv", "targets.csv"))
    native = frame("signals.csv")
    signals = pd.concat([native, frame("common_signals.csv")], ignore_index=True)
    assert not signals.duplicated(["signal", "discovery_start"]).any()
    pair = signals[signals["transform"] == "d3"].merge(signals[signals["transform"] == "slope"],
        on=["series", "rule", "discovery_start"], validate="one_to_one")
    assert len(pair) == 645 and pair.clock_sha256_x.equals(pair.clock_sha256_y)
    original = native[native["transform"] == "d3"]
    assert len(original) == 335 and original.series.nunique() == 67

    labels, clocks = pd.factorize(pd.MultiIndex.from_frame(
        signals[["series", "discovery_start", "clock_sha256"]]))
    assert len(signals) == 5938 and len(clocks) == 5285
    lookup = np.full((len(native), 77), -1, np.int32)
    lookup[signals.signal, signals.discovery_start.str[:4].astype(int) - 1900] = labels

    # Apply the common partition start for each pair, state and menu slot.
    slots = np.full((menus.menu.max()+1, menus.slot.max()+1), -1, np.int16)
    slots[menus.menu, menus.slot] = menus.target
    ptr = np.repeat(np.arange(len(plan), dtype=np.int32), plan["size"].to_numpy())
    position = np.arange(N, dtype=np.int32)-plan.first_cell.to_numpy(np.int32)[ptr]
    target = slots[plan.menu.to_numpy()[ptr], position]
    assert (target >= 0).all()
    date = native.discovery_start.str[:4].astype(int).to_numpy()
    floor = np.maximum(date[plan.signal], np.where(plan.confirm >= 0, date[plan.confirm], 1900))
    floor = np.maximum(floor, np.where(plan.state.str.startswith("slope_"), 1976, 1900))
    home = np.where(assets.economy.eq("USA"), 1970, 1900)
    home[assets.instrument.isin(["US10Y", "US2Y"])] = 1976
    year = np.maximum(floor[ptr], home[target]) - 1900

    def leg(series, side):
        sig = series.to_numpy()[ptr]
        code = lookup[sig, year]
        assert ((sig < 0) | (code >= 0)).all()
        return np.where(sig < 0, 0, 1 + 2*code + (side.to_numpy()[ptr] == 1)).astype(np.int32)
    a, b = leg(plan.signal, plan.side), leg(plan.confirm, plan.side2)
    state, names = pd.factorize(plan.state)
    assert set(plan.window) == set(range(4)) and (state >= 0).all()
    # Mixed radix, preserving side when interchanging two members of a pair.
    key = np.minimum(a, b).astype(np.int64)*(2*len(clocks)+1) + np.maximum(a, b)
    key = ((key*4+plan.window.to_numpy()[ptr])*len(names)+state[ptr])*len(assets)+target
    assert key.min() >= 0
    _, first, clock = np.unique(key, return_index=True, return_inverse=True)
    forward = assets["mode"].eq("forward").to_numpy()
    up, down = np.flatnonzero(forward)[::2], np.flatnonzero(forward)[1::2]
    assert np.all(assets.sign.iloc[up] == 1) and np.all(assets.sign.iloc[down] == -1)
    assert (assets.iloc[up, 1:-1].fillna("").to_numpy() == assets.iloc[down, 1:-1].fillna("").to_numpy()).all()
    seq = target[forward[target]]
    assert np.all(seq[::2]+1 == seq[1::2]) and (assets.sign.to_numpy()[seq[::2]] == 1).all()
    return target, first, clock.astype(np.int32)


def identify(values, positions, result, prior):
    # Compare full byte strings of equal width. No truncation or hash bins.
    n = len(positions)
    keys = np.ascontiguousarray(values).view(np.dtype(f"V{values.nbytes//n}")).ravel()
    assert len(keys) == n
    unique, index = np.unique(keys, return_inverse=True)
    result[positions] = prior+index
    return prior + len(unique)


def dated(rows, tape, target):
    offset = np.r_[0, np.cumsum(rows["n"], dtype=np.int64)]
    assert len(tape) == offset[-1] and EPISODE.itemsize == 8
    calendar = np.full(len(rows), -1, dtype=np.int32)
    matched = calendar.copy()
    a = b = 0
    for n in range(1, int(rows["n"].max())+1):
        ids = np.flatnonzero(rows["n"] == n)
        if not len(ids):
            continue
        cases = tape[offset[ids, None] + np.arange(n)]
        days = cases["day"]
        assert np.all(days[:, 1:] > days[:, :-1]+270)
        a = identify(days, ids, calendar, a)
        # Each case contains the decision day, hit, selected count, positive
        # pool count and full pool size for its own month and phase.
        fields = np.empty((len(ids), 4*n+1), np.uint16)
        fields[:, 0] = target[ids]
        fields[:, 1:] = cases.view(np.uint16)
        b = identify(fields, ids, matched, b)
    return calendar, matched


def paired(rows, calendar):
    up, down = np.flatnonzero(rows["forward"]).reshape(-1, 2).T
    assert (down == up+1).all()
    assert np.array_equal(calendar[up], calendar[down])
    for name in ("n", "multi", "active", "pool", "rankable", "batch"):
        assert np.array_equal(rows[name][up], rows[name][down])
    gain = rows["hits"] - rows["expected"]
    eps = rows["n"] * 1.e-12
    positive = gain > eps
    yes = positive[up].astype(int) + positive[down]
    flat = (rows["n"][up].astype(int) - rows["hits"][up] - rows["hits"][down])
    expected_flats = rows["n"][up] - rows["expected"][up] - rows["expected"][down]
    assert flat.min() >= 0 and expected_flats.min() >= -1.e-12
    assert np.allclose(gain[up]+gain[down], expected_flats-flat, rtol=0, atol=1.e-12)
    complement = abs(gain[up]+gain[down]) <= eps[up]
    return up, yes, complement, positive


def evaluate(work):
    check(work / "research" / "c08" / "phase_changes.csv.gz")
    obs = read_replay(work, "observed", ["rows.bin"])
    blocks = read_replay(work, "blocks", ["episodes.bin"])
    assert not obs["sample"] and blocks["observed"] == obs["rows_sha256"]
    rows = np.memmap(work / "observed" / "rows.bin", mode="r", dtype=FORMAT)
    tape = np.memmap(work / "blocks" / "episodes.bin", mode="r", dtype=EPISODE)
    target, first, clock = design()
    print("Distinct clock definitions", len(first), flush=True)
    calendar, matched = dated(rows, tape, target)
    for v in (matched, rows["n"], rows["hits"], rows["expected"], rows["rankable"], rows["multi"]):
        assert np.array_equal(v, v[first[clock]])
    up, positives, opposite, lift = paired(rows, calendar)
    assert np.all(calendar[rows["n"] > 0] >= 0)
    rank = rows["rankable"] == 1
    measurable = (rows["n"] >= 2) & (rows["multi"] > 0)
    result = []

    def report(batch, question, mode, scope, ids, anchor=None):
        if not len(ids):
            return
        entry = dict(batch=batch, question=question, mode=mode, scope=scope, cells=len(ids),
                     positive=int(lift[ids].sum()))
        active = ids[rows["n"][ids] > 0]
        entry["calendars"] = len(np.unique(calendar[active]))
        for field, key, pick in [("clock", clock, ids), ("matched", matched, active)]:
            if anchor is not None:
                entry[field+"_same_as_anchor"] = int((key[pick] == key[anchor]).sum())
                pick = pick[key[pick] != key[anchor]]
            _, choice, inverse = np.unique(key[pick], return_index=True, return_inverse=True)
            eligible = pick[choice]
            assert np.array_equal(lift[pick], lift[eligible][inverse])
            entry[field+"_unique"] = len(eligible)
            entry[field+"_positive"] = int(lift[eligible].sum())
        if mode == "forward" and not question:
            idx = np.searchsorted(up, ids[::2])
            assert np.array_equal(ids[::2], up[idx]) and np.array_equal(ids[1::2], up[idx]+1)
            none, one, both = np.bincount(positives[idx], minlength=3)
            assert one+2*both == entry["positive"]
            entry.update(pairs=len(idx), neither=none, one=one, both=both,
                         opposite_lifts=int(opposite[idx].sum()) if scope != "attempted" else None)
        result.append(entry)

    labels = rows["forward"]
    for batch in range(17):
        base = np.arange(N, dtype=np.int32) if not batch else np.flatnonzero(rows["batch"] == batch)
        for mode, select in [("event", base[labels[base] == 0]), ("forward", base[labels[base] == 1]),
                             ("both", base)]:
            if not batch:
                report(batch, "", mode, "attempted", select)
                report(batch, "", mode, "measured", select[measurable[select]])
            report(batch, "", mode, "rankable", select[rank[select]])
    for q, group in frame("neighbour_cells.csv").groupby("id"):
        idx = group.loc[group.anchor, "cell"].item()
        use = group.loc[~group.anchor & group.measurable, "cell"].to_numpy()
        report("", q, "forward" if labels[idx] else "event", "neighbours", use, idx)
    return pd.DataFrame(result)


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run without Python optimization flags")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work", type=Path, required=True)
    parser.add_argument("--write", action="store_true")
    opts = parser.parse_args()
    path = HERE / "sample_reuse.csv"
    table = evaluate(opts.work)
    buffer = io.StringIO()
    table.to_csv(buffer, index=False, float_format="%.0f", lineterminator="\n")
    if opts.write:
        path.write_text(buffer.getvalue())
    else:
        assert buffer.getvalue() == path.read_text()
    print(len(table), "summaries")
