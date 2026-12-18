"""The aggregate null keeps exact signal signs and draws and counts each daily start once."""
import numpy as np
import pandas as pd
import pytest

from . import combo_shuffle as s


def test_reference_splits_one_unit_per_start():
    daily = s.Reference(np.array([0, 0, 1, 1, 1]), np.array([1., 3., 10., 22., np.nan]))
    # Three times as many calls in year 0 leave its calendar weight unchanged.
    n, q = daily.quartiles(np.array([0, 0, 0, 1]), np.array([1, 1, 1, -1]))
    assert n == 4
    np.testing.assert_allclose(q, np.quantile([1., 3., -10., -22.], [.25, .5, .75]))
    # With balanced sides each half-start weighs 0.5. The midpoint ranks
    # for the quartiles are 1.25, 2.0 and 2.75 units of cumulative mass.
    n, q = daily.quartiles(np.array([0, 0, 1, 1]), np.array([-1, 1, 1, -1]))
    assert n == 4
    np.testing.assert_allclose(q, [-3., 0., 3.])
    # One year with three long calls and one short gives weights 1/4, 1/4,
    # 3/4, 3/4 on -3, -1, 1, 3. Reversing the calls mirrors the reference.
    for direction in (1, -1):
        n, q = daily.quartiles(np.zeros(4, int), direction * np.array([1, 1, 1, -1]))
        assert n == 2
        np.testing.assert_allclose(q, direction * np.array([.5, 4/3, 2.])[::direction])
    missing = s.Reference(np.array([0, 1]), np.array([1., np.nan]))
    with pytest.raises(ValueError, match="Missing daily reference"):
        missing.quartiles(np.array([1]), np.array([1]))


def test_common_displacement_thresholds_and_chronological_ties():
    obs = s.observed(np.array([1., 2., 3., 4., 7.]), np.array([1, 2, 2, 2, 3]))
    assert obs["first_n"] == 1 and obs["second_median"] == 3.5
    bounds = np.tile([-1., 0., 1.], (3, 1))
    stats = [s.observed(np.full(20, 2.), np.arange(20)) for _ in range(3)]
    trial = np.zeros((500, 3))
    trial[:25] = -2.  # Equally distant reversals count as ties, never wins.
    out = s.classify(stats, bounds, trial)
    assert out["consistent"] == "continuation" and out["shuffle_pct"] == 95
    assert out["null_consistent"] == out["null_as_strong"] == 25
    assert out["assessment"] == "chance level"
    trial[24] = [-3., 3., 3.]  # Mixed sign has zero common displacement.
    out = s.classify(stats, bounds, trial)
    assert out["shuffle_pct"] == 95.2 and out["shuffle5_pct"] == 95
    assert out["assessment"] == "worth a look"
    stats[2]["second_median"] = 0.
    assert s.classify(stats, bounds, trial)["assessment"] == "chance level"


def test_selections_distinguish_count_cancellation_and_attention():
    post = pd.DataFrame(dict(signal75=["agree", "disagree", "one_signed"]), index=[7, 8, 12])
    rows = pd.DataFrame(dict(score=[80, 90, 60], signed_score=[80, -5, -40], direction=[1, -1, -1]),
                        index=post.index)
    methods = dict.fromkeys(s.METHODS, rows)
    methods["count"] = rows.assign(score=[2, 2, 1], signed_score=[2, 0, -1], direction=[1, 0, -1])
    masks = {(name, key): side.tolist() for name, key, side in s.cohorts(post, methods)}
    assert masks["equal", "score75"] == [1, -1, 0]
    assert masks["equal", "net75"] == masks["count", "common75"] == [1, 0, 0]
    assert masks["equal", "common"] == [1, 0, -1]
    assert masks["equal", "disagree75"] == [0, -1, 0]
    assert masks["count", "disagree75"] == [0, 0, 0]


def test_shared_tickets_horizon_masks_and_sample_identity(tmp_path):
    post = pd.DataFrame({"entry_date": pd.date_range("2020-01-01", periods=4).strftime("%Y-%m-%d"),
                         "sd60": 1.}, index=[10, 20, 30, 40])
    side = np.array([1, -1, 1, -1])
    for h in s.HORIZONS:
        post[f"r{h}"] = 2. * np.sqrt(h) * side
    post.loc[40, "r10"] = np.nan
    ticket = np.zeros(4, dtype=s.TICKET)
    ticket["contract"], ticket["day"], ticket["depth"] = [10, 10, 30, 30], s.days(post.entry_date), [3, 3, 3, 2]
    ticket.tofile(tmp_path / "tickets.bin")
    pd.DataFrame(dict(event=post.index, contract=ticket["contract"])).to_csv(
        tmp_path / "contract_index.csv", index=False)
    daily = np.zeros(4, dtype=s.DAILY)
    daily["contract"], daily["day"] = ticket["contract"], ticket["day"]
    daily["paths"][:, :, 0] = np.array([3., 1., 4., 5.])[:, None]
    daily.tofile(tmp_path / "daily.bin")
    draws = np.tile(np.array([[0, 1], [1, 0], [2, 3], [3, 2]], dtype="<u4"), (1, 250))
    draws.tofile(tmp_path / "draws.bin")
    # Alternating permutations yield signed 5d medians of +1 and -1.
    result = s.replay(tmp_path, post, [("equal", "own", side), ("count", "agree75", side)])
    assert result.sample_id.tolist() == [1, 1]
    assert result.n5.tolist() == [4, 4] and result.n10.tolist() == [3, 3]
    assert result.median5.iloc[0] == 2. and result.base_median5.iloc[0] == 0.
    assert result.beats5.iloc[0] == s.DRAWS
    assert result.consistent.iloc[0] == "thin" and result.assessment.iloc[0] == "chance level"
    # A mismatched existing summary must never inherit the replay's percentile.
    expected = pd.DataFrame([dict(h=h, **{k: result.iloc[0][f"{k}{h}"] for k in s.STATS})
                             for h in s.HORIZONS])
    expected.assign(method="equal", selection="own").to_csv(tmp_path / "matched.csv", index=False)
    expected.assign(method="count", field="signal75", level="agree").to_csv(tmp_path / "agreement.csv", index=False)
    s.reconcile(result, tmp_path)
    with pytest.raises(ValueError, match="Mismatch"):
        s.reconcile(result.assign(n5=100), tmp_path)
    daily["paths"][0, 2, 0] = np.nan
    daily.tofile(tmp_path / "daily.bin")
    with pytest.raises(ValueError, match="Truncated"):
        s.replay(tmp_path, post, [("equal", "own", side)])
    draws[0, 2] = 3
    draws.tofile(tmp_path / "draws.bin")
    with pytest.raises(ValueError, match="contract-year"):
        s.calendars(tmp_path, post)
