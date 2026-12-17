"""Generated tapes only. Verify C13 candidates against actual C11 prefixes."""
from datetime import UTC, date, datetime, time
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from analogs import attention as match, packed, paths
from attention.score import score
from research.c13 import analogs, trend
from research.c13.screen import candidates
from scripts.freshness import is_session
from scripts.trendlabels import attention_strip as strip, ta_metrics, trendlabels as tl


@pytest.mark.parametrize("lags", [(1, 4), (5, 21), (None, 1)])
def test_screen_never_drops_a_native_signal(lags):
    rng = np.random.default_rng(13)
    x = np.round(rng.normal(size=400), 1)
    x[::31] = np.nan
    x[50:100] = 2.
    x[140:177] = np.arange(37) * .1
    x[271] = 1e8
    widths = rng.integers(21, 120, len(x))
    forced = np.arange(len(x)) % 27 == 0
    dates = pd.bdate_range("1999-01-04", periods=len(x)).date
    history = list(zip(dates, x))
    for deltas in (None, (rng.normal(0, 3, len(x)), rng.normal(0, 3, len(x)))):
        keep = candidates(x, widths, lags, deltas=deltas, forced=forced)
        assert not keep.all()
        for i, (day, value) in enumerate(history):
            row = score(value, history[max(0, i - widths[i]):i], tab="trend", item_id="A", label="A",
                        obs_date=day, as_of=day, flip=forced[i], lags=lags,
                        deltas=None if deltas is None else [x[i] for x in deltas])
            if row and row["signal"]:
                assert keep[i]


def _prices(asset, n=500):
    days = pd.bdate_range("2021-01-01", periods=n+80).date
    cal = ta_metrics.calendar_for(asset)
    days = [d for d in days if is_session(cal, d)][:n]
    values = np.random.default_rng(13).normal(size=len(days)).cumsum() + 100
    values[-1] -= 15
    return [(d, float(x), None, None) for i, (d, x) in enumerate(zip(days, values)) if i not in (221, n-6)]


@pytest.mark.parametrize("asset", ["EURUSD", "UST10Y"])
def test_trend_winners_equal_native_build_at_selected_prior_closes(asset):
    bars = _prices(asset)
    replay = {r["obs_date"]: r for r in trend.rows(asset, bars)}
    assert not list(trend.rows(asset, bars[:139]))
    assert any(r["score"] < 60 for r in replay.values())
    assert any(r["signal"] == "FLIP" for r in replay.values())
    for n in (140, 198, 222, 351, 423, 465, len(bars)):
        day = bars[n-1][0]
        cutoff = datetime.combine(day, time(23), UTC)
        label = tl.make_row(strip.NATIVE[asset], bars[:n], "generated", None, cutoff)
        expected = strip._scan(label, bars[:n], cutoff)
        assert expected == replay.get(day.isoformat())


def test_signed_flips_and_future_negative_wti():
    bars = _prices("UST10Y")
    votes = strip.tm1_ensemble(bars, rates=True)
    rows = [r for r in trend.rows("UST10Y", bars) if r["x"]["metric"] == "tm1"]
    assert rows
    for row in rows:
        day = date.fromisoformat(row["obs_date"])
        previous = max(d for d in votes if d < day)
        assert row["x"]["direction"] == np.sign(votes[previous] - votes[day])
    bars = _prices("WTI")
    prefix = list(trend.rows("WTI", bars[:-1]))
    later = bars[:-1] + [(bars[-1][0], -1., None, None)]
    assert prefix == [r for r in trend.rows("WTI", later) if r["obs_date"] < str(bars[-1][0])]


def test_vix_combined_flip_has_no_direction_and_uses_only_prior_1260_sessions():
    bars = [(d, c, c+.6, c-.6) for d, c, _, _ in _prices("SPX", n=1440)]
    flip = [r for r in trend.rows("VIX", bars) if r["signal"] == "FLIP"][-1]
    assert flip["x"]["direction"] == 0
    assert 1200 < flip["x"]["n"] <= 1260
    day = date.fromisoformat(flip["obs_date"])
    prior = [b for b in bars if b[0] <= day]
    cutoff = datetime.combine(day, time(23), UTC)
    label = tl.make_row(dict(id="VIX", cls="ratio", dp=2, up="volatility rises"),
                        prior, "generated", None, cutoff, expected=day, behind=0)
    assert strip._scan(label, prior, cutoff) == flip


def test_analogs_weekdays_gaps_and_past_only_daily_match():
    dates = pd.bdate_range("2013-01-01", periods=1450).delete(slice(810, 825))
    prices = np.random.default_rng(19).normal(size=len(dates)).cumsum()
    series = pd.Series(np.exp(prices/100), index=dates, name="SPX")
    assert analogs.rows(series.iloc[:match.WINDOW], "%") == []
    tape = paths.Tape.make(series.to_frame(), {"SPX": "%"})
    matches = list(analogs._matches(tape))
    grids = list(analogs._weekly_series(tape, matches))
    assert matches[830] is None  # 120-session lead-in crosses the missing month.
    for i in (950, 1230, 1291, 1407):
        prefix = paths.Tape.make(series.iloc[:i+1].to_frame(), {"SPX": "%"})
        latest = matches[i]
        assert latest
        current = [(ref, latest.distance, None) for ref in latest.refs]
        weekly = list(match._metrics(match._weekly(prefix, current)))
        offset = (dates[i] - dates[0]).days
        actual, grid = grids[offset % 7]
        k = offset // 7
        assert actual[k]
        assert [(str(d), v) for d, v in grid[k-match.WEEKS:k+1]] == weekly

    # Use one prefix's actual native ranks, not a precomputed future winner.
    tape_rows = analogs.rows(series, "%")
    assert tape_rows
    row = tape_rows[-1]
    past = series.loc[:row["obs_date"]]
    book = packed.compact(paths.daily(past.to_frame(), {"SPX": "%"}), past)
    item = dict(symbol="SPX", packed=True, clock="US", expected=row["obs_date"])
    index = dict(as_of=row["obs_date"], cutoff=row["obs_date"]+"T22:00:00+00:00", clocks={"US": []})
    reference = min(match.asset_rows(index, item, book), key=lambda r: (-r["score"], r["label"]))
    assert (reference["signal"], reference["score"], reference["x"]["metric"]) == (
        row["signal"], row["score"], row["x"]["metric"])
    series.iloc[-20:] *= 10
    cutoff = str(series.index[-20].date())
    assert [r for r in tape_rows if r["obs_date"] < cutoff] == [
        r for r in analogs.rows(series, "%") if r["obs_date"] < cutoff]


