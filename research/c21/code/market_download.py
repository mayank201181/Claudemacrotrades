"""Download public bar windows and daily constant maturities. Never put raw feeds in git."""
from concurrent.futures import ThreadPoolExecutor
import datetime as dt
import hashlib
import json
import time
import subprocess
from urllib.parse import urlencode,urlsplit
import pandas as pd
import requests
from design import ROOT

CACHE=ROOT/'.cache/markets'
C19='eba8be1011363e3f2a1e04b293cc72281d870445'
C20='0f2aefc744891f269ef71faa49b48a39a5ffa1ae'
INSTRUMENTS={'USDJPY':'USD/JPY','SP500proxy':'USA500.IDX/USD','DXproxy':'DOLLAR.IDX/USD'}


def jobs():
    prior=pd.read_csv(ROOT/'.cache/mkt19.csv')
    for r in prior.itertuples():
        if r.file.startswith(('AFRP_DXY','TY-','TU-','DX-','ZN_','ZT_','6E_','kg_DXY','dxy_','hs_DXY',
                              't8_US10Y','^GSPC_','tk_DXY','t8_historical','^TNX_','t8_intraday','SPX_1min')):
            yield r.file,r.url,r.sha256 if 'yahoo.com' not in r.url else ''
    for r in pd.read_csv(ROOT/'.cache/mkt20.csv').itertuples():
        if r.file.startswith('data_USD_JPY_') and r.file[-8:-4]>='2010':
            yield r.file,r.url,r.sha256
    yield 'ZT_1m.csv',('https://api.github.com/repos/krishanggupta/MarketAnalysis/contents/Intraday_data_files/'
                       'Intraday_data_ZT_1m_2024-10-11_to_2025-06-27.csv?ref=35ee534a0dad559ca0aa868f621583dfb3a37969'),''
    for name in ['ES']:
        yield name+'.csv',('https://api.github.com/repos/DexWilder/algo-lab/contents/data/processed/'
                           +name+'_5m.csv?ref=3d4a27fdb14982ba25fee2dac2f05a0a071eba83'),''
    for y in range(2009,2027):
        yield f'treasury{y}.csv',('https://home.treasury.gov/resource-center/data-chart-center/'
                                f'interest-rates/daily-treasury-rates.csv/{y}/all?type=daily_treasury_yield_curve'
                                f'&field_tdr_date_value={y}&page&_format=csv'),''
    for s,instrument in INSTRUMENTS.items():
        start={'USDJPY':'2010-01-01','SP500proxy':'2011-01-01','DXproxy':'2018-01-01'}[s]
        # Near the turn of each month, combine the payroll, ADP and openings releases.
        dates=pd.date_range(start,'2026-12-01',freq='MS',tz='UTC')
        late=pd.read_csv(ROOT/'data/events.csv',parse_dates=['time_utc']).time_utc
        extra=late[late.dt.day.between(14,26)&late.ge(dates[0])]
        ends=[(d.strftime('%Y-%m'),d+pd.Timedelta(days=16)) for d in dates]
        ends+=[(d.strftime('late_%Y-%m'),d+pd.Timedelta(days=28)) for d in dates
              if d.strftime('%Y-%m') in set(extra.dt.strftime('%Y-%m'))]
        for label,end in ends:
            url='https://freeserv.dukascopy.com/2.0/index.php?'+urlencode(dict(
                path='chart/json3',instrument=instrument,offer_side='BID',interval='5MIN',
                time_direction='P',last_update=int(end.timestamp()*1000),limit=5000,
                splits='true',stocks='true',jsonp='c20chart'))
            yield s+'_'+label+'.chart',url,''


def download(job):
    name,url,sha=job
    path=CACHE/name
    headers={'User-Agent':'Mozilla/5.0','Referer':'https://'+urlsplit(url).netloc+'/'}
    if 'api.github.com' in url:
        headers['Accept']='application/vnd.github.raw+json'
    try:
        if path.exists():
            data=path.read_bytes()
        else:
            r=requests.get(url,headers=headers,timeout=65)
            r.raise_for_status()
            data=r.content
        if name.endswith('.chart'):
            assert data.startswith(b'c20chart(') and data.strip().endswith(b');')
            n=len(json.loads(data.strip()[9:-2]))
        elif name.startswith('treasury'):
            assert b'2 Yr' in data[:250] and b'10 Yr' in data[:250]
            n=data.count(b'\n')-1
        elif 'yahoo' in url:
            n=len(json.loads(data)['chart']['result'][0]['timestamp'])
        else:
            n=data.count(b'\n')
        h=hashlib.sha256(data).hexdigest()
        if sha and sha!=h:
            raise ValueError('digest does not match')
        if not path.exists():
            path.write_bytes(data)
        return [name,url,h,len(data),n,'ok' if n else 'empty']
    except (OSError,ValueError,KeyError,AssertionError,TypeError) as e:
        return [name,url,'',0,0,str(e).split(' for url')[0] or 'bad schema']


def run():
    CACHE.mkdir(parents=True,exist_ok=True)
    output=[]
    # The chart endpoint has a shared quota. One request at a time for this
    # host, with back-off on any 429 and no retry storms on a persistently busy feed.
    queue=list(jobs())
    ordinary=[j for j in queue if not j[0].endswith('.chart')]
    with ThreadPoolExecutor(3) as pool:
        output.extend(pool.map(download,ordinary))
    charts=sorted([j for j in queue if j[0].endswith('.chart')],key=lambda x:x[0][-13:],reverse=True)
    for i,job in enumerate(charts):
        if not (CACHE/job[0]).exists():
            time.sleep(1.65)
        row=download(job)
        for pause in [70,125,200]:
            if not row[-1].startswith('429'):
                break
            print('Rate limited. Backing off',pause,flush=True)
            time.sleep(pause)
            row=download(job)
        output.append(row)
        if i%30==0:
            print(i,row[0],row[-1],flush=True)
        if row[-1].startswith('429'):
            break
    df=pd.DataFrame(output,columns=['file','url','sha256','bytes','rows','status'])
    df['as_of']='2026-12-26'
    df.to_csv(ROOT/'tables/market_sources.csv',index=False)
    print(df.status.value_counts())


if __name__=='__main__':
    run()
