"""Acceptance and date-boundary regressions. No network or C09 checkout required."""
import subprocess
import sys
from datetime import date, datetime, timedelta
from hashlib import sha256
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from scripts.c09_odds import markets, refresh, snapshot

CUT = date(2026, 12, 16)
DAY = timedelta(days=1)
NOW = datetime(2027, 3, 1, 18, tzinfo=refresh.NY)


def run(tmp_path, day):
    refresh.run(tmp_path / "cache", tmp_path / "out", as_of=day, now=NOW, offline=True)
    return {r["id"]: r for r in refresh.read(tmp_path / "out/odds_now.csv")}


def close(tmp_path, day, final=.9, **changes):
    """Synthetic, dimensionless path relative to its own running high."""
    cache = tmp_path / "cache"
    tapes, flags = refresh.inputs(cache)
    index = pd.bdate_range(end=day, periods=300)
    spx = pd.Series(np.ones(len(index)), index=index)
    spx.iloc[-1] = final
    state = markets.flags({name: spx for name in markets.TICKERS}, {day - DAY: 1}, day)
    flags[day] = dict(state, prior_day_phase="EQ+", fed_phase="pause", **changes)
    refresh.save_inputs(cache, tapes, flags)


def test_original_cut_cli(tmp_path):
    # Independent projection of PR #660 at 7aee7136. The second check also covers
    # all 101 columns, their order, blanks, explanations and full numeric precision.
    subprocess.run([sys.executable, str(Path(refresh.__file__)), "--as-of", str(CUT),
                    "--offline", "--out", str(tmp_path), "--cache", str(tmp_path / "empty")],
                   check=True, cwd=tmp_path)
    path = tmp_path / "odds_now.csv"
    expected = refresh.read(Path(__file__).parent / "fixtures/c09_dec16.csv")
    result = refresh.read(path)
    assert len(result) == len(expected) == 20
    assert [{k: r[k] for k in expected[0]} for r in result] == expected
    assert sha256(path.read_bytes()).hexdigest() == "89bd571e6d70ee32ec1eb27425c21462b962693c6c73228c4c2e48f9c3c317e7"
    md = (tmp_path / "odds_now.md").read_bytes()
    assert sha256(md).hexdigest() == "50841316d94c36f57ae3948ead311a6892bcda0820b9d2f6f42081cb9ebc1d57"


def test_spx_recovers_inside_ten_percent(tmp_path):
    before = run(tmp_path, CUT)["Q09"]
    assert (before["status"], before["latest_turn_still_opposite"]) == ("fresh", "True")
    close(tmp_path, CUT + DAY, final=.900001)
    after = run(tmp_path, CUT + DAY)["Q09"]
    assert before["leg1_qualifying_turn"] == after["leg1_qualifying_turn"]
    assert (after["releases_met"], after["state_met"]) == ("True", "False")
    assert (after["status"], after["switched_on"], after["analogue_n"]) == ("inactive", "False", "")
    close(tmp_path, CUT + 2 * DAY, final=.9)
    # Intramonth history does not consume the next retained onset.
    assert run(tmp_path, CUT + 2 * DAY)["Q09"]["status"] == "fresh"


def test_roll_month_only_once_and_keep_history_fixed(tmp_path):
    end = date(2026, 12, 31)
    close(tmp_path, end)
    december = run(tmp_path, end)["Q09"]
    assert (december["partial_month"], december["status"]) == ("False", "fresh")
    assert december["prior_month_end"] == "2026-11-30"
    jan = date(2027, 1, 4)
    close(tmp_path, jan)
    january = run(tmp_path, jan)["Q09"]
    assert (january["partial_month"], january["status"]) == ("True", "continuing")
    assert january["previous_retained_onset"] == january["run_start"] == str(end)
    assert (january["run_month_number"], january["analogue_n"], january["analogue_current_run"]) == ("2", "166", "0")
    assert january["grade"] == december["grade"]


def test_year_end_categories_if_each_market_condition_holds(tmp_path):
    # C09 month_end.csv, left unchanged by post-cut news inside the minimum lag.
    expected = {"fresh": {"Q04", "Q09", "Q13"}, "continuing": {"Q01", "Q10", "Q12", "Q18", "Q19"},
                "cooldown": {"Q16"}, "inactive": {"Q03", "Q06", "Q08", "Q17"},
                "unknown": {"Q02", "Q05", "Q07", "Q11", "Q14", "Q15", "Q20"}}
    end = date(2026, 12, 31)
    # Bull and bear are mutually exclusive. Evaluate each question on the applicable path.
    paths = {}
    for bull in (False, True):
        close(tmp_path, end, bull=bull, high_rv=True, DXY_above_ma=True, NDX_above_ma=True, RUT_above_ma=True)
        paths[bull] = run(tmp_path, end)
    for status, ids in expected.items():
        for k in ids:
            row = paths[paths[True][k]["state"] != "bear"][k]
            assert row["status"] == status, k


