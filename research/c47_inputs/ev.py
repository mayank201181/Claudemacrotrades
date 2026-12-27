import csv,pandas as pd,re
from types_ import T
ff=pd.read_csv('/home/user/amedrycki/forexfactoryscraper/forex_factory_history.csv',header=None,names='t cur imp ev act fc prev'.split(),dtype=str)
ff['t']=pd.to_datetime(ff.t,utc=True,errors='coerce')
c3=pd.read_csv('/tmp/d/research/c03/events.csv',usecols=['event','release_utc'],dtype=str); c3['t']=pd.to_datetime(c3.release_utc,utc=True,errors='coerce')
el=pd.read_csv('/mnt/project-files/event_library/event_calendar.csv',dtype=str); el['t']=pd.to_datetime(el.ts_utc,utc=True,errors='coerce')
import json
tv=pd.DataFrame(json.load(open('/home/user/worrawoot-git/economic-calendar/data.json'))['events']); tv['t']=pd.to_datetime(tv.date,utc=True)
now=pd.Timestamp('2026-12-26',tz='UTC'); rows=[]
for k,v in T.items():
    ts=[]
    for s in v['src']:
        if s[0]=='FF': x=ff[(ff.cur==s[1])&(ff.ev.str.strip()==s[2])].t
        elif s[0]=='C3': x=c3[c3.event==s[1]].t
        else: x=el[el.event_type==s[1]].t
        ts+=list(x.dropna())
    for c,ti in v['tv'][:1]:   # adds December 2026
        x=tv[(tv.country==c)&(tv.title==ti)].t; ts+=[a for a in x if a>pd.Timestamp('2026-12-04',tz='UTC')]
    ts=sorted({a for a in ts if pd.Timestamp('2010-01-01',tz='UTC')<a<now})
    out=[]
    for a in ts:
        if out and (a-out[-1]).total_seconds()<72000: continue
        out.append(a)
    if k=='US_CLAIMS' or 1: rows+= [(k,a) for a in out]
E_=pd.DataFrame(rows,columns=['type','t']); E_.to_pickle('/tmp/w/events.pkl')
if __name__=='__main__':
    y=E_[E_.t>='2024-12-26']
    d=pd.DataFrame({'all':E_.groupby('type').size(),'2y':y.groupby('type').size(),'last':E_.groupby('type').t.max().astype(str).str[:16]}).fillna(0); print(d.reindex(list(T)).to_string())
    have=set(zip(tv.country,tv.title)); print('TV missing:',[(k,x) for k,v in T.items() for x in v['tv'] if x not in have])
