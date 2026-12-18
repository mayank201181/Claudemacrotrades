"""Prepare the two optional public adapters, then wait for this dispatch.

The marker supplies its clock. A direct workflow_dispatch with no marker
ranks available tab editions on demand. No market process needs a GitHub token.
"""
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import time

from .desk import SGT

JOBS = ("hybrid", "trendlabels", "technicals")


def deadline(start):
    # Allow four minutes for branch reads, a retry and a leased push. Even a
    # delayed marker must never extend the morning wait past the digest cutoff.
    local = start.astimezone(SGT)
    return min(local + timedelta(minutes=27), local.replace(hour=6, minute=35, second=0, microsecond=0))


def remaining(start):
    if not start:
        return 480
    return max(0, (deadline(start) - datetime.now(UTC)).total_seconds())


def prepare(root, start):
    end = time.monotonic() + min(480, remaining(start))
    root.mkdir(parents=True, exist_ok=False)
    closes = root / "closes"
    plans = {
        "scanner": [["scripts/scanner/scanner.py", "--out", root / "scanner"]],
        "moves": [["scripts/closes/closes.py", "--out", closes],
                  ["scripts/angle_sweep/moves.py", "rank", "--closes", closes / "closes_latest.txt",
                   "--out", root / "moves/moves.json"]]
    }

    def run(feed):
        folder = root / feed
        folder.mkdir()
        plan = plans[feed]
        plan[-1].extend(["--attention-out", folder / "candidate.json"])
        try:
            for args in plan:
                budget = end - time.monotonic()
                if budget < 10:
                    raise TimeoutError
                subprocess.run([sys.executable, "-I", *args], check=True, timeout=budget,
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            (folder / "candidate.json").replace(folder / "attention.json")
        except (OSError, subprocess.SubprocessError):
            print(f"::warning::{feed} unavailable in the optional public pass")

    with ThreadPoolExecutor(max_workers=2) as pool:
        list(pool.map(run, plans))


def status(job, start, timeout):
    """Read only dispatches of this workflow on main created since the marker."""
    path = f"repos/{os.environ['GITHUB_REPOSITORY']}/actions/workflows/{job}.yml/runs"
    try:
        result = subprocess.run(["gh", "api", path + "?event=workflow_dispatch&branch=main&per_page=10"],
                                capture_output=True, check=True, timeout=timeout)
        runs = json.loads(result.stdout)["workflow_runs"]
        matches = [r for r in runs if r["head_branch"] == "main" and r["event"] == "workflow_dispatch"
                   and datetime.fromisoformat(r["created_at"]) >= start]
        if matches:
            # Later manual reruns must never extend the marker's wait.
            first = min(matches, key=lambda r: (r["created_at"], r["id"]))
            if first["status"] == "completed":
                return "success" if first["conclusion"] == "success" else "failed"
    except (ValueError, TypeError, KeyError, OSError, subprocess.SubprocessError):
        pass
    return None


def wait(start):
    pending = set(JOBS) if start else set()
    while pending and remaining(start) > 1:
        for job in sorted(pending):
            budget = remaining(start)
            if budget < 1:
                break
            state = status(job, start, min(10, budget))
            if state:
                print(f"{job} completed ({state})")
                pending.remove(job)
                # The marker dispatches Vol only after a successful Hybrid.
                # Reuse the original deadline even when that dispatch is late.
                if job == "hybrid" and state == "success":
                    pending.add("vol")
        if pending:
            time.sleep(min(30, remaining(start)))
    if pending:
        print("::warning::Reached ranking cutoff before completion of " + ", ".join(sorted(pending)))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--started", help="Marker timestamp in UTC, empty on direct dispatch")
    p.add_argument("--prepare", type=Path, help="Only prepare optional inputs in this fresh scratch directory")
    args = p.parse_args()
    start = datetime.fromisoformat(args.started) if args.started else None
    if start and (not start.tzinfo or start > datetime.now(UTC)):
        p.error("Invalid marker clock")
    if args.prepare:
        prepare(args.prepare, start)
    else:
        wait(start)


if __name__ == "__main__":
    main()
