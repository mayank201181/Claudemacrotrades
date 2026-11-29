"""FSO volume and price indices, and Swiss Labour Force Survey seasonally adjusted rates."""
import calendar,json
from datetime import date,datetime,timedelta
from fiscal_xlsx import rows
def end(year,month):return date(year,month,calendar.monthrange(year,month)[1]).isoformat()
def parse(body,row):
 p=row['params'];kind=p['kind']
 if kind=='ch_unemployment':
  out=[]
  for r in json.loads(body)['data']:
   if r['category']!='seasonallyAdjustedValues':continue
   d=datetime.strptime(r['date'],'%d.%m.%Y');out.append((end(d.year,d.month+2),float(r['value'])))
  return out
 table=rows(body,'Indices' if kind=='ch_retail' else 'INDEX_m')
 if kind=='ch_retail':
  j=next(i for i,r in enumerate(table) if r.get('A','').startswith('Indices of real turnover'))
  h=table[j];series=next(r for r in table[j+1:] if r.get('B')=='47: Total retail sector')
  dates={k:date(1899,12,30)+timedelta(days=int(v)) for k,v in h.items() if v.isdigit() and int(v)>20000}
  pts={end(d.year,d.month):float(series[k]) for k,d in dates.items() if k in series}
 else:
  h=next(r for r in table if r.get('A')=='<DAT>');col=next(c for c,v in h.items() if v=='Dez 2010 = 100')
  pts={}
  for r in table:
   if not r.get('C','').isdigit() or col not in r:continue
   d=date(1899,12,30)+timedelta(days=int(r['C']))
   try:pts[end(d.year,d.month)]=float(r[col])
   except ValueError:continue
 vals=[v for d,v in pts.items() if d.startswith(str(p['base']))]
 if len(vals)!=12:raise ValueError('Missing full 12 months in base year')
 normal=sum(vals)/len(vals);return [(d,v*100/normal) for d,v in sorted(pts.items())]
