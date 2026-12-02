"""Seeded, stratified latest-observation check against a second public endpoint.

Report date and magnitude of discrepancy without exporting original prices.
Same benchmark distributed by two organizations verifies transcription only.
An alternative cut or a spot/futures difference is never counted as a match.
"""
from __future__ import annotations
import argparse
import csv
from concurrent.futures import ThreadPoolExecutor
from datetime import date,datetime,timedelta,timezone
from functools import lru_cache
import io
import html
import json
import math
from pathlib import Path
import random
import re
import threading
import urllib.parse

from .transport import get_bytes

H10={'AUDUSD':('al','DEXUSAL'),'EURUSD':('eu','DEXUSEU'),'GBPUSD':('uk','DEXUSUK'),
     'NZDUSD':('nz','DEXUSNZ'),'USDBRL':('bz','DEXBZUS'),'USDCAD':('ca','DEXCAUS'),
     'USDCHF':('sz','DEXSZUS'),'USDCNY':('ch','DEXCHUS'),'USDINR':('in','DEXINUS'),
     'USDJPY':('ja','DEXJPUS'),'USDKRW':('ko','DEXKOUS'),'USDMXN':('mx','DEXMXUS'),
     'USDNOK':('no','DEXNOUS'),'USDSEK':('sd','DEXSDUS'),'USDSGD':('si','DEXSIUS'),
     'USDTHB':('th','DEXTHUS'),'USDTWD':('ta','DEXTAUS'),'USDZAR':('sf','DEXSFUS')}
CROSSES=('AUDJPY EURAUD GBPJPY CADCHF CADJPY CHFJPY NOKJPY SEKJPY NOKSEK SGDJPY EURGBP EURCHF EURCAD AUDNZD EURBRL'.split())
INDICES={'SPX':(166,'^GSPC'),'NASDAQ':(20,'^NDX'),'NDX':(20,'^NDX'),'NIKKEI':(178,'^N225'),
         'N225':(178,'^N225'),'FTSE100':(27,'^FTSE'),'FTSE':(27,'^FTSE'),'KOSPI':(37426,'^KS11'),
         'TAIEX':(38017,'^TWII'),'NIFTY50':(17940,'^NSEI'),'NIFTY':(17940,'^NSEI'),
         'HSI':(179,'^HSI'),'SX5E':(175,'^STOXX50E'),'ASX200':(171,'^AXJO')}
EXTRA_CASH = {'RTY':(170,'^RUT'),'HSCEI':(38012,'^HSCE'),'STI':(40006,'^STI'),
              'DAX':(172,'^GDAXI'),'BOVESPA':(17920,'^BVSP'),'SET':(38015,'^SET.BK'),
              'TAIEX':(38017,'^TWII'),'ASX200':(171,'^AXJO'),'FTSE':(27,'^FTSE'),
              'CSI300':(940801,'000300.SS'),'HSTECH':(1164092,'HSTECH.HK'),'FTXIN9':(28930,'XIN9.FGI'),
              'MOVE':(1164091,'^MOVE'),'DXY':(942611,'DX-Y.NYB')}
FUNDS = {'EWZ':(509,'EWZ'),'TLT':(40654,'TLT'),'GLD':(9227,'GLD'),'USO':(44794,'USO'),'COPPER':(44787,'CPER')}
EIA={'WTI':('DCOILWTICO','pet','RWTC'),'BRENT':('DCOILBRENTEU','pet','RBRTE'),
     'NATGAS':('DHHNGSP','ng','RNGWHHD')}
VOL={'VIX':'VIXCLS','VXN':'VXNCLS','OVX':'OVXCLS'}
STRATA=[('USD FX',8,list(H10)),('FX cross',6,CROSSES),('ECB FX',2,['USDHUF','USDPHP','USDIDR','USDTRY']),
        ('US yields',4,['US2Y','US5Y','US10Y','US30Y']),('US volatility',3,list(VOL)),
        ('energy spot',3,list(EIA)),('equity index',4,list(INDICES))]
FIELDS=('group','symbol','observation_date','status','abs_delta','tolerance','delta_units',
        'primary_provider','second_endpoint','source_relationship','detail')
INV_HEADERS={'Domain-Id':'www','Referer':'https://www.investing.com/','Origin':'https://www.investing.com',
             'X-Requested-With':'XMLHttpRequest'}


_trace=threading.local()

@lru_cache(maxsize=150)
def fetch_cached(url):
    return get_bytes(url,headers=INV_HEADERS if 'api.investing.com' in url else {}, timeout=60 if 'fredgraph' in url else 25)

