"""Dated domestic and ILOSTAT flat series."""
import math,io,csv,json,re,calendar,zipfile
from datetime import date
from detail_micro import period
def parse(body,row):
 p=row['params']
 if p['kind']=='fred':
  if body.startswith(b'PK'):
   with zipfile.ZipFile(io.BytesIO(body)) as z:
    for name in z.namelist():
     if name.lower().endswith('.csv'):
      entry=z.read(name)
      if p['sid'] in entry.splitlines()[0].decode('utf-8-sig').split(','):
       return parse(entry,row)
   return []
  vals={}
  for r in csv.DictReader(io.StringIO(body.decode('utf-8-sig'))):
   ds=r.get('observation_date') or r.get('DATE')
   if not ds or not r.get(p['sid']) or r[p['sid']]=='.':continue
   if p['freq']=='W':d=ds
   elif p['freq']=='M':d=period(ds[:7])
   else:d=period(ds[:4]+'-Q'+str((int(ds[5:7])-1)//3+1))
   vals[d]=float(r[p['sid']])
  n=p.get('growth',0) or p.get('difference',0);out={}
  if n:
   for d,v in vals.items():
    yy,mm=divmod(int(d[:4])*12+int(d[5:7])-1-n,12);old=vals.get(period(f'{yy}-{mm+1:02d}'))
    if old is not None and (old or not p.get('growth')):out[d]=round(100*(v/old-1) if p.get('growth') else v-old,8)
   vals=out
  return sorted(vals.items())
 if p['kind']=='ports':
  features=json.loads(body).get('features',[])
  return sorted((r['date'], float(r['import'])+float(r['export'])) for f in features if (r:=f['attributes'])['ISO3']==p['iso'] and r.get('import') is not None and r.get('export') is not None)
 if p['kind']=='my':
  vals={}
  for r in csv.DictReader(io.StringIO(body.decode('utf-8-sig'))):
   if any(r.get(k)!=v for k,v in p.get('where',{}).items()) or not r.get(p['field']):continue
   d=r['date']
   ds=period(d[:7]) if p['freq']=='M' else period(d[:4]+'-Q'+str((int(d[5:7])-1)//3+1))
   vals[ds]=float(r[p['field']])
  if p.get('diff'):
   return [(d,round(v-vals[period(f'{yy}-{mm+1:02d}')],7)) for d,v in sorted(vals.items()) for yy,mm in [divmod(int(d[:4])*12+int(d[5:7])-2,12)] if period(f'{yy}-{mm+1:02d}') in vals]
  return sorted(vals.items())
 raise ValueError(p['kind'])
