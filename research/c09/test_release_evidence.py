"""A missing issue is different from an observed absence of the required sign."""
from itertools import product

import pytest

from audit_release import assigned_releases
from release_evidence import STATUSES, build, classify, history_notes, rows


def test_both_legs_needed_for_archive_support():
    for a, b in product(STATUSES, repeat=2):
        status = classify([{"status": a}, {"status": b}])
        assert (status == "archive") == (a == b == "archive")
        assert (status == "absent") == ("absent" in {a, b})
        assert (status == "unverified") == ("unverified" in (a, b) and "absent" not in (a, b))
    with pytest.raises(AssertionError):
        classify([{"status": "no_turn"}])


def test_incomplete_archive_keeps_unverified_case():
    records = build()
    assert [{k: str(v) for k, v in r.items()} for r in records] == list(rows("release_evidence"))
    n = history_notes(records)
    assert n["Q03"]["n_release_none_in_complete_window"] == 7
    assert n["Q07"]["n_release_older_export_conflict"] == 1
    assert n["Q07"]["n_release_absent"] == 0
    assert n["Q09"]["n_release_unverified"] == n["Q09"]["n_release_archive"] == 11
    assert n["Q11"]["n_release_none_in_complete_window"] == n["Q11"]["n_release_absent"] == 1
    assert sum(n[q]["n_release_market"] for q in ("Q17", "Q19")) == 48


def test_final_counts_and_cut():
    assigned_releases()
