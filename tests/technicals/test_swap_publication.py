"""Close-only par swap regression. All inputs generated here are artificial."""
import json
import random
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from technicals.audit import audit_output
from technicals.chart_archive import make_shard
from technicals.chart_studies import build_chart_studies
from technicals.indicators import latest
from technicals.publish import publish
from technicals.swap_feed import SWAPS

SYMBOL = "HUF5YIRS"
FROZEN = Path(__file__).resolve().parents[2] / "technicals/base_rates.csv"
CLOSE_STUDIES = {"rsi", "bollinger", "momentum12", "td"}
PARTIAL = {"sma535", "sma50200", "ema2050", "stretch200", "macd"}
RANGE_ONLY = {
    "adx", "cci", "contraction", "donchian20", "donchian55", "highlow52", "ichimoku",
    "keltner", "outside", "reversal", "sar", "stochastic", "supertrend", "willr",
}


def artificial_frame():
    t = np.arange(430)
    close = 120 * np.sin(t / 13) + 4 * np.cos(t / 7)
    dates = pd.bdate_range(end="2026-10-02", periods=len(close))
    return pd.DataFrame(dict(open=np.nan, high=np.nan, low=np.nan, close=close), index=dates).rename_axis("date")


def check_native_studies(frame, timeframe):
    """Ten native as-of snapshots versus the full A53 tape, plus separate arithmetic."""
    studies = build_chart_studies(frame, timeframe)
    assert studies.keys() == CLOSE_STUDIES | PARTIAL | RANGE_ONLY
    for key in RANGE_ONLY:
        study = studies[key]
        assert all(value is None for value in study["reading"]), key
        assert not any(study["events"].values()), key
        assert all(value is None for line in study["lines"].values() for value in line), key
    for key in PARTIAL:
        assert all(value is None for value in studies[key]["reading"]), key
    td = studies["td"]
    assert not td["events"]["buy13"] and not td["events"]["sell13"]
    assert all(value is None or abs(value) <= 9 for value in td["reading"])

    lag = 252 if timeframe == "D" else 52
    times = sorted(random.Random(20261205).sample(range(max(200, lag), len(frame)), 10))
    for i in times:
        prefix = frame.iloc[: i + 1]
        public = latest(prefix, timeframe)
        for key, study in studies.items():
            assert study["reading"][i] == public[key]["reading"], key
            assert set(public[key]["flags"]) == {flag for flag, positions in study["events"].items() if i in positions}
            if key in RANGE_ONLY:
                assert public[key]["state"] is None
            if key in PARTIAL:
                assert public[key]["state"] in {"bull", "bear", "neutral"}

        close = prefix.close
        trailing = close.iloc[-20:].to_numpy()
        mid, width = trailing.mean(), 2 * trailing.std(ddof=0)
        bands = studies["bollinger"]
        for field, expected in (("bb_mid", mid), ("bb_lower", mid - width), ("bb_upper", mid + width)):
            assert bands["lines"][field][i] == pytest.approx(expected, abs=1e-6, rel=0)
        if width:
            assert bands["reading"][i] == pytest.approx((close.iloc[-1] - mid + width) / (2 * width), abs=1e-6, rel=0)
        else:
            assert bands["reading"][i] is None
        assert studies["momentum12"]["reading"][i] == np.sign(close.iloc[-1] - close.iloc[-1 - lag])
        for key, periods in (("sma535", (5, 35)), ("sma50200", (50, 200)), ("stretch200", (200,))):
            for period in periods:
                line = studies[key]["lines"][f"sma{period}"]
                assert line[i] == pytest.approx(close.iloc[-period:].mean(), abs=1e-6, rel=0)
    return times


@pytest.mark.parametrize("timeframe", ("D", "W"))
def test_close_only_par_study_semantics_and_history(timeframe):
    frame = artificial_frame()
    if timeframe == "W":
        frame.index = pd.date_range(end=frame.index[-1], periods=len(frame), freq="W-FRI")
    check_native_studies(frame, timeframe)


@pytest.fixture
def swap_release(tmp_path):
    private, out = tmp_path / "private", tmp_path / "public"
    states = private / "states"
    states.mkdir(parents=True)
    frame = artificial_frame()
    frame[["close"]].to_csv(states / (SYMBOL + ".csv"))
    final = frame.index[-1].date().isoformat()
    row = dict(asset=SYMBOL, name=SWAPS[SYMBOL], asset_class="Rates", unit="bp", source="synthetic",
               first=frame.index[0].date().isoformat(), last=final, rows=len(frame), status="fresh",
               reason="", expected=final, last_week=final, instrument_type="swap fixing")
    pd.DataFrame([row]).to_csv(private / "coverage.csv", index=False)
    publish(private, out, FROZEN, final, expected_assets={SYMBOL})
    return private, out, row, frame


def test_swap_publication_audit_and_private_bars(swap_release):
    private, out, row, frame = swap_release
    audit_output(out)
    def load(file):
        return json.loads((out / file).read_bytes())

    index = load("indicators.json")
    meta, = index["assets"]
    assert (meta["id"], meta["group"], meta["barType"]) == (SYMBOL, "Rates", "close-only")
    card = load("assets/" + SYMBOL + ".json")
    assert all(
        cell["label"] == "NO EDGE" and
        all(cell[k] is None for k in ("is_n", "is_hit", "is_mean", "q", "n", "hit", "mean", "stop", "target"))
        for cell in (dict(zip(card["columns"], values)) for values in card["rows"])
    )
    brief = load("brief.json")
    assert not brief["pass"] and not brief["watch"]
    assert index["confluence"]["D"][SYMBOL]["available"] == len(CLOSE_STUDIES | PARTIAL)

    chart = make_shard(private, out, row, meta)
    assert chart["unit"] == "bp" and chart["barType"] == "close-only"
    for records in chart["bars"].values():
        assert records and all(record[1:4] == [None, None, None] for record in records)
        assert records[-1][-1] == pytest.approx(frame.close.iloc[-1], abs=1e-9, rel=0)

    file = out / "indicator-assets" / (SYMBOL + ".json")
    public = json.loads(file.read_bytes())
    for forbidden in ({"rate": float(frame.close.iloc[-1])}, {"fixings": chart["bars"]["D"]}):
        file.write_text(json.dumps({**public, **forbidden}))
        with pytest.raises(ValueError):
            audit_output(out)
    file.write_text(json.dumps(public))
    pd.DataFrame(frame.close).to_csv(out / "fixings.csv")
    with pytest.raises(ValueError):
        audit_output(out)
