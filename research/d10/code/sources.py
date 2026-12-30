"""Public receipts and pinned C12 code. Adapted from D09 a8454d2."""
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import time
from urllib.parse import urlparse

import pandas as pd
import requests

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / ".work"
CACHE = WORK / "cache"
OUTPUT = WORK / "prices"
CODE = ROOT / "code"
CHARTS = ROOT / "charts"
END = pd.Timestamp("2026-12-23")
BASE = "17c8a4c45fd050ab562feaef7cf12f9f44ae9c04"
TASK = "astra_tasks/D10_daily_2026-12-24.md"
CHECKSUM = "e334088f1cda35ceb77adeec80f5b43d3412ccf1238e6eec81e02300035551f5"
PINS = {
    "c12": "ba4d863e9534369c48c5da76053eee7df9c95d18",
    "d09": "a8454d2e395419aab575b3b3d87ff5c3705220f3",
    "inputs": "129a27a53f0e26708a1ac8dec02e5ee4936073f6",
}
REFS = WORK / "refs" / "research"
C12 = REFS / "c12" / "code"
NY = "America/New_York"
EARLY = ("USDJPY", "EURUSD", "AUDUSD", "NZDUSD", "USDCAD", "GBPUSD")
SPOT = {
    "USDBRL": "BRL=X", "USDZAR": "ZAR=X", "NZDUSD": "NZDUSD=X", "USDCAD": "CAD=X",
    "USDCHF": "CHF=X", "USDTHB": "THB=X", "USDNOK": "NOK=X", "USDSEK": "SEK=X",
    "GBPUSD": "GBPUSD=X", "USDJPY": "JPY=X", "EURUSD": "EURUSD=X", "AUDUSD": "AUDUSD=X",
    "USDMXN": "MXN=X", "USDKRW": "KRW=X", "USDIDR": "IDR=X",
    "USDTWD": "TWD=X", "USDINR": "INR=X",
}
DAILY = {"Gold": "GC=F", "DXY": "DX-Y.NYB", "Brent": "BZ=F", "KOSPI": "^KS11", "SOX": "^SOX",
         "TAIEX": "^TWII", "SPX": "^GSPC", "CAC": "^FCHI", "DAX": "^GDAXI",
         "KLCI": "^KLSE", "Nikkei": "^N225", "HSCEI": "^HSCE", "STI": "^STI", "JCI": "^JKSE",
         "NDX": "^NDX"}
HOSTS = {"cdn.cboe.com", "fred.stlouisfed.org", "api.github.com", "data.bis.org", "www.bis.org",
         "www.twse.com.tw", "raw.githubusercontent.com", "www.federalreserve.gov", "home.treasury.gov",
         "query1.finance.yahoo.com", "www.cftc.gov", "www.mof.go.jp", "data-api.ecb.europa.eu",
         "stats.bis.org", "www.eia.gov", "www.bankofengland.co.uk", "www.rba.gov.au"}


def read_git(rev, path):
    return subprocess.check_output(["git", "cat-file", "blob", f"{rev}:{path}"])


def verify():
    assert sha256(read_git(BASE, TASK)).hexdigest() == CHECKSUM
    assert sha256((ROOT.parents[1] / TASK).read_bytes()).hexdigest() == CHECKSUM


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
                         headers={"User-Agent": "D10-public-research/1.0"})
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


def jobs():
    """Use only the relevant D09 input receipts. Extend dated market queries through the cut."""
    from io import BytesIO
    df = pd.read_csv(BytesIO(read_git(PINS['d09'], 'research/d09/code/market_sources.csv')))
    prior = df.set_index('file')
    work = []
    for name, r in prior.iterrows():
        if name.startswith("USDJPY_PS_M1_") or name in ["h15.zip",'h10.zip','tips2026.csv','tsy2026.csv','taiex_long.csv',
                    'kospi_long.csv','tw202612.json','BRENT_W.csv','Brent05.csv','Brent16.csv',
                    'financial_lf121626.htm', 'back.zip','mmback.zip'] or (
            name.startswith(('tff','mm20','OANDA_USDJPY_', 'OANDA_USDMXN_'))
            and name.endswith(('.zip','.parquet'))):
            work.append((name, r.url, r.sha256 if 'raw.githubusercontent.com' in r.url else None))
    work.append(('financial_lf122126.htm', prior.at['financial_lf121626.htm','url'].replace('121626','122126'),None))
    for name in ['SPX','DXY','Nikkei','SOX','KOSPI','Brent','USDJPY','USDMXN','USDKRW','USDTWD',
                 'EURUSD','USDCHF','AUDUSD']:
        key = name + '.json'
        work.append((key, prior.at[key,'url'].replace('1797984000','1798070400'),None))
    for name in ['DXY','SPX','Nikkei','SOX','KOSPI','Brent']:
        sym = DAILY[name]
        work.append((name+'_tail.json', f'https://query1.finance.yahoo.com/v8/finance/chart/{sym}?period1=1797379200&period2=1798070400&interval=1h',None))
    for sym in ['USDTHB','USDINR','USDIDR','USDMYR','USDSGD','EURCHF','USDCNH']:
        ticker = SPOT.get(sym,sym+'=X')
        work.append((sym+'.json',f'https://query1.finance.yahoo.com/v8/finance/chart/{ticker}?period1=1795132800&period2=1798070400&interval=1h',None))
    for name in ['USDJPY','USDMXN','USDKRW','USDTWD','USDSGD','USDINR','USDIDR','USDMYR',
                 'USDTHB','EURCHF','USDCNH','EURUSD','USDCHF','AUDUSD','DXY']:
        symbol = (SPOT | DAILY).get(name, name+'=X')
        work.append((name+'_last.json', f'https://query1.finance.yahoo.com/v8/finance/chart/{symbol}?period1=1798048800&period2=1798063200&interval=1m',None))
    work.append(('BZG27.json','https://query1.finance.yahoo.com/v8/finance/chart/BZG27.NYM?period1=1798066800&period2=1798153200&interval=1d',None))
    work.append(('BZG27_check.json','https://query1.finance.yahoo.com/v8/finance/chart/BZG27.NYM?period1=1797379200&period2=1798070400&interval=1h',None))
    gc='https://query1.finance.yahoo.com/v8/finance/chart/GC%3DF?'
    for key,params in [('Gold','period1=883612800&period2=1798070400&interval=1d'),
                        ('Gold_cut_1d','period1=1798066800&period2=1798153200&interval=1d'),
                        ('Gold_ny','period1=1797379200&period2=1798070400&interval=1h')]:
        work.append((key+'.json',gc+params,None))
    return work


def group(items):
    for job in items:
        cached = (CACHE / job[0]).exists()
        try:
            fetch(job)
            print(job[0], 'ok',flush=True)
        except (ValueError, requests.RequestException) as exc:
            print(str(exc), flush=True)
            if '429' in str(exc) or '403' in str(exc):
                return
        if not cached:
            if 'yahoo.com' in job[1]:
                time.sleep(3)
            elif 'www.cftc.gov' in job[1]:
                time.sleep(.6)


def acquire():
    snapshots()
    groups = defaultdict(list)
    for j in jobs():
        groups[urlparse(j[1]).hostname].append(j)
    with ThreadPoolExecutor(max_workers=6) as pool:
        list(pool.map(group, groups.values()))


if __name__ == '__main__':
    acquire()
