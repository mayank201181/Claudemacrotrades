"""e-Stat Statistics Dashboard official connected METI index for industrial production."""
import calendar,json,re
from datetime import date
def parse(body,row):
 reply=json.loads(body)['GET_STATS']
 if str(reply['RESULT']['status'])!='0':raise ValueError('e-Stat reported an API error')
 data=reply['STATISTICAL_DATA'];stat=data['TABLE_INF']['STAT_NAME']
 if not any(s.get('@code')=='00550300' and s.get('$')=='Indices of Industrial Production' for s in stat):raise ValueError('Unexpected statistical survey')
 records=data['DATA_INF']['DATA_OBJ']
 if len(records)!=int(data['RESULT_INF']['TOTAL_NUMBER']):raise ValueError('Incomplete API result')
 out={};flags={}
 for obj in records:
  rr=obj['VALUE']
  if (rr['@indicator'],rr['@stat'],rr['@regionCode'],rr['@cycle'],rr['@isSeasonal'])!=(row['params']['code'],'00550300','00000','1','2'):continue
  if not re.fullmatch(r'\d{6}00',rr['@time']):raise ValueError('Unknown monthly reference date.')
  if rr['$'] in ('','-', '…'):continue
  y,m=int(rr['@time'][:4]),int(rr['@time'][4:6]);d=date(y,m,calendar.monthrange(y,m)[1]).isoformat();v=float(rr['$']);isfinal=rr.get('@isProvisional')=='0'
  if d in out and isfinal==flags[d] and v!=out[d]:raise ValueError('Conflicting same-vintage observations')
  if d not in out or isfinal:out[d]=v;flags[d]=isfinal
 return sorted(out.items())
