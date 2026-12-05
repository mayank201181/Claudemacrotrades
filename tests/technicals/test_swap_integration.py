"""A54 close-only sessions in the production A51/A52/A53 input path."""

from pathlib import Path
from unittest.mock import patch

import numpy as np
import pandas as pd

from technicals import data, feeds, swap_feed
from technicals.chart_archive import native_rows
from technicals.chart_studies import build_chart_studies, validate_published_frame
from technicals.indicator_publish import completed_asset
from technicals.indicator_retention import spec_hash
from technicals.publish import load_frames


SYMBOL = "HUF5YIRS"


def test_viber_publication_clock_and_friday_labels():
    def after(stamp):
        return [d.date().isoformat() for d in data.clock(SYMBOL, pd.Timestamp(stamp))]

    assert after("2026-01-10T09:59Z") == ["2026-01-09", "2026-01-09"]
    assert after("2026-01-10T10:00Z") == ["2026-01-10", "2026-01-09"]
    assert after("2026-12-12T12:00Z") == ["2026-12-11", "2026-12-11"]
    assert after("2026-04-02T13:00Z") == ["2026-04-02", "2026-03-27"]
    assert after("2026-04-03T07:00Z") == ["2026-04-02", "2026-04-03"]
    assert after("2026-11-27T09:59Z") == ["2026-11-26", "2026-11-20"]


def test_swap_end_to_end_close_only_preserves_banking_saturdays(tmp_path):
    dates = pd.date_range("2024-01-01", "2026-08-25")
    # Include non-banking days. Only the known calendar sessions may enter the panels.
    x = np.arange(len(dates))
    values = pd.Series(100 + np.sin(x / 3) + x / 99, index=dates)
    with patch.object(swap_feed, "get_closes", return_value=(values, "synthetic source")):
        row, _ = data.get(SYMBOL, tmp_path, pd.Timestamp("2026-08-21T13:00Z"), "replay")
    assert feeds.assets()[SYMBOL][0] == "Rates"
    assert (row["status"], row["expected"], row["last_week"]) == ("fresh", "2026-08-19", "2026-08-21")
    assert (row["unit"], row["instrument_type"], row["bar_type"]) == ("bp", "par_swap_rate", "close-only")
    assert not (tmp_path / "bars" / (SYMBOL + ".csv")).exists()
    frames = load_frames(tmp_path, row)
    daily, weekly = frames["D"], frames["W"]
    assert pd.Timestamp("2026-08-08") in daily.index  # working Saturday
    assert pd.Timestamp("2026-08-09") not in daily.index
    assert weekly.index[-1] == pd.Timestamp("2026-08-21")
    assert all(f[["open", "high", "low"]].isna().all().all() for f in frames.values())
    assert weekly.close.iloc[-1] == daily.close.loc["2026-08-19"]
    assert native_rows(weekly)[-1][1:4] == [None] * 3
    meta, cards = completed_asset(
        dict(id=SYMBOL, name=feeds.assets()[SYMBOL][1], group="Rates", daily=row["last"],
             weekly=row["last_week"], status="fresh", weeklyStatus="fresh", barType="close-only"), frames)
    assert meta["weeklySession"] == "2026-08-19"
    assert cards["rsi"]["D"][0] is not None
    for tag, frame in frames.items():
        assert validate_published_frame(build_chart_studies(frame, tag), cards, tag, SYMBOL) > 0


def test_missing_open_friday_and_stale_outage_do_not_fill(tmp_path):
    dates = pd.bdate_range("2026-11-02", "2026-11-26")
    values = pd.Series(np.arange(len(dates), dtype=float), index=dates)
    with patch.object(swap_feed, "get_closes", return_value=(values, "synthetic source")):
        row, _ = data.get(SYMBOL, tmp_path, pd.Timestamp("2026-12-01T13:00Z"), "refresh")
    assert row["last"] == "2026-11-26" and row["status"] == "stale"
    assert load_frames(tmp_path, row)["W"].index[-1].date().isoformat() == "2026-11-20"


def test_a54_preserves_sovereign_proof_and_only_the_exact_legacy_spec():
    previous = "6269ca8a0d5c1a16e451a79567f967034c20036c5942a570676c9b960f0abd46"
    assert spec_hash() == previous
    unmodified = Path.read_bytes
    try:
        spec_hash.cache_clear()
        with patch.object(Path, "read_bytes", lambda p: unmodified(p) + (b"\n# changed" if p.name == "data.py" else b"")):
            assert spec_hash() != previous
    finally:
        spec_hash.cache_clear()
