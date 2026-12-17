"""Measure the realized support of the two frozen circular nulls, without new draws.

Uses only discovery inputs and signed replays. No held data are read.
"""
from __future__ import annotations

import argparse
import gzip
from hashlib import sha256
import json
from pathlib import Path

import numpy as np
import pandas as pd

from audit_archive import read_replay
from record_identity import verify
from replay_full import HERE, FORMAT, digest
from replay_null import RECORD
from replay_selection import displacement, sign

DRAWS = 1000
SLOTS = 24


def offsets(stage, source, n):
    key = "A1" if stage == "A1" else "Bshift"
    seed = sha256(f"20261217|C09|{key}|{source}".encode()).digest()[:8]
    stream = np.random.default_rng(int.from_bytes(seed, "little"))
    if n < 2:
        return np.zeros(DRAWS, dtype=int)
    options = np.arange(SLOTS, n-SLOTS+1) if n >= 2*SLOTS else np.arange(SLOTS, SLOTS+n)
    options = options[options % n > 0] % n
    if stage == "A1":
        return stream.choice(options, size=DRAWS)
    return options[np.floor(stream.uniform(size=DRAWS)*len(options)).astype(int)]


def month(dates):
    return dates//10000*12 + dates//100%100


def movement(dates, signs, freq):
    """Count pairs separated by less than 24 month labels, including wraparound.

    At distance d in the sorted clock, assignment from earlier to later
    occurs on roll d. The reverse assignment occurs on roll n-d.
    """
    n = len(dates)
    assert (np.diff(dates) >= 0).all()
    cuts = np.searchsorted(dates, dates+SLOTS, side="left") - np.arange(n)
    close = live = 0
    flags = np.zeros(n, dtype=np.uint8)
    for gap in range(1, int(cuts.max(initial=0))):
        before, after = int(freq[gap]), int(freq[n-gap])
        if before+after:
            short = dates[gap:]-dates[:-gap] < SLOTS
            close += int(short.sum())*(before+after)
            live += before*np.count_nonzero(signs[:-gap][short])
            live += after*np.count_nonzero(signs[gap:][short])
            for k, values in ((gap, signs[:-gap]), (n-gap, signs[gap:])):
                if (values[short] == 1).any():
                    flags[k] |= 1
                if (values[short] == -1).any():
                    flags[k] |= 2
    return close, live, flags


def describe(ref, issues, signs, roll):
    n = len(signs)
    row = dict(n=n, turns=np.count_nonzero(signs), policy="standard" if n >= 48 else "short" if n > 1 else "fixed",
               choices=max(0, n-47 if n >= 48 else n-1), offsets=0, patterns=0, min_gap=None,
               min_reference=None, min_publication=None, sub24_months=0, sub24_turns=0, most_used=0)
    assert len(ref) == len(issues) == n and len(roll) == DRAWS
    assert (np.diff(ref) > 0).all() and (np.diff(issues) > 0).all()
    if n < 2:
        assert not roll.any()
        return row, np.zeros(DRAWS, np.int16), np.zeros(DRAWS, np.uint8)
    assert roll.min() >= 1 and roll.max() < n
    hist = np.bincount(roll, minlength=n)
    gap = int(min(roll.min(), n-roll.max()))
    # Equal circular strings can occur at different offsets for periodic inputs.
    raw = signs.astype(np.int8).tobytes()
    cycle = (raw+raw).find(raw, 1)
    assert 0 < cycle <= n and n % cycle == 0
    ref, issues = month(ref), month(issues)
    assert (np.diff(ref) > 0).all()
    close, active, flags = movement(issues, signs, hist)
    row.update(offsets=np.count_nonzero(hist), patterns=len(np.unique(roll % cycle)), min_gap=gap,
               min_reference=(ref[gap:]-ref[:-gap]).min(), min_publication=(issues[gap:]-issues[:-gap]).min(),
               sub24_months=close, sub24_turns=active, most_used=hist.max())
    assert row["choices"] >= row["offsets"] >= row["patterns"] and close >= active
    if n >= 48:
        assert row["min_reference"] >= gap >= SLOTS
    return row, roll % cycle, flags[roll]


