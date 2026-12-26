"""Independent age and publisher checks. Relative movements are compared in RAM only."""
from collections import Counter
import csv
from datetime import datetime, timedelta, timezone
import io
import json
from urllib.error import HTTPError
from urllib.parse import quote
from urllib.request import Request,urlopen
from zoneinfo import ZoneInfo

import numpy as np
from books import INDEX,META,get,values

UTC=timezone.utc
NY=ZoneInfo('America/New_York')
NOW=datetime.now(UTC).replace(microsecond=0)
BUILD=datetime.fromisoformat(INDEX['cutoff'])
def pull(target,url):
    target.update(url=url,checked_utc=datetime.now(UTC).isoformat(timespec='seconds'))
    with urlopen(Request(url,headers={'User-Agent':'MacroDesk public audit / C06'}),timeout=35) as f:
        target['http']=f.status
        return f.read()

def due(asset,now):
    meta=META[asset]
    return max(label for t,label in INDEX['clocks'][meta['clock']] if t<=now.timestamp())

def rates(output,cc):
    us=cc=='US'
    maturities=(2,5,10,30)
    url=('https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates'
         f'.csv/{BUILD.year}/all?type=daily_treasury_yield_curve&field_tdr_date_value={BUILD.year}&page&_format=csv') if us else (
        'https://www.mof.go.jp/english/policy/jgbs/reference/interest_rate/jgbcme.csv')
    stream=csv.reader(io.StringIO(pull(output,url).decode('utf-8-sig',errors='replace')))
    suffix=' Yr' if us else 'Y'
    headers=next(line for line in stream if '10'+suffix in line)
    fields=[headers.index(str(n)+suffix) for n in maturities]
    dated={}
    for row in stream:
        try:
            d=datetime.strptime(row[0],'%m/%d/%Y' if us else '%Y/%m/%d').date().isoformat()
            dated[d]=np.array([float(row[i])*100 for i in fields])
        except (ValueError,IndexError):continue
    output['publisher_last']=max(dated)
    symbols=[a for a in META if a.startswith(cc) and META[a].get('packed') and META[a]['group']=='Rates']
    output['symbols']=len(symbols)
    output['published_last']=META[cc+'10Y']['last']
    output['expected_now']=due(cc+'10Y',NOW)
    bad={}
    n=0
    for symbol in symbols:
        d,v,_=values(symbol)
        ids=[maturities.index(int(n)) for n in symbol[2:].split('Y') if n]
        q=[]
        for label,row in sorted(dated.items()):
            if np.datetime64(label)>d[-1] or np.datetime64(label) not in d:continue
            take=row[ids]
            reference={1:[1],2:[-1,1],3:[-1,2,-1]}[len(ids)]
            q.append((take@reference,v[np.searchsorted(d,np.datetime64(label))]))
        ratios=np.diff(np.array(q),axis=0)
        off=int(np.count_nonzero(abs(ratios[:,1]-ratios[:,0])>2e-6))
        n+=len(ratios)
        if off:bad[symbol]=off
    output.update(differences_checked=n,mismatches=bad)

def spot(output,symbol,ticker):
    url='https://query1.finance.yahoo.com/v8/finance/chart/'+quote(ticker)+'?interval=60m&range=3mo&includePrePost=false'
    row=json.loads(pull(output,url))['chart']['result'][0]
    assert row['meta']['symbol']==ticker
    closes=row['indicators']['quote'][0]['close']
    hours={}
    for t,c in zip(row['timestamp'],closes):
        stamp=datetime.fromtimestamp(t,UTC)
        if not c or stamp+timedelta(hours=1)>NOW:continue
        start=stamp.astimezone(NY)
        if start.minute or start.second:continue
        end=start.replace(hour=17)
        if start.hour>=17:end+=timedelta(days=1)
        if end.weekday()<5:hours.setdefault(end.date().isoformat(),{})[start.hour]=c
    valid={s:v[16] for s,v in hours.items() if len(v)==24}
    days,rel,_=values(symbol)
    common=np.array([str(t) for t in days if str(t) in valid])
    a=np.array([valid[s] for s in common])
    b=rel[np.searchsorted(days,common.astype('datetime64[D]'))]
    absolute_bp=1e4*abs(np.diff(a)/a[:-1]-np.diff(b)/b[:-1])
    output.update(secondary_24h_last=max(valid),published_last=str(days[-1]),expected_now=due(symbol,NOW),
                  secondary_common_returns=len(absolute_bp),median_absolute_return_difference_bp=round(float(np.median(absolute_bp)),3),
                  source=META[symbol]['source'])

def views():
    r={}
    for page in get('analogs','macro.json')['data']:
        field=page['id'].removeprefix('macro-broad-input-')
        symbol={'DXY':'DXY','Oil':'WTI','2s10s':'US2Y10Y'}.get(field)
        if not symbol:continue
        p=page['lines'][0]
        assert p['end'][:7]==META[symbol]['last'][:7]
        r[field]=dict(market=symbol,state_label=p['end'],latest_published_input=META[symbol]['last'],
                      expected=due(symbol,NOW),note_discloses_date=META[symbol]['last'] in p['note'])
    return r

def main():
    ready=[a for a in META if META[a].get('rev')]
    assert all(META[a]['last']<=due(a,BUILD) for a in ready)
    t=Counter(META[a]['clock'] for a in ready if META[a]['last']<due(a,NOW))
    blocked=[dict(symbol=a,status='source_blocked',reason=m['issue'],alternative='UK zero-curve releases are different tenors and definitions. No equivalent par series verified.')
             for a,m in META.items() if '403' in str(m.get('issue'))]
    report=dict(checked_utc=NOW.isoformat(),published_cutoff=INDEX['cutoff'],available=len(ready),
                late_at_build=sum(META[a]['last']<due(a,BUILD) for a in ready),late_at_check=sum(t.values()),
                late_counts_by_clock=t,published_refusals=blocked,macro_daily_inputs=views())
    for key,fn in [('Treasury',lambda o:rates(o,'US')),('MOF',lambda o:rates(o,'JP')),
                   ('EURUSD',lambda o:spot(o,'EURUSD','EURUSD=X')),('USDJPY',lambda o:spot(o,'USDJPY','JPY=X'))]:
        row=report[key]={}
        try:fn(row)
        except HTTPError as exc:
            row.update(http=exc.code,status='source_blocked' if exc.code in (401,403,429,451) else 'http_error')
            if row['status']=='source_blocked':break
    print(json.dumps(report,indent=2))

if __name__=='__main__':main()
