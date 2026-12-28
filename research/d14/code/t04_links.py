"""Map the US close to earlier Asian marks, then walk forward on each venue's own clock."""
import json
import math
import pandas as pd
import numpy as np
from t04_gaps import read
from references import noon
from t04_freeze import prices,RULES
from t04_verify import T,W,SIG,save,price,get,SMH_URL,NY

MAIN=['^KS11','^TWII','KRW=X','TWDREF','^N225','^SPXEW']
EXTRA=['RSP','RSP_ADJ','KRW_H10']
H=(1,2,3,5,10,20)
FX=['KRW=X','TWDREF','KRW_H10']

def day_series(sym):
    if sym=='KRW_H10':return noon('KRW')
    if sym!='RSP_ADJ':
        return price(sym)
    raw=json.loads(get(SMH_URL.replace('/SMH?', '/RSP?'),'04_rsp_actions'))['chart']['result'][0]
    idx=pd.to_datetime(raw['timestamp'],unit='s',utc=True).tz_convert(NY).tz_localize(None).normalize()
    q=pd.Series(raw['indicators']['adjclose'][0]['adjclose'],index=idx).loc[:SIG]
    assert q.index.equals(price('RSP').index)
    return q

def venue(sym,us):
    y=day_series(sym)
    dates=y.index
    px=y.to_numpy()
    t=us[us>='1995']
    earlier=us.take(us.get_indexer(t)-5)
    side=1 if sym in FX else -1
    n=len(y)
    anchor=dates.searchsorted(t,'right')-1
    prev=dates.searchsorted(earlier,'right')-1
    # An absent date is not a tradable session. An explicit blank remains on the path.
    invalid=(~np.isfinite(px))|(px<=0)
    gap=dates.to_series().diff().dt.days.gt(12).to_numpy()
    missing=np.cumsum(invalid)
    jumps=np.cumsum(gap)
    def path(i,j,allow):
        a=i.clip(0,n-1)
        b=j.clip(0,n-1)
        ok=(i>=0)&(j<n)&(j>=i)&allow&~invalid[a]&(missing[a]==missing[b])&(jumps[a]==jumps[b])
        return ok,np.where(ok,100*(px[b]/px[a]-1),np.nan)
    valid=(anchor>=0)&((t-dates.take(anchor.clip(0,n-1))).days<=11)
    previous=(prev>=0)&((earlier-dates.take(prev.clip(0,n-1))).days<=11)
    sd=(100*y.pct_change(fill_method=None)).rolling(20).std().to_numpy()
    vals={'asset':sym,'date':t,'start':dates.take(prev.clip(0,n-1)).where(previous),
          'anchor':dates.take(anchor.clip(0,n-1)).where(valid),
          'sigma20':np.where(valid,sd[anchor.clip(0,n-1)],np.nan)}
    def interval(i,j,allow,k):
        ok,ret=path(i,j,allow)
        a=i.clip(0,n-1)
        b=j.clip(0,n-1)
        last=dates.searchsorted(pd.to_datetime(dates.take(a).year.astype(str)+'-12-31'),'right')-1
        turn=ok&(b>last)
        vals[k+'end']=dates.take(b).where(allow&(i>=0)&(j<n))
        vals[k+'pct']=ret
        vals[k+'weak']=np.where(ok,(ret*side>0).astype(float),np.nan)
        vals[k+'turn']=dates.take(last).where(turn)
        vals[k+'dec']=np.where(turn,100*(px[last]/px[a]-1),np.nan)
        vals[k+'jan']=np.where(turn,100*(px[b]/px[last]-1),np.nan)
        assert np.allclose(100*((1+vals[k+'dec'][turn]/100)*(1+vals[k+'jan'][turn]/100)-1),ret[turn])
        return ok,ret
    interval(prev,anchor,valid&previous&(anchor>prev),'formation_')
    for name in ['sign','sigma']:
        vals['first_'+name]=np.full(len(t),np.nan)
    for h in range(1,max(H)+1):
        if h in H:
            good,r=interval(anchor,anchor+h,valid,f'h{h}_')
        else:
            good,r=path(anchor,anchor+h,valid)
        for name,level in [('sign',0),('sigma',vals['sigma20'])]:
            old=vals['first_'+name]
            alive=good&np.isfinite(level)
            new=alive&np.isnan(old)&(r*side>level)
            old[new]=h
            if h in H:
                vals[f'h{h}_any_'+name]=np.where(alive,np.isfinite(old).astype(float),np.nan)
                vals[f'h{h}_delay_'+name]=np.where(alive,old,np.nan)
    out=pd.DataFrame(vals)
    return out

