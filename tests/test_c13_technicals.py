"""Generated study tapes only. Compare the replay with native C11 prefixes."""
from datetime import date
import math
from statistics import median
from threading import Event
from urllib.error import HTTPError

import numpy as np
import pandas as pd
import pytest

from attention.score import _score_slots, percentile, score
from research.c13 import prices as market
from research.c13 import technical_prices as prices, technicals as replay
from research.c13.model import Replay
from technicals import attention, data, h4, indicators


def _bars(index, asset="EURUSD"):
    rng = np.random.default_rng(1317)
    px = np.exp(rng.normal(0, .01, len(index)).cumsum())
    day = pd.DataFrame(dict(open=px, high=px * 1.003, low=px * .997, close=px), index=index)
    day.attrs.update(asset=asset, asset_class="FX G10" if asset == "EURUSD" else "Rates")
    return day


def test_replay_slots_equal_dated_scorer_with_missing_values_and_prior_only_ties():
    ix = pd.bdate_range("2020-01-01", periods=400).date
    values = [None if i % 11 == 0 else float(i % 4) for i in range(len(ix))]
    common = dict(tab="technicals", item_id="EURUSD", label="test")
    for i in (245, 300, 356, 372):
        prior = dict(zip(ix[:i], values[:i]))
        prior[ix[i]], prior[ix[-1]] = 1e6, 1e6
        assert score(values[i], prior, **common, obs_date=ix[i], as_of=ix[i]) == _score_slots(
            values[i], values[:i], **common, obs=ix[i], cutoff=ix[i])


@pytest.mark.parametrize("offset", [-100, 0, 100, 1e16])
def test_sorted_midrank_and_mad_match_original_statistics(offset):
    obs = date(2026, 1, 7)
    for n in (51, 52):
        slots = [float(offset + i % 9 - 4) for i in range(n)]
        current = float(offset + 1)
        row = _score_slots(current, slots, tab="technicals", item_id="X", label="X", obs=obs, cutoff=obs)
        assert row["pctl"] == round(percentile(slots, current), 2)
        center = median(slots)
        mad = median(abs(v - center) for v in slots)
        resolution = 4 * math.ulp(median(map(abs, slots)))
        assert row["z"] == (round((current - center) / (1.4826 * mad), 3) if mad > resolution else None)


def _native(asset, tf, frame, actual):
    stamp = frame.index[-1]
    meta = dict(id=asset, daily=str(actual), status="fresh", weekly=str(stamp.date()),
                weeklySession=str(actual), weeklyStatus="fresh", sessions_behind=0)
    if tf == "H4":
        meta.update(last_bar_end_utc=stamp.isoformat(), current=True, calendar_year={})
        tapes = {}
        h4.h4_readings(frame, keep=tapes)
    else:
        tapes = indicators.evaluate(frame, tf)[1]
    native = attention.scan(meta, tf, frame, tapes, stamp)
    if native:
        native["x"].pop("stale_after", None)
    return native


@pytest.mark.parametrize("tf,asset", [("D", "EURUSD"), ("W", "EURUSD"), ("D", "US10Y"), ("H4", "EURUSD")])
def test_each_frame_matches_the_same_c11_builder_on_historical_prefixes(tf, asset):
    ix = pd.bdate_range("2022-01-03", periods=590)
    if tf == "W":
        ix = pd.date_range("2019-01-04", periods=320, freq="W-FRI")
    if tf == "H4":
        # Multi-slot, crossing DST, including a missing slot for one NY hour.
        ix = ix[:250] + pd.Timedelta(hours=1)
        ix = ix.union(ix + pd.Timedelta(hours=4)).tz_localize(prices.NY).tz_convert("UTC")
    bars = _bars(ix.delete([59, 91, 255]), asset)
    if asset == "US10Y":
        bars["close"] = (bars.close * 250).round()
        bars[["open", "high", "low"]] = np.nan
    observed = bars.index.date
    if tf == "W":
        observed[::7] = (bars.index[::7] - pd.Timedelta(days=1)).date
    fast = dict(replay._rows(asset, tf, bars, observed=observed))
    assert fast
    cases = {item["signal"]: i for i, item in fast.items()}
    for i in {*cases.values(), len(bars) - 1, min(fast), max(fast), max(fast) - 1}:
        expected = _native(asset, tf, bars.iloc[:i + 1], observed[i])
        assert fast.get(i) == expected
    # Future membership and final readings cannot change a previous row.
    cut = len(bars) - 50
    assert dict(replay._rows(asset, tf, bars.iloc[:cut], observed=observed[:cut])) == {
        i: row for i, row in fast.items() if i < cut}