def fetch(url):
    if hasattr(_trace,'urls') and url not in _trace.urls:
        _trace.urls.append(url)
    return fetch_cached(url)

def csvs(body):
    return csv.DictReader(io.StringIO(body.decode('utf-8-sig')))

def fred(code,day):
    u='https://fred.stlouisfed.org/graph/fredgraph.csv?'+urllib.parse.urlencode(dict(id=code,cosd=day,coed=day))
    rows=csvs(fetch(u))
    return next(float(r[code]) for r in rows if r.get('observation_date',r.get('DATE'))==day and r.get(code) not in {'','.','NA'}),u

def board(sym,day):
    code=H10[sym][0]
    url=f'https://www.federalreserve.gov/releases/h10/hist/dat00_{code}.htm'
    date_label=datetime.fromisoformat(day).strftime('%d-%b-%y').lstrip('0').upper()
    regex=r'<th id="r1" headers="a1">\s*'+date_label+r'\s*</th>\s*<td[^>]*>\s*([\d.]+)\s*</td>'
    match=re.search(regex,fetch(url).decode(),re.I)
    if not match:raise ValueError(f'Board archive omits {day}: {url}')
    return float(match[1]),url

def usd_value(ccy,day):
    key=ccy+'USD'
    if key in H10:return board(key,day)
    value,url=board('USD'+ccy,day)
    return 1/value,url

def treasury(sym,day):
    # Historical Treasury CSV archive is the primary H.15 par curve observation.
    year=day[:4]; tenor=sym[2:-1]
    u=f'https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates.csv/{year}/all?type=daily_treasury_yield_curve&field_tdr_date_value={year}&page&_format=csv'
    row=next(r for r in csvs(fetch(u)) if datetime.strptime(r['Date'],'%m/%d/%Y').date().isoformat()==day)
    return float(row[tenor+' Yr']),u

def treasury_late(sym,day):
    """Capture alternate publisher rendering and exact status of the non-Treasury feed."""
    mirror='https://www.ustreasuryyieldcurve.com/api/v1/yield_curve_snapshot?date='+day+'&offset=0'
    value=json.loads(fetch(mirror))[0]
    if value['yield_curve_date']==day:
        return value['yield_'+sym[2:].lower()],mirror,'Same Treasury benchmark; separate distributor',True
    u='https://home.treasury.gov/api/rates/daily_treasury_yield_curve/current.json'
    doc=json.loads(fetch(u))
    if doc['effective_date']!=day or datetime.strptime(doc['current']['Date'],'%m/%d/%Y').date().isoformat()!=day:
        raise ValueError(f'{day} absent from both FRED and the Treasury current table')
    bond=doc['current'][sym[2:-1]+' Yr']
    return float(bond),u,('PUBLISHER_ONLY: FRED and independent mirror omit '+day+
                           '. Mirror date '+value['yield_curve_date']+' at '+mirror),False

def board_week(sym,day):
    u='https://www.federalreserve.gov/releases/h10/current/'
    country={'al':'AUSTRALIA','eu':'EMU MEMBERS','uk':'UNITED KINGDOM','nz':'NEW ZEALAND','bz':'BRAZIL','ca':'CANADA',
             'sz':'SWITZERLAND','ch':'CHINA, P.R.','in':'INDIA','ja':'JAPAN','ko':'SOUTH KOREA','mx':'MEXICO',
             'no':'NORWAY','sd':'SWEDEN','si':'SINGAPORE','th':'THAILAND','ta':'TAIWAN','sf':'SOUTH AFRICA'}[H10[sym][0]]
    s=fetch(u).decode()
    published=datetime.strptime(re.search(r'Release Date:\s*([A-Za-z]+ \d+, \d{4})',s)[1],'%B %d, %Y')
    begin=s.index('COUNTRY</th>'); end=s.index('</thead>',begin)
    dates=[]
    for m,d in re.findall(r'>\s*([A-Za-z]+)\.?\s+(\d+)\s*</th>',s[begin:end]):
        month=datetime.strptime(m[:3],'%b').month
        dates.append(date(published.year-int(month>published.month),month,int(d)).isoformat())
    tr=next(x for x in re.findall(r'<tr[^>]*>(.*?)</tr>',s,re.S) if re.search(r'>\s*\*?'+re.escape(country)+r'\s*</th>',x))
    v=re.findall(r'<td[^>]*>\s*([^<]*?)\s*</td>',tr)[1:][dates.index(day)]
    return float(v),u

