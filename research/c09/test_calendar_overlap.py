"""Check the meaning of a shared horizon and an assigned release."""

from calendar_overlap import build, summary, turns


def test_market_window_ignores_direction_but_requires_both_dates_and_market():
    q = {
        str(i): {"market": m, "target_sign": s}
        for i, (m, s) in enumerate([("A", "1"), ("A", "-1"), ("B", "1"), ("A", "-1")])
    }
    h = {i: {"t": {"end": "e"}} for i in q}
    h["3"] = {"t": {"end": "later"}}
    assert summary(q, h) == dict(
        flags=4, dates=1, multiple_dates=1, paths=3, shared=1, flags_on_shared=2, opposing=1
    )


def test_distinct_reports_include_both_legs_and_deduplicate_across_decisions():
    q = dict(signal="a", side="1", confirm="b", side2="-1")
    h = {"t1": dict(turn_1="x", turn_2="y"), "t2": dict(turn_1="x", turn_2="z")}
    assert turns(q, h) == {("a", "1", "x"), ("b", "-1", "y"), ("b", "-1", "z")}


def test_complete_pairs_and_current_conflicts():
    rows = build()
    lookup = {(r["first"], r["second"]): r for r in rows}
    assert len(rows) == len(lookup) == 190
    assert sum(r["cut_pair_n"] is not None for r in rows) == 21
    assert all(
        r["same_fresh_window"] <= r["same_window"] <= r["both_measured"] <= r["both_active"] for r in rows
    )
    assert lookup["Q09", "Q18"]["cut_pair_dates"] == "2022-04-29"
    assert lookup["Q12", "Q16"]["cut_pair_same_window"] == 5
    assert lookup["Q01", "Q10"]["cut_pair_same_window"] == 0
    assert lookup["Q09", "Q13"]["cut_pair_n"] is None
