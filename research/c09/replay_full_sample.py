"""Recreate individual non-repeated dates for the 195 frozen audit IDs.

The full-grid comparison uses the sufficient counts of the ordered dates.
This extra check materialises the actual selections independently, with raw
market and release inputs reconstructed by the scalar discovery replay.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from hashlib import sha256
from pathlib import Path

import numpy as np

from replay_full import FORMAT, DRAWS, HERE, STREAM
from replicate_b import (DiscoveryData, load, match_months, previous_turns,
                         prospective, questions, regime, retrospective, verify_discovery)


def reconstruct(data, question):
    target = question.target
    if target.mode == "event":
        dates, events = data.calendar(question)
    else:
        dates = [t for t in data.observations if t >= question.start]
    groups = dict(match_months(dates, data.phases[target.economy]))
    exposure = dict.fromkeys(dates, True)
    for signal, direction in question.sources:
        tape = data.tapes[signal.signal, question.start.year]
        turn = dict(previous_turns(dates, tape, direction, question.window))
        exposure = {t: exposure[t] and turn[t] for t in exposure.keys() & turn.keys()}
    gap = max(270, question.window[1] - question.window[0])
    if target.mode == "event":
        return retrospective(events, exposure, groups, gap)
    state = regime(question, dates, lambda ticker: data.sliced(ticker, question.start),
                   data.ip, data.fed)
    moves = data.path(target.instrument, question.start, target.horizon,
                      target.sign, target.family == "yield")
    return prospective(dates, exposure, state, moves, target.sign, groups, gap)


def draw_dates(population, count, raw, start):
    """Map each rank back to a date, skipping dates removed by earlier draws."""
    picked = np.empty((count, DRAWS), dtype=int)
    for j in range(count):
        size = population - j
        # Compute the same rejection sample by division and remainder.
        products = raw[:, (start+j) % 256] * size
        accepted = products % (2**32) >= (2**32) % size
        assert accepted.any(axis=0).all()
        ordered = products[np.argmax(accepted, axis=0), np.arange(DRAWS)] // (2**32)
        for used in np.sort(picked[:j], axis=0):
            ordered += ordered >= used
        assert (ordered < population).all()
        picked[j] = ordered
    if count > 1:
        assert (np.diff(np.sort(picked, axis=0), axis=0) > 0).all()
    return picked


def check(work, private):
    verify_discovery(work)
    ids = [int(row["cell"]) for row in load(HERE / "audit_cells.csv")]
    plan = list(questions(HERE, ids))
    data = DiscoveryData(work, plan)
    random = np.random.Generator(np.random.PCG64(int.from_bytes(sha256(STREAM).digest()[:8], "little")))
    raw = random.integers(2**32, size=(3, 256, DRAWS), dtype=np.uint32).astype(np.int64)
    samples, selected = 0, 0
    with (private / "rows.bin").open("rb") as rows:
        for q in plan:
            rows.seek(q.cell * FORMAT.itemsize)
            result = np.fromfile(rows, dtype=FORMAT, count=1)[0]
            assert result["cell"] == q.cell
            sample = reconstruct(data, q)
            counts = Counter(sample.strata[t] for t in sample.anchors)
            groups = defaultdict(list)
            for t in sample.outcomes:
                groups[sample.strata[t]].append(t)
            assert result["n"] == len(sample.anchors)
            if not counts:
                continue
            samples += DRAWS
            slot = (q.cell*149+31) % 256
            totals = np.zeros(DRAWS, dtype=int)
            for key in sorted(counts, key=lambda k: (k[1], k[0])):
                dates = sorted(groups[key], key=lambda t: (not sample.outcomes[t], t))
                picked = draw_dates(len(dates), counts[key], raw, slot)
                slot += counts[key]
                # Every rank is a different calendar observation in the stratum.
                keep = np.array([sample.outcomes[t] for t in dates], dtype=bool)[picked]
                totals += keep.sum(axis=0)
                selected += picked.size
            actual = sum(sample.outcomes[t] for t in sample.anchors)
            assert result["hits"] == actual
            assert totals.sum() == result["draw_total"]
            assert np.count_nonzero(totals >= actual) == result["exceed"]
    print(f"Verified {len(plan)} audit cells, {samples} matched subsets, {selected} individual dates")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work", type=Path, required=True)
    parser.add_argument("--private", type=Path, required=True)
    args = parser.parse_args()
    check(args.work, args.private)
