"""C05 divergence. Deterministic synthetic paths only, no live provider calls."""
from __future__ import annotations

import json

import numpy as np
import pandas as pd
import pytest

from drivers_live import build
from scripts.trendlabels import divergence as board


SEED = 20261215


def panel(periods=360):
    d = pd.bdate_range(end=pd.to_datetime(str(SEED)), periods=periods)
    rng = np.random.default_rng(SEED)
    out = {}
    for key in ("GBPUSD", "EURUSD", "USDJPY", "AUDJPY", "USDCAD", "USDCNY", "DXY", "SPX", "SOX", "NDX",
                "BRENT", "VIX", "UST2Y", "UST10Y", "EU2Y", "NKY", "US_JP_2Y"):
        x = rng.normal(size=len(d))
        v = x.cumsum() if key.endswith(("2Y", "10Y")) else (1 + x / 100).cumprod()
        out[key] = pd.DataFrame({"high": v * 1.002, "low": v * .998, "close": v}, index=d)
    return out


def clock(f):
    return (f["GBPUSD"].index[-1] + pd.Timedelta(hours=23)).tz_localize("UTC").isoformat()


def asset(f, key="GBPUSD", group="g10_fx", **kwargs):
    return board.build_divergence(f, {key: group}, clock(f), **kwargs)[key]


def published(f):
    idx = f["GBPUSD"].index
    day = idx[-1].date().isoformat()
    keys = ["US2Y", "SPX", "BRENT"]
    model = dict(to=day, fit_first=idx[-61].date().isoformat(), drivers=keys,
                 parts=[dict(key=k, unit="bp" if k == "US2Y" else "%", beta=9) for k in keys],
                 prior_fits={idx[-1-h].date().isoformat(): [1 / h, -2, 3] for h in (1, 5)})
    return dict(schema=1, built_at=clock(f), windows=dict(long=build.LONG),
                targets=[dict(key="GBPUSD", model=model, unit="%", last_date=day)],
                input_dates={k: day for k in ["GBPUSD", *keys]})


def test_both_horizons_driver_units_sign_link_and_atr():
    f = panel()
    row = asset(f, drivers=published(f))
    assert row["as_of"] == clock(f) and row["sessions_behind"] == 0 and row["status"] == "ok"
    p = f["GBPUSD"]["close"]
    assert row["last_bar_date"] == p.index[-1].date().isoformat()
    hi = f["GBPUSD"]["high"][-20:].to_numpy()
    lo = f["GBPUSD"]["low"][-20:].to_numpy()
    prev = p[-21:-1].to_numpy()
    atr = np.maximum.reduce([hi-lo, abs(hi-prev), abs(lo-prev)]).mean()
    for h in (1, 5):
        result = row[f"{h}d"]
        assert result["beta_source"] == "drivers-data"
        assert result["fit_to"] == p.index[-1-h].date().isoformat()
        assert set(result["driver_dates"].values()) == {row["last_bar_date"]}
        assert result["drivers"] == ["US2Y", "SPX", "BRENT"]
        contributions = {}
        for key, weight in (("UST2Y", 1/h), ("SPX", -2), ("BRENT", 3)):
            q = f[key]["close"]
            contribution = 0
            for j in range(-h, 0):
                dx = (q.iloc[j] - q.iloc[j-1]) if key == "UST2Y" else (q.iloc[j] / q.iloc[j-1] - 1)*100
                contribution += p.iloc[j-1] / p.iloc[-h-1] * dx * weight
            contributions["US2Y" if key == "UST2Y" else key] = contribution
        assert result["contributions_pct"] == pytest.approx(contributions, abs=5.1e-6)
        implied = sum(contributions.values())
        actual = 100 * (p.iloc[-1] / p.iloc[-h-1] - 1)
        diff = actual - implied
        assert result["actual_pct"] == pytest.approx(actual, abs=5.1e-6)
        assert result["implied_pct"] == pytest.approx(implied, abs=5.1e-6)
        assert result["residual_pct"] == pytest.approx(diff, abs=5.1e-6)
        assert result["residual_atr"] == pytest.approx(diff * p.iloc[-h-1] / 100 / atr, abs=5.1e-5)
        assert result["flag"] == (abs(result["z"]) > 2)
    assert row["flag"] == (row["1d"]["flag"] or row["5d"]["flag"])
    assert not {"level", "atr20", "price", "close", "open", "low", "high", "betas"}.intersection(
        v for cl in json.loads(json.dumps(row, allow_nan=False)).values() if isinstance(cl, dict) for v in cl
    )


