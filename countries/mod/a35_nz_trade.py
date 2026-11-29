"""Stats NZ merchandise release, national archival backfill and RBNZ B1 currency conversion."""
import calendar
import csv
import datetime
import gzip
import hashlib
import html
import io
import json
import os
import re
import tempfile
import zipfile
from collections import defaultdict
from functools import lru_cache
from http.cookiejar import DefaultCookiePolicy
from pathlib import Path
from urllib.parse import urljoin,urlsplit

import requests
import a35_anz
import a35_nz_trade_history
import fiscal_xlsx


def discover(body,row):
    p=row['params']
    s=html.unescape(body.decode()).replace(r'\"','"').replace(r'\/','/')
    matches=re.findall(r'(?:January|Jan)\s+(\d{4})\s+to\s+([A-Za-z]+)\s+(\d{4})\s*\(zipped CSV',s,re.I)
    found=[]
    for _,month,year in matches:
        if month.capitalize() in calendar.month_name:found.append((int(year),list(calendar.month_name).index(month.capitalize())))
    if not found:raise ValueError('Stats NZ national monthly bulk catalogue did not show the latest release month')
    year,month=max(found)
    links=re.findall(r'<a[^>]*?href=["\']([^"\']+)["\']',s,re.I)
    row['_annual_links']={}
    for path in links:
        link=urljoin(row['url'],path)
        if urlsplit(link).hostname!='www3.stats.govt.nz':continue
        m=re.search(r'/(\d{4})_(Imports|Exports)_HS10\.zip$',link,re.I)
        if m:row['_annual_links'][(int(m[1]),m[2].lower())]=link
    return p['release_template'].format(month=calendar.month_name[month].lower(),Month=calendar.month_name[month],year=year)


@lru_cache(maxsize=8)
def completed_year(url,field):
    """Retrieve a completed official year beyond the packaged cutoff only if the rolling workbook no longer covers it."""
    if urlsplit(url).hostname!='www3.stats.govt.nz':raise ValueError('Unexpected Stats NZ archive host')
    store=Path(os.environ.get('A35_NZ_TRADE_ARCHIVE', Path(os.environ.get('XDG_CACHE_HOME',Path.home()/'.cache'))/'a35-statsnz-trade'))
    store.mkdir(parents=True,exist_ok=True)
    key=hashlib.sha256(url.encode()).hexdigest()
    receipt=store/(key+'.json')
    if receipt.exists():
        manifest=json.loads(receipt.read_text())
        compressed=(store/(manifest['sha256']+'.zip')).read_bytes()
        if hashlib.sha256(compressed).hexdigest()!=manifest['sha256']:raise ValueError('Historical national archive checksum mismatch')
    else:
        with requests.Session() as session:
            session.cookies.set_policy(DefaultCookiePolicy(allowed_domains=[]))
            response=session.get(url,headers={'User-Agent':'country-dashboard/2.0'},timeout=(8,30))
            response.raise_for_status()
            compressed=response.content
            if not compressed.startswith(b'PK'):raise ValueError('Expected Stats NZ historical HS10 annual ZIP')
            digest=hashlib.sha256(compressed).hexdigest()
            meta=dict(url=url,final_url=response.url,http=response.status_code,sha256=digest,utc=datetime.datetime.now(datetime.timezone.utc).isoformat())
            with tempfile.NamedTemporaryFile(dir=store,delete=False) as fh:fh.write(compressed);filename=fh.name
            os.replace(filename,store/(digest+'.zip'))
            with tempfile.NamedTemporaryFile(dir=store,delete=False,mode='w') as fh:json.dump(meta,fh);filename=fh.name
            os.replace(filename,receipt)
    values=defaultdict(int)
    with zipfile.ZipFile(io.BytesIO(compressed)) as archive:
        name=next(v for v in archive.namelist() if v.lower().endswith('.csv'))
        with archive.open(name) as fh:
            rd=csv.DictReader(io.TextIOWrapper(fh,encoding='utf-8-sig',errors='replace'));cols={v.lower():v for v in rd.fieldnames}
            for r in rd:
                datestr=r[cols['month']]
                values[a35_anz.period_end(int(datestr[:4]),int(datestr[4:]))]+=int((r[cols[field]] or '0').replace(',',''))
    if len(values)!=12:raise ValueError('Incomplete Stats NZ annual backfill')
    return values


def discover_second(body,row):
    p=row['params'];years=row['_annual_links'];past=a35_nz_trade_history.values
    rows=fiscal_xlsx.rows(body,'Table 1.01')
    live={};year=None
    for r in rows:
        if r.get('B') not in list(calendar.month_abbr)[1:]:continue
        if r.get('A','').strip().isdigit():year=int(r['A'])
        if year:
            d=a35_anz.period_end(year,list(calendar.month_abbr).index(r['B']))
            live[d]=(float(r['D'])*1e6,float(r['F'])*1e6)
    if not live:raise ValueError('Empty national monthly trade release')
    last_archived=int(max(past)[:4]);live_start=datetime.date.fromisoformat(min(live))
    native={d:(a if p['kind']=='exports' else a-b) for d,(a,b) in past.items()}
    for yr in range(last_archived+1,live_start.year+1):
        if datetime.date(yr,1,31)>=live_start:continue
        exports=completed_year(years[(yr,'exports')],'total_export_fob')
        imports=completed_year(years[(yr,'imports')],'cif') if p['kind']=='trade_balance' else {}
        native.update({d:n-imports.get(d,0) for d,n in exports.items()})
    native.update({d:a if p['kind']=='exports' else a-b for d,(a,b) in live.items()})
    row['_dollars_nz']=native
    return p['fx_url']


def parse(body,row):
    fx=a35_anz.raw_series(body,dict(kind='bank_xlsx',series=row['params']['fx_series']))
    return sorted((d,n*fx[d]/1e9) for d,n in row['_dollars_nz'].items() if d in fx)
