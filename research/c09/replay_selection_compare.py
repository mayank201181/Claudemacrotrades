"""Verify sealed independent C08 results against the A1 release."""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

import numpy as np
import pandas as pd

from replay_selection import (
    EPS, HERE, N, Shifted, digest, displacement, leaders, probabilities, subsets,
)


def synthetic_tests():
    """Cross-check the fast union and shrinking-pool methods with direct enumeration."""
    stream = np.random.default_rng(66)
    base = np.random.default_rng(7)
    audit = np.random.default_rng(7)
    for k in (7, 3, 1, 6):
        pool = np.arange(7) * 5
        result = subsets(base, pool, k)
        expected = np.tile(pool, (N, 1))
        if k < len(pool):
            row = np.arange(N)
            order = np.empty((N, k), dtype=int)
            for j in range(k):
                slots = audit.integers(len(pool)-j, size=N)
                order[:, j] = expected[row, slots]
                expected[row, slots] = expected[:, -1-j]
            expected = order
        assert np.array_equal(result, expected)

    for length in (66, 48, 36, 2, 1):
        tape = pd.DataFrame({
            "available": pd.date_range("1980-01-31", periods=length, freq=pd.offsets.MonthEnd()),
            "eligible": stream.integers(0, 2, length), "direction": stream.integers(-1, 2, length),
        })
        shifts = displacement("synthetic", length)
        for strict in (False, True):
            for direction in (-1, 1):
                shifted = Shifted(tape, direction, strict, shifts)
                t = shifted.dates
                events = np.unique(np.r_[stream.integers(29240, 32000, 35), t+30, t+270])
                anchors, fixed = events[1::2], events[::2]
                draws = stream.integers(29240, 32000, size=(N, len(anchors)))
                valid = stream.integers(0, 2, len(t)).astype(bool)
                alarms = shifted.alarms(valid, events, anchors, draws)
                hits = shifted.hits(events)
                for i in (0, 17, N):
                    aligned = np.roll(tape.direction.to_numpy(), shifts[i]) == direction
                    if strict:
                        aligned = aligned[tape.eligible.to_numpy() == 1]
                    days = t[valid & aligned]
                    diff = events[None, :] - days[:, None]
                    failures = ~((diff >= 30) & (diff <= 270)).any(axis=1)
                    null = 0
                    for d in days:
                        if np.any((fixed >= d+30) & (fixed <= d+270)):
                            continue
                        null += np.count_nonzero(~np.any((draws >= d+30) & (draws <= d+270), axis=1))
                    assert [a[i] for a in alarms] == [len(days), failures.sum(), null]
                    diff = events[None, :] - t[aligned, None]
                    assert hits[i] == ((diff >= 30) & (diff <= 270)).any(axis=0).sum()
    # Score ties break by sample size, then source and instrument before duplicate removal.
    sample = [(.3, 12, ("b", "c", "d", "z", "p")), (.3, 12, ("b", "c", "e", "a", "t")),
              (.3, 12, ("a", "c", "f", "b", "k")), (.3, 13, ("z", "c", "f", "b", "k"))]
    assert leaders(sample) == [sample[i] for i in (3, 2, 1)]


def sealed(private):
    receipt = json.loads((private / "seal.json").read_text())
    published = json.loads((HERE / "replay_selection_seal.json").read_text())
    for field in ("private_sha256", "code_sha256", "routes_sha256", "shifted_inputs_sha256"):
        assert receipt[field] == published[field], field
    for folder, field in ((private, "private_sha256"), (HERE, "code_sha256")):
        for name, expected in receipt[field].items():
            assert digest(folder / name) == expected, name
    with (private / "top.csv").open() as stream:
        rows = list(csv.DictReader(stream))
    for d, row in enumerate(rows):
        assert int(row["draw"]) == d
        for field in ("rank_1", "rank_2", "rank_3", "sum3"):
            row[field] = float(row[field])
    assert len(rows) == N+1 and receipt["draws"] == N
    return rows


def check_shifted(rows):
    with (HERE / "null_top3.csv").open() as stream:
        released = list(csv.DictReader(stream))
    assert len(released) == N
    errors = {f"rank_{i}": 0. for i in range(1, 4)}
    errors["sum3"] = 0.
    theirs = [rows[0]]
    for a, b in zip(rows[1:], released, strict=True):
        assert a["draw"] == b["draw"]
        assert a["qualifying"] == b["passing"] and a["distinct"] == b["distinct"]
        for i in range(1, 4):
            assert a[f"id_{i}"] == b[f"key_{i}"]
        converted = {}
        for key in errors:
            observed = float(b[key.replace("rank_", "score_")])
            assert float(format(a[key], ".15g")) == observed
            converted[key] = observed
            errors[key] = max(errors[key], abs(a[key] - observed))
        theirs.append(converted)
    assert probabilities(rows) == probabilities(theirs)
    return errors


def check_observed(rows, private):
    p = {(r["statistic"], r["reference"]): r["plus_one_p"] for r in probabilities(rows)}
    selection = json.loads((HERE / "selection.json").read_text())
    receipt = json.loads((private / "seal.json").read_text())
    original = json.loads((HERE / "manifest.json").read_text())
    expected_selection = dict(
        c08_including_joint=original["c08_including_joint"],
        c08_original_trials=original["c08_original_trials"],
        candidates=receipt["period_rows"]//4, period_rows=receipt["period_rows"],
        joint_p=p["sum3", "sum3"], sum3=rows[0]["sum3"],
        min_distinct_null=min(int(row["distinct"]) for row in rows[1:]),
        observed_distinct=int(rows[0]["distinct"]), observed_passing=int(rows[0]["qualifying"]),
        possible_by_coverage=receipt["split_coverage"], shifted_datasets=receipt["draws"],
        short_eligible_for_ranking=receipt["short_keys_with_coverage"],
        short_sources=receipt["short_sources"], source_series=receipt["sources"],
    )
    with (HERE / "primary.csv").open() as stream:
        primary = {record["lead"]: record for record in csv.DictReader(stream)}
    assert set(primary) == {"L1", "L2", "L3"}
    for i in (1, 2, 3):
        rank = f"rank_{i}"
        actual = primary[f"L{i}"]
        expected = dict(selection_score=rows[0][rank], selection_rank_p=p[rank, rank],
                        selection_max_p=p[rank, rank if i == 1 else "maximum"],
                        selection_joint_p=p["sum3", "sum3"])
        expected_selection[f"L{i}"] = dict(key=rows[0][f"id_{i}"], score=rows[0][rank],
                                           max_p=expected["selection_max_p"], rank_p=p[rank, rank])
        for field, value in expected.items():
            assert float(actual[field]) == float(format(value, ".15g")), (field, i)
    assert selection == expected_selection
    assert digest(HERE / "replay_selection.csv") == digest(private / "probability.csv")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--private", type=Path, required=True)
    args = parser.parse_args()
    synthetic_tests()
    data = sealed(args.private)
    differences = check_shifted(data)
    check_observed(data, args.private)
    print("All C08 ranking checks passed. Maximum absolute differences", differences)