def test_rolling_z_and_pre_window_fit_against_independent_regression():
    f = panel(640)
    p = f["GBPUSD"]["close"].to_numpy()
    x = np.column_stack([f["UST2Y"]["close"].diff(), f["SPX"]["close"].pct_change()*100,
                         f["BRENT"]["close"].pct_change()*100])
    y = np.r_[np.nan, np.diff(p) / p[:-1] * 100]
    row = asset(f)
    for h in (1, 5):
        residuals = []
        for i in range(len(p) - h - 504, len(p)):
            train = slice(i-h-59, i-h+1)
            xx, yy = x[train], y[train]
            xx = xx - xx.mean(axis=0)
            b = np.linalg.solve(xx.T @ xx, xx.T @ (yy - yy.mean()))
            step = x[i-h+1:i+1] @ b
            implied = p[i-h:i] @ step / p[i-h]
            residuals.append((p[i]/p[i-h]-1)*100 - implied)
        hist = residuals[:-h]
        r = row[f"{h}d"]
        assert r["n"] == len(hist) == 504
        assert r["mean_pct"] == pytest.approx(np.mean(hist), abs=5.1e-6)
        assert r["sigma_pct"] == pytest.approx(np.std(hist, ddof=1), abs=5.1e-6)
        assert r["residual_pct"] == pytest.approx(residuals[-1], abs=5.1e-6)
        assert r["z"] == pytest.approx((residuals[-1]-np.mean(hist))/np.std(hist, ddof=1), abs=5.1e-5)


def test_no_in_sample_contamination_and_no_lookahead():
    f = panel()
    old = asset(f)
    now = clock(f)
    f["GBPUSD"].iloc[-1] *= 2
    r = asset(f)
    assert r["flag"] and r["1d"]["z"] > 2 and r["5d"]["residual_atr"] > 0
    for h in ("1d", "5d"):
        for k in ("implied_pct", "mean_pct", "sigma_pct", "n", "fit_to"):
            assert old[h][k] == r[h][k]
    for q in f.values():
        q.loc[q.index[-1] + pd.offsets.BDay(1)] = q.iloc[-1] * 3
    assert board.build_divergence(f, {"GBPUSD": "g10_fx"}, now)["GBPUSD"] == r
    for q in f.values():
        q.drop(index=q.index[-1], inplace=True)
    f["GBPUSD"].iloc[-1] /= 4
    assert asset(f)["1d"]["z"] < -2 and asset(f)["1d"]["residual_atr"] < 0


def test_early_asia_close_never_sees_later_ny_data():
    f = panel()
    r = asset(f, "NKY", "equities")
    assert r["status"] == "ok"
    for key in ("SPX", "USDJPY", "SOX"):
        assert r["1d"]["driver_dates"][key] < r["last_bar_date"]
        f[key].iloc[-1] *= 100
    assert asset(f, "NKY", "equities") == r


def test_expanded_cross_late_ny_marks_and_volatility_rows():
    f = panel()
    rows = board.build_divergence(f, {"AUDJPY": "asia_fx", "NDX": "equities", "VIX": "volatility",
                                      "UST2Y": "rates", "BRENT": "commodities"}, clock(f))
    assert set(rows) == {"AUDJPY", "NDX", "VIX"}
    assert all(v["1d"]["beta_source"] == "drivers_live refit" for v in rows.values())
    dates = rows["NDX"]["1d"]["driver_dates"]
    assert dates["SPX"] == dates["UST10Y"] == rows["NDX"]["last_bar_date"]
    assert dates["DXY"] < dates["SPX"] and dates["BRENT"] < dates["SPX"]
    assert asset(f, "EURUSD")["1d"]["drivers"][0] == "DIFF_EUR"
    assert asset(f, "USDJPY")["1d"]["drivers"][0] == "DIFF_JPY"
    f["US_JP_2Y"] = f["US_JP_2Y"].iloc[:-1]
    assert asset(f, "USDJPY")["1d"]["drivers"][0] == "US2Y"


