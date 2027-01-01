"""Offline checks for History. All action requests and dispatches use doubles."""
import json
import re
import subprocess
import textwrap
from datetime import UTC, datetime
from pathlib import Path

import pytest

from history.diagnostics import issue_marker
from scripts import desk_health as h

NOW = datetime(2026, 12, 14, 23, 30, tzinfo=UTC)  # Tue 07:30 SGT, Monday due
EXPECTED = h.expected_session(NOW)
WORKFLOWS = Path(__file__).resolve().parents[1] / ".github" / "workflows"


def fake_actions(monkeypatch, summary, latest="success", extra=()):
    def query(url, token):
        assert token == "fixture"
        if url.endswith("/actions/runs/19/jobs?filter=latest"):
            return {"jobs": [{"conclusion": "success", "steps": [
                {"name": "Set up job", "conclusion": "success"},
                {"name": summary, "conclusion": "success"},
                *[{"name": name, "conclusion": "success"} for name in extra],
            ]}]}
        assert url.endswith("/actions/workflows/history.yml/runs?per_page=10&branch=main")
        def run(n, conclusion, branch="main"):
            return dict(id=n, status="completed", head_branch=branch, event="workflow_dispatch",
                        created_at="2026-12-14T22:10:00Z", conclusion=conclusion)
        rows = [run(19, "success")]
        if latest != "success":
            rows.insert(0, run(20, latest))
        return {"workflow_runs": [run(21, "success", "test-branch"), *rows]}

    monkeypatch.setattr(h, "get", query)


def test_history_distinct_overdue_or_failed_sources_through_jobs_api(monkeypatch):
    specs = [dict(source=source) for source in (
        "Investing.com", "Investing.com", "Investing.com", "SNB", "Bank of England",
        "DTCC FX ATM estimate", "DTCC FX ATM estimate", "DTCC FX ATM estimate", "DTCC FX ATM estimate")]
    rows = [dict(stale=2), dict(stale=1), dict(stale=0),
            dict(raw_lag=7, normal_lag=7, stale=0), dict(cadence="archive", stale=1),
            dict(cadence="print", status="no_prints"), dict(cadence="print", status="below_depth"),
            dict(cadence="print", raw_lag=90), dict(cadence="print", status="failed")]
    results = [dict(failure="private") if i in (0, 2, 8) else {} for i in range(len(rows))]
    value = issue_marker(specs, rows, results)
    assert value == "5 investing=3 boe=1 dtcc_vol=1"
    job = (WORKFLOWS / "history.yml").read_text()
    label = next(line.split("name: ")[1] for line in job.splitlines() if "- name: History issues=" in line)
    marker = label.replace("${{ steps.publish.outputs.issues }}", value)
    fake_actions(monkeypatch, "History 2026-12-14 total=9 stale=3 failed=3", extra=[marker])
    tab = h.history_tab("fixture", EXPECTED, NOW)
    assert tab["affected"] == 5 and tab["status"] == "warn" and tab["repair"] is None
    assert tab["top_sources"] == {"investing": 3, "boe": 1, "dtcc_vol": 1}

    # Exercise the real Actions check with local variables, including the empty case.
    # Run only this step's indented shell. A later workflow step is not shell input.
    script = textwrap.dedent(re.search(r"run: \|\n((?:          [^\n]*\n)+)", job.split(label, 1)[1])[1])
    for text, ok in ((value, True), ("0", True), ("4 investing=4", True), ("4 url=x", False)):
        result = subprocess.run(["bash", "-eu", "-c", script], env={"ISSUES": text}, check=False)
        assert (result.returncode == 0) == ok


def test_source_marker_ignores_illiquid_print_age_and_caps_tied_publishers():
    assert issue_marker([{}], [dict(cadence="print", raw_lag=88, stale=88)], [{}]) == "0"
    specs = [dict(source=s) for s in ("SNB", "EIA", "RBA", "RBNZ", "https://private.invalid")]
    assert issue_marker(specs, [dict(stale=1)] * 5, [{}] * 5) == "5 eia=1 other=1 rba=1"


