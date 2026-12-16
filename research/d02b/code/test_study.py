"""Offline tests. The end-to-end fixture uses fabricated prices in a temporary directory."""
import json
import os
import tempfile
from pathlib import Path
from unittest.mock import patch

import numpy as np
import pandas as pd
import pytest
from scipy.stats import false_discovery_control

# Isolate collection from the real study directory and from repo-wide test runs.
with tempfile.TemporaryDirectory() as scratch, patch.dict(os.environ, {"D02B_ROOT": scratch}):
    import panel
    import run
from experiment import (PRIMARY, cooldown, crosses, deciles, endpoints, features, first_hit,
                        race_paths, verdict)
from inference import benjamini_hochberg, compare, match, nw, wilson
from sources import sha


def test_inclusive_and_lockout():
    assert crosses([100, 101.5, 103], 15, True).tolist() == [False, True, False]
    assert crosses([100, 98, 96.05], 20, False).tolist() == [False, True, False]
    flag = np.zeros(30, dtype=bool)
    flag[[0, 1, 10, 11, 17, 21, 22]] = True
    assert np.flatnonzero(cooldown(flag)).tolist() == [0, 11, 22]
    assert first_hit(100, np.array([101.4, 98.6])) == (1, 0)
    assert first_hit(100, np.array([98.6, 101.4])) == (-1, 0)
    assert first_hit(100, np.array([101.399, 98.601])) == (0, None)


