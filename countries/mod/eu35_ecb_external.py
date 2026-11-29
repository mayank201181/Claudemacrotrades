"""ECB quarterly EA21 balance of payments. Both official legs use the normal fetch framework."""
import calendar,csv,io
from datetime import date
def observations(body,expected_key):
 out={}
 for r in csv.DictReader(io.StringIO(body.decode('utf-8-sig'))):
  if r['KEY']!=expected_key or not r.get('OBS_VALUE'):continue
  if r['TIME_PERIOD'] in out:raise ValueError('ECB duplicate period')
  out[r['TIME_PERIOD']]=float(r['OBS_VALUE'])
 if not out:raise ValueError('No observations for requested ECB series')
 return out
def discover(body,row):
 p=row['params'];row['_ecb_auxiliary']=observations(body,p['aux_key'])
 return p['flow_url']
def parse(body,row):
 p=row['params'];aux=row['_ecb_auxiliary'];flows=observations(body,p['flow_key']);out=[]
 for t in sorted(flows.keys() & aux.keys()):
  y,q=t.split('-Q');m=int(q)*3;d=date(int(y),m,calendar.monthrange(int(y),m)[1]).isoformat()
  v=flows[t]
  result=v*aux[t]/1000 if p['calculation']=='usd' else 100*v/aux[t]
  out.append((d,result))
 return out
