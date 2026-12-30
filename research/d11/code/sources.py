"""Public receipts and pinned C12 code. Adapted from D10 b02281d."""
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
END = pd.Timestamp("2026-12-24")
BASE = "79c7b7af88e9dbaf4844c9659fd240eed90f58de"
TASK = "astra_tasks/D11_daily_2026-12-25.md"
CHECKSUM = "6f19f67d41c591b2b932f2bc0d9b2d4057bbb98d01acbd09c0d455f35e7abc43"
PINS = {
    "c12": "ba4d863e9534369c48c5da76053eee7df9c95d18",
    "d10": "b02281d02cef6b4d55212afa5a958dc34f024bd7",
    "d10b": "81507be946392a27b3a2b0eb5dfbc2ec8766ed33",
    "d08": "590753c4ef3c796014085b8ae2d3c936c4069d47",
    "d09": "a8454d2e395419aab575b3b3d87ff5c3705220f3",
    "inputs": "129a27a53f0e26708a1ac8dec02e5ee4936073f6",
}
REFS = WORK / "refs" / "research"
C12 = REFS / "c12" / "code"
NY = "America/New_York"
FULL = ('USDCNH', 'EURUSD', 'EURCHF', 'AUDUSD', 'USDJPY', 'USDTHB')
SPOT = {'USDCNH':'USDCNH=X', 'AUDUSD':'AUDUSD=X', 'EURUSD':'EURUSD=X', 'EURCHF':'EURCHF=X',
        'USDJPY':'JPY=X', 'USDTHB':'THB=X', 'USDKRW':'KRW=X', 'USDTWD':'TWD=X', 'USDINR':'INR=X',
        'USDIDR':'IDR=X', 'USDMYR':'USDMYR=X', 'USDSGD':'USDSGD=X'}
