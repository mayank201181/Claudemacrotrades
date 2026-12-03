"""RBI monthly non-food scheduled commercial bank credit, original national published y/y."""
import calendar
from datetime import date,datetime
from html import unescape
from html.parser import HTMLParser
import json
from pathlib import Path
import re
from urllib.parse import urljoin
from a36_rbi_money import Links
from pub35_aux import request

def period(title):
    m=re.search(r'(?:Sectoral Deployment of (?:Gross )?Bank Credit|Deployment of Bank Credit)[^<>]{0,35}?([A-Za-z]+)\s+(20\d{2})',title,re.I)
    if m:
        try:
            dt=datetime.strptime(m[1]+' '+m[2],'%B %Y')
        except ValueError:return None
        return date(dt.year,dt.month,calendar.monthrange(dt.year,dt.month)[1]).isoformat()

def published(body):
    s=body.decode('utf8',errors='replace')
    s=re.sub(r'<(?:script|style)\b.*?</(?:script|style)>',' ',s,flags=re.I|re.S)
    s=' '.join(unescape(re.sub(r'<[^>]+>',' ',s)).split())
    day=period(s)
    m=re.search(r'non[-‐‑– ]food\s+(?:gross\s+)?bank\s+credit\s*\d?\s*(?:(?:growth\s+)?(?:grew|increased|registered|expanded|rose|accelerated|decelerated|moderated|slowed|recorded|was|stood)\s+(?:(?:a|an|by|at|to|of|y-o-y|growth|higher|lower|rate|in|year-on-year|increase|further|slightly)\s+){0,9})([\d.]+)\s*(?:per cent|%)',s,re.I)
    if not day or not m:
        raise ValueError('Missing date or non-food bank credit growth in RBI monthly sectoral release')
    return day,float(m[1])

def collection(body,base):
    return {d:urljoin(base,u) for u,t in Links(body).items if (d:=period(t)) and u}

class Form(HTMLParser):
    def __init__(self,body):
        super().__init__();self.values={};self.feed(body.decode('utf8',errors='replace'))
    def handle_starttag(self,t,attrs):
        a=dict(attrs)
        if t=='input' and a.get('name') and a.get('type') in ('hidden','submit'):
            self.values[a['name']]=a.get('value','')

def discover(body,row):
    urls=collection(body,row['url'])
    if not urls:raise ValueError('Missing RBI current sectoral deployment list')
    row['params']['_recent']=urls
    row['params']['_form']=Form(body).values
    return urls[max(urls)]

def parse(body,row):
    arc=json.loads(Path(__file__).with_name('a46_rbi_credit_history.json').read_text());anchor=max(arc)
    day,val=published(body)
    if day<anchor:raise ValueError('RBI credit latest release is older than verified history')
    if day>anchor:
        recent=row['params']['_recent'].copy()
        if min(recent)>anchor:
            for year in range(int(anchor[:4]),int(day[:4])+1):
                f=dict(row['params']['_form']);f['hdnYear']=str(year)
                if '__VIEWSTATE' not in f:raise ValueError('RBI public annual archive form changed')
                table=request('POST',row['url'],data=f)
                recent.update(collection(table,row['url']))
        want=set()
        y,m=map(int,anchor[:7].split('-'))
        while (y,m)<tuple(map(int,day[:7].split('-'))):
            m+=1
            if m>12:y,m=y+1,1
            want.add(date(y,m,calendar.monthrange(y,m)[1]).isoformat())
        want.discard(day)
        if not want<=recent.keys():raise ValueError('Gap in RBI monthly non-food credit reports')
        for d in sorted(want):
            when,v=published(request('GET',recent[d]))
            if when!=d:raise ValueError('RBI index and release dates disagree')
            arc[d]=v
    arc[day]=val
    return sorted(arc.items())
