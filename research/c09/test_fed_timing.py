"""Announcements take effect in this calendar on the published day, with a six-month pause."""
from datetime import date

from audit_release import fed_replay
from fed_timing import announcement, anniversary, phase


def test_month_lengths_and_pause_boundary():
    last = date(2019, 8, 31)
    assert anniversary(last) == date(2020, 2, 29)
    assert anniversary(date(2018, 8, 31)) == date(2019, 2, 28)
    history = [(last, -1)]
    assert phase(history, date(2019, 8, 30)) == (None, "unknown")
    assert phase(history, date(2019, 8, 31)) == (last, "cutting")
    assert phase(history, date(2020, 2, 28)) == (last, "cutting")
    assert phase(history, date(2020, 2, 29)) == (last, "pause")
    history.append((date(2020, 2, 29), 1))
    assert phase(history, date(2020, 2, 29))[1] == "hiking"


def test_clock_has_to_be_printed():
    d = date(2008, 10, 8)
    action = " The Committee decided today to lower its target"
    assert announcement("October 08, 2008 For release at 7:00 a.m. EDT"+action, d, -1) == ("lower", "07:00")
    assert announcement("October 8, 2008 For immediate release"+action, d, -1) == ("lower", "")


def test_dates_with_affected_onsets():
    fed_replay()
