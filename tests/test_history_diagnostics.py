"""Counts-only Actions summary, including unsuccessful refreshes. No network."""
from datetime import UTC, datetime
from urllib.error import HTTPError, URLError

import pytest

from history.diagnostics import PUBLISHERS, failure_code, render_summary, write_summary
from history.extensions import universe
from history.catalog import universe as historical_records
from history.run import refresh
from history.store import unpack


def test_all_primary_publishers_have_explicit_labels():
    assert {s["source"] for s in universe()} <= PUBLISHERS.keys()


def test_closed_failure_vocabulary_and_storage_attribution():
    class SourceBlocked(Exception):
        code = "http_403"

    assert failure_code(SourceBlocked()) == "http_403"
    assert failure_code(type("Cooldown", (RuntimeError,), {"code": "cooldown"})()) == "cooldown"
    assert failure_code(URLError(TimeoutError())) == "timeout"
    assert failure_code(URLError("private")) == "network"
    assert failure_code(ValueError("private")) == "invalid_data"
    assert failure_code(HTTPError("private", 429, "private", {}, None)) == "http_429"
    assert failure_code(RuntimeError("looks like http_403")) == "other"
    text = render_summary([dict(source="EIA")], [dict(status="failed")],
                          [dict(phase="stage", failure="HTTPError", failure_code="http_403")])
    assert "- eia: 1 stage" in text and "http_403" not in text


def test_counts_only_even_with_private_fields_and_unknown_labels():
    private = "2026-12-11 / 81234.567\nhttps://example.invalid/"
    specs = [dict(source=private, id=private, feed=private),
             dict(source="Investing.com", id=private, symbol=private)]
    rows = [dict(status=private, last=private, rows=81234, next=[private]),
            dict(status="blocked", raw_lag=81234, stale=81234, checked=private)]
    results = [dict(failure=private, failure_code=private, phase=private, warnings=[private]),
               dict(failure=private, failure_code="http_403", phase="fetch", dates=[private])]
    assert render_summary(specs, rows, results) == (
        "## History series by primary source\n\n"
        "| source | total | succeeded | failed | blocked | raw_lagged | stale |\n"
        "|---|---:|---:|---:|---:|---:|---:|\n"
        "| investing | 1 | 0 | 1 | 1 | 1 | 1 |\n"
        "| other | 1 | 0 | 1 | 0 | 0 | 0 |\n\n"
        "### Failure classes\n\n- investing: 1 http_403\n- other: 1 other\n")


def test_cadence_print_and_spot_checks_count_series_once():
    specs = ([dict(source="SNB")] * 2 + [dict(source="DTCC FX ATM estimate")] * 5 +
             [dict(source="Yahoo hourly, NY 17:00", feed="nyhour")] * 3)
    rows = [dict(raw_lag=2, normal_lag=2, stale=0, status="ok"),
            dict(raw_lag=3, normal_lag=2, stale=1, status="ok"),
            dict(cadence="print", raw_lag=60, stale=0, rows=100, status="ok"),
            dict(cadence="print", raw_lag=61, stale=0, rows=100, status="ok"),
            dict(cadence="print", status="no_prints"),
            dict(cadence="print", status="below_depth"),
            dict(cadence="print", status="unavailable"),
            *[dict(status="mismatch")] * 3]
    results = [dict(overlap=2, mismatches=1), *[{}] * 5,
               dict(failure="TimeoutError", failure_code="timeout"),
               dict(overlap=81234, mismatches=81234, current_mismatches=0, current_overlap=0),
               dict(overlap=200, mismatches=89, current_mismatches=1, current_overlap=1),
               dict(overlap=7, mismatches=2)]
    text = render_summary(specs, rows, results)
    assert "| snb | 2 | 2 | 0 | 0 | 2 | 1 |" in text
    assert "| dtcc_vol | 2 | 1 | 1 | 1 |" in text
    assert "- dtcc_vol: 1 timeout" in text
    assert "| before | 3 | 3 |\n| after | 2 | 2 |" in text and "81234" not in text


