"""Prepare feeds, develop once per run directory, then score a sealed holdout.

The public release uses separate commits for the original design and input lock.
An independent replay requires a new external directory, an exact input match
and --reproduce. A replay cannot amend the sealed study inputs or release.
"""
from __future__ import annotations

import argparse
from datetime import datetime, UTC
from importlib.metadata import version
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import time

sys.dont_write_bytecode = True
os.environ["OPENBLAS_NUM_THREADS"] = "1"
os.environ["OMP_NUM_THREADS"] = "1"
os.environ["MKL_NUM_THREADS"] = "1"
os.environ["PYTHONDONTWRITEBYTECODE"] = "1"

from c03io import CODE, now, read, require, save_json, write
from design import ROOT, CUTOFF, SPLIT, registered, digest
from study_inputs import assemble, check_tag, save_checks

REGISTRATION = "93ec0813c7034db5bcb2ba0fbe87edf130480a0b"
BRANCH = "astra/c03-reaction-table"
ORIGINAL_INPUTS = ("rates.csv","markets.csv","prerelease.csv","g10_events.csv","asia_events.csv",
                   "rates_meta.csv","markets_meta.csv")
ARTIFACTS = ("events.csv","coverage.csv","us_first_prints.csv","event_sources.csv",
             "excluded_events.csv","asia_archive_exclusions.csv","series.csv","regime_snapshot.json","timing_audit.csv",
             "positioning.csv","input_checks.csv")
LOCKED_CODE = ("design.py","c03io.py","engine.py","statistics_c03.py","state.py","windows.py",
               "ledger.py","provenance.py","agency.py","vintage.py","study_inputs.py",
               "build.py","development_check.py","independent_test.py","test_core.py","test_pipeline.py")
LOCKED = ("definitions.md","manifest.json","candidates.csv") + tuple("code/"+f for f in LOCKED_CODE)
METHODS = ("test_core.py","independent_test.py","calendar_test.py","forward_test.py","schema.py","test_pipeline.py")


def git(*args):
    return subprocess.check_output(["git",*args],cwd=ROOT,text=True).strip()


def hashes(folder, names):
    return {str(n): digest(folder/n) for n in names}


def compare(folder, expected):
    changes = [key for key, h in expected.items() if not (folder/key).is_file() or digest(folder/key)!=h]
    require(not changes, "Sealed files changed " + ", ".join(changes))


def run(name, *args):
    print("Running",name,flush=True)
    subprocess.run([sys.executable,"-B",str(CODE/name),*map(str,args)],check=True,cwd=ROOT)


def prepare(cache, offline=False, live_checks=False, compare_cache=None):
    path = cache/"inputs"
    path.mkdir(exist_ok=True,parents=True)
    mode = ["--offline"] if offline else []
    def fetch(name,*extra):
        run(name+".py","--cache",cache,*extra,*mode)
    fetch("inputs")
    fetch("g10_official")
    for mod in ("g10_events","asia_events","prerelease","markets","rates"):
        fetch(mod,"--out",cache/(mod+".csv"))
    fetch("flash")
    fetch("g10_checks")
    fetch("calendar_build","--check")
    fetch("positioning","--out",path)
    run("markets_check.py","--cache",cache,"--prices",cache/"markets.csv",
        "--out",cache/"markets_checks.csv",*(["--live"] if live_checks else []))
    run("pre_check.py","--cache",cache,"--input",cache/"prerelease.csv")
    run("ledger.py","--cache",cache,"--out",path)
    run("pre_audit.py","--cache",cache,"--input",path/"events.csv")
    assemble(cache,path)
    if compare_cache:
        other = compare_cache.resolve()
        require(other != cache, "Second cache must be independently retrieved")
        saved = read(path/"input_checks.csv")
        for name in ORIGINAL_INPUTS:
            saved.append(check_tag("repeat_"+name,digest(cache/name),digest(other/name),
                                   "SHA-256 compared across separate cache roots"))
        for name in ARTIFACTS:
            if name!="input_checks.csv":
                saved.append(check_tag("repeat_"+name,digest(path/name),digest(other/"inputs"/name),
                                       "SHA-256 compared across separate cache roots"))
        save_checks(path/"input_checks.csv",saved)
    if (ROOT/"seal.json").is_file():
        seal = json.loads((ROOT/"seal.json").read_bytes())
        compare(cache,seal["analysis_sources"])
        # Raw feeds can gain later records or HTML changes. Reproduction is
        # conditional on completing every normalized-data hash check.
        compare(path,{k:v for k,v in seal["study_files"].items() if k!="input_checks.csv"})
    print("Verified inputs",path)


def preflight(work):
    checks = []
    for test in METHODS:
        run(test)
        checks.append(check_tag("synthetic_"+test[:-3],"ok","ok"))
    return checks


