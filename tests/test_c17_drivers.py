"""Synthetic regressions for C17 B13. No external data or stored prices."""
from datetime import UTC, datetime, timedelta
import json
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from drivers_live import audit, build as d
from scripts.bundle import bundle
from scripts.deskpack import deskpack


SEED = 20261219
NOW = datetime.strptime(str(SEED), "%Y%m%d").replace(tzinfo=UTC)


def changes():
    rng = np.random.default_rng(SEED)
    dates = pd.bdate_range(end=NOW.date(), periods=250).date
    x = np.where(np.arange(len(dates)) % 2, 1, -1) * rng.uniform(.05, 1, len(dates))
    return pd.DataFrame(dict(SPX=x, DXY=.23 + np.where(x < 0, -.4, .7) * x), index=dates)


def test_hinge_is_negative_sum_of_slopes_not_interaction_or_split_ols():
    ch = changes()
    risk = d.haven_risk(ch, ch.index[0])
    assert risk["hinge20"] == risk["hinge60"] == risk["hedge60"] == .4
    ch.loc[ch.SPX > 0, "DXY"] += .25
    shifted = d.haven_risk(ch, ch.index[0])
    assert shifted["hedge60"] == risk["hedge60"] != shifted["hinge60"]
    for n in (20, 60):
        def check(window):
            x, y = window.SPX, window.DXY
            z = np.column_stack([x.clip(upper=0), x.clip(lower=0)])
            z -= z.mean(axis=0)
            return -np.linalg.solve(z.T @ z, z.T @ (y - y.mean()))[0]
        expected = check(ch.tail(n))
        prior = [check(ch.iloc[i-n:i]) for i in range(n, len(ch), 5)]
        assert shifted[f"hinge{n}"] == round(expected, 3)
        assert shifted[f"hinge{n}_pct5y"] == round(100 * np.mean(prior <= expected))
    assert d.regime({"risk": {"hedge20": 0, "hedge60": 0, "hinge20": -.2, "hinge60": .2}})["bits"] == []


def test_hinge_needs_complete_two_sided_full_rank_windows_and_dated_pairs():
    ch = changes()
    start = ch.index[0]
    levels = {k: (1 + ch[k]/100).cumprod() for k in ch}
    levels["SPX"] = levels["SPX"].iloc[:-1]
    risk = d.dollar_block(levels, {k: "px" for k in ch}, [], start)["risk"]
    assert risk["to"] == str(ch.index[-2])
    assert d.haven_risk(ch.tail(59), start)["hinge60"] is None
    assert d.haven_risk(ch, ch.index[-1])["hinge60_pct5y"] is None
    for x in (np.sign(ch.SPX), -abs(ch.SPX), abs(ch.SPX)):
        risk = d.haven_risk(ch.assign(SPX=x), start)
        assert risk["hinge60"] is risk["hinge20"] is risk["hinge60_pct5y"] is None


def test_public_schema_and_single_dated_stale_aware_bundle_line(monkeypatch, tmp_path):
    ch = changes()
    risk = d.haven_risk(ch, ch.index[0])
    doc = dict(schema=1, as_of=risk["to"], built_at=NOW.isoformat(), windows={}, targets=[],
               failures=["CFTC: synthetic"], dollar=dict(rates=[], risk=risk, regime=dict(bits=[]),
                                                        cftc=dict(lev=None, am=None)))
    path = tmp_path / "drivers.json"
    path.write_text(json.dumps(doc))
    audit.audit(path)
    monkeypatch.setattr(deskpack, "get", lambda *a, **kw: doc)
    def line(now):
        return deskpack.driver_comparisons(now.date(), now)[-1]
    fresh = line(NOW)
    assert risk["to"] in fresh and "FRESH" in fresh and "+0.400 / +0.400" in fresh
    assert "STALE" in line(NOW + timedelta(days=7))
    assert "unavailable" in line(NOW - timedelta(seconds=1))
    module = SimpleNamespace(main=lambda: print("4 TECHNICALS\nD DRIVERS\n" + fresh + "\nT TA SUMMARY"))
    monkeypatch.setattr(bundle, "_deskpack_module", lambda: module)
    assert bundle.deskpack().count(fresh) == 1
    for bad in (True, 101, "44", [1, 2]):
        risk["hinge60_pct5y"] = bad
        assert "unavailable" in line(NOW)
        path.write_text(json.dumps(doc))
        with pytest.raises(ValueError):
            audit.audit(path)
