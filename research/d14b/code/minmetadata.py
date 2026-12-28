"""Source metadata only. No directional prices, event outcomes or re-selection.

Check the 2005–26 Treasury publication clocks and October 2026 bar availability.
Run after minutes.py with pdftotext installed for the August 2015 Treasury PDF.
"""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
import hashlib
import html
from io import BytesIO
import json
from pathlib import Path
import re
import subprocess
import time
from urllib.error import HTTPError
from urllib.parse import urljoin, urlparse
from urllib.request import Request, urlopen
import zipfile

import pandas as pd

from minutes import C, NY, save

W = C/'metadata'
A = C/'papers'
BASE = 'https://home.treasury.gov/policy-issues/financing-the-government/quarterly-refunding/'
ARCHIVE = BASE+'quarterly-refunding-archives/'
INDICES = {'estimate':'quarterly-refunding-financing-estimates-by-calendar-year',
           'statement':'official-remarks-on-quarterly-refunding-by-calendar-year'}
CURRENT = BASE+'most-recent-quarterly-refunding-documents'
MONTH = ('January|February|March|April|May|June|July|August|September|October|'
         'November|December')
TWO = re.compile(r'(?<![\d.:])(?:2(?:[:.]00)?\s*p\.?\s*m\.?|14[:h]00|two o.clock)', re.I)


def fetch(url,path):
    if not path.exists():
        assert urlparse(url).hostname in ('home.treasury.gov','query1.finance.yahoo.com')
        try:
            with urlopen(Request(url,headers={'User-Agent':'Mozilla/5.0 MacroScan/1.0'}),
                         timeout=35) as response:
                raw=response.read()
        except HTTPError as e:
            if e.code!=422 or urlparse(url).hostname!='query1.finance.yahoo.com':
                raise
            raw=e.read()
        path.write_bytes(raw)
        time.sleep(.25)
    return path.read_bytes()


def body(raw):
    if raw.startswith(b'%PDF'):
        text=subprocess.run(['pdftotext','-','-'],input=raw,check=True,
                            capture_output=True).stdout.decode()
    else:
        text=html.unescape(re.sub('<[^>]*>',' ',raw.decode(errors='replace')))
    return ' '.join(text.split())


def treasury_links():
    links={}
    for kind,name in INDICES.items():
        index=fetch(ARCHIVE+name,A/name).decode()
        for year in range(2005,2027):
            segment=index[index.index(f'>{year}<'):index.index(f'>{year-1}<')]
            qlinks=re.findall(r'href=([^ >]+)[^>]*>\s*\u200b?\s*([1234])(?:st|nd|rd|th) Quarter',
                              segment,re.I)
            assert len(qlinks)==4, (name,year)
            for href,quarter in qlinks:
                links[kind,year,int(quarter)]=urljoin(BASE,href.strip('"'))
    assert len(links)==len(set(links.values()))==176
    return links


def document(item):
    (kind,y,q),url=item
    raw=fetch(url,W/f'{kind}{y}Q{q}.html')
    text=body(raw)
    stamp=re.search(r'(?:'+MONTH+r') \d{1,2}, '+str(y),text)
    date=datetime.strptime(stamp[0],'%B %d, %Y').date().isoformat()
    # Use the notice's explicit schedule for Wednesday. The HTML CMS time
    # on the dateline is not a published release clock. Ignore auction clocks.
    when=re.search(r'will be released at\s+(\d{1,2}:\d\d)\s*a\.?\s*m\.?',text,re.I)
    schedule=when[1].zfill(5) if when else 'NOT STATED'
    return (kind,y,q),dict(date=date,url=url,sha256=hashlib.sha256(raw).hexdigest(),
                           two_pm=bool(TWO.search(text)),scheduled=schedule)


