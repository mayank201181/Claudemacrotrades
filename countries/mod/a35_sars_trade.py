"""South African Revenue Service revised national monthly trade, including BLNS counterparties."""
import calendar
import html
import io
import re
import zipfile
from urllib.parse import urljoin
import a35_anz
import fiscal_xlsx
from a35_sa_portfolio import observations


def discover(body,row):
    s=body.decode()
    hits=[urljoin(row['url'],html.unescape(link)) for link,title in re.findall(r'<a\b[^>]*?href=["\']([^"\']+)["\'][^>]*>(.*?)</a>',s,re.I|re.S)
          if ' '.join(html.unescape(re.sub(r'<[^>]+>',' ',title)).split()).lower()=='trade balance graph']
    if len(set(hits))!=1:raise ValueError('SARS latest Trade Balance Graph link absent or ambiguous')
    return hits[0]


def discover_second(body,row):
    p=row['params']
    with zipfile.ZipFile(io.BytesIO(body)) as package:
        inner=next(n for n in package.namelist() if n.lower().endswith('.xlsx'))
        grid=fiscal_xlsx.rows(package.read(inner),'Revised Trade Balance Incl BLNS')
    years=next(r for r in grid if sum(bool(re.fullmatch(r'\d{4}',v)) for v in r.values())>=2)
    names=next(r for r in grid if 'Exports' in r.values() and 'Trade Balance' in r.values())
    year=None;cols={}
    for col,name in names.items():
        if col in years:year=int(years[col])
        if year and name==p['kind']:cols[col]=year
    values={}
    for r in grid:
        if r.get('A') not in list(calendar.month_name)[1:]:continue
        month=list(calendar.month_name).index(r['A'])
        for col,y in cols.items():
            if not r.get(col):continue
            if r[col] in ('0','0.0') and y==max(cols.values()):continue
            values[a35_anz.period_end(y,month)]=float(r[col])
    row['_native']=values
    return p['fx_url']


def parse(body,row):
    exchange=observations(body)
    return sorted((d,v/exchange[d]*row['params']['scale']) for d,v in row['_native'].items() if exchange.get(d))
