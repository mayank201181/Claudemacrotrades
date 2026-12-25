"""National monetary and national-accounts series from the Philippines, Indonesia, Malaysia, Singapore and Thailand."""
import calendar
import csv
import io
import json
import re
import zipfile
from bisect import bisect_right
from datetime import date, datetime, timedelta, timezone
from xml.etree import ElementTree as ET

from asialiq import parse as liquid_parse
from fiscal_xlsx import rows
from sea35 import bsp_table
from sea_botfull import ReportForm


def monthend(y,m):
    return date(y,m,calendar.monthrange(y,m)[1]).isoformat()


def month(s):
    try:
        if re.fullmatch(r'\d{5}(?:\.0+)?',s):
            d=date(1899,12,30)+timedelta(days=int(float(s)))
            return monthend(d.year,d.month)
        m=re.match(r'^([A-Za-z]{3,9})[- ](\d{2}|\d{4})(?:\s|$)',s)
        if m:
            y=int(m[2])
            return monthend(y if y>=100 else 2000+y,list(calendar.month_abbr).index(m[1][:3].title()))
    except (ValueError,OverflowError):pass
    return None


def bspsheet(body,p):
    with zipfile.ZipFile(io.BytesIO(body)) as z:
        names=[s.get('name') for s in ET.fromstring(z.read('xl/workbook.xml')).findall('.//{*}sheet')]
    if len(names)!=1:raise ValueError('BSP workbook has multiple worksheets')
    sheet=rows(body,names[0])
    if not any('million philippine pesos' in ' '.join(r.values()).lower() for r in sheet[:5]):
        raise ValueError('BSP currency unit changed')
    headers=next(r for r in sheet[:10] if sum(month(v) is not None for v in r.values())>=12)
    matches=[r for r in sheet if re.fullmatch(p['label'],next(iter(r.values())),flags=re.I) and len(r)>12]
    # The release contains stocks, twelve-month changes in stocks, and finally annual rates.
    if len(matches)<2:raise ValueError('BSP level and published annual rate blocks not found')
    selected=matches[-1] if p['measure']=='rate' else matches[0]
    values={}
    for col,period in headers.items():
        t=month(period)
        if t:
            try:values[t]=float(selected[col].replace(',',''))
            except (KeyError,ValueError):pass
    return values


def nominal(body,p):
    if p['feed']=='th-gdp':
        table=list(csv.reader(io.StringIO(body.decode('utf-8-sig'))))
        if 'at current market prices (original)' not in table[0][0] or 'Million Baht' not in table[1][0]:raise ValueError('Unexpected NESDC price basis or unit')
        idx=next(i for i,name in enumerate(table[2]) if re.fullmatch(r'\(\d+\) Gross domestic product',name.strip(),re.I))
        out={}
        for row in table[3:]:
            if len(row)>idx and re.fullmatch(r'\d{4}[rp]?\d?',row[0].strip(),re.I) and re.fullmatch(r'Q[1-4](?:r|p1?)?',row[1].strip(),re.I):
                out[monthend(int(row[0][:4]),3*int(row[1][1]))]=float(row[idx].replace(',',''))
        return out
    if p['feed']=='psa-gdp':
        header,record=list(csv.reader(io.StringIO(body.decode('utf-8-sig'))))
        if 'Gross Domestic Product' not in record[0]:raise ValueError('Unexpected PSA GDP measure')
        out={}
        for label,v in zip(header[1:],record[1:]):
            m=re.fullmatch(r'At Current Prices (\d{4}) Q([1-4])',label)
            if m and v not in ('','.','..'):out[monthend(int(m[1]),int(m[2])*3)]=float(v)
        if len(out)<40:raise ValueError('Incomplete Philippine GDP response')
        return out
    if p['feed']=='sg-gdp':
        row=next(x for x in json.loads(body)['Data']['row'] if x['rowText']=='GDP At Current Market Prices')
        return {monthend(int(v['key'][:4]),3*int(v['key'][-2])):float(v['value']) for v in row['columns'] if re.fullmatch(r'\d{4} [1-4]Q',v['key']) and v['value'] not in ('','na')}
    if p['feed']=='my-gdp':
        return {monthend(int(v['date'][:4]),int(v['date'][5:7])+2):float(v['value']) for v in csv.DictReader(io.StringIO(body.decode('utf-8-sig'))) if v['series']=='abs'}
    tab=rows(body,'1. GDP - Current Prices')
    categories=next(i for i,v in enumerate(tab) if v.get('B')=='INDUSTRIAL ORIGIN')
    years=tab[categories];quarters=tab[categories+1];line=next(v for v in tab if v.get('B')=='GROSS DOMESTIC PRODUCT')
    out={};year=None
    for col,q in quarters.items():
        if col in years and re.fullmatch(r'\d{4}(?:\*+)?',years[col]):year=int(years[col][:4])
        if year and q in ('I','II','III','IV') and col in line:
            out[monthend(year,3*('I','II','III','IV').index(q)+3)]=float(line[col])
    return out


