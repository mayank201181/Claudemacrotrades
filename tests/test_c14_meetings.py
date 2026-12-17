"""Offline clocks and arithmetic for the separate C14 scheduled meeting census."""
from pathlib import Path
import re

import numpy as np
import pandas as pd
import pytest

from research.c14 import meetings as m
from research.c14.meetings_sources import BANK, LIBRARY


def tape():
    # Small alternating moves, then a visibly positive run-up.
    days = pd.bdate_range("2022-01-03", periods=300)
    levels = 100 + np.arange(300) / 30 + np.cos(np.arange(300))
    levels[245:251] = [100, 101, 102, 103, 104, 106]
    levels[251:255] = [99, 108, 97, 101]
    return pd.Series(levels, index=days)


def test_library_scope():
    root = Path(__file__).resolve().parents[1]
    migration = (root / "supabase/migrations/016_event_library.sql").read_text()
    releases = set(re.findall(r"\('([A-Z_]+)', '[^']+', '[A-Z]+', 'cb',", migration))
    assert {LIBRARY.get(k, k) for k in BANK} == releases - {"US_FOMC_MINUTES"}
    assert len(set(BANK.values())) == 19


def test_scale_and_quantiles_stop_at_the_pre_close():
    x = tape()
    full = m.state(x)
    pd.testing.assert_frame_equal(m.state(x.iloc[:251]), full.iloc[:251])
    pct = x.pct_change().mul(100)
    s = full.iloc[250]
    assert s.pre_pct == pytest.approx(6)
    assert s.pre_sd == pytest.approx(6 / (pct.iloc[231:251].std() * np.sqrt(5)))
    assert s.sd60 == pytest.approx(pct.iloc[191:251].std())
    assert s.q1 == pytest.approx(full.pre_sd.iloc[:250].abs().quantile(1/3))
    assert pd.isna(m.state(x * 0 + 100).pre_sd.iloc[-1])


def test_price_clocks_skip_an_exact_roll_and_keep_post_only_separate():
    x = tape()
    marks = (x.index + pd.Timedelta(hours=17)).tz_localize("America/New_York").tz_convert("UTC")
    events = pd.DataFrame([dict(bank="RBNZ", date=x.index[251].date().isoformat(),
                                release_utc=marks[251].isoformat())])
    result = m.measure(events, {"RBNZ": ("NZDUSD", x, "America/New_York", "17:00", "NY 17")}).iloc[0]
    assert result.skip_tie
    assert result.day0 == x.index[252].date().isoformat()
    assert result.pre_date == x.index[250].date().isoformat()
    assert result.inclusive_2_pct == pytest.approx(100*(97/106-1))
    assert result.after_2_pct == pytest.approx(100*(101/108-1))
    assert result.plus_2_pct == pytest.approx(100*(101/106-1))
    assert result.inclusive_2_mae == pytest.approx(result.inclusive_2_sd)


def test_path_has_signed_excursions_and_rejects_incomplete_or_gappy_windows():
    x = tape()
    down = m._path(x, 250, 251, 2, 1, -1)
    assert down["mfe"] == pytest.approx(100*7/106/np.sqrt(2))
    assert down["mae"] == pytest.approx(-100*2/106/np.sqrt(2))
    assert m._path(x, 298, 299, 2, 1, 1) == {}
    assert m._path(x, 250, 251, 2, 0, 1) == {}
    assert m._path(x.drop(x.index[251:272]), 250, 251, 2, 1, 1) == {}


def test_runup_threshold_sign_and_coincident_dates():
    t = pd.DataFrame(dict(bank="Fed", source="C12", action="hold", clock="NY 17", pre_pct=[1, -1, -1, 1],
                          schedule_known=True, survey_timing="pre_release",
                          pre_sd=[1.5, -1.5, -1., .5], survey_bp=[0, np.nan, 10, -10],
                          market_bp=[12.49, -12.50, np.nan, 0], d03_hike=False,
                          trailing_tercile=3, meeting_tercile=3))
    _, strata, _, sizes = m.masks(t)
    assert sizes["big"].tolist() == [True, True, False, False]
    assert sizes["daily_big"].tolist() == [True, True, True, False]
    assert strata["pricing_miss"].tolist() == [False, True, False, False]
    assert strata["survey_match"].tolist() == [True, False, False, False]
    data = np.array([[1, 1, -1, -.5, 0, -.5], [2, -1, 1, .5, 0, -.5],
                     [2, -1, -2, -1, 1, 0], [3, 1, 0, 0, .5, -.5]])
    s = m._summary(data)
    assert (s["first_n"], s["second_n"], s["reversed"]) == (1, 3, 2)
    assert s["thin"] and (s["up"], s["down"], s["n"]) == (1, 2, 4)
    assert s["aligned_sd"] == -.25


def test_schedule_sensitivity_needs_a_prior_active_notice(tmp_path):
    import json

    path = tmp_path / "calendar.json"
    dates = [
        ["US", "meeting", "2025-01-01", "2025-01-02", "FOMC", "calendar", ""],
        ["US", "meeting", "2025-01-03", "2025-01-09", "FOMC speech", "calendar", ""],
        ["US", "meeting", "2025-01-15", "2025-01-16", "FOMC", "calendar", ""],
        ["US", "meeting", "2025-01-01", "2025-01-23", "FOMC", "calendar", "2025-01-18"],
    ]
    path.write_text(json.dumps({"dates": dates}))
    t = pd.DataFrame(dict(event="US_FOMC_DECISION", date=[r[3] for r in dates],
                          pre_date=["2025-01-01", "2025-01-08", "2025-01-14", "2025-01-22"]))
    assert m.known_schedule(t, path).tolist() == [True, False, False, False]
    path.write_text(json.dumps({"dates": [
        ["CN", "meeting", "2025-01-01", "2025-01-02", "LPR", "calendar", ""],
        ["CN", "meeting", "2025-01-03", "2025-01-09", "PBoC", "calendar", ""],
    ]}))
    assert m.known_schedule(t.assign(event="CN_LPR"), path).tolist() == [True, False, False, False]


def test_forward_notices_use_publication_and_apply_revisions_prospectively():
    from research.c14.calendar_boe import boe
    from research.c14.calendar_rbi import rbi

    records, spans = [], []
    for issuer in (boe, rbi):
        issuer(lambda *row: records.append(row), lambda *row: spans.append(row))
    assert all(row[2] < row[3] for row in records)
    assert all(row[2] <= row[3] for row in spans)
    assert len({(r[0], r[3]) for r in records}) == len(records)
    by_day = {(r[0], r[3]): r for r in records}
    assert by_day["GB", "2009-07-09"][2] == "2009-06-18"
    assert by_day["GB", "2015-08-06"][2] == "2015-07-23"
    assert by_day["GB", "2024-06-20"][2] == "2024-05-10"
    assert by_day["IN", "2016-12-06"][6] == by_day["IN", "2016-12-07"][2] == "2016-10-19"
    assert by_day["IN", "2017-02-07"][6] == by_day["IN", "2017-02-08"][2] == "2016-12-22"
    assert by_day["IN", "2024-10-09"][2] == "2024-08-23"


def test_uncertain_time_excludes_intervening_same_day_fix():
    marks = pd.bdate_range(end="2017-09-29 12:15", periods=90, tz="UTC")
    day = pd.Timestamp("2017-09-22T00:00Z")
    upper = day + pd.Timedelta(hours=13, minutes=41)
    a, b = m.window(marks, upper, day)
    assert str(marks[a].date()) == "2017-09-21"
    assert str(marks[b].date()) == "2017-09-25"
    assert m.window(marks, upper) == (a + 1, b)