@pytest.mark.parametrize("outage", [False, True])
def test_workflow_summary_survives_outage_and_preserves_health(monkeypatch, tmp_path, capsys, outage):
    class Provider:
        def prepare(self, *args):
            return self

        def fetch(self, ctx, spec, lower, expected):
            if outage or spec["id"] != specs[0]["id"]:
                raise HTTPError("private", 403, "private", {}, None)
            return dict(primary=[[expected, None, None, None, len(specs)]])

    class Store:
        def transfer(self, payload=None, **params):
            if "receipt" in params:
                self.receipt = unpack(payload)

    store = Store()
    specs = [s for s in historical_records() if s["source"] == "Investing.com"][:3]
    path = tmp_path / "summary"
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(path))

    def run():
        return refresh(store, specs, Provider(), "full", "1-1", datetime(2026, 12, 13, 11, tzinfo=UTC))

    if outage:
        with pytest.raises(RuntimeError):
            run()
    else:
        summary = run()
        assert set(summary) == {"asof", "total", "stale", "failed"}
        assert (summary["total"], summary["failed"]) == (3, 2)
    failed = 3 if outage else 2
    text = path.read_text()
    assert f"| investing | 3 | {3 - failed} | {failed} |" in text
    assert f"- investing: {failed} http_403" in text
    assert str(store.receipt["asof"]) not in text
    assert all(s["id"] not in text for s in specs)
    assert "private" not in text and capsys.readouterr() == ("", "")


def test_optional_summary_does_not_require_an_actions_runner(monkeypatch, tmp_path):
    monkeypatch.delenv("GITHUB_STEP_SUMMARY", raising=False)
    write_summary([], [], [])
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(tmp_path))
    write_summary([], [], [])


def test_prior_clock_uses_original_cutoff_and_exposes_counts_only(monkeypatch, tmp_path):
    from history import engine
    previous = {str(i): dict(expected="2026-12-11", last="private", stale=int(i < 2),
                             rows=int(i < 2), status="ok" if i < 2 else "unavailable")
                for i in range(3)}

    def regrade(row, expected, forward):
        assert expected == row["expected"] and forward == []
        row.update(cadence="print", raw_lag=61 if row["rows"] else 0, stale=0)
        return row

    monkeypatch.setattr(engine, "freshness", regrade)
    path = tmp_path / "summary"
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(path))
    write_summary([{}], [dict(cadence="daily")], [{}], previous)
    text = path.read_text()
    assert "| 2 | 0 | 2 | 2 | 1 | 1 |" in text
    assert "2026-" not in text and "private" not in text and previous["0"]["stale"] == 1


def test_failure_class_uses_explicit_typed_cause_only():
    exc = ValueError("unavailable")
    exc.__cause__ = HTTPError("private", 503, "private", {}, None)
    assert failure_code(exc) == "http_503"


def test_provider_denials_count_only_fetch_failures_as_blocked():
    specs = [dict(source="Investing.com")] * 3
    rows = [dict(status="unavailable")] * 3
    audits = [dict(phase=phase, failure="private", failure_code=code)
              for phase, code in (("fetch","blocked"), ("fetch","http_403"), ("stage","http_403"))]
    assert "| investing | 3 | 0 | 3 | 2 |" in render_summary(specs, rows, audits)


def test_investing_incident_count_is_separate_from_other_primaries():
    specs = [s for s in historical_records() if s["feed"] == "investing"]
    results = [{} if s["asset_class"] == "Rates" and s["sub_class"] == "Government"
               else {"failure":"private", "phase":"fetch"} for s in specs]
    rows = [dict(status="failed" if audit else "ok") for audit in results]
    text = render_summary(specs, rows, results)
    assert "| benchmarks_and_indices | 98 | 91 | 7 |" in text
    assert "| other | 4 | 0 | 4 |" in text
    assert "private" not in text and "| investing | 102 | 91 | 11 |" in text
