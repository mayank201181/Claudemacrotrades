"""D06 source manifest. Use public objects at fixed commits and reacquire market data."""
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import time
from urllib.parse import quote, urlparse

import pandas as pd
import requests

WORK = Path(os.getenv("D06_WORK", "work")).resolve()
CACHE = WORK / "cache"
OUTPUT = WORK / "prices"
CODE = Path("code")
CHARTS = Path("charts")
END = pd.Timestamp("2026-12-18")
BASE = "fe0032e1ed6f573e8ffa7bd4280e5d259e420eab"
TASK = "astra_tasks/D06_daily_2026-12-20.md"
CHECKSUM = "ad0e3f7ef378580f865766a409e0b02f8d26b0e4415ce48c23fae01a8d0c7138"
PINS = {
    "c12": "ba4d863e9534369c48c5da76053eee7df9c95d18",
    "c03": "9d8052a742960f610468e3fbab950ae261984177",
    "d05": "5c360926425611cf7117ed200e3d19459bcc9025",
    "c14": BASE,
}
REFS = WORK / "refs" / "research"
C12 = REFS / "c12" / "code"
D05 = REFS / "d05" / "code"
NY = "America/New_York"
FOUR = ("USDJPY", "EURUSD", "AUDUSD", "USDCAD")
SPOT = {
    "GBPUSD": "GBPUSD=X", "USDSEK": "SEK=X", "USDDKK": "DKK=X", "USDNOK": "NOK=X",
    "USDJPY": "JPY=X", "EURUSD": "EURUSD=X", "AUDUSD": "AUDUSD=X", "USDCAD": "CAD=X",
    "USDSGD": "SGD=X", "USDCNH": "CNH=X", "USDMXN": "MXN=X", "USDKRW": "KRW=X",
    "USDIDR": "IDR=X", "USDTWD": "TWD=X", "USDINR": "INR=X", "USDBRL": "BRL=X",
}
DAILY = {"SPX": "^GSPC", "VIX": "^VIX", "DXY": "DX-Y.NYB", "Brent": "BZ=F",
         "KOSPI": "^KS11", "NIFTY": "^NSEI", "Nikkei": "^N225", "MEXBOL": "^MXX"}
HOSTS = {"raw.githubusercontent.com", "www.federalreserve.gov", "home.treasury.gov",
         "query1.finance.yahoo.com", "www.cftc.gov", "www.mof.go.jp", "data-api.ecb.europa.eu",
         "stats.bis.org", "www.eia.gov"}


def read_git(rev, path):
    return subprocess.check_output(["git", "cat-file", "blob", f"{rev}:{path}"])


def verify():
    assert sha256(read_git(BASE, TASK)).hexdigest() == CHECKSUM
    assert sha256(Path("../../", TASK).read_bytes()).hexdigest() == CHECKSUM


def snapshots():
    verify()
    selected = {
        "c12": ("fx.py", "tff.py", "rates.py", "early_fx.py", "fx_sources.csv", "early_sources.csv",
                "tff_inputs.csv", "tff_calendar.csv", "rates_pins.csv", "fx_series.csv"),
        "d05": ("inputs.py", "prices.py", "market_sources.csv", "market_coverage.csv"),
        "c14": ("meetings_pins.csv",),
    }
    for name, files in selected.items():
        for f in files:
            path = Path("research", name) / ("" if name == "c14" else "code") / f
            target = WORK / "refs" / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(read_git(PINS[name], path.as_posix()))
    for path in (CACHE, OUTPUT, CHARTS, WORK / "run"):
        path.mkdir(exist_ok=True, parents=True)


