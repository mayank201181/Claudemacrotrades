"""Document failed provenance check and build a single European reference clock.

The raw RBA column and the frozen return calculation remain reproducible.
The additional UK comparison needs its public download and only emits returns.
"""
import csv
from datetime import datetime, timezone
from hashlib import sha256
from io import TextIOWrapper
import sys
from urllib.request import Request, urlopen
from zipfile import ZipFile

import numpy as np
import pandas as pd

from fx import FRESH, SPENT, INPUT, ROOT, bounds, save
from fx_acquire import RAW
from fx_inputs import save as compress

BASE = 'c261fb518a434340943364112f7a8db927c7fe17'
CACHE = ROOT/'.cache'/'quality'
URLS = {'bis_usd2':'https://data.bis.org/static/bulk/WS_XRU_csv_col.zip',
        'doc.pdf':'https://www.bis.org/statistics/xrusd/xrusd_doc.pdf',
        'boe_DMS,ADS,ERS,USS':('https://www.bankofengland.co.uk/boeapps/database/'
            '_iadb-fromshowcolumns.asp?csv.x=yes&Datefrom=01/Jan/1984&Dateto=31/Dec/2026&'
            'SeriesCodes=XUDLDMS,XUDLADS,XUDLERS,XUDLUSS&CSVF=TN&UsingCodes=Y&VPD=Y&VFD=N')}


def download():
    CACHE.mkdir(exist_ok=True,parents=True)
    rows = []
    for key,url in URLS.items():
        path = CACHE/key
        if not path.exists():
            with urlopen(Request(url,headers={'User-Agent':'C27-public-research/1.0'}),timeout=120) as resp:
                assert resp.status==200 and resp.url==url
                path.write_bytes(resp.read())
        rows.append(dict(file=key,url=url,sha256=sha256(path.read_bytes()).hexdigest(),bytes=path.stat().st_size,
                         fetched_utc=datetime.fromtimestamp(path.stat().st_mtime,timezone.utc).isoformat(timespec='seconds')))
    dest = INPUT/'fx_quality_sources.csv'
    if dest.exists():
        if pd.read_csv(dest).sha256.tolist()!=[r['sha256'] for r in rows]:
            raise RuntimeError('Changed third-party vintage. Use the committed extracts and diagnostic tables.')
    else:
        pd.DataFrame(rows).to_csv(dest,index=False)


def european():
    currencies = {'DE':'EUR','AU':'AUD','NZ':'NZD','GB':'GBP','JP':'JPY','CA':'CAD',
                  'CH':'CHF','NO':'NOK','SE':'SEK'}
    rates = {}
    with ZipFile(CACHE/'bis_usd2') as z, z.open('WS_XRU_csv_col.csv') as handle:
        rows = csv.reader(TextIOWrapper(handle,encoding='utf8'))
        header = next(rows)
        for row in rows:
            if row[0]!='D' or row[2] not in currencies:
                continue
            symbol = currencies[row[2]]
            assert row[15]==f'D:{row[2]}:{symbol}:A' and symbol not in rates
            # USD rates are local currency per USD. DE is already DEM/1.95583 until 1998.
            rates[symbol] = {date:1./float(value) for date,value in zip(header[16:],row[16:])
                             if len(date)==10 and '1984-01-01'<=date<='2026-12-24' and value not in ('','NaN')}
    f = pd.DataFrame(rates).dropna(subset=['EUR','AUD'])
    f.index = pd.to_datetime(f.index)
    f = f.sort_index()
    assert f.index.is_unique and (f.index.weekday<5).all()
    assert not f.index.strftime('%m-%d').isin(['12-25','01-01']).any()
    assert len(rates)==9 and (f.dropna()>0).all().all()
    f['USD'],f['clock'] = 1.,'BIS'
    f['EURAUD'] = f.EUR/f.AUD
    return f.rename_axis('date').reset_index()


def rba_audit():
    rows = []
    for file in sorted(RAW.glob('19*.xls')):
        a = pd.read_excel(file,'Data',header=None)
        if 'A$1=DEM' not in a.iloc[1].to_list():
            continue
        assert a.iloc[1,17]=='A$1=DEM' and a.iloc[1,21]=='A$1=NLG'
        x = a.iloc[11:,[17,21]].apply(pd.to_numeric,errors='coerce').dropna()
        x.index = pd.to_datetime(a.loc[x.index,0])
        for y,g in x.groupby(x.index.year):
            ratio = g[17]/g[21]
            rows.append(dict(year=y,file=file.name,observations=len(g),
                dem_nlg_min=ratio.min(),dem_nlg_max=ratio.max(),dem_nlg_median=ratio.median(),
                corr_daily_moves=g[17].pct_change().corr(g[21].pct_change()),
                at_file_end=g.index[-1],last_dem_per_aud=g[17].iloc[-1],
                last_nlg_per_aud=g[21].iloc[-1],first_dem_per_aud=g[17].iloc[0],
                first_nlg_per_aud=g[21].iloc[0]))
    save('fx_rba_quality',rows)


def original():
    """Use the exact pre-repair observation set and the original one-sided test."""
    from fx_search import check_fresh
    from fx import levels,pct
    raw = pd.read_csv(INPUT/'fx_daily.csv.gz',parse_dates=['date'],index_col='date')
    rba = raw[raw.clock=='RBA']
    rows = []
    x = levels(rba,'EURAUD')
    for year in FRESH:
        i,j,k = bounds(rba.index,year)
        rows.append(dict(year=year,entry=rba.index[i],exit=rba.index[k],ret_pct=pct(x[i],x[k]),
                         pre_1995_defect_exposure=year<=1994))
    save('fx_quarantined_turns',rows)
    result,_ = check_fresh(rba)
    save('fx_quarantined_test',[dict(**result,status='unusable raw RBA panel',original_commit=BASE)])


def boe():
    f = pd.read_csv(CACHE/'boe_DMS,ADS,ERS,USS',index_col=0)
    f.index = pd.to_datetime(f.index,format='%d %b %Y')
    euro = f.XUDLERS.where(f.index.year>=1999,f.XUDLDMS/1.95583)
    quote = (f.XUDLADS/euro).dropna()
    assert quote.index.is_monotonic_increasing and quote.index.is_unique
    rows = []
    for y in list(FRESH)+list(SPENT):
        i,j,k = bounds(quote.index,y)
        rows.append(dict(year=y,clock='BoE UK daily spot',entry=quote.index[i],exit=quote.index[k],
                         ret_pct=100*(quote.iloc[k]/quote.iloc[i]-1)))
    save('fx_uk_crosscheck',rows)


def prepare():
    download()
    rba_audit()
    original()
    # Add, never overwrite, the historical European check alongside the raw failed clock.
    bis = european()
    compress(bis,'fx_europe')
    print('European panel availability',bis.date.min(),bis.date.max(),bis.count().to_dict())


if __name__=='__main__':
    if sys.argv[1:] == ['--score-uk']:
        download()
        boe()
    elif sys.argv[1:] == ['--archive-original']:
        original()
    else:
        prepare()
