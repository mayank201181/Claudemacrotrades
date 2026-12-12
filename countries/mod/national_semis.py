"""Rolling published semiconductor reports, Taiwan MOF and Korea MOTIR."""
import calendar
import re
from datetime import date
from urllib.parse import urljoin
from national_series import flat,refs,sheet_rows,end

def month(label):
    label=label.strip().rstrip('.').lower()
    return next((i for i in range(1,13) if label in (calendar.month_abbr[i].lower(),calendar.month_name[i].lower())),0)

def discover(body,row):
    if row['params']['kind']=='kr':
        text=body.decode(errors='replace')
        candidates=[]
        for tag,title in re.findall(r'<a\b[^>]*href=["\']([^"\']+)["\'][^>]*>\s*<p class="title">(.*?)</p>',text,re.I|re.S):
            txt=flat(title)
            period=re.search(r'\b(20\d\d-\d\d-\d\d)\b',txt)
            if not period or not re.search(r'\bexports?\b',txt,re.I) or re.search(r'ICT|automobiles?|semiconductors?|auto industry|shipbuilding|industry|sector',txt,re.I):continue
            # Calendar monthly merchandise trade is issued on the first few days of the next month.
            if int(period[1][-2:])>6:continue
            if not re.search(r'\b(?:'+'|'.join(calendar.month_name[1:])+r')\b',txt,re.I):continue
            candidates.append((period[1],tag))
        if not candidates:raise ValueError('MOTIR monthly general merchandise report not in publisher search')
        return urljoin(row['url'],max(candidates)[1])
    year=None
    candidates=[]
    for tr in re.findall(r'<tr\b[^>]*>(.*?)</tr>',body.decode(errors='replace'),re.I|re.S):
        ym=re.search(r'CY\s*(20\d\d)',flat(tr))
        if ym:year=int(ym[1])
        if not year:continue
        for u,label in refs(tr.encode()):
            mo=month(label)
            if mo:candidates.append((year,mo,u))
    if not candidates:raise ValueError('No issued Taiwan trade month')
    return urljoin(row['url'],max(candidates)[2])

def discover_second(body,row):
    table=row['params']['table']
    for tr in re.findall(r'<tr\b[^>]*>(.*?)</tr>',body.decode(errors='replace'),re.I|re.S):
        if not flat(tr).startswith(table):continue
        for u,_ in refs(tr.encode()):
            if u.lower().endswith('.xlsx'):return urljoin(row['url'],u)
    raise ValueError('MOF spreadsheet missing from monthly issue')

def _parse_current(body,row):
    p=row['params']
    if p['kind']=='kr':
        text=flat(body.decode(errors='replace'))
        period=re.search(r'(?:announced|reported) that in ([A-Za-z]+) (20\d\d), Korea',text,re.I)
        if not period:
            # Current general export bulletin places the reference month after the
            # first export total. Do not infer it from a page or publication date.
            period = re.search(
                r"(?:announced|reported) that Korea['’]s exports\b[^;!?]{1,160}?"
                r"\bin ([A-Za-z]+) (20\d\d)\b", text, re.I)
        if not period or not month(period[1]):
            raise ValueError('Trade period missing from MOTIR headline')
        pat=r'(?<!non-)semiconductor (?:exports|shipments) (?:rose|increased|grew|climbed|surged|soared|fell|declined|dropped|decreased)\s+([\d,.]+)\s*percent(?: year.on.year)? to (?:USD\s*|US\$\s*|\$)([\d,.]+) billion'
        m=re.search(pat,text,re.I)
        if not m:raise ValueError('No paired semiconductor dollar value and growth in monthly bulletin')
        sign=-1 if re.search(r'fell|declined|dropped|decreased',m[0],re.I) else 1
        value=float(m[2].replace(',',''))*1000 if p['measure']=='value' else float(m[1].replace(',',''))*sign
        return [(end(int(period[2]),month(period[1])),value)]
    if p['kind']=='twic':
        rows=sheet_rows(body,'表(2)_2')
        if 'US$ Thousand' not in rows[1].get('F',''):raise ValueError('MOF currency or scale changed')
        item=next(r for r in rows if r.get('A','').strip()==p['product'])
        mo=month(rows[2]['C'])
        value=float(item['C'])/1000 if p['measure']=='value' else float(item['D'])
    else:
        rows=sheet_rows(body,'表')
        if not re.search(r'US\$\s*Million',rows[1].get('L','')):raise ValueError('MOF trade unit changed')
        item=next(r for r in rows if r.get('A','').strip()==p['partner'])
        mo=month(rows[2]['B'])
        value=float(item[p['column']])
    return [(end(int(rows[1]['B']),mo),value)]


def parse(body,row):
    from national_history import merge
    return merge(row,_parse_current(body,row))