def report(b,h,prefix):
    k='formation_' if h==0 else 'h'+str(h)+'_'
    ret=b[k+'pct']
    valid=ret.notna()
    n=valid.sum()
    out={prefix+'n':n,prefix+'weak':b[k+'weak'].sum(),
         prefix+'median_pct':ret.median() if n else np.nan}
    if h:
        for level in ['sign','sigma']:
            a=b[k+'any_'+level]
            d=b[k+'delay_'+level]
            out.update({prefix+level+'_n':a.count(),prefix+'first_'+level:a.sum(),
                        prefix+'delay_'+level:d.median() if d.notna().any() else np.nan})
    return out

def summary(a):
    observations=[]
    f=read()
    f=f[f['first']&f.group.isin(RULES)]
    for sym,x in a.groupby('asset'):
        x=x[x.date.lt(SIG)].set_index('date')
        for era in ['all','1995-2015','2016+']:
            era_x=x if era=='all' else x[(x.index.year>=2016)==(era=='2016+')]
            for cond in ['all','held_up']:
                b=era_x if cond=='all' else era_x[era_x.formation_weak.eq(0)]
                for h in ([0,*H] if cond=='all' else H):
                    ref=report(b,h,'all_')
                    for group in RULES:
                        if cond=='held_up' and group not in ['fixed','p90','p95']:continue
                        q=b[b.index.isin(f.date[f.group.eq(group)])]
                        s=report(q,h,'')
                        k='formation_' if h==0 else 'h'+str(h)+'_'
                        dates=q.index[q[k+'pct'].notna()]
                        if 0<len(dates)<=10 and ref['all_n']:
                            p=ref['all_weak']/ref['all_n']
                            j=int(s['weak'])
                            n=len(dates)
                            rg=range(j,n+1) if j>=n*p else range(j+1)
                            s['iid_chance']=sum(math.comb(n,i)*p**i*(1-p)**(n-i) for i in rg)
                            s['thin']='THIN'
                            s['dates']=' '.join(dates.strftime('%Y-%m-%d'))
                        observations.append(dict(group=group,asset=sym,era=era,condition=cond,h=h,**s,**ref))
    return pd.DataFrame(observations)

def run():
    us=prices().index
    extra=[]
    for k in EXTRA:
        y=day_series(k)
        row=dict(asset=k,first=y.first_valid_index(),last=y.last_valid_index(),missing=y.isna().sum())
        for t in pd.date_range('2026-12-22','2026-12-25'):
            row[str(t.date())]=y.get(t,'absent')
        extra.append(row)
    save(pd.DataFrame(extra),'links_audit')
    records=pd.concat([venue(k,us) for k in MAIN+EXTRA],ignore_index=True)
    f=read()
    f=f[f['first']&f.group.isin(RULES)]
    sample=records[records.date.isin(f.date)].copy()
    sample['groups']=sample.date.map(f.groupby('date').group.agg(' '.join))
    save(sample,'linked_paths')
    save(sample[sample.date.eq(SIG)],'links_now')
    s=summary(records)
    save(s,'linked')
    signs=records[records.asset.isin(MAIN)].pivot(index='date',columns='asset',values='formation_weak')
    signs['weak_count']=signs[MAIN].sum(axis=1,min_count=6)
    signs['asia_count']=signs[['^KS11','^TWII','^N225']].sum(axis=1,min_count=3)
    signs.to_pickle(W/'signs.pkl')
    print(sample[sample.date.eq(SIG)][['asset','anchor','formation_pct','h1_end','h1_pct','sigma20']].round(3).to_string(index=False))
    print(s.query('group=="fixed" and era=="all" and condition=="all" and h in [1,5,20]')[['asset','h','n','weak','median_pct','all_n','all_weak','all_median_pct']].round(2).to_string(index=False))

if __name__=='__main__':run()
