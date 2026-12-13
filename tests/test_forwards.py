"""Official forward curves use only observations published for the selected tenor."""
import json

import pytest

import pytest
pytest.importorskip("history.catalog", reason="Needs the A64 core data PR")

from history import forwards, sources


def test_published_registry():
    rows = forwards.universe()
    assert len({r["id"] for r in rows}) == len(rows) == 40
    assert all(s["unit"] == "pips" and s["sub_class"] == "TRADED" and s["bar_type"] == "close" for s in rows)
    assert all(s["source_url"].startswith("https://") and s["source_note"] for s in rows)
    assert {s["tenor"] for s in rows if s["id"].endswith("_O")} == set(forwards.DAYS)
    assert [s["discontinued"] for s in rows if s["id"].endswith("_B")] == ["2021-06-30"] * 4


def test_uk_archive_keeps_paired_fix_and_discontinued_end(monkeypatch):
    row = next(s for s in forwards.universe() if s["id"] == "FWD_GBPUSD_1M_B")
    body = (b"DATE,XUDLDS1,XUDLDS3,XUDLDS6,XUDLDSY,XUDLUSS\n"
            b"29 Jun 2021,2.01,,,,\n30 Jun 2021,1.999,,,,2\n01 Jul 2021,2.01,,,,2\n")
    monkeypatch.setattr(forwards.transport, "get_bytes", lambda url: body)
    ctx = sources.Context([row], "2021-06-29", "2021-07-01", True)
    result = forwards.fetch(ctx, row, ctx.start, ctx.end)
    assert result["primary"] == [["2021-06-30", None, None, None, -10.0]]
    assert result["spot"] == {"2021-06-30": 2.0}
    assert forwards.fetch(ctx, row, row["discontinued"], row["discontinued"]) == result
    with pytest.raises(ValueError):
        forwards.fetch(ctx, row, "2021-07-01", "2021-07-01")


def test_cfets_identity_pip_scale_and_snapshot_dates(monkeypatch):
    from countries import fetch_all
    curve = dict(curveType="USD.JPY", showDateCN="2026-01-02", time="16:30", voArray=[
        dict(tenor="3M", valueDate="2026-04-02", points="25", swapAllPrc="100.25")])
    monkeypatch.setattr(fetch_all, "request_body", lambda key: (json.dumps({"data": curve}), {"http": 200}))
    row = next(s for s in forwards.universe() if s["id"] == "FWD_USDJPY_3M_O")
    ctx = sources.Context([row], "2026-01-02", "2026-01-05", True)
    result = forwards.fetch(ctx, row, ctx.start, ctx.end)
    assert result["primary"] == [["2026-01-02", None, None, None, 25.0]]
    assert result["spot"] == {"2026-01-02": 100}
    with pytest.raises(ValueError):
        forwards.fetch(ctx, row, ctx.end, ctx.end)
    with pytest.raises(ValueError):
        forwards._curve("USDCNY")
    curve["voArray"][0]["valueDate"] = "2026-10-01"
    with pytest.raises(ValueError):
        forwards._curve("USDJPY")
