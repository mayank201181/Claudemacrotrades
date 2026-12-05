"""Synthetic MNB workbook tests. No vendor observations are stored in Git."""

from types import SimpleNamespace

import pandas as pd
import pytest
import xlrd

from technicals import swap_feed as feed


def fake_book(sheets):
    def cell(value):
        if isinstance(value, pd.Timestamp):
            days = (value - pd.Timestamp("1899-12-30")).days
            return xlrd.sheet.Cell(xlrd.XL_CELL_DATE, days)
        if value is None:
            return xlrd.sheet.Cell(xlrd.XL_CELL_EMPTY, "")
        kind = xlrd.XL_CELL_TEXT if isinstance(value, str) else xlrd.XL_CELL_NUMBER
        return xlrd.sheet.Cell(kind, value)

    def sheet(name):
        rows = sheets[name]
        return SimpleNamespace(nrows=len(rows), row_values=lambda row: rows[row],
                               col=lambda i: [cell(row[i]) for row in rows])

    return SimpleNamespace(datemode=0, sheet_names=lambda: list(sheets), sheet_by_name=sheet)


def test_birs_selects_labelled_tenor_and_preserves_official_sessions(monkeypatch):
    ts = pd.Timestamp
    boundary = ts("2007-01-02")
    tenors = ["fixing date", "10 years", "5 years"]
    sample = {
        "2006": [["", "5 év ", "6 év"], [feed.BIRS_INCEPTION, -0.25, 50.0],
                 [ts("2006-11-18"), 0.0, 50.0], [ts("2006-11-20"), None, 50.0],
                 [boundary, 0.125, 50.0]],
        "2007": [tenors, ["jegyzési nap", "10 év", "5 év"], [boundary, 50.0, 0.125]],
        "hibalista-error list": [["not a tenor sheet"]],
    }
    monkeypatch.setattr(xlrd, "open_workbook", lambda **kw: fake_book(sample))
    values = feed._birs_observations(b"synthetic")
    assert values.to_dict() == {feed.BIRS_INCEPTION: -25.0, ts("2006-11-18"): 0.0, boundary: 12.5}
    sample["2007"][-1][-1] = 0.124
    with pytest.raises(ValueError, match="Conflicting"):
        feed._birs_observations(b"synthetic")
    sample["2007"][0] = ["date", "5 years", "5 years"]
    with pytest.raises(ValueError, match="ambiguous"):
        feed._birs_observations(b"synthetic")
    del sample["2007"]
    sample["2008"] = [tenors]
    with pytest.raises(ValueError, match="Incomplete"):
        feed._birs_observations(b"synthetic")


def synthetic_series():
    return pd.Series(
        [-1.0, 0.0, 1.0],
        index=pd.DatetimeIndex([feed.BIRS_INCEPTION, "2006-11-17", "2006-11-18"], name="date"),
        name="close",
    )


def test_observation_gate_and_offline_replay(tmp_path, monkeypatch):
    symbol = "HUF5YIRS"
    fetched = []
    monkeypatch.setattr(feed.transport, "get_bytes", lambda url, **kw: fetched.append(url))
    monkeypatch.setattr(feed, "_birs_observations", lambda raw: synthetic_series())
    before = pd.Timestamp("2006-11-18T09:59:59Z")
    after = before + pd.Timedelta(seconds=1)  # 11:00 Budapest in November
    values, source = feed.get_closes(symbol, tmp_path, before, "refresh")
    assert values.index[-1].day == 17
    assert "MNB" in source and "6M BUBOR" in source
    values, _ = feed.get_closes(symbol, tmp_path, after, "refresh")
    assert values.index[-1] == after.tz_localize(None).normalize()
    assert fetched == [feed.BIRS_URL] * 2
    monkeypatch.setattr(feed.transport, "get_bytes", lambda *a, **k: pytest.fail("unnecessary network call"))
    for mode, asof, last_day in [("replay", before, 17), ("replay", after, 18),
                                 ("refresh", after + pd.Timedelta(minutes=10), 18)]:
        assert feed.get_closes(symbol, tmp_path, asof, mode)[0].index[-1].day == last_day
    with pytest.raises(FileNotFoundError):
        feed.get_closes(symbol, tmp_path, before - pd.Timedelta(seconds=1), "replay")
    with pytest.raises(ValueError):
        feed.get_closes(symbol, tmp_path, after.tz_localize(None), "refresh")


@pytest.mark.parametrize("failure", ["http", "invalid_workbook", "lost_history"])
def test_bad_refresh_never_replaces_valid_snapshot(tmp_path, monkeypatch, failure):
    now = pd.Timestamp("2006-11-18T10:15Z")
    symbol = "HUF5YIRS"
    monkeypatch.setattr(feed.transport, "get_bytes", lambda *a, **k: b"synthetic")
    monkeypatch.setattr(feed, "_birs_observations", lambda raw: synthetic_series())
    expected, _ = feed.get_closes(symbol, tmp_path, now, "backfill")
    private = list(tmp_path.rglob("*.csv.gz"))
    original = private[0].read_bytes()

    def receive(*args, **kwargs):
        if failure == "http":
            raise TimeoutError("source offline")
        if failure == "invalid_workbook":
            raise xlrd.XLRDError("source invalid")
        return expected.drop(expected.index[1])
    monkeypatch.setattr(feed, "_birs_observations", receive)
    values, source = feed.get_closes(symbol, tmp_path, now + pd.Timedelta(days=2), "refresh")
    pd.testing.assert_series_equal(values, expected)
    assert source.endswith("last verified private snapshot")
    assert list(tmp_path.rglob("*.csv.gz")) == private and private[0].read_bytes() == original


def test_evening_refresh_accepts_refixing_and_preserves_morning_replay(tmp_path, monkeypatch):
    now = pd.Timestamp("2006-11-18T10:15Z")
    early = synthetic_series()
    revised = early.copy()
    revised.iloc[-1] -= 0.25
    snapshots = iter([early, revised])
    monkeypatch.setattr(feed.transport, "get_bytes", lambda *a, **k: b"synthetic")
    monkeypatch.setattr(feed, "_birs_observations", lambda raw: next(snapshots))
    feed.get_closes("HUF5YIRS", tmp_path, now, "refresh")
    evening = now + pd.Timedelta(hours=12)
    assert feed.get_closes("HUF5YIRS", tmp_path, evening, "refresh")[0].iloc[-1] == revised.iloc[-1]
    assert feed.get_closes("HUF5YIRS", tmp_path, now, "replay")[0].iloc[-1] == early.iloc[-1]
