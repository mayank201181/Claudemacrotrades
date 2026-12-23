"""Generated A51 fixtures only. No acquisition, chart access or vendor prices."""
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from technicals import attention, audit, comparisons, data, h4, indicators, publish

SEED = 20261217
NOW = pd.Timestamp(str(SEED), tz="UTC") + pd.Timedelta(hours=10)
NY = "America/New_York"


def history(n=950):
    day, _ = data.clock("EURUSD", NOW)
    dates = pd.bdate_range(end=day, periods=n, name="date")
    rng = np.random.default_rng(SEED)
    v = np.exp(rng.normal(0, .01, len(dates)).cumsum())
    v[-1] = v[-2] * 1.8
    return pd.DataFrame(dict(open=v, high=v*1.005, low=v*.995, close=v), index=dates)


def test_daily_reuses_audited_cells_and_preserves_publication(tmp_path, monkeypatch, capsys):
    native, public = tmp_path / "work", tmp_path / "out"
    frame = history()
    day, week = data.clock("EURUSD", NOW)
    data.atomic_csv(frame, native / "bars/EURUSD.csv", index=True)
    meta = dict(asset="EURUSD", asset_class="FX G10", last=str(day.date()), expected=str(day.date()),
                last_week=str(week.date()), status="fresh", reason="")
    data.atomic_csv(pd.DataFrame([meta]), native / "coverage.csv")
    publish.publish(native, public, Path("technicals/base_rates.csv"), str(NOW.date()), NOW.isoformat())
    index = json.loads((public / "indicators.json").read_bytes())
    regular = comparisons.build(native, public)
    tracker = attention.Scanner()
    assert comparisons.build(native, public, scanner=tracker) == regular
    (public / "ta_comparisons.json").write_bytes(publish.encoded(regular))
    tracker.publish(public, index)
    path = public / "attention.json"
    doc = json.loads(path.read_bytes())
    audit.audit_output(public)
    assert doc["build_id"] == index["build_id"] and doc["count"] == 1
    item, = doc["rows"]
    assert item["x"]["frame"] == "D" and not item["stale"]
    assert item["obs_date"] == meta["last"] and item["age"] == 0
    assert item["x"]["tails"] == sum(pc is not None and (pc >= 98 or pc <= 2)
                                      for pc, n in regular["rows"]["EURUSD"]["D"]["ranks"].values())
    assert item["x"]["families"] >= 2 and "outer 2%" in item["reason"]
    ends = [pc for sid, (pc, n) in regular["rows"]["EURUSD"]["D"]["ranks"].items()
            if sid not in attention.STRENGTH and pc is not None]
    assert item["x"]["n_low"] == sum(pc <= 2 for pc in ends)
    assert item["x"]["n_high"] == sum(pc >= 98 for pc in ends) > 0
    assert doc["places"] == {"EURUSD": [meta["last"], 100.0]}  # The jump closes at the high of the year.
    for places in ({"EURUSD": ["2026-12-01", 5.0]}, {"EURUSD": [meta["last"], 101.0]}, {"OTHER": [meta["last"], 5.0]},
                   {"EURUSD": [meta["last"], 5.0, 1.17]}, [1.17]):
        path.write_bytes(publish.encoded({**doc, "places": places}))
        with pytest.raises(ValueError):
            audit.audit_output(public)
    counts = item["x"].pop("n_low"), item["x"].pop("n_high")
    old = attention._explain(item)  # An edition from before the counts.
    assert "side" not in old[0] and "outer 2% across" in old[1]
    item["x"]["n_low"], item["x"]["n_high"] = counts
    expiry = pd.Timestamp(item["x"]["stale_after"]).tz_convert(NY)
    assert expiry.hour == 17 and expiry.date() == NOW.date()
    item["x"]["close"] = [1, 2, 3]
    path.write_bytes(publish.encoded(doc))
    with pytest.raises(ValueError):
        audit.audit_output(public)
    path.unlink()

    def fail(*args):
        raise ValueError("sensitive source text")
    monkeypatch.setattr(attention, "place", fail)
    tracker = attention.Scanner()
    assert comparisons.build(native, public, scanner=tracker) == regular
    tracker.publish(public, index)
    sideless = json.loads(path.read_bytes())
    assert sideless["places"] == {} and sideless["rows"][0]["score"] == item["score"]
    assert "sensitive source text" not in capsys.readouterr().out
    path.unlink()
    monkeypatch.setattr(attention, "scan", fail)
    tracker = attention.Scanner()
    assert comparisons.build(native, public, scanner=tracker) == regular
    tracker.publish(public, index)
    assert not path.exists() and "sensitive source text" not in capsys.readouterr().out
    audit.audit_output(public)


