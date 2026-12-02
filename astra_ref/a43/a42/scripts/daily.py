"""Rebuild a dashboard bundle. All temporary work precedes publication."""
from __future__ import annotations

import argparse
import concurrent.futures
import csv
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
ARTIFACTS = ("sources.csv", "best_partners.csv", "unusual_now.csv", "pair_quadrants.csv", "pattern_example.json", "comove.json")


def run(script, *args):
    command = [sys.executable, str(ROOT / "scripts" / script), *map(str, args)]
    subprocess.run(command, check=True, env={**os.environ, "OPENBLAS_NUM_THREADS":"1",
                                             "OMP_NUM_THREADS":"1", "MKL_NUM_THREADS":"1"})


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def attach_example(cooked, results, cutoff):
    from pattern import query
    example = query(cooked, results/"sources.csv", cutoff, "AUDUSD", "USDCNH", 1, "down", "flat")
    (results/"pattern_example.json").write_text(json.dumps(example, indent=2, ensure_ascii=False, allow_nan=False)+"\n")
    payload_path = results/"comove.json"
    payload = json.loads(payload_path.read_text())
    payload["examples"] = {"aud_down_cnh_flat": example}
    payload_path.write_text(json.dumps(payload, separators=(",",":"), ensure_ascii=False, allow_nan=False)+"\n")


def update(args):
    from series import prepare
    start = time.monotonic()
    out_dir = args.out.resolve()
    out_dir.parent.mkdir(exist_ok=True, parents=True)
    live = args.refresh
    if args.as_of:
        cutoff = args.as_of
    elif live or args.raw:
        cutoff = str(datetime.now(ZoneInfo("Asia/Singapore")).date() - timedelta(days=1))
    else:
        cutoff = json.loads((ROOT / "inputs" / "snapshot.json").read_text())["as_of"]
    with tempfile.TemporaryDirectory(dir=out_dir.parent) as tmp:
        work = Path(tmp)
        cooked, results = work/"observations", work/"results"
        results.mkdir()
        if live:
            raw = work/"download"
            raw.mkdir()
            catalog = [work/"fx_sources.csv", work/"market_sources.csv"]
            with concurrent.futures.ThreadPoolExecutor(2) as pool:
                jobs = [pool.submit(run, script, "--out", raw, "--sources", meta, "--as-of", cutoff)
                        for script, meta in zip(("fx.py","markets.py"), catalog)]
                for job in jobs:
                    job.result()
        else:
            raw = args.raw or ROOT/"inputs"/"series"
            catalog = args.source_map or [ROOT/"inputs"/"catalog.csv"]
        meta = prepare(raw, catalog, cooked, results/"sources.csv", cutoff)
        inputs_ready = time.monotonic()
        run("engine.py", "--raw", cooked, "--sources", results/"sources.csv", "--out", results, "--as-of", cutoff)
        attach_example(cooked, results, cutoff)
        computed = time.monotonic()
        run("coverage.py", "--out", results, "--raw", cooked)
        if args.verify:
            run("verify.py","--raw",cooked,"--out",results,*([] if live else ["--skip-live"]))
        if args.freeze:
            # A named, explicit release operation. Normal refreshes do not alter shipped inputs.
            dest = args.freeze
            (dest/"series").mkdir(parents=True,exist_ok=True)
            for item in meta:
                if item["provider"] != "Calculated cross":
                    sym = item["symbol"]
                    shutil.copyfile(cooked/(sym+".csv"), dest/"series"/(sym+".csv"))
            with (dest/"catalog.csv").open("w",newline="") as f:
                writer = csv.DictWriter(f,fieldnames=meta[0].keys(),lineterminator="\n")
                writer.writeheader()
                writer.writerows(sorted([m for m in meta if m["provider"] != "Calculated cross"],key=lambda m:m["symbol"]))
            (dest/"snapshot.json").write_text(json.dumps({"as_of":cutoff},indent=2)+"\n")
        if args.keep_series:
            shutil.copytree(cooked,args.keep_series,dirs_exist_ok=True)
        finished = time.monotonic()
        timings = dict(as_of=cutoff, mode="live" if live else "series", series=len(meta),
                       input_seconds=round(inputs_ready-start,3), engine_seconds=round(computed-inputs_ready,3),
                       checks_seconds=round(finished-computed,3), total_seconds=round(finished-start,3))
        (results/"run.json").write_text(json.dumps(timings, indent=2)+"\n")
        if args.compare:
            mismatches = [f for f in ARTIFACTS if sha(results/f) != sha(args.compare/f)]
            if mismatches:
                raise RuntimeError(f"Offline rebuild disagrees with {args.compare}: {mismatches}")
        out_dir.mkdir(exist_ok=True)
        for f in sorted(results.iterdir(),key=lambda f:f.name=="comove.json"):
            os.replace(f,out_dir/f.name)
        print(json.dumps(timings), flush=True)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    sources = cli.add_mutually_exclusive_group()
    sources.add_argument("--refresh",action="store_true",help="Fetch all free public sources")
    sources.add_argument("--raw",type=Path,help="Use a replacement folder of SYMBOL.csv files")
    cli.add_argument("--source-map",type=Path,action="append",help="Source catalog for --raw (repeatable)")
    cli.add_argument("--out",type=Path,required=True,help="Destination for the current dashboard tables")
    cli.add_argument("--as-of",help="Latest completed observation date, ISO YYYY-MM-DD")
    cli.add_argument("--compare",type=Path,help="Require identical dashboard outputs to this directory")
    cli.add_argument("--verify",action="store_true",help="Also run the independent numerical and optional live checks")
    cli.add_argument("--freeze",type=Path,help="Archive this run's base series and provenance for an offline release")
    cli.add_argument("--keep-series",type=Path,help="Keep normalized observations incl. all crosses")
    args = cli.parse_args()
    if args.source_map and not args.raw:
        cli.error("--source-map requires --raw")
    update(args)
