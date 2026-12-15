"""Replay offline checks outside the main Pytest, Node glob and C05 UI batches.

Usage from the repository root
    python research/c05/ancillary/replay.py ORIGINAL ASSEMBLED SNAPSHOTS SCRATCH

Use Node 24 with Playwright resolvable, Chromium installed and populated offline
npm cache for tests and site (set npm_config_cache if it is nonstandard).
SNAPSHOTS contains public vol-data and hybrid-data snapshots. This script writes
only in SCRATCH. Redirect stdout for the aggregate JSON receipt.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
from tempfile import TemporaryDirectory

SEED = 20261215
FIXTURES = {
    "a59": ["tests/a59_" + k + ".mjs" for k in ("mark_outages", "positioning_health", "trend_health")],
    "charts": ["tests/technicals/chart_" + k + ".mjs" for k in ("ingest_identity", "private_read")],
    "history": ["tests/history_" + k + ".cjs" for k in ("accuracy", "curves", "forwards", "freshness", "health", "render")]
    + ["tests/history_" + k + ".mjs" for k in ("accuracy_private", "private", "quarantine", "release_clock", "retire")],
    "timing": ["tests/a59_order_timing.mjs"],
    "shared": ["supabase/functions/_shared/" + k + ".test.ts" for k in (
        "audit_a14", "audit_a16", "convexity", "feeds", "forecast", "gemini", "marks", "parse",
        "scorer_items", "sleeve", "twin", "yahoo", "yearend")],
}
SCRIPTS = ["scripts/tests_a16/test_site_strike.mjs", "tests/history_chart.cjs", "tests/history_export.cjs",
           "tests/share_gate.cjs", "tests/trades_render.cjs", "tests/hybrid_render.mjs", "tests/vol_render.mjs"]

# Independent of test filters, prevent network sockets and SQLite construction.
# Request objects, synthetic Fetch responses, route stubs and MockAgent remain local.
GUARD = """
require('node:net').Socket.prototype.connect = () => {throw Error('No network')};
require('node:sqlite').DatabaseSync = class { constructor() { throw Error('No SQL') } };
require('node:module').syncBuiltinESMExports();
"""


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run(source, phase, snapshots, scratch):
    logs = scratch / phase
    logs.mkdir(exist_ok=True)
    with TemporaryDirectory(dir=scratch) as work:
        root = Path(work)
        for d in ("site", "tests"):
            shutil.copytree(source/d, root/d, ignore=shutil.ignore_patterns("node_modules", "__pycache__", ".env*"))
        for d in ("history", "supabase", "scripts"):
            (root/d).symlink_to(source/d, target_is_directory=True)
        (root/"offline.cjs").write_text(GUARD)
        keys = ("PATH", "NODE_PATH", "PLAYWRIGHT_BROWSERS_PATH", "npm_config_cache", "LANG")
        env = {k: os.environ[k] for k in keys if k in os.environ}
        env.update(HOME=work, TMPDIR=work, TZ="UTC", CI="1")

        def execute(args, log):
            with (logs / (log + ".txt")).open("w") as out:
                proc = subprocess.run(args, cwd=root, env=env, stdout=out, stderr=subprocess.STDOUT, timeout=180)
            return proc.returncode

        for d in ("site", "tests"):
            code = execute(["npm", "ci", "--prefix", d, "--offline", "--ignore-scripts", "--no-audit", "--no-fund"], d)
            if code:
                raise RuntimeError(f"Missing cached {d} dependencies, see {logs}/{d}.txt")
        node = ["node", "--require", "./offline.cjs"]
        suites = {}
        for name, files in FIXTURES.items():
            # The third timing check intentionally executes SQL. Run its two pure functions only.
            pattern = ["--test-name-pattern=^(a resting limit|the tenth session)"] if name == "timing" else []
            args = node + ["--test", "--test-reporter=tap", "--test-concurrency=2", *pattern, *files]
            status = execute(args, name)
            tap = (logs / (name + ".txt")).read_text()
            counts = {k: int(n) for k, n in re.findall(r"^# (tests|pass|fail|skipped) (\d+)$", tap, re.M)}
            counts["exit"] = status
            suites[name] = counts
        standalone = {}
        for relative in SCRIPTS:
            f = Path(relative)
            args = {"hybrid_render": ["hybrid-data"], "vol_render": ["vol-data"]}.get(f.stem, [])
            data = [str(snapshots/a) for a in args] + (["site"] if args else [])
            standalone[relative] = execute(node + [relative, *data], f.stem)
        return {
            "site_sha256": {n: digest(root/"site"/n) for n in (
                "technicals.js", "trend.js", "style.css", "technical-charts.js", "technical-chart-studies.js")},
            "test_groups": suites,
            "standalone_exit": standalone,
        }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("before", "after", "snapshots", "scratch"):
        p.add_argument(name, type=lambda a: Path(a).resolve())
    args = p.parse_args()
    if any(args.scratch.is_relative_to(root) for root in (args.before, args.after, args.snapshots)):
        p.error("Choose scratch space outside the source and data checkouts")
    args.scratch.mkdir(parents=True, exist_ok=True)
    receipt = {
        "seed": SEED,
        "node": subprocess.check_output(["node", "--version"], text=True).strip(),
        "public_snapshot_sha256": {k: digest(args.snapshots / (k + "-data") / (k + ".json")) for k in ("hybrid", "vol")},
        "omitted": ["a59_order_timing SQLite query", "dash-ingest database tests"],
    }
    clean = True
    for phase in ("before", "after"):
        r = receipt[phase] = run(getattr(args, phase), phase, args.snapshots, args.scratch)
        r["node_passed"] = sum(x.get("pass", 0) for x in r["test_groups"].values())
        r["standalone_passed"] = sum(n == 0 for n in r["standalone_exit"].values())
        clean &= all(x["exit"] == 0 and x.get("tests") == x.get("pass") and x.get("pass", 0) > 0
                     for x in r["test_groups"].values())
        clean &= r["test_groups"]["timing"].get("pass") == 2
        clean &= all(n == 0 for n in r["standalone_exit"].values())
    print(json.dumps(receipt, indent=2, sort_keys=True))
    raise SystemExit(0 if clean else 1)


if __name__ == "__main__":
    main()
