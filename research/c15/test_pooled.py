"""Small paired ledger with a switch of side and one missing data flag."""
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from . import pooled as p


def inputs():
    frame = pd.DataFrame(dict(
        source_event=[1, 2, 3, 4, 5], entry_date="2014-06-02", known_date=["2014-05-30"] * 4 + ["2014-06-02"],
        asset=["US5Y30Y", "UK10Y", "US10Y", "US5Y", "JP10Y"], signal="disagree", map=1,
        unit="bp", n_tabs=2, orientation=1, sd60=2, r2=2., r5=4., r10=-2.,
        band=["60-75", "60-75", "75-90", "<60", "60-75"], score=[70., 69., 80., 55., 65.],
        direction=-1, signed_score=-12., c1=1, c2=[1, -1, 1, 1, 1], c3=[1, 1, 0, 1, 1], c7=1))
    equal = frame.assign(metric="equal")
    equal.loc[0, ["direction", "signed_score", "c7"]] = [1, 4., 0]
    regime = pd.Series({"2014-05-30": "bottom", "2014-06-02": "middle"})
    return pd.concat([frame.assign(metric="positioning"), equal], ignore_index=True), regime


def test_match_public_date_and_path(capsys):
    inputs_frame, regime = inputs()
    result = p.overlap(inputs_frame, regime).sort_index()
    assert result.index.tolist() == [1, 2, 3]
    assert result.pm27.tolist() == [True, False, True]
    assert result.pm37.tolist() == [True, True, False]
    assert result.equal37.tolist() == [False, True, False]
    assert result.loc[1, "z5"] == pytest.approx(2/np.sqrt(5))
    p.attribution(result.assign(exit5="2014-06-09", exit10="2014-06-16"))
    report = capsys.readouterr().out
    assert "both 1 paths 1 dates" in report and "union 2 paths 1 dates" in report
    assert "37 5d/10d windows 1 1 PM only [1] Equal only [] shared 1" in report
    inputs_frame.loc[0, "r2"] += 1
    with pytest.raises(ValueError, match="different clocks"):
        p.overlap(inputs_frame, regime)


def test_original_trend_metric_and_replayed_schedule(tmp_path, monkeypatch):
    rows = p.overlap(*inputs())
    (tmp_path / "combo").mkdir()
    c13 = tmp_path / "c13"
    c13.mkdir()
    votes = pd.DataFrame({tab + "_event": [0, 0, 0] for tab in p.TABS})
    votes.assign(source_event=[1, 2, 3], trend_event=[101, 102, 0], cftc_event=[0, 0, 104]).to_csv(
        tmp_path / "combo/votes.csv.gz", index=False)
    pd.DataFrame(dict(event=[101, 102], cell=[11, 12])).to_csv(c13 / "events.csv", index=False)
    pd.DataFrame(dict(cell=[11, 12], h=2, tab="trend", metric=["momentum", "tm1"])).to_csv(
        c13 / "forward_table.csv", index=False)
    pd.DataFrame(dict(map=[1, 2], bank=["Fed", "BoE"], outcome="test")).to_csv(c13 / "mapping.csv", index=False)
    rows.loc[2, "map"] = 2
    monkeypatch.setattr(p.calendar_events, "load", lambda: {})
    tape = pd.Series([0, 1, 2, 3, 4, 4, 2, 1, 0, -1, -2], index=pd.bdate_range("2014-06-02", periods=11))
    monkeypatch.setattr(p.prices, "load", lambda work: SimpleNamespace(prices={"test": tape}))

    def calendar(market, cal, day, after):
        assert day < after
        return dict(meeting=("2014-06-05", market.bank),
                    data=("2014-06-06", "payrolls") if market.bank == "Fed" else None)

    monkeypatch.setattr(p.calendar_events, "events_for", calendar)
    result = p.annotate(tmp_path, rows, rows.index).sort_index()
    assert result.tm1.tolist() == [False, True, False] and result.cftc.tolist() == [False, False, True]
    assert result.loc[2, "meeting_name"] == "BoE" and pd.isna(result.loc[2, "data_date"])
    assert result.loc[2, "exit5"] == "2014-06-09" and p.windows(result, 10) == 1
    tape.iloc[5] = 11
    with pytest.raises(ValueError, match="Endpoint differs"):
        p.annotate(tmp_path, rows, rows.index)


def test_connected_windows_and_boundary():
    frame = pd.DataFrame(dict(entry_date=["2014-11-27", "2014-11-26", "2014-12-03", "2014-12-05"],
                              exit5=["2014-12-02", "2014-12-04", "2014-12-05", "2014-12-11"]))
    assert p.windows(frame, 5) == 2


def test_grid_reconciliation_including_thin_arms(tmp_path):
    path = tmp_path / "grid/pooled_multi"
    path.mkdir(parents=True)
    rows = p.overlap(*inputs()).assign(tm1=False, cftc=False)
    pd.DataFrame(dict(cut=[52], family="ratesvol", label="bottom")).to_csv(tmp_path / "cuts.csv", index=False)
    pd.DataFrame(dict(series=[300123], metric="positioning", signal="any_mix", band="60-75", unit="bp",
                      direction=-1, tab="combined", part="pooled_multi")).to_csv(tmp_path / "cells.csv", index=False)
    pd.DataFrame([{"series": 300123, "cut": 52, "i2+7": 2, "i3+7": 4}]).to_csv(path / "keys.csv.gz", index=False)
    arms = pd.DataFrame(dict(series=300123, cut=52, arm=arm, h=h, n=n, dates=1, read="thin",
                             median=rows.at[1, f"z{h}"]) for arm, n in [(2, 1), (4, 2)] for h in p.HORIZONS)
    arms.to_csv(path / "arms.csv.gz", index=False)
    pd.DataFrame(dict(series=300123, cut=52, h=list(p.HORIZONS), q75=.5)).to_csv(path / "base.csv.gz", index=False)
    pd.DataFrame(columns=["series", "cut", "arm", "draws", "beats"]).to_csv(path / "null.csv.gz", index=False)
    assert p.verify(rows, tmp_path).n.tolist() == [1, 2]
    with pytest.raises(ValueError, match="Grid mismatch"):
        p.verify(rows.assign(z5=20.), tmp_path)
