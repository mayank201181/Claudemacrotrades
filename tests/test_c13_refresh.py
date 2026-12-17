"""Exercise the real publisher steps against a disposable, file-only Git remote."""
from datetime import UTC, datetime, timedelta
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from textwrap import dedent

import pytest

from attention import forward


ROOT = Path(__file__).resolve().parents[1]
WF = ROOT / ".github/workflows"
DAILY = (WF / "attention.yml").read_text()
MONTHLY = (WF / "attention_forward.yml").read_text()
BRANCH = "refs/heads/attention-data"


def step(workflow, marker):
    section = workflow.split(marker, 1)[1]
    return dedent(re.search(r"run: \|\n((?:          [^\n]*\n)+)", section)[1])


def test_first_sunday_manual_override_and_main_only(tmp_path):
    assert re.search(r"cron: '[0-9]+ [0-9]+ \* \* 0'", MONTHLY)
    assert "github.ref == 'refs/heads/main' && github.repository == 'mayank201181/Claudemacrotrades'" in MONTHLY
    assert "needs.calendar.outputs.run == 'true'" in MONTHLY and "needs: rebuild" in MONTHLY
    assert all(k not in MONTHLY for k in ("pull_request", "secrets.", "git add .", "git push --force"))
    assert MONTHLY.count("contents: write") == 1 and "contents: write" in MONTHLY.split("  publish:")[1]
    assert "group: attention-data" in MONTHLY and "group: attention-data" in DAILY
    assert "path: ${{ runner.temp }}/c13/results/forward_table.json" in MONTHLY
    assert all(re.fullmatch("[0-9a-f]{40}", rev) for rev in re.findall(r"uses: \S+@(\S+)", MONTHLY))
    gate = step(MONTHLY, "- id: week")
    fake_date = tmp_path / "date"
    fake_date.write_text('#!/bin/sh\necho "$TEST_DAY"\n')
    fake_date.chmod(0o700)
    for event, day in [("schedule", 1), ("schedule", 7), ("schedule", 8), ("schedule", 31),
                       ("workflow_dispatch", 31)]:
        output = tmp_path / (event + str(day))
        output.touch()
        env = dict(PATH=f"{tmp_path}:{os.defpath}", GITHUB_EVENT_NAME=event,
                   TEST_DAY=f"{day:02d}", GITHUB_OUTPUT=str(output))
        subprocess.run(["bash", "-eu", "-c", gate], env=env, cwd=tmp_path, check=True)
        assert output.read_text().strip() == ("run=true" if day <= 7 or event == "workflow_dispatch" else "")


def _table():
    if forward.LOCAL.is_file():
        doc = json.loads(forward.LOCAL.read_bytes())
    else:
        doc = _synthetic(40)
    doc["as_of"] = datetime.now(UTC).date().isoformat()
    return json.dumps(doc, separators=(",", ":")) + "\n"


def _synthetic(n):
    def cells(tab):
        size = n if tab == "cftc" else 40
        h = [size, 9, 10, .2, .3, .7, -.4, .5, .5, .9, -.8, 10, .1, .2, 1]
        return [h] * 3

    entries = {f"{tab}|metric|SURGE|1|own|%|60-75": cells(tab) for tab in forward.TABS}
    return dict(v=1, basis={}, yields=[], signs={}, cells=entries, as_of="2025-01-01")


def test_reject_incomplete_and_out_of_order_refresh(tmp_path, monkeypatch):
    old, candidate = tmp_path / "prior", tmp_path / "new"
    monkeypatch.setattr(forward, "LOCAL", tmp_path / "empty")
    old.write_text(json.dumps(_synthetic(40)))
    candidate.write_text(json.dumps(_synthetic(30)))
    forward.check_refresh(candidate, old)  # exactly 25% lost
    candidate.write_text(json.dumps(_synthetic(29)))
    with pytest.raises(ValueError, match="cftc"):
        forward.check_refresh(candidate, old)
    tomorrow = (datetime.now(UTC).date() + timedelta(days=1)).isoformat()
    for day in ("2024-12-31", tomorrow):
        candidate.write_text(json.dumps(dict(_synthetic(40), as_of=day)))
        with pytest.raises(ValueError):
            forward.check_refresh(candidate, old)