def original(c08):
    name = "lead_calendar.csv.gz"
    assert digest(c08/name) == json.loads((HERE/"manifest.json").read_bytes())["c08_sha256"][name]
    first = json.loads((HERE/"primary_receipt.json").read_bytes())["sha256"]
    assert digest(HERE/"null_top3.csv") == first["null_top3.csv"]
    a1 = pd.read_csv(c08/name)
    for label in ("month", "available"):
        a1[label] = a1[label].str.replace("-", "", regex=False).astype(int)
    leaders = pd.read_csv(HERE/"null_top3.csv")
    selections = [v.split("|") for v in leaders[["key_1", "key_2", "key_3"]].to_numpy().flat]
    out, patterns, flags = [], [], []
    for tag, group in a1.groupby("series"):
        n = len(group)
        roll = offsets("A1", tag, n)
        assert np.array_equal(roll, displacement(tag, n)[1:] % n)
        row, codes, live = describe(group.month.to_numpy(), group.available.to_numpy(),
                                    group.direction.to_numpy(), roll)
        patterns.append(codes)
        flags.append(live)
        out.append(dict(stage="A1", series=tag, signal=-1, start=0, **row))
    df = pd.DataFrame(out)
    assert len(df) == 154 and (df.n < 48).sum() == 63
    lookup = dict(zip(df.series, df.index))
    index = np.array([lookup[v[0]] for v in selections])
    side = np.array([sign(v[1:]) for v in selections])
    ids = {"PMI_USA": "L1", "curve2": "L2", "IP_USA": "L3"}
    index_pair = [index, np.full_like(index, -1), side, np.zeros_like(side)]
    return check_leaders(df, np.array(patterns), np.array(flags), index_pair,
                         "A1", {lookup[name]: [key] for name, key in ids.items()})


def tapes(work):
    """Recover every shift on each signal and partition from the signed stream."""
    native = pd.read_csv(HERE/"signals.csv")
    metadata = pd.concat([native, pd.read_csv(HERE/"common_signals.csv")], ignore_index=True)
    dates = pd.read_csv(HERE/"discovery_clocks.csv.gz")
    dates["year"] = native.discovery_start.str[:4].astype(int).to_numpy()[dates.signal]
    all_clocks = pd.concat([dates, pd.read_csv(HERE/"common_clocks.csv.gz")], ignore_index=True)
    groups = all_clocks.groupby(["signal","year"], sort=False).indices
    refs, issues, signs = [all_clocks[k].to_numpy() for k in ("month", "available", "direction")]
    keys, code = np.unique(issues, return_inverse=True)
    day = pd.to_datetime(keys.astype(str), format="%Y%m%d").to_numpy(dtype="datetime64[D]").astype(int)[code]
    out, patterns, flags = [], [], []
    with (work/"binary"/"inputs.bin").open("rb") as file:
        header = np.fromfile(file, dtype="<i4", count=17)
        assert header[0] == 20261217 and header[1] == DRAWS and header[-1] == len(metadata)
        for s in metadata.itertuples(index=False):
            sig, year, n = map(int, np.fromfile(file, dtype="<i4", count=3))
            assert (sig, year, n) == (s.signal, int(s.discovery_start[:4]), s.n)
            ix = groups.get((sig, year), [])
            assert len(ix) == n
            rows = np.fromfile(file, dtype="<i4", count=2*n).reshape(n, 2)
            assert np.array_equal(rows[:,0], day[ix]) and np.array_equal(rows[:,1], signs[ix])
            shifted = np.fromfile(file, dtype="<i4", count=DRAWS+1)
            roll = offsets("B", s.series, n)
            assert not shifted[0] and np.array_equal(roll, shifted[1:])
            row, codes, live = describe(refs[ix], issues[ix], signs[ix], roll)
            patterns.append(codes)
            flags.append(live)
            out.append(dict(stage="B", series=s.series, signal=sig, start=year, **row))
    return pd.DataFrame(out), np.array(patterns), np.array(flags)