@pytest.mark.parametrize("extra", [
    [], ["History issues=5 private=5"], ["History issues=4 snb=1"], ["History issues=0"],
    ["History issues=4 snb=2 snb=2"], ["History issues=6 snb=6"],
    ["History issues=4 snb=4", "History issues=4 eia=4"],
    ["History issues=4 snb=4\nprivate"], ["History issues=4 snb=3 eia=2"],
])
def test_unknown_or_invalid_details_cannot_replace_original_receipt(monkeypatch, extra):
    fake_actions(monkeypatch, "History 2026-12-14 total=10 stale=3 failed=2", extra=extra)
    tab = h.history_tab("fixture", EXPECTED, NOW)
    assert tab["status"] == "warn" and tab["stale"] == 3 and tab["failed"] == 2
    assert "top_sources" not in tab and "affected" not in tab and "private" not in json.dumps(tab)


def test_history_missed_run_requires_bounded_append_even_if_last_count_was_zero(monkeypatch):
    fake_actions(monkeypatch, "History 2026-12-11 total=20 stale=0 failed=0")
    tab = h.history_tab("fixture", EXPECTED, NOW)
    assert tab["status"] == "fail" and tab["repair"] == "history.yml"
    assert tab["as_of"] == "2026-12-11" and tab["expected"] == "2026-12-14"
    requests = []
    monkeypatch.setattr(h, "post", lambda url, token, payload: requests.append((url, payload)) or 204)
    prev = {}
    for _ in range(h.MAX_DISPATCH + 1):
        prev = {"repairs": h.repair([tab], NOW, "fixture", prev)}
    assert prev["repairs"][-1]["result"] == "cap reached"
    assert requests == [(h.API + "/actions/workflows/history.yml/dispatches",
                         {"ref": "main", "inputs": {"mode": "append"}})] * h.MAX_DISPATCH


def test_history_weekend_and_source_warnings_do_not_trigger_rebuilds(monkeypatch):
    sunday = datetime(2026, 12, 13, 3, 0, tzinfo=UTC)
    fake_actions(monkeypatch, "History 2026-12-11 total=20 stale=0 failed=0")
    assert h.history_tab("fixture", h.expected_session(sunday), sunday)["status"] == "ok"
    fake_actions(monkeypatch, "History 2026-12-14 total=20 stale=3 failed=1")
    tab = h.history_tab("fixture", EXPECTED, NOW)
    assert tab["status"] == "warn" and tab["repair"] is None
    assert (tab["rows"], tab["stale"], tab["failed"]) == (20, 3, 1)
    assert h.issue_ids([tab]) == ["History: stale or unavailable series"]


def test_history_failed_after_success_preserves_counts_and_alerts(monkeypatch):
    fake_actions(monkeypatch, "History 2026-12-14 total=20 stale=2 failed=0", "failure")
    tab = h.history_tab("fixture", EXPECTED, NOW)
    assert tab["status"] == "fail" and tab["repair"] == "history.yml" and tab["stale"] == 2
    assert "failed" in tab["error"]


def test_run_replaced_in_the_queue_is_no_failure(monkeypatch):
    """1 Jan 2027: a push replaced the waiting History run and the tab turned red for more than an hour."""
    def run(n, status, conclusion, created, updated):
        return dict(id=n, status=status, conclusion=conclusion, head_branch="main", event="push", html_url="u",
                    created_at=f"2026-12-14T{created}Z", updated_at=f"2026-12-14T{updated}Z")
    done = run(1, "completed", "success", "20:10:00", "21:35:00")
    gone = run(3, "completed", "cancelled", "22:38:22", "22:58:38")
    newer = run(4, "pending", None, "22:58:37", "22:58:38")
    fake_actions(monkeypatch, "History 2026-12-14 total=20 stale=0 failed=0")
    receipt = h.get
    monkeypatch.setattr(h, "WORKFLOW", {"history": "history.yml", "flows": "flows.yml"})
    monkeypatch.setattr(h, "flows_enabled", lambda: False)
    monkeypatch.setattr(h, "get", lambda url, token: {"workflow_runs": rows} if "/runs?" in url
                        else receipt(url.replace("/runs/1/", "/runs/19/"), token))
    rows = [newer, gone, done]
    assert h.history_tab("fixture", EXPECTED, NOW)["status"] == "ok" and h.failing_runs("fixture") == []
    # Stopped with nothing in its place, or by its own failure: still red.
    for rows in ([gone, done], [newer, dict(gone, conclusion="failure"), done],
                 [dict(newer, created_at="2026-12-14T23:20:00Z"), gone, done]):
        assert h.history_tab("fixture", EXPECTED, NOW)["status"] == "fail" and len(h.failing_runs("fixture")) == 1


