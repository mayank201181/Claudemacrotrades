"""Public receipts and pinned C12 code. Adapted from D06 c1de7ecf."""
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import time
from urllib.parse import urlparse

import pandas as pd
import requests

WORK = Path(os.environ["D07_WORK"]).resolve()
if WORK.is_relative_to(Path("../..").resolve()):
    raise ValueError("Use a scratch directory outside the checkout for D07_WORK")
CACHE = WORK / "cache"
OUTPUT = WORK / "prices"
CODE = Path("code")
CHARTS = Path("charts")
END = pd.Timestamp("2026-12-18")
BASE = "d9df1289bca7b78c986909bf65a50d5109ee8760"
TASK = "astra_tasks/D07_daily_2026-12-21.md"
CHECKSUM = "a68ac02ee545d0a38f242d8570562f4db25f8f5060212b3a81e28da2af8375d9"
PINS = {
    "c12": "ba4d863e9534369c48c5da76053eee7df9c95d18",
    "d06": "c1de7ecf3bbf1a9045e678c2fc3b257077ca85c9",
    "inputs": "129a27a53f0e26708a1ac8dec02e5ee4936073f6",
}
REFS = WORK / "refs" / "research"
C12 = REFS / "c12" / "code"
NY = "America/New_York"
EARLY = ("USDJPY", "EURUSD", "AUDUSD")
SPOT = {
    "GBPUSD": "GBPUSD=X", "USDJPY": "JPY=X", "EURUSD": "EURUSD=X", "AUDUSD": "AUDUSD=X",
    "USDCNH": "CNH=X", "USDMXN": "MXN=X", "USDKRW": "KRW=X", "USDIDR": "IDR=X",
    "USDTWD": "TWD=X", "USDINR": "INR=X",
}
DAILY = {"DXY": "DX-Y.NYB", "Brent": "BZ=F", "KOSPI": "^KS11", "SOX": "^SOX",
         "NDX": "^NDX", "Gold": "GC=F", "WTI": "CL=F"}
HOSTS = {"raw.githubusercontent.com", "www.federalreserve.gov", "home.treasury.gov",
         "query1.finance.yahoo.com", "www.cftc.gov", "www.mof.go.jp", "data-api.ecb.europa.eu",
         "stats.bis.org", "www.eia.gov", "www.bankofengland.co.uk", "www.rba.gov.au"}


def read_git(rev, path):
    return subprocess.check_output(["git", "cat-file", "blob", f"{rev}:{path}"])


def verify():
    assert sha256(read_git(BASE, TASK)).hexdigest() == CHECKSUM
    assert sha256(Path("../../", TASK).read_bytes()).hexdigest() == CHECKSUM


def snapshots():
    verify()
    C12.mkdir(parents=True, exist_ok=True)
    for f in ("fx.py", "tff.py", "rates.py", "early_fx.py", "fx_sources.csv", "early_sources.csv",
              "tff_inputs.csv", "tff_calendar.csv", "rates_pins.csv", "fx_series.csv"):
        (C12 / f).write_bytes(read_git(PINS["c12"], "research/c12/code/" + f))
    for path in (CACHE, OUTPUT, CHARTS, WORK / "run"):
        path.mkdir(exist_ok=True, parents=True)


def fetch(job):
    name, url, pin = job
    assert urlparse(url).hostname in HOSTS and url.startswith("https://")
    assert Path(name).name == name
    dest, meta = CACHE / name, CACHE / (name + ".meta")
    if not dest.exists():
        r = requests.get(url, timeout=300, allow_redirects=False,
                         headers={"User-Agent": "D07-public-research/1.0"})
        if r.status_code != 200:
            raise ValueError(f"{name} HTTP {r.status_code} {r.headers.get('Retry-After', '')}")
        dest.write_bytes(r.content)
        meta.write_text(json.dumps(dict(file=name, url=url, sha256=sha256(r.content).hexdigest(),
                                        fetched_utc=datetime.now(timezone.utc).isoformat(timespec="seconds"))))
    data = json.loads(meta.read_text())
    assert data["url"] == url and data["sha256"] == sha256(dest.read_bytes()).hexdigest(), name
    if pin:
        assert data["sha256"] == pin, name
    return data


def group(items):
    rows = []
    for job in items:
        cached = (CACHE / job[0]).exists()
        try:
            rows.append(fetch(job))
        except (ValueError, requests.RequestException) as exc:
            print(str(exc), flush=True)
            raise
        if not cached:
            print(job[0], flush=True)
            if job[0].endswith(".json"):
                time.sleep(2)
    return rows


def acquire():
    snapshots()
    groups = defaultdict(list)
    from news import wires
    wires()
    saved = pd.read_csv(CODE / "market_sources.csv").set_index("file", verify_integrity=True)
    for name, line in saved.drop("wires.zip").iterrows():
        host = urlparse(line.url).hostname
        pin = line.sha256 if host == "raw.githubusercontent.com" else None
        groups[host].append((name, line.url, pin))
    with ThreadPoolExecutor(max_workers=7) as pool:
        rows = [r for batch in pool.map(group, groups.values()) for r in batch]
    rows.append(json.loads((CACHE / "wires.zip.meta").read_text()))
    assert sorted(saved.index) == sorted(row["file"] for row in rows)
    receipts = pd.DataFrame(rows).sort_values("file")
    receipts.to_csv(WORK / "market_sources.csv", index=False)
    for r in receipts.itertuples():
        if r.sha256 != saved.at[r.file, "sha256"]:
            print(f"{r.file} payload changed. Checking normalized hashes in markets.py.")


if __name__ == "__main__":
    acquire()
