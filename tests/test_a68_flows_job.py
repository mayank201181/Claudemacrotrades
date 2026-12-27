"""Local-only checks for the foreign flows watchdog and exact release tree."""
import json
import re
import subprocess
import textwrap
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from scripts import desk_health as h
from scripts.flows_release import verify

WF = Path(__file__).resolve().parents[1] / ".github" / "workflows"
NOW = datetime(2026, 12, 14, 23, 15, tzinfo=UTC)


def receipt():
    return dict(version=1, generated_utc="2026-12-14T22:19:00Z", as_of="2026-12-14", week_end="2026-12-11",
                origins=dict(Japan=dict(as_of="2026-12-14", due="2026-12-14", status="ok",
                                        next_due_utc="2026-12-15T22:00:00Z"),
                             Europe=dict(as_of="2026-12-11", due="2026-12-11", status="ok"),
                             Other=dict(as_of=None, due=None, status="unavailable")))


def test_collector_due_at_0715_singapore_and_after_the_asia_poll():
    assert h.flow_run_due(NOW) == NOW.replace(hour=22, minute=7)
    assert h.flow_run_due(NOW - timedelta(seconds=1)) == NOW.replace(hour=12, minute=37)
    assert h.flow_run_due(NOW.replace(hour=13, minute=44)) == NOW.replace(day=13, hour=22, minute=7)
    assert h.flow_run_due(NOW.replace(hour=13, minute=45)) == NOW.replace(hour=12, minute=37)


def test_missed_run_is_red_even_if_dates_look_current(monkeypatch):
    doc = receipt()
    assert h.flows_tab(doc, NOW)["status"] == "ok"
    doc["generated_utc"] = "2026-12-14T21:57:00Z"
    tab = h.flows_tab(doc, NOW)
    assert tab["status"] == "fail" and tab["repair"] == "flows.yml"
    calls = []
    monkeypatch.setattr(h, "runs", lambda *a: [])
    monkeypatch.setattr(h, "post", lambda url, token, data: calls.append((url, data)) or 204)
    prev = None
    for _ in range(4):
        prev = {"repairs": h.repair([tab], NOW, "fixture", prev)}
    assert calls == [(h.API + "/actions/workflows/flows.yml/dispatches", {"ref": "main"})] * 3
    assert prev["repairs"][-1]["result"] == "cap reached"


def test_late_japan_requests_single_refresh_without_exposing_fund_data(monkeypatch):
    doc = receipt()
    doc["origins"]["Japan"]["next_due_utc"] = "2026-12-14T23:15:00Z"
    doc["origins"]["Japan"]["note"] = "forbidden"
    tab = h.flows_tab(doc, NOW)
    assert tab["status"] == "warn" and tab["stale"] == ["Japan"] and tab["repair"] is None
    assert "forbidden" not in json.dumps(tab) and "Flows: Japan behind" in h.issue_ids([tab])
    assert tab["refresh"] == "flows.yml"
    calls = []
    monkeypatch.setattr(h, "runs", lambda *a: [])
    monkeypatch.setattr(h, "post", lambda url, token, data: calls.append((url, data)) or 204)
    assert not h.repair([tab], NOW, "fixture", None)
    after = NOW + timedelta(minutes=45)
    log = h.repair([tab], after, "fixture", None)
    assert log[0]["why"] == "refresh" and log[0]["workflow"] == "flows.yml"
    assert h.repair([tab], after + timedelta(hours=1), "fixture", {"repairs": log}) == log
    assert len(calls) == 1
    doc["origins"]["Europe"]["due"] = "2026-12-14"
    assert h.flows_tab(doc, NOW)["status"] == "fail"
    doc["generated_utc"] = "2026-12-15T01:00:00Z"
    with pytest.raises(ValueError):
        h.flows_tab(doc, NOW)


