"""Synthetic sensitivity and publication checks for G6-18."""
import json

import numpy as np
import pandas as pd
import pytest

from drivers_live import laggard as lag


def panel(n=8):
    rng = np.random.default_rng(20261217)
    dates = pd.bdate_range(end=str(20261217), periods=600)
    return pd.DataFrame(rng.normal(size=(len(dates), n)).cumsum(axis=0), index=dates,
                        columns=[f"M{i}" for i in range(n)])


def run(df, **args):
    return lag.analyse(df, "bp", dict.fromkeys(df, "g10"), **args)


def test_refits_match_direct_omission_and_no_new_primary_classifications():
    raw = panel()
    legacy = run(raw)
    res = run(raw, raw=raw, observed=raw)
    changes = 0
    for key, item in res.items():
        for h, v in item["h"].items():
            assert all(v[k] == x for k, x in legacy[key]["h"][h].items())
            assert v["current"] == v["eligible"] == len(raw.columns)-1
            assert v["observed"]["z"] == pytest.approx(v["z"], abs=.00501)
            assert not v["observed"]["changed"]
            if v["without"]["changed"]:
                changes += 1
                direct = run(raw.drop(columns=v["largest"]))[key]["h"][h]
                assert v["without"]["z"] == pytest.approx(direct["z"], abs=.00501)
                assert v["without"]["flag"] == direct["flag"] != v["flag"]
    assert changes
    rows = lag.rows_out(res, raw, "bp", None, {})
    lag.audit({"rates": {"1Y": rows}})
    json.dumps(rows, allow_nan=False)
    v = rows[0]["h"]["1w"]
    for bad in ({"largest": [1.]}, {"unknown": [1.]}, {"observed": {"reason": [1.]}}):
        with pytest.raises(AssertionError):
            lag.audit({"fx": [dict(rows[0], h={"1w": {**v, **bad}})]})
    altered = v["without"]
    altered["quotes"] = [1.]
    with pytest.raises(AssertionError):
        lag.audit({"rates": {"1Y": rows}})
    del altered["quotes"]
    altered["peers"] = 2
    with pytest.raises(AssertionError):
        lag.audit({"rates": {"1Y": rows}})


def test_observed_endpoints_and_insufficient_coverage():
    raw = panel(5)
    # A thin pooled own close at one base and a missing peer at the other end.
    direct = raw.copy()
    direct.iloc[-22, 0] = np.nan
    direct.iloc[-1, 1] = np.nan
    res = run(raw, raw=raw, observed=direct)["M0"]["h"]
    assert "own" in res["1m"]["observed"]["reason"]
    assert res["1w"]["current"] == 4 and res["1w"]["observed"]["peers"] == 3
    assert "z" in res["3m"]["observed"]
    scarce = run(raw, observed=direct.tail(125))["M0"]["h"]["1w"]
    assert scarce["observed"]["weeks"] < 30 and "z" not in scarce["observed"]
    thin = run(raw.iloc[:, :4], observed=raw)["M0"]["h"]["1w"]
    assert thin["without"]["peers"] == 2 and "z" not in thin["without"]
    prefix = run(raw, raw=raw, observed=raw, asof=raw.index[-21])
    raw.iloc[-20:] *= 100
    assert run(raw, raw=raw, observed=raw, asof=raw.index[-21]) == prefix


def test_observed_constituents_need_both_volatility_samples():
    raw = panel(6)
    clean = raw.copy()
    clean.iloc[:-150, -1] = np.nan  # 29 weeks despite >30 overlapping moves
    clean.iloc[:, -2] = np.nan
    clean.iloc[::-5, -2] = raw.iloc[::-5, -2]  # 101 weeks, few monthly observations
    clean.iloc[[-22, -27], -2] = raw.iloc[[-22, -27], -2]
    base = run(raw, observed=clean.iloc[:, :-2])["M0"]["h"]["1m"]
    actual = run(raw, observed=clean)["M0"]["h"]["1m"]
    assert actual == base and actual["observed"]["peers"] == 3 and "z" in actual["observed"]
    clean.iloc[-151, -1] = raw.iloc[-151, -1]
    assert run(raw, observed=clean)["M0"]["h"]["1m"]["observed"]["peers"] == 4


def test_without_largest_withholds_if_another_contributor_is_sparse():
    raw = panel(6)
    thin = raw.copy()
    thin.iloc[:, -2:] = np.nan
    thin.iloc[::-5, -2:] = raw.iloc[::-5, -2:]  # full weeks, just two monthly moves
    thin.iloc[[-22, -27], -2:] = raw.iloc[[-1, -6], -2:].to_numpy() - [[1.02, 1.01], [1, 1]]
    v = run(thin, observed=thin)["M0"]["h"]["1m"]
    assert v["largest"] == "M5" and v["without"]["n"] == lag.FIT
    assert "z" not in v["without"] and "M4" in v["without"]["reason"]
    assert "z" in v["observed"] and v["z"] == run(thin)["M0"]["h"]["1m"]["z"]
    thin.iloc[-150:, -2] = raw.iloc[-150:, -2]
    thin.iloc[:-150, -2] = np.nan  # 29 weeks
    assert "z" not in run(thin, observed=thin)["M0"]["h"]["1m"]["without"]
    thin.iloc[-151, -2] = raw.iloc[-151, -2]
    assert "z" in run(thin, observed=thin)["M0"]["h"]["1m"]["without"]


def test_observed_print_filter_propagates_through_publisher(monkeypatch, tmp_path):
    raw = panel(6)
    held = {}
    names = list(lag.RATES)[:len(raw.columns)]
    for day, row in raw.iterrows():
        held[str(day.date())] = {f"{name}|{tenor}": [float(value)/1000]*3
                                 for name, value in zip(names, row) for tenor in lag.TENORS}
    own = names[0]
    held[str(raw.index[-1].date())][f"{own}|1"] = [float(raw.iloc[-1, 0])/1000]
    monkeypatch.setattr(lag, "update_cache", lambda *args: held)
    monkeypatch.setattr(lag, "NOW", (raw.index[-1]+pd.Timedelta(days=1)).tz_localize("UTC"))
    monkeypatch.setattr(lag, "FX", {})
    doc = lag.build(tmp_path, tmp_path)
    row = next(r for r in doc["rates"]["1Y"] if r["key"] == f"{own} 1Y")
    assert row["h"]["1w"]["current"] == len(names)-1
    assert row["h"]["1w"]["observed"]["reason"] == "missing own endpoint"
