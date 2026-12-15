"""Offline checks using generated price paths on a real exchange calendar."""
import json
import math

import exchange_calendars as xc
import numpy as np
import pandas as pd
import pytest

from analogs.summary import build


SEED = 20261215
END = pd.Timestamp(str(SEED))
CLOSE = xc.get_calendar("XNYS", start=END-pd.DateOffset(years=18), end=END).schedule.close


def tape(end=END, rising=False):
    dates = CLOSE.loc[:end].index
    r = np.random.default_rng(SEED).normal(0, .01, len(dates))
    for span in (r[-20:-5], r[-5:]):
        span += (.001 if rising else -.001)-span.mean()
    return pd.Series(np.exp(r.cumsum()), index=dates)


def test_joint_losses_order_spacing_and_case_paths():
    x = tape()
    summary, pages = build({"SPX": x}, CLOSE.iloc[-1])
    json.dumps((summary, pages), allow_nan=False)
    assert summary["sample"] == "BOTH"
    sd = x.pct_change().rolling(60).std()
    moves = pd.concat([x.pct_change(k) for k in (5, 20)], axis=1)
    scaled = moves.div(sd, axis=0)
    eligible = moves.le(moves.iloc[-1]).all(axis=1) & scaled.le(scaled.iloc[-1]).all(axis=1)
    selected = []
    for i in np.flatnonzero(eligible):
        if i+60 < len(x)-61 and (not selected or i-selected[-1] >= 60):
            selected.append(i)
    assert len(selected) == summary["n"] > 5
    h = summary["sessions"]
    assert summary["threshold"] == pytest.approx(100*sd.iloc[-1]*math.sqrt(h), abs=1e-5)
    by_id = {v["id"]: v for v in pages}
    assert len(by_id) == len(pages)
    all_dates = []
    for case in summary["cases"]:
        rows = [v for key in case["pages"] for v in by_id[key]["lines"][1:]]
        assert case["n"] == len(rows)
        dist, finals = [], []
        current = (x.iloc[-21:]/x.iloc[-1]-1).to_numpy()/sd.iloc[-1]
        for row in rows:
            i = x.index.get_loc(row["end"])
            all_dates.append(i)
            path = (x.iloc[i-20:i+h+1]/x.iloc[i]-1).to_numpy()
            assert row["through"] == x.index[i+h].date().isoformat()
            assert row["start"] == x.index[i-20].date().isoformat()
            assert row["x"][row["zero"]] == row["y"][row["zero"]] == 0
            np.testing.assert_allclose(path/sd.iloc[i], row["y"], atol=1e-5)
            dist.append(np.linalg.norm(path[:21]/sd.iloc[i]-current))
            finals.append(path[-1]*100)
            label = "Rebound" if path[-1]>=0 else "Worse" if path[-1]<=-sd.iloc[i]*math.sqrt(h) else "Continue"
            assert case["id"] == label
        assert dist == sorted(dist)
        if rows:
            assert case["final"] == pytest.approx(np.median(finals), abs=1e-5)
    assert sorted(all_dates) == selected
    above = [i for i in selected if x.iloc[i+5] > x.iloc[i+1:i+6].mean()]
    flag = summary["tells"][0]
    assert flag["yes_n"] == len(above)
    assert flag["up_yes"] == sum(x.iloc[i+h] >= x.iloc[i] for i in above)
    assert flag["down_yes"] == len(above)-flag["up_yes"]
    assert flag["up_n"] + flag["down_n"] == len(selected)
    rem = [100*(x.iloc[i+h]/x.iloc[i+5]-1) for i in above]
    assert flag["yes"] == pytest.approx(np.median(rem), abs=1e-5)
    assert summary["tells"][2]["yes"] is None
    era = selected[len(selected)//2]
    cut, _ = build({"SPX": x, "VIX": x.iloc[era:]}, CLOSE.iloc[-1])
    moves = [100*(x.iloc[i+h]/x.iloc[i]-1) for i in selected if i>=era]
    assert cut["recent"] == dict(n=len(moves), up=sum(a >= 0 for a in moves), median=round(float(np.median(moves)),5))
    assert cut["cases"] == summary["cases"]


def test_short_exchange_month_no_joint_loss_and_delayed_funding():
    months = CLOSE.index.to_period("M")
    counts = CLOSE.groupby(months).size().iloc[60:-1]
    short = counts[counts < 20].index[-1]
    day = CLOSE.index[months < short][-1]
    x = tape(day, rising=True)
    result, pages = build({"SPX": x}, CLOSE.loc[day])
    calendar = CLOSE.index[months == short]
    assert result["sample"] == "SPX120" and result["n"] == 5
    assert result["first_month_end"] == result["as_of"]
    assert result["first_five"] == calendar[4].date().isoformat()
    assert result["through"] == calendar[-1].date().isoformat()
    assert result["sessions"] == len(calendar)
    assert result["cases"][0]["label"] == "Flat or higher"
    assert all(row["x"][-1] == len(calendar) for page in pages
               if page["id"].startswith("case-") for row in page["lines"][1:])
    # A gap observation dated on the fifth close cannot be used at that same close.
    root = next(v for v in pages if v["id"].startswith("case-"))["lines"][1]
    i = x.index.get_loc(root["end"])
    stamps = x.index[[i-1, i+5]]
    gap = pd.Series([1., -1.], index=stamps)
    missing, _ = build({"SPX": x, "PAPER_BILL": gap}, CLOSE.loc[day])
    assert missing["tells"][2]["yes_n"] == missing["tells"][2]["no_n"] == 0
    gap.index = x.index[[i-1, i+4]]
    ready, _ = build({"SPX": x, "PAPER_BILL": gap}, CLOSE.loc[day])
    assert ready["tells"][2]["yes_n"] == 1


def test_joint_fx_requires_two_fresh_endpoints_for_each_leg():
    x = tape()
    trend = pd.Series(np.exp(np.linspace(0, 1, len(x))), index=x.index)
    data = {"SPX": x, "DXY": 1/trend, "AUDJPY": trend}
    full, _ = build(data, CLOSE.iloc[-1])
    assert full["tells"][4]["yes_n"] == full["n"]
    data["AUDJPY"] = trend.iloc[-1:]
    sparse, _ = build(data, CLOSE.iloc[-1])
    assert sparse["tells"][3]["yes_n"] == full["n"]
    joint = sparse["tells"][4]
    assert not (joint["yes_n"] or joint["no_n"]) and joint["yes"] is joint["no"] is None


def test_incomplete_close_stale_and_fixed_archive():
    x = tape()
    before = CLOSE.iloc[-1]-pd.Timedelta(minutes=1)
    current, _ = build({"SPX": x}, before)
    assert current["as_of"] == x.index[-2].date().isoformat()
    for missing in ({}, {"SPX": x.iloc[:-1]}):
        summary, pages = build(missing, CLOSE.iloc[-1])
        assert summary["n"] == 0 and summary["archive"] == current["archive"]
        if missing:
            assert "stale by" in summary["note"]
        archive = summary["archive"]
        assert archive["n"] == sum(len(p["lines"])-1 for p in pages)
        assert {p["id"] for p in pages} == {k for c in archive["cases"] for k in c["pages"]}
        for page in pages:
            assert 2 <= len(page["lines"]) <= 6 and page["id"].startswith("archive-")
            assert page["lines"][0]["end"] == archive["as_of"]
            assert all(l["x"][-1] == archive["sessions"] for l in page["lines"][1:])
