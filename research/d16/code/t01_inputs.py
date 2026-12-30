"""Assemble public receipts for China PMI, using C45's pinned calendar and tape sources."""
import csv
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
import subprocess
from urllib.parse import quote
from urllib.request import urlopen, Request

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT/'.cache/t01'
OUT = ROOT/'details'
C45 = 'c5eb9eb991690498ea564976d4d2f9cb5cb62b54'
CACHE.mkdir(exist_ok=True, parents=True)
OUT.mkdir(exist_ok=True, parents=True)


def c45(path):
    return subprocess.check_output(['git', 'show', C45+':research/c45/'+path], cwd=ROOT).decode()


def jobs():
    files = {'china.xlsx', 'cnkey8_0.txt', 'nbs1_3.txt', 'nbs1_5.txt', 'nbs1_8.txt',
             'nbs3_76.txt', 'nbs3_77.txt', 'nbs3_78.txt', 'nbs_table_cn.txt', 'ff.csv',
             'AUDUSD.zip', 'USDCNH.zip'}
    for path in ['inputs/asia_sources.csv','inputs/sources.csv','tables/market_sources.csv']:
        for row in csv.DictReader(c45(path).splitlines()):
            if row['file'] in files:
                yield row['file'], quote(row['url'],safe=':/%?=&'), row['sha256']
    for name, path in [
        ('HG.zip','XCUUSD_Copper/zip/22dbf5f6877ff3f63e1485db1671f49203f06539'),
        ('HSCEI.zip','CHINAHHKD_China-H-Shares/zip/ec0e4ea9ee62c3145e9e22fab0789c259d149f42')]:
        yield name, 'https://codeload.github.com/bunqii/OANDA_'+path, ''
    for name, path in [
        ('tv.json','worrawoot-git/economic-calendar/cd429668ca6fa36021f17b5076fe0a4f5bdc8a1d/data.json'),
        ('fflive.json','QuarkFX/forex-economic-calendar/be1ec905b0a5b4fdf36adae7065e3dd8b9f0ee96/output/forexfactory_21days.json'),
        ('mfb.json','QuarkFX/forex-economic-calendar/be1ec905b0a5b4fdf36adae7065e3dd8b9f0ee96/output/myfxbook_21days.json'),
        ('fxs.json','catchymangos/-trmnl-fxstreet-calendar/364259083a66c6eca8c13335482a56f4c0cbcbcb/docs/calendar.json')]:
        yield name,'https://raw.githubusercontent.com/'+path,''
    for asset,symbol in [('USDCNH','CNH=X'),('AUDUSD','AUDUSD=X'),('HG','HG=F'),('HSCEI','^HSCE')]:
        spans = [('5m',1793577600),('1h',1735689600)]
        if asset in ('HG','HSCEI'):
            spans += [('1d',1230768000)]
        for interval,start in spans:
            url = ('https://query1.finance.yahoo.com/v8/finance/chart/'+quote(symbol)
                   +f'?interval={interval}&period1={start}&period2=1798588800')
            yield asset + interval + '.json', url, ''


def fetch(job):
    name,url,pin = job
    path = CACHE/name
    try:
        if path.exists():
            data=path.read_bytes()
        else:
            with urlopen(Request(url, headers={'User-Agent':'Mozilla/5.0'}),timeout=120) as r:
                data=r.read()
        h=sha256(data).hexdigest()
        assert data and (not pin or h==pin), (name, h, pin)
        if not path.exists():
            path.write_bytes(data)
        date=datetime.fromtimestamp(path.stat().st_mtime,timezone.utc).isoformat(timespec='seconds')
        print(name,len(data), flush=True)
        return [name,date,h,url,'']
    except Exception as err:
        print(name,err,flush=True)
        return [name,'','',url,str(err)]


if __name__ == '__main__':
    with ThreadPoolExecutor(4) as pool, (OUT/'t01_sources.csv').open('w') as f:
        rows=csv.writer(f,lineterminator='\n')
        rows.writerow(['file','retrieved_utc','sha256','url','error'])
        rows.writerows(pool.map(fetch,jobs()))
