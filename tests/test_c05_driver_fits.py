"""Additive Drivers contract. All inputs are generated and dimensionless."""
import json

import numpy as np
import pandas as pd
import pytest

from drivers_live import audit, build, laggard


def sample():
    rng = np.random.default_rng(20261215)
    idx = pd.bdate_range(build.FX_NATIVE_FROM, periods=build.LONG + 12)
    return pd.DataFrame(rng.normal(size=(len(idx), 4)), columns=["GBPUSD", "US2Y", "SPX", "BRENT"], index=idx)


def test_dated_slopes_use_only_previous_window():
    ch = sample()
    actual = build.prior_fits(ch)
    assert len(actual) == 5
    for day, b in actual.items():
        window = ch.loc[:day].tail(build.LONG)
        # Independent slopes from demeaned normal equations, ignoring intercept.
        x = (window - window.mean()).to_numpy()
        expect = np.linalg.solve(x[:, 1:].T @ x[:, 1:], x[:, 1:].T @ x[:, 0])
        np.testing.assert_allclose(b, expect, rtol=0, atol=1e-8)
    ch.iloc[-1] *= 100
    assert build.prior_fits(ch) == actual
    assert max(actual) < ch.index[-1].date().isoformat()


def test_no_proxy_return_or_singular_slopes(monkeypatch):
    ch = sample()
    monkeypatch.setattr(build, "FX_NATIVE_FROM", ch.index[-build.LONG - 1].date())
    assert build.prior_fits(ch) == {}
    ch = sample()
    ch["BRENT"] = ch["SPX"]
    assert build.prior_fits(ch) == {}
    with pytest.raises(ValueError, match="hourly"):
        build.completed_daily_series({}, "GBPUSD", build.NOW)


def test_history_cutoff_preserves_laggard_dispersion():
    s = pd.Series(np.arange(laggard.FIT + 20, dtype=float))
    s.iloc[-5] = np.nan
    n, m, sd = laggard.residual_stats(s)
    assert (n, m, sd) == (laggard.FIT - 1, s.tail(laggard.FIT).mean(), s.tail(laggard.FIT).std())


def test_added_slope_arrays_bounded_and_typed(tmp_path):
    ch = sample()
    day = ch.index[-1].date().isoformat()
    model = dict(to=day, drivers=list(ch.columns[1:]), parts=[], r2_spark=[], prior_fits=build.prior_fits(ch))
    doc = dict(schema=1, as_of=day, windows={}, dollar=dict(rates=[], risk={}, regime=dict(bits=[]),
               cftc=dict(lev=None, am=None)), targets=[dict(key="GBPUSD", model=model, moves={}, drivers=[])],
               failures=["CFTC: test"])
    path = tmp_path / "drivers.json"

    def check():
        path.write_text(json.dumps(doc))
        return audit.audit(path)

    assert check() == 1
    model["fit_first"] = day
    with pytest.raises(ValueError):
        check()
    model["fit_first"] = ch.index[-build.LONG-1].date().isoformat()
    assert check() == 1
    for bad in ({"close": [1]}, {day: [1, 2, 3]}, {min(build.prior_fits(ch)): [1, 2, True]},
                {min(build.prior_fits(ch)): [1, 2]}, list(range(7))):
        model["prior_fits"] = bad
        with pytest.raises(ValueError):
            check()
    del model["prior_fits"]
    assert check() == 1
