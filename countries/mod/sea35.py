"""Read domestic macro series from Malaysian SDMX CSV and Indonesian SDDS workbooks."""
import calendar
from urllib.parse import urljoin
from national_series import refs, flat
import csv
import io
import re
from datetime import date, datetime, timedelta
from fiscal_xlsx import rows

def eom(y,m):
    return date(y,m,calendar.monthrange(y,m)[1]).isoformat()

def growth(values,months):
    result={}
    for d,v in values.items():
        k=date.fromisoformat(d);y,m=divmod(k.year*12+k.month-1-months,12);prev=values.get(eom(y,m+1))
        if prev:result[d]=100*(v/prev-1)
    return result

def sg_series(body,table,label,unit):
    import json
    data=json.loads(body)['Data']
    if data['id']!=table or data['frequency']!='Monthly' or data['adjustmentType'] not in ('',None,'Non-seasonally Adjusted'):raise ValueError('Unexpected SingStat table definition')
    match=[r for r in data['row'] if r['rowText']==label and r['uoM']==unit]
    if len(match)!=1:raise ValueError('Expected exactly one SingStat measure')
    out={}
    for col in match[0]['columns']:
        year,month=col['key'].split();v=str(col['value']).replace(',','')
        if re.fullmatch(r'[-+]?\d+(?:\.\d+)?',v):out[eom(int(year),list(calendar.month_abbr).index(month))]=float(v)
    return out

