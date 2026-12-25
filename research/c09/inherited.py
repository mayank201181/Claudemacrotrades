"""Trace all 175 fixed discovery histories back to their available public inputs.

Directions, dates and flags are checked separately from coverage of a release
schedule alone. Keep all gaps in the C08 publication archive intact.
"""
from __future__ import annotations

from argparse import ArgumentParser
from collections import Counter, defaultdict
import csv
from datetime import date
import gzip
from hashlib import sha256
import json
from pathlib import Path
import re

from replay_releases import (ARCHIVE, CUT, DAY, HERE, Print, assessments, end, inherited_paths,
                             month, read_csv, start)
from run_history import encode

COUNTRIES = "https://raw.githubusercontent.com/mayank201181/Claudemacrotrades/80d9f8f7e589d6fbc9c4e85a56e189579ee82b69/hist/"
INDEED = "https://raw.githubusercontent.com/hiring-lab/job_postings_tracker/"
API = "https://api.github.com/repos/hiring-lab/job_postings_tracker/commits"
BDI = ("https://raw.githubusercontent.com/okankoken/Copper_Prediction_with_Machine_Learning/"
       "6c85e7313e274e3940759e5c66e7f188ed0aba4f/data/raw/shipping/baltic_dry_index_daily.csv")
CODES = ("FR", "GB", "NL", "US")


def digest(file):
    return sha256(file.read_bytes()).hexdigest()


def inputs(work, raw):
    src = work/"research"/"c08"
    pinned = json.loads((HERE/"manifest.json").read_text())["c08_sha256"]
    for name in ("classic_map.csv", "alt_map.csv", "macro_dates.csv.gz", "macro_map.csv", "lead_calendar.csv.gz"):
        assert digest(src/name) == pinned[name]
    assert digest(src/"alt_inputs.csv.gz") == ARCHIVE
    hashes = json.loads((HERE/"grid.json").read_text())["input_hashes"]
    for file in ("usmacro.csv", "oecd.csv", "cash.csv"):
        assert digest(work/"inputs"/file) == hashes[file]
    files = {}
    for r in read_csv(src/"alt_inputs.csv.gz"):
        name = r["path"]
        if not re.fullmatch(r"indeed/(?:commits_)?(?:FR|GB|NL|US)_[a-f0-9]+\.(?:json|csv)", name):
            continue
        assert r["request"].startswith((API+"?", INDEED))
        assert digest(raw/name) == r["sha256"] and name not in files
        files[name] = r["request"], r["sha256"]
    assert len(files) == 237
    for name, url in (("BDI.csv", BDI), ("taiwan.json", COUNTRIES+"taiwan.json"),
                      ("mexico.json", COUNTRIES+"mexico.json")):
        files[name] = url, digest(raw/name)
    return files


def plan(raw, files, code):
    commits = []
    sources = {file for file in files if file.startswith(f"indeed/commits_{code}_")}
    for page in range(1, len(sources)+1):
        name = f"indeed/commits_{code}_{page}.json"
        assert name in sources
        for r in json.loads((raw/name).read_bytes()):
            stamp = date.fromisoformat(r["commit"]["committer"]["date"][:10])
            if stamp < CUT:
                commits.append((stamp, r["sha"]))
    chosen = {}
    for d, revision in sorted(commits):
        chosen.setdefault(month(d), (d, revision))
    return sorted(set(chosen.values()) | {max(commits)})


