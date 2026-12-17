"""No external inputs. Exercise short calendars, mixed units and changes in coverage."""
from datetime import UTC, datetime, timedelta
import numpy as np
import pandas as pd
import pytest

from drivers_live import build as d

SEED = 20261217
NOW = datetime.strptime(str(SEED), "%Y%m%d").replace(hour=23, tzinfo=UTC)


def inputs(keys, periods=135):
    rng = np.random.default_rng(SEED)
    days = pd.bdate_range(end=NOW.date(), periods=periods).date
    return {k: pd.Series(np.exp(rng.normal(0, .01, len(days)).cumsum()), index=days) for k in keys}


def compare(levels, now=NOW):
    keys = ["SPX", "SOX", "USDJPY", "UST10"]
    return d.tokyo_pairs("NKY", levels, {k: d.YAHOO[k][2] for k in levels}, keys, now)


def test_prior_ny_cut_excludes_later_move_and_respects_holidays():
    levels = inputs(["NKY", "SPX", "SOX", "USDJPY", "UST10"])
    before = compare(levels)
    last = NOW.date()
    assert before["n"] == 60 and before["to"] == str(last)
    assert all(r["prior_last"] < str(last) for r in before["rows"])
    for side in ["known", "later"]:
        assert sum(before["model"][side].values()) == pytest.approx(before["model"]["actual"], abs=.0003)
    levels["SPX"].at[last] *= 2
    after = compare(levels)
    assert before["model"]["known"] == after["model"]["known"]
    assert before["model"]["later"] != after["model"]["later"]
    assert all(r["shift"] == r["rank_later"] - r["rank_known"] for r in after["rows"])
    # Never treat an unfinished NY bar as the "later" close.
    assert compare(levels, NOW.replace(hour=11))["to"] < str(last)
    # A scheduled gap disqualifies both affected daily returns and the following prior-cut pair.
    levels["SPX"] = levels["SPX"].drop(last - timedelta(days=2))
    assert compare(levels)["to"] < str(last - timedelta(days=2))
    friday = next(z for z in reversed(levels["NKY"].index) if z.weekday() == 4
                  and not d.is_session("XNYS", z - timedelta(days=1)) and d.is_session("XJPX", z))
    result = compare(levels, NOW.replace(day=friday.day, month=friday.month))
    r = next(r for r in result["rows"] if r["key"] == "SPX")
    assert result["to"] == str(friday) and r["prior_last"] == str(friday - timedelta(days=2))


def test_no_reduced_model_or_proxy_observations(monkeypatch):
    levels = inputs(["NKY", "SPX", "SOX", "USDJPY", "UST10"])
    monkeypatch.setattr(d, "FX_NATIVE_FROM", NOW.date() - timedelta(days=3))
    q = compare(levels)
    assert q["missing"] == ["USDJPY"] and "model" not in q and "USDJPY" in q["reason"]
    assert len(q["rows"]) == 3
    short = compare({k: s.tail(30) for k, s in levels.items()})
    assert not short["rows"] and "reason" in short


def freeze(levels):
    factors = d.MODEL["SPX"]
    ch = d.aligned(levels, {k: d.YAHOO[k][2] for k in levels}, ["SPX"]+factors)
    return d.freeze_comparison("SPX", levels, ch, dict(drivers=factors, resid_1m=0.), NOW)


def test_freeze_uses_no_measured_change_and_compares_linked_return():
    levels = inputs(["SPX", *d.MODEL["SPX"]])
    before = freeze(levels)
    levels["UST10"].iloc[-21:] *= 2
    levels["SPX"].iloc[-21:] *= 1.1
    after = freeze(levels)
    assert before["base"] == str(levels["SPX"].index[-22])
    assert [p["beta"] for p in after["parts"]] == [p["beta"] for p in before["parts"]]
    assert after["parts"][0]["shift"] != before["parts"][0]["shift"]
    assert after["fit"] != before["fit"]
    expected = 100 * (levels["SPX"].iloc[-1]/levels["SPX"].iloc[-22] - 1)
    assert after["residual"] + after["fit"] == pytest.approx(expected, abs=.00051)


def test_archive_replay_excludes_carried_holiday_rows():
    from research.c07.g6.spot import frozen
    frozen(inputs(["SPX", *d.MODEL["SPX"]], periods=520), NOW)


def test_no_freeze_for_replaced_factor_or_expected_missing_session():
    levels = inputs(["SPX", *d.MODEL["SPX"]])
    levels["BRENT"] = levels["BRENT"].drop(NOW.date() - timedelta(days=1))
    assert "BRENT" in freeze(levels)["reason"]
    assert "DIFF_EUR" in d.freeze_comparison("DXY", levels, None, None, NOW)["reason"]
    flat = inputs(["SPX", *d.MODEL["SPX"]])
    flat["VIX"][:] = 1.
    assert "Singular" in freeze(flat)["reason"]
