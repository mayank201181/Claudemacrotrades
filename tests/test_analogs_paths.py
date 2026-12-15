"""Internal consistency of historical matches on generated paths."""
from base64 import b64decode
import json

import numpy as np
import pandas as pd
import pytest

from analogs import paths, publish


def bars(n=1250):
    g = np.random.default_rng(20261215)
    t = pd.bdate_range(end=pd.Timestamp(str(20261215)), periods=n)
    return pd.DataFrame({"SPX": np.exp(g.normal(0, .01, n).cumsum()),
                         "US10Y": g.normal(0, 4, n).cumsum()}, index=t)


UNITS = {"SPX": "%", "US10Y": "bp"}


def test_ranking_and_shared_dtw_clock():
    frame = bars(420)
    t = paths.Tape.make(frame, UNITS)
    w = 20
    d = t.distances([20, 60, 120])
    # Use forward-time recursion, independent of the reversed production search.
    def windows(i):
        q, r = frame.SPX, frame.US10Y
        prices = 100*(q.iloc[i-w:i+1]/q.iloc[i]-1)
        return np.column_stack((prices / (q.pct_change().iloc[i-59:i+1].std()*100),
                                (r.iloc[i-w:i+1]-r.iloc[i]) / r.diff().iloc[i-59:i+1].std()))

    a = windows(t.t)
    for j in (60, 137, 285):
        b = windows(j)
        vol = np.sqrt(np.mean((a-b)**2))
        shape = 1-np.mean([np.corrcoef(a[:, i], b[:, i])[0, 1] for i in (0,1)])
        costs = np.full((w+2, w+2), np.inf)
        costs[0, 0] = 0
        for i in range(1, w+2):
            for k in range(max(1, i-2), min(w+2, i+3)):
                costs[i,k] = np.sum((a[i-1]-b[k-1])**2) + min(
                    costs[i-1,k], costs[i,k-1], costs[i-1,k-1])
        dtw = np.sqrt(costs[-1,-1] / (2*(w+1)))
        np.testing.assert_allclose(d[w][j], [vol, shape, dtw], atol=1e-11)
    assert not np.isfinite(d[20][:60]).any()
    assert not np.isfinite(d[20][t.t-120:]).any()
    assert not np.isfinite(d[120][t.t-180:]).any()


def test_dated_endpoints_spacing_stable_top_five_and_native_signs():
    f = bars()
    view = paths.daily(f, UNITS)
    ix = publish.dates(view["dates"])
    np.testing.assert_array_equal(ix, f.index.to_numpy(dtype="datetime64[D]"))
    for w in paths.WINDOWS:
        for method in paths.METHODS:
            views = view["groups"][str(w)][method]
            for h in (60, 120, 250):
                refs = views[str(h)]["refs"]
                assert len(refs) == 5
                ids = sorted(i for i, _, _ in refs)
                assert min(np.diff(ids)) >= 60
                for i, distance, ext in refs:
                    assert distance >= 0 and ext >= h
                    assert i+ext < len(f)-1-max(60,w)
                    strip = view["traces"][str(i)]
                    for k, symbol in enumerate(f):
                        leg = strip["legs"][k]
                        expected = f[symbol].iloc[i+h]-f[symbol].iloc[i]
                        if k == 0:
                            expected *= 100 / f[symbol].iloc[i]
                        assert abs(leg["moves"][str(h)]-expected) <= 5.1e-7
                        y = np.frombuffer(b64decode(leg["data"]), "<i2")
                        assert y[strip["past"]] == 0
                        assert abs(y[strip["past"]+h]*leg["step"]-expected/leg["sigma"]) <= leg["step"]*.501
            if all(tail >= 250 for _,_,tail in views["60"]["refs"]):
                assert views["250"]["refs"] == views["60"]["refs"]
    assert json.dumps(view, allow_nan=False) == json.dumps(paths.daily(f, UNITS), allow_nan=False)


def test_gaps_no_fill_and_future_prices_cannot_move_distance():
    f = bars(700).drop(bars(700).index[250:280])
    t = paths.Tape.make(f, UNITS)
    distances = t.distances([60])[60]
    assert np.isinf(distances[190:310]).all()
    assert np.isfinite(distances[189]).all()
    f.iloc[160:190] *= 3
    changed = paths.Tape.make(f, UNITS).distances([60])[60]
    np.testing.assert_array_equal(distances[159], changed[159])
    assert paths.daily(f.drop(f.index[-81:-25]), UNITS) is None
    assert paths.daily(f*0, UNITS) is None


def test_confirmed_turn_and_early_ineligible_histories():
    f = bars(480)
    f.iloc[-11, 0] *= 1.5
    assert paths.Tape.make(f, UNITS).turn() == (10, "high")
    assert paths.daily(f, UNITS)["turn"] == 10
    f.iloc[-6, 0] *= 12
    assert paths.Tape.make(f, UNITS).turn()[0] != 5
    assert paths.daily(f.iloc[:120], UNITS) is None
    with pytest.raises(ValueError):
        paths.daily(f.iloc[::-1], UNITS)


def test_spx_projection_never_encodes_the_spread():
    f = bars()
    x = f[["US10Y"]].rename(columns={"US10Y":"USIG"}).iloc[:-1]
    v = paths.daily(x, {"USIG":"bp"}, spx=f.SPX)
    assert v["legs"] == ["SPX"] and v["kind"] is None
    assert all(d is None for g in v["groups"].values() for m in g.values()
               for opt in m.values() for _,d,_ in opt["refs"])
    assert str(publish.dates(v["dates"])[-1]) == x.index[-1].date().isoformat()
    assert v["traces"][str(len(x)-1)]["legs"][0]["sigma"] == pytest.approx(
        100*f.SPX.iloc[:-1].pct_change().tail(60).std())
