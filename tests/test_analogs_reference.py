"""Generated ECB and H.10 files. No market data or network."""
from io import BytesIO
from types import SimpleNamespace
from zipfile import ZipFile

import numpy as np
import pandas as pd
import pytest

from analogs import fx, rates, reference


DAYS = pd.bdate_range("2026-11-02", periods=30)
NOW = (DAYS[-1] + pd.Timedelta(hours=22)).tz_localize("UTC")


def _zip(name, body):
    out = BytesIO()
    with ZipFile(out, "w") as archive:
        archive.writestr(name, body)
    return out.getvalue()


def _ecb():
    table = pd.DataFrame({"Date": DAYS.strftime("%Y-%m-%d"), "USD": 1.25})
    for pair in reference.PAIRS:
        table[pair[3:]] = np.linspace(100, 110, len(DAYS))
    table.loc[:9, "INR"] = np.nan
    table["Unnamed"] = ""
    return _zip("eurofxref-hist.csv", table.iloc[::-1].to_csv(index=False, na_rep="N/A"))


def _h10(scale=1.):
    """Three earlier days, one closed day and the ECB's own first twelve."""
    dates = pd.bdate_range(end=DAYS[11], periods=16)
    level = pd.Series(np.linspace(100, 110, len(DAYS)) / 1.25, index=DAYS).reindex(dates).fillna(80) * scale
    series = ""
    for name in reference.FED.values():
        rows = "".join(f'<f:Obs OBS_STATUS="A" OBS_VALUE="{level[d]}" TIME_PERIOD="{d.date()}" />' for d in dates[1:])
        rows += f'<f:Obs OBS_STATUS="ND" OBS_VALUE="-9999" TIME_PERIOD="{dates[0].date()}" />'
        series += f'<k:Series SERIES_NAME="{name}">{rows}</k:Series>'
    return _zip("H10_data.xml", f'<d xmlns:k="k" xmlns:f="f">{series}</d>')


def _serve(monkeypatch, ecb, h10):
    calls = []

    def get(url, *, timeout, allow_redirects):
        calls.append(url)
        body = {reference.ECB: ecb, reference.H10: h10}[url]
        return SimpleNamespace(status_code=200 if body else 403, content=body)

    monkeypatch.setattr(rates.requests, "get", get)
    return calls


def test_cross_join_and_replay(tmp_path, monkeypatch):
    calls = _serve(monkeypatch, _ecb(), _h10())
    rows = reference.collect(tmp_path, NOW)
    assert calls == [reference.ECB, reference.H10] and tuple(rows) == reference.PAIRS
    assert set(reference.PAIRS) <= set(fx.PAIRS)
    monkeypatch.setattr(rates.requests, "get", lambda *a, **k: pytest.fail("Offline replay used HTTP"))
    again = reference.collect(tmp_path, NOW, offline=True)
    for pair, row in rows.items():
        x = row["series"]
        assert x.equals(again[pair]["series"]) and "issue" not in row
        assert x.index.is_unique and x.index.is_monotonic_increasing and (x > 0).all()
        assert x.index[-1] == DAYS[-1] and row["expected"] == fx.expected_dates(NOW)
        assert ("H.10" in row["source"]) == (pair in reference.FED)
    assert rows["USDKRW"]["series"].iloc[-1] == pytest.approx(110 / 1.25)
    assert rows["EURKRW"]["series"].iloc[-1] == pytest.approx(110)
    assert rows["USDKRW"]["series"].index[0] == pd.bdate_range(end=DAYS[11], periods=16)[1]
    assert len(rows["USDINR"]["series"]) == len(rows["USDKRW"]["series"])
    assert rows["EURINR"]["series"].index[0] == DAYS[10]


def test_disagreement_and_outages(tmp_path, monkeypatch):
    _serve(monkeypatch, _ecb(), _h10(scale=1.02))
    row = reference.collect(tmp_path / "a", NOW)["USDKRW"]
    assert row["series"].index[0] == DAYS[0] and "H.10" not in row["source"]
    _serve(monkeypatch, _ecb(), b"")
    assert len(reference.collect(tmp_path / "b", NOW)["USDKRW"]["series"]) == len(DAYS)
    _serve(monkeypatch, b"", _h10())
    rows = reference.collect(tmp_path / "c", NOW)
    assert all(r["series"].empty and "403" in r["issue"] for r in rows.values())


def test_no_date_beyond_the_completed_new_york_roll(tmp_path, monkeypatch):
    _serve(monkeypatch, _ecb(), _h10())
    early = NOW - pd.Timedelta(hours=6)
    row = reference.collect(tmp_path, early)["USDKRW"]
    assert row["series"].index[-1] == DAYS[-2] == pd.Timestamp(row["expected"])
