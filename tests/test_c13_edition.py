"""Cheap consistency checks on the committed publication and research index.

The full check, python -m research.c13.verify, reads every event and excursion.
"""
from collections import defaultdict
import csv
from pathlib import Path

import pandas as pd

from attention import forward
from research.c13.aggregate import IDENTITY, SOURCES
from research.c13.rank import compare, leaders


def test_public_snapshot_covers_pinned_rows_and_lower_scoring_tab_seats():
    root = Path(__file__).resolve().parents[1] / "research/c13"
    data = forward._decode(forward.LOCAL.read_bytes())
    assert {label.partition("|")[0] for label in data["cells"]} == forward.TABS
    ranks = defaultdict(set)
    targets = defaultdict(set)
    with (root / "coverage.csv").open(newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            tab, rank = row["source"], int(row["rank"])
            ranks[tab].add(rank)
            roles = targets[tab, rank]
            assert row["role"] not in roles
            roles.add(row["role"])
            assert forward.band(float(row["score"])) == row["band"]
            label = forward.key(row[field] for field in IDENTITY)
            series = data["cells"].get(label, [None, None, None])
            counts = [values[0] if values is not None else 0 for values in series]
            assert counts == [int(row["n"+str(h)]) for h in forward.HORIZONS]
            assert counts[0] >= counts[1] >= counts[2]
            if tab in {"cftc", "trend"} and float(row["score"]) < 90:
                assert counts[1] > 0
    assert set(ranks) == set(SOURCES)
    for group in ranks.values():
        assert group == set(range(1, max(group)+1))
    for (tab, _), roles in targets.items():
        if tab == "hybrid":
            assert roles == {"leg_a", "leg_b", "joint"}
        if tab == "countries" and "commodity" not in roles:
            assert {"equity", "fx"} <= roles


def test_ranking_uses_largest_sample_per_type_and_all_horizons():
    rows = []
    for cell, (metric, band, n, moves) in enumerate([
        ("a", "60-75", 100, (.3, .5, .3)),
        ("a", "75-90", 21, (.8, .9, .9)),
        ("b", "60-75", 22, (.2, -.3, .9)),
        ("c", "60-75", 20, (.001, .002, -.003)),
        ("d", "90-95", 19, (.9, .9, .9)),
        ("e", "<60", 150, (.9, .9, .9)),
    ]):
        for days, move in zip(forward.HORIZONS, moves):
            rows.append(dict(cell=cell, tab="trend", signal="FLIP", metric=metric, direction=1, role="own",
                             unit="%", band=band, n=n, entry_dates=n, h=days, median=move, base_median=.01,
                             read="nothing", first_med=move, second_med=move, first_n=n//2, second_n=n-n//2))
    ranked = compare(pd.DataFrame(rows))
    assert set(ranked.metric) == {"a", "b", "c"}
    most, least = leaders(ranked, 1)
    assert most.index.tolist() == [0] and least.index.tolist() == [3]
