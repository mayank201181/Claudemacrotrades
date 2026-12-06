from datetime import date
from unittest.mock import patch

import pandas as pd
import pytest

from technicals import chart_archive, data, sovereign_tail

STAMP = pd.Timestamp("2026-12-06T02:00Z")
ASSET = "US10Y"


def sample(root, latest="2026-12-03"):
    (root / "bars").mkdir(exist_ok=True)
    d = pd.bdate_range(end=latest, periods=12)
    frame = pd.DataFrame([[201, 205, 199, 203]] * len(d), columns=data.OHLC, index=d)
    frame.index.name = "date"
    frame.to_csv(root / "bars" / (ASSET + ".csv"))
    return {
        "asset": ASSET,
        "expected": "2026-12-04",
        "last": latest,
        "status": "stale",
        "reason": "",
    }


def test_missing_extrema_and_native_replacement(tmp_path):
    row = sample(tmp_path)
    marks = {"2026-12-03": 8.1, "2026-12-04": 2.1, "2026-12-07": 2.2}
    with patch.object(
        sovereign_tail, "_observed", return_value=(marks, {"provider": "US Treasury"})
    ):
        sovereign_tail.complete([row], tmp_path, STAMP)
    panel = sovereign_tail._read_panel(tmp_path / "states" / (ASSET + ".csv"))
    assert panel.index[-1] == pd.Timestamp("2026-12-04")
    assert panel.close.iloc[-2:].tolist() == [203, 210]
    assert panel.iloc[-1][["open", "high", "low"]].isna().all()
    assert row["status"] == "fresh" and row["source"] == "US Treasury"
    week = data.weekly_bars(panel[data.OHLC], row["last_week"])
    assert week.iloc[-1][["open", "high", "low"]].isna().all()
    changes = sovereign_tail.source_changes(
        tmp_path,
        ASSET,
        {
            "D": chart_archive.native_rows(panel[data.OHLC]),
            "W": chart_archive.native_rows(week),
        },
    )
    assert changes["D"][-1] == changes["W"][-1] == ["2026-12-04", "US Treasury"]
    replacement = sample(tmp_path, "2026-12-04")
    with patch.object(sovereign_tail, "_observed", side_effect=AssertionError):
        sovereign_tail.complete([replacement], tmp_path, STAMP)
    replaced = sovereign_tail._read_panel(tmp_path / "states" / (ASSET + ".csv"))
    assert replaced.iloc[-1]["source"] == sovereign_tail.NATIVE
    assert replaced.iloc[-1]["high"] == 205
    assert replacement["bar_type"] == "ohlc"


def test_unpublished_official_date_does_not_advance_clock(tmp_path):
    row = sample(tmp_path)
    with patch.object(
        sovereign_tail,
        "_observed",
        return_value=({"2026-12-03": 2.5}, {"provider": "US Treasury"}),
    ):
        sovereign_tail.complete([row], tmp_path, STAMP)
    assert row["status"] == "stale"
    assert not (tmp_path / "states" / (ASSET + ".csv")).exists()


def test_treasury_note_par_and_missing_close():
    from technicals.treasury_note import _coupon_yield

    maturity = date(2030, 11, 30)
    coupon_date = date(2026, 5, 31)
    assert _coupon_yield(0.0425, maturity, coupon_date, 100) == pytest.approx(
        4.25, abs=1e-10
    )
    with pytest.raises(ValueError, match="Invalid note price"):
        _coupon_yield(0.0425, maturity, coupon_date, 0)


@pytest.mark.parametrize("symbol", ["US2Y", "JP10Y", "UK10Y", "DE2Y", "DE10Y"])
def test_failed_source_never_replaces_native(symbol, tmp_path):
    row = dict(sample(tmp_path), asset=symbol)
    with patch.object(sovereign_tail, "_observed", side_effect=AssertionError):
        sovereign_tail.complete([row], tmp_path, STAMP)
    assert row["status"] == "stale"
    assert not (tmp_path / "states" / f"{symbol}.csv").exists()


def test_issued_note_archive_cannot_cross_tenors(tmp_path):
    from technicals import treasury_note

    directory = tmp_path / "raw" / "fed-invest"
    directory.mkdir(parents=True)
    (directory / "nominal-10y-eod-v1.json").write_text('{"tenor":5,"dates":{}}')
    day = date(2026, 12, 3)
    with pytest.raises(ValueError, match="inconsistent note identity"):
        treasury_note.observed(tmp_path, day, day, tenor=10)