def develop(cache, work, reproduce):
    from development_check import verify
    from engine import score
    require(not (work/"holdout.started.json").exists(), "Use a new working directory")
    require(not (work/"seal.json").exists(), "Development already sealed")
    if (ROOT/"receipt.json").is_file():
        require(reproduce, "Use --reproduce on published inputs")
    work.mkdir(parents=True, exist_ok=True)
    inputs = cache/"inputs"
    checks = preflight(work)
    pre = read(inputs/"input_checks.csv")
    require(pre and all(r["status"]!="FAIL" for r in pre), "Input check failed")
    frozen = registered()
    sources = hashes(cache, ORIGINAL_INPUTS)
    prepared = hashes(inputs, ARTIFACTS)
    if reproduce:
        seal = json.loads((ROOT/"seal.json").read_bytes())
        require(sources == seal["analysis_sources"], "Independent source mismatch")
        compare(inputs,{k:v for k,v in seal["study_files"].items() if k!="input_checks.csv"})
        compare(ROOT,seal["methods"])
    started = now()
    score(cache,inputs,work,False,frozen)
    independent = verify(cache,inputs,work)
    checks.append(check_tag("independent_development", independent,90,"Nine pairs, two panels, five windows"))
    drift = read(work/"development_drift.csv")
    checks.append(check_tag("development_family",len(drift),frozen["drift_family"]))
    save_checks(work/"development_checks.csv",checks)
    compare(cache,sources)
    compare(inputs,prepared)
    if reproduce:
        compare(work,seal["development"])
    else:
        require(git("branch","--show-current") == BRANCH, "Unexpected branch")
        require(not git("diff","--name-only",REGISTRATION,"--","manifest.json","definitions.md",
                        "candidates.csv","code/design.py"), "Registration was modified")
        dependency = {p.split("==")[0]:version(p.split("==")[0])
                      for p in (CODE/"requirements.txt").read_text().splitlines() if "==" in p}
        seal = dict(registration=REGISTRATION, development_start_utc=started,
            development_end_utc=now(), holdout_from=SPLIT, through_utc=CUTOFF,
            python=platform.python_version(), versions=dependency,
            methods=hashes(ROOT, LOCKED + ("refresh_upcoming.py","upcoming.schema.json")), analysis_sources=sources, study_files=prepared,
            development=hashes(work,("development.csv","development_drift.csv","development_checks.csv")),
            source_code=hashes(ROOT,sorted(p.relative_to(ROOT) for p in CODE.iterdir()
                if p.suffix in {".py",".csv",".txt"} and p.name not in {"report.py","verify.py"})))
        save_json(work/"seal.json",seal)
    print("Development complete",len(drift),"hypotheses. No holdout marks used.")


def holdout(cache, work, reproduce):
    from engine import score
    inputs = cache/"inputs"
    frozen = registered()
    seal = json.loads((ROOT/"seal.json").read_bytes())
    require(seal["registration"] == REGISTRATION, "Wrong registry")
    compare(ROOT,seal["methods"])
    compare(ROOT,seal["source_code"])
    compare(cache,seal["analysis_sources"])
    compare(inputs,{k:v for k,v in seal["study_files"].items() if not reproduce or k!="input_checks.csv"})
    compare(work,seal["development"])
    current = git("rev-parse","HEAD")
    if not reproduce:
        require(git("branch","--show-current") == BRANCH, "Unexpected branch")
        require(not (ROOT/"receipt.json").exists() and not (ROOT/"reaction_table.csv").exists(),
                "Release already exists")
        require(not git("status","--porcelain","--","."), "Commit input lock before holdout")
        require(digest(ROOT/"seal.json") == digest(work/"seal.json"), "Uncommitted development lock")
        compare(ROOT, seal["study_files"])
        require(git("rev-parse","HEAD:research/c03/seal.json")==git("hash-object","seal.json"),
                "Git tree did not contain the seal")
        subprocess.run(["git","merge-base","--is-ancestor",REGISTRATION,current],cwd=ROOT,check=True)
    else:
        require((ROOT/"receipt.json").exists(),"Reproductions need published results")
    require(not (work/"reaction_table.csv").exists(), "Use a new working directory")
    # The witness is exclusive, flushed and never removed during a run.
    witness = dict(started_utc=now(), git_head=current, seal_sha256=digest(ROOT/"seal.json"),
                   run_type="reproduction" if reproduce else "study", first_holdout_utc=SPLIT)
    with (work/"holdout.started.json").open("x") as f:
        f.write(json.dumps(witness,indent=2)+"\n")
        f.flush()
        os.fsync(f.fileno())
    path = score(cache,inputs,work,True,frozen)
    sha = dict(hashes(inputs, ("events.csv","series.csv","regime_snapshot.json")),
               reaction_table_csv=digest(path))
    sha["reaction_table.csv"] = sha.pop("reaction_table_csv")
    if reproduce:
        expected = json.loads((ROOT/"receipt.json").read_bytes())
        require(sha == expected["sha256"], "Reproduction differs from the publication")
    proof = dict(**witness, ended_utc=now(), sha256=sha, candidates=frozen["candidates"],
                 drift_family=frozen["drift_family"], registered_utc=frozen["registered_utc"],
                 registration=REGISTRATION, input_cutoff_utc=CUTOFF)
    save_json(work/"receipt.json",proof)
    print("Finished",path,sha["reaction_table.csv"])


if __name__ == "__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("action",choices=("prepare","develop","holdout"))
    p.add_argument("--cache",type=Path,required=True)
    p.add_argument("--work",type=Path)
    p.add_argument("--offline",action="store_true")
    p.add_argument("--live-checks",action="store_true")
    p.add_argument("--compare-cache",type=Path,help="Compare with an independent prepared cache")
    p.add_argument("--reproduce",action="store_true")
    a=p.parse_args()
    cache=a.cache.resolve()
    work=(a.work or cache/"run").resolve()
    require(__debug__,"Run with assertions enabled")
    require(not (a.live_checks and a.offline),"--live-checks needs network access")
    for folder in (cache,work):
        require(folder != ROOT and ROOT not in folder.parents, "Use external storage")
    registered()
    if a.action=="prepare":
        prepare(cache,a.offline,a.live_checks,a.compare_cache)
    elif a.action=="develop":
        develop(cache,work,a.reproduce)
    else:
        holdout(cache,work,a.reproduce)