def test_publisher_dates_exclude_superseded_prints():
    # Japanese year-end closure, and the Wednesday in a Friday RBA F2 batch.
    assert analogs._published("JP", date(2025, 12, 30)) == "2026-01-05"
    assert analogs._published("UK", date(2026, 12, 18)) is None
    assert analogs._published("UK", date(2026, 12, 31)) == "2027-01-04"
    assert analogs._published("AU", date(2026, 10, 21)) == "2026-10-23"
    assert analogs._published("AU", date(2026, 10, 20)) is None
    assert analogs._published("AU", date(2026, 10, 23)) is None
    assert analogs._published("AU", date(2026, 10, 23), weekly=True) == "2026-10-30"
    assert analogs._published("UK", date(2026, 12, 18), weekly=True) is None
    assert trend._available("EUR10Y_AAA", "2026-12-24") == "2026-12-28"


def test_trend_ny_final_hour_cannot_be_an_earlier_or_unobserved_print():
    utc = pd.to_datetime(["2025-01-06 21:00", "2025-01-07 20:00", "2025-01-08 21:00",
                          "2025-06-06 20:00", "2025-06-09 21:00"], utc=True)
    hours = pd.DataFrame({"close": [1., 1., np.nan, 1., 1.]}, index=utc)
    assert trend._final_hours(hours) == {"2025-01-06", "2025-06-06"}


def test_trend_observed_fx_ranges_and_prior_thin_prints():
    wall = pd.to_datetime(["2025-03-09 17:00", "2025-03-10 04:00", "2025-03-10 16:00",
                           "2025-03-10 17:00", "2025-03-11 14:00", "2025-03-12 09:00"])
    starts = wall.tz_localize(tl.NY).tz_convert("UTC")
    values = np.array([1., 3., 2., 4., 5., 6.])
    hours = pd.DataFrame(dict(open=values, close=values, high=values+.1, low=values-.1), index=starts)
    strict = trend._ny_bars(hours, thin=False)
    assert list(strict.index) == [pd.Timestamp("2025-03-10")]
    assert list(strict.iloc[0]) == pytest.approx([1., 3.1, .9, 2.])
    thin = trend._ny_bars(hours, thin=True)
    assert list(thin.close) == [2., 5.]
    assert trend._final_hours(hours) == {"2025-03-10"}


def test_trend_spread_uses_common_sessions_and_never_fills_ranges():
    days = pd.bdate_range("2025-03-03", periods=5)
    frames = {"UST10Y": pd.DataFrame({"close": [101., 102., 103., 104., 105.]}, index=days),
              "UST2Y": pd.DataFrame({"close": [99., 101., 106.]}, index=days[[0, 2, 4]])}
    spread = trend._synthetic(SimpleNamespace(as_of="2025-03-06"), "US2Y10Y", frames)
    assert spread.index.equals(days[[0, 2]])
    assert list(spread.close) == [2., 2.]
    assert spread[["high", "low"]].isna().all().all()
    ctx = SimpleNamespace(as_of="2025-03-06", units={"EU10Y": "bp"}, prices={"EU10Y": frames["UST2Y"].close})
    # The euro-area AAA rate is never a substitute for the German leg.
    with pytest.raises(KeyError, match="DE10Y"):
        trend._synthetic(ctx, "US_DE_10Y", frames)
    ctx.units["DE10Y"] = "bp"
    ctx.prices["DE10Y"] = frames["UST2Y"].close + 3
    assert list(trend._synthetic(ctx, "US_DE_10Y", frames).close) == [-1., -1.]


def test_trend_keeps_flat_settlements_in_both_legs(monkeypatch):
    days = pd.bdate_range("2025-03-03", periods=3)
    flat = pd.DataFrame(dict(open=[1., 2., 3.], close=[1., 2., 3.], high=[2., 2., 4.],
                             low=[.5, 2., 2.]), index=days)
    both = {"GC=F": flat * 2, "SI=F": flat}
    monkeypatch.setattr(strip, "NATIVE", {s: strip.NATIVE[s] for s in ("GOLD", "SILVER")})
    monkeypatch.setattr(trend.ratios, "SPECS", {"GOLD_SILVER": trend.ratios.SPECS["GOLD_SILVER"]})
    monkeypatch.setattr(trend, "yahoo", lambda ctx, ticker: both[ticker])
    prices = {"tech:GOLD_FUT": flat.close * 2, "tech:SILVER_FUT": flat.close}
    ctx = SimpleNamespace(as_of="2025-03-05", prices=prices, bars={"SILVER_FUT": flat.iloc[[0, 2]]},
                          add_price=lambda key, close, *_: prices.update({key: close}))
    frames = {s: f for s, _, f in trend._frames(ctx)}
    assert frames["SILVER"].index.equals(days)
    assert prices["trend:GOLD_SILVER"].tolist() == [2., 2., 2.]
