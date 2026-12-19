"""Synthetic, rebased tapes. No network or observations in fixtures."""
from __future__ import annotations

from base64 import b64decode
from hashlib import sha256
import json

import numpy as np
import pandas as pd
import pytest

from analogs import packed, paths, publish, regimes
from tests.test_analogs_builder import make_edition, write


def _book(s):
    units = {s.name: "bp" if s.name == "US10Y" else "%"}
    return packed.compact(paths.daily(s.to_frame(), units), s)


def _tapes():
    rng = np.random.default_rng(20261219)
    ix = pd.bdate_range("2020-01-02", "2025-01-31")
    return {symbol: pd.Series(rng.uniform(1, 2, size=len(ix)), name=symbol, index=ix)
            for symbol in regimes.AXES}


def test_pre_session_strict_prefix_and_independent_terciles():
    tapes = _tapes()
    books = {sym: _book(s) for sym, s in tapes.items()}
    cal = regimes.calendar(books, "2025-02-03")
    days = regimes.by_date(cal)
    assert set(cal) == {"first", "through", "observed", "codes"}
    assert 0 < len(b64decode(cal["codes"])) < 3000
    assert days["2021-02-01"] == (0, 0)  # short reference, even if the prefix has a trend
    # A Monday uses Friday's close and a full, strictly earlier sample.
    for axis, (symbol, s) in enumerate(tapes.items()):
        x = s.reindex(regimes._sessions(symbol, s.index[0], s.index[-1]))
        if symbol == "US10Y":
            x = x.diff().rolling(21).std()
        for i in range(len(x)-180, len(x), 5):
            obs = x.index[i]
            prev = x[(x.index >= obs - pd.DateOffset(years=3)) & (x.index < obs)].dropna()
            lo, hi = np.quantile(prev, [1/3, 2/3])
            true = 1 if x.iloc[i] < lo else 3 if x.iloc[i] > hi else 2
            assert days[str((obs+pd.Timedelta(days=1)).date())][axis] == true
    assert days["2025-02-03"] == days["2025-02-01"]
    code = b64decode(cal["codes"])[-1]
    assert (code % 16 - 1) % 4 == (code//16 - 1) % 4 == 2  # Friday age 3
    # Rebase to wildly different final levels and alter the case session too.
    cut = "2024-10-04"
    for s in tapes.values():
        s.loc[cut:] *= 1.7
    changed = regimes.calendar({sym: _book(s) for sym, s in tapes.items()}, cal["through"])
    after = regimes.by_date(changed)
    assert all(v == after[d] for d, v in days.items() if d <= cut)
    assert any(v != after[d] for d, v in days.items() if d > cut)


def test_missing_prior_close_is_unknown_and_rv_needs_21_fresh_changes():
    tapes = _tapes()
    # No 10y yield on a scheduled session. VIX remains classified.
    y = tapes["US10Y"].drop(pd.Timestamp("2024-10-09"))
    cal = regimes.calendar({"US10Y": _book(y), "VIX": _book(tapes["VIX"])}, "2025-02-04")
    days = regimes.by_date(cal)
    assert days["2024-10-10"][0] and not days["2024-10-10"][1]
    dates = regimes._sessions("US10Y", y.index[0], y.index[-1])
    restart = dates.searchsorted(pd.Timestamp("2024-10-10"))
    for close in dates[restart:restart+21]:
        assert not days[str((close+pd.Timedelta(days=1)).date())][1]
    assert days[str((dates[restart+21]+pd.Timedelta(days=1)).date())][1]
    assert days["2025-02-04"] == (0, 0)  # current Monday missing
    assert regimes.calendar({}, "2025-02-04") is None
    with pytest.raises(ValueError, match="units"):
        regimes.calendar({"VIX": _book(y)}, "2025-02-04")


def test_tercile_thresholds_exclude_test_and_ties_are_mid():
    dates = pd.bdate_range("2020-01-01", periods=900)
    s = pd.Series(1., index=dates)
    assert regimes.terciles(s, "VIX").iloc[-1] == 2
    assert regimes.terciles(s, "US10Y").iloc[-1] == 2
    s.iloc[-1] = 0.5
    assert regimes.terciles(s, "VIX").iloc[-1] == 1
    assert regimes.terciles(s, "US10Y").iloc[-1] == 3
    # Exactly 660 prior observations are required despite elapsed time.
    s.iloc[-660:-1] = np.nan
    assert not regimes.terciles(s, "VIX").iloc[-1]


def test_verified_edition_and_basket_context_recomputed_on_corruption(tmp_path):
    files = make_edition()
    write(tmp_path, files)
    idx = json.loads(files["index.json"])
    c = idx["analog_context"]["regimes"]
    assert c["n"] == 5 and len(c["split"]) == 12 and c["day"] <= idx["as_of"]
    for field, msg in (("calendar", "Regime clock"), ("counts", "digest context")):
        idx = json.loads(files["index.json"])
        if field == "calendar":
            idx["regimes"]["codes"] = "!!!!"
        else:
            idx["analog_context"]["regimes"]["split"][0] = c["n"]+1
        idx.pop("build_id")
        idx["build_id"] = sha256(publish.encode(idx)).hexdigest()[:24]
        (tmp_path / "index.json").write_bytes(publish.encode(idx))
        with pytest.raises(ValueError, match=msg):
            publish.verify(tmp_path)


def test_native_excursions_follow_full_close_path_on_both_units():
    rng = np.random.default_rng(20261219)
    t = pd.bdate_range(end="2025-12-31", periods=820)
    frame = pd.DataFrame({"SPX": np.exp(rng.normal(0, .02, len(t)).cumsum()),
                          "US10Y": rng.normal(0, 3, len(t)).cumsum()}, index=t)
    book = paths.daily(frame, {"SPX": "%", "US10Y": "bp"})
    seen = set()
    for key, trace in book["traces"].items():
        for symbol, leg in zip(frame, trace["legs"]):
            for horizon, (lo, hi) in leg["extrema"].items():
                i, h = int(key), int(horizon)
                x = frame[symbol].iloc[i:i+h+1].to_numpy()
                path = x - x[0]
                if symbol == "SPX":
                    path *= 100/abs(x[0])
                assert lo[0] == np.argmin(path) and hi[0] == np.argmax(path)
                assert lo[1] == pytest.approx(path.min(), abs=.000000501)
                assert hi[1] == pytest.approx(path.max(), abs=.000000501)
                seen.add((symbol, h))
    assert seen == {(symbol, h) for symbol in frame for h in paths.HORIZONS}


def test_public_verification_catches_relabelled_excursion():
    files = make_edition()
    row = next(r for r in json.loads(files["index.json"])["universe"] if r["symbol"] == "BASKET")
    book = json.loads(files["assets/BASKET.json"])["data"]
    trace = next(r for r in book["traces"].values() if r["legs"][0]["extrema"])
    trace["legs"][0]["extrema"]["20"][0][0] = 21
    with pytest.raises(ValueError, match="Excursion"):
        publish.check_book(row, book)
