"""EIA archive clocks and transcribed columns, using synthetic quantities."""

from datetime import date

import pytest

from audit_release import fuel_history
from fuel_history import direction, latest_issue, parse


def test_year_and_week_dated_by_heading_including_footnote():
    sample = """Balance Sheet, Week Ending 10/7/2016
    Four-Week Averages
    9/30/161 Difference1 10/9/151 Difference1 Percent 10/7/16 10/9/15
    10/7/16 10/7/16 10/9/15 Change
    Crude Oil Supply
    Products Supplied
    (26) Total12 ........... 14,000 R 13,999 1 15,000 -1,000
    """
    d = date(2016, 10, 13)
    assert parse(sample, d) == (date(2016, 10, 7), d, 14000, 13999, 15000)
    with pytest.raises(AssertionError):
        parse(sample.replace("10/9/151", "10/8/151"), d)
    with pytest.raises(AssertionError):
        parse(sample.replace("13,999", "12,999"), d)


def test_future_reprint_is_unavailable():
    records = [(date(2015, 1, 13), 4), (date(2016, 1, 7), 5)]
    assert latest_issue(records, date(2015, 1, 12)) is None
    assert latest_issue(records, date(2015, 1, 13)) == 4
    assert latest_issue(records, date(2016, 1, 7)) == 5


def test_annual_change_is_based_on_means_of_the_same_calendar_month():
    groups = [[i] * n for i, n in enumerate([4, 5] * 7)]
    values = dict(enumerate([10] * 7 + [10, 11, 8, 7, 8, 10, 11]))
    assert direction(groups, values) == 1
    assert direction(groups, {i: 10 for i in range(14)}) == 0


def test_fuel_checks_in_release():
    fuel_history()
