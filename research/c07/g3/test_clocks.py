"""Synthetic state replay, with a newer capture than the requested cutoff."""
from copy import deepcopy

import numpy as np
import pandas as pd
import pytest

from analogs import macro, publish


@pytest.mark.parametrize("release,before,after", [
    ("2026-12-16T21:15Z", "2026-12-14", "2026-12-15"),
    ("2026-07-09T20:15Z", "2026-07-07", "2026-07-08"),
    ("2026-12-28T21:15Z", "2026-12-23", "2026-12-24"),  # Christmas and weekend
])
def test_h15_release_boundary(release, before, after):
    at = pd.Timestamp(release)
    for t, day in ((at-pd.Timedelta(seconds=1), before), (at, after)):
        limits = macro.daily_limits(t.tz_convert("Asia/Singapore"))
        assert limits["CP"] == limits["TIPS"] == pd.Timestamp(day)


def test_asof_state_input_charts_and_missing_releases(monkeypatch, tmp_path):
    now = pd.Timestamp("2026-12-15T12:44:22Z")
    rng = np.random.default_rng(20261217)
    days = pd.bdate_range(end="2026-12-17", periods=3700)
    months = pd.period_range(days[0], days[-1], freq="M")
    def tape():
        return pd.Series(rng.uniform(1, 5, len(days)), days)
    h15 = {"TIPS": tape(), "CP": tape()}
    country = {k: pd.Series(rng.random(len(months)), months) for k in ("IP", "CPI", "Jobless")}
    markets = {s: tape() for s in ("US2Y10Y", "DXY", "WTI")}
    monkeypatch.setattr(macro, "_sources", lambda *_: {"H15": h15, "country": country})
    def build():
        pages = macro.pages(markets, now, tmp_path, offline=True)
        publish.check_state_clocks(pages, now)
        return pages
    pages = build()
    expected = {"TIPS": "2026-12-11", "CP": "2026-12-11", "2s10s": "2026-12-14",
                "Oil": "2026-12-14", "DXY": "2026-12-14"}
    assert [p["state_blocks"]["observed"] for p in pages if "state_blocks" in p] == [expected]*2
    refs = {p["id"]: p["lines"][0] for p in pages}
    for field, stamp in expected.items():
        assert refs["macro-broad-input-"+field]["observation"] == stamp
    for s in h15.values():
        s.loc["2026-12-14":] = 1e6
    for s in markets.values():
        s.loc["2026-12-15":] = 1e6
    assert build() == pages  # includes every overlay, contribution, rank and omission
    for field, value in (("TIPS", "2026-12-14"), ("CP", "2026-12-15"), ("DXY", "2026-12-15"),
                         ("Oil", "2026-12-15"), ("2s10s", "2026-12-15"), ("CP", None)):
        bad = deepcopy(pages)
        bad[0]["state_blocks"]["observed"][field] = value
        with pytest.raises(ValueError, match="Daily state clock"):
            publish.check_state_clocks(bad, now)
    refs["macro-broad-input-CP"]["observation"] = "2026-12-10"
    with pytest.raises(ValueError, match="Inconsistent input chart"):
        publish.check_state_clocks(pages, now)
    h15["CP"] = h15["CP"].loc[:"2026-11-30"]
    stale = build()[0]
    assert "State stale by 15 days at build." in stale["subtitle"]
    state = stale["state_blocks"]
    assert state["as_of"] == state["observed"]["CP"] == "2026-11-30"
    del h15["CP"]
    state = build()[0]["state_blocks"]
    assert ["CP"] in state["absent"] and "CP" not in state["observed"]
