"""Public reader and clock tests with artificial, dimensionless inputs."""
from __future__ import annotations

import json
import time
from datetime import date, datetime, timedelta
from urllib.parse import unquote, urlsplit

import numpy as np
import pandas as pd
import pytest

from scripts.c09_odds import markets, refresh, releases, signals, snapshot, sources

DAY = timedelta(days=1)
D = date(2026, 12, 17)
NOW = datetime(2026, 12, 17, 19, tzinfo=refresh.NY)


def chart(name, day=D, hour=16):
    history = pd.bdate_range(end=day, periods=300, tz=refresh.NY)
    index = history.insert(0, pd.Timestamp("1970-01-02", tz=refresh.NY)) + pd.Timedelta(hours=10)
    stamp = int(datetime.combine(day, NOW.time(), refresh.NY).replace(hour=hour).timestamp())
    return {"meta": {"symbol": markets.TICKERS[name], "instrumentType": "INDEX",
                     "dataGranularity": "1d", "exchangeTimezoneName": "America/New_York",
                     "regularMarketTime": stamp},
            "timestamp": [int(d.timestamp()) for d in index],
            "indicators": {"quote": [{"close": np.linspace(.8, 1, len(index)).tolist()}]}}


def test_cash_bells_dxy_and_publication_delay():
    # A forming bar, including the overnight dollar index, must not enter the close.
    assert markets.yahoo(chart("SPX", hour=15), "SPX", D, NOW).index[-1].date() == D - DAY
    assert markets.yahoo(chart("DXY"), "DXY", D, NOW).index[-1].date() == D - DAY
    assert markets.yahoo(chart("VIX"), "VIX", D, NOW).index[-1].date() == D - DAY
    early = date(2026, 12, 24)
    now = datetime(2026, 12, 24, 17, tzinfo=refresh.NY)
    assert markets.yahoo(chart("SPX", early, 13), "SPX", early, now).index[-1].date() == early
    with pytest.raises(ValueError, match="symbol"):
        markets.yahoo(chart("NDX"), "SPX", D, NOW)
    spx = markets.yahoo(chart("SPX"), "SPX", D, NOW)
    flags = markets.flags({"SPX": spx}, {D - DAY: -1, D: 1}, D)
    assert flags["slope_pos"] is False and flags["slope_close"] == str(D - DAY)
    assert flags["VIX"] is flags["vix_high"] is None


def test_daily_fetch_retry_offline_and_failure(tmp_path, monkeypatch):
    cache, out = tmp_path / "cache", tmp_path / "out"
    available = {"SPX", "DXY"}

    def fake(url, deadline):
        assert time.monotonic() <= deadline
        ticker = unquote(urlsplit(url).path.split("/")[-1])
        for name in available:
            if ticker == markets.TICKERS[name]:
                return json.dumps({"chart": {"result": [chart(name)]}}).encode()
        raise OSError("unavailable")

    monkeypatch.setattr(sources, "download", fake)

    def run(**kwargs):
        rows = refresh.run(cache, out, now=NOW, **kwargs)
        return {r["id"]: r for r in rows}

    first = run()
    assert first["Q09"]["status"] == "inactive"
    assert first["Q10"]["target_date"] == D - DAY and not first["Q10"]["target_stale"]
    assert first["Q12"]["status"] == "unknown" and first["Q12"]["state_stale"]
    paths = {p.name: p.read_bytes() for p in [*cache.iterdir(), *out.iterdir()]}
    assert set(paths) == {"markets.json", "releases.csv", "odds_now.csv", "odds_now.md"}
    assert all(type(x) in (str, bool, type(None)) for x in json.loads(paths["markets.json"])[str(D)].values())
    available.remove("DXY")
    assert run() == first
    available.clear()
    assert run(offline=True) == first
    with pytest.raises(ValueError, match="SPX"):
        run()
    assert paths == {p.name: p.read_bytes() for p in [*cache.iterdir(), *out.iterdir()]}


def test_external_url_and_cache_guards(tmp_path):
    for url in ("http://fred.stlouisfed.org/", "https://localhost/", releases.ISM + "/extra"):
        with pytest.raises(ValueError, match="Unapproved"):
            sources.download(url, time.monotonic() + 1)
    with pytest.raises(TimeoutError):
        sources.download(releases.ISM, time.monotonic() - 1)
    tapes, states = refresh.inputs(tmp_path)
    for edit in ({"slope_close": str(D)}, {"DXY": str(D + DAY)}, {"dd10": .5}, {"level": 1}):
        states[D] = {**states[D - DAY], "SPX": str(D), **edit}
        with pytest.raises(ValueError):
            refresh.save_inputs(tmp_path, tapes, states)


