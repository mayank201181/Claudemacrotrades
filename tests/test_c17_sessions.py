"""No network. Cross-check the official holiday notices and a synthetic NSE feed."""
from datetime import date, timedelta

import holidays
import numpy as np
import pytest
import requests

from seasonality import alignment, build, sessions_2027


def sessions(market, year=2027):
    return {d for month in range(1, 13) for d in alignment._month(market, year, month)}


@pytest.mark.parametrize("market,venue", [("HKD","XHKG"), ("CNH","XHKG"), ("IDR","XIDX"), ("TWD","XTAI")])
def test_all_exchange_days(market, venue):
    year = 2027
    closed = holidays.financial_holidays(venue, years=year)
    days = (date(year, 1, 1) + timedelta(days=i) for i in range(365))
    assert sessions(market) == {d for d in days if d.weekday() < 5 and d not in closed}
    assert not sessions(market, 2028)
    assert sessions("FX+"+market) == sessions(market) & sessions("FX")


def test_interbank_weekends_and_exchange_specific_month_ends():
    calendar = holidays.country_holidays("CN", years=2027)
    days = (date(2027, 1, 1) + timedelta(days=i) for i in range(365))
    expected = {d for d in days if calendar.is_working_day(d)}
    assert sessions("CNY") == expected
    assert sessions("FX+CNY") == expected & sessions("FX")
    assert alignment._month("CNY", 2027, 1)[-1].day == 31
    assert alignment._month("FX+CNY", 2027, 1)[-1].day == 29
    assert len(sessions("IDR")) == 241
    assert alignment._month("TWD", 2027, 2)[:2] == (date(2027,2,1), date(2027,2,11))
    assert alignment._month("TWD", 2027, 12)[-1].day == 30
    assert date(2027, 2, 5) in sessions("CNH") - expected  # shortened session in HK


def nse_rows():
    # Synthetic fixture, deliberately not a forecast of NSE holidays.
    days = [date(2027, 1, 26)] + [date(2027, m, 1) for m in range(2, 13)]
    return [dict(tradingDate=d.strftime("%d-%b-%Y"), weekDay=d.strftime("%A"), Sr_no=i)
            for i, d in enumerate(days, 1)]


class Reply:
    def __init__(self, rows, status=200):
        self.rows = rows
        self.status_code = status

    def json(self):
        return {"CM": self.rows}


@pytest.mark.parametrize("bad", [[], nse_rows()[:3], nse_rows()+nse_rows()[:1],
                                 [dict(nse_rows()[0], tradingDate="26-Jan-2026")]+nse_rows()[1:],
                                 [dict(nse_rows()[0], weekDay="Friday")]+nse_rows()[1:], None])
def test_india_uses_the_circular_until_the_website_has_a_valid_table(monkeypatch, bad):
    def feed(*args, **kwargs):
        if bad is None:
            raise requests.Timeout()
        return Reply(bad)

    monkeypatch.setitem(sessions_2027.CLOSED, "INR", sessions_2027.CLOSED["XNSE"])
    circular = sessions("XNSE")
    monkeypatch.setattr(requests, "get", lambda *a, **kw: Reply(nse_rows()))
    alignment.load_india_2027()
    assert sessions("INR") and date(2027, 1, 26) not in sessions("INR")
    assert sessions("FX+INR") == sessions("INR") & sessions("FX")
    monkeypatch.setattr(requests, "get", feed)
    alignment.load_india_2027()
    assert sessions("INR") == circular and sessions("FX+INR") == circular & sessions("FX")
    assert date(2027, 3, 10) not in circular and date(2027, 3, 1) in circular
    assert sessions("INR", 2026) and not sessions("INR", 2017)


@pytest.mark.parametrize("status", [206, 302, 403])
def test_partial_or_redirect_keeps_the_circular(monkeypatch, status):
    monkeypatch.setitem(sessions_2027.CLOSED, "INR", frozenset())
    monkeypatch.setattr(requests, "get", lambda *a, **kw: Reply(nse_rows(), status))
    alignment.load_india_2027()
    assert sessions("INR") == sessions("XNSE")


def test_upcoming_unsupported_year_visible_before_roll(tmp_path):
    dates = np.arange("2019-01-01", "2027-12-31", dtype="datetime64[D]")
    dates = dates[np.is_busday(dates)]
    meta = dict(id="TEST", unit="price", asset_class="FX", calendar="FX+TWD", status="ok")
    result = build.build({"asof":str(dates[-1])}, [(meta, dates, np.arange(len(dates))+1)], tmp_path)
    assert result["month_end_unsupported"] == [{"calendar":"FX+TWD", "year":"2028"}]
    assert result["series"][0]["month_end_5d"][1] is None
