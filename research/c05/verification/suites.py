"""Run the offline suites in a specified checkout. Logs stay outside Git.

Call from a disposable checkout with dependencies installed. See README.md.
Run the same command on the original and assembled versions. No hosted job,
credentials, SQL, private market store or service deployment is required.
"""
import argparse
import os
from pathlib import Path
import subprocess
import sys

SEED = 20261215
EXTRA = """bundle/test_bundle.py closes/test_closes.py deskpack/test_deskpack_fresh.py
exa_sweep/tests/test_cb_feeds.py fable_gate/test_completeness_check.py
fxopt/test_audit_a14.py fxopt/test_audit_a16.py fxopt/test_fxopt.py
fxopt/test_fxopt_financepy.py fxopt/test_loader.py marketpack/test_funding_lines.py
marketpack/test_marketpack_iv.py marketpack/test_marketpack_k.py
marketpack/test_marketpack_sessions.py predmkt/test_predmkt_quotes.py
scanner/test_scanner_fx.py tests_a14/test_feeders_a14.py tests_a16/test_feeders_a16.py"""


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("log", type=Path)
    p.add_argument("tag")
    p.add_argument("--groups", nargs="+", choices=["py", "js", "extra"], default=["py", "js", "extra"])
    args = p.parse_args()
    if args.log.resolve().is_relative_to(Path.cwd().resolve()) or Path(args.tag).name != args.tag:
        p.error("Keep logs outside the checkout and use a simple tag.")
    args.log.mkdir(exist_ok=True, parents=True)
    env = dict(os.environ, OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1", OMP_NUM_THREADS="1",
               PYTHONHASHSEED=str(SEED), PYTHONPYCACHEPREFIX=str(args.log.resolve() / "bytecode"))
    failed = []

    def run(name, cmd):
        print(name, flush=True)
        with (args.log / f"{args.tag}-{name}.log").open("w") as stream:
            ret = subprocess.run(cmd, stdout=stream, stderr=subprocess.STDOUT, env=env)
        if ret.returncode:
            failed.append(name)
        return ret.returncode

    if "js" in args.groups:
        if run("node_deps", ["npm", "ci", "--prefix", "tests", "--offline", "--ignore-scripts",
                             "--no-audit", "--no-fund"]):
            raise SystemExit("Install locked Node dependencies first")
        run("node", ["node", "--test", *sorted(str(path) for path in Path("tests").rglob("*.test.*")
                                               if "node_modules" not in path.parts)])
    py = [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider"]
    if "py" in args.groups:
        run("focus", py + ["tests/technicals", "scripts/trendlabels",
                           "tests/test_a59_technical_dates.py", "tests/test_a57_fx_cut.py"])
        run("all", py + ["tests", "scripts/trendlabels", "--ignore=tests/test_a59_review_windows.py",
                         "--import-mode=importlib"])
    if "extra" in args.groups:
        with (args.log / f"{args.tag}-extra.log").open("w") as summary:
            for path in sorted(Path("scripts") / rel for rel in EXTRA.split()):
                if not path.exists() and path.stem == "test_bundle":  # absent on original main
                    continue
                ret = run(path.stem, [sys.executable, str(path)])
                print(path.stem, ret, path, file=summary)
    if failed:
        raise SystemExit("Review " + ", ".join(failed))


if __name__ == "__main__":
    main()