def test_missed_history_reaches_health_output_without_leaking_details(monkeypatch, tmp_path):
    fake_actions(monkeypatch, "History 2026-12-11 total=20 stale=2 failed=0")
    actions = h.get

    def remote(branch, root, _):
        if branch == "countries":
            (root / branch).mkdir()
            (root / branch / "countries.json").write_text(json.dumps(dict(
                fetch_utc=NOW.isoformat(), rows=[dict(st="ok", d=EXPECTED.isoformat())], as_of=EXPECTED.isoformat())))
        return {"series": [dict(id="USDJPY", calendar="FX", status="fresh", last=EXPECTED.isoformat())]}

    def get(url, token=None):
        if url.endswith("/cftc.json"):
            return {"meta": {"report_date": "2026-12-08"}, "rows": [dict(d="2026-12-08")]}
        if url.endswith("/labels.json"):
            return {"rows": [dict(asset="USDJPY", cls="fx", last_date=EXPECTED.isoformat())]}
        if url.endswith(("/alt.json", "/asiaflows.json")):
            return {"built_at": NOW.isoformat(), "series": [
                dict(id="fixture_row", as_of=EXPECTED.isoformat(), max_lag=7)]}
        if url.endswith("/nextdays-data/nextdays.json"):
            return dict(built_at=NOW.isoformat(), markets=["USDJPY"], sources={"calendar": "ok"}, events=[])
        if url.endswith("/flowcal-data/flowcal.json"):
            return dict(built_at=NOW.isoformat(), sources={"tw": {"state": "ok"}}, rows=[{}])
        if url.endswith("/seasonality-data/meta.json"):
            return dict(generated=NOW.isoformat(), asof=EXPECTED.isoformat(), series=[{}])
        if url.endswith("/seasonality-data/moves.json"):
            return dict(built_at=NOW.isoformat(), asof=EXPECTED.isoformat(), rows=[{}])
        if url.endswith("/analogs-data/index.json"):
            return dict(cutoff=NOW.isoformat(), universe=[{"rev": "v1"}])
        if url.endswith("/technicals-h4-data/moves_h4.json"):
            return dict(built_at=NOW.isoformat(), bar_end=h.moves_grid_due(NOW).isoformat(), rows=[{}])
        if url.endswith("/technicals-h4-data/h4.json"):
            return dict(generated_utc=NOW.isoformat(), assets={"X": {}})
        return actions(url, token)

    monkeypatch.setenv("CHECK_FLOWS", "false")  # Separate integration in test_a68_flows_job.py.
    monkeypatch.setattr(h, "get", get)
    monkeypatch.setattr(h, "published", get)
    monkeypatch.setattr(h, "remote", remote)
    monkeypatch.setattr(h, "failing_runs", lambda _: [])
    doc = h.check(NOW, token="fixture", work=tmp_path)
    assert doc["status"] == "fail" and [t["tab"] for t in doc["tabs"] if t["status"] != "ok"] == ["History"]
    assert next(t for t in doc["tabs"] if t["tab"] == "History")["stale"] == 2
    assert any(issue.startswith("History: behind") for issue in doc["new_today"])
    assert "fixture" not in json.dumps(doc)


