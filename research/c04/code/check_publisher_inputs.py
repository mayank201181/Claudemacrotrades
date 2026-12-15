"""Replay the initial indexed economic tables as publisher-format fixtures.

Only for the initial capture. Use an isolated working directory. Network is
disabled and a request mock supplies exact recorded observations. Tests of
a successful response cannot establish current publisher availability.
"""
import argparse
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import hashlib
import json
import os
import shutil

import pandas as pd
import requests

BASE = Path(__file__).resolve().parent
ARCHIVE = None
CHECKS = []


def record(name, detail):
    CHECKS.append(dict(check=name, status="PASS", detail=detail))


def forbidden(*args, **kwargs):
    raise AssertionError("Unexpected network call")


def rejected(kind, fn, *args, **kwargs):
    try:
        fn(*args, **kwargs)
    except kind as exc:
        return str(exc)
    raise AssertionError((kind, fn, args, kwargs))


def copy(origin, destination, rel):
    target = destination/rel
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(origin/rel, target)


def expect_bytes(a, b):
    a1, b1 = a.read_bytes(), b.read_bytes()
    if a1 != b1:
        ix = next((k for k,(x,y) in enumerate(zip(a1,b1)) if x!=y), min(len(a1),len(b1)))
        raise AssertionError((str(a), str(b), ix, a1[ix:ix+120], b1[ix:ix+120]))
    return hashlib.sha256(a1).hexdigest()


def stage_links(work, cutoff, indexed=False):
    copy(ARCHIVE, work, "raw/as_of.txt")
    for file in ["raw/macro/additional/sources.csv", "raw/macro/additional/raw/H15.zip",
                 "core/macro/inflation.csv", "history/coverage_us.csv",
                 "history/monthly/USH_CP_M.csv", "history/monthly/USH_RAIL_YIELD_M.csv"]:
        copy(ARCHIVE, work, file)
    path = "raw/macro_extra/"+cutoff.strftime("%Y%m%dT%H%M%SZ")
    for ext in ("csv", "json"):
        copy(ARCHIVE, work, path+"/ebp_csv."+ext)
    if indexed:
        for folder in ("fiscal","funding","macro_extra"):
            shutil.copytree(ARCHIVE/"raw"/folder,work/"raw"/folder,dirs_exist_ok=True)


def compare(c, work, cutoff, replay):
    import macro_extra, funding, fiscal
    funding.build(work/"raw/funding", work/"funding", cutoff, not replay)
    fiscal.build(work/"raw/fiscal", work/"history", cutoff, not replay)
    macro_extra.build(work, cutoff, not replay)
    fiscal.notes(work/"history", cutoff, work/"fiscal_sources.md")
    funding.notes(work/"funding", cutoff, work/"funding.md")
    for fname, public in (("fiscal_sources.md", "phase3"), ("funding.md", "phase5")):
        path = work/fname
        if replay:
            digest = expect_bytes(path, c.parent/public/fname)
            record("Replay "+fname, "Byte-identical notes, sha256="+digest)
        else:
            text = path.read_text()
            assert "503" not in text and " nan" not in text, fname
            if fname == "fiscal_sources.md":
                assert "no published update time" in text and "omits its update time" in text
    checks = []
    for group in ("history/macro_extra", "funding"):
        for origin in (ARCHIVE/group).glob("**/*.csv"):
            if not replay and origin.name in ("sources_funding.csv", "metadata.csv","sources.csv","wanted.csv"):
                continue
            rel = origin.relative_to(ARCHIVE)
            expect_bytes(work/rel, origin)
            checks.append(str(rel))
    for stem in ("coverage_fiscal", "sources_fiscal", "fiscal_vintages", "fiscal_fy",
                 "annual/US_DEFICIT_FY","monthly/US_DEFICIT_R12"):
        if not replay and stem in ("coverage_fiscal", "sources_fiscal", "fiscal_vintages"):
            continue
        rel = "history/"+stem+".csv"
        expect_bytes(work/rel, ARCHIVE/rel)
        checks.append(rel)
    mode = "Replayed original capture" if replay else "Simulated publisher files ("+work.name+")"
    record(mode, f"{len(checks)} output tables reproduce byte for byte.")