def yoy(points,breaks=()):
    out={}
    for d,value in points.items():
        old=monthend(int(d[:4])-1,int(d[5:7]))
        if old in points and points[old] and not any(old[:7]<b<=d[:7] for b in breaks):
            out[d]=100*(value/points[old]-1)
    return out


def thai_submission(body,url):
    page=body.decode('utf-8','replace')
    form=ReportForm();form.feed(page)
    dest,fields=form.submission(url)
    bounds=re.search(r'\(\s*([A-Za-z]{3}) ((?:19|20)\d\d)\s*-\s*[A-Za-z]{3} (?:19|20)\d\d\s*\)',page)
    if bounds:
        monthno=list(calendar.month_abbr).index(bounds[1].title())
        fields['drpFromMonth']=next(val for val,_ in form.options['drpFromMonth'] if val[4:6]==f'{monthno:02d}')
        fields['drpFromYear']=next(val for val,_ in form.options['drpFromYear'] if val.startswith(bounds[2]))
    return dest,fields


def thaifull(body,row):
    # The existing BoT reader already implements the publisher's public date-range form.
    from pub35_aux import request
    url,fields=thai_submission(body,row['url'])
    return thairows(request('POST',url,data=fields,form=lambda page:thai_submission(page,row['url'])),row['params']['label'])


def thairows(body,label):
    tab=bsp_table(body);header=next(r for r in tab if sum(bool(re.match(r'[A-Za-z]{3}[ /](?:19|20)\d\d',v)) for v in r)>2)
    target=next(r for r in tab if len(r)>2 and r[1].strip()==label)
    out={}
    for t,v in zip(header,target):
        m=re.match(r'([A-Za-z]{3})[ /]((?:19|20)\d\d)',t)
        if m and re.fullmatch(r'-?[\d,]+(?:\.\d+)?',v):
            out[monthend(int(m[2]),list(calendar.month_abbr).index(m[1].title()))]=float(v.replace(',',''))
    return out


def bnm_chart(body,p):
    script=re.search(r'<script\b[^>]*\bid=["\']'+re.escape(p['script'])+r'["\'][^>]*>(.*?)</script>',body.decode('utf-8'),re.S)
    if script is None:raise ValueError('BNM release chart is missing')
    chart=json.loads(script[1]);out={}
    for epoch,value in zip(chart['x'],chart[p['measure']][p['code']]):
        if value is not None:
            period=datetime.fromtimestamp(epoch/1000,timezone.utc)
            out[monthend(period.year,period.month)]=float(value)
    return out


def parse(body,row):
    p=row['params'];feed=p['feed']
    if feed=='my-chart':data=bnm_chart(body,p)
    elif feed=='bsp':data=bspsheet(body,p)
    elif feed=='bsp-biff':data=bsp_biff(body,p)
    elif feed=='bi-seki':data=seki(body,p)
    elif feed.endswith('-gdp'):data=nominal(body,p)
    elif feed=='thai-form':data=thaifull(body,row)
    elif feed=='thai-dcs':data=thai_dcs(body,row)
    elif feed=='bnm-fortnight':
        table=csv.DictReader(io.StringIO(body.decode('utf-8-sig')))
        data={date.fromisoformat(rec['date']).isoformat():float(rec['value']) for rec in table if rec['item']==p['code'] and rec['item_level']=='0'}
    elif feed=='sg-linked':
        from pub35_aux import request
        # MAS discontinued the DBU basis in June 2021. Do not calculate a rate across the change.
        args={'params':{'code':p['code'],'feed':'singstat'}}
        old=dict(liquid_parse(request('GET',p['previous_url']),args));new=dict(liquid_parse(body,args))
        if any(d>='2021-07' for d in old) or any(d<'2021-07' for d in new):raise ValueError('Historical regime changed')
        data={**old,**new}
    else:
        data=dict(liquid_parse(body,{'params':{**p,'yoy':False}}))
    if p.get('fortnight_yoy'):
        dated=data;data={}
        keys={(d[:7],int(d[-2:])<20):d for d in dated}
        if len(keys)!=len(dated):raise ValueError('BNM changed its reporting frequency')
        for d,v in dated.items():
            old=keys.get((str(int(d[:4])-1)+d[4:7],int(d[-2:])<20))
            if old and dated[old]:data[d]=100*(v/dated[old]-1)
    elif p.get('yoy'):data=yoy(data,p.get('a46',{}).get('breaks',[]))
    if not data:raise ValueError('National reader returned no observations')
    scale=p.get("emit_scale",1)
    return sorted((d,v*scale) for d,v in data.items())


def discover(body,row):
    from sea35 import discover as national_discover
    return national_discover(body,row)


