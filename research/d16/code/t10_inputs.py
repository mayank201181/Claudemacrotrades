"""Dated support notices and index histories. Cache raw public inputs outside the tracked files."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
import subprocess
from urllib.request import Request,urlopen
from urllib.parse import quote
import csv,json

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'details'
C=ROOT/'.cache/t10'
C.mkdir(exist_ok=True,parents=True)
D13='7ca615b072d241188df8533797212739fd9c3918'
RAW='https://raw.githubusercontent.com/'
CL='https://codeload.github.com/'
NEWS='df9fe24cee8dd8984e76d12d3be26bba6c010381'
CLS='b31acf1ddce9e4f49753b21d4a53d21d71187160'

def docket():
    return list(csv.DictReader(subprocess.check_output(['git','show',D13+':research/d13/data/t03_sources.csv'],cwd=ROOT).decode().splitlines()))


def get(pair):
    name,url=pair
    file=C/name
    try:
        if not file.is_file():
            with urlopen(Request(url,headers={'User-Agent':'Mozilla/5.0'}),timeout=160) as r:
                data=r.read()
            file.write_bytes(data)
        else:
            data=file.read_bytes()
        digest=sha256(data).hexdigest()
        print(name,len(data),flush=True)
        return [name,datetime.fromtimestamp(file.stat().st_mtime,timezone.utc).isoformat(timespec='seconds'),digest,url,'']
    except Exception as e:
        print(name,e,flush=True)
        return [name,'','',url,str(e)]


def sources():
    yield 'news.zip',CL+'qweeqw231/macro-news/zip/'+NEWS
    yield 'cctv.zip',CL+'china-data/xwlb/zip/d57595ffd2d0ebe12912d8e157baff61424cf9d8'
    yield 'etf.html',RAW+'zoeyzhu97/etf-monitor/aa9d5a35e5c60b8cf4adc4ca5078e4db4077f210/report.html'
    yield 'cgb.json',RAW+'jy-zhang-sig/bond-yield-curve/d58381fba0e34f4bca6ecda7bdabf2eec9892f7f/data_gov_ytm.json'
    yield 'mo.csv',RAW+'TerryJDeveau/ratesplot/8fc790f3657b0f0a7e4632f45708e0529d2f19a8/ratesplot/data/mofcn/YIELD.10Y.csv'
    for k,n in [('000016','上证50'),('000300','沪深300'),('000852','中证1000')]:
        yield k+'cn.csv',RAW+'cnrevol/capital_data/dbd841cbf8d6ba73ff5e9c22c09d3cd524f240bc/data/indices/'+k+'_SH_'+quote(n)+'.csv'
        if k!='000300':
            yield k+'mp.csv',RAW+'Miaomao27/permanent-portfolio-backtest/37f50ab75a24293d9fdd363169ac3356015600cd/data/raw/'+k+'_SH.csv'
    yield '000852other.csv',RAW+'JIANG-Web3Builder/continuity_trend_score/5aae6dd2d170e15c4063320ad7e08c32778a973f/data/index/000852.SH.csv'
    yield 'new.csv',RAW+'C00l70/etf-Hamburger/9c8cb8163890a4709cd2de109d61002cdafe56bd/hs300_index_120d.csv'
    yield 'sse50.json',RAW+'Ymy1ovo/ashare-fund-agent-new/86fbb9053dcb88310a940670a5a80c6f0c9af9cd/reports/evidence/phase3B6_2_3_1_0/hist_000016_20040101_20261127.json'
    yield 'old.json',RAW+'Ymy1ovo/ashare-fund-agent-new/86fbb9053dcb88310a940670a5a80c6f0c9af9cd/reports/evidence/phase3B6_2_3_1_0/hist_000300_20040101_20261127.json'
    for sym in ('000300.SS','000016.SS','000852.SS','510050.SS','512100.SS','510060.SS','510270.SS','512950.SS','563180.SS'):
        yield sym+'.json','https://query1.finance.yahoo.com/v8/finance/chart/'+sym+'?interval=1d&period1=1388534400&period2=1798588800'
    for sym in ['510270.SS','510060.SS']:
        yield sym+'1h.json','https://query1.finance.yahoo.com/v8/finance/chart/'+sym+'?interval=1h&period1=1796083200&period2=1798588800'
    for day in ['20150704','20150705','20150706','20150707','20150708','20150709',
                '20150710','20150711','20150713','20150714','20150718','20150720',
                '20150721','20150727','20150728','20150729','20150730','20150814',
                '20150815','20150816','20150818','20150825','20150826','20150827',
                '20150828','20150829','20150831','20150901','20150902','20150903',
                '20160104','20160105','20160106','20160107','20160108']:

        yield day+'.txt',RAW+'mike0sv/Reuters-full-data-set/f364f74ff3ac1652f16ac9127405684d000230b7/data/'+day+'.pkl'
    for day in ['20231011','20231012','20231023','20231024','20231201','20231202','20240124','20240125','20240129','20240130','20240207','20240925','20241218','20250411','20250412','20240206','20240412','20241217','20250407','20250408','20250409','20250410']:
        yield 'cls'+day+'.csv',RAW+'Jessica-Zhangyj/dlquant/'+CLS+'/data/news/'+day+'.csv'
    yield 'dec29.md',RAW+'DuckBurnIncense/xin-wen-lian-bo/46173e680a804d2893956bce178b99ee8ba05998/news/20261229.md'


if __name__=='__main__':
    with ThreadPoolExecutor(6) as pool, (OUT/'t10_sources.csv').open('w') as f:
        rows=csv.writer(f,lineterminator='\n')
        rows.writerow(['file','retrieved_utc','sha256','url','error'])
        rows.writerows(pool.map(get,sources()))
