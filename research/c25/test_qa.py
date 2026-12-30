"""Post-freeze regressions for the standalone ECB clock and report wording."""
import numpy as np
import pandas as pd

from supplement import ecb_check


def test_reference_standalone_has_publication_clock(monkeypatch):
    import fx
    dates = pd.bdate_range("2018-04-03", periods=390)
    codes = "INR IDR MYR PHP KRW SGD THB BRL MXN ZAR NOK SEK".split()
    increments = np.where(np.arange(len(dates)) % 14, .15, -2.)
    rates = pd.DataFrame({m: 100. + increments.cumsum() for m in codes}, index=dates)
    monkeypatch.setattr(fx, "Receipts", lambda offline: None)
    monkeypatch.setattr(fx, "official", lambda rx: (None, rates))
    result = ecb_check()
    assert set(result.group) == set(codes) | {"managed", "free"}
    assert result.cost.gt(0).all()
    assert set(result.h) == {1, 2, 5, 10}
    assert result[result.group.eq("managed")].eval("n == 7 * dates").all()
    assert result[result.group.eq("free")].eval("n == 5 * dates").all()


def test_sign_disagreement_is_distinct_from_missing_the_cut():
    from types import SimpleNamespace
    from scoring import explain
    t = SimpleNamespace(test="same_1", grade="C", passes=False, holds=True, beats=False,
                        early=-.02, late=-.03, effect_early=.01, dates_early=200,
                        dates_late=150, q_early=.05)
    assert "clears the cut" in explain(t)
    assert "of +1.00pp does not support the early direction" in explain(t)
    t.q_early = .15
    assert "misses the cut" in explain(t)
    t.early = t.effect = np.nan
    assert "No matching ordinary outcome" in explain(t)
