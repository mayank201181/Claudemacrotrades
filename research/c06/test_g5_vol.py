"""A valid close does not imply a usable high/low window."""
import json
from datetime import datetime, timezone

import numpy as np
import pandas as pd
import pytest

from vol import audit, engine, publish, sources, verify


@pytest.mark.parametrize("symbol", ["FXI", "BRENT_FUT"])
def test_same_cut_refresh_retries_only_missing_close_and_range(monkeypatch, tmp_path, symbol):
    dates = pd.bdate_range(end=pd.Timestamp(str(20261216)), periods=2)
    older, cut = dates.strftime("%Y-%m-%d")
    now = datetime.fromisoformat(cut).replace(tzinfo=timezone.utc)
    hybrid, vol = tmp_path/"hybrid", tmp_path/"vol"
    monkeypatch.setattr(sources, "fx_universe", lambda: set())
    monkeypatch.setattr(sources, "RATES", set())
    monkeypatch.setattr(sources, "MARKETS", {symbol: sources.MARKETS[symbol]})
    monkeypatch.setattr(sources, "METALS", set())
    sources.write_json(hybrid/"ny17"/"manifest.json", dict(as_of=cut, fx_history="ny17-v1", symbols=[]))
    first, last = (.5, 1., .5, 1.), (1., 2., 1., 2.)
    calls = []

    def copper(*args):
        calls.append("COPPER")
        row = (older, first[-1]) if calls.count("COPPER")==1 else (cut, last[-1])
        return ({row[0]: (None, None, None, row[1])},
                {"provider": "fixture", "fixing":"fixture", "range_source":sources.NO_RANGE})

    def yahoo(*args):
        calls.append(symbol)
        row = (None, None, None, last[-1]) if calls.count(symbol)==1 else last
        return {older: first, cut: row}, {"provider":"Yahoo Finance", "fixing":"fixture", "range_source":"fixture"}

    monkeypatch.setattr(sources.b, "copper", copper)
    monkeypatch.setattr(sources.b, "yahoo", yahoo)

    def refresh():
        return {r["symbol"]: r for r in sources.refresh(vol, cut, hybrid, now=now, workers=1)}

    initial = refresh()
    assert initial[symbol]["status"] == initial["COPPER"]["status"] == "ok"
    assert initial[symbol]["last_date"] == cut
    assert initial[symbol]["range_last"] == initial["COPPER"]["last_date"] == older
    for _ in range(2):
        complete = refresh()
        assert complete[symbol]["range_last"] == complete["COPPER"]["last_date"] == cut
    assert calls.count(symbol) == calls.count("COPPER") == 2


@pytest.mark.parametrize("tenths", [0, 1])
def test_grid_yield_ties_are_strict_terminal_and_inclusive_touch(tenths):
    # Repeated +/- 10bp changes with different endpoints on a bp or tenth-bp grid.
    ticks = np.tile([0, 100, 200, 300, 400, 300, 200, 100], 60) + tenths
    prices = ticks / 1000
    dates = pd.bdate_range(end=pd.Timestamp(str(20261216)), periods=len(prices))
    frame = pd.DataFrame(dict(close=prices, high=prices, low=prices), index=dates)
    values = engine.outcomes(frame, {"unit": "bp"}, 1)
    hit = engine.hit_values(values, 10, 10)
    assert (hit[:, engine.HITS.index("terminal")] == 0).all()
    assert (hit[:, engine.HITS.index("either_1")] == 1).all()
    for name in ("terminal_abs", "classic_rv", "rv", "range"):
        history = values[name]
        end = values["end"]
        assert engine._percentiles(history[-1], end, history, end[-1])["full"]["p"] == 50
    scalar = verify.history(dates, frame.values.tolist(), 1, bp=True)
    assert {x["spot_move"] for x in scalar} == {10}


def test_sub_tick_yield_changes_remain_distinct():
    prices = [0, .1-1e-9, 0, .1+1e-9]
    frame = pd.DataFrame(dict(close=prices, high=np.nan, low=np.nan),
                         index=pd.bdate_range(end=pd.Timestamp(str(20261216)), periods=len(prices)))
    values = engine.outcomes(frame, {"unit": "bp"}, 1)
    assert engine.hit_values(values, 10, 10)[:, 0].tolist() == [0, 0, 1]


def test_evolving_dates_follow_each_observable_expiry(tmp_path):
    seed = 20261216
    dates = pd.bdate_range(end=pd.Timestamp(str(seed)), periods=1100)
    rng = np.random.default_rng(seed)
    prices = np.exp(rng.normal(0, .01, len(dates)).cumsum())
    bars = pd.DataFrame(dict(date=dates, close=prices, high=prices*1.01, low=prices*.99))
    bars.loc[len(bars)-15, "high"] = np.nan
    (tmp_path / "ohlc").mkdir()
    bars.to_csv(tmp_path / "ohlc" / "TEST.csv", index=False)
    meta = [dict(symbol="TEST", unit="%", asset_class="fx", status="ok", stale=False)]
    last, usable = dates[-1].date().isoformat(), dates[-16].date().isoformat()
    out = tmp_path / "out"
    result = engine.build(tmp_path, meta, [], last, out, workers=1)
    asset = json.loads((out / "assets" / "TEST.json").read_text())
    audit.asset(asset)
    assert asset["date"] == last
    t = asset["tenors"]["21"]
    assert t["current"]["range"] is None
    for label, cell in t["evolving"]["1Y"].items():
        assert cell["n"] > 0
        assert cell["end"] == (last if label in ("terminal_abs", "terminal_hit") else usable)
    assert asset["tenors"]["252"]["evolving"]["1Y"]["range"]["end"] is None
    _, _, brief = publish.brief_and_coverage(out, meta, result, last)
    ranked = brief["travelling_more"] + brief["travelling_less"]
    assert len(ranked) == 1 and ranked[0]["end"] == usable
    t["evolving"]["1Y"]["range"]["end"] = "invalid"
    with pytest.raises(ValueError):
        audit.asset(asset)