FUT = {'HG':'HG=F', 'ZN':'ZN=F', 'HO':'HO=F', 'WTI':'CL=F', 'Brent':'BZ=F'}
DAILY = {'HSCEI':'^HSCE','CSI300':'000300.SS','SOX':'^SOX','KOSPI':'^KS11',
         'SPX':'^GSPC','DXY':'DX-Y.NYB','VIX':'^VIX', **FUT}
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
        for delay in (0, 2, 5):
            if delay:
                time.sleep(delay)
            r = requests.get(url, timeout=300, allow_redirects=False,
                             headers={"User-Agent": "D11-public-research/1.0"})
            if r.status_code != 503 or r.headers.get('Retry-After') not in ('0',None):
                break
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
    """Receipt URLs pinned in D10, with fresh tail observations through Christmas Eve."""
    from io import BytesIO
    from urllib.parse import quote
    want = []
    for ledger in ('t06_sources', 'market_sources'):
        frame = pd.read_csv(BytesIO(read_git(PINS['d10'], 'research/d10/code/'+ledger+'.csv')))
        for r in frame.itertuples():
            key = r.file
            if ledger == 't06_sources':
                if not key.startswith(tuple('OANDA_'+cc+'_' for cc in FULL)) or not key.endswith('.parquet'):
                    continue
            elif not (key.startswith(('tff20','mm20','financial_lf','USDJPY_PS_M1_')) or key in
                    {'h15.zip','h10.zip','tsy2026.csv','taiex_long.csv','kospi_long.csv','tw202612.json',
                     'BRENT_W.csv','Brent05.csv','back.zip','mmback.zip'}):
                continue
            want.append((key, r.url, r.sha256 if 'raw.githubusercontent.com' in r.url else None))
    def yf(tag, symbol, start, interval, end='2026-12-25'):
        epoch = lambda day: int(pd.Timestamp(day, tz="UTC").timestamp())
        link = 'https://query1.finance.yahoo.com/v8/finance/chart/'+quote(symbol,safe='')
        want.append((tag+'.json', f'{link}?period1={epoch(start)}&period2={epoch(end)}&interval={interval}', None))
    for name,symbol in DAILY.items():
        yf(name, symbol, '1984-01-01' if name not in FUT else '1998-01-01', '1d')
    for name in (*FULL, 'USDTWD'):
        yf(name,SPOT[name],'2026-11-20','1h')
    for name in ['DXY', *FUT]:
        yf(name+'_tail', DAILY[name], '2026-12-16', '1h')
    want.append(('CSI300.parquet','https://raw.githubusercontent.com/ProMatheus-ltsc/stock-data/ea4dae167d712392cc8475326ca5696101982e39/parquet_store/cn/000300.SH.parquet',
                 '4e5875b808f28fdf09648b22f88848d7bdd1737fa1a0ef5095548942d3fe728b'))
    want.append(('cross.csv','https://data-api.ecb.europa.eu/service/data/EXR/D.USD+IDR+MYR+KRW+INR+THB+SGD.EUR.SP00.A?startPeriod=2013-01-01&endPeriod=2026-12-24&format=csvdata',None))
    for name in ('BZG27.NYM','BZH27.NYM','HOF27.NYM','CLG27.NYM'):
        yf(name,name,'2026-08-31','1d')
    want += [
        ('fix_long.xlsx',
         'https://raw.githubusercontent.com/cassini-yu/exchange-rate-forecast/c892df5125e22bc765950509043c867d258527c6/data/rmb_exchange_rate.xlsx',
         'fe54b082d65ae5acc5e244f4ffb1402f4593102d1fdacbd7e7a9d3fbc50d4872'),
        ('check_pboc_fixing.csv',
         'https://raw.githubusercontent.com/ttppdavy/-pboc-fixing-tracker/9eb5a609151951ace6429311d705ceb96c5a094a/data/pboc_fixing.csv',
         '343d1cdfa1a143a9bfd601a91f9e60af0ea877418d287fa297c5478f8efb888f'),
        ('mof_intervention.csv','https://www.mof.go.jp/english/policy/international_policy/reference/feio/foreign_exchange_intervention_operations.csv',None),
        ('TY.csv',
         'https://raw.githubusercontent.com/chenxu0602/TSMomentum/91145a77be50f85209f0c07e7493746cc921c4dd/SRF_Continuous/TY.csv',
         '2c9d18a8a41279f70ffec31c85439e5cbcf48d191313f00406970c2f3405264c'),
        ('jpy_investing.csv',
         'https://raw.githubusercontent.com/eshta45/Machine-Learning-para-predicci-n-de-Jpy-Usd/2387e52bbe83d5920ff25e62657012d612f4486e/proyecto%20DSyML/USD_JPY%20Historical%20Data%20Diaria.csv',
         '4b73dd3f41bb7872209b08dba1b1a6c6aeacdaca4c5ee103cd80ca7826410fca'),
        ('dxy_ref0.csv',
         'https://raw.githubusercontent.com/DanielValentino40/Visual-Gold-Explorer-Why-Gold-Moves-in-Crisis-with-Honest-Baseline-/597b430f799b3557254b93735c34f189ab5dbf7a/Dataset/US%20Dollar%20Index%20Historical%20Data.csv',
         'b33129f3e610eb23723b64d52d54c9e61028e0868aabe9386ae2eec06069002d'),
        ('dxy_ref4.csv',
         'https://raw.githubusercontent.com/matinzreii/Financial-Asset-Analysis-2015-2026/e923143dacf5f3b338c922ccc4f81338aa6cb095/files/US%20Dollar%20Index%20Historical%20Data.csv',
         'a5691d3834e81d15068cb123f4701fe83469d7c7e53e0c499dc1c84c803979d9'),
        ('jpy_old.csv',
         'https://raw.githubusercontent.com/VinhDac/RHUL_Final_Data-Snooping-in-Deep-Learning/4be06b6ea996a81a4271277dce2a91e18cda87d1/data/panel/USDJPY.csv',
         'e0d42566c3decce5e737d0633898aeb003de7b9ecdd29320da954fea705bfdbf'),
    ]
    return want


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