def jobs():
    for r in pd.read_csv(C12 / "rates_pins.csv").itertuples():
        if r.file in ("h15.zip", "tsy2026.csv", "jgb.csv", "jgbcur.csv"):
            yield r.file, r.url, None
    for r in pd.read_csv(D05 / "market_sources.csv").itertuples():
        if r.file in ("BRENT_W.csv", "Brent05.csv", "Brent16.csv"):
            yield r.file, r.url, r.sha256
        if r.file == "financial_lf121626.htm":
            yield r.file, r.url, None
    for r in pd.read_csv(C12 / "tff_inputs.csv").itertuples():
        if r.file.endswith(".zip"):
            yield r.file, r.url, None
    for r in pd.read_csv(C12 / "fx_sources.csv").itertuples():
        if r.input.startswith(tuple("OANDA_" + a for a in FOUR + ("GBPUSD",))):
            yield r.input, r.url, r.sha256
    for r in pd.read_csv(REFS / "c14" / "meetings_pins.csv").itertuples():
        if r.name.startswith(("OANDA_USDCNH", "OANDA_USDSGD")):
            yield r.name, r.url, r.sha256
    other_pairs = {
        "USDMXN": "bd8f7e3ddfd35a6db5bb918e64cf37663c28d53c",
        "USDNOK": "d591423b86c959f609ece5ae9dc9c6f69d2f4f49",
        "USDSEK": "b2b598403db291e62e87396217b53871e6cb4a50",
        "USDDKK": "cb144cc05649164604f6549ac01e60c3a227eaba",
    }
    for sym, commit in other_pairs.items():
        prefix = f"OANDA_{sym}_{sym}"
        for yr in (2000, 2010, 2020):
            file = f"{prefix}_D_{yr}-01-01_to_{yr+9}-12-31.parquet"
            yield file, f"https://raw.githubusercontent.com/bunqii/{prefix}/{commit}/D/{file}", None
    for r in pd.read_csv(C12 / "early_sources.csv").itertuples():
        if r.input == "h10.zip":
            yield r.input, r.url, None
        if (r.role == "panel" or r.input.endswith(("_2003.csv.gz", "_2004.csv.gz"))) and r.input.startswith(
                ("USDJPY_PS_", "EURUSD_PS_", "qhs_AUDUSD", "qhs_USDCAD", "qhs_xquotes")):
            yield r.input, r.url, r.sha256
    yield ("nifty.csv", "https://raw.githubusercontent.com/PriyamSrivastava1507/Nifty50-Trend-Predictor/"
           "f892070c5b5b614f4184557e6b243508216ae022/Nifty-50-Trend-Predictor/content/nifty.csv", None)
    yield ("kospi_long.csv", "https://raw.githubusercontent.com/jejukairos/ai-credit-risk-dashboard/"
           "ac2f4c60f61f40f410d75dc7066c9c74aaad37a0/data/kospi_long.csv",
           "f8f298f36707116bc3a1c919a1dd98d2ac023a9fd16e3efe26a4e69dfd109d0a")
    for currency, name in [("IDR", "USDIDR"), ("USD", "ECB_USD.csv")]:
        yield (name, f"https://data-api.ecb.europa.eu/service/data/EXR/D.{currency}.EUR.SP00.A"
               "?startPeriod=1999-01-01&endPeriod=2026-12-18&format=csvdata", None)
    for name, sym in {**DAILY, **SPOT}.items():
        start, interval = ("2026-11-20", "1h") if name in SPOT else ("1998-01-01", "1d")
        p1 = int(pd.Timestamp(start, tz="UTC").timestamp())
        p2 = int(pd.Timestamp("2026-12-19", tz="UTC").timestamp())
        yield (name + ".json", f"https://query1.finance.yahoo.com/v8/finance/chart/{quote(sym)}"
               f"?period1={p1}&period2={p2}&interval={interval}", None)


def fetch(job):
    name, url, pin = job
    assert urlparse(url).hostname in HOSTS and url.startswith("https://")
    assert Path(name).name == name
    dest, meta = CACHE / name, CACHE / (name + ".meta")
    if not dest.exists():
        r = requests.get(url, timeout=300, allow_redirects=False,
                         headers={"User-Agent": "D06-public-research/1.0"})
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
            break
        if not cached:
            print(job[0], flush=True)
            if job[0].endswith(".json"):
                time.sleep(2)
    return rows


def acquire():
    snapshots()
    groups = defaultdict(list)
    queue = list(jobs())
    saved = pd.read_csv(CODE / "market_sources.csv").set_index("file", verify_integrity=True)
    assert set(saved.index) == {name for name, _, _ in queue}
    for name, url, digest in queue:
        assert saved.at[name, "url"] == url, name
        host = urlparse(url).hostname
        if host == "raw.githubusercontent.com":
            digest = saved.at[name, "sha256"]
        groups[host].append((name, url, digest))
    with ThreadPoolExecutor(max_workers=8) as pool:
        rows = [r for batch in pool.map(group, groups.values()) for r in batch]
    missing = {j[0] for j in queue} - {r["file"] for r in rows}
    assert not missing, sorted(missing)
    assert len({row["file"] for row in rows}) == len(queue)
    receipts = pd.DataFrame(rows).sort_values("file")
    receipts.to_csv(WORK / "market_sources.csv", index=False)
    for r in receipts.itertuples():
        if r.sha256 != saved.at[r.file, "sha256"]:
            print(f"{r.file} payload changed. Check selected dates and normalized hashes in markets.py.")


if __name__ == "__main__":
    acquire()