def board_yield(sym,day):
    u='https://www.federalreserve.gov/releases/h15/'
    body=fetch(u).decode()
    header=re.search(r'<table id="h15table".*?</thead>',body,re.S)[0]
    dates=[datetime.strptime(' '.join(stamp),'%Y %b %d').date().isoformat() for stamp in
           re.findall(r'>(\d{4})<br>([A-Za-z]{3})<br>(\d{1,2})\*?</th>',header)]
    # First nominal block is followed by TIPS yields. Keep just nominal constant maturities.
    nominal=body.split('Treasury constant maturities</th>',1)[1].split('inflation-indexed',1)[0]
    code=sym[2:-1]+'-year'
    r=re.search(r'>'+code+r'</th>(.*?)</tr>',nominal,re.S)
    vals=[html.unescape(s).strip() for s in re.findall(r'<td[^>]*>(.*?)</td>',r[1],re.S)]
    return float(vals[dates.index(day)]),u

def cboe(sym,day):
    u=f'https://cdn.cboe.com/api/global/us_indices/daily_prices/{sym}_History.csv'
    for row in csvs(fetch(u)):
        rd=row.get('DATE') or row.get('Date') or row.get('Trade Date')
        if rd and datetime.strptime(rd,'%m/%d/%Y').date().isoformat()==day:
            v=row.get('CLOSE') or row.get(sym) or row.get('Close')
            if v: return float(v),u
    raise KeyError(f'{day} absent from {u}')

def eia(sym,day):
    _,sec,k=EIA[sym]
    u=f'https://www.eia.gov/dnav/{sec}/hist/{k}d.htm'
    body=fetch(u).decode()
    for row in re.findall(r'<tr[^>]*>(.*?)</tr>',body,re.S|re.I):
        month=re.search(r"(\d{4})\s+(\w{3}-\d{1,2}) to ",row)
        if not month:continue
        start=datetime.strptime(month[1]+' '+month[2],'%Y %b-%d').date()
        offset=(date.fromisoformat(day)-start).days
        if 0<=offset<=4:
            vals=re.findall(r"<td class=['\"]B3['\"]>(.*?)</td>",row)
            return float(vals[offset]),u
    raise ValueError(f'{day} absent from {u}')

def investing(id_,day):
    u=f'https://api.investing.com/api/financialdata/historical/{id_}?start-date={day}&end-date={day}&time-frame=Daily'
    rows=json.loads(fetch(u))['data']
    return next(float(r['last_closeRaw']) for r in rows if r['rowDateTimestamp'][:10]==day),u

def yahoo(ticker,day):
    dt=datetime.fromisoformat(day).replace(tzinfo=timezone.utc)
    u='https://query1.finance.yahoo.com/v8/finance/chart/'+urllib.parse.quote(ticker,safe='')+'?'+urllib.parse.urlencode(
        dict(period1=int((dt-timedelta(days=1)).timestamp()),period2=int((dt+timedelta(days=2)).timestamp()),interval='1d'))
    from zoneinfo import ZoneInfo
    r=json.loads(fetch(u))['chart']['result'][0]
    tz=ZoneInfo(r['meta']['exchangeTimezoneName'])
    for stamp,val in zip(r['timestamp'],r['indicators']['quote'][0]['close']):
        if datetime.fromtimestamp(stamp,tz).date().isoformat()==day and val is not None:return float(val),u
    raise ValueError(f'{day} absent from Yahoo')

def yahoo_cnh(day):
    from zoneinfo import ZoneInfo
    dt=datetime.fromisoformat(day).replace(tzinfo=timezone.utc)
    u='https://query1.finance.yahoo.com/v8/finance/chart/CNH%3DX?'+urllib.parse.urlencode(
        dict(period1=int(dt.timestamp()),period2=int((dt+timedelta(days=1)).timestamp()),interval='1h'))
    rec=json.loads(fetch(u))['chart']['result'][0]; ny=ZoneInfo('America/New_York')
    if rec['meta'].get('instrumentType')!='CURRENCY' or rec['meta'].get('symbol') not in ('CNH=X','USDCNH=X'):
        raise ValueError('Yahoo hourly instrument changed')
    for ts,v in zip(rec['timestamp'],rec['indicators']['quote'][0]['close']):
        end=datetime.fromtimestamp(ts+3600,timezone.utc).astimezone(ny)
        if end.date().isoformat()==day and (end.hour,end.minute,end.second)==(17,0,0) and v and v>0:
            return float(v),u
    raise ValueError('No complete 16:00–17:00 NY bar for the exact primary date')
