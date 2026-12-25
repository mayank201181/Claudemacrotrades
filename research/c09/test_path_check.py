"""Check the read-only comparison against synthetic paths and the signed release."""

from datetime import date
from types import SimpleNamespace

from audit_release import market_paths
from failure_paths import chronology
from path_check import add, marks, quartiles


def test_path_requires_every_fixed_date_and_never_uses_a_later_observation():
    days = [date(2010, 1, k) for k in range(4, 8)]
    series = dict(zip(days, (100, 100, 103, 98), strict=True))
    up = marks(days, series, 1)
    down = marks(days, series, -1)
    assert up.first == days[2] and up.sessions == 2 and down.first == days[3]
    assert up.change == down.change == up.worst
    assert up.best == -down.worst and up.worst == -down.best
    assert marks(days[:2], series, 1).first is None
    del series[days[2]]
    series[date(2010, 1, 8)] = 103
    assert marks(days, series, 1) is None


def test_original_cut_and_timing_interpolation():
    series = {}
    add(series, "DXY", "2026-12-15", "1")
    add(series, "DXY", "2026-12-16", "2")
    assert series == {date(2026, 12, 15): 1}
    assert quartiles([2, 3, 4, 9]) == (2.75, 3.5, 5.25)


def test_last_reversal_can_be_a_tie_after_several_crossings():
    days = [date(2020, 1, i) for i in range(2, 9)]
    series = dict(zip(days, (100, 102, 97, 102, 101, 100, 99), strict=True))
    up = marks(days, series, 1)
    down = marks(days, series, -1)
    assert up.best_date == up.first == days[1]
    assert (up.favourable_count, up.last_session, up.last, up.reversal) == (3, 4, days[4], days[5])
    assert down.favourable_count == 2 and down.last == days[-1] and down.reversal is None
    tied = marks([days[0], days[5]], series, -1)
    assert tied.favourable_count == 0 and tied.best_date is tied.last is tied.reversal is None


def test_public_path_comparison():
    market_paths()


def test_miss_context_excludes_entry_and_later_news():
    case = SimpleNamespace(
        id="a",
        decision="2001-01-31",
        entry="2001-02-01",
        end="2001-03-02",
        trend="bear",
        favourable_extreme=1,
        sign=-1,
        horizon=21,
    )
    sources = {
        ("a", "2001-01-31"): dict(
            favourable_count="1", last="2001-03-01", best_date="2001-03-01", reversal="2001-03-02"
        )
    }
    decisions = [("2001-02-01", "hike"), ("2001-03-02", "cut"), ("2001-03-03", "cut")]
    states = [("2001-01-31", "bear"), ("2001-02-28", "bull"), ("2001-03-30", "bear")]
    record, text = chronology(case, sources, decisions, states)
    assert record["fed_changes"] == "2001-03-02 cut" and "hike" not in text
    assert record["spx_other_month_end"] == "2001-02-28" and record["spx_other_trend"] == "bull"
    assert "below entry" in text and "2001-03-03" not in text
