"""Synthetic Friday histories and first-print release checks. No source access."""
import numpy as np
import pandas as pd
import pytest

from flows import followup as f, study


def weekly():
    idx = pd.date_range("2018-12-28", "2026-12-11", freq="W-FRI")
    rng = np.random.default_rng(20261215)
    draws = rng.normal(size=(11, len(idx)))
    jp, eu = draws[:2]
    # Japan flow is a strong three-week signal in this synthetic example.
    yen = np.cumprod(1. + np.r_[np.zeros(3), jp[:-3]] * .001 + draws[2] * .00008)
    return pd.DataFrame(dict(Japan=jp, Europe=eu, flow=jp+eu, jp_hedged=draws[3],
                             hedged=draws[3]+draws[4], USDJPY=yen, EURUSD=np.exp(draws[5]),
                             DXY=np.exp(draws[6] * .005), VIX=np.exp(draws[7] * .1),
                             SPX=np.exp(draws[8] * .01), spread=draws[9], spread_jp=draws[10]),
                        index=idx)


@pytest.fixture(scope="module")
def report():
    return f.run(weekly())


def test_f1_holdout_horizons_and_scoped_hedge(report):
    jp = report[(report.scope == "japan_2019") & (report.section == "lead") &
                (report.target == "USDJPY") & (report.controls == "us_jp") &
                (report["sample"] == "matched")]
    rows = jp[jp.basket == "unhedged"].set_index("cell")
    assert set(rows.index) == {"t+1", "t+2", "t+3", "t+4"}
    assert rows.at["t+3", "delta_r2"] > .97
    assert rows.at["t+3", "lag_p"] == rows.at["t+3", "shuffle_p"] == .001
    assert rows.at["t+3", "first_target"] == "2025-01-03"
    assert rows.at["t+3", "last_target"] == "2026-12-11"
    assert rows.drop("t+3").delta_r2.max() < .2
    combined = jp[jp.basket == "combined"].set_index("cell")
    assert .2 < combined.at["t+3", "delta_r2"] < .8
    assert set(report.verdict) == {"DESCRIPTIVE ONLY"}


def test_f1_preserves_original_wide_grid_except_pooled_q(report):
    wide = report[report.scope == "widest"].reset_index(drop=True)
    old = study.run(weekly())
    assert len(old) == len(wide) == 77
    for key in old.columns.difference(["q", "shuffle_q", "lag_q", "predictive_tests", "cells"]):
        pd.testing.assert_series_equal(wide[key], old[key], check_dtype=False)
    assert len(report) == 175
    assert set(report.predictive_tests) == {112}
    x = report[report.section == "lead"]
    p = x[["p", "shuffle_p", "lag_p"]].to_numpy().ravel()
    q = x[["q", "shuffle_q", "lag_q"]].to_numpy().ravel()
    np.testing.assert_allclose(q, study._bh(p), equal_nan=True)


def test_f1_japan_boundary_and_independent_least_squares(report):
    orig = weekly()
    jp = orig.loc["2019":]
    # The 2018 close supplies a return, but its flow cannot train the Japan fit.
    pairs = report[(report.section == "currency") & (report.scope == "japan_2019")]
    assert pairs[pairs.cell == "USDJPY_t+0"].n.item() == len(jp)
    predictors = pd.concat([orig.SPX.pct_change() * 100, orig.VIX.diff(), orig.spread_jp.diff(),
                            orig.Japan + orig.jp_hedged], axis=1).reindex(jp.index)
    x = np.column_stack([np.ones(len(jp)), predictors])
    y = (orig.USDJPY.pct_change() * 100).reindex(jp.index).shift(-3).to_numpy()
    errors = []
    for i in range(28, len(jp)-3):
        if jp.index[i+3] >= pd.Timestamp("2025-01-01"):
            stop = i - 3 + 1
            coef = np.linalg.lstsq(x[:stop], y[:stop], rcond=None)[0]
            errors.append(x[i] @ coef - y[i])
    row = report[(report.scope == "japan_2019") & (report.section == "lead") &
                 (report.target == "USDJPY") & (report.controls == "us_jp") &
                 (report["sample"] == "all_eligible") & (report.cell == "t+3") &
                 (report.basket == "combined")].iloc[0]
    assert row.n == len(errors)
    assert row.rmse == pytest.approx(np.sqrt(np.mean(np.square(errors))), abs=1.e-12)


def test_f1_missing_controls_and_index_do_not_create_fake_results(monkeypatch):
    monkeypatch.setattr(study, "REPS", 7)
    a = weekly().drop(columns=["spread_jp", "DXY", "jp_hedged"])
    x = f.run(a)
    a = x[x.section == "lead"]
    assert a[(a.target == "DXY") | (a.controls == "us_jp") | (a.basket == "combined")].n.eq(0).all()
    assert a[(a.target == "USDJPY") & (a.controls == "desk") & (a.basket == "unhedged")].n.gt(0).all()
    assert x.predictive_tests.eq(16).all()
    assert f.run(pd.DataFrame()).n.eq(0).all()


def test_f1_tic_uses_distinct_japan_flow_and_dated_labels():
    idx = pd.date_range("2018-12-31", "2026-11-30", freq="ME")
    n = len(idx)
    m = pd.DataFrame(dict(flow=np.arange(n), flow_actual=np.arange(n), flow15=np.arange(n),
                          TIC=np.arange(n), released=idx+pd.Timedelta(days=45)), index=idx)
    m.loc["2026-10-31", "released"] = pd.Timestamp("2026-12-16")
    m.loc["2024-11-30", "released"] = pd.NaT
    j = m.copy()
    j["flow_actual"] *= -1
    r = f.run(pd.DataFrame(), m, j)
    t = r[(r.section == "official") & (r.cell == "TIC")].set_index("scope")
    assert t.at["widest", "corr"] == pytest.approx(1.)
    assert t.at["japan_2019", "corr"] == pytest.approx(-1.)
    assert t.at["widest", "n"] == n-3
    assert t.at["japan_2019", "n"] == n-4
    assert r.loc[r.section == "nowcast", "n"].eq(21).all()
    m.iloc[0, -1] = m.index[0]
    with pytest.raises(ValueError):
        f.run(pd.DataFrame(), m, j)


def test_f1_no_implicit_repair_of_bad_dates_or_prices():
    x = weekly().tail(10).copy()
    x.iloc[0, x.columns.get_loc("DXY")] = -1
    with pytest.raises(ValueError):
        f.run(x)
    with pytest.raises(ValueError):
        f.run(weekly().shift(1, freq="D"))