def test_volatility_trailing_and_half_cooldown():
    rng = np.random.default_rng(11)
    x = pd.Series(np.exp(np.cumsum(rng.normal(size=1200) / 100)))
    rv, buckets = deciles(x)
    assert not buckets[:80].any()
    assert buckets[80] != 0
    for i in [80, 202, 999, 1199]:
        hist = rv[max(20, i - 756):i]
        assert buckets[i] == min(10, 1 + (10 * int((hist < rv[i]).sum())) // len(hist))
        assert rv[i] == pytest.approx(np.std(np.diff(np.log(x[i - 20:i + 1])), ddof=1) * np.sqrt(252))
    x.loc[300:] *= 20
    assert np.array_equal(deciles(x)[1][:300], buckets[:300])
    f = pd.DataFrame({"fx": 100., "kospi": 100., "entry_ok": True},
                     index=pd.bdate_range("2016-03-01", "2017-02-10"))
    for d in ["2016-12-29", "2017-01-04", "2017-01-30"]:
        f.loc[d, ["fx", "kospi"]] = [101.5, 98.]
    z = features(f)
    assert z.loc["2017-01-04", "raw_15_20"] and not z.loc["2017-01-04", "keep_15_20"]
    assert z.loc["2017-01-30", "keep_15_20"]


def test_paths_precedence_and_censoring():
    dates = pd.bdate_range("2016-01-01", periods=22)
    ts = dates.tz_localize("UTC") + pd.Timedelta(hours=6)
    f = pd.DataFrame({"fx": [100.] * 20 + [98.6, 102.], "cut_utc": ts,
                      "ok20": [True, True] + [False] * 20}, index=dates)
    # Entry itself does not count. Daily has priority over conflicting same-time hourly.
    h = pd.Series([102., 101.4, 102.], index=[ts[0], ts[0] + pd.Timedelta(hours=1), ts[20]])
    paths = list(race_paths(f, h))
    assert paths[0][1:5] == (-1, 1, 1, 20)
    assert paths[1][1:5] == (-1, -1, 0, 19)
    f = pd.DataFrame(dict(entry_ok=True, fx=100., kospi=200.),
                     index=pd.bdate_range("2016-01-01", "2017-03-01"))
    f["cut_utc"] = f.index.tz_localize("UTC")
    f.loc["2016-12-27", "fx"] = 102.
    f.loc["2016-12-28", "fx"] = 98.
    daily = endpoints(f, pd.Series(dtype=float, index=pd.DatetimeIndex([], tz="UTC")), False)
    assert daily.iloc[-20:]["mixed"].isna().all()
    assert daily.iloc[-20:]["return20"].isna().all()
    assert daily.iloc[-21].ok20
    assert daily.iloc[-10:]["return10"].isna().all()


def test_match_reuse_and_missing():
    # First bucket has a rejected raw day at 2 that cannot be a control.
    y = np.array([4., -2., 39., -3., 7., 10., 1., 2., 100.])
    eligible = np.ones(len(y), dtype=bool)
    raw = np.array([1, 1, 1, 0, 0, 1, 0, 0, 1], dtype=bool)
    kept = raw.copy()
    kept[2] = False
    strata = np.array([1, 1, 1, 1, 1, 11, 11, 11, 12])
    m = match(eligible, raw, kept, strata)
    np.testing.assert_allclose(m.weights, [0, 0, 0, 1/3, 1/3, 0, 1/6, 1/6, 0])
    assert not raw[m.draw()].any()
    assert np.array_equal(m.draw(), m.draw())
    got = compare(y, eligible, kept, m)
    assert got["excess"]["unmatched"] == 1
    assert got["signal"]["n"] == 4 and got["excess"]["n"] == 3
    assert got["matched"]["mean"] == pytest.approx(5.5 / 3)
    assert got["excess"]["mean"] == pytest.approx(4 - 5.5 / 3)
    assert got["matched"]["median"] == 1.


def test_inference():
    # Bartlett HAC equals the variance obtained from zero-padded 21-point block sums.
    influence = np.zeros(100)
    influence[[2, 15, 16, 99]] = [2., -4., 5., -3.]
    blocks = np.convolve(influence, np.ones(21))
    assert nw(influence) ** 2 == pytest.approx(np.sum(blocks**2) / 21)
    ps = [.04, .02, .02, None, .46, .99]
    target = false_discovery_control([p if p is not None else 1 for p in ps])
    result = benjamini_hochberg(ps)
    assert result[3] is None
    assert np.allclose([q for q in result if q is not None], np.delete(target, 3))
    assert wilson(0, 0) == [None, None]
    assert wilson(0, 10) == pytest.approx([0., .2775328], abs=1e-6)


def test_verdict():
    def sample(x, n=5, p=.04, raw=None):
        return dict(cells={PRIMARY: dict(signal=dict(mean=x if raw is None else raw),
                                         excess=dict(mean=x, n=n, p=p))})
    for sign, expected in [(1, "CONTINUATION"), (-1, "FADE SUPPORTED")]:
        assert verdict(sample(sign), sample(sign)) == expected
        for bad in [sample(-sign), sample(sign, 4), sample(sign, p=.05), sample(sign, raw=-sign)]:
            assert verdict(sample(sign), bad) == "NO EDGE"


def test_offline_two_stage(monkeypatch, tmp_path):
    """Run both stages without touching any actual input or seal."""
    dates = panel.calendar(panel.END).index
    rng = np.random.default_rng(25)
    x = rng.normal(size=len(dates))
    y = -.5*x + rng.normal(size=len(dates))
    fx = pd.Series(1300 * np.exp(np.cumsum(x) / 90), index=dates)
    ks = pd.Series(1700 * np.exp(np.cumsum(y) / 60), index=dates)
    stamps = pd.date_range("2024-03-11", "2026-12-15 06:00", tz="UTC", freq="h")
    hourly = pd.Series(1300. + np.sin(np.arange(len(stamps))), index=stamps, name="fx")
    hourly.index.name = "end_utc"
    fake = dict(bok=dict(source="ecos_731Y003_0000003", rates=dict(zip(dates.strftime("%F"), fx))),
                kospi=dict(id="kospi", series=list(zip(dates.strftime("%F"), ks))),
                krx_last=dict(meta=dict(as_of_trading_day=panel.END),
                              benchmarks={"코스피": dict(sector_en="KOSPI", close=ks.iloc[-1])}))
    monkeypatch.setattr(panel, "archive", fake.__getitem__)
    monkeypatch.setattr(panel, "vendor", {"y_eq_1d": ks, "y_fx_60m": hourly}.__getitem__)
    monkeypatch.setattr(run, "ROOT", tmp_path)
    monkeypatch.setattr(run, "HOUR_DIGEST", sha(hourly.to_csv().encode()))
    # Use a test-local publication path, even when results have already been published.
    monkeypatch.setattr(run, "CODE", tmp_path / "code")
    run.CODE.mkdir()
    for path in [*run.FILES, "../definitions.md"]:
        (run.CODE / path).write_bytes((Path(__file__).parent / path).read_bytes())
    run.development()
    run.holdout()
    s = json.loads((tmp_path / "scores.json").read_text())
    assert len(s["observations"]["rows"]) == (dates.year >= 2003).sum()
    assert len(s["coverage"]["holdout"]["intraday_cuts"]) == 3
    for key in ["development", "holdout"]:
        assert all("q36" in c["excess"] for c in s["samples"][key]["cells"].values())
    for key, pooled in s["samples"]["pooled"]["cells"].items():
        parts = [s["samples"][name]["cells"][key] for name in ["development", "holdout"]]
        assert pooled["signal"]["n"] == sum(c["signal"]["n"] for c in parts)
        assert pooled["excess"]["mean"] == pytest.approx(
            np.average([c["excess"]["mean"] for c in parts],
                       weights=[c["excess"]["n"] for c in parts]))
    for k, info in s["samples"]["pooled"]["races"].items():
        assert info["draw_dates"] == sum([s["samples"][p]["races"][k]["draw_dates"] for p
                                         in ["development", "holdout"]], [])
    with pytest.raises(RuntimeError, match="Already opened"):
        run.holdout()
