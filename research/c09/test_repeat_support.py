"""Audit the active reading immediately preceding a repeat, regardless of status."""

from collections import Counter
import gzip

import pytest

from repeat_support import HERE, build, encode, prior, split


def example():
    before = dict(
        decision="2000-02-29",
        run_start="2000-01-31",
        turn_1="1999-12-10",
        turn_2="1999-11-30",
        status="continuing",
        measured="True",
        end="2000-03-31",
    )
    after = dict(before, decision="2000-03-31")
    return before, after


def test_end_on_decision_date_is_closed():
    before, after = example()
    record = prior(after, before)
    assert record["prior_result"] == "ended" and record["turns"] == "same_turns"
    before["end"] = "2000-04-03"
    assert prior(after, before)["prior_result"] == "pending"


def test_unmeasured_previous_active_is_kept():
    before, after = example()
    before.update(status="cooldown", measured="False", end="", run_start="2000-02-29")
    after["run_start"] = before["run_start"]
    record = prior(after, before)
    assert record["previous_status"] == "cooldown" and record["prior_result"] == "unknown"
    assert record["previous"] == before["decision"] and not record["previous_end"]


def test_restart_with_new_second_turn():
    before, after = example()
    after.update(status="cooldown", decision="2000-04-28", run_start="2000-04-28", turn_2="2000-03-09")
    record = prior(after, before)
    assert record["changed_legs"] == "2" and record["turns"] == "new_turn"
    after["turn_1"] = "1999-12-09"
    with pytest.raises(AssertionError):
        prior(after, before)


def test_contributions_use_full_denominator_excluding_snapshot():
    one = dict(
        sample="history",
        hit="1",
        match_n="2",
        match_hits="1",
        status="continuing",
        previous_status="fresh",
        turns="same_turns",
        prior_result="pending",
    )
    two = dict(one, hit="0", match_n="4", previous_status="cooldown", turns="new_turn", prior_result="ended")
    now = dict(status="continuing", sample="snapshot")
    totals = split(
        [one, two, now], dict(id="mock", status="continuing", measured=2, runs=2, hits=1, expected=0.75)
    )
    assert totals["lift_pp"] == "12.5" and totals["after_fresh_pp"] == "25"
    assert totals["ended_pp"] == totals["new_turn_pp"] == two["contribution_pp"] == "-12.5"
    assert "contribution_pp" not in now


def test_snapshot_and_published_repeats():
    history, totals = build()
    assert gzip.decompress((HERE / "repeat_history.csv.gz").read_bytes()) == encode(history)
    assert (HERE / "repeat_support.csv").read_bytes() == encode(totals)
    active = {r["id"]: r for r in history if r["sample"] == "snapshot"}
    assert set(active) == {"Q01", "Q10", "Q12", "Q16", "Q18", "Q19"}
    assert all(not r["contribution_pp"] and not r["hit"] for r in active.values())
    assert active["Q16"]["changed_legs"] == "2"
    assert active["Q18"]["previous_status"] == "cooldown"
    assert Counter(r["turns"] for r in active.values()) == dict(same_turns=5, new_turn=1)
    assert (
        sum(
            r["turns"] == "same_turns" and r["prior_result"] == "pending"
            for r in history
            if r["status"] == "continuing" and r["sample"] == "history"
        )
        == 2646
    )
