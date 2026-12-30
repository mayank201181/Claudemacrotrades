"""C18 input acquisition alone, no target or outcome calculation."""
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from hashlib import sha256
from io import BytesIO
from pathlib import Path
import json
import subprocess
import time
from urllib.parse import quote, urlparse

import pandas as pd
import requests

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / ".work" / "raw"
TABLES = ROOT / "tables"
NY = "America/New_York"
END = pd.Timestamp("2026-12-24")
G10 = "EURUSD USDJPY GBPUSD USDCHF AUDUSD NZDUSD USDCAD USDSEK USDNOK".split()
ASIA = "USDCNH USDKRW USDINR USDIDR USDTHB USDSGD USDTWD USDMYR".split()
NY_FX = G10 + ["USDCNH", "USDTHB", "USDSGD"]
INV = {"EURUSD", "GBPUSD", "AUDUSD", "NZDUSD"}
PINS = {"d10": "b02281d02cef6b4d55212afa5a958dc34f024bd7",
        "d10b": "81507be946392a27b3a2b0eb5dfbc2ec8766ed33",
        "c12": "ba4d863e9534369c48c5da76053eee7df9c95d18"}
TASK = "astra_tasks/C18_layered_dollar_year_turn_2026-12-26.md"
DIGEST = "e2e274e6b6fb4238eb86d6d6e2a76fbfe5c3eb556046709566fad757983376c3"
HOSTS = {"raw.githubusercontent.com", "www.federalreserve.gov", "home.treasury.gov",
         "data-api.ecb.europa.eu", "query1.finance.yahoo.com", "www.bis.org",
         "www.bankofengland.co.uk", "www.mof.go.jp", "cdn.cboe.com", "fred.stlouisfed.org"}


def prior(topic, file):
    return subprocess.check_output(["git", "show", f"{PINS[topic]}:research/{topic}/{file}"], cwd=ROOT)


def saved(topic, file):
    return pd.read_csv(BytesIO(prior(topic, "code/" + file + ".csv")))


def jobs():
    assert sha256((ROOT.parents[1] / TASK).read_bytes()).hexdigest() == DIGEST
    jobs = {}

    def add(name, url, digest=""):
        assert name not in jobs and Path(name).name == name
        assert urlparse(url).hostname in HOSTS and url.startswith("https://")
        jobs[name] = name, url, digest

    for r in saved("d10b", "sources").itertuples():
        f = r.file
        if ((f.startswith("OANDA_") and f.split("_")[1] in NY_FX)
                or (f.startswith("qhs_") and (f[4:10] in G10 or "dictionary" in f))
                or ("PS_M1" in f and f[:6] in G10)):
            add(f, r.url, r.sha256)
        if f in {"h10.zip", "h15.zip", "tsy2026.csv", "t06_bis.html", "bis_287.html"}:
            add(f, r.url)
        if f == "t06_ECB.csv":
            add(f, r.url.replace("2003-01-01", "1999-01-01").replace("2026-12-23", "2026-12-24"))
    for r in saved("d10", "market_sources").itertuples():
        if r.file in {"BRENT_W.csv", "Brent05.csv", "Brent16.csv"}:
            add(r.file, r.url, r.sha256)
    for r in saved("c12", "rates_pins").itertuples():
        if r.file in {"ukglc.zip", "uknew.zip", "jgb.csv", "jgbcur.csv", "eu2.csv", "wt3401.csv"}:
            add(r.file, r.url, r.sha256 if r.file == "wt3401.csv" else "")
    add("vix.csv", "https://cdn.cboe.com/api/global/us_indices/daily_prices/VIX_History.csv")

    def yahoo(name, sym, start, interval, end="2026-12-24 22:00"):
        ts = lambda x: int(pd.Timestamp(x, tz="UTC").timestamp())
        add(name+".json", "https://query1.finance.yahoo.com/v8/finance/chart/" + quote(sym) +
            f"?period1={ts(start)}&period2={ts(end)}&interval={interval}")

    for asset, sym in (("SPX", "^GSPC"), ("DXY", "DX-Y.NYB"), ("MOVE", "^MOVE"),
                       ("Gold", "GC=F"), ("Brent", "BZ=F"), ("VIX", "^VIX")):
        yahoo(asset, sym, "1984-01-01", "1d")
    for p in G10 + ASIA + ["DXY"]:
        symbol = "DX-Y.NYB" if p == "DXY" else (p if p in INV else p[3:]) + "=X"
        yahoo(p + "_hour", symbol, "2026-09-01", "1h")
        yahoo(p + "_minute", symbol, "2026-12-24 17:00", "1m")
    for name, sym in (("SPX", "^GSPC"), ("VIX", "^VIX"), ("Gold", "GC=F"),
                      ("Brent", "BZ=F"), ("Feb", "BZG27.NYM"), ("MOVE", "^MOVE")):
        yahoo(name+"_hour", sym, "2026-12-15", "1h")
    return jobs


def download(job):
    name, url, digest = job
    target = CACHE / name
    meta = CACHE / (name + ".meta")
    if meta.exists() and json.loads(meta.read_text())["status"] not in (502,503,504):
        row = json.loads(meta.read_text())
        assert row["url"] == url
    else:
        hdr = {"User-Agent": "C18-public-research/1.0"}
        for backoff in (0, 4, 12, 24):
            if backoff:
                time.sleep(backoff)
            r = requests.get(url, headers=hdr, timeout=150, allow_redirects=False)
            if r.status_code not in (502, 503, 504):
                break
        if "raw.githubusercontent.com" in url:
            time.sleep(1.1)
        row = dict(file=name, url=url, status=r.status_code, bytes=len(r.content),
                   fetched_utc=datetime.now(timezone.utc).isoformat(timespec="seconds"),
                   sha256=sha256(r.content).hexdigest())
        if r.ok and r.status_code == 200:
            target.write_bytes(r.content)
        meta.write_text(json.dumps(row))
        print(name, r.status_code, len(r.content), flush=True)
        if "yahoo.com" in url:
            time.sleep(3)
        if r.status_code == 429:
            print("Rate limited", r.headers.get("Retry-After"), flush=True)
    if row["status"] == 200:
        assert sha256(target.read_bytes()).hexdigest() == row["sha256"]
        assert not digest or row["sha256"] == digest, name
    return row


def acquire():
    CACHE.mkdir(parents=True, exist_ok=True)
    TABLES.mkdir(exist_ok=True)
    groups = defaultdict(list)
    for job in jobs().values():
        groups[urlparse(job[1]).hostname].append(job)

    def batch(group):
        rows = []
        for task in group:
            row = download(task)
            rows.append(row)
            if row["status"] in (401, 403, 429):
                break
        return rows

    with ThreadPoolExecutor(max_workers=7) as pool:
        receipts = [r for group in pool.map(batch, groups.values()) for r in group]
    source = pd.DataFrame(receipts).sort_values("file").reset_index(drop=True)
    path = TABLES / "sources.csv"
    if path.exists():
        old = pd.read_csv(path)
        if not old[["file","url","sha256"]].equals(source[["file","url","sha256"]]):
            source.to_csv(CACHE.parent / "replay_sources.csv", index=False)
            raise RuntimeError("Receipt changed. Inspect .work/replay_sources.csv before rebuilding.")
    else:
        source.to_csv(path, index=False)
    print(source.status.value_counts())


if __name__ == "__main__":
    acquire()
