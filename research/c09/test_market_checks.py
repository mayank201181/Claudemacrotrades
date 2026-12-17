"""Calendar, information-lag, endpoint and publication boundaries for the market check."""
from datetime import date, timedelta
from math import isclose
import pytest

from audit_release import market_replay
from market_checks import Tape, high, indicator, releases, slope, vintage, vol, LAUNCH

DAY = timedelta(days=1)


def test_history_and_ties():
    assert vintage([]) == "missing"
    assert vintage([LAUNCH-DAY]) == "prelaunch"
    assert vintage([LAUNCH-DAY, LAUNCH]) == "mixed"
    assert vintage([LAUNCH]) == "postlaunch"
    prior = list(range(252))
    assert high(prior+[200.8]) == 0 and high(prior+[200.8001]) == 1
    assert high([1]*253) == indicator([1]*200, "bull") == indicator([1]*273, "rv") == 0
    assert isclose(vol([1., 2., 3.]), 1.)
    assert indicator([1]*272+[2], "rv") == 1
    with pytest.raises(AssertionError):
        high(prior)


def test_exact_dates_and_calendar_gaps():
    d = date(2024, 1, 5)
    tape = Tape({d: 10, d+3*DAY: 9, d+11*DAY: 8})
    assert tape.drawdown(d+3*DAY) == 1 and tape.drawdown(d+11*DAY) == 0
    assert tape.drawdown(d+DAY) is None
    assert tape.window(d+4*DAY, 2) == []
    assert tape.window(d+4*DAY, 2, 1) == [d, d+3*DAY]
    assert tape.window(d+11*DAY, 2) == []
    assert tape.on_dates([d, d+DAY], "bull") is None


def test_known_dates_and_overlapping_lags():
    fri, tue = date(1989, 12, 29), date(1990, 1, 2)
    path = releases({"US10Y": {fri: 3, tue: 2}, "US2Y": {fri: 1, tue: 2, tue+DAY: 1}})
    # A shorter new lag cannot pre-empt the pending older item. Latest close wins on the same date.
    assert slope(path, tue+DAY) == (None, None, None)
    pub = fri+14*DAY
    assert slope(path, pub) == slope(path, pub+7*DAY) == (tue, pub, 0)
    assert slope(path, pub+8*DAY) == (None, None, None)
    path = releases({"US10Y": {tue: 3}, "US2Y": {tue: 2}})
    assert slope(path, tue) == (None, None, None)
    assert slope(path, tue+DAY) == (tue, tue+DAY, 1)


def test_daily_market_archive():
    market_replay()