def test_monthly_and_daily_publication_round_trip(tmp_path):
    remote, work = tmp_path / "data.git", tmp_path / "checkout"
    work.mkdir()
    # No inherited Git config, hooks, credentials or network protocols. Both the
    # explicit daily push URL and monthly origin resolve to this temporary repo.
    env = dict(PATH=str(Path(sys.executable).parent) + os.pathsep + os.environ["PATH"],
               HOME=str(tmp_path), GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull,
               GIT_ALLOW_PROTOCOL="file", GIT_TERMINAL_PROMPT="0", GIT_CONFIG_COUNT="1",
               GIT_CONFIG_KEY_0=f"url.{remote.as_uri()}.insteadOf",
               GIT_CONFIG_VALUE_0="https://github.com/demo/public.git", GITHUB_REPOSITORY="demo/public")

    def run(*args, **extra):
        return subprocess.run(args, cwd=work, env={**env, **extra}, timeout=30, check=True,
                              text=True, capture_output=True).stdout

    def published(*args):
        return run("git", "-C", str(remote), *args)

    run("git", "init", "--bare", "-q", str(remote))
    run("git", "init", "-q", "-b", "main")
    run("git", "remote", "add", "origin", remote.as_uri())
    (work / "attention").mkdir()
    (work / "attention/forward.py").write_bytes((ROOT / "attention/forward.py").read_bytes())
    snapshot = _table()
    (work / "attention/forward_table.json").write_text(snapshot)

    def lease():
        out = tmp_path / "job_output"
        out.write_text("")
        run("bash", "-eu", "-c", step(DAILY, "- name: Record publication lease"), GITHUB_OUTPUT=str(out))
        return out.read_text().strip().removeprefix("oid=")

    def daily(label, prior):
        folder = tmp_path / label / "edition"
        folder.mkdir(parents=True)
        (folder / "desk_attention.json").write_text(json.dumps({"fixture": label}))
        (folder / "desk_attention.txt").write_text(label)
        (folder / "potential_trades.json").write_text(json.dumps({"potential": label}))
        (folder / "potential_trades.txt").write_text(label + " potential")
        (folder / "unpublished").touch()
        run("bash", "-eu", "-c", step(DAILY, "- name: Publish both desk editions"),
            RUNNER_TEMP=str(folder.parent), PREVIOUS=prior)

    def prepare(label, data):
        root = tmp_path / label
        (root / "candidate").mkdir(parents=True)
        (root / "candidate/forward_table.json").write_text(data)
        run("bash", "-eu", "-c", step(MONTHLY, "- name: Validate publication"), RUNNER_TEMP=str(root))

    def publish(label):
        run("bash", "-eu", "-c", step(MONTHLY, "- name: Advance attention-data"),
            RUNNER_TEMP=str(tmp_path / label))

    def check(label):
        assert set(published("ls-tree", "-r", "--name-only", BRANCH).splitlines()) == {
            "desk_attention.json", "desk_attention.txt", "potential_trades.json", "potential_trades.txt",
            "site/vercel.json", "forward_table.json"}
        assert json.loads(published("show", BRANCH + ":site/vercel.json")) == {"git": {"deploymentEnabled": False}}
        assert json.loads(published("show", BRANCH + ":desk_attention.json")) == {"fixture": label}
        assert published("show", BRANCH + ":desk_attention.txt") == label
        assert json.loads(published("show", BRANCH + ":potential_trades.json")) == {"potential": label}
        assert published("show", BRANCH + ":potential_trades.txt") == label + " potential"
        assert published("show", BRANCH + ":forward_table.json") == snapshot

    assert lease() == ""
    daily("first", "")
    first = lease()
    prepare("race", snapshot)
    daily("second", first)
    second = lease()
    assert first and first != second
    with pytest.raises(subprocess.CalledProcessError):
        publish("race")
    assert lease() == second

    prepare("month", snapshot)
    publish("month")
    month = lease()
    assert published("rev-parse", month + "^").strip() == second
    check("second")
    with pytest.raises(subprocess.CalledProcessError):
        daily("stale", second)
    with pytest.raises(subprocess.CalledProcessError):
        prepare("malformed", "{}")
    assert lease() == month
    check("second")
    daily("third", month)
    check("third")
    assert published("rev-list", "--count", BRANCH).strip() == "1"
