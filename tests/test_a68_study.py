"""Synthetic aggregates only. No access to a market or a fund endpoint."""
import numpy as np
import pandas as pd
import pytest

from flows import study


def test_calendar_preserves_missing_periods():
    fri = pd.date_range("2020-01-03", periods=3, freq="W-FRI")
    frame = pd.DataFrame({"x": [1, 2]}, index=fri[[0, 2]])
    x = study._calendar(frame)
    assert x.index.equals(fri) and x["x"].isna().iloc[1]
    assert pd.isna(x.x.diff().iat[-1])
    with pytest.raises(ValueError):
        study._calendar(pd.concat([frame, frame]))
    with pytest.raises(ValueError):
        study._calendar(frame.shift(1, freq="D"))


def test_strict_threshold_and_two_sided_binomial():
    f = pd.Series([.9] + [0.] * 5 + [3.1, 3.2, np.nan])
    y = pd.Series([1.] + [-1.] * 5 + [-1., 1., 1.])
    weak = study._sign_test(f, y, .9, -1)
    assert weak["n"] == weak["hits"] == 5
    assert weak["p"] == 2 / 32
    assert study._sign_test(f, y, 3.1, 1)["n"] == 1
    assert study._sign_test(f, y, 4., 1)["p"] is None


def test_bh_order_and_missing():
    np.testing.assert_allclose(study._bh([.032, .01, np.nan, .03]),
                               [.032, .03, np.nan, .032], equal_nan=True)


def test_rolling_fit_independent_ols_and_lookahead():
    rng = np.random.default_rng(20261215)
    n, h = 130, 4
    x = rng.normal(size=(n, 3))
    s = rng.normal(size=(n, 12))
    y = rng.normal(size=n)
    s[4, 0] = np.nan
    y[35] = np.nan
    x[60, 0] = np.nan
    oos = np.arange(n) >= 63
    t, raw, pred, slopes = study._walk(x.T, y, s, h, 52, oos)
    assert t[0] == 63
    for j in (0, 3, -1):
        train = np.arange(n) <= t[j] - h
        train[[4, 35, 60]] = False
        c = np.column_stack([np.ones(n), x])
        b = np.linalg.lstsq(c[train], y[train], rcond=None)[0]
        assert raw[j] == pytest.approx(c[t[j]] @ b)
        for i in range(s.shape[1]):
            design = np.column_stack([c, s[:, i]])
            b = np.linalg.lstsq(design[train], y[train], rcond=None)[0]
            assert slopes[j, i] == pytest.approx(b[-1])
            assert pred[j, i] == pytest.approx(design[t[j]] @ b)
    y[t[0] - h + 1:] += 1000
    _, _, changed, _ = study._walk(x.T, y, s, h, 52, oos)
    np.testing.assert_allclose(changed[0], pred[0])
    assert not np.allclose(changed[-1], pred[-1])


def test_window_uses_all_slopes_and_rejects_incomplete_windows():
    f = pd.Series(np.arange(53.))
    y = f - 3
    y.iloc[26] = np.nan
    y.iloc[27:] = 30 - f.iloc[27:]
    stats = study._rolling(f, y)
    assert stats["complete_windows"] == stats["n"] == 2
    assert stats["nonpositive"] == 1
    assert stats["raw_median"] == pytest.approx(16.5)
    assert stats["pos_mean"] == pytest.approx(3.)
    assert stats["trimmed_mean"] == pytest.approx(3.)


def test_training_threshold_ignores_holdout_values():
    idx = pd.date_range("2024-04-05", periods=21, freq="W-FRI")
    f = pd.Series(np.arange(len(idx), dtype=float), index=idx)
    y = f * .01
    records = {}

    def add(section, sample, cell, **kw):
        records[sample, cell] = kw

    study._replicate(add, f, y, y)
    first = records["Nomura", "low_holdout"]
    assert first["train_n"] == 10 and first["test_n"] == 11
    assert first["cut"] == pytest.approx(9 * 50 / 139)
    f.iloc[10:] -= 1000
    study._replicate(add, f, y, y)
    second = records["Nomura", "low_holdout"]
    assert second["cut"] == first["cut"]
    assert first["n"] == 0 and second["n"] == 11


def test_placebos_are_whole_shifts_no_wrap_and_matched():
    f = pd.Series(np.arange(100.))
    f.iloc[64] = np.nan
    s = study._nulls(f, np.random.default_rng(20261215))
    assert np.isnan(s[:52]).all()
    assert np.isnan(s[64]).all()
    assert np.isnan(s[90:]).all()
    keep = np.isfinite(s[:, 0])
    shuffles = s[keep, 1:1 + study.REPS]
    assert (np.sort(shuffles, axis=0) == s[keep, :1]).all()
    lags = s[keep, :1] - s[keep, 1 + study.REPS:]
    assert lags.min() >= 26 and lags.max() <= 52
    assert np.all(lags == lags[0])


def test_leads_are_one_week_not_cumulative_and_empty_cells_remain_empty():
    rng = np.random.default_rng(20261215)
    idx = pd.date_range(end="2026-12-11", periods=210, freq="W-FRI")
    n = len(idx)
    f = rng.normal(size=n)
    r = np.r_[0., f[:-1]] + rng.normal(scale=.1, size=n)
    w = pd.DataFrame({"flow": f, "SPX": np.exp(rng.normal(0, .01, n)),
                      "VIX": np.exp(rng.normal(0, .02, n)), "spread": rng.normal(size=n),
                      "DXY": np.cumprod(1. + r * .001)}, index=idx)
    table = study.run(w)
    lead = table[(table.section == "lead") & (table["sample"] == "matched")
                 & (table.basket == "unhedged")].set_index("cell")
    assert lead.loc["t+1", "first_target"] == "2025-01-03"
    assert lead.loc["t+1", "last_target"] == "2026-12-11"
    assert lead.loc["t+1", "delta_r2"] > .95
    assert abs(lead.loc["t+4", "delta_r2"]) < .2
    assert lead.loc["t+1", "shuffle_p"] == lead.loc["t+1", "lag_p"] == .001
    assert (table.loc[table.basket == "combined", "n"] == 0).all()
    assert set(table.verdict) == {"DESCRIPTIVE ONLY"}
    assert (study.run(pd.DataFrame()).n == 0).all()


def test_nowcast_freezes_information_set_and_compares_latest_released_value():
    idx = pd.date_range(end="2025-01-31", periods=15, freq="ME")
    m = pd.DataFrame({"x": np.arange(15.), "TIC": np.arange(15.) * 2.,
                      "released": idx + pd.Timedelta(days=50)}, index=idx)
    # Dec is unknown at the Jan cutoff. Nov is unknown at the day 15 cutoff.
    m.iloc[-2, 1] = 1000
    eom = study._nowcast(m, 0)
    assert eom["n"] == 1 and eom["mae"] < 1.e-10 and eom["mae_naive"] == 4.
    assert study._nowcast(m, 15)["mae_naive"] == 6.
    m.iloc[0, 2] = pd.NaT
    assert study._nowcast(m, 15)["n"] == 0
