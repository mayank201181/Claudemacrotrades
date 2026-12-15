"""Offline E6 checks. Run the independent public-data replay in tests/technicals/ as well."""
import hashlib
import json
import math

import numpy as np
import pandas as pd
import pytest

from scripts.trendlabels import state_context as sc
from scripts.trendlabels import trendlabels as tl


def walk(n=800, *, seed=20261215, close_only=False):
    rng = np.random.default_rng(seed)
    c = np.cumsum(rng.normal(size=n))
    data = dict(close=c)
    if not close_only:
        data.update(high=c + rng.random(n), low=c - rng.random(n))
    return pd.DataFrame(data, index=pd.bdate_range(pd.Timestamp(0), periods=n))


def after(frame):
    return (frame.index[-1].tz_localize("UTC") + pd.Timedelta(days=1)).isoformat()


def test_public_schema_dates_missing_history_full_fixed_grid_and_determinism():
    frame = walk()
    kwargs = dict(frames={"demo": frame}, classes={"demo": "rates", "absent": "rates"},
                  as_of=after(frame), sessions_behind={"demo": 2})
    result = sc.build_context(**kwargs)
    assert result == sc.build_context(**kwargs)
    assert result["seed"] == 20261215 and result["bootstrap_draws"] == 1000
    assert result["block_dates"] == 5 and result["min_dates"] == 40
    assert len(bytes.fromhex(result["definitions_sha256"])) == hashlib.sha256().digest_size
    missing, row = result["rows"]
    assert missing["last_bar_date"] is None and missing["pool_key"] is None
    assert missing["tercile"] is missing["short"] is None
    assert all(cell["status"] == "too few" and cell["n"] == 0 for cell in missing["cells"])
    assert row["n_bars"] == len(frame)
    assert row["last_bar_date"] == frame.index[-1].date().isoformat()
    pool = result["pools"][row["pool_key"]]
    assert pool["n_members"] == 2 and row["cells"] == pool["cells"]
    expected = [(s, b, h) for s in (-1, 1) for b in ("low", "middle", "high") for h in (5, 20)]
    assert [(c["short"], c["tercile"], c["horizon"]) for c in row["cells"]] == expected
    for item in [row, pool, *row["cells"]]:
        assert item["sessions_behind"] == 2 and item["as_of"] == after(frame)
        assert item["last_bar_date"] == row["last_bar_date"]
    for cell in row["cells"]:
        assert cell["label"] == "CONTEXT ONLY" and cell["verdict"] == "A58/C01: no tradable edge"
        assert cell["n"] == cell["n_moves"] and cell["n_assets"] == int(cell["n"] > 0)
    text = json.dumps(result, allow_nan=False)
    for key in ("open", "high", "low", "close", "level", "atr20", "ma20", "move", "history"):
        assert f'"{key}":' not in text


def test_midrank_excludes_current_respects_ties_edges_and_window_expiry():
    # Twelve tied prior values split across each exact tercile boundary.
    x = np.repeat(np.arange(3, dtype=float), [78, 12, 162])
    for history in (x, 2-x):
        rank = sc._terciles(np.r_[history, 1])
        assert (rank[:-1] == -1).all() and rank[-1] == 1
    assert sc._terciles(np.r_[np.nan, x[1:], 1])[-1] == -1
    assert sc._terciles(np.r_[np.zeros(1260), np.ones(1260), 1])[-1] == 1
    assert sc._terciles(np.r_[np.ones(252), 0])[-1] == 0
    assert sc._terciles(np.r_[np.ones(252), 2])[-1] == 2


@pytest.mark.parametrize("asset,cls,profile", [
    ("A", "g10_fx", "fx"), ("B", "asia_fx", "fx"), ("C", "em_fx", "fx"),
    ("DXY", "other", "fx"), ("D", "rates", "rates"), ("E", "ratio", "equities"),
])
def test_cached_tl1_parity_class_hysteresis_and_missing_extremes(asset, cls, profile):
    f = walk(close_only=(cls == "rates"))
    bars = [(row.Index.date(), row.close, getattr(row, "high", None), getattr(row, "low", None))
            for row in f.itertuples()]
    history = tl.compute(dict(id=asset, cls=profile), bars)[0]
    c, atr, short, tercile = sc._states(asset, cls, f, None)
    assert list(short[34:]) == [r["short"] for r in history]
    np.testing.assert_array_equal(atr[34:], [r["atr"] for r in history])
    assert tercile[271] == -1 and 0 <= tercile[272] <= 2
    if cls == "rates":
        np.testing.assert_allclose(atr[20], np.mean(np.abs(np.diff(c[:21]))))
    args = ({asset: f}, {asset: cls}, after(f))
    assert sc.build_context(*args) == sc.build_context(*args, states={asset: history})
    with pytest.raises(ValueError, match="incomplete TL1 history"):
        sc.build_context(*args, states={asset: history[-30:]})
    with pytest.raises(ValueError, match="do not match"):
        sc.build_context(*args, states={asset: list(reversed(history))})


