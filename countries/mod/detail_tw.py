from datetime import date,datetime,timedelta
import re,calendar
from urllib.parse import urljoin
from asia import Links
from us_peers import sheet_rows
def anchors(b):
    h=Links();h.feed(b.decode('utf-8-sig'));return h.items
def discover(body,row):
    options=[]
    for a,txt in anchors(body):
        match=re.fullmatch(r'([A-Za-z]+) (20\d\d) Taiwan PMI and NMI report',txt.strip(),re.I)
        if match:
            try:d=datetime.strptime(match[1]+' '+match[2],'%B %Y')
            except ValueError:continue
            options.append((d,urljoin(row['url'],a['href'])))
    if not options:raise ValueError('No dated Taiwan PMI report')
    return max(options)[1]
def discover_second(b,row):
    p=row['params']
    return next(a['href'] for a,t in anchors(b) if t.strip().lower()=='xlsx' and p['file'].lower() in a.get('title','').lower())
def parse(b,row):
    p=row['params'];rr=list(sheet_rows(b,p['sheet']));header=next(r for r in rr[:4] if any(' '.join(str(v).split())==p['label'] for v in r.values()))
    col=next(c for c,v in header.items() if ' '.join(str(v).split())==p['label']);out=[]
    for r in rr:
        if not str(r.get('A','')).isdigit() or not r.get(col):continue
        d=date(1899,12,30)+timedelta(days=int(r['A']));last=date(d.year,d.month,calendar.monthrange(d.year,d.month)[1])
        out.append((last.isoformat(),float(r[col])))
    return sorted(out)
