"""Synthetic checks for C15 observation timing and regime definitions."""
import json
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from research.c15 import markets as m


def fixings():
    rows = []
    for day in ("2005-01-03", "2005-01-04", "2005-01-05"):
        for ccy in m.G10_FIX:
            value = 2. if ccy == "USD" else 1.
            if day == "2005-01-04" and ccy == "CAD":
                value = 3.
            if day == "2005-01-05" and ccy == "NOK":
                continue
            rows.append([f"EXR.D.{ccy}.EUR.SP00.A", ccy, day, value, "A", 0])
    return pd.DataFrame(rows, columns=[
        "KEY", "CURRENCY", "TIME_PERIOD", "OBS_VALUE", "OBS_STATUS", "UNIT_MULT"])


def test_fixing_basket_direction_equal_weights_and_common_dates():
    data = fixings()
    basket = m.fx_basket(data.to_csv(index=False).encode())
    assert len(basket) == 2
    assert np.exp(basket.iloc[0]) == pytest.approx(2.)
    assert basket.diff().iloc[-1] == pytest.approx(-np.log(3.) / 9)
    data.loc[data.CURRENCY.eq("CAD"), "UNIT_MULT"] = 2
    with pytest.raises(ValueError, match="Unexpected ECB"):
        m.fx_basket(data.to_csv(index=False).encode())


def test_market_clock_stops_before_signal_and_expires():
    days = pd.date_range("2020-01-01", periods=13)
    states = pd.Series(["lt15", "gt25", None], index=days[[0, 2, 11]])
    labels, stamps = m.as_known({"vix": states}, days)
    assert pd.isna(labels.vix.iloc[0])
    assert labels.vix.iloc[2] == "lt15"
    assert stamps.vix.iloc[2] == days[0]
    assert labels.vix.iloc[3:10].eq("gt25").all()
    assert labels.vix.iloc[10:].isna().all()
    assert stamps.vix.iloc[10:].isna().all()
    reset, _ = m.as_known({"vix": pd.Series(["lt15", None], index=days[:2])}, days)
    assert reset.vix.iloc[1] == "lt15" and pd.isna(reset.vix.iloc[2])
    with pytest.raises(ValueError, match="Duplicate"):
        m.as_known({"vix": pd.concat([states, states])}, days)


def _prices(n=350):
    days = pd.bdate_range("2003-12-01", periods=n)
    prices = {k: pd.Series(100., index=days) for k in [*m.TAPES, "fx_log"]}
    prices["tech:VIX"][:] = 20.
    return prices


def test_boundaries_and_trailing_windows():
    panel = _prices()
    panel["tech:VIX"].iloc[-5:] = [14.99, 15., 20., 25., 25.01]
    panel["tech:US10Y"].iloc[-2:] = [99., 100.]
    panel["SPX"].iloc[-2:] = [90., 89.99]
    panel["DXY"].iloc[-2:] = [100., 99.]
    result = m.classify(panel)
    assert result["vix"].iloc[-5:].tolist() == ["lt15", "15to25", "15to25", "15to25", "gt25"]
    assert result["vix_med"].iloc[-5:].tolist() == ["below", "below", "above", "above", "above"]
    assert result["curve"].iloc[-2:].tolist() == ["inverted", "normal"]
    assert result["drawdown"].iloc[-2:].tolist() == ["le10", "gt10"]
    assert result["usd"].iloc[-2:].tolist() == ["above", "below"]
    assert result["usd"].first_valid_index() == panel["DXY"].index[199]
    assert result["fxvol"].isna().all() and result["ratesvol"].isna().all()


def test_rv_matches_prior_three_calendar_years_only():
    days = pd.bdate_range("2000-01-03", "2005-06-15")
    moves = np.random.default_rng(12).normal(size=len(days))
    rates = pd.Series(moves.cumsum(), index=days)
    states = m.volatility(rates)
    assert states.index[21] + pd.DateOffset(years=3) <= states.first_valid_index()
    interrupted = rates.drop(days[-30:-10])
    assert m.volatility(interrupted).iloc[-10:].isna().all()
    # Direct calculation without pandas' variable-window indexer.
    rv = pd.Series(np.std(np.lib.stride_tricks.sliding_window_view(moves[1:], 21), axis=1, ddof=1),
                   index=days[21:])
    for day in days[-300::7]:
        history = rv.loc[(rv.index >= day - pd.DateOffset(years=3)) & (rv.index < day)]
        lo, hi = np.quantile(history, [1 / 3, 2 / 3])
        expected = "bottom" if rv[day] < lo else "top" if rv[day] > hi else "middle"
        assert states[day] == expected
    rates.iloc[-20:] *= 100
    changed = m.volatility(rates)
    pd.testing.assert_series_equal(states.iloc[:-20], changed.iloc[:-20])


def test_archive_uses_only_quoted_providers_and_exports_labels(tmp_path, monkeypatch):
    work = tmp_path / "work"
    out = tmp_path / "out"
    ctx = SimpleNamespace(prices=_prices(), units={k: v[0] for k, v in m.TAPES.items()},
                          sources={k: v[1] for k, v in m.TAPES.items()})
    monkeypatch.setattr(m, "load", lambda _: ctx)
    monkeypatch.setattr(m, "AS_OF", "2005-01-12")

    def redirect(*args, **kwargs):
        assert args == (m.ECB,) and not kwargs["allow_redirects"]
        return SimpleNamespace(status_code=307)

    monkeypatch.setattr(m.requests, "get", redirect)
    with pytest.raises(OSError, match="307"):
        m.build(tmp_path, work, out, fetch=True)
    assert not (work / "exr").exists()
    (work / "exr").write_bytes(fixings().to_csv(index=False).encode())
    labels = m.build(tmp_path, work, out)
    assert set(f.name for f in out.iterdir()) == {"markets.csv", "markets_dates.csv", "markets_audit.json"}
    assert list(labels) == ["vix", "vix_med", "fxvol", "ratesvol", "usd", "drawdown", "curve"]
    audit = json.loads((out / "markets_audit.json").read_text())
    assert audit["available"]["vix"] == 12
    assert audit["available"]["fxvol"] == 0
    ctx.sources["tech:VIX"] = "Unverified series"
    with pytest.raises(ValueError, match="Unexpected unit or provider"):
        m.build(tmp_path, work, out)
