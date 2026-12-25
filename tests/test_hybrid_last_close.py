"""Hybrid fills Yahoo's empty newest cash-index close from the finished session's own quote. Network free."""
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import pytest

from hybrid import market_sources as ms

SEOUL = ZoneInfo("Asia/Seoul")
NOW = datetime.now(timezone.utc)
DAY = (NOW - timedelta(days=1)).astimezone(SEOUL).date()


def at(hour, minute=0):
    return int(datetime(DAY.year, DAY.month, DAY.day, hour, minute, tzinfo=SEOUL).timestamp())


def chart(quote, end=None):
    return dict(timestamp=[at(9) - 86400, at(9)], indicators=dict(quote=[dict(close=[10., None])]),
                meta=dict(regularMarketPrice=12.5, regularMarketTime=quote,
                          currentTradingPeriod=dict(regular=dict(start=at(9), end=end or at(15, 30)))))


@pytest.mark.parametrize("ticker,quote,expected", [
    ("^KS11", at(15, 35), 12.5), ("^KS11", at(15, 29), None), ("SPY", at(15, 35), None)])
def test_only_a_finished_session_fills_the_blank(ticker, quote, expected):
    values = {}
    ms._fill_last(values, ticker, chart(quote), SEOUL)
    assert values.get(DAY.isoformat()) == expected


def test_nikkei_uses_the_publisher_never_the_next_session_quote(monkeypatch):
    values = {}
    monkeypatch.setattr(ms, "_nikkei", lambda s, e: ({DAY.isoformat(): 11.}, {}))
    ms._fill_last(values, "^N225", chart(at(15, 35)), SEOUL)
    assert values == {DAY.isoformat(): 11.}
    monkeypatch.setattr(ms, "_nikkei", lambda s, e: 1 / 0)
    values = {}
    ms._fill_last(values, "^N225", chart(at(15, 35)), SEOUL)
    assert values == {}
