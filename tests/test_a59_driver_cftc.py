"""Synthetic CFTC code coverage, independent of provider ordering and HTTP success."""
import json
from datetime import date

import pandas as pd
import pytest

from drivers_live import audit, build as dv
from scripts import freshness


@pytest.fixture
def reports(monkeypatch):
    weeks = pd.date_range("2026-06-02", periods=12, freq="W-TUE").date
    rows = [dict(cftc_contract_market_code=code, report_date_as_yyyy_mm_dd=str(day),
                 lev_money_positions_long=str(1000 * i), lev_money_positions_short="0",
                 asset_mgr_positions_long="0", asset_mgr_positions_short="0")
            for i, day in enumerate(weeks) for _, code, *_ in dv.CFTC_FX]
    units = pd.Series(1., index=weeks)
    monkeypatch.setattr(dv, "yahoo", lambda sym: units)

    def read(reports):
        monkeypatch.setattr(dv, "get", lambda *a, **kw: json.dumps(reports))
        return dv.cftc_usd({k: units for _, _, _, k, _ in dv.CFTC_FX if k})

    assert set(read(rows)) == {"lev", "am"}
    return rows, read


def test_duplicate_contract_cannot_replace_absent_currency(reports):
    rows, read = reports
    with pytest.raises(ValueError, match="incomplete"):
        read(rows[:-1] + [rows[-7]])


def test_week_change_does_not_bridge_dropped_report(reports):
    rows, read = reports
    doc = read(rows[:-8] + rows[-7:])
    assert doc["lev"]["chg_1w"] is None
    assert doc["am"]["chg_4w"] is not None


def test_empty_http_success_cannot_pass_silently(reports):
    _, read = reports
    with pytest.raises(ValueError, match="incomplete"):
        read([])


def test_missing_groups_reach_page_and_ledger(tmp_path, monkeypatch):
    monkeypatch.setattr(dv, "YAHOO", {})
    monkeypatch.setattr(dv, "ust2y", lambda: pd.Series(dtype=float))
    monkeypatch.setattr(dv, "cftc_usd", lambda px: {})
    doc = dv.build(tmp_path)
    assert any("CFTC" in warning for warning in doc["failures"])
    assert doc["dollar"]["cftc"] == {"lev": None, "am": None}
    audit.audit(tmp_path / "drivers.json")
    flags = {r["id"]: r["status"] for r in freshness.drivers(doc, tmp_path, date(2026, 12, 12))}
    for key in ("lev", "am"):
        assert flags["dollar/CFTC/" + key] == "unavailable"