def test_missing_data_old_target_and_orphaned_model_dont_flag():
    f = panel()
    assert asset(f, behind={"GBPUSD": 1})["status"] == "stale"
    assert asset(f, behind={"GBPUSD": 1})["flag"] is None
    f["SPX"] = f["SPX"].iloc[:-1]
    assert asset(f)["status"] == "driver_gap" and asset(f)["flag"] is None
    f = panel()
    f["SPX"] = f["SPX"].drop(f["SPX"].index[-4])
    assert asset(f)["1d"] and asset(f)["5d"] is None
    assert asset(f)["status"] == "partial"
    f["SPX"] = f["BRENT"].copy()
    assert asset(f)["flag"] is None
    f["GBPUSD"] = f["GBPUSD"].iloc[::-1]
    assert asset(f)["status"] == "missing"
    f = panel(100)
    assert asset(f)["1d"]["n"] < board.MIN_RESIDUALS
    assert asset(f)["1d"]["z"] is None and asset(f)["flag"] is None


def test_bad_or_contaminated_drivers_snapshot_falls_back():
    f = panel()
    baseline = asset(f)
    for change in ("late_snapshot", "wrong_order", "wrong_unit", "no_prior", "non_numeric", "stale_input"):
        d = published(f)
        model = d["targets"][0]["model"]
        if change == "late_snapshot":
            d["built_at"] = (pd.Timestamp(clock(f)) + pd.Timedelta(days=1)).isoformat()
        elif change == "wrong_order":
            model["drivers"].reverse()
        elif change == "wrong_unit":
            model["parts"][0]["unit"] = "%"
        elif change == "no_prior":
            del model["prior_fits"]
        elif change == "non_numeric":
            for vector in model["prior_fits"].values():
                vector[0] = True
        elif change == "stale_input":
            d["input_dates"]["SPX"] = f["SPX"].index[0].date().isoformat()
        assert asset(f, drivers=d) == baseline, change


def test_sox_adapter_discards_future_and_source_failure(monkeypatch):
    f = panel()
    now = pd.Timestamp(clock(f))
    meta = dict(symbol="^SOX", exchangeTimezoneName="America/New_York")
    data = {"meta": meta, "timestamp": [int((now+pd.Timedelta(days=n)).timestamp()) for n in (0, 1)],
            "indicators": {"quote": [{"close": [1, 2]}]}}
    monkeypatch.setattr(build, "get", lambda *args, **kwargs: json.dumps({"chart": {"result": [data]}}))
    assert board.extra_driver_frames(now, f) == {}
    del f["SOX"]
    s = board.extra_driver_frames(now, f)["SOX"]
    assert s.index.date.tolist() == [now.date()]
    meta["symbol"] = "^SPX"
    assert board.extra_driver_frames(now, f) == {}

    def unavailable(*args, **kwargs):
        raise TimeoutError()

    monkeypatch.setattr(build, "get", unavailable)
    assert board.extra_driver_frames(now, f) == {}


def test_missing_target_session_and_invalid_range_are_not_flat_days():
    f = panel()
    f["GBPUSD"] = f["GBPUSD"].drop(f["GBPUSD"].index[-2])
    r = asset(f)
    assert r["1d"] is None and r["5d"] is None and r["flag"] is None
    f["GBPUSD"].iloc[-1, 0] = 0
    assert asset(f)["status"] == "insufficient_bars"


def test_latest_published_coefficients_must_predate_move_and_use_hourly_fx():
    f = panel()
    d = published(f)
    m = d["targets"][0]["model"]
    idx = f["GBPUSD"].index
    m["to"] = idx[-2].date().isoformat()
    m["fit_first"] = idx[-62].date().isoformat()
    assert asset(f, drivers=d)["1d"]["beta_source"] == "drivers-data"
    m["fit_first"] = idx[0].date().isoformat()
    assert asset(f, drivers=d)["1d"]["beta_source"] == "drivers_live refit"
    del m["fit_first"]
    # Legacy fits that do not match the hourly reconstruction are ineligible.
    assert asset(f, drivers=d)["1d"]["beta_source"] == "drivers_live refit"