@pytest.mark.parametrize("bad", [
    "History 2026-12-14 total=20 stale=21 failed=0",
    "History 2026-12-14 total=20 stale=0 failed=0 hidden-provider-error",
    "History 2026-12-15 total=20 stale=0 failed=0",
])
def test_receipt_must_be_complete_plausible_and_count_only(monkeypatch, bad):
    fake_actions(monkeypatch, bad)
    tab = h.history_tab("fixture", EXPECTED, NOW)
    assert tab["status"] == "fail" and tab["repair"] is None and tab["rows"] is None
    assert "hidden-provider" not in json.dumps(tab)


def test_history_workflow_is_private_and_dispatch_is_main_only():
    job = (WORKFLOWS / "history.yml").read_text()
    assert "branches: [main]" in job and "'history/**'" in job
    assert "if: github.ref == 'refs/heads/main'" in job and "id-token: write" in job
    assert "default: full" in job and "inputs.mode || 'full'" in job
    assert "contents: read" in job and "persist-credentials: false" in job
    assert all(x not in job for x in ("git push", "actions/cache/save", "contents: write"))
    # Only guarded derived outputs. Never upload a raw directory, input or index.
    assert job.count("upload-artifact") == 2
    assert """        if: steps.ny17_receipt.outcome == 'success'
        continue-on-error: true
        uses: actions/upload-artifact@v4
        with:
          name: ny17-history-${{ github.run_id }}-${{ github.run_attempt }}
          path: ${{ runner.temp }}/ny17-receipt.json
          retention-days: 7
          if-no-files-found: error
""" in job
    assert """        if: steps.seasonality.outcome == 'success'
        uses: actions/upload-artifact@v4
        with:
          name: seasonality
          path: ${{ runner.temp }}/seasonality
""" in job
    assert 'out="$RUNNER_TEMP/seasonality"' in job and 'python -m seasonality.build --out "$out"' in job
    assert "'History'" in (WORKFLOWS / "desk-health.yml").read_text()
    # Parse the actual dynamic step label so a rename cannot silently strand the watchdog.
    label = next(line.split("name: ")[1] for line in job.splitlines() if "- name: History " in line)
    values = {"asof": "2026-12-14", "total": "20", "stale": "3", "failed": "1"}
    assert re.sub(r"\$\{\{ steps.publish.outputs.(\w+) \}\}", lambda m: values[m[1]], label) == (
        "History 2026-12-14 total=20 stale=3 failed=1")


def test_marker_and_old_branch_bridge_dispatch_exactly_once():
    # No external gh process or network. Exercise both scripts with a shell double.
    marker = (WORKFLOWS / "desk-jobs-trigger.yml").read_text()
    bridge = (WORKFLOWS / "history-marker.yml").read_text()
    assert "types: [requested]" in bridge and "actions/checkout" not in bridge
    assert "head_repository.full_name == github.repository" in bridge
    def dispatches(yaml_text, branch_yaml):
        script = textwrap.dedent(re.search(r"run: \|\n((?:          [^\n]*\n)+)", yaml_text)[1])
        stub = """
        gh() {
          case "$*" in
            *contents/*) printf '%s' "$MARKER";;
            *dispatches*) echo "request $*";;
            *) exit 92;;
          esac
        }
        """
        result = subprocess.run(["bash", "-eu", "-c", stub + script], check=True, capture_output=True,
                                text=True, env={"REPO": "desk", "GITHUB_REPOSITORY": "desk", "SHA": "rev",
                                                "MARKER": branch_yaml, "PATH": "/usr/bin:/bin"})
        return [s for s in result.stdout.splitlines() if s.startswith("request ")]
    target = "request api -X POST repos/desk/actions/workflows/history.yml/dispatches -f ref=main -f inputs[mode]=append"
    calls = dispatches(marker, "")
    assert calls.count(target) == 1 and len(calls) == 5
    assert all("inputs[" not in call for call in calls if call != target)
    assert dispatches(bridge, marker) == []
    assert dispatches(bridge, "for w in hybrid.yml drivers.yml; do") == [target]
