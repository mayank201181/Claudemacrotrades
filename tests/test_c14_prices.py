"""Synthetic, offline checks for the C14 observation clock and unit conventions."""
from datetime import date, timedelta
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from research.c14 import prices
from seasonality import core


def _ctx(data, *, unit="%", source="public"):
    return SimpleNamespace(prices=data, units=dict.fromkeys(data, unit), sources=dict.fromkeys(data, source))


def test_cross_and_runup_measure_completed_windows_only():
    values = np.r_[np.arange(1., 25.), 1., 40.]
    series = pd.Series(values, index=pd.bdate_range("2022-01-03", periods=len(values)))
    cross, run = prices.momentum(series, "%")
    assert cross[-3:].tolist() == [0., -1., 1.]
    assert np.isnan(cross[:5]).all() and np.isnan(run[:20]).all()
    risk = np.std(series.pct_change().iloc[-20:], ddof=1)
    assert run[-1] == pytest.approx((values[-1] / values[-6] - 1) / (risk * np.sqrt(5)))
    assert prices.momentum(series, "bp")[1][-1] == pytest.approx(
        (values[-1] - values[-6]) / (np.std(np.diff(values[-21:]), ddof=1) * np.sqrt(5)))
    series.index = series.index[:-1].append(pd.DatetimeIndex([series.index[-1] + pd.Timedelta(days=20)]))
    assert all(np.isnan(x[-1]) for x in prices.momentum(series, "%"))


def test_release_dates_and_h4_exclude_later_closes():
    s = pd.Series(np.r_[np.arange(1., 31.), 1.], index=pd.bdate_range(end="2024-06-14", periods=31))
    assert prices.release_days(_ctx({"tech:JP10Y": s}, unit="bp"), "tech:JP10Y")[-1] == np.datetime64("2024-06-17")
    assert prices.release_days(_ctx({"X": s}, source="Fed H.10 noon NY fix"), "X")[-1] == np.datetime64("2024-06-18")
    maps = pd.DataFrame({"map": [1, 2, 3], "outcome": ["X", "Y", "X__Y"], "role": ["own", "own", "joint"]})
    events = pd.DataFrame({"event": [1, 2, 3, 4], "map": [1, 1, 1, 3], "direction": [1, 1, 0, 1],
                           "known_date": "2024-06-14", "bar_utc": ["", "2024-06-14T10:00Z", "", ""]})
    joint = pd.DataFrame({"event": [4], "map_a": [1], "map_b": [2], "side_a": [1], "side_b": [-1]})
    # Missing Y. A positive on the first leg suffices, a negative needs both assessed.
    result = prices.features(_ctx({"X": s}), events, maps, joint).set_index("event")
    assert result.at[1, "turn"] == result.at[4, "turn"] == 1
    assert result.at[2, "turn"] == 0
    assert result.at[2, "price_date"] == pd.Timestamp("2024-06-13")
    assert np.isnan(result.at[3, "turn"]) and np.isnan(result.at[3, "runup"])
    assert result.at[4, "runup_a"] == 0 and np.isnan(result.at[4, "runup"])
    assert np.isnan(result.at[4, "turn_b"])


@pytest.mark.parametrize("anchor", [date(2021, 1, 4), date(2024, 2, 29), date(2025, 12, 31)])
def test_seasonal_states_match_public_windows_without_later_data(anchor):
    days = pd.bdate_range("2005-01-01", "2026-06-01")
    s = pd.Series(100 + np.random.default_rng(14).normal(size=len(days)).cumsum() * .1, index=days)
    prefix = s.loc[:str(anchor)]
    public = core.Series({"unit": "price"}, prefix.index, prefix)
    windows = core.per_year(public, [anchor], 10)[0]
    _, weekly = core.calendar_years(public, anchor)
    sunday = anchor - timedelta(days=(anchor.weekday() + 1) % 7)

    def week(d):
        year, number, _ = d.isocalendar()
        return [weekly[year - j][number - 1] for j in range(1, 11)]

    def state(vals):
        stats = core.stats(vals)
        if not stats or stats["n"] < 5:
            return np.nan
        return stats["sign"] if stats["hit"] / stats["n"] >= .70 else 0

    one = week(sunday)
    two = [a + b if a is not None and b is not None else None
           for a, b in zip(one, week(sunday - timedelta(days=7)))]
    expected = [state(one), state(windows[1]), state(two), state(windows[2])]
    s.iloc[len(prefix):] = -10000  # Changing the future must not change the unit, signs or availability.
    actual = prices.seasonal_states(s, "%", s.index, [anchor])
    np.testing.assert_allclose(np.array(actual).ravel(), expected, equal_nan=True)


