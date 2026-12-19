"""B10. Moving the yield origin cannot change a bp contract or its sample."""
import numpy as np
import pandas as pd
import pytest

from hybrid import evolving, scanner, verify_statistics, verify_a44

SEED = 20261219


def test_zero_inclusive_targets_and_independent_audits():
    levels = np.array([0., .25, 0., -.5, 0.])
    targets = scanner._targets(levels, 1, True, np.zeros(len(levels)))
    assert targets.tolist() == [.5, .25, .5, .25]
    assert verify_statistics.changes(levels, 1, True) == [.25, -.25, -.5, .5]
    dates = pd.bdate_range(end=str(SEED), periods=len(levels))
    rates = pd.Series(levels, index=dates)
    aa, bb, *_ = verify_a44.get_windows(rates, -rates, 1, dates[-1], "bp", "bp", 1, -1, 25, 25, "full")
    assert aa.tolist() == bb.tolist() == [1., 0., 0., 1.]
    assert verify_statistics.changes([0., 100.], 1, False) == [None]


@pytest.mark.parametrize("other_rate", [True, False])
def test_scanner_and_evolving_translation_invariance(tmp_path, monkeypatch, other_rate):
    rng = np.random.default_rng(SEED)
    ds = pd.bdate_range(end=str(SEED), periods=811)
    asof = str(ds[-1].date())
    a, b = "JP10Y", ("US2Y" if other_rate else "SPX")
    rates = rng.integers(-4, 5, (2, len(ds))) / 8.
    rates[:, ::5] = 0.  # including the latest observation
    price = 100 + rng.integers(-12, 13, len(ds))
    price[::19] = 0

    def run(offset):
        inputs = []
        for name, v, unit in [(a, rates[0]+offset, "bp"),
                              (b, rates[1]+offset if other_rate else price, "bp" if other_rate else "%")]:
            pd.DataFrame({"date": ds, "close": v}).to_csv(tmp_path/(name+".csv"), index=False)
            inputs.append(dict(symbol=name, unit=unit, asset_class="rates" if unit=="bp" else "equity"))
        meta, pack, _, recent = scanner._setup(tmp_path, inputs, asof)
        out = {}
        for x, y in [(a, b), (b, a)]:
            rows = scanner._pair_rows(pack[x], pack[y], recent, 0, scanner._kernel())
            for side in rows:
                assert side
                for row in side:
                    d = dict(zip(scanner.COLS, row))
                    h = scanner.TENORS[d["ti"]]
                    n = len(ds)-h if other_rate else np.count_nonzero((price[:-h]!=0) & (price[h:]!=0))
                    assert d["n"] == n
            out[x] = rows
        cutoffs = np.array([evolving._day(scanner.START)] +
                           [evolving._day(ds[-1]-pd.DateOffset(months=k)) for k in evolving.MONTH_SPANS[1:]], dtype=np.int32)
        monkeypatch.setattr(evolving, "CTX", dict(assets=pack, meta=meta, as_of=asof, endday=evolving._day(asof),
                            ci={a:{b:0}, b:{a:0}}, cutoffs=cutoffs, months=evolving._month_bounds(asof)))
        cells, chart = evolving._fresh(a, b)
        assert len(cells) == 4 and chart
        return {**out, **cells, "chart": chart}

    control, actual = run(3), run(0)
    assert actual.keys() == control.keys()
    for key in control:
        np.testing.assert_allclose(np.asarray(actual[key], float), np.asarray(control[key], float),
                                   rtol=0, atol=1e-10, equal_nan=True)
