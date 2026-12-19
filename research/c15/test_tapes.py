"""Offline receipt checks. C13 maps and clocks must stay fixed across vendor vintages."""
from types import SimpleNamespace

import pandas as pd
import pytest

from research.c15 import tapes


def _sample():
    index = pd.bdate_range("2024-01-02", periods=3)
    ctx = SimpleNamespace(prices={"x": pd.Series([1., 3., 2.], index=index)},
                          sources={"x": "synthetic"}, units={"x": "%"})
    rows = pd.DataFrame([dict(outcome="x", source="synthetic", unit="%", n=1, date_matched=1,
                              risk_matched=1, c13_first="2024-01-02", first="2024-01-02",
                              c13_last="2024-01-04", last="2024-01-04", sessions=3, c13_sessions=3)])
    return ctx, rows


def test_equal_summary_counts_do_not_imply_unchanged_quotes():
    ctx, rows = _sample()
    before = tapes.compare(ctx, rows, rows)
    ctx.prices["x"].iloc[0] += 1.
    after = tapes.compare(ctx, rows, rows)
    assert after.same_audit_as_c14.all()
    assert before.tape_sha256[0] != after.tape_sha256[0]
    assert not tapes.compare(ctx, rows, rows.assign(risk_matched=0)).same_audit_as_c14.any()
    del ctx.prices["x"]
    absent = tapes.compare(ctx, rows.assign(sessions=0, date_matched=0, risk_matched=0), rows)
    assert absent.tape_sha256.isna().all() and not absent.same_audit_as_c14.any()


def test_no_substitutions_or_lookahead():
    ctx, rows = _sample()
    with pytest.raises(ValueError, match="mapping"):
        tapes.compare(ctx, rows, rows.assign(n=2))
    ctx.units["x"] = "bp"
    with pytest.raises(ValueError, match="unit"):
        tapes.compare(ctx, rows, rows)
    ctx.units["x"] = "%"
    ctx.prices["x"].index += pd.Timedelta(days=1)
    with pytest.raises(ValueError, match="date range"):
        tapes.compare(ctx, rows, rows)


def test_controls_count_every_market_year_once_and_only_at_measurable_horizons(tmp_path):
    import numpy as np
    from research.c15.controls import DAILY

    # A missing contract between two active ones must leave no phantom rows.
    meta = pd.DataFrame({"contract": [1, 2, 3], "n2": [3, 0, 1], "n5": [2, 0, 1], "n10": [1, 0, 1]})
    meta.to_csv(tmp_path / "contracts.csv", index=False)
    daily = np.zeros(4, dtype=DAILY)
    daily["contract"] = [1, 1, 1, 3]
    daily["day"] = [1, 2, 3, 1]
    daily["paths"][:, :, 0] = [[0., 3., 1.], [-1., -1., np.nan], [2., np.nan, np.nan], [9., 7., -4.]]
    daily.tofile(tmp_path / "daily.bin")
    offsets, values = tapes.endpoints(tmp_path)
    events = pd.DataFrame({"cell": 4, "contract": [1, 1, 3], "r2": 0., "r5": [0., 1., np.nan],
                           "r10": [0., np.nan, np.nan]})
    results = tapes.controls_for(events, offsets, values)
    assert results.contracts.tolist() == [2, 1, 1]
    assert results.n.tolist() == [4, 2, 1]
    assert results.up.tolist() == [2, 1, 1]
    assert results.down.tolist() == [1, 1, 0]
    assert results["median"].tolist() == [1., 1., 1.]
    assert results.q25.tolist() == [-.25, 0., 1.]
    daily["day"][1] = 1
    daily.tofile(tmp_path / "daily.bin")
    with pytest.raises(ValueError, match="unordered"):
        tapes.endpoints(tmp_path)
    daily["day"][1] = 2
    daily["contract"][3] = 2
    daily.tofile(tmp_path / "daily.bin")
    with pytest.raises(ValueError, match="Misaligned"):
        tapes.endpoints(tmp_path)
    daily[:3].tofile(tmp_path / "daily.bin")
    with pytest.raises(ValueError, match="length"):
        tapes.endpoints(tmp_path)


def test_archive_pairing_includes_sub_60_and_separates_c14_changes(tmp_path, monkeypatch):
    import numpy as np

    c13, c14 = tmp_path / "c13", tmp_path / "c14"
    c13.mkdir()
    c14.mkdir()
    # C13 cell 1 has two represented contracts. Only the second event was a change.
    events = pd.DataFrame(dict(event=[1, 2, 3], cell=[1, 1, 2], r2=1., r5=np.nan, r10=np.nan))
    events.iloc[:2].to_csv(c13 / "events.csv", index=False)
    events.iloc[2:].to_csv(c14 / "changes.csv", index=False)
    events.loc[1:, ["event", "cell"]].to_csv(c14 / "tags.csv.gz", index=False)
    events[["event"]].assign(contract=[1, 2, 2]).to_csv(tmp_path / "contract_index.csv", index=False)
    archived = pd.DataFrame(dict(cell=[1, 2], h=2, n=1, up=1, down=0, q25=2., median=2., q75=2.))
    archived.to_csv(c14 / "baseline.csv.gz", index=False)
    historical = archived.iloc[:1].assign(n=2, up=2, q25=1.25, median=1.5, q75=1.75)
    historical.rename(columns={k: "base_" + k for k in tapes.CONTROL}).to_csv(c13 / "forward_table.csv",
                                                                            index=False)
    monkeypatch.setattr(tapes, "endpoints", lambda _: (np.array([0, 1, 2]), np.array([[1.], [2.]])))
    result = tapes.reconcile(tmp_path, c13, c14)
    assert result.matches.all()
    assert result.edition.tolist() == ["C13", "C14", "C14"]
    assert result.n.tolist() == [2, 1, 1]
    archived.assign(q25=2.5).to_csv(c14 / "baseline.csv.gz", index=False)
    assert tapes.reconcile(tmp_path, c13, c14).matches.tolist() == [True, False, False]


def test_replaying_daily_quartiles_changes_only_the_crossed_labels(tmp_path):
    c13, c14 = tmp_path / "c13", tmp_path / "c14"
    c13.mkdir()
    frame = pd.DataFrame(dict(cell=3, h=[2, 5, 10], n=21, direction=-1, median=-.75, read="nothing"))
    frame.to_csv(c13 / "forward_table.csv", index=False)
    for mode in ("inclusive", "exact"):
        (c14 / mode).mkdir(parents=True)
        directional = pd.DataFrame([dict(cell=3, direction=-1, with_read="nothing", with_n2=22,
                                         with_n5=22, with_n10=21, with_median2=-.75,
                                         with_median5=-.75, with_median10=-.75)])
        directional.to_csv(c14 / mode / "directional.csv", index=False)
    cells = pd.concat([frame.assign(edition=ed) for ed in ("C13", "C14")])
    cells = cells.assign(q25_archive=-1., q75_archive=1., q25=-1., q75=1.)
    cells.loc[cells.h.eq(5), "q25"] = -.7
    assert tapes.sensitivity(cells, c13, c14) == {
        "C13": (1, 3), "C14 inclusive": (1, 1), "C14 exact": (1, 1)}
    with pytest.raises(ValueError, match="archived classifications"):
        tapes.sensitivity(cells.assign(q25_archive=-.7), c13, c14)
