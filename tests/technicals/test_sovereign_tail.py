import gzip
from datetime import date
from unittest.mock import patch

import pandas as pd
import pytest

from technicals import chart_archive, data, fixing_feed, sovereign_tail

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


@pytest.mark.parametrize("symbol", ["US2Y", "JP10Y", "UK10Y", "AU10Y"])
def test_official_outage_does_not_create_a_close(symbol, tmp_path):
    row = dict(sample(tmp_path), asset=symbol)
    (tmp_path / "bars/US10Y.csv").rename(tmp_path / "bars" / f"{symbol}.csv")
    with patch.object(sovereign_tail, "_observed", side_effect=OSError("official publisher unavailable")):
        sovereign_tail.complete([row], tmp_path, STAMP)
    assert row["status"] == "stale" and row["last"] == "2026-12-03"
    assert not (tmp_path / "states" / f"{symbol}.csv").exists()


def test_treasury_par_legs_and_slopes_share_the_same_private_snapshot(tmp_path, monkeypatch):
    directory = tmp_path / "raw" / "fixings"
    directory.mkdir(parents=True)
    columns = "Date,2 Yr,5 Yr,10 Yr,30 Yr\n"
    rows = "12/03/2026,3.82,3.94,4.22,4.55\n12/04/2026,3.84,3.98,4.23,4.59\n"
    (directory / "ust2026_20261206a.gz").write_bytes(gzip.compress((columns + rows).encode()))
    for segment, year in (("1990-2023", 2023), (2024, 2024), (2025, 2025)):
        history = columns + f"12/01/{year},3.5,3.6,3.8,4.2\n"
        (directory / f"ust{segment}_fixed.gz").write_bytes(gzip.compress(history.encode()))
    requests = []
    def latest(url, **kwargs):
        requests.append(url)
        return (columns + rows).encode()
    monkeypatch.setattr(fixing_feed.transport, "get_bytes", latest)
    cov = [dict(sample(tmp_path), asset=s) for s in ("US2Y", "US5Y", "US10Y", "US30Y")]
    # An old native range should be available for each panel.
    for row in cov:
        (tmp_path / "bars" / (row["asset"] + ".csv")).write_bytes((tmp_path / "bars/US10Y.csv").read_bytes())
    sovereign_tail.complete(cov, tmp_path, STAMP)
    closes = {}
    for row in cov:
        assert row["bar_type"] == "close-only" and row["last"] == "2026-12-04"
        assert row["status"] == "fresh" and "par curve" in row["source"]
        panel = sovereign_tail._read_panel(tmp_path / "states" / (row["asset"] + ".csv"))
        assert panel.iloc[-2]["high"] == 205 and panel.iloc[-2]["source"] == sovereign_tail.NATIVE
        assert panel.iloc[-1][["open", "high", "low"]].isna().all()
        closes[row["asset"]] = panel.close.iloc[-1]
    for spread, (long, short) in fixing_feed.SLOPES.items():
        values, _ = fixing_feed.get_closes(spread, tmp_path, STAMP, "replay")
        assert values.index[-1] == pd.Timestamp("2026-12-04")
        assert values.iloc[-1] == pytest.approx(closes[long] - closes[short], abs=1e-10)
        values.rename("close").to_csv(tmp_path / "states" / f"{spread}.csv")
        cov.append({"asset": spread, "state_last": "2026-12-04"})
    assert len(requests) == 1
    proof = sovereign_tail.verify_par_spreads(cov, tmp_path)
    assert proof == {"count": 3, "dates": dict.fromkeys(fixing_feed.SLOPES, "2026-12-04")}

    a_spread = tmp_path / "states/US2Y10Y.csv"
    a_spread.write_text("date,close\n2026-12-04,-39\n")
    with pytest.raises(ValueError, match="same-date Treasury par legs disagree"):
        sovereign_tail.verify_par_spreads(cov, tmp_path)
    a_spread.write_text("date,close\n2026-12-03,39\n")
    with pytest.raises(ValueError, match="private Treasury date"):
        sovereign_tail.verify_par_spreads(cov, tmp_path)
    cov[0]["source"] = "Investing.com benchmark"
    assert sovereign_tail.verify_par_spreads(cov, tmp_path) == {
        "count": 1, "dates": {"US5Y30Y": "2026-12-04"}}


