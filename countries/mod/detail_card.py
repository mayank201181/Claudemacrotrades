import re,io,json,csv,zipfile,html
from datetime import date,datetime,timedelta
from urllib.parse import urljoin
from detail_micro import period
from us_peers import sheet_rows
def normalized(b):return html.unescape(b.decode()).replace('\\/','/')
def discover(b,r):
 pp=re.findall(r'"PageLink":"(/information-releases/electronic-card-transactions-([a-z]+)-(20\d\d)/)"',normalized(b))
 if not pp:raise ValueError('No monthly Stats NZ card release')
 return urljoin(r['url'],max(pp,key=lambda q:datetime.strptime(q[1]+q[2],'%B%Y'))[0])
def discover_second(b,r):
 return urljoin(r['url'],re.search(r'"DocumentLink":"([^"]*electronic-card-transactions[^"]+\.zip)"',normalized(b),re.I)[1])
def parse(b,r):
 p=r['params'];k=p['kind']
 if k=='boe':
  return sorted((datetime.strptime(x['DATE'],'%d %b %Y').date().isoformat(),float(x[p['sid']])) for x in csv.DictReader(io.StringIO(b.decode())) if x.get(p['sid']))
 if k=='can':
  return [(period(x['d'][:7]),float(x[p['sid']]['v'])) for x in json.loads(b)['observations'] if x.get(p['sid'],{}).get('v')]
 if k=='rba':
  rr=list(sheet_rows(b,'Data'));heads=next(x for x in rr if x.get('A')=='Title');col=next(c for c,t in heads.items() if t.strip()=='Value of purchases')
  return [(period((date(1899,12,30)+timedelta(days=int(x['A']))).isoformat()[:7]),float(x[col])) for x in rr if str(x.get('A','')).isdigit() and x.get(col) not in [None,'','..']]
 if k=='nz':
  with zipfile.ZipFile(io.BytesIO(b)) as z:
   member=next(n for n in z.namelist() if n.lower().endswith('.csv') and 'meta' not in n.lower());rr=csv.DictReader(io.StringIO(z.read(member).decode('utf-8-sig')))
   return sorted((period(x['Period'].replace('.','-')),float(x['Data_value'])) for x in rr if x['Series_reference']==p['sid'] and x.get('Data_value'))
 raise ValueError(k)
