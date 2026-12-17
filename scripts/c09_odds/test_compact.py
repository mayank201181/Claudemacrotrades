import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
from compact import build  # noqa: E402

MAP = [{"id": "Q1", "rank": "1", "grade": "B", "market": "SPX", "direction": "down", "horizon_sessions": "21",
        "condition": "c", "odd_lift_pp": "12.7", "odd_n_episodes": "165", "hits": "17", "n_episodes": "22",
        "hit_rate": "0.77", "matched": "0.45", "lift_pp": "32", "2018plus_hits": "2", "2018plus_n_episodes": "3",
        "move_median": "-2.5", "move_unit": "pct", "false_share": "0.23"},
       {"id": "Q2", "rank": "2", "grade": "C", "market": "DXY", "direction": "up", "horizon_sessions": "63"}]
NOW = [{"id": "Q2", "status": "continuing", "as_of": "2026-12-16", "analogue": "continuing months",
        "analogue_share": "0.59", "analogue_matched": "0.50", "analogue_n": "59", "analogue_lift_pp": "",
        "latest_turn_still_opposite": "False"},
       {"id": "Q1", "status": "fresh", "as_of": "2026-12-16", "latest_turn_still_opposite": "True"}]


def test_fresh_first_holdout_lift_and_missing_values():
    t = build(MAP, NOW)
    lines = t.splitlines()
    first = next(i for i, x in enumerate(lines) if x.startswith("- "))
    assert lines[first].startswith("- Q1 [B] FRESH")
    assert "holdout lift +13pp" in t and "caution" in t
    assert "n/a; ungraded" in t  # empty lift does not crash
    assert "snapshot as of 2026-12-16" in t
