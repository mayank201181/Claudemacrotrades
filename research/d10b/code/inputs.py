"""Dated public inputs. Keep downloads and pinned D10/C12 modules outside the checkout."""
import json
import os
import subprocess
import sys
import time
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
from urllib.parse import urlparse

import pandas as pd
import requests

CODE = Path(__file__).resolve().parent
ROOT = CODE.parent
WORK = Path(os.environ.get("D10B_CACHE", Path.home() / ".cache/d10b-20261224")).resolve()
CACHE = WORK / "cache"
D10 = "b02281d02cef6b4d55212afa5a958dc34f024bd7"
C12 = "ba4d863e9534369c48c5da76053eee7df9c95d18"
END = pd.Timestamp("2026-12-23")
NY = "America/New_York"
G10 = "EURUSD USDJPY GBPUSD USDCHF AUDUSD NZDUSD USDCAD USDSEK USDNOK".split()
CROSS = "EURCHF EURGBP EURJPY AUDJPY AUDNZD".split()
ASIA6 = "USDKRW USDIDR USDINR USDMYR USDTHB USDCNH".split()
ASIA = ASIA6 + ["USDSGD", "USDTWD"]
ALL = G10 + ASIA + ["DXY"] + CROSS
INVERSE = {"EURUSD", "GBPUSD", "AUDUSD", "NZDUSD"}
OLD = G10 + CROSS
OANDA = OLD + ["USDCNH", "USDTHB", "USDSGD"]
PROXY = ASIA6[:4] + ["USDTWD"]
REUSE = ["EURUSD", "USDJPY", "USDCHF", "EURCHF", "AUDUSD"] + ASIA6
GIT_FILES = {
    "d10": "t06.py common.py sources.py markets.py t06_sources.csv t06_events.csv t06_targets.csv "
           "t06_coverage.csv t06_touches.csv t06_nearest.csv market_sources.csv market_coverage.csv t09_inputs.py",
    "c12": "fx.py tff.py tff_calendar.csv early_sources.csv fx_sources.csv early_fx.py",
}


def bootstrap():
    CACHE.mkdir(exist_ok=True, parents=True)
    prompt = ROOT.parents[1] / "astra_tasks/D10b_g10_year_turn_2026-12-24.md"
    assert sha256(prompt.read_bytes()).hexdigest() == "3d40b35d0376921b2a5f279f03c99f3079cf7923ca68fd57d1163400fc609293"
    for topic, ref in [("d10", D10), ("c12", C12)]:
        dest = WORK / topic
        dest.mkdir(exist_ok=True)
        for file in GIT_FILES[topic].split():
            b = subprocess.check_output(["git", "cat-file", "blob", f"{ref}:research/{topic}/code/{file}"], cwd=ROOT)
            if not (dest / file).exists() or (dest / file).read_bytes() != b:
                (dest / file).write_bytes(b)
        sys.path.insert(0, str(dest))


def history(name, topic="d10"):
    return pd.read_csv(WORK / topic / (name + ".csv"))


