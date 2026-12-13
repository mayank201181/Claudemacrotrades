"""Provider identity, release notes, bounded transport and failure behaviour."""
from datetime import date, timedelta
import json
from urllib.error import HTTPError
from urllib.parse import parse_qs, urlsplit

import pytest

from history import catalog, country_feed, curves, engine, sources
from history.blocked import SourceBlocked
from scripts.freshness import is_session, prior_close


@pytest.fixture()
def feed(monkeypatch):
    from countries import fetch_all
    country_feed._body.cache_clear()
    monkeypatch.setattr(country_feed.time, "sleep", lambda _: None)
    specs = {s["id"]: s for s in catalog.universe()}

    def get(key, fn, start="2026-11-06", end="2026-12-11"):
        monkeypatch.setattr(fetch_all, "request_body", fn)
        ctx = sources.Context([specs[key]], start, end, start == "1800-01-01")
        return sources.fetch(ctx, specs[key], start, end)

    yield get
    country_feed._body.cache_clear()


def _dated_response(first, last):
    # Synthetic effective percentages are converted exactly once to bp.
    days = (first + timedelta(days=i) for i in range((last - first).days + 1))
    body = [dict(data=d.strftime("%d/%m/%Y"), valor="1.25") for d in days if d.weekday() < 5]
    return json.dumps(body[::-1]).encode(), {"http": 200}


def test_nzon_blocked_is_distinct_from_transient_and_invalid(feed):
    def inaccessible(request):
        assert "hb2-daily-close.xlsx" in request[1]
        return b"access denied", {"http": 403, "error": "HTTP 403"}

    with pytest.raises(SourceBlocked) as blocked:
        feed("NZON", inaccessible)
    assert blocked.value.code == "http_403"
    with pytest.raises(HTTPError) as retryable:
        feed("NZON", lambda request: (b"", {"http": 503, "error": "unavailable"}))
    assert retryable.value.code == 503
    with pytest.raises(ValueError):
        feed("NZON", lambda request: (b"", {"http": 200}))


def test_selic_warm_same_series_retry_and_unit(feed):
    calls = []

    def response(request):
        calls.append(request[1])
        if len(calls) == 1:
            return b"", {"http": 503}
        return _dated_response(date(2026, 10, 1), date(2026, 12, 11))

    result = feed("SELIC", response)
    assert len(calls) == 2 and len(set(calls)) == 1
    assert "/bcdata.sgs.1178/dados/ultimos/60?" in calls[0]
    assert result["primary"][0][0] == "2026-11-06"
    assert result["primary"][-1] == ["2026-12-11", None, None, None, 125]
    assert result["warnings"] == []


def test_selic_uses_dated_range_if_recent_endpoint_is_stale(feed):
    def response(request):
        assert "bcdata.sgs.1178" in request[1]
        if "/ultimos/" in request[1]:
            return _dated_response(date(2026, 10, 1), date(2026, 12, 9))
        args = parse_qs(urlsplit(request[1]).query)
        assert args["dataInicial"] == ["06/11/2026"]
        assert args["dataFinal"] == ["11/12/2026"]
        return _dated_response(date(2026, 11, 6), date(2026, 12, 11))

    assert feed("SELIC", response)["primary"][-1][0] == "2026-12-11"


def test_selic_backfill_only_saves_newest_successful_windows(feed):
    calls = []

    def response(request):
        args = parse_qs(urlsplit(request[1]).query)
        calls.append(args["dataInicial"][0])
        if calls[-1] == "01/01/2017":
            return _dated_response(date(2017, 1, 1), date(2026, 12, 11))
        return b"", {"http": 503}

    result = feed("SELIC", response, "1800-01-01")
    assert calls == ["01/01/2017", "01/01/2007", "01/01/2007"]
    assert result["primary"][0][0] == "2017-01-02"
    assert result["primary"][-1][0] == "2026-12-11"
    spec = next(s for s in catalog.universe() if s["id"] == "SELIC")
    _, _, audit = engine.merge(spec, None, result, "2026-12-11", True)
    assert audit["warnings"] == ["sgs1178_history_incomplete_before_2017-01-02"]


def test_selic_first_full_block_unavailable_uses_only_recent_or_fails(feed):
    def response(request):
        if "/ultimos/" in request[1]:
            return _dated_response(date(2026, 11, 2), date(2026, 12, 11))
        return b"", {"http": 503}

    result = feed("SELIC", response, "1800-01-01")
    assert result["warnings"] == ["sgs1178_history_incomplete_before_2026-11-02"]
    with pytest.raises(OSError):
        feed("SELIC", lambda request: (b"", {"http": 503}), "1800-01-01")
    # A missed month in an append must not be frozen as an interior gap.
    with pytest.raises(OSError):
        feed("SELIC", response, "2026-08-01")


def test_snb_and_eia_preserve_series_identity_and_explain_release_schedule():
    index = {s["id"]: s for s in catalog.universe()}
    for asset, code in {"WTI":"RWTC", "BRENT":"RBRTE", "NATGAS":"RNGWHHD"}.items():
        row = index[asset+"_SPOT"]
        assert row["source"] == "EIA" and row["symbol"] == code
        assert row["source_url"].endswith(f"/hist/{code}D.htm")
        assert "Wednesdays" in row["source_note"] and "Tuesday" in row["source_note"]
    swiss = [s for s in curves.universe() if s["source"] == "SNB"]
    assert swiss
    for s in swiss:
        assert "/rendeiduebd/" in s["source_url"] and "monthly" in s["source_note"]
        assert "daily" in s["source_note"]


@pytest.mark.parametrize("release, last_session", [
    (date(2026, 12, 1), date(2026, 11, 30)),
    (date(2027, 1, 4), date(2026, 12, 30)),
])
def test_snb_month_end_uses_six_closures(release, last_session):
    spec = next(s for s in curves.universe() if s["id"] == "CRV_CH_GOV_10Y")
    assert spec["calendar"] == "XSWX" and "CHF" in spec["aliases"]
    assert is_session("CHF", release)
    assert prior_close(release.replace(day=1), spec["calendar"], "daily") == last_session
    assert (spec["source"], spec["symbol"], spec["unit"]) == ("SNB", "10J", "%")


@pytest.mark.parametrize("release_week, us_spot, brent", [
    (date(2023, 7, 5), date(2023, 7, 3), date(2023, 7, 4)),
    (date(2023, 12, 27), date(2023, 12, 26), date(2023, 12, 22)),
    (date(2025, 11, 12), date(2025, 11, 10), date(2025, 11, 11)),
    (date(2026, 12, 9), date(2026, 12, 8), date(2026, 12, 8)),
])
def test_eia_weekly_cut_uses_local_physical_market_calendar(release_week, us_spot, brent):
    spots = {s["id"]: s["calendar"] for s in catalog.contracts() if s["feed"] == "eia"}
    assert prior_close(release_week, spots["BRENT_SPOT"], "daily") == brent
    for key in ("NATGAS_SPOT", "WTI_SPOT"):
        assert prior_close(release_week, spots[key], "daily") == us_spot