def test_zero_atr_and_short_histories_never_produce_context():
    for n in [1, 20, 34, 35, 272, 500]:
        f = walk(n, close_only=True)
        f["close"] = 0
        row = sc.build_context({"A": f}, {"A": "rates"}, after(f))["rows"][0]
        assert row["tercile"] is None
        assert all(c["n"] == 0 for c in row["cells"])


def test_selected_clusters_enforce_common_calendar_cut_and_shared_endpoints():
    events = np.array([(0, 5, 0, 1), (0, 7, 1, 1), (5, 10, 0, 1), (7, 12, 0, 1),
                       (7, 14, 1, 1), (12, 17, 0, 1), (14, 19, 0, 1)], dtype=sc._EVENT)
    rows, ids = sc._select(events, 19)
    assert rows["start"].tolist() == [0, 0, 7, 7, 14]
    assert ids.tolist() == [0, 0, 1, 1, 2]
    # An unavailable later end must not affect the earlier vintage.
    rows, ids = sc._select(events, 12)
    assert rows["end"].tolist() == [5, 7, 12] and ids.tolist() == [0, 0, 1]


def test_stale_pool_never_uses_subsequent_peer_data():
    older, later = walk(), walk(1100, seed=sc.SEED+1)
    labels = {"older": "rates", "later": "rates"}
    kwargs = dict(classes=labels, as_of=after(later), sessions_behind={"older": len(later)-len(older), "later": 0})
    full = sc.build_context({"older": older, "later": later}, **kwargs)
    cut = sc.build_context({"older": older, "later": later.iloc[:len(older)]}, **kwargs)
    key = "rates@" + older.index[-1].date().isoformat()
    assert full["pools"][key] == cut["pools"][key]
    assert len(full["pools"]) == 2 and full["pools"][key]["sessions_behind"] > 0


def test_suppression_counts_dates_not_correlated_assets():
    clusters = [(5*i, 5*(i+1), a, (-1)**a) for i in range(40) for a in range(3)]
    events = {k: np.array(clusters, dtype=sc._EVENT) for k in sc.GRID}
    cells = sc._cells(events, 5*39, {})
    for cell in cells:
        assert cell["n"] == 39 and cell["n_moves"] == 3*39 and cell["n_assets"] == 3
        assert cell["status"] == "too few"
        for field in ("median_atr", "p25_atr", "p75_atr", "hit_pct", "median_ci90_atr", "hit_ci90_pct"):
            assert field not in cell
    cells = sc._cells(events, 5*40, {})
    assert all(c["n"] == 40 and c["status"] == "ok" for c in cells)


