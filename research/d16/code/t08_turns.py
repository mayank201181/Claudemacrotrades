"""Event-day funding levels and rates, time to normalization, reserve outcomes."""
import numpy as np
import pandas as pd
import common as c
from t08_calendar import GRID,LAST,frozen
from t08_marks import tapes,LAUNCH
from t08_inputs import O

NAMES=['gap','bill4','bill13','standing','EURUSD_NY','EURUSD_ECB','USDJPY_NY']
FACTOR=dict(gap=1,bill4=100,bill13=100,standing=1)
CODES=dict(gap='134742',EURUSD_NY='099741',EURUSD_ECB='099741',USDJPY_NY='097741')
HORIZONS=['lead','d0','post1','post2','delta2']


def delta(a,x,b,e):
    if pd.isna(b) or pd.isna(e) or b not in x.index or e not in x.index: return np.nan
    z=x.loc[b:e]
    if len(z)==0 or z.isna().any(): return np.nan
    if a in FACTOR: return round(FACTOR[a]*(z.iloc[-1]-z.iloc[0]),8)
    return 100*(z.iloc[-1]/z.iloc[0]-1)


def recover(r,s):
    # First effective date at or below the D-10 level. Already back counts as zero.
    # Also include the first exact equality and the absolute 1bp band separately.
    horizon=s.loc[r.day:LAST]
    b=s[r.start]
    last=horizon.iloc[0]
    assert horizon.notna().all()
    row={'anchor_bp':b,'last_bp':last,'above':last>b,'observed_after':len(horizon)-1,
         'final5_high':s.loc[GRID[GRID.get_loc(r.day)-4]:r.day].max()}
    for key,hit in [('back',horizon<=b),('exact',horizon==b),('band',abs(horizon-b)<=1)]:
        ids=np.flatnonzero(hit)
        row[key+'_sessions']=ids[0] if len(ids) else np.nan
        row[key+'_date']=horizon.index[ids[0]] if len(ids) else pd.NaT
        end=row[key+'_date'] if len(ids) else LAST
        current=r.day
        # Record each leg of a wait spanning one or more December closes.
        segments=[]
        for y in range(r.day.year,end.year+1):
            stop=min(GRID[GRID.year==y][-1],end)
            cnt=GRID.get_loc(stop)-GRID.get_loc(current)
            if cnt>=0: segments.append(f'{y}={cnt}')
            current=stop
        row['wait_by_year' if key=='back' else key+'_by_year']=' / '.join(segments)
        if key=='back':
            row['censored']=not len(ids)
    for n in [1,2,5,10,21]:
        row[f'back_by_{n}']=int((horizon.iloc[:n+1]<=b).any()) if len(horizon)>n else np.nan
    return row


def stocks(r,w):
    base=w.index[w.index<=r.day][-1]
    limit=r.limit
    end=w.index[w.index<=limit][-1]
    complete=end+pd.Timedelta(days=7)>limit
    rec={'wed_before':base,'wed_end':end,'month_complete':complete}
    for var in ['reserves','credit','treasuries','fed_bills','tga','other_rrp','repo_stock']:
        z=w.loc[base:end,var]
        rec[var+'_bn']=z.iloc[0]
        rec[var+'_move_bn']=z.iloc[-1]-z.iloc[0] if complete and z.notna().all() else np.nan
        if var=='reserves':
            rec['above_any_week']=int(z.iloc[1:].max()>z.iloc[0]) if complete else np.nan
            rec['higher_after_month']=int(z.iloc[-1]>z.iloc[0]) if complete else np.nan
    return rec