def get_second(sym,group,day,source):
    relation="Same published benchmark, separate distribution"
    if group=='USD FX':
        if 'dat00_' in source:
            try:
                return (*fred(H10[sym][1],day),relation,True)
            except (ValueError,StopIteration,KeyError):
                # The dates differ across NY noon and ECB's concertation.
                val,url=board_week(sym,day)
                return val,url,'PUBLISHER_ONLY: Fed weekly HTML agrees with Fed history; FRED omits exact date.',False
        price,link=board(sym,day)
        if 'federalreserve.gov/releases/h10/current/' in source:
            try:
                alternate,alt_link=fred(H10[sym][1],day)
                return alternate,alt_link,'FRED exact-date republication of original Board quote; Board archive also read.',True
            except (ValueError,KeyError,StopIteration):
                return price,link,'SAME_ORIGIN: independent Board historical table parse vs latest weekly H.10; FRED omitted observation.',True
        return price,link,relation,True
    if group=='FX cross':
        a,ua=usd_value(sym[:3],day);b,ub=usd_value(sym[3:],day)
        return a/b,ua+' | '+ub,'SAME_ORIGIN: independent cross calculation using separately reread official H.10 legs',True
    if group=='ECB FX':
        url='https://api.frankfurter.dev/v1/'+day+'?base=EUR&symbols=USD,PHP,TRY,IDR,HUF'
        payload=json.loads(fetch(url))
        if payload['date']!=day or payload['base']!='EUR':
            raise ValueError('Frankfurter reference day differs from primary')
        rates=payload['rates']
        return rates[sym[3:]]/rates['USD'],url,'Frankfurter republication of ECB batch; independent USD cross calculation',True
    if group=='US yields':
        if 'treasury.gov' in source:
            try:
                return (*fred('DGS'+sym[2:-1],day),relation,True)
            except (StopIteration,ValueError,KeyError):
                return treasury_late(sym,day)
        try:
            return (*board_yield(sym,day),relation,True)
        except (KeyError,ValueError,IndexError,TypeError):
            return (*treasury(sym,day),relation,True)
    if group=='US volatility':
        if 'cboe.com' in source:
            try:return (*fred(VOL[sym],day),relation,True)
            except (ValueError,StopIteration,KeyError):return (*yahoo('^'+sym,day),relation,True)
        return (*cboe(sym,day),relation,True)
    if group=='energy spot':
        if 'eia.gov' in source:return (*fred(EIA[sym][0],day),relation,True)
        return (*eia(sym,day),relation,True)
    if group in ('equity index','cash-index supplement','ETF supplement'):
        if sym in ('N225','NIKKEI'):
            u='https://indexes.nikkei.co.jp/nkave/historical/nikkei_stock_average_daily_en.csv'
            for r in csv.reader(io.StringIO(fetch(u).decode('cp932'))):
                if r and r[0].replace('/','-')==day:
                    return float(r[1]),u,'Nikkei official cash index vs primary vendor',True
            raise ValueError(f'No Nikkei publisher observation for {day}')
        code,ticker={**INDICES,**EXTRA_CASH,**FUNDS}[sym]
        return (*(yahoo(ticker,day) if 'investing.com' in source else investing(code,day)),
                ('Same ETF/NAV-independent US exchange close of '+ticker if group=='ETF supplement' else 'Distinct vendor; named cash index and exchange-session date'),True)
    if group=='CNH same-cut':
        return (*yahoo_cnh(day),'Independent offshore 17:00 NY completed hour; Yahoo indicative close vs Dukascopy BID.',True)
    if group=='Nikkei vendor challenge':
        return (*investing(178,day),'Separate secondary vendor cash-index series. Compare with Nikkei official close in other row.',True)
    if group=='offshore CNH':
        return (*investing(961728,day),'Vendor daily label; cutoff unknown vs 17:00 New York',False)
    raise ValueError(group)

