"""Join the frozen activity roster to prices. Report observable windows separately."""
from functools import lru_cache
import json
import numpy as np
import pandas as pd
from common import state, nearest, END, y2, FIELDS, AUDIT, NY
from t03_sources import yahoo
from t04_inputs import W,D
from t04_calendar import TRADE,DAY
from t04_rates import inputs,step,classify

CODES={'TU':'042601','US2Y':'042601','DXY':'098662','SPX':'13874+'}
CLOCK=['prior_C0','last_C0','C0_C1','last_C1','prior_C1']
MIN=pd.Timedelta(minutes=1)


def write(x,file):
    x.to_csv(D/('t04_'+file+'.csv'),index=False,float_format='%.6f')


def yahoo5(name):
    j=json.loads((W/(name+'5m')).read_text() if name.startswith('ZQ') else
                 (W/(name+'_5m.json')).read_text())['chart']['result'][0]
    t=pd.to_datetime(j['timestamp'],unit='s',utc=True).tz_convert(NY).tz_localize(None)+5*MIN
    return pd.Series(j['indicators']['quote'][0]['close'],index=t).dropna()


@lru_cache(None)
def intraday(k):
    if k=='TU':
        from t01_marks import WORK,yahoo as note_yahoo
        z=pd.read_csv(WORK/'TU.csv')
        z=z[(z.Volume.gt(0)|z.High.gt(z.Low)) & z.Close.between(z.Low,z.High)]
        t=pd.to_datetime(z.Date+' '+z.Time,format='%m/%d/%Y %H:%M')+60*MIN
        v=pd.Series(z.Close.values,index=t).sort_index()
        v=pd.concat([v,note_yahoo('ZT','5m')])
        assert v.index.is_unique
        return v
    if k=='DXY':
        z=pd.read_csv(W/'dxy.csv',usecols=['timestamp','close'])
        t=pd.to_datetime(z.timestamp,utc=True).dt.tz_convert(NY).dt.tz_localize(None)+5*MIN
        v=pd.Series(z.close.values,index=t)
    else:
        z=pd.read_csv(W/'spx.csv',usecols=['DateTime','Close'])
        v=pd.Series(z.Close.values,index=pd.to_datetime(z.DateTime))
    v=pd.concat([v,yahoo5(k.lower())])
    assert v.index.is_monotonic_increasing and v.index.is_unique
    return v


def panel():
    p=pd.read_csv(D/'t04_pricing.csv',parse_dates=['date','meeting','pre','next','final_date'],index_col='date')
    q=pd.read_csv(D/'t04_clusters.csv',parse_dates=['date','start','first'],index_col='date')
    e=pd.read_csv(D/'t04_releases.csv',parse_dates=['date'])
    e=e[e.eligible]
    last=e[e.activity].groupby('date').timestamp.last().str[11:16]
    p=p.join(last.rename('release'),how='inner')
    p=p.join(q.drop(columns=['pre','next','meeting','release']))
    p['sample']=np.select([p.episode.eq(True),p.episode.eq(False)],['cluster','repeat'],default='ordinary')
    p['C1_Fed']=p.next.eq(p.meeting)
    roster=p.loc[p['sample'].ne('ordinary')].copy()
    roster['pre_first']=TRADE[TRADE.searchsorted(roster['first'])-1]
    roster['pre_first_bp']=[step(a,b) for a,b in zip(roster.pre_first,roster.meeting)]
    roster['first_bin']=roster.pre_first_bp.map(classify)
    roster['full_change']=roster.close_bp-roster.pre_first_bp
    write(roster[roster.episode.eq(True)].reset_index(),'episodes')
    return p,e


def change(k,a,b):
    return np.round(100*(a-b) if k=='US2Y' else 10000*(a/b-1),6)


def turn(k,x,p):
    log=[]
    for d,r in p.iterrows():
        i=x.index.searchsorted(d)-1
        for n in (5,21):
            if x.index[i-n].year==x.index[i].year:continue
            sub=x.iloc[i-n:i+1]
            a=sub[sub.index.year==sub.index[0].year]
            b=sub.loc[a.index[-1]:]
            log.append([k,d,'pre'+str(n),a.index[0],a.index[-1],b.index[-1],
                        change(k,a.iloc[-1],a.iloc[0]) if a.notna().all() else np.nan,
                        change(k,b.iloc[-1],b.iloc[0]) if b.notna().all() else np.nan])
        if pd.notna(r.next) and r.pre.year!=r.next.year:
            dec=r.pre if d.year!=r.pre.year else d
            log.append([k,d,'prior_C1',r.pre,dec,r.next,
                        change(k,x.get(dec,np.nan),x.get(r.pre,np.nan)),
                        change(k,x.get(r.next,np.nan),x.get(dec,np.nan))])
    return log