def test_breadth_membership_and_rare_flag_counts_change_only_on_known_bars():
    frame = _bars(pd.bdate_range("2024-01-01", periods=570))
    rng = np.random.default_rng(471)
    tapes = {}
    for key in ("rsi", "macd", "adx", "stochastic"):
        values = pd.Series(rng.uniform(1, 90, len(frame)), index=frame.index)
        values.iloc[[512, 537]] = 99
        if key == "adx":
            values.iloc[537] = np.nan
        tapes[key] = indicators.Tape(values, values * 0, {})
    flag = pd.Series(False, index=frame.index)
    flag.iloc[[510, 535]] = True
    tapes["rsi"].flags["above70"] = flag
    key = "EURUSD"
    readings = {k: t.reading.to_numpy() for k, t in tapes.items()}
    oracle = dict(replay._walk(key, "D", frame, np.arange(len(frame)), tapes, readings, frame.index.date,
                               np.ones(len(frame), bool)))
    for i in (510, 512, 535, 537):
        day = frame.index[i]
        cut = {k: indicators.Tape(t.reading.iloc[:i+1], t.state.iloc[:i+1],
                                  {flag: v.iloc[:i+1] for flag, v in t.flags.items()}) for k, t in tapes.items()}
        row = attention.scan(dict(id=key, daily=str(day.date()), status="fresh", sessions_behind=0),
                             "D", frame.iloc[:i+1], cut, day)
        assert row == oracle[i]


def test_bar_entry_uses_local_session_and_requires_fx_terminal_print():
    start = pd.Timestamp("2026-03-08 17:00", tz=prices.NY).tz_convert("UTC")
    hours = _bars(pd.date_range(start, periods=24, freq="h").delete(7))
    bars = h4.four_hour(hours, start + pd.Timedelta(hours=24), fx=True)
    days, ok = replay._h4_sessions("EURUSD", hours, bars)
    assert all(days.date == date(2026, 3, 9))
    assert ok.tolist() == [True, False, True, True, True, True]
    assert bars.close.iat[0] == hours.close.iat[3] != hours.close.iat[-1]


def test_grid_end_after_the_cash_close_must_contain_the_last_exchange_print():
    start = pd.Timestamp("2026-01-05 09:30", tz=prices.NY).tz_convert("UTC")
    frame = _bars(pd.date_range(start, periods=7, freq="h"), "SPX")
    for hours, complete in ((frame, True), (frame.iloc[:-1], False)):
        bars = h4.four_hour(hours, start + pd.Timedelta(hours=8))
        days, ok = replay._h4_sessions("SPX", hours, bars)
        assert all(days.date == date(2026, 1, 5))
        assert ok.tolist() == [True, complete]


def test_candle_grid_excludes_missing_hours_and_preserves_spot_cut():
    ix = pd.date_range("2026-04-05 18:00", periods=23, freq="h", tz=prices.NY).tz_convert("UTC")
    spot = _bars(ix)
    day = prices._metal_day(spot)
    assert day.close.iat[0] == spot.close.iat[-1] and str(day.index[0].date()) == "2026-04-06"
    assert prices._metal_day(spot.iloc[:-1]).empty
    cn = _bars(pd.date_range("2026-01-05 09:30", periods=6, freq="h", tz="Asia/Shanghai").tz_convert("UTC"))
    assert prices._local_day("CSI300", cn).close.iat[0] == cn.close.iat[-1]
    assert prices._local_day("CSI300", cn.drop(cn.index[2])).empty


def test_study_cleaning_does_not_compress_the_forward_session_calendar(tmp_path):
    raw = _bars(pd.bdate_range("2026-03-05", periods=6), "SILVER_FUT")
    raw.iloc[1] = raw.close.iat[1]  # Valid settlement, missing range.
    clean = data.clean(raw, "SILVER_FUT", [])
    ctx = Replay(tmp_path, tmp_path, "2026-03-10")
    prices._register(ctx, "SILVER_FUT", "Commodities", clean, "synthetic", closes=raw.close)
    assert raw.index[1] not in ctx.bars["SILVER_FUT"].index
    assert ctx.prices["tech:SILVER_FUT"].index.tolist() == raw.index[:4].tolist()
    assert ctx.prices["tech:SILVER_FUT"].iat[2] == raw.close.iat[2]


def test_cper_only_rejects_flat_zero_volume_jumps_from_a_previous_accepted_close(tmp_path, monkeypatch):
    dates = pd.bdate_range("2026-03-02", periods=8)
    levels = [100, 67, 68, 100, 120, 150, 200, 250]
    quote = {key: levels.copy() for key in data.OHLC}
    quote["volume"] = [100, 0, 0, 0, 0, 100, 0, None]
    quote["high"][6] += 1
    chart = dict(meta=dict(symbol="CPER", exchangeTimezoneName="UTC"),
                 timestamp=dates.to_numpy(dtype="datetime64[s]").astype(int),
                 indicators=dict(quote=[quote]))
    monkeypatch.setattr(market, "_chart", lambda *_: chart)
    ctx = Replay(tmp_path, tmp_path, str(dates[-1].date()))
    raw = market.yahoo(ctx, "CPER", volume=True)
    plain = market.yahoo(ctx, "CPER")
    assert len(raw) == len(plain) == len(dates)
    assert "volume" not in plain
    # An exact 20% move, a traded jump, a range and unknown volume survive.
    expected = plain.drop(dates[[1, 2]])
    assert prices._cper(raw).equals(expected)
    assert prices._cper(raw.iloc[:3]).equals(expected.iloc[:1])
    del quote["volume"]
    assert prices._cper(market.yahoo(ctx, "CPER", volume=True)).equals(plain)


