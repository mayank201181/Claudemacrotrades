"""Cache exact D14 source URLs plus public FRED and last observable futures marks."""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime,timezone
from hashlib import sha256
import csv
import urllib.request

D=Path('.cache/d14/tables')
C=Path('.cache/sale')
C.mkdir(exist_ok=True,parents=True)
S=[r for r in csv.DictReader((D/'source_receipts.csv').open())
   if r['key'].startswith(('TU-5minHLV.csv','par-yield-curve-rates-', 'y_ZT=F_1d'))]
keys={r['key']:r['url'] for r in S}
keys.update({"US2.zip":"https://codeload.github.com/bunqii/OANDA_USB02YUSD_US-2Y-T-Note/zip/ec0678041a952c52624679fa6fd6e38e85d91954",
             "roll.csv":"https://raw.githubusercontent.com/robcarver17/pysystemtrade/bbf5cf823e16be1cca27493a94099eb8cf33f6e7/data/futures/multiple_prices_csv/US2.csv",
             "h15.zip":"https://www.federalreserve.gov/datadownload/Output.aspx?rel=H15&filetype=zip",
             "zth27_1h":"https://query1.finance.yahoo.com/v8/finance/chart/ZT=F?period1=1735430400&period2=1798243200&interval=1h",
             "zt_1h":"https://query1.finance.yahoo.com/v8/finance/chart/ZT=F?range=730d&interval=1h"})
keys.update({k:'https://fred.stlouisfed.org/graph/fredgraph.csv?id='+k for k in ['DGS2','DGS3','DGS5','DGS10','DFEDTAR','DFEDTARU']})
keys.update({k:f'https://query1.finance.yahoo.com/v8/finance/chart/{k}?range=5d&interval=5m' for k in ['ZT=F','ZTH27.CBT']})
def fetch(item):
    key,url=item
    f=(Path(".cache/min") if key in ["TU-5minHLV.csv","US2.zip"] else C)/key
    f.parent.mkdir(exist_ok=True)
    try:
        if not f.exists():
            r=urllib.request.urlopen(urllib.request.Request(url,headers={"User-Agent":"Mozilla/5.0"}),timeout=85)
            f.write_bytes(r.read())
        checksum=sha256(f.read_bytes()).hexdigest()
        if key=='US2.zip':
            assert checksum=='8f7a08ab0f276ac81ebb08149463aed6d0529212562d1237ce4879026ccdfddc'
        if key=='TU-5minHLV.csv':
            assert checksum==next(r['sha256'] for r in S if r['key']==key)
        return [key,url,datetime.fromtimestamp(f.stat().st_mtime,timezone.utc).isoformat(),checksum,'ok']
    except Exception as ex:
        return [key,url,'','',str(ex)]
if __name__=='__main__':
    with ThreadPoolExecutor(4) as pool:
        with open('tables/1_receipts.csv','w') as f:
            w=csv.writer(f,lineterminator='\n')
            w.writerow(['key','url','download_utc','sha256','status'])
            for row in pool.map(fetch,keys.items()):
                w.writerow(row)
                print(row[0],row[-1],flush=True)
