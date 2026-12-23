"""Generated rates only. These fixtures never contact a publisher."""
from datetime import timedelta
from types import SimpleNamespace
from urllib.error import HTTPError
from urllib.parse import urlsplit

import numpy as np
import pandas as pd
import pytest

from analogs import rates


FRI = pd.Timestamp(rates.BOE_LAST)
WEEK = pd.bdate_range(end=FRI, periods=5)
NOW = FRI.tz_localize("UTC") + pd.Timedelta(hours=23)


def _csv(frame, **kwargs):
    return frame.to_csv(index=False, **kwargs).encode()


def _fixture(url):
    values = np.arange(len(WEEK), dtype=float) - 2
    if url == rates.FED:
        frame = pd.DataFrame({"Time Period": WEEK})
        for n in rates.TENORS:
            frame[f"RIFLGFCY{n:02d}_N.B"] = values * n / 100
        return b"header\n" * 5 + _csv(frame)
    if url.startswith(rates.TREASURY):
        frame = pd.DataFrame({"Date": WEEK})
        for n in rates.TENORS:
            frame[f"{n} Yr"] = values * n / 100
        frame.loc[1, "2 Yr"] = np.nan
        if not url.endswith(f"-{NOW.year}.csv"):
            frame = frame.iloc[:0]
        return _csv(frame, date_format="%m/%d/%Y")
    if url.startswith(rates.MOF):
        frame = pd.DataFrame({"Date": WEEK})
        for n in rates.TENORS:
            frame[f"{n}Y"] = values * n / 100
        if "historical" in url:
            frame = frame.iloc[:3]
        else:
            frame = frame.iloc[2:]
        return b"JGB\n" + _csv(frame, date_format="%Y/%m/%d")
    if url in rates.BOE_FILES:
        return b"generated BoE archive"
    if url in [rates.BUND.format(n) for n in rates.TENORS]:
        n = next(n for n in rates.TENORS if url == rates.BUND.format(n))
        rows = [f"{d.date()};{v * n / 100:.2f};".replace(".", ",") for d, v in zip(WEEK, values)]
        rows[1] = f"{WEEK[1].date()};.;Kein Wert vorhanden"
        return "\n".join(['\ufeff"";BBSIS', '"";Zinsstrukturkurve', *rows]).encode()
    if url == rates.AU_ARCHIVE:
        return b"generated XLS"
    assert url == rates.RBA + "f2-data.csv"
    frame = pd.DataFrame({"Series ID": WEEK})
    for n in rates.TENORS[:-1]:
        frame[f"FCMYGBAG{n}D"] = values * n / 100
    return b"title\n" + _csv(frame, date_format="%d-%b-%Y")


@pytest.fixture
def generated(monkeypatch):
    def book(*, file_contents):
        assert file_contents == b"generated XLS"
        labels = ["Mnemonic", *(f"FCMYGBAG{n}D" for n in rates.TENORS[:-1])]
        sheet = SimpleNamespace(nrows=1, cell_value=lambda i, j: labels[j], row_values=lambda i: labels)
        return SimpleNamespace(sheet_by_name=lambda name: sheet)

    def archive(raw, kind):
        assert raw == b"generated BoE archive" and kind == "GOV"
        nodes = {k / 2: {d.date().isoformat(): 5. for d in WEEK} for k in range(1, 61)}
        del nodes[.5][WEEK[0].date().isoformat()]  # The publisher often omits this node.
        return nodes

    monkeypatch.setattr(rates.xlrd, "open_workbook", book)
    monkeypatch.setattr(rates, "_boe_archive", archive)
    monkeypatch.setattr(rates.transport, "get_bytes", lambda *a, **kw: pytest.fail("Unexpected network request"))
    monkeypatch.setattr(rates.requests, "get", lambda *a, **kw: pytest.fail("Unexpected network request"))


def test_business_clocks():
    for cc, (zone, minute) in rates.CLOSE.items():
        at = FRI.tz_localize(zone) + pd.Timedelta(minutes=minute)
        assert rates.expected(cc + "10Y", at - pd.Timedelta(seconds=1)) == WEEK[-2].date().isoformat()
        assert rates.expected(cc + "10Y", at) == FRI.date().isoformat()
    for cc, hour, pos in (("US", 18, -1), ("JP", 10, -2), ("UK", 13, -2), ("AU", 15, -3)):
        at = FRI.tz_localize(rates.CLOSE[cc][0]) + pd.Timedelta(hours=hour)
        assert rates._published(cc, at) == WEEK[pos].date()
        assert rates._published(cc, at - pd.Timedelta(seconds=1)) < WEEK[pos].date()
    reopen = pd.Timestamp(rates.BOE_RETURN, tz="Europe/London") + pd.Timedelta(hours=13)
    assert rates._published("UK", reopen - pd.Timedelta(seconds=1)) == rates.BOE_LAST - rates.DAY
    assert rates._published("UK", reopen) > rates.BOE_LAST
    assert rates._business("JP", rates.BOE_RETURN - timedelta(days=1)) < rates.BOE_RETURN.replace(day=1)