def test_watchdog_integration_skips_disabled_and_rejects_unreadable(monkeypatch):
    calls = []

    def get(url):
        calls.append(url)
        if "flows-data" in url:
            raise ValueError("sensitive input")
        return {}

    monkeypatch.setattr(h, "get", get)
    monkeypatch.setattr(h, "published", get)
    monkeypatch.setattr(h, "remote", lambda *args: {})
    monkeypatch.setattr(h, "history_tab", lambda *args: dict(tab="History", branch="history", status="ok"))
    monkeypatch.setenv("CHECK_FLOWS", "false")
    assert not any(t["branch"] == "flows" for t in h.check(NOW)["tabs"])
    monkeypatch.setenv("CHECK_FLOWS", "true")
    tab = next(t for t in h.check(NOW)["tabs"] if t["branch"] == "flows")
    assert tab["status"] == "fail" and tab["repair"] == "flows.yml"
    assert calls.count(h.RAW + "/flows-data/flows.json") == 1
    assert "sensitive" not in json.dumps(tab)


def test_dispatch_only_to_main_and_check_exact_commit():
    marker = (WF / "desk-jobs-trigger.yml").read_text()
    assert marker.count("workflows/flows.yml/dispatches") == 1
    script = marker.split("- name: Start foreign equity flows", 1)[1]
    body = textwrap.dedent(re.search(r"run: \|\n((?:          [^\n]*\n)+)", script)[1])
    result = subprocess.run(["bash", "-eu", "-c", 'gh() { echo "$*"; }\n' + body], check=True,
                            env={"REPO": "demo"}, text=True, capture_output=True)
    assert result.stdout.splitlines()[0] == "api -X POST repos/demo/actions/workflows/flows.yml/dispatches -f ref=main"
    job = (WF / "flows.yml").read_text()
    assert "branches: [main]" in job and "github.ref == 'refs/heads/main'" in job and "'flows/**'" in job
    assert "37 12,22 * * *" in job and "'Foreign equity flows'" in (WF / "desk-health.yml").read_text()
    assert job.index("uses: ./.github/actions/restore-technical-fx") < job.index("python -m flows.build")
    assert "cryptography==46.0.3" in job and job.count("secrets.") == 1
    assert "encryption-key: ${{ secrets.HYBRID_CACHE_KEY }}" in job
    assert "NY17_TECHNICALS_ROOT" in job and "cache_vault seal" not in job
    assert job.index("python -m flows.audit out/flows.json") < job.index("python -m scripts.flows_release")
    assert job.index("python -m scripts.flows_release") < job.index("HEAD:refs/heads/flows-data")
    assert all(t not in job for t in ("--force", "upload-artifact", "actions/cache", "git add ."))


def test_reject_even_committed_raw_file_and_regression(tmp_path):
    tree = tmp_path / "candidate"
    tree.mkdir()

    def git(*args):
        subprocess.run(["git", "-C", str(tree), *args], check=True)

    def commit():
        git("add", "--all")
        git("-c", "user.name=fixture", "-c", "user.email=test@example.invalid", "commit", "-qm", "fixture")

    git("init", "-q")
    (tree / "site").mkdir()
    (tree / "site/vercel.json").write_text('{"git":{"deploymentEnabled":false}}\n')
    audited = tmp_path / "audited.json"
    audited.write_text(json.dumps(receipt()))
    (tree / "flows.json").write_bytes(audited.read_bytes())
    commit()
    verify(tree, audited)
    previous = tmp_path / "previous.json"
    prev = receipt()
    prev["origins"]["Europe"]["as_of"] = "2026-12-14"
    previous.write_text(json.dumps(prev))
    with pytest.raises(ValueError, match="Origin"):
        verify(tree, audited, previous)
    raw = tree / "raw.csv"
    raw.write_text("fund,shares,nav,aum\nFAKE,11,22,242\n")
    commit()
    with pytest.raises(ValueError, match="tree"):
        verify(tree, audited)
    raw.unlink()
    (tree / "flows.json").write_text('{"nav":42}')
    commit()
    with pytest.raises(ValueError, match="audited"):
        verify(tree, audited)
