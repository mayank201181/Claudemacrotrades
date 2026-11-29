import calendar,re,json
from datetime import date,datetime
from cc_sea import tables
from detail_micro import period
def parse(b,r):
 p=r['params']
 if p['kind']=='can':
  j=json.loads(b)
  return [(period(x['d'][:4]+'-Q'+str((int(x['d'][5:7])-1)//3+1)),float(x[p['sid']]['v'])) for x in j['observations'] if x.get(p['sid'],{}).get('v')]
 if p['kind']=='thai':
  rs=tables(b);header=next(x[2:] for x in rs if len(x)>2 and re.fullmatch(r'(?:Q[1-4]/\d{4}|[A-Z]{3} \d{4})(?: [a-z]+)?',x[2]))
  row=next(x for x in rs if len(x)>=3 and x[0]==p['id'] and x[1]==p['label'])
  out=[]
  for k,v in zip(header,row[2:]):
   m=re.fullmatch(r'(Q[1-4])/(\d{4})(?: [a-z]+)?',k)
   if m:d=period(m[2]+'-'+m[1])
   else:
    m=re.fullmatch(r'([A-Z]{3} \d{4})(?: [a-z]+)?',k)
    if not m:continue
    ds=datetime.strptime(m[1],'%b %Y');d=period(ds.strftime('%Y-%m'))
   if re.fullmatch(r'[-+]?[0-9,.]+',v):out.append((d,float(v.replace(',',''))))
  return sorted(out)
 raise ValueError(p['kind'])
