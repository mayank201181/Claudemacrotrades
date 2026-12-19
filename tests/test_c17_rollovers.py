"""C17 A6. Freeze publication clocks and use generated, offline annual editions only."""
import datetime as dt
from hashlib import sha256
import io
from types import SimpleNamespace
from urllib.error import HTTPError

import pytest
import requests

from altdata import core
from altdata.sources import tsa
from attention import catalyst_inputs as catalysts
from countries import fetch_all as countries
from scripts.trendlabels import trendlabels as trend

HEADER = b"Date,2 Yr,5 Yr,10 Yr,30 Yr\n"
OLD = HEADER + b"".join(f"12/{d}/2026,1,2,3,4\n".encode() for d in range(28, 32))
NEW = HEADER + b"01/04/2027,2,3,4,5\n01/05/2027,3,4,5,6\n"
FRED = b"observation_date,DGS10\n" + b"".join(f"2026-12-{d},3\n".encode() for d in range(28, 31))


@pytest.fixture(params=[1, 4])
def now(request, monkeypatch):
    instant = dt.datetime(2027, 1, request.param, 22, 15, tzinfo=dt.timezone.utc)

    class Clock(dt.datetime):
        @classmethod
        def now(cls, tz=None):
            return instant.astimezone(tz)

    class Day(dt.date):
        @classmethod
        def today(cls):
            return instant.date()

    monkeypatch.setattr(countries, "datetime", Clock)
    monkeypatch.setattr(tsa, "dt", SimpleNamespace(datetime=Clock, date=Day))
    return instant


def test_52_week_input_does_not_cancel_an_edition(now):
    day = now.date().isoformat()
    meta = dict(generated=now.isoformat(), asof=day, entries=[day], horizons=[5, 10],
                series=[dict(id="USDJPY", status="ok", stale=0, last=day)], sha256={})
    files = {"seasonality/meta.json": (meta, "")}
    for name in ["upcoming.json", *(f"calendar_{g}.json" for g in catalysts.GROUPS)]:
        meta["sha256"][name] = name
        files["seasonality/" + name] = ({}, name)
    files["seasonality/upcoming.json"][0]["USDJPY"] = [[[-1]*10, [1]*10]]
    history = {str(y): [1]*52 for y in range(2016, 2026)}
    files["seasonality/calendar_fx.json"][0]["USDJPY"] = dict(w=history)
    out = catalysts.seasonality(files, now)
    # On Friday it is still W52 that is complete. On Monday Jan 4 it is W53.
    past = 1 if now.day == 1 else None
    assert out["USDJPY"] == {5: (past, -1), 10: (past, 1)}
    assert out["JPYUSD"][5] == (-1 if past else None, 1)


def treasury_server(monkeypatch, current, missing_old=False):
    calls = []

    def read(req, timeout):
        year = int(req.full_url.split(".csv/")[1].split("/")[0])
        calls.append(year)
        if year == 2027 and isinstance(current, bytes):
            return io.BytesIO(current)
        if year == 2027 or missing_old and year == 2026:
            raise HTTPError(req.full_url, current, "unavailable", {}, None)
        # Enough weekday bars to compute TL1 on the prior years alone.
        days = [dt.date(year, 12, 31) - dt.timedelta(days=i) for i in range(240)]
        return io.BytesIO(HEADER + b"".join(f"{d:%m/%d/%Y},1,2,3,4\n".encode()
                                            for d in days if d.weekday() < 5))

    monkeypatch.setattr(trend.urllib.request, "urlopen", read)
    monkeypatch.setattr(trend.time, "sleep", lambda _: None)
    monkeypatch.setattr(trend, "ASSETS", [a for a in trend.ASSETS if a["src"] == "treasury"])
    return calls


@pytest.mark.parametrize("current", [404, b"", HEADER, NEW])
def test_tl1_first_close_and_missing_edition(monkeypatch, now, current):
    calls = treasury_server(monkeypatch, current)
    doc = trend.build(now)
    assert not doc["errors"] and len(doc["rows"]) == 4
    assert (2027 in calls) == (now.day == 4)
    for row in doc["rows"]:
        assert row["last_date"] == ("2027-01-04" if now.day == 4 and current == NEW else "2026-12-31")
        assert row["sessions_behind"] == int(now.day == 4 and current != NEW)
        assert row["stale"] == bool(row["sessions_behind"])


def test_tl1_never_masks_missing_history_or_access_denial(monkeypatch):
    after = dt.datetime(2027, 1, 4, 23, tzinfo=dt.timezone.utc)
    treasury_server(monkeypatch, 404, missing_old=True)
    with pytest.raises(RuntimeError):
        trend.treasury(after)
    treasury_server(monkeypatch, 403)
    with pytest.raises(RuntimeError, match="source_blocked"):
        trend.treasury(after)


