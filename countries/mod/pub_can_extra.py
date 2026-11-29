"""StatCan Web Data Service vectors, native monthly series / quarterly means."""
import calendar,datetime,json
from collections import defaultdict
def parse(body,row):
 p=row['params'];data=json.loads(body)
 matches=[r for r in data if r.get('status')=='SUCCESS' and str(r['object'].get('vectorId'))==str(p['vector'])]
 if len(matches)!=1:raise ValueError('Missing or ambiguous WDS vector.')
 vals={d['refPer']:float(d['value']) for d in matches[0]['object']['vectorDataPoint'] if d.get('value') is not None}
 if p.get('base_year'):
  base=[v for d,v in vals.items() if d[:4]==str(p['base_year'])]
  if len(base)!=12:raise ValueError('Incomplete index reference year.')
  factor=100*12/sum(base);vals={d:v*factor for d,v in vals.items()}
 if p.get('quarter'):
  groups=defaultdict(list)
  for d,v in vals.items():
   y,m=map(int,d[:7].split('-'));q=(m-1)//3+1;groups[y,q].append(v)
  vals={f'{y:04d}-{q*3:02d}':sum(vs)/3 for (y,q),vs in groups.items() if len(vs)==3}
 out={}
 for d,v in vals.items():
  y,m=map(int,d[:7].split('-'));out[datetime.date(y,m,calendar.monthrange(y,m)[1]).isoformat()]=v
 return sorted(out.items())