def index_tapes(df):
    """Associate each discovery cell with the effective clock on each leg."""
    plan = pd.read_csv(HERE/"grid.csv.gz")
    asset = pd.read_csv(HERE/"targets.csv")
    menus = pd.read_csv(HERE/"menus.csv")
    slots = np.full((menus.menu.max()+1, menus.slot.max()+1), -1, np.int16)
    slots[menus.menu, menus.slot] = menus.target
    ptr = np.repeat(np.arange(len(plan), dtype=np.int32), plan["size"].to_numpy())
    slot = np.arange(len(ptr), dtype=np.int32)-plan.first_cell.to_numpy(np.int32)[ptr]
    target = slots[plan.menu.to_numpy()[ptr], slot]
    assert (target >= 0).all()
    start = np.where(asset.economy.ne("USA"), 1900, np.where(asset.instrument.isin(["US2Y", "US10Y"]), 1976, 1970))
    low = df.groupby("signal").start.min().to_numpy()
    floor = np.maximum(low[plan.signal], np.where(plan.confirm >= 0, low[plan.confirm], 1900))
    state = np.where(plan.state.str.startswith("slope_"), 1976, np.where(plan.state.ne("all"), 1970, 1900))
    floor = np.maximum(floor, state)
    year = np.maximum(floor[ptr], start[target])
    idx = np.full((len(low)+1, 77), -1, np.int16)
    idx[df.signal, df.start-1900] = np.arange(len(df))

    def leg(vec):
        key = vec.to_numpy()[ptr]
        outcome = idx[key, year-1900]
        assert np.array_equal(outcome >= 0, key >= 0)
        return outcome
    return leg(plan.signal), leg(plan.confirm), plan.side.to_numpy("i1")[ptr], plan.side2.to_numpy("i1")[ptr]


def check_leaders(df, patterns, flags, index, stage, labels):
    """Check both legs of each actual top-three selection against its own draw."""
    a, b, u, v = index
    draws = np.repeat(np.arange(DRAWS), 3)
    assert len(a) == len(b) == len(u) == len(v) == len(draws)
    counts = np.zeros(len(df), int)
    used = np.zeros(len(df), int)
    affected = np.zeros(len(draws), bool)
    for idx, side in ((a, u), (b, v)):
        on = idx >= 0
        assert np.isin(side[on], [-1, 1]).all()
        ok = (flags[idx[on], draws[on]] & np.where(side[on] == 1, 1, 2)) != 0
        counts += np.bincount(idx[on], minlength=len(df))
        used += np.bincount(idx[on][ok], minlength=len(df))
        affected[on] |= ok
    df["leaders"] = counts
    df["leaders_sub24"] = used
    df["questions"] = ["|".join(labels.get(k, [])) for k in range(len(df))]
    # The signed calendar of a full null is the ordered vector of its tape patterns.
    # Two rolls on a tape give the same calendar iff equal modulo its fundamental period.
    assert distinct(patterns) == DRAWS
    assert not df.loc[df.n < 48, "leaders"].any()
    by_rank = affected.reshape(-1, 3).sum(axis=0)
    assert np.array_equal(by_rank, [0, 0, 2] if stage == "A1" else [0, 0, 0])
    print(stage, "top-three placements with a sub-24 publication month gap by rank", by_rank)
    return df


def distinct(patterns):
    vector = np.ascontiguousarray(np.asarray(patterns, dtype="<i2").T)
    return len(np.unique(vector.view(np.dtype((np.void, vector.shape[1]*2)))))


