"""Use the forecast event date even when the government misses it."""
from collections import Counter
from datetime import date, timedelta

from research.c14.calendar_data import data, payrolls
from research.c14.calendar_events import events_for, load


def test_us_payroll_schedule_as_announced():
    events, windows = [], []
    payrolls(lambda *row: events.append(row), lambda *row: windows.append(row))
    assert len(events) == len(windows) == 195
    assert events[0][2:4] == ("2008-02-02", "2008-03-07")
    assert events[-1][2:4] == ("2024-04-06", "2024-05-03")
    one = timedelta(days=1)
    for (cc, kind, seen, when, release, source), window in zip(events, windows):
        assert (cc, kind, release) == ("US", "data", "payrolls")
        prior = date.fromisoformat(source.removeprefix("USNFP-"))
        event = date.fromisoformat(when)
        assert seen == (prior + one).isoformat()
        assert 15 <= (event - prior).days <= 37 and event.weekday() < 5
        assert window == (cc, kind, seen, (event - one).isoformat())
    table = {row[-1]: row[3] for row in events}
    assert table["USNFP-20130906"] == "2013-10-04"
    assert table["USNFP-20131022"] == "2013-11-08"
    assert not {"2013-10-22", "2013-11-01"} & set(table.values())
    assert not any(first <= "2013-10-15" <= last for _, _, first, last in windows)


def test_us_published_schedules_are_positive_only():
    events, windows = [], []
    data(lambda *row: events.append(row), lambda *row: windows.append(row))
    schedules = [row for row in events if row[5].startswith("USCAL-")]
    assert Counter(row[4] for row in schedules) == {"CPI": 52, "JOLTS": 46, "payrolls": 41}
    assert len(windows) == 195
    for cc, kind, known, day, name, source in schedules:
        assert cc == "US" and kind == "data" and known < day
        assert date.fromisoformat(source[6:]) + timedelta(days=1) == date.fromisoformat(known)
    assert ("US", "data", "2012-11-15", "2012-12-14", "CPI", "USCAL-20121114") in schedules
    assert not any(day < "2012-12-01" for _, _, _, day, *_ in schedules)
    # January and March 2024 sections were last modified on different dates.
    assert ("US", "data", "2023-11-18", "2024-01-11", "CPI", "USCAL-20231117") in schedules
    assert ("US", "data", "2024-03-02", "2024-03-12", "CPI", "USCAL-20240301") in schedules


def test_replay_respects_ten_sessions_entry_and_notice_clock():
    calendar = load()

    def upcoming(day, after=None):
        return events_for({"id": "SPX"}, calendar, day, after)["data"]

    assert upcoming("2013-09-19") is False
    assert upcoming("2013-09-20") == ("2013-10-04", "US payrolls")
    assert upcoming("2013-10-08") is None  # the shutdown interrupted coverage
    assert upcoming("2012-12-03") == ("2012-12-07", "US payrolls")
    assert upcoming("2012-12-03", "2012-12-07") == ("2012-12-11", "US JOLTS")
    assert upcoming("2012-12-03", "2012-12-11") == ("2012-12-14", "US CPI")
    # The June section's modification date cannot give a same-day signal.
    assert upcoming("2021-06-08") is False
    assert upcoming("2021-06-09") == ("2021-06-10", "US CPI")