def test_strict_spacing_and_no_double_count_of_a_suppressed_onset(tmp_path):
    tapes, states = refresh.inputs(tmp_path)
    days, sessions, partial = refresh.schedule(NOW, CUT)
    questions = refresh.read(refresh.FROZEN / "odds_map.csv")
    samples = {(r["id"], r["status"]): r for r in refresh.read(refresh.FROZEN / "analogues.csv")}
    q = next(r for r in questions if r["id"] == "Q09")
    for gap, expected in ((270, "cooldown"), (271, "fresh")):
        q["retained_onset"] = str(CUT - gap * DAY)
        now = snapshot.observe(q, days, sessions, states, tapes, samples, partial)
        assert now["status"] == expected
        assert now["previous_retained_onset"] == CUT - gap * DAY


def test_missing_and_stale_inputs_take_precedence(tmp_path):
    day = CUT + DAY
    close(tmp_path, day, DXY=str(CUT - DAY), slope_close=str(CUT - DAY))
    rows = run(tmp_path, day)
    for key, field in (("Q10", "target_stale"), ("Q12", "state_stale"), ("Q07", "leg2_stale")):
        assert rows[key][field] == "True"
        assert rows[key]["status"] == "unknown"
        assert rows[key]["switched_on"] == rows[key]["analogue_hits"] == ""
    assert rows["Q15"]["status"] == "unknown"  # six qualifying assessments although fresh enough
    assert rows["Q10"]["state_met"] == rows["Q12"]["state_met"] == ""
    assert rows["Q10"]["target_age_sessions"] == "2"


def test_future_input_cannot_change_earlier_cut(tmp_path):
    cache = tmp_path / "cache"
    tapes, flags = refresh.inputs(cache)
    tapes["2378"].append(snapshot.Report("2378", date(2026, 11, 1), CUT + DAY, 1, 1))
    refresh.save_inputs(cache, tapes, flags)
    close(tmp_path, CUT + DAY)
    assert run(tmp_path, CUT)["Q09"]["leg1_latest_side"] == "-1"
    q = run(tmp_path, CUT + DAY)["Q09"]
    assert q["leg1_latest_side"] == "1" and q["leg1_qualifying_turn"] == "2026-08-18"
    assert (q["later_opposite_turn"], q["latest_turn_still_opposite"]) == ("True", "False")


def test_missing_prices_paid_expires_without_a_substitute(tmp_path):
    for day in (date(2026, 12, 31), date(2027, 1, 29), date(2027, 2, 1), date(2027, 2, 2)):
        close(tmp_path, day)
    before, after = (run(tmp_path, date(2027, 2, d)) for d in (1, 2))
    for key in ("Q06", "Q16"):
        assert before[key]["leg1_stale"] == "False"
        assert after[key]["leg1_stale"] == "True"
        assert after[key]["status"] == "unknown" and after[key]["switched_on"] == ""


def test_window_and_staleness_are_inclusive():
    first, last = CUT - 270 * DAY, CUT - 30 * DAY
    tape = [snapshot.Report("s", (d.replace(day=1) - DAY).replace(day=1), d, side, 0)
            for d, side in ((first, 1), (last, -1), (last + DAY, -1))]
    leg = snapshot.leg(tape, "test", 1, CUT, first, last)
    assert leg["reports"] == 2 and leg["qualifying_turn"] == first
    assert leg["opposite_in_window"] == last and leg["opposite_since"] == last + DAY
    for age, expected in ((62, False), (63, True)):
        record = snapshot.Report("s", date(2026, 9, 1), CUT - age * DAY, 0, 1)
        assert snapshot.leg([record], "test", 1, CUT, first, last)["stale"] is expected
    record = snapshot.Report("s", date(2026, 8, 1), CUT, 0, 1)
    for age, expected in ((125, False), (126, True)):
        day = date(2026, 8, 31) + age * DAY
        assert snapshot.leg([record], "test", 1, day, first, last)["stale"] is expected


def test_no_live_bars_or_fallback_to_stale_session(tmp_path):
    assert refresh.schedule(datetime(2026, 12, 28, 16, 59, tzinfo=refresh.NY))[0][-1] == date(2026, 12, 24)
    assert refresh.schedule(datetime(2026, 12, 28, 17, tzinfo=refresh.NY))[0][-1] == date(2026, 12, 28)
    with pytest.raises(ValueError, match="not finished"):
        refresh.schedule(datetime(2026, 12, 17, 16, tzinfo=refresh.NY), CUT + DAY)
    run(tmp_path, CUT)
    before = (tmp_path / "out/odds_now.csv").read_bytes()
    with pytest.raises(ValueError, match="SPX"):
        run(tmp_path, CUT + DAY)
    assert before == (tmp_path / "out/odds_now.csv").read_bytes()
