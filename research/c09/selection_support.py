"""Check the range of the frozen B score at fixed observed matching margins.

No new draws, scenarios, observations or p-values. Read only the signed
discovery replays. The matched support and the rotation law are distinct.
"""
from __future__ import annotations

import argparse
import csv
import io
from pathlib import Path

import numpy as np

from audit_archive import highest_scores, read_replay
from replay_blocks import EPISODE
from replay_full import FORMAT, HERE


def hit_limits(records, n):
    """Min/max number of hits for a matched set with each stratum count fixed.

    Each selected anchor repeats the same stratum margin k times, so assign
    1/k of the stratum's hit bound to each anchor. Zero-sized rows are skipped.
    """
    lo, hi = np.zeros(len(n), dtype=np.int16), np.zeros(len(n), dtype=np.int16)
    pos = np.flatnonzero(n)
    assert int(n.sum()) == len(records)
    if not len(pos):
        return lo, hi
    start = np.cumsum(n[pos], dtype=np.int64) - n[pos]
    k = records["selected"].astype(int)
    size, good = records["size"].astype(int), records["good"].astype(int)
    assert ((k >= 1) & (k <= size) & (good <= size)).all()
    for result, hits in ((lo, np.maximum(0, k+good-size)), (hi, np.minimum(good, k))):
        value = np.add.reduceat(hits/k, start)
        assert np.max(abs(value-np.rint(value))) < 1.e-10
        result[pos] = np.rint(value)
    return lo, hi


def required(n, expected, ordered):
    """The 50th largest of 1,000 maxima must be beaten outside the tie tolerance."""
    assert len(ordered) == 1000 and (np.diff(ordered) >= 0).all()
    critical = ordered[-50] + 1.e-12
    hits = np.floor(expected+(n+10)*critical).astype(int) + 1
    # Validate on both consecutive integers using the actual plus-one test.
    for h, passes in [(hits-1, False), (hits, True)]:
        score = (h-expected)/(n+10)
        count = len(ordered) - ordered.searchsorted(score-1.e-12)
        assert (((1+count)/1001 < .05) == passes).all()
    return hits


def read(name):
    with (HERE / (name+".csv")).open() as f:
        return list(csv.DictReader(f))


def leader_mix(work, cells, maximum, need):
    """Describe all saved top-three slots, retaining duplicates and every direction.

    Count feasible cells only with observed margins. Counts in the 1,000
    rotations use their own eligibility and are independent of that bound.
    """
    from replay_null import RECORD
    from sample_reuse import design

    read_replay(work, "null", ["per_cell.bin", "ties.csv"])
    sims = np.memmap(work / "null" / "per_cell.bin", dtype=RECORD, mode="r")
    target, _, clock = design()
    assets = read("targets")
    j = len(assets)
    assert len(sims) == len(cells) == len(target) == len(clock)
    assert [int(r["target"]) for r in assets] == list(range(j))
    forward = cells["forward"] == 1
    ranked = cells["rankable"] == 1
    assert np.array_equal(ranked, np.isfinite(sims["score"]))
    ids = np.flatnonzero(forward)
    assert np.array_equal(sims["rot_n"][ids[::2]], sims["rot_n"][ids[1::2]])
    assert np.array_equal(sims["rot_n"][~forward], ranked[~forward].astype(int) * 1000)

    def tally(mask):
        return np.bincount(target[mask], minlength=j)

    attempted = np.bincount(target, minlength=j)
    rankable = tally(ranked)
    within_n = tally(ranked & (need <= cells["n"]))
    within_support = tally(ranked & (need <= maximum))
    rotations = np.bincount(target, weights=sims["rot_n"], minlength=j).astype(np.int64)
    assert rotations.sum() == int(sims["rot_n"].sum()) == 4276146204
    matched = np.bincount(target[ranked], weights=cells["expected"][ranked] / cells["n"][ranked], minlength=j)
    leaders = read("null_top3_b")
    assert [int(r["draw"]) for r in leaders] == list(range(1001))
    winners = np.array([[int(r[f"cell_{n}"]) for n in (1, 2, 3)] for r in leaders])
    scores = np.array([[float(r[f"rank_{n}"]) for n in (1, 2, 3)] for r in leaders])
    assert np.all(np.diff(scores, axis=1) <= 1e-12)
    questions = target[winners]
    keys = clock[winners]
    identities = read("leader_identity")
    assert len(identities) == len(leaders)

    def counts(x):
        return np.bincount(x, minlength=j)

    for i, (row, ids, levels, code) in enumerate(zip(leaders, winners, scores, keys, strict=True)):
        assert len(set(ids)) == 3
        for a, b in ((0, 1), (0, 2), (1, 2)):
            if code[a] == code[b]:
                assert abs(levels[a] - levels[b]) <= 1e-12
        known = identities[i]
        assert known["draw"] == row["draw"] and int(known["target"]) == len(set(questions[i]))
        assert int(known["design"]) == len(set(code))
    # Verify whether the direction split depends on the deterministic third-place tie break.
    with (work / "null" / "ties.csv").open() as f:
        tied = list(csv.DictReader(f))
    draws = np.array([int(r["draw"]) for r in tied])
    indices = np.array([int(r["cell"]) for r in tied])
    values = np.array([float(r["score"]) for r in tied])
    assert (values >= scores[draws, 2]-1e-12).all()
    assert np.array_equal(np.bincount(draws), [int(r["with_ties"]) for r in identities])
    members = set(zip(draws, indices, strict=True))
    assert len(members) == len(tied)
    assert all((i,cell) in members for i,ids in enumerate(winners) for cell in ids)
    inclusive = counts(target[indices[draws > 0]])
    mix = []
    hist = questions[1:]
    slots = [counts(r) for r in hist.T]
    for k, asset in enumerate(assets):
        mix.append(
            dict(
                **asset,
                cells=attempted[k],
                rankable=rankable[k],
                mean_matched=matched[k] / rankable[k] if rankable[k] else "",
                within_n=within_n[k],
                within_matched=within_support[k],
                shifted_rankable=rotations[k],
                shifted_first=slots[0][k],
                shifted_second=slots[1][k],
                shifted_third=slots[2][k],
                shifted_slots=sum(slot[k] for slot in slots),
                shifted_draws=int(np.any(hist == k, axis=1).sum()),
                shifted_slots_with_ties=inclusive[k],
                observed_slots=int((questions[0] == k).sum()),
            )
        )
    return mix