@pytest.mark.parametrize("direction", [-1, 1])
def test_weighted_distribution_and_seeded_bootstrap_against_expanded_sample(direction):
    rng = np.random.default_rng(sc.SEED)
    clusters = [rng.integers(-5, 6, size=i % 4 + 1) for i in range(45)]
    moves = np.concatenate(clusters).astype(float)
    ids = np.repeat(np.arange(len(clusters)), list(map(len, clusters)))
    got = sc._estimates(moves, ids, direction)
    common = math.lcm(*(len(c) for c in clusters))
    equal = np.stack([np.tile(c, common//len(c)) for c in clusters])
    expected = np.quantile(equal, [0.25, 0.5, 0.75], method="averaged_inverted_cdf")
    np.testing.assert_allclose([got["p25_atr"], got["median_atr"], got["p75_atr"]], expected)
    assert got["hit_pct"] == round(float(np.mean(equal * direction > 0)) * 100, 6)
    bootstrap = []
    rng = np.random.default_rng(sc.SEED)
    for _ in range(1000):
        starts = rng.integers(len(equal), size=math.ceil(len(equal)/5))
        indices = [(i+k) % len(equal) for i in starts for k in range(5)][:len(equal)]
        sample = equal[indices]
        bootstrap.append((np.median(sample), 100*np.mean(sample*direction > 0)))
    ci = np.quantile(bootstrap, [0.05, 0.95], axis=0).round(6)
    assert got["median_ci90_atr"] == ci[:, 0].tolist()
    assert got["hit_ci90_pct"] == ci[:, 1].tolist()


def test_future_duplicate_reversed_dates_and_invalid_rows_fail_closed():
    f = walk()
    kwargs = dict(classes={"A": "equities"}, as_of=after(f))
    for bad in [f.iloc[::-1], pd.concat([f, f.iloc[-1:]]), f.tz_localize("UTC"), f.shift(3, freq="D")]:
        with pytest.raises(ValueError, match="session index"):
            sc.build_context({"A": bad}, **kwargs)
    with pytest.raises(ValueError, match="non-finite"):
        sc.build_context({"A": f.assign(close=np.inf)}, **kwargs)
    with pytest.raises(ValueError, match="reversed extremes"):
        sc.build_context({"A": f.assign(high=f.low, low=f.high)}, **kwargs)
    with pytest.raises(ValueError, match="Missing context class"):
        sc.build_context({"other": f}, **kwargs)
    with pytest.raises(ValueError, match="timezone"):
        sc.build_context({"A": f}, kwargs["classes"], f.index[-1].isoformat())


def test_full_release_reuses_native_yield_and_writes_only_the_grid(tmp_path):
    from scripts.trendlabels import desk, ta_metrics as m, ta_summary as ta

    name = "UST10Y"
    frame = walk(840, close_only=True)
    frame["close"] = (frame.close - frame.close.min() + 1) / 7
    frame["low"] = frame["high"] = np.nan
    bars = m.tl_bars(frame)
    stamp = (frame.index[-1] + pd.Timedelta(hours=23)).tz_localize("UTC")
    spec = next(a for a in tl.ASSETS if a["id"] == name)
    row = tl.make_row(spec, bars, "synthetic", None, stamp)
    labels = dict(rows=[row], generated_utc=stamp.isoformat(), run_date=stamp.date().isoformat(),
                  version=tl.VERSION, n_rows=1, n_assets=1, n_stale=0, errors={}, reversals=[])
    p = ta.Panel(labels, {name: 100 * frame}, {name: "rates"}, {name: "tl1"}, {}, native={name: bars})
    desk.publish(tmp_path, p)
    doc = json.loads((tmp_path / "ta_summary.json").read_text())
    payload = json.loads((tmp_path / doc["context"]["file"]).read_text())
    ta.guard(payload)
    assert payload["as_of"] == doc["as_of"]
    assert payload["definitions_sha256"] == doc["context"]["definitions_sha256"] == sc.DEFINITIONS_SHA256
    actual, = payload["rows"]
    assert actual["last_bar_date"] == row["last_date"] and actual["short"] == p.states[name][-1]["short"]
    assert len(actual["cells"]) == len(payload["pools"][actual["pool_key"]]["cells"]) == 12
    assert actual["cells"] == payload["pools"][actual["pool_key"]]["cells"]
    assert (p.frames[name].close == frame.close * 100).all()


def test_context_rejects_early_fx_and_malformed_native_state():
    frame = walk()
    start = frame.index[-1].tz_localize(tl.NY)
    args = {"frames": {"EURUSD": frame}, "classes": {"EURUSD": "g10_fx"}}
    with pytest.raises(ValueError, match="unfinished FX roll"):
        sc.build_context(**args, as_of=start.replace(hour=16, minute=59).isoformat())
    kwargs = {**args, "as_of": start.replace(hour=17).isoformat()}
    history, _ = tl.compute(dict(id="EURUSD", cls="fx"), [
        (d.date(), c, h, l) for d, c, h, l in frame[["close", "high", "low"]].itertuples(name=None)])
    history[-1]["ma20"] = np.nan
    with pytest.raises(ValueError, match="TL1 rows"):
        sc.build_context(**kwargs, states={"EURUSD": history})
    frame.iloc[-1, frame.columns.get_loc("high")] = frame.close.iloc[-1] - .1
    with pytest.raises(ValueError, match="outside extremes"):
        sc.build_context(**kwargs)
