"""End-to-end publication tests. No feeds, private history, credentials or network."""
from copy import deepcopy
from datetime import timedelta
import json

import numpy as np
import pandas as pd
import pytest

from analogs import capex, daily, markets, paths, publish, summary


NOW = pd.Timestamp(str(20261215), tz="UTC") + pd.Timedelta(hours=23)


def make_edition():
    ix = pd.bdate_range(end=NOW.tz_localize(None).normalize(), periods=560)
    prices = np.random.default_rng(20261215).normal(0,.02,size=len(ix)).cumsum()
    s = pd.Series(np.exp(prices), index=ix, name="SPX")
    symbols = [*paths.BASKET, "EURUSD", "GBPUSD", "USDJPY", *[f"FIX{i}" for i in range(141)]]
    book = paths.daily(s.to_frame(), {"SPX":"%"})
    units = {a: ("bp" if a == "US10Y" else "%") for a in paths.BASKET}
    basket = paths.daily(pd.DataFrame({a:s for a in paths.BASKET}), units)
    books, rows = {}, []
    day = ix[-1].date().isoformat()
    for sym in symbols + ["BASKET"]:
        if sym == "BASKET":
            view = basket
        elif sym == "US10Y":
            view = paths.daily(s.rename(sym).to_frame(), {sym:"bp"})
        else:
            view = dict(book, legs=[sym])
        books[sym] = view
        rows.append(dict(symbol=sym, group="Equities", name=sym, source="Generated",
                         last=day, first=ix[0].date().isoformat(), n=len(ix), windows=list(view["groups"]),
                         expected=day, clock="test", projected=False))
    clocks = {"test": [[int(NOW.timestamp()), day], [int(NOW.timestamp())+86400,
                                                     (NOW+timedelta(days=1)).date().isoformat()]]}
    report, cases = summary.build({"SPX":s}, NOW)
    def page(name):
        return [{**cases[0], "id":name}]
    return publish.build(NOW, rows, books, clocks, report,
                         dict(cases=cases, macro=page("macro-broad-SPX"), capex=capex._filings(day)))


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