def analysis(work, df, patterns, flags):
    a, b, side, confirm = index_tapes(df)
    obs = np.memmap(work/"observed"/"rows.bin", dtype=FORMAT, mode="r")
    read_replay(work, "null", ["per_cell.bin"])
    null = np.memmap(work/"null"/"per_cell.bin", dtype=RECORD, mode="r")
    assert len(obs) == len(null) == len(a) == 11350976
    assert obs["rankable"].sum() == 4308964 and null["rot_n"].sum() == 4276146204
    leaders = pd.read_csv(HERE/"null_top3_b.csv")[["cell_1", "cell_2", "cell_3"]].to_numpy()[1:].ravel()
    receipt = json.loads((HERE/"shortlist_receipt.json").read_bytes())["sha256"]
    assert digest(HERE/"shortlist.csv") == receipt["shortlist.csv"]
    ids = pd.read_csv(HERE/"shortlist.csv")
    labels = {}
    groups = []
    for r in ids.itertuples(index=False):
        i = r.cell
        assert df.signal.iloc[a[i]] == r.signal and (df.signal.iloc[b[i]] if b[i] >= 0 else -1) == r.confirm
        assert (r.side, r.side2) == (side[i], confirm[i])
        pair = [k for k in (a[i], b[i]) if k >= 0]
        for k in pair:
            labels.setdefault(k, []).append(r.id)
        groups.append(distinct(patterns[pair]))
    assert len(groups) == 20 and (min(groups), max(groups)) == (382, 999)
    print("Distinct signed calendars by discovery rank", groups)

    def counts(ix):
        extra = b[ix]
        return np.bincount(a[ix], minlength=len(df)) + np.bincount(extra[extra >= 0], minlength=len(df))

    df["cells"] = counts(slice(None))
    df["cells_with_episodes"] = counts(obs["n"] > 0)
    df["rankable"] = counts(obs["rankable"] > 0)
    df["ever_rankable_shifted"] = counts(null["rot_n"] > 0)
    assert df.cells.min() > 0
    # Count a paired cell only once if it contains two affected clocks.
    def involved(rule):
        key = np.r_[np.array(rule), False]
        return key[a] | key[b]

    short = involved(df.n < 48)
    assert short.sum() == 964664 and np.count_nonzero(obs["n"][short]) == 616816
    assert not obs["rankable"][short].any() and not null["rot_n"][short].any()
    assert not short[leaders].any() and not short[ids.cell].any()
    same = involved((df.patterns == 1) & (df.turns == 0)) & (obs["rankable"] > 0)
    assert same.sum() == 12502 and not obs["hits"][same].any()
    assert not obs["expected"][same].any() and not obs["forward"][same].any()
    assert not same[leaders].any() and not same[ids.cell].any()
    return check_leaders(df, patterns, flags, [v[leaders] for v in (a, b, side, confirm)], "B", labels)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work", required=True, type=Path, help="Full discovery replay directory")
    parser.add_argument("--write", action="store_true", help="Write the CSV instead of comparing")
    args = parser.parse_args()
    if not __debug__:
        raise SystemExit("Enable assertions to verify the frozen inputs")
    verify(args.work)
    a = original(args.work/"research"/"c08")
    b = analysis(args.work, *tapes(args.work))
    both = pd.concat([a, b], ignore_index=True)
    for col in both.select_dtypes(include="number"):
        both[col] = both[col].astype("Int64")
    path = HERE/"shift_audit.csv.gz"
    data = both.to_csv(index=False, lineterminator="\n").encode()
    if args.write:
        path.write_bytes(gzip.compress(data, mtime=0))
    else:
        assert gzip.decompress(path.read_bytes()) == data
    print("All 1,000 joint displacements are distinct in each selection test.")
    print(both[both.n >= 48].groupby("stage")[["n", "turns", "sub24_months", "sub24_turns"]].sum())


if __name__ == "__main__":
    main()