def postings(file, code, stamp):
    """Ignore unadjusted files and allow the two vintages of SA column names."""
    with file.open(encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        fields = ("indeed_job_postings_index_SA", "seasonally_adjusted_pct_chng_feb_1")
        field = next((s for s in fields if s in reader.fieldnames), None)
        if field is None:
            return
        seen = set()
        for r in reader:
            if r["variable"] != "total postings":
                continue
            ref = date.fromisoformat(r["date"])
            assert ref not in seen and ref <= stamp and r["jobcountry"] == code
            seen.add(ref)
            if r[field] in ("", ".", "NA", "NaN"):
                continue
            v = float(r[field]) + (100 if field == fields[1] else 0)
            assert v > 0
            yield ref, v


def indeed(raw, files, code, details, spec):
    selected = plan(raw, files, code)
    first = {}
    for stamp, revision in selected:
        name = f"indeed/{code}_{revision}.csv"
        if name not in files:
            # Not in C08's manifest. A later recovery cannot enter the replay.
            continue
        assert files[name][0] == f"{INDEED}{revision}/{code}/aggregate_job_postings_{code}.csv"
        frame = dict(postings(raw/name, code, stamp))
        count = len(first)
        for ref, v in frame.items():
            first.setdefault(ref, (stamp+DAY, v))
        details[name] = {"issue": stamp+DAY, "sa_rows": len(frame), "added": len(first)-count}
    assert {n for n in files if n.startswith("indeed/"+code+"_")} <= details.keys()
    launch = min(d for d, _ in first.values())
    assert str(launch) == spec["launch"] and len(first) == int(spec["n"])
    obs = [Print(d, t, x, d >= launch, d >= launch) for d, (t, x) in sorted(first.items())]
    assert all(a.known <= b.known for a, b in zip(obs, obs[1:]))
    assert sum(r.quality for r in obs) == int(spec["point_in_time_rows"])
    return obs


def national(file, measure, delay):
    raw = json.loads(file.read_bytes())[measure]
    assert raw["f"] == "monthly"
    for stamp, value in raw["p"]:
        d = date.fromisoformat(stamp)
        yield Print(d, start(month(d)+delay+1), float(value), False)


def additional(work, raw, files, specs, details, catalog):
    data = defaultdict(list)
    for code in CODES:
        name = "indeed_"+code.lower()
        data[name] = indeed(raw, files, code, details, specs[name])
    assert specs["baltic"]["source"] == BDI
    for r in read_csv(raw/"BDI.csv"):
        d = date.fromisoformat(r["date"])
        data["baltic"].append(Print(d, d+2*DAY, float(r["baltic_dry_index"]), True))
    for r in read_csv(work/"inputs"/"cash.csv"):
        if r["COPPER"] and r["GOLD"]:
            d = date.fromisoformat(r["date"])
            data["copper_gold"].append(Print(d, d+2*DAY, float(r["COPPER"])/float(r["GOLD"]), True))
    for k in ("baltic", "copper_gold"):
        assert sum(r.known <= CUT for r in data[k]) == int(specs[k]["n"])
    for series, name, key, delay in (("IP_TWN", "taiwan.json", "industrial_production", 2),
                                     ("PMI_MEX", "mexico.json", "pmi", 1)):
        assert specs[series]["source"] == files[name][0]
        raw_prints = [p for p in national(raw/name, key, delay) if p.known <= CUT]
        assert len(raw_prints) == int(specs[series]["n"])
        data[series] = raw_prints
    needed = {r["series"] for r in catalog if r["source"] in ("usmacro", "oecd")}
    for name in ("usmacro.csv", "oecd.csv"):
        for r in read_csv(work/"inputs"/name):
            if r["series"] in needed:
                data[r["series"]].append(Print(date.fromisoformat(r["date"]), date.fromisoformat(r["available"]),
                                               float(r["value"]), r["eligible"] == "1"))
    assert needed <= data.keys()
    return {k: assessments(v, specs[k]) for k, v in data.items()}


def dated_months(calendar):
    """Verify availability and quality only. No values are imputed."""
    by_month = {}
    for r in calendar:
        ref = month(date.fromisoformat(r["date"]))
        assert ref not in by_month and r["vintage"] != "prelaunch"
        by_month[ref] = date.fromisoformat(r["available"]), int(r["eligible"])
    signed_dates = {}
    for k in sorted(by_month):
        window = range(k-6, k+1)
        if not all(m in by_month for m in window):
            continue
        release = max(by_month[m][0] for m in window)
        if release <= min(CUT, end(k)+125*DAY):
            signed_dates[release] = start(k), min(by_month[m][1] for m in window)
    return signed_dates


def compare(work, raw):
    c08 = work/"research"/"c08"
    files = inputs(work, raw)
    specs = {r["series"]: r for name in ("classic_map.csv", "alt_map.csv", "macro_map.csv")
             for r in read_csv(c08/name)}
    inventory = [r for r in read_csv(HERE/"prefix_clocks.csv.gz") if r["inherited"] == "1"]
    names = {r["series"] for r in inventory}
    earlier = {(r["signal"], r["start"]): r for r in read_csv(HERE/"release_check.csv")}
    details = {}
    rebuilt = additional(work, raw, files, specs, details, inventory)
    calendars = defaultdict(list)
    for r in read_csv(c08/"macro_dates.csv.gz"):
        if r["series"] in names:
            calendars[r["series"]].append(r)
    dated = {k: dated_months(v) for k, v in calendars.items()}
    original = defaultdict(dict)
    for r in read_csv(c08/"lead_calendar.csv.gz"):
        if r["series"] in names:
            tape = original[r["series"]]
            d = date.fromisoformat(r["available"])
            assert d not in tape
            tape[d] = date.fromisoformat(r["month"]), int(r["direction"]), int(r["eligible"])
    keys, paths = inherited_paths(names)
    assert len(inventory) == len(paths) == 175
    checks = []
    for meta in inventory:
        s, y, name = meta["signal"], meta["start"], meta["series"]
        key, year, n = int(s), int(y), int(meta["assessments"])
        assert keys[key][0] == name
        actual = paths[key, year]
        assert len(actual) == n

        def trim(tape):
            return {d: row for d, row in tape.items() if d.year >= year and month(row[0]) >= 12*year+6}

        assert trim(original[name]) == actual
        route, full, schedule = "signed_calendar", 0, 0
        if name in dated:
            without_signs = {d: (ref, quality) for d, (ref, _, quality) in actual.items()}
            assert trim(dated[name]) == without_signs, (name, year)
            route, schedule = "monthly_dates", n
        if name in rebuilt:
            assert trim(rebuilt[name]) == actual, (name, year)
            full, schedule = n, 0
            route = ("postings" if name.startswith("indeed_") else "country" if name in ("IP_TWN", "PMI_MEX")
                     else "shipping" if name == "baltic" else "metals" if name == "copper_gold"
                     else "macro_inputs")
        elif (s, y) in earlier:
            check = earlier.pop((s, y))
            assert check["series"] == name and int(check["assessments"]) == n and check["differences"] == "0"
            full = int(check["checked"])
            route = "release_check"
        checks.append(dict(signal=s, series=name, start=y, route=route, assessments=n, from_inputs=full,
                           only_schedule=schedule, signed_calendar_only=n-full-schedule,
                           up=sum(side > 0 for _, side, _ in actual.values()),
                           down=sum(side < 0 for _, side, _ in actual.values()),
                           flagged=sum(flag for _, _, flag in actual.values())))
    assert not earlier and set(rebuilt) <= names and all(r["signed_calendar_only"] >= 0 for r in checks)
    records = []
    for name, (url, check) in sorted(files.items()):
        record = dict(file=name, issue="", sa_rows="", added="", url=url, sha256=check)
        record.update(details.get(name, {}))
        records.append(record)
    return checks, records


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--work", type=Path, required=True)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    checks, sources = compare(args.work, args.source)
    print("Inputs", len(sources), "clocks", len(checks), "series", len({r["series"] for r in checks}))
    print("Routes", Counter(r["route"] for r in checks))
    for k in ("assessments", "from_inputs", "only_schedule", "signed_calendar_only"):
        print(k, sum(r[k] for r in checks))
    for name, data in (("inherited_check.csv", checks), ("inherited_inputs.csv.gz", sources)):
        path = HERE/name
        if args.check:
            content = gzip.decompress(path.read_bytes()) if name.endswith(".gz") else path.read_bytes()
            assert encode(data) == content
        else:
            blob = encode(data)
            path.write_bytes(gzip.compress(blob, mtime=0) if name.endswith(".gz") else blob)


if __name__ == "__main__":
    main()
