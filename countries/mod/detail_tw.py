from datetime import date,timedelta
import calendar
from urllib.parse import urljoin
from asia import Links
from us_peers import sheet_rows
def discover(body,row):
    """The workbook linked on the page of the Chung-Hua Institution, which compiles both surveys with the National
    Development Council. Its address changes every month, its link text does not. The council's own site has refused
    cloud addresses since 29 Nov 2026 (HTTP 403)."""
    h=Links();h.feed(body.decode('utf-8-sig'));name=row['params']['file'].lower()
    links={urljoin(row['url'],a['href']) for a,t in h.items
           if ' '.join(t.split()).lower()==name and (a.get('href') or '').lower().endswith('.xlsx')}
    if len(links)!=1:raise ValueError('No single Taiwan PMI workbook')
    return links.pop()
def parse(b,row):
    p=row['params'];rr=list(sheet_rows(b,p['sheet']));header=next(r for r in rr[:4] if any(' '.join(str(v).split())==p['label'] for v in r.values()))
    col=next(c for c,v in header.items() if ' '.join(str(v).split())==p['label']);out=[]
    for r in rr:
        if not str(r.get('A','')).isdigit() or not r.get(col):continue
        d=date(1899,12,30)+timedelta(days=int(r['A']));last=date(d.year,d.month,calendar.monthrange(d.year,d.month)[1])
        out.append((last.isoformat(),float(r[col])))
    return sorted(out)