def audit_treasury():
    links=treasury_links()
    with ThreadPoolExecutor(3) as pool:
        docs=dict(pool.map(document,links.items()))
    recent=body(fetch(CURRENT,A/'treasury'))
    old=pd.read_csv('tables/3_refunding_clocks.csv').set_index(['year','quarter'])
    rows=[]
    for year in range(2005,2027):
        for q in range(1,5):
            e,s=(docs[k,year,q] for k in ['estimate','statement'])
            row=dict(year=year,quarter=q,estimate_date=e['date'],statement_date=s['date'],
                     estimate_time_et='NOT STATED',statement_time_et=e['scheduled'],
                     estimate_mentions_14_et=e['two_pm'],statement_mentions_14_et=s['two_pm'],
                     estimate_url=e['url'],statement_url=s['url'],
                     estimate_sha256=e['sha256'],statement_sha256=s['sha256'])
            if (year,q)==(2026,4):
                # The landing page moves each quarter. Its original schedule
                # is independently preserved by the pinned 2026-Q4 calendar.
                if '3:00 PM Monday, November 2, 2026' in recent:
                    row['estimate_time_et']='15:00'
                else:
                    row['estimate_time_et']=old.loc[(year,q),'estimates_time_et']
            if (year,q) in old.index:
                v=old.loc[(year,q)]
                assert row['estimate_date']==v.estimates_date
                assert row['statement_date']==v.statement_date
                assert row['statement_time_et']==v.statement_time_et
            rows.append(row)
    save(pd.DataFrame(rows),'treasury_audit')


def october():
    receipts=pd.read_csv('tables/3_sources.csv').set_index('file')
    rows=[]
    for asset in ['TU','TY']:
        name=asset+'-5minHLV.csv'
        times=pd.read_csv(C/name,usecols=['Date','Time'])
        t=pd.to_datetime(times.Date+' '+times.Time,format='%m/%d/%Y %H:%M')
        end=t.max().tz_localize('America/Chicago').tz_convert(NY)
        rows.append(dict(source=asset,interval='5m',url=receipts.loc[name,'url'],
                         availability='Archive ends '+end.strftime('%Y-%m-%d %H:%M NY')))
    for symbol in ['ZT=F','ZTZ26.CBT','ZN=F']:
        for interval in ('5m','15m','30m','1h'):
            url=('https://query1.finance.yahoo.com/v8/finance/chart/'+symbol+
                 '?period1=1791388800&period2=1791403200&interval='+interval)
            chart=json.loads(fetch(url,W/f'{symbol}_{interval}.json'))['chart']
            if chart['error']:
                info=chart['error']['description']
            else:
                times=pd.to_datetime(chart['result'][0]['timestamp'],unit='s',utc=True)
                info='NY stamps on date: '+', '.join(t.strftime('%H:%M') for t in times.tz_convert(NY)
                                                     if t.strftime('%Y-%m-%d')=='2026-10-07')
            rows.append(dict(source=symbol,interval=interval,url=url,availability=info))
    for key in ['US2','US10']:
        with zipfile.ZipFile(C/(key+'.zip')) as z:
            filename,=[n for n in z.namelist() if '/1/' in n and '2026-10' in n and n.endswith('.parquet')]
            q=pd.read_parquet(BytesIO(z.read(filename)),columns=['time'])
        start=pd.to_datetime(q.time,unit='s',utc=True).dt.tz_convert(NY).sort_values()
        stamp=pd.Timestamp('2026-10-07 14:30',tz=NY)
        left=start[start<stamp].iloc[-1]
        right=start[start>=stamp].iloc[0]
        info='Adjacent NY minute starts '+left.strftime('%H:%M')+' and '+right.strftime('%H:%M')
        rows.append(dict(source=key+' CFD',interval='1m',url=receipts.loc[key+'.zip','url'],
                         availability=info))
    save(pd.DataFrame(rows),'october_clock')


if __name__=='__main__':
    W.mkdir(exist_ok=True,parents=True)
    A.mkdir(exist_ok=True,parents=True)
    audit_treasury()
    october()
