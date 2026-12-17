"""Exercise the actual marker and cold feed commands without external calls."""
from datetime import UTC, datetime, timedelta
import json
from pathlib import Path
import re
import subprocess
import textwrap
from types import SimpleNamespace

import pytest

from attention import morning as m

START = datetime(2026, 12, 16, 22, 7, tzinfo=UTC)
WF = Path(__file__).resolve().parents[1] / ".github/workflows"


def test_deadlines_and_manual_refresh(monkeypatch):
    assert m.deadline(START).strftime("%H:%M") == "06:34"
    assert m.deadline(START + timedelta(minutes=20)).strftime("%H:%M") == "06:35"
    assert m.remaining(None) == 480
    monkeypatch.setattr(m, "status", lambda *a: pytest.fail("no polling"))
    m.wait(None)
    monkeypatch.setattr(m, "remaining", lambda start: 0)
    m.wait(START)


def test_only_this_mornings_dispatched_runs_count(monkeypatch):
    monkeypatch.setenv("GITHUB_REPOSITORY", "owner/repo")
    run = dict(status="completed", conclusion="success", event="workflow_dispatch",
               head_branch="main", created_at=START.isoformat(), id=1)
    runs = [dict(run, created_at=(START - timedelta(seconds=1)).isoformat()),
            dict(run, head_branch="other"), dict(run, event="schedule")]

    def read(args, **kw):
        assert args[:2] == ["gh", "api"]
        assert "/hybrid.yml/runs?event=workflow_dispatch&branch=main" in args[-1]
        assert kw["timeout"] == 5
        return SimpleNamespace(stdout=json.dumps({"workflow_runs": runs}))

    monkeypatch.setattr(m.subprocess, "run", read)
    assert m.status("hybrid", START, 5) is None
    runs.extend([run, dict(run, id=2, status="queued")])
    assert m.status("hybrid", START, 5) == "success"
    run["status"] = "in_progress"
    assert m.status("hybrid", START, 5) is None
    run.update(status="completed", conclusion="failure")
    assert m.status("hybrid", START, 5) == "failed"


def test_poll_stops_after_completion_or_timeout(monkeypatch):
    clock = [65]
    calls = []

    def check(job, start, timeout):
        assert start == START and 0 < timeout <= 10
        calls.append(job)
        if job == "technicals":
            return "failed"
        if job == "trendlabels" and clock[0] < 60:
            return "success"

    monkeypatch.setattr(m, "status", check)
    monkeypatch.setattr(m, "remaining", lambda start: clock[0])
    monkeypatch.setattr(m.time, "sleep", lambda seconds: clock.__setitem__(0, clock[0] - seconds))
    m.wait(START)
    assert clock == [0]
    assert [calls.count(j) for j in m.JOBS] == [3, 2, 1]


def test_only_successful_optional_feeders_are_promoted(tmp_path, monkeypatch):
    calls = []
    feeds = tmp_path / "scratch"

    def fake(args, **kw):
        _, isolated, script, *flags = args
        assert isolated == "-I" and kw["check"] and 0 < kw["timeout"] <= 480
        assert kw["stdout"] == kw["stderr"] == subprocess.DEVNULL
        calls.append(script)
        if "--attention-out" in flags:
            flags[-1].write_text("{}")
        if "scanner" in script:
            raise subprocess.TimeoutExpired(args, 60)

    monkeypatch.setattr(m.subprocess, "run", fake)
    m.prepare(feeds, None)
    assert calls.index("scripts/closes/closes.py") < calls.index("scripts/angle_sweep/moves.py")
    assert (feeds / "moves/attention.json").exists() and not (feeds / "scanner/attention.json").exists()
    with pytest.raises(FileExistsError):
        m.prepare(feeds, None)
    calls.clear()
    monkeypatch.setattr(m, "remaining", lambda start: 0)
    m.prepare(tmp_path / "late", START)
    assert not calls


def test_marker_and_publication_boundary():
    marker = (WF / "desk-jobs-trigger.yml").read_text()
    part = marker.split("- name: Start the desk attention collector", 1)[1]
    body = textwrap.dedent(re.search(r"run: \|\n((?:          [^\n]*\n)+)", part)[1])
    result = subprocess.run(["bash", "-eu", "-c", 'gh() { echo "$*"; }\n' + body], check=True,
                            env={"REPO": "demo", "STARTED": START.isoformat()}, text=True, capture_output=True)
    assert result.stdout.splitlines()[0] == (
        "api -X POST repos/demo/actions/workflows/attention.yml/dispatches -f ref=main "
        f"-f inputs[started]={START.isoformat()}")
    assert marker.count("workflows/attention.yml/dispatches") == 1
    assert marker.index("for w in hybrid.yml") < marker.index("workflows/attention.yml/dispatches")
    job = (WF / "attention.yml").read_text()
    assert "workflow_dispatch:" in job and "schedule:" not in job and "github.ref == 'refs/heads/main'" in job
    assert job.index("--prepare") < job.index("GH_TOKEN:") < job.index("-m attention.desk") < job.index("PUBLISH_TOKEN:")
    assert "git add -- desk_attention.json desk_attention.txt site/vercel.json" in job
    assert '--force-with-lease="refs/heads/attention-data:$PREVIOUS"' in job
    assert "persist-credentials: false" in job and "HEAD:refs/heads/attention-data" in job
    assert all(s not in job for s in ("secrets.", "upload-artifact", "actions/cache", "git add ."))
