"""Download pinned, public, derived files only. Run from the repo root.
Set C06_CACHE to a fresh directory outside the checkout when repeating.
"""
import csv
import hashlib
import json
import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.parse import quote
from urllib.request import Request, urlopen

HERE = Path(__file__).resolve().parent
CACHE = Path(os.environ.get("C06_CACHE", str(HERE.parents[2] / "data")))
REPO = "mayank201181/Claudemacrotrades"
with (HERE / "refs.csv").open() as f:
    REFS = {r["branch"].removesuffix("-data"): r["commit"] for r in csv.DictReader(f)}

FILES = {
    "alt": "alt", "analogs": "index", "asiaflows": "asiaflows", "cftc": "cftc hist",
    "countries": "countries snapshot freshness", "drivers": "drivers freshness laggards",
    "flows": "flows", "health": "health", "hybrid": "hybrid brief evolving implied freshness",
    "seasonality": "meta upcoming bt analogs", "technicals": "index indicators brief freshness ta_comparisons",
    "technicals-h4": "h4", "trend": "labels ta_summary ta_context", "vol": "vol brief freshness",
}


def download(branch, path):
    b = branch.removesuffix("-data")
    if b not in REFS or path.startswith("/") or ".." in path.split("/"):
        raise ValueError("Not a public snapshot path")
    dest = CACHE / b / path
    if not dest.is_file():
        dest.parent.mkdir(parents=True, exist_ok=True)
        url = f"https://raw.githubusercontent.com/{REPO}/{REFS[b]}/{quote(path)}"
        with urlopen(Request(url, headers={"User-Agent": "MacroDesk/C06"}), timeout=90) as raw:
            content = raw.read()
        if path.endswith(".json"):
            json.loads(content)
        with NamedTemporaryFile(dir=dest.parent, delete=False) as tmp:
            tmp.write(content)
        os.replace(tmp.name, dest)
    return dest


def get(branch, path):
    return json.loads(download(branch, path).read_bytes())


def record(pair):
    b, path = pair
    data = download(b, path).read_bytes()
    return b, path, len(data), hashlib.sha256(data).hexdigest()


if __name__ == "__main__":
    items = [(b, x + ".json") for b, names in FILES.items() for x in names.split()]
    with ThreadPoolExecutor(max_workers=5) as pool:
        jobs = {p: pool.submit(record, p) for p in items}
    receipts = []
    for p, job in jobs.items():
        if job.exception():
            print(p, job.exception())
        else:
            receipts.append(job.result())
    print(f"Retrieved {len(receipts)} of {len(items)} public files")
    with (HERE / "snapshot.csv").open("w") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(["branch", "path", "bytes", "sha256"])
        writer.writerows(receipts)
    if len(receipts) != len(items):
        raise SystemExit(1)