def test_only_new_rare_event_excludes_today_and_missing_bars():
    frame = history(300)
    end = frame.index[-1]
    meta = dict(id="EURUSD", daily=str(end.date()), status="stale", sessions_behind=1)
    values = pd.Series(50., index=frame.index)
    values.iloc[:40] = np.nan
    flags = pd.Series(False, index=frame.index)
    flags.iloc[[0, 90, -1]] = True
    tape = indicators.Tape(values, values * 0, {"above70": flags})

    def run():
        return attention.scan(meta, "D", frame, {"rsi": tape}, NOW.isoformat())
    item = run()
    assert item["stale"] and item["age"] == 1 and item["signal"] == "RARE EVENT"
    assert item["pctl"] == 50 and item["x"]["n"] == 259 and item["x"]["hits"] == 1
    flags.iloc[-1] = False
    assert run() is None  # Last session's event cannot be a fresh cross today.
    flags.iloc[-1] = True
    flags.iloc[90] = False
    assert run()["signal"] == "NEW"
    flags.iloc[80:90] = True
    assert run() is None  # More than 2% of eligible prior bars.
    values.iloc[:90] = np.nan
    assert run() is None


def test_causal_breadth_with_tied_readings():
    rng = np.random.default_rng(SEED)
    series = pd.Series(rng.integers(0, 7, 520), dtype=float)
    series.iloc[100:111] = np.nan
    values = {"rsi": series, "macd": series*-1}
    counts = attention._breadth(values, 260, 52)
    for i in range(52, len(series)):
        rank, _ = attention.rank(series.iloc[:i+1], 260, 52)
        if rank is None:
            assert np.isnan(counts.iat[i])
        else:
            assert counts.iat[i] == 2 * (rank <= 2 or rank >= 98)


def test_confluence_scores_the_count_only_across_distinct_study_families():
    frame = history(700)
    meta = dict(id="EURUSD", daily=str(frame.index[-1].date()), status="fresh", sessions_behind=0)
    rng = np.random.default_rng(SEED)
    tapes = {}
    for sid in ("rsi", "stochastic", "macd"):
        v = pd.Series(rng.uniform(1., 98., len(frame)), index=frame.index)
        v.iat[-1] = 99.
        tapes[sid] = indicators.Tape(v, v * 0, {})
    assert attention.scan(meta, "D", frame, tapes, NOW)["signal"] == "EXTREME HIGH"
    tapes["adx"] = tapes.pop("macd")
    row = attention.scan(meta, "D", frame, tapes, NOW)
    assert row["signal"] == "CONFLUENCE" and row["x"]["families"] == 2
    assert row["x"]["n"] == len(frame)-253 and row["x"]["tails"] == 3
    # The count ranks high on either side. Label and reason name the side, and ADX has none.
    assert (row["x"]["n_low"], row["x"]["n_high"]) == (0, 2) and row["x"]["direction"] == 1
    assert row["label"] == "EURUSD · Daily Extreme count, high side"
    assert row["reason"].startswith("count p") and "3/3 studies in the outer 2%, 2 high, across 2" in row["reason"]
    for sid in ("rsi", "stochastic"):
        v = tapes[sid].reading.copy()
        v.iat[-1] = 0.
        tapes[sid] = indicators.Tape(v, v * 0, {})
    row = attention.scan(meta, "D", frame, tapes, NOW)
    assert row["pctl"] > 98 and (row["x"]["n_low"], row["x"]["n_high"]) == (2, 0)
    assert row["label"] == "EURUSD · Daily Extreme count, low side"


@pytest.mark.parametrize("low,high,tails,side,split", [
    (10, 0, 10, "low side", "all low"), (0, 5, 6, "high side", "5 high"),
    (6, 2, 8, "mostly low", "6 low and 2 high"), (1, 3, 5, "mostly high", "1 low and 3 high"),
    (3, 2, 5, "both sides", "3 low and 2 high")])
def test_sides_are_counted_not_forced(low, high, tails, side, split):
    assert attention._sides(dict(n_low=low, n_high=high, tails=tails)) == (side, f", {split},")