def test_ny_close_survives_gaps_but_requires_the_actual_closing_hour_across_dst():
    dates = ["2026-03-06 21:00", "2026-03-08 20:00", "2026-03-09 20:00", "2026-03-10 20:30"]
    hours = _bars(pd.DatetimeIndex(dates, tz="UTC"))
    closes = prices._ny_closes(hours)
    assert closes.index.tolist() == [pd.Timestamp("2026-03-06"), pd.Timestamp("2026-03-09")]
    assert closes.tolist() == hours.close.iloc[[0, 2]].tolist()


def test_unit_consistent_with_technical_catalog_even_without_a_price_tape():
    assert all(replay.unit(s) == "bp" for s in ("US2Y10Y", "DE10Y", "EU10Y", "HUF5YIRS", "USD5YSOFR"))
    assert all(replay.unit(s) == "%" for s in ("MOVE", "TLT", "XAUUSD", "EURUSD"))


def test_release_clock_uses_the_latest_available_day_and_week_per_batch(tmp_path, monkeypatch):
    ctx = Replay(tmp_path, tmp_path, "2026-10-30")
    bars = _bars(pd.bdate_range("2026-10-19", periods=5), "AU10Y")
    bars[["open", "high", "low"]] = np.nan
    prices._register(ctx, "AU10Y", "Rates", bars, "synthetic", "bp")

    def every_bar(asset, tf, frame, **_):
        for i, day in enumerate(frame.index):
            yield i, dict(tab="technicals", id=asset, score=76, signal="EXTREME HIGH",
                          obs_date=str(day.date()), x=dict(instrument=asset, frame=tf, direction=1))

    monkeypatch.setattr(replay, "_rows", every_bar)
    replay._asset(ctx, "AU10Y")
    ctx.save("releases")
    assert [(r[5]["frame"], r[4], r[7]) for r in ctx.load("releases")] == [
        ("D", "2026-10-21", "2026-10-23"),
        ("W", "2026-10-23", "2026-10-30"),
    ]
    for asset in ("EU2Y", "EU10Y"):
        assert replay._release(asset, "D", "2026-12-24") == "2026-12-28"
    assert replay._release("JP10Y", "D", "2025-12-30") == "2026-01-05"
    assert replay._release("UK10Y", "D", "2026-12-18") is None
    assert replay._release("US10Y", "D", "2026-12-18") == "2026-12-18"


def test_refused_feed_stops_without_retrying_or_requesting_other_pairs(tmp_path, monkeypatch):
    ctx = Replay(tmp_path, tmp_path, "2026-03-10")
    calls, stopped = [], Event()

    def refused(asset, *_):
        calls.append(asset)
        prices._stop_denied(1, HTTPError("https://example.invalid", 429, "limited", {}, None))

    monkeypatch.setattr(prices.feeds, "fetch_duka", refused)
    assert prices._duka(ctx, "EURUSD", stopped) is None
    assert prices._duka(ctx, "EURJPY", stopped) is None
    assert calls == ["EURUSD"] and stopped.is_set()
    assert any("HTTP 429" in s for s in ctx.missing)


def test_direction_is_reading_side_including_exhausted_run_and_neutral_leader():
    def direction(study, event=None, pctl=None):
        return attention._direction(dict(signal="NEW" if event else "CONFLUENCE",
                                         x=dict(study=study, event=event, lead_pctl=pctl)))
    assert direction("td", "Downside countdown 13") == -1
    assert direction("bollinger", "Squeeze began") == 0
    assert direction("outside", "Bullish outside bar") == 1
    assert direction("adx", pctl=99) == 0
    assert direction("ichimoku", pctl=1) == -1
    for signal in ("EXTREME HIGH", "EXTREME LOW"):
        for study in ("adx", "contraction"):
            assert attention._direction(dict(signal=signal, x=dict(study=study))) == 0
    assert attention._direction(dict(signal="EXTREME HIGH", x=dict(study="rsi"))) == 1
    assert direction("adx", "Positive DI crossed above negative DI") == 1
    signs = replay.event_signs()
    assert len(signs) == sum(len(s["flags"]) for s in attention.STUDIES.values())
    assert signs["td.Downside countdown 13"] == -1
    assert signs["adx.Negative DI crossed above positive DI"] == -1
    assert signs["outside.Bullish outside bar"] == 1
    assert signs["contraction.Inside bar"] == 0
