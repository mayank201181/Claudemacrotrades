"""Bank of Japan Accounts every ten days, with earlier official monthly end points."""
from datetime import date,datetime
import calendar,json,re
from pathlib import Path
from urllib.parse import urljoin
from pub35_aux import request
from a36_rbi_money import Links
from national_china import table_rows

def links(body,base):
    out={}
    for u,title in Links(body).items:
        if not re.search(r'/ac\d{6}\.htm$',u):
            continue
        try:day=datetime.strptime(title,'%B %d, %Y').date().isoformat()
        except ValueError:continue
        out[day]=urljoin(base,u)
    return out

def discover(body,row):
    recent=links(body,row['url'])
    if not recent:raise ValueError('No dated Bank of Japan account releases')
    row['params']['_recent']=recent
    row['params']['_catalog']=next(urljoin(row['url'],u) for u,t in Links(body).items if t=='List of Bank of Japan Accounts')
    return recent[max(recent)]

def amount(body):
    text=body.decode('utf8')
    if not re.search(r'\(thousand yen\)',text,re.I):
        raise ValueError('BoJ account units changed')
    from html import unescape
    plain=' '.join(unescape(re.sub('<[^>]+>',' ',text)).split())
    dt=re.search(r'Bank of Japan Accounts\s*\(([A-Za-z]+\s+\d+,\s*20\d\d)\)',plain)
    if not dt:raise ValueError('Missing Japanese balance-sheet date')
    for tab in re.findall(r'<table\b.*?</table>',text,re.I|re.S):
        if not re.search(r'(?:Cash|Japanese government securities|Japanese government bonds)',tab,re.I):
            continue
        row=next(r for r in table_rows(tab.encode()) if r and r[0]=='Total')
        return datetime.strptime(dt[1].replace(', ',', '),'%B %d, %Y').date().isoformat(),float(row[1].replace(',',''))/1e9
    raise ValueError('No total in the BoJ asset table')

def previous(day):
    d=date.fromisoformat(day)
    oldend=calendar.monthrange(d.year-1,d.month)[1]
    dd=oldend if d.day==calendar.monthrange(d.year,d.month)[1] else min(d.day,oldend)
    return date(d.year-1,d.month,dd).isoformat()

def parse(body,row):
    points=json.loads(Path(__file__).with_name('a46_boj_accounts_history.json').read_text());new,v=amount(body)
    anchor=max(points)
    if new<anchor:raise ValueError('Latest BoJ account predates stored seed')
    if new>anchor:
        recent=row['params']['_recent'].copy()
        if min(recent)>anchor:
            directory=row['params']['_catalog'];catalog=request('GET',directory)
            for u,title in Links(catalog).items:
                if re.fullmatch(r'\d{4}',title) and anchor[:4]<=title<=new[:4]:
                    dest=urljoin(directory,u)
                    recent.update(links(request('GET',dest),dest))
        for d,u in sorted(recent.items()):
            if anchor<d<new:
                observation,raw=amount(request('GET',u))
                if observation!=d:raise ValueError('BoJ release label disagrees with the bulletin')
                points[d]=raw
    points[new]=v
    if row['params']['measure']=='stock':return sorted(points.items())
    return sorted((d,100*(x/points[previous(d)]-1)) for d,x in points.items() if previous(d) in points)
