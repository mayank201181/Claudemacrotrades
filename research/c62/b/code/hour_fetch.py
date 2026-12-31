"""Retrieve public hourly candles. Run from pack. Raw HTTP stays in work/h4."""
from pathlib import Path
import json, time, datetime as dt, requests, sys
cache=Path('work/h4')
cache.mkdir(exist_ok=True,parents=True)
FX='EURUSD GBPUSD AUDUSD NZDUSD USDJPY USDCHF USDCAD USDNOK USDSEK'.split()
start=dt.datetime(2026,12,31,0,tzinfo=dt.timezone.utc)
def request(path,url,params):
    if path.exists():return path.read_bytes()
    r=None
    for attempt in range(3):
        try:
            r=requests.get(url,params=params,headers={'User-Agent':'Mozilla/5.0',**({'Referer':'https://freeserv.dukascopy.com/'} if 'dukas' in url else {})},timeout=26)
            if r.status_code==200 and len(r.content)>50:
                path.write_bytes(r.content)
                time.sleep(.18)
                return r.content
            if r.status_code in [404,400,422]:break
        except requests.RequestException as exc:
            print(exc)
        time.sleep(1+attempt)
    print('unavailable',path,r.status_code if r is not None else '',r.text[:180] if r is not None else '')
    return None
def yahoo(sym):
    path=cache/(sym+'.json')
    data=request(path,'https://query1.finance.yahoo.com/v8/finance/chart/'+sym,dict(interval='60m',range='730d'))
    if data:
        x=json.loads(data)['chart']['result'][0]
        ts=x.get('timestamp',[])
        if not ts:return print(sym,'empty')
        print(sym,len(ts),*[dt.datetime.fromtimestamp(t,dt.timezone.utc).isoformat() for t in (ts[0],ts[-1])],x['meta'].get('shortName'))
def duka(sym,pages):
    cursor=int(start.timestamp())
    for j in range(pages):
        path=cache/(sym+'_'+str(cursor)+'.js')
        params=dict(path='chart/json3',instrument=sym[:3]+'/'+sym[3:],offer_side='BID',interval='1HOUR',time_direction='P',last_update=cursor*1000,limit=30000,splits='true',stocks='true',jsonp='a45')
        data=request(path,'https://freeserv.dukascopy.com/2.0/index.php',params)
        if not data:break
        rows=[row for row in json.loads(data.strip()[4:-2]) or [] if isinstance(row,list) and len(row)==6]
        if not rows:break
        first=min(row[0] for row in rows)//1000
        print(sym,len(rows),dt.datetime.fromtimestamp(first,dt.timezone.utc).isoformat())
        if first>=cursor or first<=946684800:break
        cursor=first-1
if __name__=='__main__':
    for arg in sys.argv[1:]:
        if arg.startswith('duka:'):
            _,symbol,pages=arg.split(':')
            duka(symbol,int(pages))
        else:yahoo(arg)
