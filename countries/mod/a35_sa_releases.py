"""Native Stats SA GDP, retail and QLFS time series located from the national SDDS release reference."""
import calendar
import csv
import datetime
import io
import json
import re
import zipfile
from functools import lru_cache
from statistics import mean
import a35_anz
import fiscal_xlsx


def discover(body,row):
    p=row['params']
    dates=[r['ValueDate'][:10] for r in json.loads(body) if r.get('TsCode')==p['locator'] and r.get('TheValue') is not None]
    stamp=datetime.date.fromisoformat(max(dates))
    return p['template'].format(year=stamp.year,quarter=(stamp.month-1)//3+1,period=stamp.strftime('%Y%m'))


@lru_cache(maxsize=6)
def sheet(body,tab):
    doc=zipfile.ZipFile(io.BytesIO(body))
    if 'xl/workbook.xml' not in doc.namelist():body=doc.read(next(n for n in doc.namelist() if n.lower().endswith('.xlsx')))
    return fiscal_xlsx.rows(body,tab)


def raw(body,p):
    rr=sheet(body,p['tab'])
    if p['kind']=='labor':
        tags=next(r for r in rr if any(re.fullmatch(r'[A-Z][a-z]{2}-[A-Z][a-z]{2} \d{4}',v) for v in r.values()))
        values=next(r for r in rr if r.get('A','').strip()==p['label'])
        return {a35_anz.period_end(int(tag[-4:]),list(calendar.month_abbr).index(tag[4:7])):float(values[col])*p['scale']
                for col,tag in tags.items() if col in values and re.fullmatch(r'[A-Z][a-z]{2}-[A-Z][a-z]{2} \d{4}',tag) and values[col].strip() not in ('','..')}
    tags=rr[0];values=next(r for r in rr if r.get('C')==p['series']);out={}
    for col,period in tags.items():
        if col not in values:continue
        if p['kind']=='gdp' and re.fullmatch(r'\d{4}0[1-4]',period):y,m=int(period[:4]),int(period[4:])*3
        elif p['kind']=='retail' and re.fullmatch(r'MO\d\d\d{4}',period):y,m=int(period[4:]),int(period[2:4])
        elif p['kind']=='retail' and re.fullmatch(r'\d{6}',period):y,m=int(period[:4]),int(period[4:])
        else:continue
        try:out[a35_anz.period_end(y,m)]=float(values[col])
        except ValueError:continue
    return out


def parse(body,row):
    p=row['params'];v=raw(body,p);kind=p['transform']
    if kind=='level':return sorted(v.items())
    if kind=='rebase':
        base=mean(n for d,n in v.items() if d[:4]==str(p['base_year']))
        return sorted((d,n/base*100) for d,n in v.items())
    result=[]
    for d,n in v.items():
        stamp=datetime.date.fromisoformat(d);y,m=divmod(stamp.year*12+stamp.month-1-p['months'],12)
        prev=v.get(a35_anz.period_end(y,m+1))
        if prev is not None and (kind=='difference' or prev):result.append((d,n-prev if kind=='difference' else (n/prev-1)*100))
    return sorted(result)
