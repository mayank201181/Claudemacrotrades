"""Synthetic corporate inputs and a separate synthetic equity display."""
from base64 import b64decode
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from analogs import credit, paths, publish


FRI = pd.Timestamp(credit.rates.BOE_LAST)
WEEK = pd.bdate_range(end=FRI, periods=5)
NOW = FRI.tz_localize(credit.NY) + pd.Timedelta(hours=18)


def table(code, *, skip=None, units="Percent"):
    updated = NOW.tz_convert("America/Chicago") + pd.Timedelta(minutes=1)
    fields = [
        ("Series ID", code), ("Units", units), ("Frequency", "Daily, Close"),
        ("Date Range", f"{WEEK[0].date()} to {WEEK[-1].date()}"),
        ("Last Updated", updated.strftime("%Y-%m-%d %I:%M %p %Z")), ("DATE", "VALUE"),
    ]
    for i, day in enumerate(WEEK):
        if i != skip:
            value = "." if code == "DAAA" and i == 1 else str(i / 100)
            fields.append((day.date(), value))
    return "<table>" + "".join(f"<tr><th>{k}</th><td><b>{v}</b></td></tr>" for k, v in fields) + "</table>"


def test_ordinary_tables_release_lags_gaps_and_replay(tmp_path, monkeypatch):
    calls = []

    def get(url, *, timeout, allow_redirects):
        assert url.startswith(credit.TABLE) and not allow_redirects and timeout > 0
        calls.append(url)
        return SimpleNamespace(status_code=200, content=table(url.rsplit("/", 1)[-1]).encode())

    monkeypatch.setattr(credit.requests, "get", get)
    ten = pd.Series(np.arange(len(WEEK)) * 2, index=WEEK)
    monkeypatch.setattr(credit.macro, "treasury", lambda *a, **kw: {"DGS10": ten, "DGS20": ten.drop(WEEK[2])})
    rows = credit.collect(tmp_path, NOW)
    again = credit.collect(tmp_path, NOW, offline=True)
    assert len(calls) == len(set(calls)) == 4
    assert set(rows) == set(credit.NAMES) == publish.CREDIT
    for key, row in rows.items():
        assert row["date_only"] and row["unit"] == "bp" and row["group"] == "Credit"
        assert row["expected"] == WEEK[-1].date().isoformat()
        assert row["series"].index[-1] == WEEK[-2]
        assert row["series"].equals(again[key]["series"])
    np.testing.assert_allclose(rows["BAA10Y"]["series"], -np.arange(len(WEEK) - 1))
    assert WEEK[2] not in rows["BAA20Y"]["series"]
    assert WEEK[1] not in rows["BAA_AAA"]["series"]
    published = credit._released("DBAA", *credit._table("DBAA", [table("DBAA")]),
                                 NOW + pd.Timedelta(minutes=1))
    assert published.index.equals(WEEK)


def test_units_identity_completeness_and_weekends():
    for text in (table("DAAA"), table("DBAA", skip=1), table("DBAA", units="bp")):
        with pytest.raises(ValueError):
            credit._table("DBAA", [text])
    months = pd.date_range(end=FRI, periods=12, freq="ME")
    end = months[months.weekday >= 5][-1]
    x = pd.Series(np.arange(2), index=[end - pd.offsets.BDay(), end])
    assert len(credit._released(credit.OAS["USIG"], x, NOW, NOW)) == 1
    with pytest.raises(ValueError):
        credit._released("DBAA", x, NOW, NOW)


def test_access_refusal_stops_host(tmp_path, monkeypatch):
    sent = []

    def refuse(url, **kwargs):
        sent.append(url)
        return SimpleNamespace(status_code=403)

    monkeypatch.setattr(credit.requests, "get", refuse)
    rows = credit.collect(tmp_path, NOW)
    assert sent == [credit.TABLE + credit.OAS["USIG"]]
    assert all(r["series"].empty and "403" in r["issue"] for r in rows.values())


def test_display_uses_equity_paths_only():
    dates = pd.bdate_range(end=FRI, periods=800)
    rng = np.random.default_rng(20261215)
    spreads = pd.DataFrame({"USIG": rng.normal(size=len(dates)).cumsum()}, index=dates)
    spx = pd.Series(np.exp(rng.normal(size=len(dates)).cumsum() / 100), index=dates, name="SPX")
    book = paths.daily(spreads, {"USIG": "bp"}, spx=spx)
    assert book["legs"] == ["SPX"] and book["units"] == ["%"]
    publish.check_book(dict(symbol="USIG", projected=True, windows=list(book["groups"]),
                           last=dates[-1].date().isoformat()), book)
    for group in book["groups"].values():
        for method in group.values():
            for pick in method.values():
                assert all(distance is None for _, distance, _ in pick["refs"])
    for end, trace in book["traces"].items():
        i = int(end)
        leg, = trace["legs"]
        shown = np.frombuffer(b64decode(leg["data"]), dtype="<i2")
        start = i - trace["past"]
        step = leg["step"] * leg["sigma"]
        expected = 100 * (spx.iloc[start:start + len(shown)] / spx.iloc[i] - 1)
        np.testing.assert_allclose(shown * step, expected, atol=0.501 * step, rtol=0)
        for horizon, v in leg["moves"].items():
            assert v == pytest.approx(100 * (spx.iloc[i + int(horizon)] / spx.iloc[i] - 1), abs=1e-6)


def test_cut_table_uses_the_full_csv(tmp_path, monkeypatch):
    monkeypatch.setattr(credit, "PREVIEW", 3)
    full = "observation_date,DBAA\n" + "\n".join(f"{d.date()},{i / 100}" for i, d in enumerate(WEEK))
    short = table("DBAA").split(f"<tr><th>{WEEK[3].date()}")[0] + "</table>"
    sent = []

    def get(url, **kwargs):
        sent.append(url)
        return SimpleNamespace(status_code=200, content=(full if "fredgraph" in url else short).encode())

    monkeypatch.setattr(credit.requests, "get", get)
    x, _ = credit._table("DBAA", credit._pages(tmp_path, "DBAA", False))
    assert sent == [credit.TABLE + "DBAA", credit.GRAPH + "DBAA"] and x.index.equals(WEEK)
    assert credit._table("DBAA", credit._pages(tmp_path, "DBAA", True))[0].equals(x)
    with pytest.raises(ValueError):  # A CSV that disagrees with the table is refused.
        credit._table("DBAA", [short, full.replace(",0.01", ",9.01")])