def test_alfred_first_print_and_same_issue_base():
    def get(url):
        if "downloaddates" in url:
            return b"2026-11-18\n2026-12-17\n2027-01-18\n"
        assert "vintage_date=2026-11-18,2026-12-17&" in url
        return (b"observation_date,PERMIT_20261118,PERMIT_20261217\n"
                b"2025-10-01,2,3\n2025-11-01,4,2\n2026-10-01,3,1\n2026-11-01,.,3\n")

    oct_ = pd.Period("2026-10", "M")
    first = releases.first_months(get, "PERMIT", 27, oct_, D)
    assert first == {oct_: (date(2026, 11, 18), 50), oct_ + 1: (D, 50)}
    with pytest.raises(ValueError, match="columns"):
        releases.graph(b"observation_date,PERMIT\n", ["PERMIT_20261217"])


def test_ism_clocks_require_a_captured_subindex():
    data = {"provenance": "wayback-archive", "observations": [
        {"date": "2026-10-01", "composite": 1, "employment": 2, "sourceUrl": "/web/20261102/"},
        {"date": "2026-11-01", "composite": 3, "newOrders": 4, "sourceUrl": "/web/20261216/"},
    ]}
    values = releases.subindices(lambda url: json.dumps(data))
    assert values["EMPLOYMENT_HISTORY_USA"] == {pd.Period("2026-10"): (date(2026, 11, 8), 2)}
    assert values["ORDERS_HISTORY_USA"] == {pd.Period("2026-11"): (D, 4)}
    assert not values["ISM_PRICES_USA"]


def test_designated_saturdays_and_partial_months():
    def get(url):
        if "downloaddates" in url:
            return b"2026-12-17\n"
        return (b"observation_date,ICSA_20261217,CCSA_20261217\n"
                b"2026-12-05,9,2\n2026-12-12,1,9\n")

    dec = pd.Period("2026-12", "M")
    reports = releases.claims(get, dec, D)
    assert reports == {"claims": {D - 5 * DAY: (D, 1)}, "continuing": {D - 12 * DAY: (D, 2)}}
    prior = date(2026, 11, 7)
    series = {prior + 7 * i * DAY: (prior + (7*i + 5) * DAY, i) for i in range(4)}
    assert signals.weekly(series, date(2026, 12, 1)) == {}
    assert signals.weekly(series, D) == {dec - 1: (date(2026, 12, 3), 1.5)}


def test_seven_consecutive_months_sign_and_shared_issue():
    end = pd.Period("2026-11", "M")
    seed = [snapshot.Report("a", (end - 2).start_time.date(), date(2026, 10, 5), 0, 0)]
    data = {end - 7 + i: (D, x) for i, x in enumerate([4, 3, 2, 1, 0, 1, 2, 3])}
    spec = ("sahm", "level", "C08")
    assert signals.assessments(seed, spec, data, D - DAY) == []
    [obs] = signals.assessments(seed, spec, data, D)
    assert obs.month == end.start_time.date() and obs.direction == -1 and obs.eligible == 0
    assert signals.assessments(seed + [obs], spec, data, D) == []
    del data[end - 1]
    assert signals.assessments(seed, spec, data, D) == []
    assert signals.direction([1] * 7, "C08") == 0
    assert signals.direction([0] * 37 + [1], "mean") == 1


def test_bb4_same_side_spacing_and_break_in_history():
    end = pd.Period("2026-11", "M")
    data = {end - 10 + i: (D, abs(i - 5)) for i in range(11)}
    spec = ("survey", "level", "BB4")

    def assess(distance, gap=1):
        tape = [snapshot.Report("a", (end - age).start_time.date(), (end - age + 1).start_time.date(), side, 0)
                for age, side in ((distance, 1), (5, -1), (gap, 0))]
        return signals.assessments(tape, spec, data, D)[0].direction

    assert assess(14) == 0
    assert assess(15) == 1
    assert assess(14, gap=2) == 1


def test_joint_inputs_stop_at_prior_month():
    index = pd.bdate_range(end=D, periods=1200)
    t = np.arange(len(index))
    spx = pd.Series(1 + .08 * np.sin(t / 25), index=index)
    other = pd.Series(1 + .12 * np.cos(t / 37), index=index)
    month = pd.Period("2026-11", "M")
    for name in ("DXY", "NDX"):
        before = markets.joint(spx, other, name, month, D)
        assert set(before) == {month} and before[month][0] == date(2026, 12, 1)
        altered = other.copy()
        altered.loc["2026-12-01":] *= 2
        assert markets.joint(spx, altered, name, month, D) == before