def bsp_biff(body,p):
    from a46_biff import sheets
    result={}
    for name,grid in sheets(body).items():
        text=' '.join(str(v) for (r,c),v in grid.items() if r in (0,1,2) and c<=3)
        if p['code']=='assets':
            if 'BSP: Assets and Liabilities' not in text or 'in billion Philippine pesos' not in text:raise ValueError('BSP balance sheet changed')
            ref=next(r for (r,c),v in grid.items() if c==0 and v=='Total Assets')
            header=3;ref+=int(p['measure']=='rate')
            if p['measure']=='rate' and grid.get((ref,2))!='Year-on-year change (%)':raise ValueError('Annual growth heading changed')
        else:
            if 'Universal and Commercial Banks' not in text or 'million Philippine pesos' not in text:raise ValueError('BSP loan scope or unit changed')
            contributions=sorted(r for (r,c),v in grid.items() if c==2 and isinstance(v,str) and v.startswith('B. For Consumer Loans'))
            if len(contributions)<2:raise ValueError('BSP household columns missing')
            ref=contributions[int(p['measure']=='rate')];header=4
        for (r,c),v in grid.items():
            if r!=ref or not isinstance(v,(int,float)):continue
            d=month(str(grid.get((header,c),'')).strip())
            if d:result[d]=float(v)
    return result


def seki(body,p):
    from a46_biff import sheets
    months={label.lower():i for i,label in enumerate(calendar.month_abbr) if i}
    months.update(ags=8,agu=8,okt=10,des=12,mei=5)
    out={}
    for name,grid in sheets(body).items():
        matched=[r for (r,c),v in grid.items() if isinstance(v,str) and v.strip().lower()==p['label'].lower()]
        if not matched:continue
        if len(matched)!=1:raise ValueError('Ambiguous BI national series in '+name)
        target=matched[0]
        dates=next((i for i in range(target) if sum(isinstance(v,str) and v.strip().lower().startswith('jan') for (r,c),v in grid.items() if r==i)>=1 and sum(isinstance(v,str) and v.strip().lower()[:3] in months for (r,c),v in grid.items() if r==i)>=5),None)
        if dates is None:continue
        year=None;previous_month=None
        for col in sorted(c for (r,c) in grid if r==dates):
            monthlabel=str(grid[(dates,col)]).strip().lower()[:3]
            if monthlabel not in months:continue
            month_number=months[monthlabel]
            if year and previous_month is not None and month_number<previous_month:year+=1
            previous_month=month_number
            printed=grid.get((dates-1,col))
            year_match=re.fullmatch(r'\s*((?:19|20)\d{2})(?:\.0|\s*[rRpP*]+)?\s*',str(printed))
            if year_match:year=int(year_match[1])
            value=grid.get((target,col))
            if year and isinstance(value,(int,float)):
                out[monthend(year,month_number)]=float(value)
    return out


def thai_credit_detail(body,concept):
    table=bsp_table(body)
    header=next(line for line in table if sum(bool(re.match(r'[A-Za-z]{3}[ /](?:19|20)\d\d',s)) for s in line)>2)
    group=next(i for i,line in enumerate(table) if len(line)>2 and line[1]=='Claims on Other Sectors')
    next_header=next(i for i in range(group+1,len(table)) if 'Contra-entry' in table[i][1])
    selected={}
    for line in table[group+1:next_header]:
        label=re.sub(r'\s+\d+/\s*$','',line[1]).strip()
        if label in ('Other Nonfinancial Corp.','Other Resident Sectors'):
            values={}
            for period,value in zip(header,line):
                m=re.match(r'([A-Za-z]{3})[ /]((?:19|20)\d\d)',period)
                if m and re.fullmatch(r'-?[\d,]+(?:\.\d+)?',value):
                    when=monthend(int(m[2]),list(calendar.month_abbr).index(m[1].title()))
                    values[when]=float(value.replace(',',''))
            selected[label]=values
    firms=selected['Other Nonfinancial Corp.']; households=selected['Other Resident Sectors']
    if concept=='credit_households':return households
    if concept=='credit_nfc':return firms
    return {d:firms[d]+households[d] for d in firms.keys()&households.keys()}


def thai_dcs_join(old,new,concept):
    earlier=thai_credit_detail(old,concept);later=thai_credit_detail(new,concept)
    if len(earlier.keys()&later.keys())<12:raise ValueError('Thailand statistical revision overlap missing')
    return {**{d:v for d,v in earlier.items() if d<min(later)},**later}


def thai_dcs(body,row):
    from pub35_aux import request
    old_url=row['params']['previous_url']
    old_dest,old_fields=thai_submission(request('GET',old_url),old_url)
    new_dest,new_fields=thai_submission(body,row['url'])
    old=request('POST',old_dest,data=old_fields,form=lambda page:thai_submission(page,old_url))
    new=request('POST',new_dest,data=new_fields,form=lambda page:thai_submission(page,row['url']))
    return thai_dcs_join(old,new,row['params']['code'])


def fortnight_previous(d,values):
    target=str(int(d[:4])-1)+d[4:7]
    matches=[k for k in values if k.startswith(target) and (int(k[-2:])<20)==(int(d[-2:])<20)]
    if len(matches)!=1:raise ValueError('Missing or ambiguous year-ago fortnight')
    return matches[0]
