"""Readers for public daily curves, fixings and BIS triennial observations."""
import csv
import datetime as dt
import io
import json
from functools import lru_cache
import markets
import domestic
from us_peers import sheet_rows

@lru_cache(maxsize=2)
def workbook(body):
    return list(sheet_rows(body, 'Data'))

def excel_dates(rows,col):
    return sorted(((dt.date(1899,12,30)+dt.timedelta(days=int(r['A']))).isoformat(),float(r[col])) for r in rows if r.get('A','').isdigit() and markets.number(r.get(col)) is not None)

def parse(body,row):
    p=row['params']
    kind=p['kind']
    if kind=='cfwd':
        curve=json.loads(body)['data']
        if curve['curveType']!=p['pair']:raise ValueError('CFETS currency pair mismatch')
        row=next(r for r in curve['voArray'] if r['tenor']=='3M')
        date=dt.date.fromisoformat(curve['showDateCN'])
        value_date=dt.date.fromisoformat(row['valueDate'])
        if not 75<=(value_date-date).days<=115:raise ValueError('CFETS 3M value date is inconsistent')
        return [(date.isoformat(),float(row['points']))]
    if kind=='buba':
        import re
        return sorted((r[0],float(r[1])) for r in csv.reader(io.StringIO(body.decode('utf-8-sig'))) if len(r)>1 and re.fullmatch(r'20\d{2}-\d{2}-\d{2}|19\d{2}-\d{2}-\d{2}',r[0]) and markets.number(r[1]) is not None)
    if kind=='bundslope':
        short=p['_bunds']
        return [(d,round((v-short[d])*100,6)) for d,v in parse(body,{'params':{'kind':'buba'}}) if d in short]
    if kind in ('ukpath','asx'):
        return forward_path(body,p)
    if kind=='brptax':
        return sorted((r['dataHoraCotacao'][:10],float(r['cotacaoVenda'])) for r in json.loads(body)['value'] if r.get('cotacaoVenda') is not None)
    if kind=='jpnfx':
        import re
        text=markets.clean_html(body.decode())
        m=re.search(r'for the period from .{6,55}? through ([A-Za-z]+ \d{1,2}, 20\d{2}).{0,20}?[¥￥]\s*([\d,.]+)(?:\s*(trillion|billion|million))?',text,re.I)
        if not m:raise ValueError('MOF intervention figure not found')
        v=float(m[2].replace(',',''))*{None:1.,'trillion':1e12,'billion':1e9,'million':1e6}[m[3].lower() if m[3] else None]/1e9
        return [(dt.datetime.strptime(m[1],'%B %d, %Y').date().isoformat(),v)]
    if kind=='adbcurve':
        import re,xml.etree.ElementTree as ET
        xml=ET.fromstring(body);column=next(c for c in xml.findall('head/column') if 'Latest' in (c.text or ''))
        date=re.search(r'20\d\d-\d\d-\d\d',column.text)[0]
        return sorted((date,float(x.findall('cell')[1].text)) for x in xml.findall('row') if x.findtext('cell').strip()==p['tenor'] and markets.number(x.findall('cell')[1].text) is not None)
    if kind=='spread':
        left=dict(parse(body,{**row,'params':p['long']}))
        right=dict(parse(body,{**row,'params':p['short']}))
        return sorted((d,round((v-right[d])*100,6)) for d,v in left.items() if d in right)
    if kind=='nzfile':
        rows=workbook(body)
        header=next(r for r in rows[:10] if p['series'] in r.values())
        col=next(k for k,v in header.items() if v==p['series'])
        out=[]
        for r in rows:
            if r.get('A','').isdigit() and markets.number(r.get(col)) is not None:
                d=dt.date(1899,12,30)+dt.timedelta(days=int(r['A']))
                out.append((d.isoformat(),float(r[col])))
        return sorted(out)
    if kind=='turn':
        rows=csv.DictReader(io.StringIO(body.decode()))
        return sorted((r['TIME_PERIOD']+'-04-30',float(r['OBS_VALUE'])) for r in rows if r['DER_REP_CTY']==p['country'] and markets.number(r.get('OBS_VALUE')) is not None and r['UNIT_MULT']=='6')
    if kind=='sofr':
        return sorted((r['effectiveDate'],float(r['percentRate'])) for r in json.loads(body)['refRates'] if r.get('type')=='SOFR' and r['percentRate'] is not None)
    if kind=='boe':
        import zipfile
        with zipfile.ZipFile(io.BytesIO(body)) as z:
            member=next(x for x in z.namelist() if x.startswith(p['prefix']) and x.endswith('.xlsx'))
            rows=list(sheet_rows(z.read(member),'4. spot curve'))
        head=next(r for r in rows if r.get('A')=='years:')
        col=next(c for c,v in head.items() if v==str(p['maturity']))
        return excel_dates(rows,col)
    if kind=='abwork':
        rows=list(sheet_rows(body,p.get('sheet','Data')))
        h=next(r for r in rows[:12] if p['series'] in r.values())
        col=next(k for k,v in h.items() if v==p['series'])
        return excel_dates(rows,col)
    if kind=='wbq':
        out=[]
        for x in json.loads(body)[1]:
            if x['country']['id']==p['iso'] and x.get('value') is not None:
                y,q=x['date'].split('Q')
                out.append((markets.month_end(y+'-'+str(3*int(q)).zfill(2)),float(x['value'])))
        return sorted(out)
    if kind=='cfets':
        import xml.etree.ElementTree as E
        x=E.fromstring(body)
        days={r.get('xid'):dt.datetime.strptime(r.text.strip(),'%d %b %Y').date().isoformat() for r in x.findall('xaxis/value')}
        return sorted((days[r.get('xid')],float(r.text)) for r in x.findall('graphs/graph/value') if r.get('xid') in days and markets.number(r.text) is not None)
    if kind=='nse':
        return sorted((dt.datetime.strptime(r['Index Date'],'%d-%m-%Y').date().isoformat(),float(r[p['col']])) for r in csv.DictReader(io.StringIO(body.decode('utf-8-sig'))) if r['Index Name']==p['name'] and markets.number(r.get(p['col'])) is not None)
    if kind=='cboe':
        return sorted((dt.datetime.strptime(r['DATE'],'%m/%d/%Y').date().isoformat(),float(r['CLOSE'])) for r in csv.DictReader(io.StringIO(body.decode())) if markets.number(r.get('CLOSE')) is not None)
    if kind=='brfix':
        return sorted((dt.datetime.strptime(r['data'],'%d/%m/%Y').date().isoformat(),float(r['valor'])) for r in json.loads(body) if markets.number(r.get('valor')) is not None)
    if kind=='abo':
        s=body.decode('utf-8-sig');s=s[s.index('Economy,Date,'):]
        return sorted((r['Date'],float(r[p['col']])) for r in csv.DictReader(io.StringIO(s)) if r['Economy']==p['code'] and markets.number(r.get(p['col'])) is not None)
    if kind=='thor':
        import re
        rows=list(markets.table_rows(body.decode()));dates=next(r for r in rows if len(r)>2 and re.fullmatch(r'\d{2} [A-Z]{3} \d{4}',r[2]))
        rates=next(r for r in rows if r[1:2]==['THOR'])
        return sorted((dt.datetime.strptime(d,'%d %b %Y').date().isoformat(),float(v)) for d,v in zip(dates[2:],rates[2:]) if markets.number(v) is not None)
    return markets.parse(body,row)

