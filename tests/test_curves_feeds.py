"""Synthetic official-curve parser checks. No dated market series in Git."""
from datetime import UTC, datetime
from io import BytesIO
from zipfile import ZipFile

import openpyxl
import pytest

from history import curves, engine, sources


def spec(symbol):
    return next(s for s in curves.universe() if s["id"] == symbol)


def context():
    return sources.prepare([], "1800-01-01", "2026-12-11", True)


def test_official_nodes_are_distinct_and_private():
    entries = curves.universe()
    ids = {s["id"] for s in entries}
    assert len(ids) == len(entries)
    assert {"CRV_UK_OIS_7Y", "CRV_JP_GOV_40Y", "CRV_HU_IRS_20Y"} <= ids
    assert "CRV_UK_OIS_30Y" not in ids
    for s in entries:
        assert s["unit"] == "%" and s["bar_type"] == "close"
        assert s["source_url"].startswith("https://") and s["source_note"]
        assert bool(s["second"]) == bool(s["second_source_url"])
        engine.observation(s, datetime(2026, 12, 13, tzinfo=UTC))


def test_official_negative_and_zero_rates_are_not_blank(monkeypatch):
    sample = b'"";tag;flag\n2024-01-02;-0,07;\n2024-01-03;.;\n2024-01-04;0;'
    monkeypatch.setattr(curves, "_get", lambda *args: sample)
    packet = curves.fetch(context(), spec("CRV_DE_GOV_3Y"), "2024-01-01", "2024-01-04")
    assert [r[-1] for r in packet["primary"]] == [-.07, 0]
    assert all(r[1:4] == [None]*3 for r in packet["primary"])


def test_uk_archive_fractional_roundoff_and_maturity_boundaries():
    wb = openpyxl.Workbook()
    sheet = wb.active
    sheet.title = "2. spot curve"
    sheet.append(["years:", 1 / 12, 0.5, 2, 4.999999999999999])
    sheet.append([datetime(2025, 1, 2), 55, 2.1, None, -0.01])
    sheet.append(["Refresh", 33, 44, 55, 66])
    raw, stream = BytesIO(), BytesIO()
    wb.save(raw)
    with ZipFile(stream, "w") as z:
        z.writestr("OIS daily data_2009 to 2015.xlsx", raw.getvalue())
    rates = curves._boe_archive(stream.getvalue(), "OIS")
    assert set(rates) == {0.5, 5}
    assert rates[5] == {"2025-01-02": -0.01}
    assert not curves._boe_archive(stream.getvalue(), "GOV")


def test_adb_latest_cannot_be_relabelled_or_carried(monkeypatch):
    xml = (b'<rows><head><column>Tenor</column><column>Latest (2025-01-02)</column></head>'
           b'<row><cell>2 year</cell><cell>1.1</cell><cell>99</cell></row></rows>')
    monkeypatch.setattr(curves, "_get", lambda *_: xml)
    s = spec("CRV_KR_GOV_2Y")
    data = curves.fetch(context(), s, "2025-01-01", "2025-01-03")
    assert data["primary"] == [["2025-01-02", None, None, None, 1.1]]
    with pytest.raises(ValueError):
        curves.fetch(context(), s, "2025-01-03", "2025-01-04")


def test_h15_extends_only_before_treasury(monkeypatch):
    s = spec("CRV_US_GOV_2Y")
    monkeypatch.setattr(curves.market, "_treasury", lambda *args: ({"1990-01-03": 1.01}, {}))
    monkeypatch.setattr(curves, "_get", lambda *_: b"observation_date,DGS2\n1989-12-29,1\n1990-01-03,2\n")
    data = curves.fetch(context(), s, "1989-01-01", "1990-01-03")
    record, body, receipt = engine.merge(s, None, data, "1990-01-03", True)
    assert body["c"] == [1, 1.01]
    assert record["splice"] == "1990-01-03"
    assert receipt["mismatches"] == 1