def market(k,x,p):
    z=p[['sample','release','pre','next','meeting','C1_Fed','bin','prior_bp','d0_bp','through1_bp','delivered']].copy()
    z['asset']=k
    s=state(x,CODES[k],early=k!='DXY',yield_asset=k=='US2Y')
    if k=='US2Y':s[['y5','y21']]=s[['w5','w21']].values
    pre=s.reindex(z.pre)
    pre.index=z.index
    z=z.join(pre)
    def val(i):return x.reindex(i).values
    z['prior']=val(z.pre)
    z['C0']=val(z.index)
    z['C1']=val(z.next)
    z[['mark','matched_C0','matched_C1']]=np.nan
    if k!='US2Y':
        v=intraday(k)
        stamp=z.index+pd.to_timedelta(z.release+':00')
        z['mark']=v.reindex(stamp).values
        if k=='SPX':
            z['matched_C0'],z['matched_C1']=z.C0,z.C1
        else:
            mark=(900 if k=='TU' else 1020)*MIN
            z['matched_C0']=v.reindex(z.index+mark).values
            z['matched_C1']=v.reindex(z.next+mark).values
    for col in CLOCK:
        a,b=col.split('_')
        if a=='last':
            z[col]=change(k,z['matched_'+b],z.mark).where(z.matched_C0.notna())
        else:
            z[col]=change(k,z[b],z[a]).where(z.C0.notna())
    return z,s.loc[END]


def summ(v):
    q=v.dropna().to_numpy()
    return [len(q),int((q>0).sum()),int((q<0).sum()),np.median(q) if len(q) else None,
            np.median(abs(q)) if len(q) else None]


STAT=['n','up','down','median','median_abs']


def tables(paths,target):
    rows=[]
    near=[]
    for k,h in paths.groupby('asset'):
        c=h[h['sample'].eq('cluster')]
        masks={'all':np.ones(len(c),bool)}
        for f in FIELDS:
            threshold={'pctile':50,'rv':1}.get(f,0)
            masks[f+' high']=c[f].gt(threshold)
            masks[f+' low']=c[f].lt(threshold)
            masks[f+' flat']=c[f].eq(threshold)
            masks[f+' NA']=c[f].isna()
        for b,part in [('all',c),('mostly',c[c.bin.eq('mostly')]),('none',c[c.bin.eq('none')]),
                       ('above15',c[c.prior_bp.gt(15)]),('observable',c[c.prior_bp.notna()])]:
            base=c if b=='all' else c[c.prior_bp.notna()]
            other=h[h['sample'].eq('ordinary')]
            if b in ['mostly','none']:other=other[other.bin.eq(b)]
            if b=='above15':other=other[other.prior_bp.gt(15)]
            if b=='observable':other=other[other.prior_bp.notna()]
            if b in ['all','mostly','none','above15']:
                hist=part.loc[part.prior_C1.notna() & (part.index<END)]
                near.append(nearest(hist,target.loc[k]).assign(pool=b))
            for window in CLOCK:
                ref=summ(base[window])
                ordinary=summ(other[window])
                parent=summ(part[window])
                for f,mask in masks.items():
                    if f!='all' and b=='observable':continue
                    sub=part if f=="all" else part.loc[mask]
                    if not len(sub):continue
                    rows.append([k,b,window,f,*summ(sub[window]),*parent,*ref,*ordinary])
    cols=['asset','pool','window','state']+[a+b for a in ('','pool_','base_','ordinary_') for b in STAT]
    write(pd.DataFrame(rows,columns=cols),'splits')
    write(pd.concat(near).reset_index(),'nearest')


def hike_stats(g):
    closed=g.dropna(subset=['delivered']).drop_duplicates('meeting')
    mark=g.close_bp.dropna()
    nxt=g.next_bp.dropna()
    return [len(g),len(closed),int((closed.delivered>0).sum()),len(mark),int((mark<=15).sum()),
            int((mark<=0).sum()),len(nxt),int((nxt<=15).sum()),int((nxt<=0).sum()),
            *summ(g.d0_bp),*summ(g.d1_bp),*summ(g.through1_bp),*summ(g.to_meeting_bp)]