def guard_tests(work, stamp):
    import fiscal, funding, macro_extra
    statuses = (301,302,401,403,407,429,451,500,503,504)
    modules = [
        ("funding","SOFR",funding._input),
        ("fiscal","GDP",fiscal._source),
        ("fiscal","release_dates_53",fiscal._source),
        ("macro_extra","CPIAUCNS",macro_extra._read_fred)
    ]
    for i, status in enumerate((*statuses, "Timeout")):
        case = work/str(i)
        for name, code, fn in modules:
            root = case/"raw"/name
            input_dir = case if name == "macro_extra" else root
            archive = "raw/"+name+"/index/"+code+".txt"
            copy(ARCHIVE, case, archive)
            response = type("Response", (), dict(status_code=status))
            exc = requests.exceptions.Timeout() if status == "Timeout" else None
            with patch("requests.sessions.Session.request",return_value=response,side_effect=exc) as mocked:
                msg = rejected(RuntimeError,fn,input_dir,code,stamp,True)
                assert str(status) in msg, msg
                assert mocked.call_count == 1
                assert not mocked.call_args.kwargs["allow_redirects"]
                if status != 503:
                    rejected(RuntimeError,fn,input_dir,code,stamp,False)
                # Even with a staged file beside a refusal the loader must stop.
                staged = case/"staged/history"/(code+(".txt" if code.startswith("release_dates") else ".csv"))
                staged.parent.mkdir(parents=True,exist_ok=True)
                staged.write_bytes(b"unreachable")
                rejected(RuntimeError,fn,input_dir,code,stamp,True)
                rejected(RuntimeError,fn,input_dir,code,stamp,False)
                assert mocked.call_count == 1
    record("Refusal and outage guards", f"{len(modules)} source paths × {len(statuses)+1} simulated failures. "
           "No alternate URL, redirect, fallback to an index, or retry after a refused receipt.")


