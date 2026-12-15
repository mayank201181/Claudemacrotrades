"""Synthetic daily tapes, fixed published accounts and normalized historical paths."""
from io import StringIO
import json

import exchange_calendars as xc
import numpy as np
import pandas as pd
import pytest

from analogs import capex


SEED = 20261215
TODAY = pd.Timestamp(capex.BUYERS[0][-1][-1][0])
CYCLE = next(row for row in capex.CYCLES if row[2] == "NDX")


def tapes(offset=3):
    """Plant a unique 12-month match. Day-to-day levels are artificial."""
    _, _, _, first, last, period, *_ = CYCLE
    rng = np.random.default_rng(SEED)
    idx = pd.bdate_range(pd.Timestamp(first-1, 1, 1), pd.Timestamp(last+3, 12, 31))
    prices = pd.Series(np.exp(np.cumsum(rng.normal(0, .01, len(idx)))), index=idx)
    monthly = prices.groupby(idx.to_period("M")).last()
    winner = pd.Period(period, "M") - offset
    dates = pd.bdate_range((TODAY.to_period("M") - 12).start_time, TODAY)
    current = pd.Series(1., index=dates)
    ends = current.groupby(dates.to_period("M")).tail(1).index
    current.loc[ends] = monthly.loc[winner-12:winner].to_numpy()
    return {"NDX": prices, "SPX": current}, monthly, winner


def test_rank_scale_and_continuation(monkeypatch, tmp_path):
    monkeypatch.setattr(capex, "CYCLES", (CYCLE,))
    data, monthly, winner = tapes()
    page, = capex.pages(data, TODAY, tmp_path, offline=True)
    assert page["eligible"] == 12 * (CYCLE[4] - CYCLE[3] + 1)
    assert page["closest"] == str(winner) and page["distance"] == 0
    assert page["months_from_marker"] == -3 and page["marker_distance"] > 0
    now, past, marker = page["lines"]
    section = monthly.loc[winner-12:winner+36]
    expected = (section / monthly.at[winner] - 1) / section.iloc[:13].pct_change().std()
    np.testing.assert_allclose(past["y"], expected, atol=1e-6)
    assert now["y"] == past["y"][:13]
    assert pd.Period(marker["end"], freq="M") == pd.Period(CYCLE[5], freq="M")
    assert pd.Period(past["through"], freq="M") == winner + 36
    assert past["x"] == list(range(-12, 37))
    # Change the continuation. It cannot alter the selected path's score or scale.
    prices = data["NDX"]
    prices.loc[prices.index.to_period("M") > winner] *= 3
    changed, = capex.pages(data, TODAY, tmp_path, offline=True)
    assert changed["distance"] == page["distance"]
    assert changed["closest"] == page["closest"]
    assert changed["lines"][1]["y"][:13] == past["y"][:13]
    assert changed["lines"][1]["y"][-1] != past["y"][-1]


def test_marker_coincidence_and_gaps(monkeypatch, tmp_path):
    monkeypatch.setattr(capex, "CYCLES", (CYCLE,))
    data, _, winner = tapes(0)
    page, = capex.pages(data, TODAY, tmp_path, offline=True)
    assert len(page["lines"]) == 2 and "marker" in page["lines"][1]["label"]
    prices = data["NDX"]
    data["NDX"] = prices[prices.index.to_period("M") != winner + 1]
    assert not capex.pages(data, TODAY, tmp_path, offline=True)


def test_close_cutoff_and_staleness(monkeypatch, tmp_path):
    monkeypatch.setattr(capex, "CYCLES", (CYCLE,))
    data, _, _ = tapes()
    cal = xc.get_calendar("XNYS", start=str(TODAY.year-1), end=str(TODAY.year+1))
    before = cal.session_close(TODAY) - pd.Timedelta(minutes=1)
    page, = capex.pages(data, before, tmp_path, offline=True)
    assert page["lines"][0]["end"] == str(cal.previous_session(TODAY).date())
    data["SPX"] = data["SPX"].iloc[:-1]
    page, = capex.pages(data, TODAY, tmp_path, offline=True)
    assert "stale by" in page["lines"][0]["label"]
    data["SPX"] = data["SPX"].iloc[:-8]
    assert not capex.pages(data, TODAY, tmp_path, offline=True)


def test_rail_rebase_and_missing_month():
    frame = pd.DataFrame({"observation_date": capex.RAIL_SPAN.start_time,
                          capex.RAIL: np.arange(1, len(capex.RAIL_SPAN)+1)})
    text = capex.rail_reference(StringIO(frame.to_csv(index=False)))
    result = pd.read_csv(StringIO(text), comment="#")
    assert result.columns.tolist() == ["month", "pct_from_start"]
    np.testing.assert_allclose(result.pct_from_start, np.arange(len(frame)) * 100)
    with pytest.raises(ValueError):
        capex.rail_reference(StringIO(frame.iloc[1:].to_csv(index=False)))


def test_optional_archive_failures_are_isolated(monkeypatch, tmp_path):
    keep = tuple(c for c in capex.CYCLES if c[2] in {"UK", "RAIL"})
    monkeypatch.setattr(capex, "CYCLES", keep)
    data, _, _ = tapes()

    def reject(*args, **kwargs):
        raise capex.requests.ConnectionError("sensitive upstream details")

    monkeypatch.setattr(capex.requests, "get", reject)
    with pytest.warns(UserWarning, match="Skipped uk-rail") as issues:
        market, = capex.pages(data, TODAY, tmp_path)
    assert "sensitive" not in str(issues[0].message)
    assert market["id"] == "capex-us-rail"
    with pytest.raises(FileNotFoundError):
        capex._archive(tmp_path, capex.BOE, True)
    name = tmp_path / "capex" / capex.BOE[0].split("/")[-1]
    name.parent.mkdir(exist_ok=True)
    name.write_bytes(b"corrupted")
    with pytest.raises(ValueError, match="mismatch"):
        capex._archive(tmp_path, capex.BOE, True)


def test_disclosed_accounts_and_frozen_comparison(tmp_path):
    archived = pd.Timestamp(capex.JAPAN_DATE)
    output = capex.pages({}, archived, tmp_path, offline=True)
    assert output == capex.pages({}, archived + pd.DateOffset(years=1), tmp_path, offline=True)
    panels = {p["id"]: p for p in output}
    assert len(panels) == 6 and all(p["fixed"] for p in output)
    buyer = panels["capex-cash"]
    _, spent, cash, _, _ = capex.BUYERS[0][-1][-1]
    assert buyer["lines"][0]["y"][-1] == pytest.approx(100*spent/cash, abs=1e-6)
    assert not capex._filings(buyer["filed_through"])
    profit = panels["capex-profit"]
    assert len(capex._filings(profit["filed_through"])) == 3
    assert min(profit["lines"][1]["y"]) < 0
    jp = panels["capex-japan"]
    assert capex.JAPAN_DATE in jp["title"]
    before = archived - pd.Timedelta(days=1)
    assert jp not in capex.pages({}, before, tmp_path, offline=True)
    for page in output:
        for line in page["lines"]:
            assert line["start"] <= line["end"] <= line["through"]
            assert line["x"][line["zero"]] == 0
            assert len(line["x"]) == len(line["y"])
    json.dumps(output, allow_nan=False)