def us_curve(monkeypatch, now, current, old=OLD):
    rows = [r for r in countries.read_map() if r["country"] == "United States"
            and r["indicator"] in ("yield_10y", "yield_10y__pub")]
    stamp = now.isoformat()

    def batches(keys, *_):
        result = {}
        for key in keys:
            body = FRED if "fred.stlouisfed.org" in key[1] else old if key[1].endswith("2026.csv") else current
            if body is None:
                result[key] = b"", dict(http=404, error="HTTP 404", fetch_utc=stamp)
            else:
                result[key] = body, dict(http=200, sha256=sha256(body).hexdigest(), fetch_utc=stamp)
        return result

    monkeypatch.setattr(countries, "get_batches", batches)
    monkeypatch.setattr(countries, "HIST", {})
    cutoff = now.astimezone(catalysts.SGT).date().isoformat()
    doc, _ = countries.refresh(rows, {}, cutoff, 1, None, stamp)
    return doc["series"]["United States/yield_10y"]


@pytest.mark.parametrize("current", [None, b"", b"\xef\xbb\xbf\n", HEADER, NEW])
def test_countries_uses_actual_vintage_and_respects_ny_cut(monkeypatch, now, current):
    row = us_curve(monkeypatch, now, current)
    january = now.day == 4 and current == NEW
    assert row["observation_date"] == ("2027-01-04" if january else "2026-12-31")
    assert row["observation_age_days"] == (dt.date.fromisoformat(row["as_of"]) -
                                           dt.date.fromisoformat(row["observation_date"])).days
    assert row["publisher"]["used"]
    assert row["source_url"].endswith("2027.csv" if january else "2026.csv")
    assert row["publisher"]["feed_sha256"] == sha256(NEW if january else OLD).hexdigest()
    assert row["publisher"]["prior_year_sha256"] == sha256(OLD).hexdigest()


def test_prior_year_until_ny_1700_even_when_new_file_already_available(monkeypatch, now):
    before = now.replace(hour=21, minute=59)
    calls = treasury_server(monkeypatch, NEW)
    assert trend.treasury(before)["10 Yr"][-1][0] == dt.date(2026, 12, 31)
    assert 2027 not in calls
    assert us_curve(monkeypatch, before, NEW)["source_url"].endswith("2026.csv")


@pytest.mark.parametrize("old", [None, OLD.replace(b",3,4", b",3.01,4"), OLD.replace(b"2026", b"2025")])
def test_countries_missing_new_file_still_requires_confirmed_overlap(monkeypatch, now, old):
    row = us_curve(monkeypatch, now, None, old)
    assert row["observation_date"] == "2026-12-30"
    assert not row["publisher"]["used"]


def tsa_page(year):
    start = dt.date(year, 1, 1)
    days = (dt.date(year + 1, 1, 1) - start).days
    return "".join(f"<td>{start + dt.timedelta(days=i):%m/%d/%Y}</td><td>{i+1}</td>" for i in range(days))


def tsa_server(monkeypatch, front, missing=()):
    def read(url):
        if url in missing:
            raise requests.HTTPError(response=SimpleNamespace(status_code=404))
        return SimpleNamespace(text=front if url == tsa.URL else tsa_page(int(url.rsplit("/", 1)[1])))

    monkeypatch.setattr(tsa, "get", read)


def test_tsa_front_still_holds_previous_year(monkeypatch, now):
    tsa_server(monkeypatch, tsa_page(2026) + "<td>1/5/2027</td><td>8</td>", [tsa.URL + "/2026"])
    s = tsa.fetch()
    assert s.index[-1] == dt.date(2026, 12, 31)
    assert core.daily(s)["latest"]["yoy28_adj"] is not None


def test_tsa_missing_new_page_uses_last_archive(monkeypatch, now):
    tsa_server(monkeypatch, "", [tsa.URL])
    assert tsa.fetch().index[-1] == dt.date(2026, 12, 31)
    tsa_server(monkeypatch, "", [tsa.URL, tsa.URL + "/2026"])
    with pytest.raises(requests.HTTPError):
        tsa.fetch()


def test_tsa_new_page_precedes_archive(monkeypatch):
    tsa_server(monkeypatch, "<td>1/3/2027</td><td>7</td>", [tsa.URL + "/2026"])
    latest = core.daily(tsa.fetch(dt.date(2027, 1, 4)))["latest"]
    assert latest["date"] == "2027-01-03"
    assert latest["yoy7_adj"] is None and latest["yoy28_adj"] is None
    tsa_server(monkeypatch, tsa_page(2026), [tsa.URL + "/2025"])
    with pytest.raises(requests.HTTPError):
        tsa.fetch(dt.date(2027, 1, 4))
