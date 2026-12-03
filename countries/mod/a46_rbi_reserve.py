"""RBI Weekly Statistical Supplement directly printed reserve money year-on-year change."""
from datetime import date,datetime
import json
from pathlib import Path
import re
from urllib.parse import urljoin
from a36_rbi_money import Links
from a36_businessnz import ReleaseHTML
from pub35_aux import request

def discover(body,row):
    found=[]
    for href,title in Links(body).items:
        if href and 'WSSView.aspx?Id=' in href and re.fullmatch(r'Reserve Money\s*:\s*Components and Sources',title,re.I):
            url=urljoin(row['url'],href)
            if url not in found:
                found.append(url)
    if not found:
        raise ValueError('No reserve-money tables in RBI WSS section')
    row['params']['_urls']=found
    return found[0]

def values(body):
    data=ReleaseHTML(body).rows
    idx=next(i for i,r in enumerate(data) if r and re.fullmatch(r'Reserve Money\s*(?:\([^)]*\))?',r[0],re.I) and len(r)>=10)
    headers=data[max(0,idx-8):idx]
    if not any('year-on-year' in ' '.join(r).lower() for r in headers):
        raise ValueError('Missing RBI year-on-year heading')
    periodrow=next(r for r in reversed(headers) if '%' in r and len(r)>3)
    years=next(r for r in headers if r and re.fullmatch(r'(?:19|20)\d{2}',r[0]) and not all(re.fullmatch(r'(?:19|20)\d{2}',i) for i in r))
    yy=[int(c) for c in years[:2] if re.fullmatch(r'(?:19|20)\d{2}',c)]
    year=yy[-1]
    month=re.search(r'([A-Za-z]{3})[A-Za-z.]*\s+(\d{1,2})',periodrow[1])
    if not month:raise ValueError('Unknown RBI WSS reference date')
    dt=datetime.strptime(f'{year} {month[1]} {month[2]}','%Y %b %d').date()
    return dt.isoformat(),float(data[idx][-1].replace(',',''))

def parse(body,row):
    history=json.loads(Path(__file__).with_name('a46_rbi_reserve_history.json').read_text())
    day,value=values(body)
    if day<max(history):
        raise ValueError('Newest WSS predates the national archive')
    if day>max(history):
        urls=row['params'].get('_urls')
        if not urls:raise ValueError('Missing WSS discovery links')
        additions={day:value}
        for url in urls[1:]:
            d,x=values(request('GET',url))
            additions.setdefault(d,x)
            if d<=max(history):
                break
        else:raise ValueError('RBI rolling series did not reach the archive')
        return sorted({**history,**additions}.items())
    history[day]=value
    return sorted(history.items())
