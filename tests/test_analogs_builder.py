"""End-to-end publication tests. No feeds, private history, credentials or network."""
from copy import deepcopy
from datetime import timedelta
import json

import numpy as np
import pandas as pd
import pytest

from analogs import capex, daily, macro, markets, packed, paths, publish, summary


NOW = pd.Timestamp(str(20261215), tz="UTC") + pd.Timedelta(hours=23)


def make_edition(macro_pages=None):
    ix = pd.bdate_range(end=NOW.tz_localize(None).normalize(), periods=1100)
    rng = np.random.default_rng(20261215)
    groups = {"Equities":["SPX", "NDX", "SOX", "NKY", "KOSPI"],
              "Rates":["US2Y", "US5Y", "US10Y", "US30Y", "US2Y10Y", "JP10Y"],
              "FX":["DXY", "EURUSD", "GBPUSD", "USDJPY"], "Volatility":["VIX"],
              "Commodities":["BRENT", "GOLD"]}
    group = {a: g for g, members in groups.items() for a in members}
    units = {a: ("bp" if g == "Rates" else "%") for a, g in group.items()}
    series = {}
    for name, unit in units.items():
        z = rng.normal(size=len(ix)).cumsum()
        series[name] = pd.Series(2*z if unit == "bp" else np.exp(.02*z), index=ix, name=name)
    s = series["SPX"]
    filler = packed.compact(paths.daily(s.to_frame(), {"SPX":"%"}), s)
    basket = paths.daily(pd.DataFrame({a:series[a] for a in paths.BASKET}),
                         {a:units[a] for a in paths.BASKET})
    books, rows = {}, []
    day = ix[-1].date().isoformat()
    for sym in [*series, *[f"FIX{i}" for i in range(141)], "BASKET"]:
        if sym == "BASKET":
            view = basket
        elif sym in series and sym != "SPX":
            book = paths.daily(series[sym].to_frame(), {sym:units[sym]})
            view = packed.compact(book, series[sym])
        else:
            view = dict(filler, legs=[sym])
        books[sym] = view
        rows.append(dict(symbol=sym, group=group.get(sym, "Equities"), name=sym, source="Generated",
                         last=day, first=ix[0].date().isoformat(), n=len(ix), windows=list(view["groups"]),
                         expected=day, clock="test", projected=False))
    rows.append(dict(symbol="USDKRW", group="FX", name="USD/KRW", source="Generated",
                     n=0, expected=day, clock="test", projected=False, issue="No complete roll"))
    clocks = {"test": [[int(NOW.timestamp()), day], [int(NOW.timestamp())+86400,
                                                     (NOW+timedelta(days=1)).date().isoformat()]]}
    report, cases = summary.build({"SPX":s}, NOW)
    def page(name):
        return [{**cases[0], "id":name}]
    return publish.build(NOW, rows, books, clocks, report,
                         dict(cases=cases, macro=macro_pages or page("macro-broad-SPX"), capex=capex._filings(day)))


def write(folder, files):
    for name, body in files.items():
        target = folder / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(body)


def test_only_observed_inspection_dates():
    page = json.loads(make_edition()["cases.json"])["data"][0]
    publish.check_page(page)
    leg = page["lines"][1]
    assert leg["dates"][leg["zero"]] == leg["end"]
    leg["dates"][1] = leg["dates"][0]
    with pytest.raises(ValueError, match="inspection dates"):
        publish.check_page(page)


def test_publication_deterministic_bounded_and_guarded(tmp_path):
    files = make_edition()
    assert files == make_edition()
    idx = json.loads(files["index.json"])
    assert idx["as_of"] == (NOW+timedelta(hours=8)).date().isoformat()
    write(tmp_path, files)
    assert publish.verify(tmp_path) == idx["build_id"]
    assert (tmp_path/"site"/"vercel.json").read_text().strip() == '{"git":{"deploymentEnabled":false}}'
    with pytest.raises(ValueError, match="newer edition"):
        publish.verify(tmp_path, idx)
    older = deepcopy(idx)
    older["cutoff"] = (NOW - timedelta(days=1)).isoformat()
    older["universe"][0]["last"] = (NOW + timedelta(days=1)).date().isoformat()
    with pytest.raises(ValueError, match="Receding session for SPX"):
        publish.verify(tmp_path, older)
    (tmp_path/"raw.csv").write_text("unlisted file")
    with pytest.raises(ValueError, match="Unexpected output"):
        publish.verify(tmp_path)


