"""Complete-class bridge in two currencies. All fund observations are synthetic."""
import json
from datetime import UTC, datetime

import numpy as np
import pandas as pd
import pytest

from flows import audit, build, engine
from flows.matched import opening

NOW = datetime.strptime(str(20261217), "%Y%m%d").replace(tzinfo=UTC)
END = pd.offsets.Week(weekday=4).rollback(pd.Timestamp(NOW.date()))
MID = END - pd.Timedelta(weeks=4)
BASE = MID - pd.Timedelta(weeks=4)


def sample():
    idx = pd.bdate_range(end=END, periods=420)
    funds, frames = [], {}
    # Global uses the existing public weights register and stays standalone.
    for key in ("EU Core", "New", "Event", "JP Core", "Hedge", "313161"):
        jp = key in ("JP Core", "Hedge", "313161")
        funds.append(dict(id=key, origin="Japan" if jp else "Europe",
                          hedge="yes" if key == "Hedge" else "no",
                          bucket="global" if key == "313161" else "us", currency="JPY" if jp else "USD"))
        count = np.full(len(idx), 1e6)
        if key == "JP Core":
            count[-20:] *= 2
        if key == "EU Core":
            count[-20:] *= -1
        q = pd.DataFrame(dict(shares=count.cumsum()+1e9, nav=1., cash=0.), index=idx)
        q["assets"] = q.shares
        if key == "Event":
            q.loc[idx[-7], "cash"] = 1.  # quarantine whole week
        frames[key] = q.tail(10) if key == "New" else q
    fx = {k: pd.Series(2., index=idx) for k in ("USDJPY", "EURUSD", "DXY")}
    fx["USDJPY"].iloc[-20:] = 4.
    return funds, frames, fx


def test_coverage_and_signed_cash_contributions_with_issuance_and_exclusion():
    funds, frames, fx = sample()
    doc = build.document(funds, frames, fx, NOW)
    audit.validate(doc)
    pair = doc["matched_4w"]
    assert (pair["base"], pair["prior_end"], pair["end"]) == tuple(str(d.date()) for d in (BASE, MID, END))
    jp, eu = (pair["origins"][k] for k in ("Japan", "Europe"))
    assert jp["matched"] == jp["hedged"] == jp["global_count"] == 1
    assert jp["prior"]["cash"] == jp["latest"]["cash"] == .01
    for key, day in [("prior", BASE), ("latest", MID)]:
        assert jp[key]["pct"] == pytest.approx(100 * .01 / (frames["JP Core"].assets[day]/2e9))
        assert jp[key]["coverage"] == 100.
    assert eu["eligible"] == 3 and eu["matched"] == eu["entries"] == eu["excluded"] == 1
    assert eu["prior"]["cash"] == .02 and eu["latest"]["cash"] == -.02
    assert eu["entry_delta"] == .005 and eu["exclusion_delta"] == -.005
    assert eu["reported_delta"] == -.04  # no net coverage effect, both legs still visible
    assert "EU Core" not in json.dumps(pair)
    for field in ["nav", "shares", "id", "fx", "prices"]:
        jp["latest"][field] = 1
        with pytest.raises(ValueError):
            audit.validate(doc)
        del jp["latest"][field]
    eu["latest"]["pct"] *= -1
    with pytest.raises(ValueError):
        audit.validate(doc)
    eu["latest"]["pct"] *= -1
    eu["entry_delta"] = 0.
    with pytest.raises(ValueError):
        audit.validate(doc)
    del doc["matched_4w"]
    audit.validate(doc)  # the previous edition remains eligible for restore


def test_missing_opening_quote_or_report_cannot_be_substituted():
    funds, frames, fx = sample()
    fx["USDJPY"].at[BASE] = np.nan
    doc = build.document(funds, frames, fx, NOW)
    audit.validate(doc)
    jp = doc["matched_4w"]["origins"]["Japan"]
    assert jp["matched"] == 0 and jp["prior"]["missing"] == 1
    assert "cash" not in jp["latest"] and "pct" not in jp["prior"]
    fund = next(f for f in funds if f["id"] == "EU Core")
    holiday = next(d for d in pd.date_range(end=END, periods=100, freq="W-FRI")
                   if not engine.scheduled("Europe", d.date()))
    prior = holiday - pd.Timedelta(days=1)
    while not engine.scheduled("Europe", prior.date()):
        prior -= pd.Timedelta(days=1)
    q = pd.DataFrame(dict(assets=[1., 2.]), index=[prior - pd.Timedelta(days=1), prior])
    assert opening(fund, q, {}, holiday)[0] == prior
    assert opening(fund, q.iloc[:-1], {}, holiday) is None


def test_current_and_previous_periods_are_complete_or_withheld():
    from flows.matched import change

    series = pd.Series(range(8), index=pd.date_range(end=END, periods=8, freq="W-FRI"))
    assert change(series) == 16
    assert change(series.drop(series.index[1])) is None and change(series.iloc[::-1]) is None
    series.iloc[3] = np.nan
    assert change(series) is None
    funds, frames, fx = sample()
    frames["New"] = frames["Event"].tail(30).assign(cash=0.)
    suspect = BASE + pd.offsets.BusinessDay(7)
    frames["Event"] = frames["Event"].drop(suspect)
    doc = build.document(funds, frames, fx, NOW)
    audit.validate(doc)
    eu = doc["matched_4w"]["origins"]["Europe"]
    assert eu["matched"] == eu["entries"] == eu["excluded"] == 1
    assert all(eu[k] is None for k in ("reported_delta", "entry_delta", "exclusion_delta"))
    assert eu["latest"]["coverage"] < eu["prior"]["coverage"]