def test_uk_source_label_follows_each_actual_observation(tmp_path):
    row = dict(sample(tmp_path), asset="UK10Y")
    native_path = tmp_path / "bars/UK10Y.csv"
    (tmp_path / "bars/US10Y.csv").rename(native_path)
    original = pd.read_csv(native_path).iloc[:-1]
    original.to_csv(native_path, index=False)
    meta = {"provider": "BoE daily curve",
            "default_source": "BoE IADB par",
            "observation_sources": {"2026-12-04": "BoE par from nominal spot nodes"}}
    with patch.object(sovereign_tail, "_observed", return_value=({"2026-12-03": 3, "2026-12-04": 3.1}, meta)):
        sovereign_tail.complete([row], tmp_path, STAMP)
    panel = sovereign_tail._read_panel(tmp_path / "states" / "UK10Y.csv")
    assert panel["source"].tail(2).tolist() == ["BoE IADB par", "BoE par from nominal spot nodes"]


def test_issued_note_archive_cannot_cross_tenors(tmp_path):
    from technicals import treasury_note

    directory = tmp_path / "raw" / "fed-invest"
    directory.mkdir(parents=True)
    (directory / "nominal-10y-eod-v1.json").write_text('{"tenor":5,"dates":{}}')
    day = date(2026, 12, 3)
    with pytest.raises(ValueError, match="inconsistent note identity"):
        treasury_note.observed(tmp_path, day, day, tenor=10)

def test_late_treasury_release_is_shared_and_earlier_replay_is_unchanged(tmp_path, monkeypatch):
    directory = tmp_path / "raw" / "fixings"
    directory.mkdir(parents=True)
    old = b"Date,2 Yr,5 Yr,10 Yr,30 Yr\n12/03/2026,3,3.5,4,4.5\n"
    new = old + b"12/04/2026,3,3.5,4.1,4.55\n"
    for segment in ("1990-2023", 2024, 2025):
        (directory / f"ust{segment}_fixed.gz").write_bytes(gzip.compress(old.splitlines(True)[0]))
    legacy = directory / "ust2026_20261204a.gz"
    legacy.write_bytes(gzip.compress(old))
    responses = iter([old, new, new, b"<html>error</html>"])
    attempts = []
    def download(url, **kwargs):
        attempts.append(url)
        return next(responses)
    monkeypatch.setattr(fixing_feed.transport, "get_bytes", download)
    first = pd.Timestamp("2026-12-04T21:00Z")
    late = pd.Timestamp("2026-12-04T22:00Z")

    def gather(stamp, mode):
        wanted = ("US2Y", "US5Y", "US10Y", "US30Y", *fixing_feed.SLOPES)
        return {s: fixing_feed._treasury(s, directory, stamp, mode, "20261204b",
                                        start_year=2026)[0] for s in wanted}

    early, newer = gather(first, "refresh"), gather(late, "refresh")
    assert all(v.index[-1] == pd.Timestamp("2026-12-03") for v in early.values())
    for spread, (long, short) in fixing_feed.SLOPES.items():
        assert newer[spread].index[-1] == pd.Timestamp("2026-12-04")
        assert newer[spread].iloc[-1] == pytest.approx(newer[long].iloc[-1] - newer[short].iloc[-1])
    assert len(attempts) == 2
    for stamp in (late + pd.Timedelta(minutes=1), late + pd.Timedelta(minutes=2)):
        assert gather(stamp, "refresh")["US10Y"].equals(newer["US10Y"])
    assert len(attempts) == 4 and len(list(directory.glob("ust2026_*.gz"))) == 2
    assert gather(first, "replay")["US10Y"].equals(early["US10Y"])
    assert gather(late, "replay")["US10Y"].equals(newer["US10Y"])
    assert len(attempts) == 4
