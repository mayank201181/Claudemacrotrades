"""Readers for official ABS release spreadsheets and Stats NZ downloadable time-series files."""
import calendar,csv,datetime,html,io,math,re,zipfile,json
from functools import lru_cache
from urllib.parse import urljoin,urlsplit
import fiscal_xlsx
def discover(body,row):
 p=row['params'];text=html.unescape(body.decode('utf-8')).replace(r'\/','/').replace(r'\"','"')
 if p['kind']=='abs':
  links=re.findall(r'<a\s+[^>]*?href=["\']([^"\']+)',text,re.S|re.I)
 else:links=re.findall(r'"DocumentLink":"([^"]+)"',text)
 hits=list(dict.fromkeys(urljoin(row['url'],link) for link in links if re.fullmatch(p['file'],urlsplit(link).path.rsplit('/',1)[-1],re.I)))
 if not hits:raise ValueError('No publisher attachment matches '+p['file'])
 if len(hits)>1:
  def ref(link):
   when=re.search(r'(january|february|march|april|may|june|july|august|september|october|november|december)[- ](\d{4})',link,re.I)
   return (int(when[2]),list(calendar.month_name).index(when[1].capitalize())) if when else (0,0)
  if max(map(ref,hits))==(0,0):raise ValueError('Ambiguous publisher attachment')
  return max(hits,key=ref)
 return hits[0]
def period_end(y,m):return datetime.date(y,m,calendar.monthrange(y,m)[1]).isoformat()
@lru_cache(maxsize=5)
def sheet(body):return fiscal_xlsx.rows(body,'Data1')
def fed_monthly(body,code):
 """Federal Reserve G.5 monthly mean as republished by FRED: {month end: rate}, never forward filled."""
 reader=csv.reader(io.StringIO(body.decode('utf-8-sig')))
 if next(reader,[])!=['observation_date',code]:raise ValueError('Missing Fed G.5 '+code+' monthly column')
 out={}
 for record in reader:
  if not record or record[1] in ('','.','NA'):continue
  d=datetime.date.fromisoformat(record[0]);v=float(record[1]);end=period_end(d.year,d.month)
  if d.day!=1 or v<=0 or not math.isfinite(v) or end in out:raise ValueError('Invalid '+code+' month or value')
  out[end]=v
 if not out:raise ValueError('No '+code+' observations')
 return out
def raw_series(body,p):
 if p['kind']=='sarb':
  return {r['Period'][:10]:float(r['Value']) for r in json.loads(body) if r.get('Value') is not None}
 if p['kind'] in ('abs','bank_xlsx'):
  if p['kind']=='bank_xlsx':
   data=fiscal_xlsx.rows(body,'Data');labels=next(row for row in data if row.get('A','').strip().lower()=='series id')
  else:
   data=sheet(body);labels=next(row for row in data if row.get('A','').strip()=='Series ID')
  col=next(k for k,v in labels.items() if v==p['series'])
  out={}
  for row in data:
   t=row.get('A','');v=row.get(col,'')
   if not re.fullmatch('[0-9]{4,5}(?:\\.0)?',t) or not v or v in ('NA','n.a.','np'):continue
   d=datetime.date(1899,12,30)+datetime.timedelta(days=int(float(t)));out[period_end(d.year,d.month)]=float(v)
  return out
 if body.startswith(b'PK'):
  archive=zipfile.ZipFile(io.BytesIO(body));names=[n for n in archive.namelist() if re.search(p['member'],n,re.I)]
  if len(names)!=1:raise ValueError('Expected one series table in Stats NZ archive')
  b=archive.read(names[0])
 else:b=body
 rows=csv.DictReader(io.StringIO(b.decode('utf-8-sig',errors='replace')));out={}
 for row in rows:
  z={k.lower():v for k,v in row.items() if k}
  if z.get('series_reference')!=p['series']:continue
  m=re.fullmatch(r'(\d{4})\.(\d{2})',z['period'])
  if m and z['data_value'] not in ('','NA','..'):out[period_end(int(m[1]),int(m[2]))]=float(z['data_value'])
 return out
def parse(body,row):
 p=row['params'];s=raw_series(body,p);scale=p.get('multiply',1);kind=p.get('transform','level')
 if kind=='rebase':
  base=[v for d,v in s.items() if d.startswith(str(p['base_year'])+'-')]
  if len(base)!=p['periods_per_year']:raise ValueError('Incomplete official-series base year')
  scale=100/(sum(base)/len(base));kind='level'
 if kind=='level':return sorted((d,v*scale) for d,v in s.items())
 rows=[]
 for d,v in sorted(s.items()):
  y,m=map(int,d[:7].split('-'));yy,mm=divmod(y*12+m-1-p['months'],12);old=s.get(period_end(yy,mm+1))
  if old is not None and (kind=='difference' or old!=0):
   rows.append((d,(v-old)*scale if kind=='difference' else (v/old-1)*100))
 return rows
