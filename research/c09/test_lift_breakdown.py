"""Reconcile lift contributions independently, including cancellation between fresh dates."""

from collections import Counter, defaultdict
from fractions import Fraction
from xml.etree import ElementTree

import pytest

from lift_breakdown import HERE, COLUMNS, STATUSES, build, draw, label, rows, split


def test_different_fresh_cases_cancel_and_no_spare_contributes_zero():
    default = dict(state="1", releases="1", status="fresh")
    a, b = dict(default, hit="1"), dict(default, hit="0")
    u = dict(state="0", releases="1", status="off", hit="0")
    v = dict(state="1", releases="1", status="cooldown", hit="1")
    assert sum(split(a, [a], 1)[1].values()) == 0
    first = split(a, [a, b, u, v], 2)[1]
    second = split(b, [a, b, u, v], 2)[1]
    assert first["fresh"] == -second["fresh"] == Fraction(25, 2)
    assert first["turn_only"] == -second["cooldown"] == Fraction(25, 2)
    assert sum(first.values()) + sum(second.values()) == 0
    with pytest.raises(AssertionError):
        label(dict(u, status="continuing"))


def test_control_side_reconstructed_from_counts_without_case_pairs():
    # From the perspective of one candidate control with outcome y,
    # its contribution is (J - K*y) / N, summed across all K cases.
    count = Counter()
    amounts, weights = Counter(), Counter()
    for r in rows("control_dates.csv.gz"):
        q = r["id"]
        count[q] += int(r["status"] == "fresh")
        if r["state"] == "0":
            k = "turn_only" if r["releases"] == "1" else "neither"
        elif r["releases"] == "0":
            k = "no_turn"
        else:
            k = r["status"]
        for pool in ("all", "same_state", "same_transition"):
            if not r[pool + "_n"]:
                continue
            n, j, m = (int(r[pool + "_" + field]) for field in ("n", "case_hits", "cases"))
            amounts[q, pool, k] += Fraction(j - m * int(r["hit"]), n)
            weights[q, pool, k] += Fraction(m, n)
    totals = list(rows("lift_breakdown.csv"))
    assert len(totals) == 60 and sum(count.values()) == 486
    for a in totals:
        q, pool = a["id"], a["pool"]
        for k in COLUMNS:
            assert float(a[k + "_pp"]) == pytest.approx(float(100 * amounts[q, pool, k] / count[q]), abs=1e-10)
            assert float(a[k + "_weight_pct"]) == pytest.approx(
                float(100 * weights[q, pool, k] / count[q]), abs=1e-10
            )


def test_source_side_keeps_the_original_release_categories():
    tags = defaultdict(list)
    for r in rows("release_evidence.csv"):
        if r["sample"] == "discovery":
            tags[r["id"], r["decision"]].append(r["status"])
    dates = list(rows("lift_by_date.csv.gz"))
    assert len(dates) == 1458
    by_source = Counter()
    for r in dates:
        flags = tags[r["id"], r["date"]]
        assert r["release_status"] == max(flags, key=STATUSES.index)
        by_source[r["id"], r["pool"], r["release_status"]] += float(r["total_pp"])
    for r in rows("lift_breakdown.csv"):
        for status in STATUSES:
            amount = by_source[r["id"], r["pool"], status]
            assert float(r["assigned_" + status + "_pp"]) == pytest.approx(amount, abs=1e-10)
    assert round(by_source["Q03", "all", "absent"], 1) == 21.5


def test_rebuild_and_chart():
    terms, totals = build()
    assert terms == list(rows("lift_by_date.csv.gz"))
    assert totals == list(rows("lift_breakdown.csv"))
    svg = draw(totals)
    assert svg == (HERE / "lift_breakdown.svg").read_text()
    labels = [t.text for t in ElementTree.fromstring(svg).iter("{http://www.w3.org/2000/svg}text")]
    assert [k for k in labels if len(k) == 3 and k.startswith("Q")] == [q["id"] for q in rows("odds_map.csv")]
