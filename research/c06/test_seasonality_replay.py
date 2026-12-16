"""Offline regression tests. No private store or raw market history."""
from datetime import date, timedelta
import hashlib
import json

import numpy as np
import pytest
from seasonality import build, core

SEED = 20261216


def generated():
    anchor = date.fromisoformat(str(SEED))
    days = np.arange(np.datetime64(anchor - timedelta(days=9000)), np.datetime64(anchor))
    days = days[np.is_busday(days)]
    rng = np.random.default_rng(SEED)
    # A grid of integer-bp yields, expressed in two equivalent units.
    ticks = 300 + rng.integers(-3, 4, len(days)).cumsum()
    return days, ticks


def test_walk_forward_uses_the_same_inclusive_cut_in_either_unit():
    days, ticks = generated()
    def run(unit, close):
        return core.backtest(core.Series(dict(unit=unit, asset_class="Rates"), days, close))
    bp = run("bp", ticks)
    assert sum(bp[1::3]) > 0
    assert bp == run("%", ticks / 100)


def test_partial_series_is_absent_from_all_views_and_hashes(tmp_path, monkeypatch):
    days, ticks = generated()
    base = dict(unit="bp", asset_class="Rates", status="ok")
    rows = [(dict(base,id=sid), days, ticks) for sid in ("AAA","BBB")]
    original = core.backtest
    def fail_one(s):
        if s.meta["id"] == "AAA":
            raise RuntimeError("test failure after window assembly")
        return original(s)
    monkeypatch.setattr(core, "backtest", fail_one)
    doc = dict(asof=str(days[-1]), series=[r[0] for r in rows])
    meta = build.build(doc, rows, tmp_path)
    assert meta["coverage"]["built"] == meta["coverage"]["error"] == 1
    assert [x["id"] for x in meta["series"]] == ["BBB"]
    assert "deep/aaa.json" not in meta["sha256"]
    for name, digest in meta["sha256"].items():
        blob = (tmp_path / name).read_bytes()
        assert digest == hashlib.sha256(blob).hexdigest()
        if not name.startswith("deep/"):
            assert list(json.loads(blob)) == ["BBB"]
    with pytest.raises(ValueError, match="No complete"):
        build.build(doc, rows[:1], tmp_path)


def test_summary_counts_the_eligible_sample_and_dates_the_observations(tmp_path):
    days, _ = generated()
    series = [dict(id=sid,unit="%",scale=100,last=str(days[-2]),status="mismatch") for sid in ("AAA","BBB")]
    values = {"AAA":[[[],[40]*5]],"BBB":[[[],[40]*4+[None]]]}
    build.summary(tmp_path,dict(series=series,asof=str(days[-1])),values)
    body = (tmp_path / "seasonality_summary.txt").read_text()
    assert "1 of 1 eligible" in body and "before the magnitude filter" in body
    assert str(days[-2]) in body and "older close" in body and "mismatch" in body and "BBB" not in body
