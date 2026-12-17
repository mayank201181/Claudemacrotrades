"""Synthetic weekly charts and semiweekly tables. No raw reports required."""
import datetime as dt
import json
from statistics import stdev

import pytest

from cftc_live.attention import build
from cftc_live.build import stats
from cftc_live.schedule import SEMIWEEKLY_FROM, release_utc


def edition(current=120, monday=80, wednesday=False):
    start = SEMIWEEKLY_FROM
    end = start + dt.timedelta(days=9 if wednesday else 7)
    prior = start + dt.timedelta(days=7 if wednesday else 2)
    week_ago = end - dt.timedelta(days=7)
    # Prior weeks end on Tuesday, then Wednesday. This week's Monday is
    # only in the weekly history until Wednesday is released.
    days = [start + dt.timedelta(days=1, weeks=-i) for i in range(258, 0, -1)]
    dates = [d.isoformat() for d in days + [start + dt.timedelta(days=2), end]]
    nets = [(i * 31) % 97 - 48 for i in range(258)] + [38, current]
    g = dict(net=current, chg=current - (38 if wednesday else monday),
             chg_last=current - (monday if wednesday else 38), **stats(nets))
    m = dict(key="JPY", d=end.isoformat(), prev=prior.isoformat(),
             wk_ago=week_ago.isoformat(), g={"lev": g})
    meta = dict(generated=release_utc(end).isoformat(), report_date=m["d"])
    return dict(meta=meta, rows=[m]), {"JPY": dict(d=dates, lev=nets)}


def test_monday_uses_nearest_week_and_strictly_prior_dispersion():
    table, hist = edition()
    doc = build(table, hist)
    row, = doc["rows"]
    assert doc["count"] == 1 and row["x"]["instrument"] == "USDJPY"
    assert row["signal"] == "FLIP" and row["x"]["flip"] == "middle to top decile"
    assert row["x"]["n"] == 155 and row["age"] == 3 and not row["stale"]
    assert row["obs_date"] == table["meta"]["report_date"]
    assert all(row["x"][k] == 100 for k in ("p1y", "p3y", "p5y"))
    prior = hist["JPY"]["lev"][-156:-1]
    for field, lag, delta in (("chg_1w_sd", 1, 120 - 80), ("chg_1m_sd", 4, 120 - prior[-4])):
        std = stdev(b - a for a, b in zip(prior, prior[lag:]))
        assert row[field] == pytest.approx(delta / std, abs=.00051)
    assert not {"net", "long", "short", "oi"} & row["x"].keys()
    json.dumps(doc, allow_nan=False)


def test_wednesday_sign_flip_since_monday_without_double_counting_the_week():
    table, hist = edition(current=25, monday=-7, wednesday=True)
    row, = build(table, hist)["rows"]
    assert row["signal"] == "FLIP" and row["x"]["flip"] == "short to long"
    assert row["x"]["flip_from"] == table["rows"][0]["prev"]
    assert row["chg_1w_sd"] < 0 and row["x"]["n"] == 155


def test_surge_below_extreme_threshold():
    table, hist = edition(current=35, monday=15)
    values = [50 - abs(i % 100 - 50) for i in range(259)] + [35]
    hist["JPY"]["lev"] = values
    table["rows"][0]["g"]["lev"].update(chg_last=35-values[-2], **stats(values))
    row, = build(table, hist)["rows"]
    assert 10 < row["pctl"] < 90 and row["chg_1w_sd"] > 2
    assert row["signal"] == "SURGE"


def test_identical_group_flags_count_one_contract_and_cap_at_fifty():
    table, hist = edition()
    market, series = table["rows"][0], hist["JPY"]
    market["g"]["am"], series["am"] = market["g"]["lev"], series["lev"]
    table["rows"] = [dict(market, key=f"M{i}") for i in range(52)]
    doc = build(table, {m["key"]: series for m in table["rows"]})
    assert doc["count"] == 52 and len({r["id"] for r in doc["rows"]}) == 50


def test_release_boundary_and_missed_release():
    table, hist = edition()
    meta = table["meta"]
    due = dt.datetime.fromisoformat(meta["generated"])
    meta["generated"] = (due - dt.timedelta(seconds=1)).isoformat()
    assert not build(table, hist)["rows"]
    # The Wednesday release is delayed over the holiday.
    meta["generated"] = (due + dt.timedelta(days=2)).isoformat()
    assert not build(table, hist)["rows"][0]["stale"]
    meta["generated"] = (due + dt.timedelta(days=7)).isoformat()
    assert build(table, hist)["rows"][0]["stale"]


@pytest.mark.parametrize("problem", ["blank", "stale_group", "gap", "duplicate", "short", "nan", "rank"])
def test_incomplete_or_mismatched_charts_are_ineligible(problem):
    table, hist = edition()
    chart = hist["JPY"]
    group = table["rows"][0]["g"]["lev"]
    if problem == "blank":
        chart["lev"][-12] = None
    elif problem == "stale_group":
        group["net"] = None
    elif problem == "gap":
        del chart["d"][-30], chart["lev"][-30]
    elif problem == "duplicate":
        chart["d"][-2] = chart["d"][-1]
    elif problem == "short":
        del chart["d"][:-155], chart["lev"][:-155]
    elif problem == "nan":
        chart["lev"][-1] = float("nan")
    else:
        group["p3y"] = 0
    assert build(table, hist)["rows"] == []
