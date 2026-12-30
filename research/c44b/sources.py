"""Only source acquisition and structural checks. No signals or payoffs here."""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
import datetime as dt
import hashlib
import importlib
from io import BytesIO
import json
import re
from pathlib import Path
import subprocess
import sys
from time import sleep

import pandas as pd
import requests

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
LOCAL = HERE / ".local"
WORK = LOCAL / "inputs"
C44 = "5a693ce6734ee1bcabd1a7440bfb7a39dab3663f"
TASK = "astra_tasks/C44b_gas_front_confirm_2026-12-27.md"
TASK_SHA = "6a626b0e60d5d3c983cbac4a2f2e82ef3f11cf46892f3c3d62fcb5dda269a98c"
BASE = "ecc1753ee0d3d39d0b78de53627b1b713c975e37"
GH = "https://raw.githubusercontent.com/"
DUTTA = GH + "shouryadutta/Henry-hub-risk-premia/728bc382b6a109ede1080384bdcdd30afe25c5c2/"
STUDIES = {
    "seasonal.pdf": "https://arxiv.org/pdf/2612.23919v2",
    "expiry.R": DUTTA+"R/03_expiry.R",
    "expiry.csv": DUTTA+"output/tables/expiry_table.csv",
    "storage.html": "https://www.nber.org/papers/w13249",
    "gas.html": "https://www.eia.gov/energyexplained/natural-gas/factors-affecting-natural-gas-prices.php",
    "mosca.md": GH+"antoniomosca27/concurrent-cold/ad5569723599f348dcea0924c1560447d91749ce/README.md",
    "storage.md": GH+"syulimo/henry-hub-storage/a81826dfc96b735769d80e3ff9626ee0deaf26e0/README.md",
    "spreads.csv": GH+"pst-group/pysystemtrade/bbf5cf823e16be1cca27493a94099eb8cf33f6e7/data/futures/csvconfig/spreadcosts.csv",
}


def git_file(revision, name):
    return subprocess.check_output(["git", "show", f"{revision}:{name}"], cwd=REPO)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def dependencies():
    """Use verified draft readers in an ignored local subtree, without editing them."""
    if digest(git_file(BASE, TASK)) != TASK_SHA:
        raise ValueError("The task has changed")
    vendor = LOCAL / "vendor"
    package = vendor / "research" / "c44"
    package.mkdir(parents=True, exist_ok=True)
    for name in ("__init__", "inputs", "curves", "physical", "external", "features"):
        (package / (name+".py")).write_bytes(git_file(C44, "research/c44/"+name+".py"))
    sys.path[:0] = [str(REPO), str(vendor/"research")]
    return tuple(importlib.import_module("c44."+k) for k in
                 ("inputs", "curves", "physical", "external", "features"))


inputs, curves, physical, external, features = dependencies()
STUDIES["weather.csv"] = external.ERA+"outputs/historical_degree_days.csv"
STUDIES["weather_method.py"] = external.ERA+"scripts/fetch_historical_weather.py"
END = inputs.END


def extra(key, url, offline=True, folder="references"):
    dest = WORK / folder
    dest.mkdir(parents=True, exist_ok=True)
    path = dest / key
    meta = dest / (key+".meta.json")
    if not path.exists() and not offline:
        for i in range(5):
            try:
                r = requests.get(url, timeout=(12, 90), headers={"User-Agent": "Mozilla/5.0"})
                r.raise_for_status()
                if not r.content:
                    raise ValueError(f"Empty {key}")
                break
            except requests.RequestException:
                if i == 4:
                    raise
                sleep(2**i)
        info = dict(url=url, utc=dt.datetime.now(dt.timezone.utc).isoformat(),
                    sha256=digest(r.content), resolved=r.url)
        path.write_bytes(r.content)
        meta.write_text(json.dumps(info))
    content = path.read_bytes()
    m = json.loads(meta.read_bytes())
    if url != m["url"] or digest(content) != m["sha256"]:
        raise ValueError(f"Failed cache validation {path}")
    return content


def read_energy():
    e, store = inputs.store(WORK, False)
    skip = {"tf_docs", "tf_data", "NG"}  # no second TTF venue, no undated gas backfill
    keys = [k for k in store.urls if k not in skip and not k.endswith("_1h")]
    fail = []
    priority = [*e.EXPIRES, "apr20", "yh_ng", "ng1", "ng2", "ng3", "ng4", "ng_old", "NG=F", "us"]
    for k in priority + [k for k in keys if k not in priority]:
        try:
            store.read(k)
        except (requests.RequestException, ValueError) as exc:
            print(k, str(exc)[:180], flush=True)
            fail.append(k)
    store.write()
    if fail:
        raise RuntimeError(f"Unresolved inputs: {fail}")


