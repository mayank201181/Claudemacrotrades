"""SARB total assets. Combine the current Quarterly Bulletin workbook with signed monthly balance sheets.
Amounts are ZAR billions; archive KBP1031M is in millions, while the statement is in currency units.
"""
import calendar,io,json,re,zipfile
from datetime import datetime,date
from functools import lru_cache
from html.parser import HTMLParser
from urllib.parse import unquote,urljoin,urlsplit
import fiscal_xlsx,national_pdf,pub35_aux
class Links(HTMLParser):
    def __init__(self):
        super().__init__();self.links=[]
    def handle_starttag(self,tag,attrs):
        if tag=='a':
            u=dict(attrs).get('href')
            if u:self.links.append(u)

def official(url):
    url=urljoin('https://www.resbank.co.za/',url)
    if urlsplit(url).hostname!='www.resbank.co.za':raise ValueError('Non-SARB release link')
    return url

def find_file(body,ext,term):
    h=Links();h.feed(body.decode('utf-8'))
    files={official(x) for x in h.links if unquote(x).lower().endswith(ext) and term in unquote(x).lower()}
    if len(files)!=1:raise ValueError('Missing or ambiguous SARB attachment')
    return files.pop()

def request(url):return pub35_aux.request('GET',official(url))

def monthend(y,m):return date(y,m,calendar.monthrange(y,m)[1]).isoformat()

@lru_cache(maxsize=2)
def workbook(blob):
    with zipfile.ZipFile(io.BytesIO(blob)) as f:
        names=[s for s in f.namelist() if s.lower().endswith('.xlsx')]
        if len(names)!=1:raise ValueError('Ambiguous SARB money/banking archive')
        grid=fiscal_xlsx.rows(f.read(names[0]),'M1')
    column=next(k for k,v in grid[0].items() if v.strip()=='KBP1031M')
    result={}
    for r in grid[1:]:
        val=r.get(column,'').strip();d=r.get('A','')
        if not re.fullmatch(r'\d{8}',d) or val in ('','..','N/A','NA'):continue
        result[monthend(int(d[:4]),int(d[4:6]))]=float(val)/1000
    if not result:raise ValueError('Empty national total-assets history')
    return result

def amounts(s):
    # Identifying the column boundaries by the signed change works even when the two totals have different lengths.
    vals=[]
    for a in range(6,len(s)):
        for b in range(a+6,len(s)+1):
            triple=s[:a],s[a:b],s[b:]
            if not all(re.fullmatch(r'(0|[1-9]\d*)',v) for v in triple[:2]):continue
            if not re.fullmatch(r'\(?\d+\)?',triple[2]):continue
            change=triple[2]
            if change.startswith('(')!=change.endswith(')'):continue
            diff=int(change.strip('()'))*(-1 if change.startswith('(') else 1)
            x,y=map(int,triple[:2])
            if x-y==diff:vals.append(x)
    if len(vals)!=1:raise ValueError('Statement total/previous/change controls failed')
    return vals[0]

def statement(pdf,day):
    # Use labelled text in the PDF; compare the entire balance-sheet equation in rand.
    txt=''.join(b.decode('latin-1') for s in national_pdf.streams(pdf) for b in re.findall(rb'\(((?:\\.|[^()\\])*)\)',s)).replace(' ','').replace('\\(', '(').replace('\\)',')')
    datekey=date.fromisoformat(day).strftime('%d%B%Y').lower()
    if 'asat'+datekey not in txt.lower():raise ValueError('Publication date disagrees with the report')
    m=re.search(r'TOTALASSETS([\d()]+)',txt.upper())
    if not m:raise ValueError('TOTAL ASSETS line absent')
    return amounts(m[1])/1e9

def parse(body,row):
    params=row['params'];bulletins=json.loads(request(params['quarterly_bulletin_index']))['solrDocumentList']
    if not bulletins:raise ValueError('Missing rolling Quarterly Bulletin release')
    qb=next(r for r in bulletins if 'xlsx' in r['title'].lower())
    attachment=find_file(request(qb['url']),'.zip','01kbp1')
    durable=dict(workbook(request(attachment)))
    if not durable:raise ValueError('Empty historical assets')
    cutoff=max(durable)
    bank=json.loads(body)['solrDocumentList'];seen={}
    for doc in bank:
        title=doc['title'];match=re.search(r'(January|February|March|April|May|June|July|August|September|October|November|December)\s+(20\d\d)',title,re.I)
        if not match:continue
        period=datetime.strptime(match.group(0),'%B %Y');day=monthend(period.year,period.month)
        if day<=cutoff:continue
        if day in seen:continue
        u=find_file(request(doc['url']),'.pdf','assets-and-liabilities')
        seen[day]=statement(request(u),day)
    if seen:
        latest=date.fromisoformat(max(seen));start=date.fromisoformat(cutoff);gap=(latest.year-start.year)*12+latest.month-start.month
        if len(seen)!=gap:raise ValueError('Missing statement month between Quarterly Bulletin and latest release')
    durable.update(seen)
    return sorted(durable.items())
