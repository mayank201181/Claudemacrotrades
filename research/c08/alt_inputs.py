"""Record and verify public acquisition requests used by alt.py and alt_official.py.

This is an input manifest, separate from the pre-outcome event freeze.
Run at the repository root. No archived observations are committed.
"""
from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import io
import json
import re
from pathlib import Path

from alt_archives import FOLDER, plan
from alt_sources import BASE, INDEED_FOLDER, indeed_plan
from snapshots import ROOT

MANIFEST = ROOT / "alt_inputs.csv.gz"
OBJECTIVE = {
    "kr": ("Find the exact Korean Customs Service provisional exports AND imports in billions of US dollars, "
           "million USD or 억 달러 for days 1 to 10 or 20 only as named. Prefer customs.go.kr, eiec.kdi.re.kr, "
           "korea.kr then official news. Include publication date, title and exact amounts."),
    "cn": ("Find the exact weekly China MoT logistics bulletin for the specified dates, Chinese title, "
           "publication date, headline numbers for 完成集装箱吞吐量 万标箱 and 邮政快递揽收量 亿件. "
           "Prefer mot.gov.cn, gov.cn or CCTV then full text reprints. No other periods."),
}
COUNT = {"kr": 6, "kr2": 8, "kr3": 5, "kr4": 10, "kr5": 10, "cn": 6}
# Include auxiliary evidence for launches and cross-checks. Exclude unused downloads.
CODES = set("""
    ALFRED180.txt ALFRED465.txt ICSA.csv WEI.csv CES0500000003.csv CUSR0000SETB01.csv
    CUSR0000SETG01.csv ENPLANE.csv JTSJOL.csv asia_hk.csv asia_ph.csv asia_th.csv
    chn_retail.json d006002.csv d006004.csv de_launch.txt destatis.txt hk_original.csv
    hkcpi.json hkgdp.json hkret2.json moea.csv ukemp.json wei_launch.txt wld_mx.json
    wld_mm.json world_gdp.csv wto_VNM_EXP.json
""".split())


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def inputs():
    rows = []
    countries = {p.stem.split("_")[1] for p in INDEED_FOLDER.glob("commits_*.json")}
    snapshots = {f"{c}_{s}.csv" for c in countries for d, s in indeed_plan(c)}
    for pointer in sorted(BASE.rglob("*.url")):
        path = pointer.with_suffix("")
        name = path.relative_to(BASE).as_posix()
        agency = path.parent.name
        url = pointer.read_text()
        if agency == "alt":
            if not (name in CODES or re.match(
                r"(?:^pw_|^dts_|^tsa\d|^dol\d|^kcs\d|^mot\d|^page_|^oecd_|^wto_.+VOL\.json|^[MW][KG].+\.xls)", name
            )):
                continue
        elif agency == "indeed":
            if path.name not in snapshots and not path.name.startswith("commits_"):
                continue
        elif agency not in ("aemo", "weekly_eia", "vintages", "wei_vintages"):
            continue
        assert url.startswith("https://") or url.startswith("http://")
        assert not re.search(r"(?i)(?:api[_-]?key|password|token)=", url)
        mode = "http" if url.startswith((
            "https://sdmx.oecd.org/", "https://raw.githubusercontent.com/",
            "https://api.github.com/", "https://www.eia.gov/"
        )) else "public_text"
        rows.append((name, mode, url, "", digest(path)))
    lookups = {k: plan(k) for k in COUNT}
    for path in sorted(FOLDER.glob("*.txt")):
        group = path.stem.split("_")[0]
        rows.append((path.relative_to(BASE).as_posix(), "public_search", lookups[group][path.stem],
                     COUNT[group], digest(path)))
    return sorted(rows)


def write():
    raw = io.StringIO()
    writer = csv.writer(raw, lineterminator="\n")
    writer.writerow(["path", "method", "request", "results", "sha256"])
    writer.writerows(inputs())
    MANIFEST.write_bytes(gzip.compress(raw.getvalue().encode(), compresslevel=9, mtime=0))


def records():
    with gzip.open(MANIFEST, mode="rt") as f:
        return list(csv.DictReader(f))


def requests_for(mode):
    requests = {}
    for row in records():
        if row["method"] != mode:
            continue
        if mode == "public_search":
            args = dict(query=row["request"], numResults=int(row["results"]),
                        objective=OBJECTIVE[Path(row["path"]).stem[:2]])
        else:
            args = row["request"]
        requests[row["path"]] = args
    print(json.dumps(requests, ensure_ascii=False, indent=2))


def check():
    source = records()
    errors = []
    for row in source:
        path = BASE / row["path"]
        if not path.is_file() or digest(path) != row["sha256"]:
            errors.append(row["path"])
        if row["method"] != "public_search":
            pointer = Path(str(path)+".url")
            if not pointer.exists() or pointer.read_text() != row["request"]:
                errors.append(pointer.name)
    if errors:
        raise ValueError((len(errors), errors[:10]))
    declared = {v["path"] for v in source}
    assert len(declared) == len(source)
    with (ROOT / "alt_issues.csv").open() as f:
        for r in csv.DictReader(f):
            assert r["evidence"] in declared and digest(BASE / r["evidence"]) == r["sha256"]
    print(f"Checked {len(source)} acquisition records ({MANIFEST.stat().st_size:,} compressed bytes)")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["index","check","http","public_text","public_search"])
    args = parser.parse_args()
    if args.action == "index":
        write()
        check()
    elif args.action == "check":
        check()
    else:
        requests_for(args.action)