def test_h4_same_wall_hour_across_dst_and_verified_bar_only():
    days = pd.bdate_range(end=NOW.tz_localize(None).normalize(), periods=220)
    ends = days.union(days + pd.Timedelta(hours=4)) + pd.Timedelta(hours=1)
    ix = ends.tz_localize(NY).tz_convert("UTC")
    frame = pd.DataFrame(index=ix)
    values = pd.Series(np.where(ix.tz_convert(NY).hour == 1, 50., 92. + np.arange(len(ix)) % 7), index=ix)
    values.iat[-1] = 70.
    tape = indicators.Tape(values, values * 0, {})
    meta = dict(id="EURUSD", last_bar_end_utc=ix[-1].isoformat(), current=True, calendar_year={})

    def run():
        return attention.scan(meta, "H4", frame, {"rsi": tape}, ix[-1].isoformat())
    row = run()
    assert row["pctl"] == 0 and row["x"]["n"] == len(days)-1
    assert row["x"]["bar_end_utc"] == meta["last_bar_end_utc"] and not row["stale"]
    due = ix[-1] + pd.Timedelta(hours=4)
    assert row["x"]["stale_after"] == due.isoformat()
    assert attention.scan(meta, "H4", frame, {"rsi": tape}, due)["stale"]
    thin = dict(meta, last_trade_utc=(ix[-1] - pd.Timedelta(hours=1)).isoformat())
    assert attention._h4_expiry("EURUSD", ix[-1], thin) == ix[-1] + pd.Timedelta(hours=2, seconds=1)
    assert row["chg_1w_sd"] is not None
    gap = values.drop(ix[-11])  # No same-hour bar a week ago.
    missing = attention.scan(meta, "H4", frame.loc[gap.index],
                             {"rsi": indicators.Tape(gap, gap * 0, {})}, ix[-1].isoformat())
    assert missing["chg_1w_sd"] is None and missing["x"]["n"] == len(days)-2
    assert attention.scan(meta, "H4", frame, {"rsi": tape}, ix[-2].isoformat()) is None
    meta["current"] = False
    assert run()["stale"]
    meta["calendar_year"]["blocked"] = True
    assert run() is None
    meta.update(current=True, id="XAUUSD", calendar_year={})
    assert run() is None


def test_h4_grid_expiry_skips_weekend_and_handles_ny_clock_change():
    friday = pd.Timestamp("2026-03-06 17:00", tz=NY)
    for asset, next_slot in (("EURUSD", "2026-03-08 21:00"), ("SPX", "2026-03-09 13:00")):
        assert attention._h4_expiry(asset, friday) == pd.Timestamp(next_slot, tz=NY)
    holiday = pd.Timestamp("2026-12-24 17:00", tz=NY)
    assert attention._h4_expiry("EURUSD", holiday) == pd.Timestamp("2026-12-27 21:00", tz=NY)
    bell = NOW.tz_convert(NY).replace(hour=16)
    etf = dict(current=True, last_trade_utc=bell.isoformat())
    assert attention._h4_expiry("CPER", bell + pd.Timedelta(hours=1), etf) == bell + pd.Timedelta(hours=20, seconds=1)


def test_h4_fault_is_optional_and_does_not_change_study_output(monkeypatch, tmp_path):
    frame = history(500)
    frame.index = pd.date_range(end=NOW-pd.Timedelta(hours=1), periods=len(frame), freq="h")
    monkeypatch.setattr(h4, "hourly", lambda sym: (frame, NOW, sym))
    asset = {"id": "EURUSD", "group": "FX G10"}
    old = h4.build(now=NOW, assets=[asset])

    def fail(*args):
        raise RuntimeError()
    monkeypatch.setattr(attention, "scan", fail)
    tracker = attention.Scanner()
    assert h4.build(now=NOW, assets=[asset], scanner=tracker) == old
    tracker.publish(tmp_path, old)
    assert tracker.failed and old["n_rows"] == 1 and not (tmp_path / "attention.json").exists()


def test_weekly_stamp_is_observed_session_at_an_exchange_holiday():
    stamp = NOW + pd.Timedelta(days=7, hours=13)
    day, week = data.clock("SPX", stamp)
    assert day.date() == stamp.date() < week.date()
    dates = pd.date_range(end=week, periods=120, freq="W-FRI")
    values = pd.Series(np.linspace(40, 60, len(dates)), index=dates)
    meta = dict(id="SPX", daily=str(day.date()), weekly=str(week.date()), weeklySession=str(day.date()),
                weeklyStatus="fresh", sessions_behind=0)
    item = attention.scan(meta, "W", pd.DataFrame(index=dates), {
        "rsi": indicators.Tape(values, values*0, {})}, stamp.isoformat())
    assert item["obs_date"] == str(day.date()) and not item["stale"] and item["age"] == 0
    assert item["x"]["n"] == len(values)-1 and item["pctl"] == 100


def test_close_only_ma_cross_uses_observed_state_and_skips_retained_proofs():
    frame = history(360)
    values = pd.Series(np.nan, index=frame.index)
    state = pd.Series(-1., index=frame.index)
    state.iat[-1] = 1
    tapes = {"sma50200": indicators.Tape(values, state, {"golden": state.gt(0)})}
    meta = dict(id="US10Y", daily=str(frame.index[-1].date()), status="fresh", sessions_behind=0)
    row = attention.scan(meta, "D", frame, tapes, NOW.isoformat())
    assert row["signal"] == "NEW" and row["x"]["state_only"] and row["x"]["instrument"] == "UST10Y"
    assert "Golden cross" in row["reason"] and row["x"]["eligible"] == 0
    assert attention.scan(dict(meta, retained=True), "D", frame, tapes, NOW.isoformat()) is None
