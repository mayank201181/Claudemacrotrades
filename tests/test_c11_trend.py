"""Synthetic TL1 fixtures. No network or private monitor required."""
from datetime import UTC, datetime, timedelta
import json

import numpy as np

from attention.score import place
from scripts.freshness import prior_close
from scripts.trendlabels import attention_strip as strip, desk, ta_metrics, trendlabels as tl

SEED = 20261217
NOW = datetime.strptime(str(SEED), "%Y%m%d").replace(hour=12, tzinfo=UTC)


def sample(asset="EURUSD", kind="turn", skip=(), behind=0):
    cfg = strip.NATIVE[asset]
    day = tl.expected_session(cfg, NOW)
    days = []
    for _ in range(600 + behind):
        days.append(day)
        day = prior_close(day, ta_metrics.calendar_for(asset), "daily")
    series = 100 + np.cumsum(np.random.default_rng(SEED).normal(0, .1, 600))
    if kind == "turn":
        series[-34:-1] = series[-35] + np.arange(1, 34) * .8
        series[-1] = series[-2] - 5
    elif kind == "drop":
        series[-1] = series[-2] - 10
    bars = [(d, float(v), None, None) for i, (d, v) in enumerate(zip(days[behind:][::-1], series))
            if len(series) - i - 1 not in skip]
    label = tl.make_row(cfg, bars, "fixture", None, NOW)
    labels = dict(run_date=NOW.date().isoformat(), generated_utc=NOW.isoformat(), rows=[label])
    return labels, {asset: bars}


def test_turn_is_counted_once_with_prior_only_combination_evidence():
    labels, native = sample()
    doc = strip.build(labels, native)
    result, = doc["rows"]
    assert doc["class_counts"] == {"fx": 1} and doc["count"] == 1
    assert result["signal"] == "FLIP" and "turned down" in result["reason"]
    assert result["x"]["rare_turn"] == {"hits": 0, "n": 500}
    assert result["x"]["n"] == 565 and result["x"]["metric"] == "momentum"
    assert result["x"]["atr_units"] < 0 and "ATR" in result["reason"]
    assert result["id"] == result["x"]["instrument"] == "EURUSD"
    assert result["obs_date"] == labels["rows"][0]["last_date"] and not result["stale"]
    assert datetime.fromisoformat(result["x"]["stale_after"]) == NOW.astimezone(tl.NY).replace(hour=17)
    assert result["x"]["place"] == place(b[:2] for b in native["EURUSD"]) and 0 < result["x"]["place"] < 100
    # An unseen subsequent bar must not change a TL1 state or a TM1 vote.
    native["EURUSD"].append((NOW.date() + timedelta(days=1), 999, None, None))
    assert doc == strip.build(labels, native)


def test_tm1_states_have_explicit_basis_and_rates_point_in_bond_direction():
    labels, native = sample("UST10Y", "drop")
    row, = strip.build(labels, native)["rows"]
    assert row["signal"] == "EXTREME LOW" and "yield" in row["label"]
    assert "TM1 replay" in row["reason"] and "bond direction" in row["reason"]
    assert row["x"]["tm1"]["state"] == "STRONG_UP"
    assert row["x"]["tm1"]["previous"] == "UP"
    bars = [(i, i + 1) for i in range(260)]
    assert strip.tm1_ensemble(bars[:252]) == {}
    assert strip.tm1_ensemble(bars)[259] == 1
    assert strip.tm1_ensemble(bars, rates=True)[259] == -1
    assert strip.tm1_ensemble([(i, 3) for i in range(260)])[259] == 0


def test_clock_boundary_and_thin_fallback():
    # A Friday after close should expire at Monday's US cash close.
    friday = (NOW + timedelta(days=1)).replace(hour=23, second=29)
    monday = (friday + timedelta(days=3)).astimezone(tl.NY).replace(hour=16, second=0)
    assert datetime.fromisoformat(strip._expiry("NDX_SPX", friday)) == monday
    labels, native = sample(behind=2)
    doc = strip.build(labels, native)
    row, = doc["rows"]
    assert row["stale"] and row["age"] == 2 and doc["n_stale"] == 1
    labels, native = sample()
    label = labels["rows"][0]
    label["note"] = "thin FX, last observed bar starts 14:00 NY vs 16:00"
    assert strip.build(labels, native)["count"] == 0
    label.pop("note")
    before = NOW.astimezone(tl.NY).replace(hour=16, minute=59) - timedelta(days=1)
    labels["generated_utc"] = label["as_of"] = before.astimezone(UTC).isoformat()
    assert strip.build(labels, native)["count"] == 0


def test_gaps_cannot_fake_transitions_or_slide_horizon_endpoints():
    labels, native = sample(kind="drop", skip={1, 5, 21})
    row, = strip.build(labels, native)["rows"]
    assert row["chg_1w_sd"] is row["chg_1m_sd"] is None
    assert row["signal"] == "EXTREME LOW" and "tm1" not in row["x"]
    labels["rows"][0]["mom_state"] = 42
    assert strip.build(labels, native)["count"] == 0


def test_early_window_and_missing_marks_are_not_signals():
    labels, native = sample()
    assert not strip.build(labels, {"EURUSD": native["EURUSD"][-99:]})["count"]
    native["EURUSD"][-1] = (native["EURUSD"][-1][0], float("nan"), None, None)
    assert not strip.build(labels, native)["count"]


def test_one_row_per_market_and_full_counts_before_truncation():
    labels, native = sample("SPX", "drop", behind=2)
    for name in ("USDJPY", "EURUSD", "AUDUSD", "GBPUSD", "USDCAD", "USDCHF", "NZDUSD", "AUDJPY", "EURJPY", "UST2Y"):
        doc, series = sample(name, "turn")
        labels["rows"].extend(doc["rows"])
        native.update(series)
    result = strip.build(labels, native)
    assert result["class_counts"] == {"fx": 9, "rates": 1, "equities": 1}
    assert result["count"] == 11 and result["n_stale"] == 1
    assert len({r["id"] for r in result["rows"]}) == 11
    assert [r["stale"] for r in result["rows"]].count(True) == 1


def test_price_free_and_optional_publication(tmp_path, monkeypatch, capsys):
    labels, native = sample()
    desk.publish_attention(tmp_path, labels, native, None)
    path = tmp_path / "attention.json"
    text = path.read_text()
    assert json.loads(text)["count"] == 1
    assert str(native["EURUSD"][-1][1]) not in text
    labels["rows"][0]["unexpected"] = "do not copy"
    assert "do not copy" not in json.dumps(strip.build(labels, native))

    def failure(*args):
        raise ValueError("sensitive input")

    monkeypatch.setattr(strip, "build", failure)
    desk.publish_attention(tmp_path, labels, native, None)
    assert not path.exists() and "sensitive" not in capsys.readouterr().out