def discover(body,row):
    if row['params'].get('kind')=='my_debt_fx':
        ids={'EXD00_total'} if row['params']['measure']=='gross_external_debt_usd' else {'EXD00_general_government_short_term','EXD00_banks_short_term','EXD00_other_sectors_short_term'};values={}
        for x in csv.DictReader(io.StringIO(body.decode('utf-8-sig'))):
            if (x['MEASURE'],x['FREQ'],x['UNIT_MEASURE'],x['UNIT_MULT'])!=('VALUE','Q','MYR','6') or x['INDICATOR'] not in ids:continue
            t=x['TIME_PERIOD'];values.setdefault(eom(int(t[:4]),3*int(t[-1])),{})[x['INDICATOR']]=float(x['OBS_VALUE'])
        row['_my_debt']={k:sum(v.values()) for k,v in values.items() if v.keys()==ids}
        if not row['_my_debt']:raise ValueError('No Malaysian original-maturity stock')
        return row['params']['fx']
    if row['params'].get('kind')=='th_lfs_employment':
        found=[]
        for li in re.findall(r'<li\b[^>]*>(.*?)</li>',body.decode('utf-8','replace'),re.I|re.S):
            txt=flat(li);m=re.match(r'Excel File\s+([A-Za-z]+)\s*\[\s*\d+\s+[A-Za-z]+\s+(20\d\d)\s*\]',txt,re.I)
            if not m or m[1].title() not in calendar.month_name[1:]:continue
            h=re.search(r'href=["\x27]([^"\x27]+\.xlsx)["\x27]',li,re.I)
            if h:found.append((int(m[2]),list(calendar.month_name).index(m[1].title()),urljoin(row['url'],h[1])))
        if not found:raise ValueError('NSO monthly labour survey workbook not found')
        return max(found)[2]
    if row['params'].get('kind')=='sea_quarter_fx':
        import json
        account=row['params']['measure'];local={}
        if row['params']['country']=='Singapore':
            d=json.loads(body)['Data'];rr={r['seriesNo']:r for r in d['row']}
            if d['id']!='M060171' or d['adjustmentType']!='Non-seasonally Adjusted':raise ValueError('Unexpected Singapore BOP table')
            key='1.1' if account=='current_account' else '1.2.2.2';want='A Current Account Balance' if account=='current_account' else 'Portfolio Investment';src=rr[key]
            if src['rowText']!=want or src['uoM']!='Million Dollars':raise ValueError('Singapore account unit or definition change')
            for entry in src['columns']:
                year,q=entry['key'].split();v=entry['value']
                if re.fullmatch(r'[-+]?\d+(?:\.\d+)?',v):local[eom(int(year),3*int(q[0]))]=float(v)
        else:
            for x in csv.DictReader(io.StringIO(body.decode('utf-8-sig'))):
                if (x['INDICATOR'],x['MEASURE'],x['FREQ'],x['UNIT_MEASURE'],x['UNIT_MULT'])!=('BOP00_3_2','NET','Q','MYR','6'):continue
                t=x['TIME_PERIOD'];local[eom(int(t[:4]),3*int(t[-1]))]=-float(x['OBS_VALUE'])
        if not local:raise ValueError('Empty national balance of payments release')
        row['_local_bop']=local;return row['params']['fx']
    if row['params'].get('kind')=='sg_debt_fx':
        import json
        data=json.loads(body)['Data'];r={k['seriesNo']:k for k in data['row']}
        if data['id']!='M060221' or data['frequency']!='Quarterly':raise ValueError('Expected Singapore external debt quarterly release')
        codes=['1'] if row['params']['measure']=='gross_external_debt_usd' else ['1.2.2.1','1.2.3.1','1.2.4.1'];label='Gross External Debt' if codes==['1'] else 'Short-Term'
        if any(r[c]['rowText']!=label or r[c]['uoM']!='Million Dollars' for c in codes):raise ValueError('Singapore sector/maturity/units changed')
        def columns(r):return {t['key']:float(t['value']) for t in r['columns'] if re.fullmatch(r'[-+]?\d+(?:\.\d+)?',str(t['value']))}
        groups=[columns(r[c]) for c in codes];gov=columns(r['1.2.1']);values={}
        for t in set.intersection(*(set(d) for d in groups)):
            if label=='Short-Term' and gov.get(t)!=0:continue
            y,q=t.split();values[eom(int(y),3*int(q[0]))]=sum(g[t] for g in groups)
        row['_sg_debt']=values
        return row['params']['fx']
    if row['params'].get('kind')=='sg_trade_fx':
        row['_sg_trade_total']=sg_series(body,'M451521','Total All Markets','Million Dollars')
        return row['params']['imports']
    if row['params'].get('kind')=='bi_monetary_first':
        links=[]
        for href,title in refs(body):
            match=re.search(r'Broad Money Development M2\s+([A-Za-z]+)\s+(20\d\d)',title,re.I)
            if match and match[1].title() in calendar.month_name[1:]:links.append((int(match[2]),list(calendar.month_name).index(match[1].title()),urljoin(row['url'],href)))
        if not links:raise ValueError('BI money report list lacks dated release')
        return max(links)[2]
    if row['params'].get('resource_name'):
        import json
        wanted=row['params']['resource_name'];records=json.loads(body)['result']['results']
        match=[resource for dataset in records for resource in dataset['resources'] if resource['name']==wanted]
        if len(match)!=1:raise ValueError('Ambiguous NESDC current release table '+wanted)
        return match[0]['url']
    matches=[]
    for u,label in refs(body):
        m=re.search(r'all tables QGDP\s*([1-4])[- /](20\d\d)\s*\(Download Excel',label,re.I)
        if m:matches.append((int(m[2]),int(m[1]),urljoin(row['url'],u)))
    if not matches:raise ValueError('NESDC quarterly GDP workbook link missing')
    return max(matches)[2]

def discover_second(body,row):
    if row['params'].get('kind')=='sg_trade_fx':
        row['_sg_imports']=sg_series(body,'M451021','Total Merchandise Imports','Thousand Dollars')
        return row['params']['fx']
    if row['params'].get('kind')!='bi_monetary_first':raise ValueError('Unsupported second release')
    paragraphs=[flat(v) for v in re.findall(r'<p\b[^>]*>(.*?)</p>',body.decode('utf-8','replace'),re.I|re.S)]
    p=next(x for x in paragraphs if 'M2' in x and re.search(r'%\s*\(yoy\)',x,re.I))
    monthpattern='('+'|'.join(calendar.month_name[1:])+')';number=r'([-+]?\d+(?:\.\d+)?)%\s*\(yoy\)'
    ref=re.search(r'M2\s+(?:growth\s+|position\s+)?in\s+'+monthpattern+r' (20\d\d)\s+(.+?)'+number,p,re.I)
    if not ref:raise ValueError('Unrecognized BI M2 first-print statement')
    current=eom(int(ref[2]),list(calendar.month_name).index(ref[1].title()));code=row['params']['code'];points={}
    if code=='M2':
        points[current]=float(ref[4]);prev=re.search(r'\b(?:from|following\s+a\s+growth\s+of)\s+'+number+r'\s+in\s+'+monthpattern+r' (20\d\d)',p[ref.end():],re.I)
        if prev:points[eom(int(prev[3]),list(calendar.month_name).index(prev[2].title()))]=float(prev[1])
    elif code=='M1':
        narrow=re.search(r'narrow money\s*\(M1\)\s+(?:at|of|grew by|growing by)\s+'+number,p,re.I)
        if not narrow:raise ValueError('Unrecognized BI M1 first-print statement')
        points[current]=float(narrow[1])
    else:raise ValueError('Unsupported BI money aggregate')
    # Per-row transient state is carried by both A30 production and its capture replay.
    row['_bi_monthly_release']=points
    return row['params']['workbook']