def test_strength_and_missing_seasonality():
    rows = np.array([[1] * 7 + [-1] * 3, [1] * 6 + [-1] * 4, [-1] * 4 + [np.nan] * 6])
    np.testing.assert_allclose(prices._strong(rows), [1., 0., np.nan], equal_nan=True)
    old = np.array([1., np.nan, 0., 0.])
    new = np.array([0., -1., 0., 0.])
    other = np.array([np.nan, np.nan, np.nan, 1.])
    np.testing.assert_allclose(prices.seasonal_shift((old, new, other, other), np.ones(4)),
                               [1., 1., np.nan, 0.], equal_nan=True)


def test_release_overlay_before_entry_and_no_forward_fields(tmp_path):
    # An observation can be known on Friday and roll to Monday for C13 outcomes.
    # Supply no outcome columns at all. A Monday jump must not determine Friday's tags.
    inputs = {
        "mapping": "map,role,outcome,tab,note\n1,own,X,cftc,weekly\n",
        "events": "event,cell,map,obs_date,entry_date,bar_utc\n1,2,1,2024-06-11,2024-06-17,\n",
        "forward_table": "cell,direction\n2,1\n",
        "joint_events": "event,map_a,map_b,side_a,side_b\n",
        "changes_overlay": "event,release_date\n1,2024-06-14\n",
    }
    for name, content in inputs.items():
        (tmp_path / f"{name}.csv").write_text(content)
    e, m, j = prices.read_events(tmp_path, tmp_path / "changes_overlay.csv")
    assert e.known_date.tolist() == ["2024-06-14"]
    s = pd.Series(np.r_[np.arange(1., 31.), 1., 40.], index=pd.bdate_range(end="2024-06-17", periods=32))
    full = prices.features(_ctx({"X": s}), e, m, j)
    prefix = prices.features(_ctx({"X": s.iloc[:-1]}), e, m, j)
    pd.testing.assert_frame_equal(full, prefix)
    assert full.turn.tolist() == [1]
    assert full.price_date.tolist() == [pd.Timestamp("2024-06-14")]


def test_rba_batch_holds_back_unpublished_quotes():
    s = pd.Series([100., 101., 102., 103., 104.], index=pd.bdate_range("2024-06-17", periods=5))
    ctx = _ctx({"AU10Y": s}, unit="bp")
    rel = prices.release_days(ctx, "AU10Y")
    assert rel.tolist() == [date(2024, 6, 21)] * 3 + [date(2024, 6, 28)] * 2
    tags = prices._one(ctx, "AU10Y", np.array(["2024-06-20", "2024-06-21"], dtype="datetime64[D]"),
                       np.ones(2))
    assert np.isnat(tags["price_date"][0])
    assert tags["price_date"][1] == np.datetime64("2024-06-19")


def test_cache_and_map_limits_keep_the_original_source(tmp_path):
    ctx = prices._context(tmp_path)
    days = pd.bdate_range("2024-01-02", periods=8)
    ctx.add_price("X", pd.Series(np.arange(8.) + 100, index=days), "%", "synthetic")
    table = pd.DataFrame(dict(source=["synthetic"], unit=["%"], first=["2024-01-03"],
                              last=["2024-01-09"]), index=["X"])
    prices.clip(ctx, table)
    prices._save(ctx)
    reloaded = prices.load(tmp_path)
    assert reloaded.prices["X"].index.tolist() == list(days[1:6])
    assert reloaded.sources == {"X": "synthetic"}
    table.at["X", "source"] = "different"
    with pytest.raises(ValueError, match="Different source"):
        prices.clip(reloaded, table)


def test_joint_audit_tracks_each_contract_on_common_closes(tmp_path):
    from research.c13.outcomes import Tape

    idx = pd.bdate_range("2024-01-01", periods=100)
    x = pd.Series(100 + np.arange(len(idx)) ** 1.2, index=idx)
    y = pd.Series(20 + np.cos(np.arange(len(idx))), index=idx).drop(idx[7])
    ctx = _ctx({"X": x, "Y": y})
    (tmp_path / "mapping.csv").write_text("map,outcome\n1,X\n2,Y\n")
    (tmp_path / "joint_events.csv").write_text(
        "event,map_a,side_a,strike_a,map_b,side_b,strike_b\n1,1,1,2,2,-1,4\n2,1,1,1,2,1,2\n")
    common = y.index.to_numpy("datetime64[D]").astype(int)
    values = (x.loc[y.index].to_numpy(), y.to_numpy())
    sd = Tape(common, values, ("%", "%"), (50, -25)).sd[79]
    day = y.index[79].date()
    (tmp_path / "events.csv").write_text(
        f"event,entry_date,sd60\n1,{day},{sd}\n2,{day},{sd}\n")
    # The second observation has an intentionally incorrect archived scale.
    assert prices.joint_coverage(ctx, tmp_path) == {"n": 2, "date_matched": 2, "risk_matched": 1}