def verify_one(item):
    group,sym,day,value,meta=item
    source=str(meta.get('url') or meta.get('endpoint') or meta.get('source_url') or '')
    provider=meta.get('provider',meta.get('source',''))
    second='';relationship=''
    _trace.urls=[]
    units='bp yield' if group=='US yields' else 'bp of level'
    tol={'US yields':.51,'USD FX':.1,'FX cross':.2,'ECB FX':.1,'US volatility':5.,
         'energy spot':1.,'equity index':5.,'cash-index supplement':5.,'ETF supplement':5.,'CNH same-cut':5.,'Nikkei vendor challenge':5.,'offshore CNH':5.}[group]
    delta=None;reason=''
    try:
        other,second,relationship,compatible=get_second(sym,group,day,source.lower())
        delta=100*abs(other-value) if group=='US yields' else 10000*abs(other/value-1)
        if any(x in str(provider).lower()+' '+source.lower() for x in ('future','proxy','etf substitute')):
            compatible=False;relationship+='; primary proxy/instrument mismatch'
        status=('PASS' if delta<=tol else 'FAIL') if compatible else 'INCOMPARABLE'
        if relationship.startswith('SAME_ORIGIN') and status=='PASS':
            status='SAME_ORIGIN_PASS'
            reason='Alternate endpoint/independent arithmetic only; shared fixing publisher.'
        if relationship.startswith('PUBLISHER_ONLY'):
            status='PUBLISHER_ONLY' if delta<=tol else 'FAIL'
            reason='Separate-distributor check unavailable at the exact primary date.'
        if status=='INCOMPARABLE':reason='Observed values refer to different or undocumented contract/fixing definitions.'
    except Exception as exc:
        second=' | '.join(_trace.urls)
        status='UNAVAILABLE'; reason=(f'{type(exc).__name__}: {str(exc)}' if str(exc) else 'No observation at the exact primary date.')
    return dict(zip(FIELDS,[group,sym,day,status,None if delta is None else round(delta,7),
                            tol,units,provider,second,relationship,reason]))

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--cache',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    args=p.parse_args()
    rng=random.Random(20261202)
    samples=[]
    for group,quota,ids in STRATA:
        # Pick only actually recorded daily series, before any network verification.
        eligible=[s for s in sorted(ids) if (args.cache/'series'/f'{s}.csv').is_file()]
        if len(eligible)<quota:raise ValueError(f'{group} has only {len(eligible)} available, quota {quota}')
        for sym in rng.sample(eligible,quota):
            m=json.loads((args.cache/'metadata'/f'{sym}.json').read_text())
            with (args.cache/'series'/f'{sym}.csv').open() as f:
                rec=max(csv.DictReader(f),key=lambda r:r['date'])
            samples.append((group,sym,rec['date'],float(rec['close']),m))
    # Additional fixed reserve sample retains every original failure in place.
    # The same seed draws extra equities and recomposed FX for a broader audit.
    initial={item[1] for item in samples}
    for group,ids,quota in [('equity index',list(INDICES),3),('FX cross',CROSSES,3),
                            ('cash-index supplement',list(EXTRA_CASH),len(EXTRA_CASH)),('ETF supplement',list(FUNDS),5),
                            ('ECB FX',['USDTRY','USDHUF','USDPHP','USDIDR'],2)]:
        eligible=[s for s in sorted(ids) if s not in initial and (args.cache/'series'/f'{s}.csv').is_file()]
        for s in rng.sample(eligible,min(quota,len(eligible))):
            initial.add(s)
            m=json.loads((args.cache/'metadata'/f'{s}.json').read_text())
            with (args.cache/'series'/f'{s}.csv').open() as f:r=max(csv.DictReader(f),key=lambda rec:rec['date'])
            samples.append((group,s,r['date'],float(r['close']),m))
    # Separate pre-specified cut challenge. It never replaces one of the random 30.
    cnh=args.cache/'series'/'USDCNH.csv'
    if cnh.is_file():
        meta=json.loads((args.cache/'metadata'/'USDCNH.json').read_text())
        with cnh.open() as stream:
            r=max(csv.DictReader(stream), key=lambda x:x['date'])
        samples.append(('offshore CNH','USDCNH',r['date'],float(r['close']),meta))
        samples.append(('CNH same-cut','USDCNH',r['date'],float(r['close']),meta))
    for group,sym,day,value,meta in samples.copy():
        if sym in ('N225','NIKKEI') and group=='equity index':
            samples.append(('Nikkei vendor challenge',sym,day,value,meta))
    with ThreadPoolExecutor(7) as pool: result=list(pool.map(verify_one,samples))
    with args.output.open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=('sample',*FIELDS),lineterminator='\n');w.writeheader()
        for i,row in enumerate(result):
            typ='random primary draw' if i<30 else 'same-cut CNH' if row['group']=='CNH same-cut' else 'cut challenge' if row['symbol']=='USDCNH' else (
                'third source adjudication' if row['group']=='Nikkei vendor challenge' else 'additional random check')
            w.writerow(dict(sample=typ,**row))
    from collections import Counter
    print(dict(Counter(r['status'] for r in result)))

if __name__=='__main__':main()
