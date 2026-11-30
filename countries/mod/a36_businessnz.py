"""BNZ–BusinessNZ PMI. Read the issuer's dated HTML tables and extend its release archive."""
import calendar
import datetime
import html
import re
from html.parser import HTMLParser
from urllib.parse import urlsplit

class ReleaseHTML(HTMLParser):
    def __init__(self, content):
        super().__init__(convert_charrefs=True)
        self.links, self.rows = [], []
        self.cell, self.row, self.anchor = None, None, None
        self.feed(content.decode('utf-8', errors='replace'))
    def handle_starttag(self, tag, attrs):
        if tag == 'a':
            self.anchor = [dict(attrs).get('href',''), []]
        if tag == 'tr':
            self.row = []
        if tag in ('th','td'):
            self.cell = []
    def handle_data(self, data):
        if self.anchor is not None:
            self.anchor[1].append(data)
        if self.cell is not None:
            self.cell.append(data)
    def handle_endtag(self, tag):
        if tag == 'a' and self.anchor is not None:
            self.links.append((self.anchor[0],' '.join(''.join(self.anchor[1]).split())))
            self.anchor = None
        if tag in ('td','th') and self.cell is not None:
            if self.row is not None:
                self.row.append(' '.join(''.join(self.cell).split()))
            self.cell = None
        if tag == 'tr' and self.row is not None:
            self.rows.append(self.row)
            self.row = None

def _issues(page):
    return [u for u,label in ReleaseHTML(page).links if label.lower().startswith('continue reading') and urlsplit(u).hostname=='businessnz.org.nz' and re.fullmatch(r'/pmi/[a-z0-9-]+/?',urlsplit(u).path)]

def discover(content,row):
    links=_issues(content)
    if not links:raise ValueError('No published BusinessNZ PMI issue')
    return links[0]

def _month(header):
    match=re.fullmatch(r'([A-Za-z]{3,9})\s*[- ]?\s*(\d{4})',header)
    if not match:raise ValueError('Unknown PMI table month: '+header)
    month=datetime.datetime.strptime(match[1][:3],'%b').month
    return int(match[2])*12+month-1

def _date(serial):
    y,m=divmod(serial,12);m+=1
    return datetime.date(y,m,calendar.monthrange(y,m)[1]).isoformat()

def _release(body):
    rows=ReleaseHTML(body).rows
    for pos,row in enumerate(rows[1:],1):
        if not row or 'businessnz pmi' not in row[0].casefold():continue
        headers=rows[pos-1]
        if len(headers)!=len(row) or not headers[0].casefold().startswith('national'):continue
        latest=_month(headers[-1]);result={}
        for header,number in zip(headers[1:],row[1:]):
            try:month=_month(header);value=float(number)
            except ValueError:continue
            if latest-month in (0,1,2,3,4,12):result[month]=value
        if latest in result:return latest,result
    raise ValueError('No dated national headline PMI table')

def _archive_issues(url):
    """Walk the two issuer archives only when a clean runner needs history after the frozen vintage."""
    from pub35_aux import request
    for u in _issues(request('GET',url)):
        yield u
    collection='https://manufacturingnz.org.nz/resource_category/pmi/'
    page=collection
    seen=set()
    while page and page not in seen:
        seen.add(page);links=ReleaseHTML(request('GET',page)).links
        for u,label in links:
            if urlsplit(u).hostname=='businessnz.org.nz' and re.fullmatch(r'/pmi/[a-z0-9-]+/?',urlsplit(u).path) and re.search(r'20\d\d',label):yield u
        # Published numbered pagination, in order.
        number=len(seen)+1
        page=next((u for u,label in links if u==collection+'page/'+str(number)+'/'),None)

def parse(content,row):
    p=row['params'];date,live=_release(content)
    start=_month(p['archive_start']);values={start+i:v for i,v in enumerate(p['archive_values'])}
    vintages={k:len(values)+start-1 for k in values}
    def add(stamp,points):
        for k,v in points.items():
            if stamp>=vintages.get(k,-1):
                values[k]=v;vintages[k]=stamp
    add(date,live)
    missing=set(range(start,date+1))-values.keys()
    if missing:
        from pub35_aux import request
        tried=set()
        for url in _archive_issues(row['url']):
            if url in tried:continue
            tried.add(url);issue,points=_release(request('GET',url))
            if issue<min(missing):break
            add(issue,points);missing.difference_update(points)
            if not missing:break
    if missing:raise ValueError('Published archive has a missing PMI month: '+_date(min(missing)))
    return sorted((_date(k),v) for k,v in values.items() if k>=start)
