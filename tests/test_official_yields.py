from datetime import date, datetime
from io import BytesIO
from math import exp
from zipfile import ZipFile

import pytest
from openpyxl import Workbook

from hybrid import market_sources, official_yields as official

START = date(2026, 12, 1)
END = date(2026, 12, 4)


def curve_book():
    book = Workbook()
    sheet = book.active
    sheet.title = "4. spot curve"
    sheet.append(["years:", *(k / 2 for k in range(1, 21))])
    # A blank discount node must not be interpolated, including at the cutoff.
    for d in (2, 3, 4, 7):
        nodes = [3.0] * 20
        if d == 4:
            nodes[9] = None
        sheet.append([datetime(2026, 12, d), *nodes])
    xlsx = BytesIO()
    book.save(xlsx)
    nested = BytesIO()
    with ZipFile(nested, "w") as archive:
        archive.writestr("GLC Nominal daily data current month.xlsx", xlsx.getvalue())
    return nested.getvalue()


def test_boe_newer_workbook_and_later_primary_revision(monkeypatch):
    published = {"2026-12-02": 3.1}
    monkeypatch.setattr(market_sources, "_boe", lambda *_: (published, {"url": "source"}))
    monkeypatch.setattr(official.transport, "get_bytes", lambda *args, **kwargs: curve_book())
    rows, meta = official.observed("UK10Y", START, END)
    assert set(rows) == {"2026-12-02", "2026-12-03"}
    assert rows["2026-12-02"] == 3.1
    assert rows["2026-12-03"] == pytest.approx(200 * (exp(0.03 / 2) - 1))
    assert meta["provider"] == official.BOE_FITTED
    assert meta["observation_sources"] == {"2026-12-03": official.BOE_FITTED}
    published["2026-12-03"] = 3.2
    rows, meta = official.observed("UK10Y", START, END)
    assert rows["2026-12-03"] == 3.2
    assert meta["provider"] == official.BOE_PAR


def test_boe_damaged_workbook_preserves_real_release(monkeypatch):
    monkeypatch.setattr(market_sources, "_boe", lambda *_: ({"2026-12-02": 3}, {"url": "source"}))
    monkeypatch.setattr(official.transport, "get_bytes", lambda *args, **kwargs: b"invalid zip")
    rows, meta = official.observed("UK10Y", START, END)
    assert rows == {"2026-12-02": 3}
    assert meta["provider"] == official.BOE_PAR


def test_official_calendar_and_noon_exclusion(monkeypatch):
    values = {"2026-11-30": 2, "2026-12-01": float("nan"), "2026-12-04": 4, "2026-12-07": 3}
    monkeypatch.setattr(market_sources, "_treasury", lambda *_: (values, {"fixing": "par"}))
    rows, meta = official.observed("US10Y", START, END)
    assert rows == {"2026-12-04": 4}
    assert meta["provider"] == official.TREASURY_PROVIDER
    with pytest.raises(ValueError, match="No official end-of-day"):
        official.observed("DE2Y", START, END)
