from unittest.mock import patch

import pandas as pd
import pytest

from technicals import data, publish, sovereign_tail
from technicals.sovereign_tail import BUNDESBANK

NOW = pd.Timestamp("2026-12-30T01:00Z")
ASSET = "DE10Y"


def coverage(last=""):
    return dict(asset=ASSET, asset_class="Rates", first="2020-01-01" if last else "", last=last, rows=9 if last else 0,
                state_first="", state_last="", state_rows=0, source="Investing.com benchmark",
                status=("fresh" if last == "2026-12-29" else "stale") if last else "unavailable",
                reason="HTTP Error 403", expected="2026-12-29", last_week="2026-12-25")


def extend(tmp_path, row, values):
    (tmp_path / "states").mkdir(exist_ok=True)
    mock = {"side_effect": values} if isinstance(values, Exception) else {"return_value": (values, {})}
    with patch.object(sovereign_tail.market_sources, "_bund", **mock) as call:
        sovereign_tail._extend(row, tmp_path, NOW)
    return call


def saved(tmp_path):
    return pd.read_csv(tmp_path / "states" / f"{ASSET}.csv", index_col="date")


def test_refused_primary_uses_only_the_bundesbank(tmp_path):
    (tmp_path / "bars").mkdir()
    (tmp_path / "bars" / f"{ASSET}.csv").write_text("date,open,high,low,close\n2026-12-03,1,2,1,2\n")
    row = coverage()
    call = extend(tmp_path, row, {"2026-12-23": 3.25, "2026-12-28": 3.27, "2026-12-29": 3.32, "2026-12-30": 9.0})
    assert call.call_args.args[1].year == 2016
    panel = saved(tmp_path)
    assert list(panel.index) == ["2026-12-23", "2026-12-28", "2026-12-29"]
    assert panel.close.iloc[-1] == pytest.approx(332) and panel[["open", "high", "low"]].isna().all().all()
    assert set(panel.source) == {BUNDESBANK} and row["source"] == BUNDESBANK
    assert (row["status"], row["state_last"], row["bar_type"]) == ("fresh", "2026-12-29", "close-only")
    assert publish.load_frames(tmp_path, row)["D"].index[-1] == pd.Timestamp("2026-12-29")
    # The next run takes the publisher's revision and withdrawal, and keeps the older history.
    call = extend(tmp_path, coverage(), {"2026-12-29": 3.31})
    assert call.call_args.args[1].isoformat() == "2026-12-08"
    assert list(saved(tmp_path).index) == ["2026-12-29"] and saved(tmp_path).close.iloc[-1] == pytest.approx(331)


def test_failure_keeps_the_saved_panel_or_leaves_the_retained_path(tmp_path):
    row = coverage()
    extend(tmp_path, row, OSError("down"))
    assert row["status"] == "unavailable" and not (tmp_path / "states" / f"{ASSET}.csv").exists()
    extend(tmp_path, coverage(), {"2026-12-28": 3.27})
    row = coverage()
    extend(tmp_path, row, OSError("down"))
    assert (row["status"], row["state_last"]) == ("stale", "2026-12-28") and "Bundesbank" in row["reason"]


def test_primary_returns_whole_and_never_mixes(tmp_path):
    row = coverage("2026-12-28")
    assert not extend(tmp_path, row, {"2026-12-29": 3.32}).called and row["last"] == "2026-12-28"
    # A replay of bars recorded weeks ago is not a live primary.
    row = coverage("2026-12-03")
    extend(tmp_path, row, {"2026-12-29": 3.32})
    assert row["source"] == BUNDESBANK and row["status"] == "fresh"
    # A lagging return cannot take the row backwards. A fresh one replaces the whole panel.
    row = coverage("2026-12-28")
    extend(tmp_path, row, {"2026-12-29": 3.32})
    assert row["state_last"] == "2026-12-29"
    row = coverage("2026-12-29")
    extend(tmp_path, row, {"2026-12-29": 3.32})
    assert row["source"] == sovereign_tail.NATIVE and not (tmp_path / "states" / f"{ASSET}.csv").exists()


def test_old_mixed_panel_is_discarded(tmp_path):
    (tmp_path / "states").mkdir()
    old = pd.DataFrame([[1, 2, 1, 2, sovereign_tail.NATIVE]], columns=[*data.OHLC, "source"], index=["2026-12-03"])
    old.to_csv(tmp_path / "states" / f"{ASSET}.csv", index_label="date")
    extend(tmp_path, coverage(), {"2026-12-29": 3.32})
    assert set(saved(tmp_path).source) == {BUNDESBANK} and len(saved(tmp_path)) == 1
