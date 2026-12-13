"""Offline checks for History. All action requests and dispatches use doubles."""
import json
import re
import subprocess
import textwrap
from datetime import UTC, datetime
from pathlib import Path

import pytest

from scripts import desk_health as h

NOW = datetime(2026, 12, 14, 23, 30, tzinfo=UTC)  # Tue 07:30 SGT, Monday due
EXPECTED = h.expected_session(NOW)
WORKFLOWS = Path(__file__).resolve().parents[1] / ".github" / "workflows"


def fake_actions(monkeypatch, summary, latest="success"):
    def query(url, token):
        assert token == "fixture"
        if url.endswith("/actions/runs/19/jobs?filter=latest"):
            return {"jobs": [{"conclusion": "success", "steps": [
                {"name": "Set up job", "conclusion": "success"},
                {"name": summary, "conclusion": "success"},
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


def test_missed_history_reaches_health_output_without_leaking_details(monkeypatch, tmp_path):
    fake_actions(monkeypatch, "History 2026-12-11 total=20 stale=2 failed=0")
    actions = h.get

    def remote(branch, root, _):
        if branch == "countries":
            (root / branch).mkdir()
            (root / branch / "countries.json").write_text(json.dumps(dict(
                fetch_utc=NOW.isoformat(), rows=[], as_of=EXPECTED.isoformat())))
        return {"series": [dict(id="USDJPY", calendar="FX", status="fresh", last=EXPECTED.isoformat())]}

    def get(url, token=None):
        if url.endswith("/cftc.json"):
            return {"meta": {"report_date": "2026-12-08"}}
        if url.endswith("/labels.json"):
            return {"rows": [dict(asset="USDJPY", cls="fx", last_date=EXPECTED.isoformat())]}
        return actions(url, token)

    monkeypatch.setattr(h, "get", get)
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
    assert all(x not in job for x in ("git push", "upload-artifact", "actions/cache/save", "contents: write"))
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