def bsp_table(body):
    tables=[]
    for tr in re.findall(r'<tr\b[^>]*>(.*?)</tr>',body.decode('utf-8','replace'),re.I|re.S):
        cells=[]
        for attrs,txt in re.findall(r'<t[dh]\b([^>]*)>(.*?)</t[dh]>',tr,re.I|re.S):
            span=re.search(r'colspan\s*=\s*[\x22\x27]?(\d+)',attrs,re.I)
            cells.extend([flat(txt).strip()]*(int(span[1]) if span else 1))
        tables.append(cells)
    return tables

def parse(body,row):
    p=row['params'];kind=p['kind'];points={}
    if kind=='bnm':
        selection={k:p[k] for k in ('INDICATOR','UNIT_MEASURE','MEASURE','FREQ','UNIT_MULT')}
        for a in csv.DictReader(io.StringIO(body.decode('utf-8-sig'))):
            if any(a.get(k)!=v for k,v in selection.items()):continue
            t=a['TIME_PERIOD'];v=float(a['OBS_VALUE'])
            if p.get('monthend'):
                dt=date.fromisoformat(t)
                # BNM issues two statements per month, at midmonth and closing business day.
                if dt.day<23:continue
                d=eom(dt.year,dt.month)
            elif 'Q' in t:d=eom(int(t[:4]),int(t[-1])*3)
            else:d=eom(int(t[:4]),int(t[5:7]))
            if d in points:raise ValueError('Duplicate period '+d)
            points[d]=(10000/v if p.get('inverse') else v)*p.get('scale',1)
    elif kind=='bnm_fx':
        required={'ILV01_international_reserves':1,'ILV01_sdrs':-1,'ILV01_imf_reserve_position':-1,'ILV01_gold':-1}
        comp={}
        for a in csv.DictReader(io.StringIO(body.decode('utf-8-sig'))):
            i=a['INDICATOR'];dt=date.fromisoformat(a['TIME_PERIOD'])
            if i in required and a['UNIT_MEASURE']=='USD' and dt.day>=23:
                comp.setdefault(eom(dt.year,dt.month),{})[i]=float(a['OBS_VALUE'])
        points={k:sum(v[i]*w for i,w in required.items())/1e9 for k,v in comp.items() if required.keys()<=v.keys()}
    elif kind=='bsp_bop':
        table=bsp_table(body);idx=next(i for i,r in enumerate(table) if r and r[0]=='Portfolio Investment')
        quarters=next(r for r in reversed(table[:idx]) if any(re.fullmatch(r'Q[1-4]',w) for w in r))
        years=next(r for r in reversed(table[:idx]) if any(re.fullmatch(r'20[0-9]{2}(?: [pr])?',w,re.I) for w in r))
        for i,(q,y) in enumerate(zip(quarters,years)):
            if re.fullmatch(r'Q[1-4]',q) and re.search('20[0-9]{2}',y) and table[idx][i].strip(' -'):
                points[eom(int(y[:4]),int(q[-1])*3)]=float(table[idx][i].replace(',',''))/1000
    elif kind=='nesdc':
        sheet=rows(body,p['sheet'])
        if p['guard'].lower() not in str(sheet[0]).lower():raise ValueError('NESDC table adjustment/price basis changed')
        col=next(k for k,v in sheet[2].items() if v.strip()==p['label'])
        year=None
        for r in sheet[3:]:
            a=r.get('A','');b=r.get('B','')
            if p.get('stacked'):
                m=re.fullmatch(r'(\d{4})(?:[pr]\d*)?',a)
                if m:year=int(m[1]);continue
                q=re.fullmatch(r'Q([1-4])(?:[pr]\d*)?',a)
            else:
                if not a.isdigit():continue
                year=int(a);q=re.fullmatch(r'Q([1-4])(?:[pr]\d*)?',b)
            if year and q and r.get(col):points[eom(year,3*int(q[1]))]=float(r[col])*p.get('scale',1)
    elif kind=='bsp_portfolio':
        sheet=rows(body,'Quarterly')
        if not any('in million US dollars' in r.values() for r in sheet):raise ValueError('Unexpected BSP unit')
        head=next(r for r in sheet if any(re.fullmatch(r'\d{4}Q[1-4]',v) for v in r.values()))
        rr=next(r for r in sheet if r.get('C')=='A.1.G Portfolio Investment')
        for k,t in head.items():
            m=re.fullmatch(r'(\d{4})Q([1-4])',t)
            if m and rr.get(k):points[eom(int(m[1]),int(m[2])*3)]=float(rr[k])/1000
    elif kind=='bsp_forex':
        table=bsp_table(body)
        y=next(r for r in table if sum(bool(re.fullmatch(r'20\d{2}',v)) for v in r)>2)
        mons=next(r for r in table if sum(v in calendar.month_abbr[1:] for v in r)>3)
        selected=[r for r in table if len(r)>3 and (r[1]=='Foreign Investments' or r[1].startswith('Foreign Currency and Deposits'))]
        if len(selected)!=2:raise ValueError('Foreign reserve component labels changed')
        for j,(ye,mo) in enumerate(zip(y,mons)):
            mo=mo.split()[0] if mo.split() else ''
            if ye.isdigit() and mo in calendar.month_abbr[1:]:
                vs=[a[j].replace(',','').strip() for a in selected]
                if all(re.fullmatch(r'-?[\d.]+',v) for v in vs):points[eom(int(ye),list(calendar.month_abbr).index(mo))]=sum(map(float,vs))/1000
    elif kind=='singapore_share':
        import json
        obj=json.loads(body)['Data'];r=obj['row'];wanted={a['rowText'].strip():a for a in r}
        if p['numerator'] not in wanted or p['denominator'] not in wanted:raise ValueError('SingStat geography labels missing')
        def columns(x):
            return {a['key']:float(a['value']) for a in x['columns'] if re.fullmatch(r'[\d.,]+',str(a['value']))}
        nums=columns(wanted[p['numerator']]);dens=columns(wanted[p['denominator']])
        for t in nums.keys() & dens.keys():
            if dens[t]:
                y,m=t.split();points[eom(int(y),list(calendar.month_abbr).index(m))]=100*nums[t]/dens[t]
    elif kind=='nesdc_csv':
        rr=list(csv.reader(io.StringIO(body.decode('utf-8-sig'))))
        if p['guard'].lower() not in rr[0][0].lower() or 'million baht' not in rr[1][0].lower():raise ValueError('NESDC table definition/units changed')
        col=next(i for i,v in enumerate(rr[2]) if v.strip()==p['label'])
        for a in rr[3:]:
            if len(a)>col and a[0].isdigit() and re.fullmatch(r'Q[1-4][pr]?',a[1].strip()) and a[col].strip():
                points[eom(int(a[0]),int(a[1].strip()[1])*3)]=float(a[col].replace(',',''))*p.get('scale',1)
    elif kind=='bsp_money':
        import zipfile
        from xml.etree import ElementTree as ET
        with zipfile.ZipFile(io.BytesIO(body)) as z:
            sheets=[x.get('name') for x in ET.fromstring(z.read('xl/workbook.xml')).iter() if x.tag.endswith('}sheet')]
        tab=rows(body,next(s for s in sheets if re.fullmatch(r'[A-Za-z]+ 20\d\d',s)))
        head=next(r for r in tab if any(re.search(r'[A-Za-z]{3}-\d{2}',v) for v in r.values()))
        r=next(r for r in tab if r.get('C','').startswith(p['label']) and len(r)>3)
        for k,v in head.items():
            m=re.match(r'([A-Za-z]{3})[- ](\d{2,4})',v)
            if m:
                y=int(m[2]);y=y+2000 if y<100 else y;mo=list(calendar.month_abbr).index(m[1])
            elif v.isdigit():
                d=date(1899,12,30)+timedelta(days=int(v));y,mo=d.year,d.month
            else:continue
            if re.fullmatch(r'-?[\d.]+',r.get(k,'')):points[eom(y,mo)]=float(r[k])
    elif kind=='bsp_debt':
        tab=bsp_table(body)
        head=next(r for r in tab if sum(bool(re.fullmatch('20[0-9]{2}',v)) for v in r)>4)
        idx=tab.index(head);months=tab[idx-1];rr=next(r for r in tab if r and r[0]==p['label'])
        for k,t in enumerate(head):
            if not re.fullmatch('20[0-9]{2}',t) or not re.fullmatch(r'[\d.,]+',rr[k]):continue
            mo=months[k].split()[0] if months[k].split() else 'Dec'
            if mo in list(calendar.month_abbr):points[eom(int(t),list(calendar.month_abbr).index(mo))]=float(rr[k].replace(',',''))*1e6
    elif kind=='th_lfs_employment':
        from xml.etree import ElementTree as ET
        from zipfile import ZipFile
        with ZipFile(io.BytesIO(body)) as z:
            sheets=[node.get('name') for node in ET.fromstring(z.read('xl/workbook.xml')).iter() if node.tag.endswith('}sheet')]
        sh=next(x for x in sheets if x.startswith('T1_') and 'ช-ญ' in x);tab=rows(body,sh)
        if not any(r.get('C')=='ผู้มีงานทำ' for r in tab) or not any('000' in r.get('C','') for r in tab):raise ValueError('NSO employment unit or column changed')
        months='ม.ค. ก.พ. มี.ค. เม.ย. พ.ค. มิ.ย. ก.ค. ส.ค. ก.ย. ต.ค. พ.ย. ธ.ค.'.split();level={}
        for r in tab:
            a=r.get('A','').strip()
            if re.fullmatch(r'25\d{2}',a):year=int(a)-543
            elif a in months and r.get('C','') and re.fullmatch(r'\d+(?:\.\d+)?',r['C']):level[eom(year,months.index(a)+1)]=float(r['C'])*1000
        for d,value in level.items():
            dt=date.fromisoformat(d);y,mo=divmod(dt.year*12+dt.month-2,12);prior=eom(y,mo+1)
            if prior in level:points[d]=value-level[prior]
    elif kind=='thai_port':
        table=bsp_table(body);head=next(r for r in table if sum(bool(re.match(r'Q[1-4]/20\d\d',v)) for v in r)>3)
        line=next(r for r in table if len(r)>2 and r[1]=='2. Portfolio investment')
        for t,val in zip(head,line):
            qm=re.match(r'Q([1-4])/(20\d\d)',t)
            if qm and re.fullmatch(r'-?[\d,]+(?:\.\d+)?',val):points[eom(int(qm[2]),int(qm[1])*3)]=float(val.replace(',',''))/1000
    elif kind=='thai_cpi':
        # TPSO national headline, all items; first 12 month columns follow the Buddhist calendar year.
        tab=rows(body,'Index (ของเดือน)')
        if 'ประเทศไทย' not in tab[0].get('A',''):raise ValueError('Expected total Thailand CPI')
        header=next(r for r in tab if r.get('A')=='หมวด' and r.get('C')=='ปี')
        columns=[k for k in header if k not in ('A','B','C')][:12]
        if len(columns)!=12:raise ValueError('TPSO twelve calendar months missing')
        for r in tab:
            if r.get('A')!='รวมทุกรายการ' or not r.get('C','').isdigit():continue
            for month,k in enumerate(columns,1):
                value=r.get(k,'')
                if re.fullmatch(r'[-+]?\d+(?:\.\d+)?',value) and float(value)>0:points[eom(int(r['C'])-543,month)]=float(value)
    elif kind=='bi_cpi':
        year=None
        for r in rows(body,'Consumer Price Index'):
            t=r.get('D','').strip()
            m=re.match(r'(\d{4}).*\((\d{4})\s*=\s*100',t)
            if m:
                year=int(m[1])
                # Only derive changes between comparable index bases.
                if locals().get('prevbase') != m[2]:series={}
                prevbase=m[2]
            elif year and t in calendar.month_name[1:] and r.get('E'):
                series[eom(year,list(calendar.month_name).index(t))]=float(r['E'])
                points.update(growth(series,12))
    elif kind=='bps_yoy':
        # The BPS response includes the complete static HTML table as an escaped JSON string.
        data=body.decode('utf-8').replace(r'\u003c','<').replace(r'\u003e','>').replace(r'\"','"').replace(r'\n',' ').replace(r'\u0026','&')
        tab=bsp_table(data.encode('utf-8'))
        if not any('Nasional Tahunan (Y-on-Y)' in str(r) for r in tab):raise ValueError('Expected Indonesian national annual inflation table')
        head=next(r for r in tab if r and r[0]=='Bulan' and any(x.isdigit() for x in r[1:]))
        months='Januari Februari Maret April Mei Juni Juli Agustus September Oktober November Desember'.split()
        for r in tab:
            if r and r[0] in months:
                for k,v in enumerate(r[1:],1):
                    if k<len(head) and head[k].isdigit() and re.fullmatch(r'[-+]?\d+(?:[,.]\d+)?',v):points[eom(int(head[k]),months.index(r[0])+1)]=float(v.replace(',','.'))
    elif kind=='my_debt_fx':
        quotes={};debt=row['_my_debt']
        for x in csv.DictReader(io.StringIO(body.decode('utf-8-sig'))):
            if x['rate_type']!='middle' or not x['USD']:continue
            dt=date.fromisoformat(x['date'])
            if dt.month%3:continue
            q=eom(dt.year,dt.month)
            if dt.day>=23 and (q not in quotes or dt>quotes[q][0]):quotes[q]=(dt,float(x['USD']))
        points={d:v*1e6/quotes[d][1] for d,v in debt.items() if d in quotes and quotes[d][1]>0}
        if not points or max(points)!=max(debt):raise ValueError('Latest Malaysian quarter-end FX quote is missing')
    elif kind=='sea_quarter_fx':
        import statistics
        local=row['_local_bop'];groups={};months={}
        if p['country']=='Singapore':
            data=sg_series(body,'M700051','US Dollar','Singapore Dollar Per US Dollar').items()
        else:
            data=((r['date'],float(r['USD'])) for r in csv.DictReader(io.StringIO(body.decode('utf-8-sig'))) if r['rate_type']=='middle' and r['USD'])
        for key,value in data:
            dt=date.fromisoformat(key);q=eom(dt.year,3*((dt.month-1)//3+1));groups.setdefault(q,[]).append(value);months.setdefault(q,set()).add(dt.month)
        for d,v in local.items():
            if len(months.get(d,set()))==3:points[d]=v/statistics.mean(groups[d])/1000
        if not points or max(points)!=max(local):raise ValueError('Missing quarterly FX observations for current BOP period')
    elif kind=='sg_debt_fx':
        fx=sg_series(body,'M700041','US Dollar','Singapore Dollar Per US Dollar');debt=row['_sg_debt']
        if max(fx)<max(debt):raise ValueError('MAS EOP rate missing for Singapore debt release')
        points={d:debt[d]*1e6/fx[d] for d in fx.keys()&debt.keys() if fx[d]>0}
    elif kind=='sg_trade_fx':
        fx=sg_series(body,'M700051','US Dollar','Singapore Dollar Per US Dollar');total=row['_sg_trade_total'];imports=row['_sg_imports'];multiple=1 if p['measure']=='trade_balance' else 0
        if max(total)!=max(imports) or max(fx)<max(total):raise ValueError('Incomplete matched Singapore trade/FX release')
        points={d:(1000*total[d]-multiple*imports[d])/fx[d]/1e6 for d in total.keys()&imports.keys()&fx.keys() if fx[d]>0}
    elif kind=='bi_monetary_first':
        import asialiq
        points=dict(asialiq.parse(body,{'params':{'feed':'bi','code':p['code'],'yoy':True}}));latest=max(points);release=row['_bi_monthly_release']
        checkpoint=date.fromisoformat(latest);next_y,next_m=divmod(checkpoint.year*12+checkpoint.month,12);next_month=eom(next_y,next_m+1)
        fresh=sorted(d for d in release if d>latest)
        if fresh and fresh[0]!=next_month:raise ValueError('Gap between BI survey and first-release report')
        if max(release)>=latest:points.update(release)
    elif kind=='bi_gdp_detail':
        tab=rows(body,p['sheet']);real='Constant' in p['sheet'];guard='Constant 2010 Price' if real else 'Current Price'
        if guard not in tab[1]['A']:raise ValueError('Indonesian national accounts price basis changed')
        yy,qq=tab[2],tab[4];selected=[next(r for r in tab if r.get('B')==label) for label in p['labels']];roman=['I','II','III','IV']
        for col,quarter in qq.items():
            y=re.match(r'(20\d{2})',yy.get(col,''))
            if y:year=int(y[1])
            if quarter in roman and all(r.get(col,'').strip() for r in selected):points[eom(year,3*(roman.index(quarter)+1))]=sum(float(r[col]) for r in selected)*p['scale']
    elif kind=='bi_gdp':
        tab=rows(body,'3. GDP - Constant Prices')
        if '2010 CONSTANT PRICES' not in tab[0]['A']:raise ValueError('Indonesian GDP base changed')
        years,quarters=tab[2:4];se=next(r for r in tab if r.get('B')=='GROSS DOMESTIC PRODUCT');roman=['I','II','III','IV']
        for c,t in quarters.items():
            y=re.match(r'(20\d{2})',years.get(c,''))
            if y:year=int(y[1])
            if t in roman and se.get(c,'').strip():points[eom(year,3*(roman.index(t)+1))]=float(se[c])
    elif kind=='bi_short_quarter':
        tab=rows(body,p['sheet']);years=next(i for i,r in enumerate(tab) if sum(bool(re.fullmatch(r'20\d\d',v)) for v in r.values())>2)
        y,q=tab[years:years+2];sector=[r for r in tab if r.get('D')=='Short-term']
        if {r.get('C') for r in sector}!={'I.1.','II.1.','III.1.','IV.1.'}:raise ValueError('BI original-maturity sector coverage changed')
        for col,quarter in q.items():
            if y.get(col,'').isdigit():year=int(y[col])
            if not re.fullmatch(r'Q[1-4][* ]*',quarter):continue
            subset=[r.get(col,'') for r in sector]
            if all(v=='-' or re.fullmatch(r'\d+(?:\.\d+)?',v) for v in subset):points[eom(year,3*int(quarter[1]))]=sum(float(v) for v in subset if v!='-')*1e6
    elif kind=='bi_quarter':
        table=rows(body,p['sheet']);ys=next(i for i,r in enumerate(table) if sum(bool(re.fullmatch(r'20\d\d',v)) for v in r.values())>2)
        yr,qt=table[ys],table[ys+1]
        selected=[r for r in table[ys+2:] if any(r.get(k,'').strip()==p['label'] for k in p['label_cols'])]
        if len(selected)!=1:raise ValueError('BI table label not unique')
        for c,q in qt.items():
            if yr.get(c,'').isdigit():year=int(yr[c])
            if re.fullmatch(r'Q[1-4][* ]*',q) and selected[0].get(c,'') not in ('','-'):
                points[eom(year,3*int(q[1]))]=float(selected[0][c])*p['scale']
        if p['sheet']=='External Debt 2006-NOW' and p['label']=='GROSS EXTERNAL DEBT':
            legacy=rows(body,'External  Debt 2003-2005')
            head=next(i for i,r in enumerate(legacy) if sum(bool(re.fullmatch(r'20\d\d',v)) for v in r.values())>2)
            years,quarters=legacy[head:head+2]
            total=next(r for r in legacy if r.get('B','').startswith('TOTAL GROSS EXTERNAL DEBT'))
            for col,q in quarters.items():
                if years.get(col,'').isdigit():year=int(years[col])
                if re.fullmatch(r'Q[1-4]',q) and re.fullmatch(r'\d+(?:\.\d+)?',total.get(col,'')):
                    d=eom(year,3*int(q[1]))
                    if d in points:raise ValueError('Overlapping historical national external-debt definitions')
                    points[d]=float(total[col])*p['scale']
    else:raise ValueError(kind)
    if p.get('growth'):points=growth(points,p['growth'])
    return sorted(points.items())
