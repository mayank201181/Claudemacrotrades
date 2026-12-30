"""Before event selection, independently check latest levels and SMH distributions."""
import json
from common import get, yahoo, ROOT, CUT
from markets import SMH_URL, price
import pandas as pd
import numpy as np

T=ROOT/'tables'
W=ROOT/'.work'/'04'
W.mkdir(exist_ok=True,parents=True)
ASSETS=['^SOX','SMH','SMH_ADJ','^GSPC','^KS11','^TWII','KRW=X','TWDREF','^N225','^SPXEW','RSP','DX-Y.NYB','2y','10y','^VIX','MOVE_JOINT']
NY='America/New_York'
SIG=pd.Timestamp('2026-12-24')
def save(x,label):
    x.to_csv(T/f'04_{label}.csv',index=False,float_format='%.10g',date_format='%Y-%m-%d')

def verify():
    raw=json.loads(get(SMH_URL,'smh_corporate_actions'))['chart']['result'][0]
    ev=[]
    for kind,events in raw['events'].items():
        for _,e in events.items():
            when=pd.Timestamp(e['date'],unit='s',tz='UTC').tz_convert(NY)
            ev.append(dict(date=when.strftime('%Y-%m-%d'),kind=kind,amount=e.get('amount'),ratio=e.get('splitRatio')))
    actions=pd.DataFrame(ev).sort_values('date')
    save(actions,'smh_actions')
    print(actions.tail(6).to_string(index=False))
    eq=json.loads(get(SMH_URL.replace('/SMH?', '/RSP?'),'04_rsp_actions'))['chart']['result'][0]
    rsp=pd.DataFrame(eq['events']['dividends'].values())
    rsp['date']=pd.to_datetime(rsp.date,unit='s',utc=True).dt.tz_convert(NY).dt.tz_localize(None).dt.normalize()
    save(rsp,'rsp_cash')
    assert price('^SPXEW').equals(price('^SP500EW'))
    week=price('^GSPC').index[-6:]
    print(week)
    changes=[]
    for key in ASSETS:
        p=price(key).loc[:CUT]
        dat=p.loc['1995':]
        row=dict(asset=key,first=p.first_valid_index(),last=p.last_valid_index(),sessions_since_1995=len(dat),
                 blanks_since_1995=dat.isna().sum())
        for d in week.union(pd.date_range('2026-12-22','2026-12-25')):
            row[str(d.date())]=p.get(d,'absent')
        if p.reindex(week).notna().all():
            row['five_us_sessions_pct']=(p[week[-1]]/p[week[0]]-1)*100
        changes.append(row)
    save(pd.DataFrame(changes),'audit')
    print(pd.DataFrame(changes).to_string(index=False))
    events=actions[actions.date.between('2026-12-18','2026-12-24')]
    print(events)
    assert len(events)==1 and events.kind.eq('dividends').all()
    cash=events.amount.iloc[0]
    raw=price('SMH').reindex(week)
    adjusted=price('SMH_ADJ').reindex(week)
    p=raw.iloc[0]
    prior=raw.shift().at[pd.Timestamp(events.date.iloc[0])]
    ratio=prior/(prior-cash)
    adj=100*(adjusted.iloc[-1]/adjusted.iloc[0]-1)
    reconstructed=100*(raw.iloc[-1]*ratio/p-1)
    assert abs(adj-reconstructed)<.01
    summary=pd.DataFrame([dict(start=week[0],end=week[-1],raw_start=p,raw_end=raw.iloc[-1],prior_to_ex=prior,
                     distribution=cash,raw_pct=100*(raw.iloc[-1]/p-1),adjusted_pct=adj,reconstructed_pct=reconstructed,
                     simple_cash_in_hand_pct=100*((raw.iloc[-1]+cash)/p-1))])
    save(summary,'smh_check')
    print(summary.to_string(index=False))
if __name__=='__main__':verify()
