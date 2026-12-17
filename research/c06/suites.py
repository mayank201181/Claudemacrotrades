"""Offline dashboard suites. Only --spot additionally requests pinned public GitHub data."""
import argparse
import os
from pathlib import Path
import subprocess
import sys
import time

def suites(root, with_fixes=False, spot=False):
    groups = [["python", "-m", "pytest", "-q", "--import-mode=importlib", "tests", "scripts/trendlabels",
               "--ignore=tests/test_asiaflows.py"],
              ["python", "-I", "scripts/deskpack/test_deskpack_fresh.py"],
              ["python", "-m", "pytest", "-q", "scripts/bundle/test_bundle.py"]]
    js = [str(p.relative_to(root)) for pattern in ["tests/*.test.cjs", "tests/*.test.mts",
           "tests/a59_*.mjs", "tests/history*.cjs", "tests/history*.mjs", "tests/technicals/*.test.cjs",
           "tests/technicals/chart*.mjs", "supabase/functions/_shared/*.test.ts",
           "tests/analogs_portfolio.cjs", "tests/analogs_worker.cjs"] for p in sorted(root.glob(pattern))]
    groups.append(["node", "--test", "--test-concurrency=2", *js])
    for file in ("share_gate", "trades_render", "analogs_render"):
        groups.append(["node", f"tests/{file}.cjs"])
    groups.append(["python", "tests/history_export.py"])
    groups.append(["python", "-m", "pytest", "-q", "tests/test_asiaflows.py"])
    if "C06_CACHE" in os.environ:
        for group in ("hybrid", "vol"):
            groups.append(["node", f"tests/{group}_render.mjs", str(Path(os.environ["C06_CACHE"]) / group), "site"])
    if not with_fixes:
        return groups
    if "C06_CACHE" not in os.environ:
        raise ValueError("C06_CACHE is required to replay the published inputs")
    cache = Path(os.environ["C06_CACHE"]).resolve()
    js = [str(p.relative_to(root)) for p in sorted((root / "research/c06").rglob("*.test.cjs"))]
    groups.extend([
        ["python", "-m", "pytest", "-q", "--import-mode=importlib", "research/c06"],
        ["node", "--test", "--test-concurrency=2", *js, "research/c06/g7_tabs.cjs"],
        ["node", "research/c06/g5_render.cjs"],
        ["node", "research/c06/g5_render.cjs", str(cache / "hybrid"), str(cache / "vol")],
        ["node", "research/c06/g8_render.cjs"],
        ["node", "research/c06/g8_render.cjs", str(cache)],
    ])
    if spot:
        for group in ("g1", "g3"):
            groups.append(["python", "-m", f"research.c06.{group}.spot"])
    return groups


if __name__ == "__main__":
    arg = argparse.ArgumentParser(description=__doc__)
    arg.add_argument("checkout", type=Path)
    arg.add_argument("logs", type=Path)
    arg.add_argument("--only", nargs="+", type=int)
    arg.add_argument("--with-fixes", action="store_true", help="Also test the assembled draft patches")
    arg.add_argument("--spot", action="store_true", help="Fetch two sets of pinned public derived files")
    opts = arg.parse_args()
    opts.logs.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ, OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1", NUMBA_NUM_THREADS="1",
               PYTHON=sys.executable, PATH=str(Path(sys.executable).parent)+os.pathsep+os.environ['PATH'])
    failures = []
    for i, cmd in enumerate(suites(opts.checkout, opts.with_fixes or opts.spot, opts.spot)):
        if opts.only is not None and i not in opts.only:
            continue
        print(i, " ".join(cmd[:7]), flush=True)
        start = time.monotonic()
        # The Asia job pins a different holidays release from the general test environment.
        suite_env = env.copy()
        if i in (8, 11) and "C06_ASIA_LIB" in env:
            suite_env["PYTHONPATH"] = env["C06_ASIA_LIB"] + os.pathsep + env.get("PYTHONPATH","")
        with (opts.logs/f"{i}.log").open("w") as f:
            result = subprocess.run(cmd, cwd=opts.checkout, env=suite_env, stdout=f, stderr=subprocess.STDOUT)
        print("exit", result.returncode, round(time.monotonic()-start, 1), "seconds", flush=True)
        if result.returncode:
            failures.append(i)
    if failures:
        raise SystemExit(f"Failed suites {failures}")