def test_zero_variance_and_partial_cutoffs_are_never_flags():
    f = panel()
    f["GBPUSD"] = f["SPX"].copy()
    r = asset(f)
    assert r["1d"]["z"] is None and r["5d"]["z"] is None and r["flag"] is None
    t = pd.Timestamp(clock(f)) - pd.Timedelta(hours=4)
    r = board.build_divergence(f, {"GBPUSD": "g10_fx"}, t)["GBPUSD"]
    assert r["last_bar_date"] == f["GBPUSD"].index[-2].date().isoformat()
    assert json.dumps(r, allow_nan=False)
    with pytest.raises(ValueError):
        board.build_divergence(f, {"GBPUSD": "g10_fx"}, t.tz_localize(None))


def test_inconsistent_clock_cannot_clear_a_gap_after_clipping():
    f = panel()
    now = clock(f)
    # Retain a future observation but remove the last completed close.
    target = f["GBPUSD"]
    target.loc[target.index[-1] + pd.offsets.BDay()] = target.iloc[-1]
    f["GBPUSD"] = target.drop(target.index[-2])
    result = board.build_divergence(f, {"GBPUSD": "g10_fx"}, now, behind={"GBPUSD": 0})["GBPUSD"]
    assert result["sessions_behind"] == 1 and result["status"] == "stale"
    assert result["flag"] is result["1d"] is result["5d"] is None


def test_missing_intraday_bound_switches_entire_session_to_close_only():
    f = panel()
    q = f["GBPUSD"]
    q.iloc[-1, 1] = np.nan
    q.iloc[-1, 0] *= 2
    partial = asset(f)
    q.iloc[-1, 0] = np.nan
    assert partial == asset(f) and partial["status"] == "ok"
    close_only = asset({**f, "GBPUSD": q[["close"]]})
    assert close_only["status"] == "ok"


def test_fx_prior_fits_require_their_full_history_proof():
    f = panel()
    d = published(f)
    m = d["targets"][0]["model"]
    expected = asset(f)
    del m["fit_first"]
    assert asset(f, drivers=d) == expected
    m["fit_first"] = f["GBPUSD"].index[-6].date().isoformat()
    assert asset(f, drivers=d) == expected


def test_local_fx_holiday_does_not_count_as_a_missing_session():
    from scripts.freshness import is_session

    f = panel()
    t = next(d for d in reversed(f["GBPUSD"].index)
             if is_session("FX", d.date()) and not is_session("INR", d.date()))
    f["USDINR"] = f["GBPUSD"].loc[:t].iloc[:-1]
    now = (t + pd.Timedelta(hours=23)).tz_localize("UTC").isoformat()
    result = board.build_divergence(f, {"USDINR": "asia_fx"}, now)["USDINR"]
    assert result["sessions_behind"] == 0 and result["status"] == "ok"


def test_summary_wires_only_eligible_driver_windows():
    from scripts.trendlabels import desk, ta_summary as ta, ta_metrics as m, trendlabels as tl

    f = panel()
    key = "GBPUSD"
    spec = next(s for s in tl.ASSETS if s["id"] == key)
    stamp = pd.Timestamp(clock(f))
    row = tl.make_row(spec, m.tl_bars(f[key]), "synthetic", None, stamp)
    labels = dict(rows=[row], generated_utc=stamp.isoformat(), run_date=stamp.date().isoformat())
    p = ta.Panel(labels, {key: f[key]}, {key: "g10_fx"}, {key: "tl1"}, {"drivers": published(f)})
    desk.add_drivers(p, {k: v for k, v in f.items() if k != key})
    summary = ta.build(p)
    ta.guard(summary)
    assert len(summary["rows"]) == 1
    assert summary["rows"][0]["divergence"] == asset(f, drivers=published(f))
    row["note"] = "thin FX, final print preceded the roll"
    gap = ta.build(p)["rows"][0]["divergence"]
    assert gap["status"] == "thin_close"
    assert gap["flag"] is gap["1d"] is gap["5d"] is None
