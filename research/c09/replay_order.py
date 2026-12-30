"""Independent C09 discovery-order audit. Does not read the proposed shortlist.

Only the unadjusted statistics and correction inputs come from the production
sweep. Rebuild neighbours, all utility factors and the actual month overlaps
from the frozen panels. The audit never loads a transfer or current-state file.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import csv
from datetime import date, datetime, timezone
import gzip
import hashlib
import json
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd

from replay_full import check, digest
from replay_full_audit import REFERENCE
from replicate_b import (HERE, load, match_months, previous_turns, prospective, questions)

TOL = 1e-12
DUPLICATE = {"PMI_FF_USA": "PMI_USA", "ORDERS_HISTORY_USA": "ORDERS_USA",
             "EMPLOYMENT_HISTORY_USA": "EMPLOYMENT_USA"}


def cap_key(series):
    """Apply source aliases for caps only. Each joint history keeps its identity."""
    name = DUPLICATE.get(series, series)
    if name == "curve2":
        return "curve"
    for group in ("IP", "CLI", "BCI", "PMI", "curve", "pw_exp", "pw_imp", "indeed"):
        if name.startswith(group + "_"):
            return group
    return name


def stamp():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def all_forward():
    """Expand only the menu slots for prospective comparisons, in ascending ID order."""
    grid = pd.read_csv(HERE / "grid.csv.gz")
    signals = pd.read_csv(HERE / "signals.csv").set_index("signal").sort_index()
    targets = pd.read_csv(HERE / "targets.csv").set_index("target").sort_index()
    menus = pd.read_csv(HERE / "menus.csv")
    options = np.full((menus.menu.max()+1, menus.slot.max()+1), -1, np.int16)
    options[menus.menu, menus.slot] = menus.target
    modes = targets["mode"].to_numpy() == "forward"
    assert menus.assign(forward=modes[menus.target]).groupby("menu").forward.nunique().max() == 1
    exposures = grid.loc[modes[options[grid.menu, 0]]].reset_index(drop=True)
    lengths = exposures["size"].to_numpy(np.int32)
    ptr = np.repeat(np.arange(len(exposures), dtype=np.int32), lengths)
    slots = np.arange(len(ptr), dtype=np.int32) - (np.cumsum(lengths, dtype=np.int32)-lengths)[ptr]
    ids = exposures.first_cell.to_numpy(np.int32)[ptr] + slots
    targets_per_cell = options[exposures.menu.to_numpy(np.int16)[ptr], slots]
    assert (targets_per_cell >= 0).all() and modes[targets_per_cell].all()
    assert (ids[1:] > ids[:-1]).all() and len(ids) == 9_304_464
    return exposures, ptr, ids, targets_per_cell, signals, targets


def by_source(exposures, signals):
    # A neighbourhood keeps each economic series and orientation together when
    # the two indicators change order. Series aliases are handled only at lock.
    source, names = pd.factorize(signals.series, sort=True)
    i = exposures.signal.to_numpy()
    j = exposures.confirm.to_numpy()
    one = 1 + 2 * source[i] + (exposures.side.to_numpy() == 1)
    two = np.where(j == -1, 0, 1 + 2 * source[j] + (exposures.side2.to_numpy() == 1))
    pair = np.minimum(one, two) * (2*len(names)+1) + np.maximum(one, two)
    states, state_names = pd.factorize(exposures.state, sort=True)
    key = pair*len(state_names) + states
    return np.unique(key, return_inverse=True)[1].astype(np.int32)


def neighbour_groups(exposures, signals, targets, ptr, target):
    base = by_source(exposures, signals)
    # Instrument names are unique to an economy on the prospective side.
    forward = targets[targets["mode"] == "forward"]
    assert forward.groupby("instrument").economy.nunique().max() == 1
    tickers, unique = pd.factorize(targets.instrument, sort=True)
    directed = tickers * 2 + (targets.sign.to_numpy() > 0)
    key = base[ptr]*(2*len(unique)) + directed.astype(np.int32)[target]
    # Re-factorise the observed combinations to keep memory independent of
    # unoffered products of domestic and overseas markets.
    return np.unique(key, return_inverse=True)[1].astype(np.int32)


def read_inputs(work, ids, total):
    """Stream the fixed-width unadjusted inputs and take only correction fields."""
    directory = work / "discovery"
    adj = np.load(directory / "adjusted.npy", mmap_mode="r")
    assert len(adj) == total and adj.dtype.names[:3] == ("q", "deflated", "select_ex")
    assert adj.dtype.names[-1] == "rw_ex"
    values = np.empty(len(ids), dtype=[("n", "<i2"), ("multi", "<i2"), ("gain", "<f8"),
                                      ("era_pos", "u1"), ("q", "<f8"), ("select", "<f8"),
                                      ("rw", "<f8")])
    with (directory / "universe.bin").open("rb") as stream:
        for pos in range(0, total, 131072):
            end = min(total, pos+131072)
            panel = np.fromfile(stream, dtype=REFERENCE, count=end-pos)
            a, b = np.searchsorted(ids, [pos, end])
            idx = ids[a:b]
            stats = panel[idx-pos]
            batch = values[a:b]
            assert (stats["n"] < 256).all() and (stats["multi"] <= stats["n"]).all()
            batch["n"] = stats["n"]
            batch["multi"] = stats["multi"]
            batch["gain"] = stats["hits"] - stats["expected"]
            batch["era_pos"] = stats["era_pos"]
            batch["q"] = np.nan_to_num(adj["q"][idx], nan=1.)
            batch["select"] = (1.+adj["select_ex"][idx]) / 1001
            batch["rw"] = (1.+adj["rw_ex"][idx]) / 2001
        assert not stream.read(1)
    return values


def interpretation(grid, signals):
    single = np.where(signals.origin.eq("joint"), .75,
                      np.where(signals["transform"].eq("level") &
                               signals.rule.isin(("50", "mean", "C08")), 1., .9))
    first = single[grid.signal]
    second = single[grid.confirm]
    return np.where(grid.confirm < 0, first, .9*np.minimum(first, second))


def utility(grid, ptr, ids, target, signals, targets, group, x):
    measured = (x["n"] >= 2) & (x["multi"] >= 1)
    eligible = (x["n"] >= 10) & (x["multi"] >= 5)
    positive = x["gain"] > x["n"] * TOL
    # Each candidate contributes one positive observation in both denominators.
    candidates = np.flatnonzero(eligible & positive)
    labels = group[candidates]
    def excluding_self(mask):
        count = np.bincount(group[mask], minlength=int(group.max())+1)
        result = count[labels]-1
        assert (result >= 0).all()
        return result.astype(np.int32)

    near = excluding_self(measured)
    good = excluding_self(measured & positive)
    thick = excluding_self(eligible)
    repeat = excluding_self(eligible & positive)
    assert (good <= near).all() and (repeat <= thick).all()
    del measured, eligible, positive
    i = ptr[candidates]
    z = x[candidates]
    n = z["n"]
    region, labels = pd.factorize(signals.economy, sort=True)
    market = targets.economy.to_numpy()
    us, world = labels.get_loc("USA"), labels.get_loc("WLD")
    region = region[grid.signal.to_numpy()[i]]
    dom = targets.family.isin(("yield", "metal")).to_numpy()[target[candidates]]
    against_us = (market == "USA")[target[candidates]]
    transport = np.where(dom, .65, np.where(region == us, 1.,
                         np.where((region == world) | ~against_us, .8, .6)))
    filters = interpretation(grid, signals)[i]
    eras = np.array([j.bit_count() for j in range(8)])[z["era_pos"]]
    success = np.where(near >= 5, good / np.maximum(near, 1), 0.)
    score = z["gain"] / (n + 10)
    persistence = .25 + .75*eras/3.
    breadth = np.minimum(1., np.sqrt(n / 30.)) * (.75 + .25*z["multi"]/n)
    agreement = .4 + .6*success
    correction = 1. + .10*(1.-z["select"]) + .05*(1.-z["q"]) + .05*(1.-z["rw"])
    value = score*persistence*agreement*breadth*correction*filters*transport
    assert np.isfinite(value).all() and (value > 0).all()
    sorted_rows = np.lexsort((ids[candidates], -n, -value))
    ranked_ids = ids[candidates[sorted_rows]]
    payload = dict(n=n, multi=z["multi"], eras=eras, neighbours=near, positive=good,
                   rankable_neighbours=thick, positive_rankable=repeat, score=score,
                   persistence=persistence, agreement=agreement, breadth=breadth,
                   selection_p=z["select"], bh_q=z["q"], rw_p=z["rw"],
                   correction=correction, clarity=filters, transfer_weight=transport,
                   utility=value)
    return sorted_rows, ranked_ids, payload


class Calendar:
    def __init__(self, work):
        self.phase = defaultdict(dict)
        used = {r["economy"] for r in load(HERE / "targets.csv")}
        for r in load(work / "research" / "c08" / "phase_changes.csv.gz"):
            if r["economy"] in used:
                self.phase[r["economy"]][date.fromisoformat(r["date"])] = r["phase"]
        self.states = defaultdict(dict)
        for r in load(HERE / "state_clocks.csv.gz"):
            if r["value"] != "-1":
                group = r["state"], r["symbol"], int(r["start"])
                self.states[group][date.fromisoformat(r["date"])] = r["value"] == "1"
        self.upside = {(r["economy"], r["instrument"], int(r["horizon"])): int(r["target"])
                       for r in load(HERE / "targets.csv") if r["sign"] == "1"}
        self.calendar = defaultdict(list)
        self.sign = defaultdict(dict)
        for r in load(HERE / "market_signs.csv.gz"):
            idx, when = int(r["target"]), date.fromisoformat(r["date"])
            self.calendar[idx].append(when)
            if r["sign"] != "-9":
                self.sign[idx][when] = SimpleNamespace(move=int(r["sign"]))

    def onsets(self, question, tapes):
        t = question.target
        idx = self.upside[t.economy, t.instrument, t.horizon]
        grid = [d for d in self.calendar[idx] if d >= question.start]
        phase = dict(match_months(grid, self.phase[t.economy]))
        pulse = dict.fromkeys(grid, True)
        for leg, side in question.sources:
            tape = tapes[leg.signal, question.start.year]
            hit = dict(previous_turns(grid, tape, side, question.window))
            pulse = {d: pulse[d] and hit[d] for d in pulse.keys() & hit.keys()}
        state = (dict.fromkeys(grid, True) if question.state == "all"
                 else self.states[question.state, question.state_key()[2], question.start.year])
        separation = max(270, question.window[1]-question.window[0])
        observed = prospective(grid, pulse, state, self.sign[idx], t.sign, phase, separation)
        stats = observed.estimates()[0]
        return set((d.year, d.month) for d in observed.anchors), stats


def shortlist(work, order, ids, terms):
    """Compare calendar-month overlaps only after the simpler caps are satisfied."""
    from replicate_b import selected_clocks
    market = Calendar(work)
    reasons = Counter()
    sources, tickers = Counter(), Counter()
    pairings = set()
    joint_count = 0
    result = []
    previous = []
    for lo in range(0, len(ids), 512):
        group = list(questions(HERE, ids[lo:lo+512]))
        tapes = selected_clocks(group)
        for rank, q in enumerate(group, start=lo+1):
            keys = {cap_key(s.series) for s, direction in q.sources}
            joint = int(any(s.origin == "joint" for s, direction in q.sources))
            family, symbol = q.target.family, q.target.instrument
            if any(sources[k] >= 2 for k in keys):
                reasons["source_limit"] += 1
                continue
            if any((k, family) in pairings for k in keys):
                reasons["source_family_limit"] += 1
                continue
            if tickers[symbol] >= 6:
                reasons["ticker_limit"] += 1
                continue
            if joint_count + joint > 2:
                reasons["joint_limit"] += 1
                continue
            dates, measured = market.onsets(q, tapes)
            p = order[rank-1]
            assert q.cell == ids[rank-1]
            assert len(dates) == terms["n"][p] and measured["free"] == terms["multi"][p]
            assert abs(measured["score"] - terms["score"][p]) <= TOL
            shared = [(len(months & dates), min(len(months), len(dates)))
                      for tag, months in previous if tag == family]
            if any(5*count > 3*limited for count, limited in shared):
                reasons["overlap"] += 1
                continue
            overlap = max((count/limited for count, limited in shared), default=0.)
            previous.append((family, dates))
            sources.update(keys)
            pairings.update((k, family) for k in keys)
            tickers[symbol] += 1
            joint_count += joint
            month_list = "".join(f"{y:04d}-{m:02d}\n" for y, m in sorted(dates))
            result.append(dict(order=len(result)+1, cell=q.cell, uncapped_rank=rank, family=family,
                               instrument=symbol, max_prior_overlap=overlap,
                               **{k: v[p] for k, v in terms.items()},
                               onset_sha256=hashlib.sha256(month_list.encode()).hexdigest()))
            if len(result) == 20:
                assert rank == sum(reasons.values()) + 20
                return result, reasons
    return result, reasons


def run(work, private):
    begin = stamp()
    ledger = check(work / "research" / "c08" / "phase_changes.csv.gz")
    private.mkdir(parents=True, exist_ok=False)
    grid, ptr, ids, target, signals, targets = all_forward()
    group = neighbour_groups(grid, signals, targets, ptr, target)
    cluster_count = int(group.max())+1
    print(f"Expanded {len(ids)} forward cells into {cluster_count} fixed groups")
    inputs = read_inputs(work, ids, ledger["cells"])
    order, candidates, terms = utility(grid, ptr, ids, target, signals, targets, group, inputs)
    del inputs, grid, ptr, target, signals, targets, group, ids
    print(f"Rebuilt all {len(candidates)} positive rankable utilities")
    ranked = hashlib.sha256(candidates.astype("<u4").tobytes()).hexdigest()
    selected, reasons = shortlist(work, order, candidates, terms)
    dest = private / "replay_order.csv"
    with dest.open("x", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(selected[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(selected)
    receipt = dict(start_utc=begin, end_utc=stamp(), script_sha256=digest(Path(__file__)),
                   groups=cluster_count, candidates=len(candidates),
                   ordered_ids_uint32le_sha256=ranked, selected=len(selected), skipped=dict(reasons),
                   table_sha256=digest(dest))
    (private / "receipt.json").write_text(json.dumps(receipt, indent=2) + "\n")
    print(json.dumps(receipt, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work", required=True, type=Path)
    parser.add_argument("--private", required=True, type=Path)
    args = parser.parse_args()
    run(args.work, args.private)
