"""A valid close does not imply a usable high/low window."""
import json

import numpy as np
import pandas as pd
import pytest

from vol import audit, engine, publish


def test_evolving_dates_follow_each_observable_expiry(tmp_path):
    seed = 20261216
    dates = pd.bdate_range(end=pd.Timestamp(str(seed)), periods=1100)
    rng = np.random.default_rng(seed)
    prices = np.exp(rng.normal(0, .01, len(dates)).cumsum())
    bars = pd.DataFrame(dict(date=dates, close=prices, high=prices*1.01, low=prices*.99))
    bars.loc[len(bars)-15, "high"] = np.nan
    (tmp_path / "ohlc").mkdir()
    bars.to_csv(tmp_path / "ohlc" / "TEST.csv", index=False)
    meta = [dict(symbol="TEST", unit="%", asset_class="fx", status="ok", stale=False)]
    last, usable = dates[-1].date().isoformat(), dates[-16].date().isoformat()
    out = tmp_path / "out"
    result = engine.build(tmp_path, meta, [], last, out, workers=1)
    asset = json.loads((out / "assets" / "TEST.json").read_text())
    audit.asset(asset)
    assert asset["date"] == last
    t = asset["tenors"]["21"]
    assert t["current"]["range"] is None
    for label, cell in t["evolving"]["1Y"].items():
        assert cell["n"] > 0
        assert cell["end"] == (last if label in ("terminal_abs", "terminal_hit") else usable)
    assert asset["tenors"]["252"]["evolving"]["1Y"]["range"]["end"] is None
    _, _, brief = publish.brief_and_coverage(out, meta, result, last)
    ranked = brief["travelling_more"] + brief["travelling_less"]
    assert len(ranked) == 1 and ranked[0]["end"] == usable
    t["evolving"]["1Y"]["range"]["end"] = "invalid"
    with pytest.raises(ValueError):
        audit.asset(asset)