def jobs():
    # Reuse receipts instead of rediscovering a single Asian W1 source.
    a = history("t06_sources").set_index("file")
    b = history("market_sources").set_index("file")
    fx = history("fx_sources", "c12").set_index("input")
    early = history("early_sources", "c12").set_index("input")
    job = {}

    def add(name, url, pin=""):
        assert name not in job and Path(name).name == name
        job[name] = url, pin

    for name, r in a.iterrows():
        if name.startswith("t06_") or (name.startswith("OANDA_") and "USDMXN" not in name):
            add(name, r.url, r.sha256 if name.endswith("parquet") else "")
    for name, r in b.iterrows():
        if name.startswith(("DXY", "tff", "financial_lf", "USDTWD", "USDSGD")) or name in (
                "back.zip", "h10.zip", "h15.zip", "tsy2026.csv"):
            add(name, r.url)
    for name, r in fx.iterrows():
        if name.startswith(("OANDA_GBPUSD", "OANDA_NZDUSD", "OANDA_USDCAD")):
            add(name, r.url, r.sha256)
    # OANDA daily archives as in t06. SGD is D10 t09's exact vendor revision.
    pins = {
        "USDSGD": "6242d3f83b035e8a193c9d7e7e2d137d9e5850bf",
        "USDSEK": "b2b598403db291e62e87396217b53871e6cb4a50",
        "USDNOK": "d591423b86c959f609ece5ae9dc9c6f69d2f4f49",
        "EURGBP": "fed8ea3f10eacd0adbbc915b616cd739206d2c7a",
        "EURJPY": "bb31d487bea0e0162c1670d54eca7daadbcd5085",
        "AUDJPY": "21d764082047294977e19e593826008698fe814e",
        "AUDNZD": "c6726cf25a38a1b1b555bcf1f8b167a8ac9ef439",
    }
    assert f"USDSGD='{pins['USDSGD']}'" in (WORK / "d10/t09_inputs.py").read_text()
    for p, ref in pins.items():
        repo = f"OANDA_{p}_{p}"
        for y in (2000, 2010, 2020):
            f = f"{repo}_D_{y}-01-01_to_{y+9}-12-31.parquet"
            add(f, f"https://raw.githubusercontent.com/bunqii/{repo}/{ref}/D/{f}")
    yahoo = "https://query1.finance.yahoo.com/v8/finance/chart/"
    add("t06_USDTWD.json", yahoo + "TWD=X?period1=1072915200&period2=1798070400&interval=1d")
    for p in OLD:
        if p in REUSE:
            continue  # full 23 Dec state already in t06_targets
        sym = (p[3:] if p.startswith("USD") else p) + "=X"
        add(p + ".json", yahoo + sym + "?period1=1795132800&period2=1798070400&interval=1h")
        add(p + "_last.json", yahoo + sym + "?period1=1798048800&period2=1798063200&interval=1m")
    for name, r in early.iterrows():
        if name.startswith("qhs_") or ("PS_M1" in name and int(name[-11:-7]) <= 2005):
            add(name, r.url, r.sha256)
    qhs = early.at["qhs_GBPUSD.qhs4", "url"]
    for p in OLD:
        if p != "EURUSD" and f"qhs_{p}.qhs4" not in job:
            add(f"qhs_{p}.qhs4", qhs.replace("GBPUSD", p))
    add("policy.zip", "https://data.bis.org/static/bulk/WS_CBPOL_csv_flat.zip")

    # Public overnight-rate snapshots and the research actually cited.
    add("sg_rates.csv",
        "https://raw.githubusercontent.com/numbers-sg/data/7117698531efce93fc45c365eba30b7fb05ca724/datasets/sora/sora.csv",
        "a63de433100dbc53c8a934f372da600152634c5fa7fe309248edd270d1dcdf63")
    add("tw_rates.json",
        "https://raw.githubusercontent.com/johncyl0723/taiwan-funding-stress-dashboard/c0808fdee5626efed908c4693c9576d273b0ec10/public/data/dashboard.json",
        "f45d69be20fefa80d9e47784118c6b9434fd366251bc56d80a92907ea199032e")
    add("bis_76.pdf",
        "https://www.bis.org/publications/working-paper-76-price-risk-year-end-evidence-interbank-lending.pdf")
    add("bis_708.pdf",
        "https://www.bis.org/publications/working-paper-708-global-banks-dollar-funding-and-regulation.pdf")
    add("bis_836.pdf",
        "https://www.bis.org/publications/working-paper-836-fx-spot-and-swap-market-liquidity-spillovers.pdf")
    add("rba_flash.html",
        "https://www.rba.gov.au/publications/smp/2019/feb/box-b-the-recent-japanese-yen-flash-event.html")
    add("bis_287.html",
        "https://www.bis.org/publications/working-paper-287-international-portfolio-rebalancing-and-exchange-rate-fluctuations-thailand")
    return job


def load(j):
    name, (url, pin) = j
    assert urlparse(url).hostname in {
        "raw.githubusercontent.com", "www.cftc.gov", "www.federalreserve.gov", "home.treasury.gov",
        "data-api.ecb.europa.eu", "data.bis.org", "query1.finance.yahoo.com", "www.bis.org",
        "www.nber.org", "www.bankofengland.co.uk", "stats.bis.org", "www.rba.gov.au",
    } and url.startswith("https://")
    path, meta = CACHE / name, CACHE / (name + ".meta")
    if not meta.exists():
        r = requests.get(url, timeout=150, allow_redirects=False, headers={"User-Agent": "D10b-public-research/1.0"})
        receipt = dict(file=name, url=url, status=r.status_code,
                       fetched_utc=datetime.now(timezone.utc).isoformat(timespec="seconds"),
                       sha256=sha256(r.content).hexdigest(), size=len(r.content))
        if r.status_code == 200:
            path.write_bytes(r.content)
        meta.write_text(json.dumps(receipt))
        print(name, r.status_code, len(r.content), flush=True)
        if "yahoo.com" in url:
            time.sleep(3)
        if "cftc.gov" in url:
            time.sleep(.6)
    row = json.loads(meta.read_text())
    assert row["url"] == url
    if row["status"] == 200:
        assert row["sha256"] == sha256(path.read_bytes()).hexdigest()
        assert not pin or pin == row["sha256"], name
    return row


def acquire():
    bootstrap()
    groups = defaultdict(list)
    for job in jobs().items():
        groups[urlparse(job[1][0]).hostname].append(job)

    def group(batch):
        out = []
        for j in batch:
            row = load(j)
            out.append(row)
            if row["status"] in (401, 403, 429):
                break
        return out

    with ThreadPoolExecutor(max_workers=6) as pool:
        rows = [r for batch in pool.map(group, groups.values()) for r in batch]
    receipts = pd.DataFrame(rows).sort_values("file")
    receipts.to_csv(WORK / "sources.csv", index=False)
    print(receipts.status.value_counts(), flush=True)
    print(receipts.loc[receipts.status.ne(200), ["file", "status"]])


if __name__ == "__main__":
    acquire()
