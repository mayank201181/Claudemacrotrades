"""Guard the Scanner clock, overlapping calendar gates and exposure sensitivities."""

import pandas as pd
import pytest

from research.c14 import calendar_events
from . import scanner_checks as checks


def sample_rows():
    return pd.DataFrame(dict(
        symbol=["WTI", "HenryHub", "SPX", "US 2s10s"],
        known_date="2018-01-12", entry_date="2018-01-12", next_date="2018-01-16",
        exit5="2018-01-22", exit10="2018-01-29", meeting_date="2018-01-16", data_date="2018-01-23",
        c1=[1, 1, 1, 1], c2=[1, 1, 1, 1], c3=1, c4=0, c5=0, c6=[1, 0, 0, 1], c7=1),
        index=[11, 29, 31, 32])


def test_calendar_change_tags_survive_proxy_while_price_evidence_does_not():
    frame = sample_rows()
    out = checks.eligibility(frame, "i3+")
    assert out.index.equals(frame.index)
    assert out.proxy_ok.tolist() == [True, False, True, True]
    assert out.calendar_change_only.tolist() == [True, False, False, True]
    assert checks.eligibility(frame, "i6+7").proxy_ok.tolist() == [False, False, False, True]
    assert checks.eligibility(frame, "i2+7").proxy_ok.tolist() == [False, False, True, True]


def test_count_announcement_by_actual_session_and_relevant_tag():
    frame = sample_rows()
    rows = checks.exposure(frame, "i3+")
    assert rows.by_next_close.all() and rows.by5.all() and rows.episode.nunique() == 1
    assert rows.dgs2.sum() == rows.equity.sum() == 1
    assert not checks.exposure(frame, "i2+7").by5.any()
    frame["data_date"] = frame.exit5
    assert checks.exposure(frame, "i2+7").by5.all()
    frame["data_date"] = frame.entry_date
    with pytest.raises(ValueError, match="post-entry"):
        checks.exposure(frame, "i2+7")


def test_schedule_rechecks_as_of_and_rejects_invented_absence(monkeypatch):
    frame = sample_rows().iloc[[0]].drop(columns=["meeting_date", "data_date"])
    frame["c2"] = -1
    dates = pd.DataFrame(dict(meeting_date=["2018-01-16"], meeting_name=["meeting"],
                              data_date=[None], data_name=[None]), index=frame.index)
    monkeypatch.setattr(calendar_events, "load", lambda: (set(), {("US", "meeting", "2018-01-12"):
                                                                   {("2018-01-16", "meeting")}}))
    assert checks.schedule(frame, dates).meeting_date.iloc[0] == "2018-01-16"
    frame["c2"] = 0
    with pytest.raises(ValueError, match="C14"):
        checks.schedule(frame, dates)


def test_crossed_thresholds_use_the_signal_side_and_date_floor():
    s = {"dates5": 10, "n5": 20, "median5": .65}
    assert checks.classification(s, 5, -1, (-.5, .60)) == "reversal"
    assert checks.classification(s, 5, -1, (-.5, .65)) == "nothing"
    assert checks.classification(s, 5, 1, (-.5, .60)) == "continuation"
    assert checks.classification(dict(s, dates5=9), 5, 1, (-.5, .60)) == "thin"


def test_restore_rechecks_full_c14_sample_and_crosses_both_daily_references(tmp_path):
    dates = ["2004-01-02", "2004-01-02", "2004-11-02"]
    dates += [day.date().isoformat() for day in pd.date_range("2005-01-01", periods=20)]
    returns = [1.] * 3 + [-1.] * 11 + [-.2] * 9
    events = pd.DataFrame(dict(cell=13018, c1=1, c2=0, c3=0, c4=0, c5=0, c6=1, c7=0,
                               entry_date=dates, recorded2=returns, recorded5=returns, recorded10=returns))
    old = pd.DataFrame({"q25": -.7, "q75": .7}, index=[2, 5, 10])
    current = {}
    ref = dict(cell=13018, test="1")
    for h in (2, 5, 10):
        current[f"base_q25_h{h}"] = -.15 if h == 2 else -.6
        current[f"base_q75_h{h}"] = .6
        ref[f"with_n{h}"] = 23
        ref[f"with_dates{h}"] = 22
        ref[f"with_median{h}"] = -.2
    target = tmp_path / "c14/inclusive/directional.csv"
    target.parent.mkdir(parents=True)
    pd.DataFrame([ref]).to_csv(target, index=False)
    restored = checks.restore(tmp_path, events, "i1", old, current)
    assert restored["entry"] == "full_C14" and restored["dates5"] == 22
    assert restored["old_read2"] == "nothing" and restored["read2"] == "reversal"
    assert restored["read5"] == restored["read10"] == "nothing"
    with pytest.raises(AssertionError):
        checks.restore(tmp_path, events.iloc[3:], "i1", old, current)
