"""DG ECFIN joint harmonised business surveys: publisher's rolling seasonal-adjustment workbook."""
import calendar,datetime,functools,io,zipfile
from html.parser import HTMLParser
from urllib.parse import urljoin,urlsplit
from us_peers import sheet_rows
class Downloads(HTMLParser):
 def __init__(self):super().__init__();self.links=[]
 def handle_starttag(self,tag,attrs):
  a=dict(attrs)
  if tag=='a' and a.get('href'):self.links.append(a['href'])
def discover(body,row):
 q=row['params'];p=Downloads();p.feed(body.decode('utf-8','replace'));name=q['sector']+'_total_sa_nace2.zip'
 for href in p.links:
  if urlsplit(href).path.endswith('/'+name):return urljoin(row['url'],href)
 raise ValueError('Publisher workbook missing: '+name)
@functools.lru_cache(maxsize=8)
def workbook(body,sector,freq):
 with zipfile.ZipFile(io.BytesIO(body)) as z:
  fname=sector+'_total_sa_nace2.xlsx';data=z.read(fname)
  rows=iter(sheet_rows(data,sector.upper()+' '+('MONTHLY' if freq=='M' else 'QUARTERLY')))
  labels=next(rows);by_col={k:{} for k in labels}
  for record in rows:
   s=record.get('A','')
   if not s:continue
   if freq=='M':
    try:d=datetime.date(1899,12,30)+datetime.timedelta(days=int(float(s)))
    except ValueError:continue
   else:
    try:y,q=s.split('-Q');d=datetime.date(int(y),int(q)*3,1)
    except (ValueError,TypeError):continue
   iso=d.replace(day=calendar.monthrange(d.year,d.month)[1]).isoformat()
   for k,v in record.items():
    if k not in labels:continue
    try:by_col[k][iso]=float(v)
    except ValueError:continue
  return {v:tuple(sorted(by_col[k].items())) for k,v in labels.items()}
def parse(body,row):
 p=row['params'];return workbook(body,p['sector'],p['freq'])[p['column']]