def test_one_receding_source_is_withheld_with_a_reason_and_core_fails_closed(tmp_path):
    ix = pd.bdate_range(end="2026-12-17", periods=5)
    row = lambda: dict(series=pd.Series(range(1, 6), index=ix, dtype=float), unit="%")
    rows = {s: row() for s in ("EXV1", "NDX", "SPX")}
    prior = {"universe": [dict(symbol="EXV1", last="2026-12-18", rev="x"),
                          dict(symbol="NDX", last="2026-12-17", rev="x"),
                          dict(symbol="SPX", last="2026-12-18", rev="x")]}
    out = daily.withhold_receding(rows, prior)
    assert not len(out["EXV1"]["series"]) and "2026-12-17" in out["EXV1"]["issue"]
    assert out["NDX"] is rows["NDX"] and out["SPX"] is rows["SPX"]
    # The high-water date survives the withheld edition, so the gap cannot slip in a day later.
    held = {"universe": [dict(symbol="EXV1", previous_last=out["EXV1"]["previous_last"], issue="Withheld")]}
    assert not len(daily.withhold_receding(rows, held)["EXV1"]["series"])
    rows["EXV1"]["series"].loc[pd.Timestamp("2026-12-18")] = 6.
    assert len(daily.withhold_receding(rows, held)["EXV1"]["series"]) == 6
    assert daily.withhold_receding(rows, None) is rows


def test_reject_unreleased_h15_even_with_matching_charts_digest_and_hashes(tmp_path):
    # The synthetic edition is after the US close and that day's H.15 release.
    # The latest eligible observation is still the previous session.
    rng = np.random.default_rng(20261217)
    day = NOW.tz_localize(None).normalize()
    months = pd.period_range(end=day, periods=150, freq="M")
    x = pd.DataFrame(rng.normal(size=(len(months), 6)), index=months,
                     columns=["IP", "CPI", "Jobless", "Fed", "TIPS", "CP"])
    for observed in (day-pd.Timedelta(days=1), day):
        x.attrs["daily_observations"] = {k: {str(months[-1]): observed.date().isoformat()}
                                         for k in ("CP", "TIPS")}
        pages = macro._panel(x, {}, day, macro.BROAD)
        files = make_edition(pages)
        write(tmp_path, files)
        if observed < day:
            assert publish.verify(tmp_path) == json.loads(files["index.json"])["build_id"]
        else:
            with pytest.raises(ValueError, match="Daily state clock"):
                publish.verify(tmp_path)


def test_reject_corruption_and_mixed_builds(tmp_path):
    files = make_edition()
    write(tmp_path, files)
    (tmp_path/"assets"/"SPX.json").write_bytes(files["assets/DXY.json"])
    with pytest.raises(ValueError, match="Mixed build"):
        publish.verify(tmp_path)
    (tmp_path/"site"/"vercel.json").write_text("{}")
    with pytest.raises(ValueError, match="Deployment guard"):
        publish.verify(tmp_path)
    page = json.loads(files["cases.json"])["data"][0]
    page["lines"][0]["x"][-1] = 1
    with pytest.raises(ValueError):
        publish.check_page(page)
    view = json.loads(files["assets/SPX.json"])["data"]
    item = json.loads(files["index.json"])["universe"][0]
    view["groups"]["60"]["vol"]["60"]["refs"][0][2] = len(view["dates"]["gaps"])
    with pytest.raises(ValueError, match="Overlapping|Insufficient"):
        publish.check_book(item, view)


def test_minute_accurate_calendar_and_holiday_boundaries():
    times = daily.timetable("SPX", NOW, markets.expected)
    assert len(times) > 14
    for unix, label in times[1:]:
        t = pd.Timestamp(unix, unit="s", tz="UTC")
        assert markets.expected("SPX", t) == label
        assert markets.expected("SPX", t - pd.Timedelta(seconds=1)) != label
    assert all(a[1] < b[1] for a,b in zip(times, times[1:]))


def test_invalid_cache_or_path_rejected_before_fetch(tmp_path):
    with pytest.raises(ValueError, match="separate"):
        daily.run(tmp_path, tmp_path/"out", NOW, offline=True)
    with pytest.raises(ValueError, match="Invalid symbol"):
        publish.build(NOW, [{"symbol":"../bad"}], {}, {}, {}, {})
    with pytest.raises(ValueError, match="Unsafe asset"):
        daily.prepare({"../bad":{}}, NOW)