def discover(body,row):
    """NSE brand archive's latest dated CSV link and ADB's current-year export."""
    import re
    import urllib.parse as url
    p=row['params']
    if p['kind']=='bundslope':
        p['_bunds']=dict(parse(body,{'params':{'kind':'buba'}}))
        return p['detail']
    if p['kind'] in ('ukpath','asx'):
        p['_meeting_dates']=decision_dates(body,row['country'])
        return p['detail']
    if p['kind']=='jpnfx':
        matches=re.findall(r'href="([^"]*20\d{6}e.html)"',body.decode())
        latest=max(matches,key=lambda x:re.search(r'(20\d{6})e.html',x)[1])
        return url.urljoin(row['url'],latest)
    if p['kind']=='nse':
        paths=re.findall(r'href="([^"]+/ind_close_all_\d{8}\.csv)"',body.decode(),re.I)
        newest=max(paths,key=lambda s:dt.datetime.strptime(re.search(r'(\d{8})\.csv',s)[1],'%d%m%Y'))
        return url.urljoin(row['url'],newest)
    if p['kind']=='abo':
        # Selection changes at year-end as the publisher enables its new calendar year.
        years=sorted({int(x) for x in re.findall(r'name="chk-years"[^>]*value="(20\d{2})"',body.decode())})
        if not years:
            years=sorted({int(x) for x in re.findall(r'value="(20\d{2})"[^>]*type="checkbox"',body.decode())})
        if not years:raise ValueError('No available calendar years in ADB discovery page')
        recent=[str(y) for y in years if y>=2016]
        query={'code':'Foreign_Holdings','economies':'CN^ID^JP^KR^MY^PH^TH','years':'^'.join(recent),'frequency':'Quarterly','add_opts':'','frequency_switch':''}
        return url.urljoin(row['url'],'../downloads/standard_download_csv.php?')+'?'+url.urlencode(query)
    raise ValueError('Unsupported discovery type')

