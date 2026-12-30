"""Timestamp economic calendar histories. Retain the publisher's field semantics."""
from datetime import datetime
from pathlib import Path
import re
import xml.etree.ElementTree as ET
from zipfile import ZipFile
from functools import lru_cache

from study import *

US={'Non Farm Payrolls':'NFP','Nonfarm Payrolls':'NFP','Non-Farm Employment Change':'NFP',
    'Average Hourly Earnings MoM':'AHE','Average Hourly Earnings (MoM)':'AHE','Average Hourly Earnings m/m':'AHE',
    'Unemployment Rate':'U3','ADP Employment Change':'ADP','ADP Non-Farm Employment Change':'ADP',
    'Chicago PMI':'Chicago','JOLTs Job Openings':'JOLTS','JOLTS Job Openings':'JOLTS',
    'ISM Manufacturing PMI':'M','ISM Services PMI':'S','ISM Non-Manufacturing PMI':'S',
    'Dallas Fed Manufacturing Index':'Dallas'}
for sector,k in [('Manufacturing','M'),('Services','S')]:
    for label,part in [('Employment','employment'),('New Orders','orders'),('Prices','prices')]:
        for ext in ['',(' Paid' if part=='prices' else ' Index')]:
            US['ISM '+sector+' '+label+ext]=k+'_'+part
OB={'非农就业人口变动(万人)':'NFP','失业率':'U3','平均每小时工资环比':'AHE','芝加哥PMI':'Chicago',
    'ISM制造业指数':'M','ISM非制造业指数':'S','ADP就业人数变动(万人)':'ADP','JOLTS职位空缺(万人)':'JOLTS',
    'ISM制造业就业指数':'M_employment','ISM制造业新订单指数':'M_orders','ISM制造业物价支付指数':'M_prices'}
MONTH=r'JAN|FEB|MAR|APR|MAY|JUN|JUL|AUG|SEP|OCT|NOV|DEC'
PRIMARY=['NFP','AHE','M','JOLTS','ADP']
POLL={'FF','FXS','TE','Obeya'}
LIVE_R=set(PRIMARY+['U3','S','Chicago','Dallas','es','fr','de','ea','ec','es_core']+COMP)
COLS=['provider','release','time_utc','observed_utc','actual','consensus','model','file','label','field','ambiguous']


def numeric(s,rel=None,provider=None):
    if s is None or pd.isna(s):
        return None
    text=str(s).strip().replace(',','').replace('−','-')
    m=re.fullmatch(r'([+-]?\d+(?:\.\d+)?)(?:%|K|M|万人|万|人)?',text,re.I)
    if not m:
        return None
    value=float(m[1])
    if provider=='Obeya':
        if rel in ('ADP','NFP'):
            value*=10
        if rel=='JOLTS':
            value/=100
    if rel=='JOLTS' and abs(value)>1000:
        value/=1000
    if rel in ('NFP','ADP') and abs(value)>2000:
        value/=1000
    if rel=='JOLTS' and abs(value)>30:
        return None
    if rel in COMP+['M','S','Chicago'] and not (0<value<100):
        return None
    if rel=='AHE' and abs(value)>5:
        return None
    return round(value,6)


def code(place,title,provider):
    if place in ('US','USD'):
        return US.get(title)
    if place in ['EA','EU','EMU','EUR']:
        d={'Core Inflation Rate YoY Flash':'ec','Inflation Rate YoY Flash':'ea',
           'Core Harmonized Index of Consumer Prices (YoY)':'ec',
           'Harmonized Index of Consumer Prices (YoY)':'ea','CPI Flash Estimate y/y':'ea',
           'Core CPI Flash Estimate y/y':'ec','Spanish Flash CPI y/y':'es','Services Inflation YoY Flash':'e_services'}
        if provider=='MFB':
            return {'Core Inflation Rate YoY':'eu_core_candidate','Inflation Rate YoY':'eu_candidate',
                    'Services Inflation YoY':'e_services'}.get(title)
        return d.get(title)
    if place in ['ES','DE','FR']:
        k=place.lower()
        return {'Inflation Rate YoY Prel':k,'Consumer Price Index (YoY)':k,'Core Inflation Rate YoY Prel':k+'_core',
                'Services Inflation YoY Prel':k+'_services','Core Consumer Price Index (YoY)':k+'_core'}.get(title)


def entry(provider,key,t,observed,a,c,model,path,title,field,ambiguous=False):
    return [provider,key,t,observed,*[numeric(x,key,provider) for x in [a,c,model]],path,title,field,ambiguous]