def run(work):
    global ARCHIVE
    if not __debug__:
        raise RuntimeError("Verify with Python assertions enabled")
    code=BASE
    ARCHIVE = Path(work).resolve()
    if ARCHIVE.is_relative_to(BASE.parents[2]):
        raise ValueError("Use an archive outside the checkout")
    CHECKS.clear()
    import fred_refresh as f, fiscal, funding, macro_extra
    assert Path(f.__file__).resolve().parent == code
    cutoff = f.asof(ARCHIVE)
    specs = f.inventory(True)
    with TemporaryDirectory(dir=ARCHIVE) as temp, patch("requests.sessions.Session.request", forbidden):
        root = Path(temp)
        legacy = root/"legacy"
        stage_links(legacy, cutoff, indexed=True)
        compare(code, legacy, cutoff, True)
        rejected(ValueError, f.prepare, legacy, fetch=True)
        guard_tests(root/"guards", cutoff)
        ready = root/"ready"
        stage_links(ready, cutoff)
        stage = ready/"staged/history"
        stage.mkdir(parents=True)
        for k,spec in specs.items():
            if spec["live"]:
                original = f.original_index(ARCHIVE,spec,spec["modules"][0])[0]
                payload = f.normalize_index(original,spec)[0]
                (stage/spec["filename"]).write_bytes(payload)
        intake = f.prepare(ready, ARCHIVE, include_boom=True, fetch=True)
        assert len(intake) == len(specs) and intake == f.prepare(ready, include_boom=True)
        compare(code, ready, cutoff, False)
        direct = root/"direct"
        stage_links(direct, cutoff)
        def incoming(method, url, *, timeout, allow_redirects, **kwargs):
            assert method.lower() == "get" and not allow_redirects and timeout > 0
            spec = next(q for q in specs.values() if q["url"] == url)
            payload = (stage/spec["filename"]).read_bytes()
            # An ordinary text export may use tabs or repeated spaces after a heading.
            if spec["category"] == "ALFRED calendar":
                payload = payload.replace(b"Release: ", b"Release:\t")
            return type("Mock",(),dict(status_code=200,content=payload))
        with patch("requests.sessions.Session.request", side_effect=incoming) as mocked:
            compare(code,direct,cutoff,False)
            assert mocked.call_count == len(fiscal.URL)+len(macro_extra.HEADERS)+len(funding.CODES)
            record("Standalone publisher paths", f"{mocked.call_count} first-party calls simulated. Both source notes and all output values verified.")
        # OECD first edition bounds and BLS comparisons are distinct sources.
        ledger = pd.read_csv(ARCHIVE/"core/macro/cpi_yoy.csv")
        rounds = ledger.dropna(subset=["delta_6m"])
        ref = pd.Timestamp(rounds.reference.iloc[-1])
        ledger = ledger.drop(columns=["value"]).rename(columns={"delta_6m":"value"})
        ledger.to_csv(direct/"core/macro/inflation.csv",index=False)
        series = pd.read_csv(direct/"history/macro_extra/CPI_YOY.csv",parse_dates=["date"]).set_index("date").close
        assert macro_extra._check_cpi(direct,ref,series,cutoff) == ""
        record("CPI release attribution", "OECD extension cannot supply a BLS timestamp or trigger a false BLS validation error.")
        fresh_cutoff = cutoff+pd.Timedelta(weeks=1)
        (ready/"raw/as_of.txt").write_text(fresh_cutoff.isoformat())
        for fetch in (True,False):
            rejected(ValueError,f.prepare,ready,include_boom=True,fetch=fetch)
        (ready/"raw/as_of.txt").write_text(cutoff.isoformat())
        with patch.dict(os.environ, {"C04_STAGED_HISTORY":str(legacy)}):
            rejected(ValueError,f.prepare,ready,include_boom=True,fetch=True)
        blocked = []
        for name, key, fn in [("fiscal", "GDP", fiscal._source), ("funding", "IORB", funding._input),
                              ("macro_extra","CPIAUCNS",macro_extra._read_fred)]:
            path = stage/specs[key]["filename"]
            data = path.read_bytes()
            input_dir = ready if name=="macro_extra" else ready/"raw"/name
            for fetch in (False, True):
                rejected(ValueError,fn,input_dir,key,fresh_cutoff,fetch)
            path.write_bytes(data+b"\n")
            for fetch in (False, True):
                rejected(ValueError,fn,input_dir,key,cutoff,fetch)
                rejected(ValueError,f.prepare,ready,fetch=fetch)
            path.write_bytes(data)
            blocked.append(name)
        assert len(f.prepare(ready,include_boom=True)) == len(specs)
        record("Stage integrity", "Rejected modified bytes, cutoff changes, external C04_STAGED_HISTORY and raw index reuse. "
               "Tested in batch and in "+", ".join(blocked)+".")
        incomplete = root/"incomplete"
        copy(ARCHIVE,incomplete,"raw/as_of.txt")
        rejected(FileNotFoundError,f.prepare,incomplete,ARCHIVE,include_boom=True,fetch=False)
        assert not (incomplete/"staged").exists()
        for malformed in (b"<!DOCTYPE html>", b"observation_date,XYZ\n", b"observation_date,UNRATE\n"):
            with patch("requests.sessions.Session.request",return_value=type("MockResponse",(),dict(status_code=200,content=malformed))) as mocked:
                rejected(ValueError,f.prepare,incomplete,ARCHIVE,include_boom=True,fetch=True)
                assert mocked.call_count == 1 and not (incomplete/"staged").exists()
        record("Incomplete or malformed capture", "Fresh live inputs required even with prior. No staging on HTML or wrong publisher headers.")
    return list(CHECKS)


if __name__ == "__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("work",type=Path)
    for record in run(p.parse_args().work):
        print(record["status"],record["check"],record["detail"])
