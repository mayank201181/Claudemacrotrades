"""Retrieve effective-date US funding observations and publication evidence."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime,UTC
from hashlib import sha256
from io import BytesIO
import json
import pandas as pd
import requests
from common import blob,D

D05='5c360926425611cf7117ed200e3d19459bcc9025'
DIR=D/'.cache/t08'
DIR.mkdir(parents=True,exist_ok=True)
O=D/'details'
STRESS='https://raw.githubusercontent.com/bhawanakatiyar/financial-stress-monitor/3a8088ac4ec5482e92042db06c4f8059485a9b37/'


def sources():
    base=pd.read_csv(BytesIO(blob(D05,'research/d05/code/funding_sources.csv')))
    for r in base.itertuples():
        if r.file in ['NY.json','NYmanifest.json','viso.csv','rp.csv','prates.zip','h41xml.zip','sofr26','srf21','pub4','pub5']:
            yield r.file,r.url,r.sha256 if r.url.startswith('https://raw.') else None
    yield 'stress.json',STRESS+'data.json',None
    yield 'readme.md',STRESS+'README.md',None
    yield 'mspd_nov.json','https://raw.githubusercontent.com/FinTekkers/ui-service/980cb88f038734c2ae0c79eed72129e31eaedd2a/src/tests/fixtures/us-509/mspd_table_1.json',None
    yield 'vintage.csv','https://raw.githubusercontent.com/closeofbusiness/market-plumbing/a92465e49a346ec8ef25e6f6a9748b6f304dd107/data/d123_refresh/vintage_diff_20260823_20261211.csv',None
    yield 'debt.html','https://raw.githubusercontent.com/tianle91/tianle91.github.io/bfd3599eef495eebfa276714d455d7be0689bdad/StaticSites/us-treasury-debt/output/us-treasury-debt.html',None
    yield 'monthly_basis.csv','https://raw.githubusercontent.com/closeofbusiness/market-plumbing/a92465e49a346ec8ef25e6f6a9748b6f304dd107/data/swap_tape/monthly_short_tenor.csv',None
    yield 'basis_readme','https://raw.githubusercontent.com/closeofbusiness/market-plumbing/a92465e49a346ec8ef25e6f6a9748b6f304dd107/data/swap_tape/README.md',None
    yield 'pull.txt','https://raw.githubusercontent.com/closeofbusiness/market-plumbing/a92465e49a346ec8ef25e6f6a9748b6f304dd107/bin/pull_series.py',None
    yield 'archive','https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rate-archives',None
    yield 'manifest.json','https://home.treasury.gov/api/rates/manifest.json',None
    yield 'bill-rates-2002-2023.csv','https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rate-archives/bill-rates-2002-2023.csv',None
    yield 'bill-rates-2024.csv','https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rate-archives/bill-rates-2024.csv',None
    yield 'bill-rates-2025.csv','https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rate-archives/bill-rates-2025.csv',None
    yield 'bill-rates-2026.csv','https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rate-archives/bill-rates-2026.csv',None


def take(job):
    f,url,digest=job
    p=DIR/f
    m=DIR/(f+'.meta')
    if m.exists():
        rec=json.loads(m.read_text())
        assert rec['url']==url
    else:
        try:
            r=requests.get(url,timeout=90,allow_redirects=False,headers={'User-Agent':'Mozilla/5.0'})
            status=r.status_code
            if status==200: p.write_bytes(r.content)
        except requests.RequestException as e:
            status=type(e).__name__
        rec=dict(file=f,url=url,status=status,retrieved=datetime.now(UTC).isoformat(timespec='seconds'),
                 sha256=sha256(p.read_bytes()).hexdigest() if p.exists() else '')
        m.write_text(json.dumps(rec))
    if rec['status']==200:
        assert rec['sha256']==sha256(p.read_bytes()).hexdigest()
        if digest: assert rec['sha256']==digest
    print(f,rec['status'],flush=True)
    return rec


if __name__=='__main__':
    with ThreadPoolExecutor(max_workers=4) as pool:
        rows=list(pool.map(take,sources()))
    pd.DataFrame(rows).to_csv(O/'t08_sources.csv',index=False)