def test_curves_and_private_replay(generated, monkeypatch, tmp_path):
    calls = []

    def get(url, *, timeout, allow_redirects):
        assert not allow_redirects and timeout > 0
        calls.append(url)
        return SimpleNamespace(status_code=200, content=_fixture(url))

    def boe(url, *, timeout):
        assert url in rates.BOE_FILES
        calls.append(url)
        return _fixture(url)

    monkeypatch.setattr(rates.requests, "get", get)
    monkeypatch.setattr(rates.transport, "get_bytes", boe)
    rows = rates.collect(tmp_path, NOW)
    monkeypatch.setattr(rates.requests, "get", lambda *a, **kw: pytest.fail("Offline replay used HTTP"))
    monkeypatch.setattr(rates.transport, "get_bytes", lambda *a, **kw: pytest.fail("Offline replay used HTTP"))
    again = rates.collect(tmp_path, NOW, offline=True)
    assert len(calls) == len(set(calls))
    assert set(rows) == set(again)
    for key, row in rows.items():
        series = row["series"]
        assert series.equals(again[key]["series"])
        assert series.index.is_unique and series.index.is_monotonic_increasing
        assert series.index.tz is None and np.isfinite(series).all()
        assert row["group"] == "Rates" and row["unit"] == "bp"
        assert bool(row.get("issue")) == series.empty
        assert row["expected"] == rates.expected(key, NOW)
    assert sum(not r["series"].empty for r in rows.values()) == 56
    assert all(rows[s]["series"].empty for s in ("AU30Y", "AU5Y30Y"))
    assert rows["DE10Y"]["series"].index.equals(WEEK.delete(1))  # the dot is not filled
    np.testing.assert_allclose(rows["UK10Y_ZC"]["series"], 500)
    par = 2 * (np.exp(.05 / 2) - 1) * 1e4  # a flat spot curve has a flat par curve
    np.testing.assert_allclose(rows["UK10Y"]["series"], par)
    assert WEEK[0] in rows["UK10Y"]["series"]
    assert rows["JP10Y"]["series"].index[-1] == rows["UK10Y"]["series"].index[-1] == WEEK[-2]
    assert rows["AU10Y"]["series"].index[-1] == WEEK[-3]
    assert rows["US10Y"]["series"].index[-1] == WEEK[-1]
    common = WEEK.delete(1)
    for symbol, factor in (("US2Y10Y", 10 - 2), ("US2Y5Y10Y", 2 * 5 - 2 - 10)):
        values = rows[symbol]["series"]
        assert values.index.equals(common)
        np.testing.assert_allclose(values.to_numpy(), (common.dayofweek - 2) * factor)
    archive = next(p for p in tmp_path.rglob("*") if p.name == rates.sha256(rates.FED.encode()).hexdigest())
    archive.write_bytes(archive.read_bytes() + b"!")
    assert "digest" in rates.collect(tmp_path, NOW, offline=True)["US10Y"]["issue"]


def test_refusal_is_terminal_for_publisher(generated, monkeypatch, tmp_path):
    calls = []

    def denied(url, **kwargs):
        calls.append(urlsplit(url).hostname)
        return SimpleNamespace(status_code=403)

    def refused(url, *, timeout):
        calls.append(urlsplit(url).hostname)
        raise HTTPError(url, 403, "Forbidden", {}, None)

    monkeypatch.setattr(rates.requests, "get", denied)
    monkeypatch.setattr(rates.transport, "get_bytes", refused)
    out = rates.collect(tmp_path, NOW)
    assert len(calls) == len(set(calls))
    for symbol in ("US2Y", "US2Y10Y", "JP10Y", "AU10Y", "UK10Y", "UK2Y_ZC", "DE10Y"):
        assert out[symbol]["series"].empty and "403" in out[symbol]["issue"]


def test_invalid_dates():
    raw = pd.DataFrame({"d": [WEEK[0], WEEK[0]], "v": np.arange(2)})
    with pytest.raises(rates.SourceError):
        rates._dated(raw, "d", "%Y-%m-%d", {"v": 2})