def fields(fragment):
    row=ET.fromstring(b'<row '+fragment.split(b'</row>',1)[0]+b'</row>')
    return {c.get('r')[0]:''.join(c.itertext()).strip() for c in row}


def workbook(name,observed):
    with ZipFile(M/name) as z:
        edited=pd.Timestamp(ET.fromstring(z.read('docProps/core.xml')).findtext('{*}modified'))
        if edited.tzinfo is None:
            edited=edited.tz_localize('UTC')
        observed=max(edited,observed)
        assert 'xl/sharedStrings.xml' not in z.namelist()
        rows=z.read('xl/worksheets/sheet1.xml').split(b'<row ')[1:]
    if list(fields(rows[0]).values())[:7]!=['DATE','COUNTRY','EVENTS','ACTUAL','PREVIOUS','CONSENSUS','FORECAST']:
        raise ValueError(name+' header')
    grouped=defaultdict(list)
    date=None
    for row in rows[1:]:
        if b'day ' in row[:105]:
            head=fields(row).get('A','')
            if re.fullmatch(r'[A-Z][a-z]+day [A-Z][a-z]+ \d{1,2} 20\d\d',head):
                date=head
        if not re.search(b'>(US|ES|FR|DE|EA)<',row) or not re.search(b'ISM |Inflation|Chicago PMI|Non Farm Payrolls|JOLT|ADP Empl|Average Hourly Earnings|Unemployment Rate|Dallas Fed Man',row):
            continue
        r=fields(row)
        title=re.sub('(?:'+MONTH+')$','',r.get('C','')).strip()
        key=code(r.get('B'),title,'TE')
        if not key or not date or not re.match(r'^\d\d?:\d\d [AP]M$',r['A']):
            continue
        stamp=datetime.strptime(date+' '+r['A'],'%A %B %d %Y %I:%M %p')
        if stamp.strftime('%A')!=date.split()[0]:
            continue
        t=pd.Timestamp(stamp,tz='UTC')+pd.Timedelta(minutes=-330 if 'ist_' in name else 300)
        if abs((observed-t).days)>30:
            continue
        grouped[(key,t,title)].append([r.get(k,'') for k in 'DFG'])
    for (key,t,title),group in grouped.items():
        sets=[set(s for s in col if s) for col in zip(*group)]
        actual,poll,model=[next(iter(s)) if len(s)==1 else '' for s in sets]
        bad=len(sets[0])>1 or len(sets[1])>1 or (t>observed and len(sets[0])>0)
        yield entry('TE',key,t,observed,actual,poll,model,name,title,'CONSENSUS / FORECAST',bad)


def obeya(name,observed):
    s=re.sub(r'\n[ \t]','',(M/name).read_text(encoding='utf-8-sig'))
    for item in s.split('BEGIN:VEVENT')[1:]:
        d=dict(line.split(':',1) for line in item.split('BEGIN:VALARM')[0].strip().splitlines() if ':' in line)
        title=d.get('SUMMARY','')
        key=OB.get(re.sub(r'^.*?\d+月','',title))
        place=name[8:10] if name.startswith('snap/ob_') else 'us'
        if place in ('de','es','fr','ea'):
            key=None
            if '初值' in title and re.search('CPI|物价指数',title) and ('同比' in title or '年率' in title):
                key=place
                if '核心' in title:
                    key=place+'_core' if place!='ea' else 'ec'
                if '服务' in title:
                    key=place+'_services' if place!='ea' else 'e_services'
                if '调和' in title and place!='ea':
                    key=None
        if key is None or 'DTSTART' not in d or 'DTSTAMP' not in d:
            continue
        t=pd.Timestamp(d['DTSTART']).tz_localize('Asia/Shanghai').tz_convert('UTC')
        capture=max(observed,pd.Timestamp(d['DTSTAMP']))
        desc=d['DESCRIPTION']
        def val(k):
            hit=re.search(k+r'[:：] *([^\\\n]*)',desc)
            return hit[1].strip() if hit else ''
        yield entry('Obeya',key,t,capture,val('今值'),val('预期'),'',name,title,'expected')