def build():
    dates=frozen()
    tapes_by_name=tapes()
    g=tapes_by_name['gap']
    w=pd.read_csv(O/'t08_weekly.csv',index_col=0,parse_dates=[0])
    bills=pd.read_csv(O/'t08_outstanding.csv',index_col=0,parse_dates=[0]).bills_bn
    turns=[]
    for r in dates.itertuples():
        k=GRID.get_loc(r.day)
        row=r._asdict()
        del row['Index']
        row.update(anchor_bp=g[r.start],week_eff_bp=g[r.effective_week],week_known_bp=g[r.known_week],
                   minus5_bp=g[r.minus5],minus5_known_bp=g[r.known_minus5],
                   minus3_bp=g[GRID[k-3]],outstanding_bn=bills.get(pd.Timestamp(r.period)+pd.offsets.MonthEnd(0)))
        for key in ['week_eff','week_known','minus5','minus5_known','minus3']:
            row[key+'_high']=row[key+'_bp']>5
        if r.complete:
            row.update(recover(r,g))
            row.update(stocks(r,w))
            row['above5']=int(g[r.day]>5)
            row['published_pre_bp']=g[r.last_known_at_pre]
        for a,s in tapes_by_name.items():
            row[a+'_unit']=('USD bn' if a=='standing' else 'bp' if a in FACTOR else '%')
            for label,t in [('anchor',r.start),('previous',r.pre),('end',r.day),('after1',r.next1),('after2',r.next2)]:
                row[a+'_'+label]=s.get(t)
            for label,b,e in [('lead',r.start,r.day),('d0',r.pre,r.day),('post1',r.day,r.next1),
                              ('post2',r.day,r.next2),('delta2',r.next1,r.next2)]:
                # A Dec→Jan change begins from the final Dec close of the same series.
                if b.year!=e.year:
                    assert b==r.day and r.group=='year'
                    if b in s.index:
                        assert len(s.loc[b:pd.Timestamp(b.year,12,31)])==1
                row[a+'_'+label]=delta(a,s,b,e)
        if r.complete and r.day>=LAUNCH:
            sr=tapes_by_name['standing'].loc[r.day:r.next2]
            row['repo_any']=int(sr.iloc[0]>0)
            row['repo_gt_1bn']=int(sr.iloc[0]>1)
        turns.append(row)
    frame=pd.DataFrame(turns)
    frame.to_csv(O/'t08_turns.csv',index=False,float_format='%.9g')
    print(frame[frame.group=='year'][['period','anchor_bp','week_eff_bp','week_known_bp','minus5_bp',
              'minus3_bp','last_bp','back_sessions','standing_end','reserves_move_bn','credit_move_bn']].round(2).to_string(index=False))
    return frame


def state_fields(a,s):
    # SOFR publication dates, not unobservable same-day funding rates.
    if a=='gap': s=s.shift(1)
    if a in ['gap','standing']: s=s/100
    return c.state(s,code=CODES.get(a),early=(a=='EURUSD_ECB'),yield_asset=(a in FACTOR))


def prior_splits(a,s,pre):
    arms={}
    for t,series,key in [(a,s,'w'),('bill4',c.y2(),'y')]:
        if key=='y':
            end=series.index[series.index<=pre-pd.Timedelta(days=int(a=='EURUSD_ECB'))][-1]
        else: end=pre
        if end not in series.index: continue
        k=series.index.get_loc(end)
        for n in (5,21):
            if k<n: continue
            b=series.index[k-n]
            if b.year==end.year: continue
            mid=series.index[series.index.year==b.year][-1]
            nm=key+str(n)
            arms.update({nm+'_start':b,nm+'_turn':mid,nm+'_end':end,
                         nm+'_dec':delta(t,series,b,mid),nm+'_jan':delta(t,series,mid,end)})
    return arms


def states(frame):
    records=[]
    store=tapes()
    for a,s in store.items():
        marks=state_fields(a,s)
        for r in frame.itertuples():
            pre=r.pre if r.complete else c.END
            if pre in marks.index:
                prestate=marks.loc[pre].to_dict()
            else:
                prestate={v:np.nan for v in c.FIELDS}
            observed=s.shift() if a=='gap' else s
            labels=prior_splits(a,observed,pre)
            records.append(dict(period=r.period,date=r.day,group=r.group,asset=a,state_date=pre,
                   mark=observed.get(pre),**prestate,**labels,**{k:getattr(r,a+'_'+k) for k in HORIZONS},
                   level=getattr(r,a+'_end'),week_eff_bp=r.week_eff_bp,last_bp=r.last_bp,
                   back_sessions=r.back_sessions,back_by_2=r.back_by_2,reserves_move_bn=r.reserves_move_bn))
    data=pd.DataFrame(records)
    data.to_csv(O/'t08_state.csv',index=False,float_format='%.8g')
    results=[]
    for a,g in data.groupby('asset'):
        current=g[g.date>c.END].iloc[0]
        hist=g[g.date<=c.END]
        for kind,sample in [('all',hist),('years',hist[hist.group=='year'])]:
            q=c.nearest(sample,current)
            if len(q):
                results.append(q.assign(sample=kind,rank=range(1,len(q)+1)))
    near=pd.concat(results)
    near.to_csv(O/'t08_nearest.csv',index=False,float_format='%.8g')
    print(near.groupby(['asset','sample']).size().to_dict())
    return data


if __name__=='__main__':
    x=build()
    states(x)
