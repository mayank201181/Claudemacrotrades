"""Ages and overlap in the published continuing samples."""
from datetime import date
from fractions import Fraction

import pytest

from run_history import HERE, active_runs, age, at_cut, read_histories, table


def test_off_month_and_spacing():
    # A censored first decision still sets the spacing boundary. An early
    # restart does not reset it or turn a continuation into another onset.
    days = list(map(date.fromisoformat, ["2021-01-31", "2021-02-28", "2021-03-31",
                                       "2021-04-30", "2021-05-31", "2021-06-30", "2021-07-31"]))
    first, _, third, fourth, _, sixth, last = days
    flags = [True, False, True, True, False, True, True]
    assert list(active_runs(zip(days, flags), (third-first).days)) == [
        (first, "fresh", first, first),
        (third, "cooldown", third, first),
        (fourth, "continuing", third, first),
        (sixth, "fresh", sixth, sixth),
        (last, "continuing", sixth, sixth)]
    with pytest.raises(AssertionError):
        list(active_runs([(first, True), (third, True)], 270))


def test_completed_observations_and_current_ages():
    assert age(date(2024, 9, 30), date(2026, 12, 16)) == 28
    ledgers = read_histories(HERE/"flag_history.csv.gz")
    flags = table("odds_now.csv")
    for k, flag in flags.items():
        r = ledgers[k]
        stats = at_cut(flag, r)
        assert bool(stats) == (flag["switched_on"] == "True")
        if not stats:
            assert not flag["analogue_runs"]
            continue
        assert stats == {key: int(flag[key]) for key in stats}
        paths = [x for x in r if x["status"] == flag["status"] and x["measured"]]
        assert all(date.fromisoformat(x["end"]) <= date.fromisoformat(flag["as_of"]) for x in paths)
        expected = sum(Fraction(int(x["match_hits"]), int(x["match_n"])) for x in paths)
        assert float(expected/len(paths)) == pytest.approx(float(flag["analogue_matched"]), abs=1e-11)
    assert sum(x["measured"] for group in ledgers.values() for x in group) == 3952
    assert sum(x["prior_open"] for group in ledgers.values() for x in group
               if x["status"] == "continuing" and x["measured"]) == 2461