def tables(work):
    observed = read_replay(work, "observed", ["rows.bin"])
    null = read_replay(work, "null", ["leaders.csv"])
    blocks = read_replay(work, "blocks", ["episodes.bin"])
    assert not observed["sample"] and not null["sample"]
    assert blocks["observed"] == observed["rows_sha256"]
    ordered = highest_scores(work)
    cells = np.memmap(work/"observed"/"rows.bin", dtype=FORMAT, mode="r")
    tape = np.memmap(work/"blocks"/"episodes.bin", dtype=EPISODE, mode="r")
    total = len(cells)
    offsets = np.r_[0, np.cumsum(cells["n"], dtype=np.int64)]
    assert offsets[-1] == len(tape) and total == 11_350_976
    minimum, maximum = np.zeros(total, np.int16), np.zeros(total, np.int16)
    need = np.empty(total, np.int16)
    for a in range(0, total, 100_000):
        b = min(a+100_000, total)
        r = cells[a:b]
        low, high = hit_limits(tape[offsets[a]:offsets[b]], r["n"])
        assert (low <= r["hits"]).all() and (r["hits"] <= high).all()
        assert (low <= r["expected"] + 1.e-10).all() and (r["expected"] <= high + 1.e-10).all()
        minimum[a:b], maximum[a:b] = low, high
        need[a:b] = required(r["n"].astype(int), r["expected"], ordered)
    count = cells["n"]
    yes = cells["rankable"] == 1
    forward = cells["forward"] == 1
    better = cells["hits"] - cells["expected"] > 1.e-12 * count
    assert (need[yes] > cells["hits"][yes]).all()
    selected = {r["id"]: int(r["cell"]) for r in read("shortlist")}
    anchors = {r["lead"]: int(r["value"]) for r in read("anchor_neighbours") if r["dimension"] == "anchor"}
    assert len(anchors) == 3 and len(selected) == 20
    specific = []
    for name, i in {**anchors, **selected}.items():
        x = cells[i]
        n = int(x["n"])
        assert yes[i] and forward[i] == (name in selected)
        specific.append(dict(id=name, cell=i, n=n, hits=int(x["hits"]), expected=x["expected"],
                             score=(x["hits"]-x["expected"])/(n+10), threshold_maximum=ordered[-50],
                             necessary_hits=int(need[i]), smallest_matched_count=int(minimum[i]),
                             largest_matched_count=int(maximum[i]), all_hits_ceiling=(n-x["expected"])/(n+10),
                             matched_ceiling=(maximum[i]-x["expected"])/(n+10),
                             within_n=bool(need[i]<=n), within_matched=bool(need[i]<=maximum[i])))
    counts = []

    def tally(batch, scope, idx):
        required_hits, n, hi = need[idx], count[idx], maximum[idx]
        if len(n) == 0:
            return
        impossible = int((required_hits>n).sum())
        constrained = int(((required_hits<=n) & (required_hits>hi)).sum())
        possible = int((required_hits<=hi).sum())
        assert impossible+constrained+possible == len(n)
        counts.append(dict(batch=batch, scope=scope, rankable=len(n), above_all_hits=impossible,
                           within_n_but_beyond_matched=constrained, within_matched=possible,
                           threshold_maximum=ordered[-50]))

    for batch in [0, *[int(r["batch"]) for r in read("sweep_log")]]:
        base = yes if batch == 0 else yes & (cells["batch"] == batch)
        tally(batch, "all", base)
        tally(batch, "event", base & ~forward)
        tally(batch, "forward", base & forward)
        tally(batch, "forward_positive", base & forward & better)
    tally(0, "locked", list(selected.values()))
    mix = leader_mix(work, cells, maximum, need)
    return {"selection_support": counts, "selection_limits": specific,
            "selection_mix": mix}


def render(rows):
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=rows[0].keys(), lineterminator="\n")
    writer.writeheader()
    for row in rows:
        writer.writerow({k: format(v, ".15g") if isinstance(v, float) else v for k, v in row.items()})
    return buffer.getvalue()


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run without Python optimization flags")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work", type=Path, required=True)
    parser.add_argument("--write", action="store_true", help="Write unsealed tables instead of comparing")
    args = parser.parse_args()
    for stem, rows in tables(args.work).items():
        supplied = HERE/(stem+".csv")
        data = render(rows)
        if args.write:
            supplied.write_text(data)
        else:
            assert supplied.read_text() == data
        print(stem, len(rows), "rows")
