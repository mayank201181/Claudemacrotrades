"""Singleton Eurostat statistical tables, with an explicit published unit conversion."""
from datetime import date
import json,calendar
def parse(body,row):
 p=row['params'];obj=json.loads(body);ds=obj['dimension']
 if any(len(v['category']['index'])!=1 for k,v in ds.items() if k!='time'):raise ValueError('Expected a singleton Eurostat series')
 tm=ds['time']['category']['index'];vals=obj['value'];pts={}
 for per,idx in tm.items():
  v=vals.get(str(idx)) if isinstance(vals,dict) else vals[idx]
  if v is None:continue
  yr,s=per.split('-');mo=int(s[1:])*3 if s.startswith('Q') else int(s)
  pts[int(yr)*12+mo-1]=float(v)
 scale=p.get('scale',1)
 if p.get('base'):
  base=[v for t,v in pts.items() if t//12==p['base']]
  if len(base)!=12:raise ValueError('12 monthly observations needed for rebase')
  scale*=100/(sum(base)/12)
 out=[]
 for t,v in sorted(pts.items()):
  yr,m=divmod(t,12);m+=1
  if p.get('diff'):
   if t-3 not in pts:continue
   v-=pts[t-3]
  out.append((date(yr,m,calendar.monthrange(yr,m)[1]).isoformat(),v*scale))
 return out
