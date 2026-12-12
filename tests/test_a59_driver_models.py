"""Offline, generated dimensionless close indices. No provider or desk payload."""
import json
from datetime import UTC, date, datetime

import numpy as np
import pandas as pd
import pytest

from drivers_live import audit, build as dv
from scripts import freshness


@pytest.fixture(scope="module")
def release(tmp_path_factory):
    dates = pd.bdate_range(end="2026-12-11", periods=421).date
    rng = np.random.default_rng(20261212)

    def series():
        return pd.Series(1 + rng.normal(0, .001, len(dates)).cumsum(), index=dates)

    inputs = {s: series() for _, s, _ in dv.YAHOO.values()}
    # Oscillating input with a negative linked move and positive sum of simple returns.
    quote = inputs["EURUSD=X"]
    quote.iloc[-22:] = [1] + [1.03, 1] * 10 + [.996]
    inputs["DX-Y.NYB"] = inputs["DX-Y.NYB"].drop(dates[1])
    for key in ("DX-Y.NYB", "^GSPC"):
        inputs[key].iloc[-1] *= 1.2
    us = series()
    euro = series()
    yen = series().iloc[:-1]
    euro.iloc[-22:] = us.iloc[-22:] + np.linspace(0, .01, 22)
    root = tmp_path_factory.mktemp("release")
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(dv, "NOW", datetime(2026, 12, 11, 23, tzinfo=UTC))
        mp.setattr(dv, "yahoo", inputs.get)
        mp.setattr(dv.time, "sleep", lambda _: None)
        mp.setattr(dv, "ust2y", lambda: us)
        mp.setattr(dv, "ecb2y", lambda: euro)
        mp.setattr(dv, "jgb2y", lambda: yen)
        mp.setattr(dv, "cftc_usd", lambda _: {})
        dv.build(root)
    audit.audit(root / "drivers.json")
    doc = json.loads((root / "drivers.json").read_text())
    rows = freshness.build("drivers", root, date(2026, 12, 12))["series"]
    return doc, {x["key"]: x for x in doc["targets"]}, {x["id"]: x for x in rows}


def test_linked_return_and_reciprocal_usd(release):
    doc, targets, _ = release
    t = targets["EURUSD"]
    model = t["model"]
    assert model["act_1m"] == t["moves"]["1m"] == -.4
    assert sum(p["contrib"] for p in model["parts"]) + model["resid_1m"] == pytest.approx(-.4, abs=.001)
    r = doc["dollar"]["rates"][0]
    assert r["usd_1m"] == round((1 / .996 - 1) * 100, 2)
    assert "against rates vs EUR" in doc["dollar"]["regime"]["bits"]


def test_model_path_includes_last_sample(release):
    _, targets, _ = release
    model = targets["DXY"]["model"]
    assert model["r2_spark"][-1] == model["r2_60"]


def test_stale_local_leg_propagates_into_models_and_pair_rows(release):
    doc, _, ages = release
    jpy = doc["dollar"]["rates"][1]
    assert jpy["as_of"] == jpy["other_last"] < jpy["us_last"]
    for key in ("DXY/with/DIFF_JPY", "USDJPY/model", "inputs/DIFF_JPY"):
        if key == "inputs/DIFF_JPY":
            assert doc["input_dates"]["DIFF_JPY"] == jpy["as_of"]
        else:
            assert ages[key]["last"] == jpy["as_of"]
            assert ages[key]["status"] == "stale"


def test_expanded_screen_exposes_leg_and_pair_dates(release):
    import subprocess
    doc, targets, _ = release
    # Add an unrelated late component so the test also exercises a non-spread row.
    row = next(r for r in targets["DXY"]["drivers"] if r["key"] == "SOX")
    row["last_common"] = "2026-12-08"
    html = subprocess.check_output(["node", "-e", """
      const fs = require('node:fs');
      const d = JSON.parse(fs.readFileSync(0,'utf8'));
      global.window = {MacroDeskLagLabel: day => '[' + day + ']'};
      global.document = {getElementById: () => true};
      global.fetch = async () => ({ok:true, json: async () => d});
      require('./site/drivers.js');
      const tr = {dataset: {k:'DXY'}};
      const el = {querySelectorAll: s => s.startsWith('tr.') ? [tr] : [], querySelector: () => ({})};
      window.MacroDeskDrivers.render(el, {active:()=>true, esc:String, store:()=>null});
      setImmediate(() => {tr.onclick(); console.log(el.innerHTML);});
    """], input=json.dumps(doc), text=True)
    assert "[2026-12-08]" in html
    assert "[2026-12-10]" in html
    assert "US through 2026-12-11" in html
    assert "JPY through 2026-12-10" in html