def policy(p,e):
    px=pd.read_csv(D/'t04_pricing.csv',parse_dates=['date'],index_col='date')
    u=e[e.name.isin(['ISM-M','ISM-S','payrolls','CPI','core CPI'])].set_index('date').join(px,how='inner')
    u=u.join(p['sample'])
    write(u.reset_index(),'news')
    rows=[]
    for sample,g in [('cluster',p[p['sample'].eq('cluster')]),('ordinary',p[p['sample'].eq('ordinary')]),
                     ('incl repeats',p[p['sample'].ne('ordinary')]),
                     ('4 clocks',p[p['sample'].eq('cluster') & p.time_count.ge(4)]),
                     ('any activity',p),('any day',px[px.index.year>=2007])]+list(u.groupby('name')):
        for label,a in [('all',g)]+([('miss',g[g.miss.eq(True)]),('other',g[g.miss.eq(False)])] if 'miss' in g else []):
            for b,t in [('observable',a[a.prior_bp.notna()]),('mostly',a[a.bin.eq('mostly')]),
                        ('none',a[a.bin.eq('none')]),('multi',a[a.bin.eq('multi')]),
                        ('partial',a[a.bin.eq('partial')]),('above15',a[a.prior_bp.gt(15)])]:
                rows.append([sample,label,b,*hike_stats(t)])
    cols=['sample','surprise','pool','rows','decisions','hikes','C0','C0_below_or_at_15','C0_nonpositive',
          'C1','C1_below_or_at_15','C1_nonpositive']+[a+b for a in ('D0_','C1_','through1_','until_vote_') for b in STAT]
    write(pd.DataFrame(rows,columns=cols),'policy')
    robust=[]
    for sample,g in [('cluster',p[p['sample'].eq('cluster')]),('ordinary',p[p['sample'].eq('ordinary')]),
                     ('all activity',p),('all flags',p[p['sample'].ne('ordinary')])]+list(u.groupby('name')):
        for spec in ['C12','median5','exclude if sensitive']:
            t=g.copy()
            if spec=='median5':
                t['prior_bp']=t.stable_prior
                t['close_bp']=t.stable_close
            if spec=='exclude if sensitive':
                t=t[t.prior_bp.eq(t.stable_prior)]
            t['d0_bp']=t.close_bp-t.prior_bp
            t['through1_bp']=t.next_bp-t.prior_bp
            t['to_meeting_bp']=t.final_bp-t.prior_bp
            for b,a in [('mostly',t[(t.prior_bp>15)&(t.prior_bp<=25)]),('none',t[t.prior_bp<=0]),
                        ('above15',t[t.prior_bp>15]),('observable',t[t.prior_bp.notna()])]:
                robust.append([sample,spec,b,*hike_stats(a)])
    cols[1]='pricing'
    write(pd.DataFrame(robust,columns=cols),'sensitivity')


def main():
    p,e=panel()
    policy(p,e)
    assets={'US2Y':y2(),'SPX':yahoo('SPX').close.reindex(TRADE),'DXY':yahoo('DXY').close.reindex(TRADE)}
    from t01_scan import read as note_marks
    assets['TU']=note_marks('TU').state_c.reindex(TRADE)
    paths=[]
    targets={}
    year=[]
    audit=pd.DataFrame(assets).reindex(AUDIT)
    audit['session']=audit.index.isin(TRADE)
    ff,_,zq,jan,feb=inputs()
    audit['EFFR']=ff
    for j,s in zip(['ZQ=F','ZQF27.CBT','ZQG27.CBT'],[zq,jan,feb]):
        audit[j]=100-s
        audit[j+'_15NY']=yahoo5(j).reindex(audit.index+900*MIN).values
    for k,x in assets.items():
        z,t=market(k,x,p)
        paths.append(z)
        targets[k]=t
        year+=turn(k,x,p)
        for d,r in z.loc[(z.next.dt.year>z.index.year)&z.last_C1.notna()].iterrows():
            year.append([k,d,'last_C1',d,d,r.next,r.last_C0,change(k,r.matched_C1,r.matched_C0)])
        if k!='US2Y':
            v=intraday(k)
            audit[k+'_bars']=v.groupby(v.index.normalize()).size()
    audit.to_csv(D/'t04_audit.csv',index_label='date',float_format='%.6f')
    frame=pd.concat(paths)
    target=pd.DataFrame(targets).T.rename_axis('asset')
    write(target.reset_index(),'targets')
    write(frame.reset_index(),'paths')
    tables(frame,target)
    write(pd.DataFrame(year,columns=['asset','date','window','start','dec31_or_last','end','first_bp','second_bp']),'year_turn')
    roster=[]
    for d,r in p[p.start.dt.year.lt(p.index.year)].iterrows():
        a=e[e.activity&e.date.between(r['first'],d)]
        for _,g in a.groupby(a.date.dt.year):
            roster.append([d,g.date.iloc[0],g.date.iloc[-1],len(g),int(g.miss.sum())])
    write(pd.DataFrame(roster,columns=['cluster','first','last','releases','misses']),'year_counts')
    print(audit.T,target.T)

if __name__=='__main__':main()
