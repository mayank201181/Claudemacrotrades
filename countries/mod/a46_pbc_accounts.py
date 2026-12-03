"""PBoC monetary-authority balance sheet in the annual national financial statistics."""
import calendar
from datetime import date
from html import unescape
import json
from pathlib import Path
import re
from urllib.parse import urljoin,urlsplit
from pub35_aux import request
from national_china import table_rows

def sections(body,base):
    text=body.decode('utf8')
    hrefs=[]
    for href,label in re.findall(r"""<a\b[^>]*href\s*=\s*["']([^"']+)["'][^>]*>(.*?)</a>""",text,re.S|re.I):
        if re.sub('<[^>]*>','',label).strip()!='货币统计概览':
            continue
        u=urljoin(base,unescape(href))
        if urlsplit(u).hostname!='www.pbc.gov.cn':
            raise ValueError('Unexpected PBoC annual statistical host')
        if u not in hrefs:
            hrefs.append(u)
    return hrefs

def annual_url(body,base):
    text=body.decode('utf8')
    for tr in re.findall(r'<tr\b[^>]*>(.*?)</tr>',text,re.S|re.I):
        if 'Balance Sheet of Monetary Authority' not in re.sub(r'\s+',' ',tr):
            continue
        urls=re.findall(r'''<a\b[^>]*href\s*=\s*["']([^"']+\.htm(?:l)?)["']''',tr,re.I)
        if urls:
            return urljoin(base,unescape(urls[0])).replace('http://www.pbc.gov.cn','https://www.pbc.gov.cn')
    raise ValueError('No PBoC monetary authority HTML table for this year')

def discover(body,row):
    ls=sections(body,row['url'])
    if not ls:raise ValueError('No PBoC year directories')
    row['params']['_sections']=ls
    return ls[0]

def discover_second(body,row):
    ls=row['params']['_sections']
    try:return annual_url(body,ls[0])
    except ValueError:
        return annual_url(request('GET',ls[1]),ls[1])

def stocks(body,code):
    charset=re.search(br'charset\s*=\s*["\']?([\w-]+)',body[:1500],re.I)
    text=body.decode('gb18030') if charset and charset[1].lower() not in (b'utf-8',b'utf8') else body.decode('utf8')
    rows=table_rows(text.encode())
    columns={}
    for r in rows:
        if any(re.fullmatch(r'20\d\d\.\d{1,2}',s) for s in r):
            columns={idx:s for idx,s in enumerate(r) if re.fullmatch(r'20\d\d\.\d{1,2}',s)}
            break
    if not columns:raise ValueError('No PBoC balance-sheet month headings')
    name={'base':'Reserve Money','assets':'Total Assets'}[code]
    line=next((r for r in rows if r and re.search(r'\b'+name+r'\s*$',r[0],re.I) and 'excluded' not in r[0].lower()),None)
    if line is None:raise ValueError('Missing PBoC '+name)
    result={}
    for i,period in columns.items():
        if i>=len(line) or line[i] in ('','-','--'):continue
        y,m=map(int,period.split('.'))
        result[date(y,m,calendar.monthrange(y,m)[1]).isoformat()]=float(line[i].replace(',',''))
    return result

def parse(body,row):
    p=row['params'];code=p['series']
    archive=json.loads(Path(__file__).with_name('a46_pbc_accounts_history.json').read_text())[code]
    current=stocks(body,code)
    if not current:raise ValueError('Empty latest PBoC accounts')
    # At each year-end, read intervening complete annual tables so routine polling remains current.
    latest_seed=max(archive);first=min(current)
    month_number=lambda day:int(day[:4])*12+int(day[5:7])
    if month_number(first)>month_number(latest_seed)+1:
        for sec in p['_sections'][1:]:
            try:u=annual_url(request('GET',sec),sec)
            except ValueError:continue
            extra=stocks(request('GET',u),code)
            if not extra:continue
            current={**extra,**current}
            if min(extra)<=latest_seed:break
        if min(current)>latest_seed:raise ValueError('PBoC balance-sheet archival continuity unavailable')
    data={**archive,**current}
    if p['measure']=='stock':
        return sorted((d,v/10000) for d,v in data.items())
    prior=lambda d:str(int(d[:4])-1)+d[4:7]
    bymonth={d[:7]:v for d,v in data.items()}
    return sorted((d,100*(v/bymonth[prior(d)]-1)) for d,v in data.items() if bymonth.get(prior(d)))