def json_rows(name,observed):
    a=json.loads((M/name).read_text())
    if 'hay_' in name or name=='te28.json':
        assert a['timezone']=='UTC' and a['source']=='https://tradingeconomics.com/calendar'
        cap=max(pd.Timestamp(a['generatedAt']),observed)
        for r in a['sheets']['Recent']:
            k=code(r['CountryCode'],r['Event'],'TE')
            if k:
                t=pd.Timestamp(datetime.strptime(r['Date']+' '+r['Time'],'%Y-%m-%d %I:%M %p'),tz='UTC')
                yield entry('TE',k,t,cap,r['Actual'],r['Consensus'],r['Forecast'],name,r['Event'],'Consensus / Forecast')
    elif 'fxs' in name:
        for r in a:
            k=code(r['country'],r['name'],'FXS')
            if k:
                yield entry('FXS',k,pd.Timestamp(r['date_utc']),observed,r['actual'],r['consensus'],'',name,r['name'],'consensus')
    elif 'tv' in name:
        for r in a:
            k=code(r['ulke'],r['olay'],'TV')
            if k and re.fullmatch(r'\d{1,2}:\d{2}',str(r['saat'])):
                t=pd.Timestamp(r['tarih']+' '+r['saat'],tz='Europe/Istanbul').tz_convert('UTC')
                yield entry('TV',k,t,observed,r['gercek'],r['tahmin'],'',name,r['olay'],'tahmin')
    else:
        provider='MFB' if 'mfb' in name else 'FF'
        cap=max(utc(a['updated_at']),observed)
        for r in a['events']:
            if 'datetime' not in r or 'consensus' not in r or 'id' not in r:
                continue
            title=re.sub(r' \([A-Z][a-z]{2}\)$','',r['title'])
            k=code(r['country'],title,provider)
            if k:
                assert r['forecast']==r['consensus']
                yield entry(provider,k,pd.Timestamp(r['datetime']),cap,r['actual'],r['forecast'],'',name,
                            r['id']+' '+r['title'],'single mirrored value')


def readone(name,observed):
    if name.endswith('.xlsx'):
        return list(workbook(name,observed))
    if 'ob_' in name or 'ob-' in name:
        return list(obeya(name,observed))
    return list(json_rows(name,observed))


def collect():
    files={}
    for r in read('c45/inputs/euro_poll_sources',True).itertuples():
        if r.timezone=='EST':
            files['snap/te_'+r.commit[:10]+'.xlsx']=r.committed_utc
    for r in read('c45/inputs/sources',True).itertuples():
        if r.file.startswith(('snap/ob-','snap/fxs-')):
            files[r.file]=r.snapshot_utc_or_bound
    for group in ['poll','additional','ist']:
        captures=read(group+'_capture')
        for r in captures.itertuples():
            if (r.file.startswith('snap/') or r.file in ['ff28.json','mfb28.json','tv28.json','te28.json','fxs28.json']) and (M/r.file).exists():
                files[r.file]=r.observed_utc
    results=[]
    cache=BASE/'extracted'
    cache.mkdir(exist_ok=True)
    for name,time in sorted(files.items()):
        obs=pd.Timestamp(time)
        path=cache/(Path(name).name+'.csv')
        if not path.exists():
            rows=readone(name,obs)
            pd.DataFrame(rows,columns=COLS).to_csv(path,index=False)
    for name in sorted(files):
        q=pd.read_csv(cache/(Path(name).name+'.csv'))
        if len(q):
            results.append(q)
    frames=pd.concat(results,ignore_index=True)
    subset=read('c45/inputs/poll_vintages',True)
    subset=subset[subset.release.isin(EU)&subset.provider.eq('Obeya')].assign(model=np.nan,label='C45 matched',field='expected',ambiguous=False)
    # Existing currency and exact-clock audit from C45.
    frames=pd.concat([frames,subset[COLS]],ignore_index=True)
    frames.time_utc=utc(frames.time_utc)
    frames.observed_utc=utc(frames.observed_utc)
    x=read('events')
    x.time_utc=utc(x.time_utc)
    for k in ['es','fr','de','ea']:
        dates=set(x[x.release.eq(k)].time_utc)
        for cand,label in [('eu_candidate',k),('eu_core_candidate','ec' if k=='ea' else k+'_core')]:
            frames.loc[(frames.release==cand)&frames.time_utc.isin(dates),'release']=label
    frames=frames[~frames.release.str.endswith('candidate')].copy()
    frames['before']=frames.observed_utc.lt(frames.time_utc)&frames.actual.isna()&frames.observed_utc.le(CUT)
    frames['eligible']=frames.before&~frames.ambiguous&frames.provider.isin(POLL)&frames.consensus.notna()
    frames['age_hours']=(frames.time_utc-frames.observed_utc).dt.total_seconds()/3600
    frames=frames.sort_values(['release','time_utc','provider','observed_utc','file'])
    save('A_snapshots',frames,True)
    print('captures',frames.groupby('provider').file.nunique().to_dict(),flush=True)
    return frames,x


if __name__=='__main__':
    collect()
