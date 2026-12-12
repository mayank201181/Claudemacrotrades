"""No external requests. Interrupt the live code paths before any expensive build."""
import json
import runpy
import sys

import pytest

from hybrid import collect, scanner
from vol import audit, cboe, daily, sources, verify_cboe, views

DAY = "2026-12-11"


class Continued(Exception):
    pass


def proceed(*args, **kwargs):
    raise Continued


def test_hybrid_command_requires_due_observations(tmp_path, monkeypatch):
    monkeypatch.delitem(sys.modules, "hybrid.daily", raising=False)
    rows = [dict(symbol="EURUSD", status="ok", stale=False, last_date="2026-12-10")]
    monkeypatch.setattr(collect, "collect", lambda *args, **kwargs: (tmp_path, rows))
    monkeypatch.setattr(scanner, "scan_all", proceed)
    args = ["hybrid.daily", "--cache", str(tmp_path / "cache"),
            "--out", str(tmp_path / "out"), "--as-of", DAY]
    monkeypatch.setattr(sys, "argv", args)
    with pytest.raises(ValueError, match="no current"):
        runpy.run_module("hybrid.daily", run_name="__main__")
    # A retained session on a closed day or a verified same-day repeat is fine.
    for day in ("2026-12-25", DAY):
        args[-1] = day
        rows[0]["last_date"] = "2026-12-24" if day.endswith("-25") else day
        with pytest.raises(Continued):
            runpy.run_module("hybrid.daily", run_name="__main__")


def test_vol_carried_or_empty_catalog_cannot_advance_date(tmp_path, monkeypatch):
    monkeypatch.setattr(daily, "rebuild_hybrid_if_needed", lambda *a: "fixture")
    rows = [dict(symbol="SPX", status="carried", stale=True, last_date=DAY)]
    monkeypatch.setattr(sources, "refresh", lambda *args, **kwargs: rows)
    monkeypatch.setattr(cboe, "fetch", proceed)
    def run():
        daily.run(tmp_path, tmp_path/"raw", None, tmp_path/"out", DAY, 1)
    with pytest.raises(ValueError, match="no current"):
        run()
    rows.clear()
    with pytest.raises(ValueError, match="empty"):
        run()
    assert not (tmp_path/"out").exists()


def test_audit_requires_full_ticker_set_including_explicit_missing(tmp_path):
    index = dict(schema=1, as_of=DAY, universe=[], dtcc={}, cboe=[],
                 coverage=dict(universe=0, series_tenors=0),
                 brief={k: [] for k in audit.BRIEFS},
                 views=dict(tenors=list(audit.TENORS), histories=list(views.HIST),
                            snapshot_fields=list(views.FIELDS), evolving_metrics=list(views.METRICS),
                            paths=audit.VIEW_PATHS))
    with pytest.raises(ValueError, match="Cboe"):
        audit.catalog(index)
    _, index["cboe"] = cboe.fetch(tmp_path, DAY, refresh=False)
    assert audit.catalog(index) == set()
    index["cboe"].pop()
    with pytest.raises(ValueError, match="Cboe"):
        audit.catalog(index)


def test_independent_official_check_cannot_pass_zero_comparisons(tmp_path, monkeypatch):
    path = tmp_path / "vol.json"
    path.write_text(json.dumps({"cboe": []}))
    monkeypatch.setattr(sys, "argv", ["check", "--publication", str(path), "--as-of", DAY,
                                      "--output", str(tmp_path / "checks.csv")])
    with pytest.raises(SystemExit, match="Cboe"):
        verify_cboe.main()
