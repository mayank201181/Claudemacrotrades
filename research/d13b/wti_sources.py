"""Fetch public source files for the fixed-delivery WTI opening-minute check."""
from concurrent.futures import ThreadPoolExecutor
import datetime as dt
import hashlib
import json
from pathlib import Path
from urllib.request import Request, urlopen
from time import sleep

HERE = Path(__file__).resolve().parent
BASE = HERE / '.cache' / 'wti'
BASE.mkdir(exist_ok=True, parents=True)
ROOT = 'https://raw.githubusercontent.com/'
MINUTES = ROOT + 'sabsab0808-IA/trade-data/3036e55944fe11f4c89dea52e4f6095ac1b663be/'
IDS = (ROOT + 'gwino/futures-project-group3/332f0fe4f9efe3c07d0e8d1a0757b0f1efcfc91d/'
       'data/processed/cl_daily_contract_quality.csv')
SOURCES = {
    'contracts.csv': IDS,
    **{f'CL_{year}.csv.zst': MINUTES + f'data/CL/CL_{year}.csv.zst' for year in range(2010, 2027)},
    **{f'RCLC{i}.xls': f'https://www.eia.gov/dnav/pet/hist_xls/RCLC{i}d.xls' for i in (1, 2)},
    'CL.json': ('https://query1.finance.yahoo.com/v8/finance/chart/CL=F'
                '?period1=473385600&period2=1798243200&interval=1d'),
}


def fetch(name):
    path = BASE / name
    rec = BASE / (name + '.meta')
    url = SOURCES[name]
    if path.exists() and rec.exists():
        meta = json.loads(rec.read_text())
        assert meta['source'] == url and hashlib.sha256(path.read_bytes()).hexdigest() == meta['sha256']
        return meta
    for i in range(3):
        try:
            with urlopen(Request(url, headers={'User-Agent': 'Mozilla/5.0 D13b'}), timeout=65) as response:
                data = response.read()
            if name.endswith('.zst'):
                assert data[:4] == b'\x28\xb5\x2f\xfd', data[:8]
            info = dict(file=name, source=url, retrieved_utc=dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'),
                        sha256=hashlib.sha256(data).hexdigest(), size=len(data))
            path.write_bytes(data)
            rec.write_text(json.dumps(info))
            print(name, len(data), flush=True)
            return info
        except Exception:
            if i == 2:
                raise
            sleep(1 + 2*i)


def acquire():
    with ThreadPoolExecutor(4) as pool:
        return list(pool.map(fetch, SOURCES))


if __name__ == '__main__':
    acquire()
