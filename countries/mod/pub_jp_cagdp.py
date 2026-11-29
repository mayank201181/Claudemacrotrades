"""Combine two quarterly seasonally adjusted releases with publisher-reported units."""
import calendar,json,re
from datetime import date
def parse(body,row):
 reply=json.loads(body)['GET_STATS'];inf=reply['STATISTICAL_DATA'];data=inf['DATA_INF']['DATA_OBJ']
 if str(reply['RESULT']['status'])!='0' or len(data)!=int(inf['RESULT_INF']['TOTAL_NUMBER']):raise ValueError('Incomplete e-Stat table')
 p=row['params'];out={p['ca']:{},p['gdp']:{}}
 for obj in data:
  v=obj['VALUE'];key=v['@indicator']
  if key not in out or (v['@cycle'],v['@regionCode'],v['@isSeasonal'])!=('2','00000','2'):continue
  if v['@unit']!= {p['ca']:'121',p['gdp']:'122'}[key]:raise ValueError('Changed current-account or GDP currency scale')
  q=re.fullmatch(r'(\d{4})([1-4])Q00',v['@time'])
  if not q or v['$'] in ('','-'):continue
  y,m=int(q[1]),int(q[2])*3;out[key][date(y,m,calendar.monthrange(y,m)[1]).isoformat()]=float(v['$'])
 # CA is quarterly 100 million yen, nominal GDP annualized billion yen.
 return sorted((d,40*out[p['ca']][d]/out[p['gdp']][d]) for d in out[p['ca']].keys()&out[p['gdp']].keys() if out[p['gdp']][d]>0)
