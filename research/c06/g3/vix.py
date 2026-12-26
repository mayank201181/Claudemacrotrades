"""Yahoo daily VIX as an aggregator cross-check. Cboe is source_blocked per G5."""
from datetime import datetime,timezone
import json
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from zoneinfo import ZoneInfo
from fresh import pull,get

def main(result):
    lines=[line for page in get('analogs','macro.json')['data'] if page['id'].endswith('-VIX') for line in page['lines']]
    start=min(line['start'] for line in lines)
    end=max(line['through'] for line in lines)
    seconds=lambda d:int(datetime.fromisoformat(d).replace(tzinfo=timezone.utc).timestamp())
    query=urlencode(dict(period1=seconds(start),period2=seconds(end)+86400,interval='1d',includePrePost='false'))
    data=json.loads(pull(result,'https://query1.finance.yahoo.com/v8/finance/chart/%5EVIX?'+query))['chart']['result'][0]
    assert data['meta']['symbol']=='^VIX' and data['meta']['dataGranularity']=='1d'
    daily={datetime.fromtimestamp(t,ZoneInfo('America/New_York')).date().isoformat():c
           for t,c in zip(data['timestamp'],data['indicators']['quote'][0]['close']) if c is not None}
    errors=[]
    for line in lines:
        for date,change in zip(line['dates'],line['y']):
            if date in daily and line['end'] in daily:errors.append(abs(daily[date]-daily[line['end']]-change))
    result.update(total_points=sum(len(line['y']) for line in lines),compared=len(errors),outside_half_tick=sum(x>.005 for x in errors))

if __name__=='__main__':
    result={}
    try:main(result)
    except (HTTPError,URLError) as e:result.update(status='source_blocked',reason=type(e).__name__)
    print(json.dumps(result,indent=2))