def read_physical():
    """Limit C44's EIA survey and first-publication loader to US gas."""
    s = physical.Store(WORK, False)
    keys = ["gas_three", "supp_index", "ff16", "ff26", "gas", "gas_dates", "ngwu",
            "gas_original", "gas_exceptions", "gas_notes", "ff", "tv",
            *(f"inv{y}" for y in range(2014, 2027))]
    failed = []

    def pull(link):
        try:
            s.get(*link)
        except (requests.RequestException, ValueError) as exc:
            failed.append(link[0])
            print(link[0], str(exc)[:180], flush=True)
    try:
        with ThreadPoolExecutor(3) as pool:
            list(pool.map(pull, [(k,) for k in keys]))
            pairs = [(k, url) for d, k, url in physical.weekly_issues(s.get("ngwu"))
                     if k != "ngwu_20040909"]
            pairs += [("supp_"+key, url+"bullets_storage_1.html")
                      for issued, _, key, url in physical.supplements(s.get("supp_index"))
                      if issued > pd.Timestamp("2026-04-16")]
            for j, _ in enumerate(pool.map(pull, pairs)):
                if j % 200 == 0:
                    print(j, "of", len(pairs), flush=True)
    finally:
        s.log()
    if failed:
        raise RuntimeError(f"Missing EIA sources {failed}")


def read_reference():
    for key, url in STUDIES.items():
        extra(key, url, False)
    s = physical.Store(WORK, False, "external")
    for k, url in external.sources().items():
        if k.startswith("us_"):
            s.get(k, url)
    s.log()
    # Only the US futures-only reports are needed.
    for k, url in cot_urls().items():
        extra(k, url, False, "position")


def early_issues():
    index = physical.visible((WORK/"physical/files/ngwu").read_bytes())
    paths = re.findall(r'href="(/naturalgas/weekly/archivenew_ngwu/20(?:00|01|02)/\d\d_\d\d(?:/pdf/[a-zA-Z0-9_-]+\.pdf)?)/?\s*"', index)
    for path in sorted(set(paths)):
        d = path.split("/")[4]+path.split("/")[5].replace("_", "")
        if d < "20020509":
            url = "https://www.eia.gov"+path+("" if path.endswith(".pdf") else "/")
            yield "aga_"+d, url


def read_early():
    s = physical.Store(WORK, False, "physical")
    for key, url in early_issues():
        try:
            s.get(key, url)
        except requests.RequestException as ex:
            print(key, ex, flush=True)


def cot_urls():
    return {
        **{f"legacy{y}.zip": inputs.COT+f"files/dea/history/deacot{y}.zip"
           for y in range(2000, 2027)},
        "hist.zip": inputs.COT + "files/dea/history/fut_disagg_txt_hist_2006_2016.zip",
        **{f"{y}.zip": inputs.COT+f"files/dea/history/fut_disagg_txt_{y}.zip"
           for y in range(2017, 2027)},
        "schedule.html": inputs.COT+"MarketReports/CommitmentsofTraders/ReleaseSchedule/index.htm",
        "notices.html": inputs.COT+"MarketReports/CommitmentsofTraders/HistoricalSpecialAnnouncements/index.htm",
    }


def receipts():
    records = []
    for path in sorted(WORK.rglob("*.json")):
        rel = path.relative_to(WORK)
        if path.name.endswith(".meta.json"):
            raw = path.with_name(path.name.removesuffix(".meta.json"))
        elif rel.parts[1] == "files":
            raw = path.with_suffix("")
        else:
            continue
        row = json.loads(path.read_bytes())
        if digest(raw.read_bytes()) != row["sha256"]:
            raise ValueError(raw.name)
        records.append(dict(scope=rel.parts[0], key=raw.name, url=row["url"],
                            utc=row.get("utc", row.get("fetched_utc")),
                            sha256=row["sha256"], size=raw.stat().st_size,
                            status=row.get("status", 200)))
    for commit, names in (
        (BASE, [TASK, "analogs/markets.py", "scripts/settlement.py"]),
        (C44, ["research/c44/"+k for k in ("inputs.py", "curves.py", "features.py", "physical.py",
                                           "external.py", "frozen.md", "verdict.md", "tests.csv")]),
        (inputs.C32, ["research/c32/energy.py", "research/c32/verdict.md"]),
        (inputs.C33, ["research/c33/sources/cot_releases.csv"]),
        (physical.TV_COMMIT, [physical.TV_PATH]),
    ):
        for name in names:
            data = git_file(commit, name)
            url = f"https://github.com/mayank201181/Claudemacrotrades/blob/{commit}/{name}"
            records.append(dict(scope="git", key=name, url=url, utc=subprocess.check_output(
                ["git", "show", "-s", "--format=%cI", commit], cwd=REPO, text=True).strip(),
                sha256=digest(data), size=len(data), status="git commit"))
    return pd.DataFrame(records)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("source", choices=["energy", "physical", "refs", "early", "all"])
    part = p.parse_args().source
    for name, method in [("energy", read_energy), ("refs", read_reference), ("physical", read_physical), ("early", read_early)]:
        if part in [name, "all"]:
            method()
