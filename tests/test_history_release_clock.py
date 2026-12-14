"""All clocks and observations are generated here. No network or vendor levels."""
from datetime import datetime, timedelta
from functools import lru_cache
from urllib.error import HTTPError

import pytest

from countries import fetch_all
from history import country_feed
from history.engine import blank, freshness, observation
from history.extensions import universe
from history.run import refresh
from history.store import unpack


@lru_cache(maxsize=1)
def catalogue():
    return {r["id"]: r for r in universe()}


def grade(key, now, last="2026-12-10"):
    spec = catalogue()[key]
    return freshness(dict(blank(spec), last=last), *observation(spec, now), now=now)


EARLY = datetime.fromisoformat("2026-12-14T00:30Z")
LATE = datetime.fromisoformat("2026-12-14T22:07Z")


@pytest.mark.parametrize("key,early,late", [
    ("ESTR", "2026-12-10", "2026-12-11"),
    ("SONIA", "2026-12-09", "2026-12-10"),  # free BoE database via FRED
    ("SOFR", "2026-12-10", "2026-12-11"),
    ("SOFR99", "2026-12-10", "2026-12-11"),
    ("CRV_JP_GOV_10Y", "2026-12-11", "2026-12-11"),
    ("CRV_UK_GOV_10Y", "2026-12-10", "2026-12-11"),
    ("CRV_EU_GOV_10Y", "2026-12-10", "2026-12-11"),
    ("CRV_KR_GOV_10Y", "2026-12-10", "2026-12-11"),  # AsianBondsOnline
    ("CRV_CH_GOV_10Y", "2026-11-30", "2026-11-30"),
    ("SELIC", "2026-12-11", "2026-12-14"),
    ("CORRA", "2026-12-10", "2026-12-11"),
    ("AUON", "2026-12-11", "2026-12-11"),
    ("MYOR", "2026-12-10", "2026-12-11"),
    ("CRV_NO_GOV_10Y", "2026-12-10", "2026-12-11"),
])
def test_monday_clocks_and_browser_projection(key, early, late):
    for when, due in ((EARLY, early), (LATE, late)):
        row = grade(key, when, due)
        release = row["release"]
        assert release["due"] == due and not row["stale"]
        assert row["expected"] == ("2026-12-11" if when == EARLY else "2026-12-14")
        # Every release and every desk cutoff in the forecast must agree
        # with the writer recomputing the clock at exactly that instant.
        for stamp in dict.fromkeys([*row["next"], *(e[0] for e in release["at"])]):
            instant = datetime.fromisoformat(stamp)
            advance = max([0, *(n for t,n in release["at"] if t <= stamp)])
            assert grade(key, instant, due)["stale"] == advance


@pytest.mark.parametrize("key,stamp,due", [
    ("ESTR", "2026-12-14T07:00Z", "2026-12-11"),
    ("ESTR", "2026-04-07T06:00Z", "2026-04-02"),  # Easter & summer time
    ("SOFR", "2026-06-08T12:00Z", "2026-06-05"),
    ("SONIA", "2026-06-08T09:00Z", "2026-06-04"),
    ("SELIC", "2026-12-14T22:00Z", "2026-12-14"),
    ("SELIC", "2026-12-24T16:30Z", "2026-12-24"),
    ("CRV_CH_GOV_10Y", "2027-01-04T13:30Z", "2026-12-30"),
])
def test_begins_at_publication_even_between_market_closes(key, stamp, due):
    release = datetime.fromisoformat(stamp)
    before = grade(key, release - timedelta(seconds=1), due)["release"]["due"]
    assert before < due
    at = grade(key, release, before)
    assert at["release"]["due"] == due and at["stale"] > 0


def test_boe_announced_pause_keeps_business_days_and_projects_catchup():
    key = "CRV_UK_GOV_10Y"
    pause = grade(key, datetime.fromisoformat("2026-12-31T22:00Z"), "2026-12-17")
    assert not pause["stale"] and pause["raw_lag"] == 8
    assert pause["release"]["due"] == "2026-12-17"
    assert pause["release"]["at"][0] == ("2027-01-04T12:00:00Z", 8)
    after = grade(key, datetime.fromisoformat("2027-01-04T12:00Z"), "2026-12-17")
    assert after["stale"] == 8 and after["release"]["due"] == "2026-12-31"


def mock_ecb(monkeypatch, retry=None, unit="PC"):
    calls = []
    def request(key):
        calls.append(key[1])
        if retry and len(calls) == 1:
            return None, dict(http=retry)
        fields = "KEY,UNIT_MEASURE,UNIT_MULT,OBS_STATUS,TIME_PERIOD,OBS_VALUE"
        records = [f"EST.B.EU000A2X2A25.WT,{unit},0,A,{day},{len(day)}"
                   for day in ("2019-10-01","2026-12-09","2026-12-10")]
        return "\n".join([fields,*records]).encode(), dict(http=200)

    monkeypatch.setattr(fetch_all,"request_body",request)
    monkeypatch.setattr(country_feed.time,"sleep",lambda _: None)
    return calls


def test_same_estr_series_bounded_and_retried_only_on_transient_errors(monkeypatch):
    spec = catalogue()["ESTR"]
    calls = mock_ecb(monkeypatch, 503)
    warnings = []
    rows = country_feed.closes(spec,"2026-12-08","2026-12-11",warnings=warnings)
    assert [r[0] for r in rows] == ["2026-12-09","2026-12-10"]
    assert len(calls) == 2 and calls[0] == calls[1] and warnings == ["ecb_retry"]
    assert "/EST/B.EU000A2X2A25.WT?startPeriod=2019-10-01&endPeriod=2026-12-11" in calls[0]
    calls = mock_ecb(monkeypatch,403)
    with pytest.raises(HTTPError):
        country_feed.closes(spec,"2026-12-08","2026-12-11")
    assert len(calls) == 1
    mock_ecb(monkeypatch,unit="wrong")
    with pytest.raises(ValueError):
        country_feed.closes(spec,"2026-12-08","2026-12-11")


def test_writer_distinguishes_late_releases_from_outages(monkeypatch):
    class Store:
        index = None
        def __init__(self):
            self.bodies = {}

        def transfer(self, payload=None, **params):
            if payload is None:
                return self.index
            if "previous" in params:
                self.index = payload
            elif "receipt" not in params:
                self.bodies[params["id"]] = payload

        def load(self, item):
            return unpack(self.bodies[item["id"]])

    class Publisher:
        def prepare(self,*args):
            return self

        def fetch(self,ctx,spec,start,end):
            if spec["id"] == "IORB":
                return dict(primary=[[end,None,None,None,len(spec)]])
            return dict(primary=country_feed.closes(spec,start,end))

    spec = catalogue()["ESTR"]
    store = Store()
    mock_ecb(monkeypatch)
    def run(when):
        refresh(store,[spec,catalogue()["IORB"]],Publisher(),"append","1-1",when)
        return unpack(store.index)["series"][0]

    early = run(EARLY)
    assert early["status"] == "ok" and early["raw_lag"] == 1 and early["stale"] == 0
    intraday = run(datetime.fromisoformat("2026-12-14T07:00Z"))
    assert intraday["stale"] == 1 and intraday["release"]["due"] == "2026-12-11"
    mock_ecb(monkeypatch,403)
    outage = run(LATE)
    assert outage["status"] == "failed" and outage["failure_code"] == "http_403"
    assert outage["stale"] == 1 and outage["sha256"] == early["sha256"]