def decision_dates(body,country):
    import re
    raw=body.decode()
    found=[]
    if country=='Australia':
        for tab in re.findall(r'<table\b[^>]*>(.*?)</table>',raw,flags=re.I|re.S):
            year=re.search(r'Board meeting schedule (20\d\d)',markets.clean_html(tab))
            if not year:continue
            for r in markets.table_rows(tab):
                if len(r)>1:
                    d=re.search(r'(\d{1,2}) ([A-Za-z]+)$',r[1])
                    if d:found.append(dt.date.fromisoformat(markets.parse_day(year[1],d[2],d[1])))
    else:
        parts=re.split(r'(20\d\d) (?:confirmed|provisional) dates',markets.clean_html(raw),flags=re.I)
        for i in range(1,len(parts),2):
            for day,month in re.findall(r'\b(?:Monday|Tuesday|Wednesday|Thursday|Friday) (\d+) ([A-Za-z]+)',parts[i+1]):
                found.append(dt.date.fromisoformat(markets.parse_day(parts[i],month,day)))
    return sorted(set(found))

def forward_path(body,p):
    import bisect
    import calendar
    import math
    import zipfile
    meetings=p['_meeting_dates']
    n=p['meeting']-1
    if p['kind']=='asx':
        data=json.loads(body);asof=dt.date.fromisoformat(data['Crnt_Stlmnt_Dt'])
        rates={dt.datetime.strptime(r['Expiry_Month'],'%b-%y').date().replace(day=1):float(r['Implied_Yield']) for r in data['months']}
        future=[x for x in meetings if x>asof]
        previous=float(data['RBA_Trgt_Cash_Rate'])
        for i,meeting in enumerate(future[:n+1]):
            month=meeting.replace(day=1);lastmonth=(month-dt.timedelta(days=1)).replace(day=1)
            # Entire preceding non-meeting month gives the prevailing implied interbank rate.
            if lastmonth>asof and all(x.replace(day=1)!=lastmonth for x in future):
                previous=rates[lastmonth]
            days=calendar.monthrange(month.year,month.month)[1]
            # Decision takes effect the following day. Cash futures settle on a calendar-day average.
            if i or month==asof.replace(day=1) or lastmonth<=asof:
                if i==0 and lastmonth==asof.replace(day=1) and all(x.replace(day=1)!=lastmonth for x in meetings):
                    previous=rates[lastmonth]
            previous=(days*rates[month]-meeting.day*previous)/(days-meeting.day)
        if len(future)<=n:raise ValueError('Insufficient published RBA meeting dates')
        return [(asof.isoformat(),round(previous,6))]
    with zipfile.ZipFile(io.BytesIO(body)) as z:
        name=next(x for x in z.namelist() if x.startswith('OIS ') and x.endswith('.xlsx'))
        rows=list(sheet_rows(z.read(name),'3. spot, short end'))
    header=next(r for r in rows if r.get('A')=='years:')
    out=[]
    for r in rows:
        if not r.get('A','').isdigit():continue
        asof=dt.date(1899,12,30)+dt.timedelta(days=int(r['A']))
        future=[d for d in meetings if d>asof]
        if len(future)<=n+1:continue
        obs=[(0.,0.)]+sorted((float(y),float(y)*float(r[k])/100) for k,y in header.items() if k!='A' and markets.number(r.get(k)) is not None)
        times=[v[0] for v in obs]
        def ld(d):
            t=(d-asof).days/365
            hi=bisect.bisect_left(times,t)
            if hi==0 or hi==len(obs):raise ValueError('Meeting outside published BoE short OIS curve')
            t0,x0=obs[hi-1];t1,x1=obs[hi]
            return x0+(x1-x0)*(t-t0)/(t1-t0)
        a,b=future[n:n+2];implied=100*(ld(b)-ld(a))*365/(b-a).days
        out.append((asof.isoformat(),round(implied,6)))
    return sorted(out)
