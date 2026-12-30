"""D14 #11. Paired spot moves around a fixed, non-exhaustive takeover list.

python -B code/t11_freeze.py, inspect 11_gaps.csv, then python -B code/t11.py.
Reuses the C12 state and distance implementation. No interpolation or compressed
windows. Read announcement-date observations as date alignment only.
"""
from functools import lru_cache
from hashlib import sha256
from io import BytesIO
import json
import math
import numpy as np
import pandas as pd

from clocks import EXR, ecb
from common import get, audit, ROOT
from condition import TFF
from markets import price
from states import panel, nearest, conditions

OUT=ROOT/'tables'
PIN='e222dcf771df0bac14b6bd7251e02c4d9ffe9c0d6a2d525b56abbb36afbcd3bb'
PEERS={'JPY':'KRW SGD AUD','USD':'CAD MXN','EUR':'GBP CHF SEK','GBP':'EUR CHF SEK',
       'CHF':'EUR GBP SEK','AUD':'NZD SGD','PHP':'KRW SGD THB','INR':'KRW SGD THB'}
TAGS={'USD':'DX-Y.NYB','EUR':'EURUSD=X'}
SCOPE={'close':'documented', 'reported':'reported','notice':'notice only',
       'dereg':'deregistration only','filing':'filing only'}
DAYS={'D0':(-1,0),'+1':(-1,1),'+2':(-1,2)}
CLOSES={'C-5 to C+5':(-5,5),'C-10 to C':(-10,0),'C to C+10':(0,10),
        'C-10 to C+10':(-10,10)}
def write(df, name):
    df.to_csv(OUT/('11_'+name+'.csv'),index=False,float_format='%.7g',date_format='%Y-%m-%d')

def levels():
    """All currency values share the ECB date and reference convention."""
    mx=EXR[:EXR.index('USD+')]+ 'MXN'+ EXR[EXR.index('.EUR.'):]
    raw=get(mx,'t11_mexican_peso.csv')
    mex=pd.read_csv(BytesIO(raw),parse_dates=['TIME_PERIOD']).set_index('TIME_PERIOD').OBS_VALUE
    allcc=set(PEERS)|set(' '.join(PEERS.values()).split())
    # Native units per USD. Derive EUR and MXN on precisely the same ECB rows.
    fx=pd.DataFrame({a:price(a+'=X') for a in sorted(allcc-{'USD','MXN','EUR'})})
    fx['EUR']=1/ecb().USD
    fx['USD']=1.
    fx['MXN']=mex*fx.EUR
    for a,url in [('MXN',mx),('EUR',EXR)]:
        audit('USD'+a+' ECB',fx[a],url,'ECB reference date', 't11_ecb_'+a, 'units per USD')
    # Date checks are done before a window is joined to the frozen ledger.
    check=[]
    for k in sorted(allcc-{'USD'}):
        x=fx[k].loc['2003':]
        check.append(dict(ccy=k,first=x.first_valid_index(),last=x.last_valid_index(),
                          blanks=x.isna().sum(),**{str(d.date()):('absent' if d not in x.index else
                          'blank' if pd.isna(x.loc[d]) else 'present') for d in pd.date_range('2026-12-22','2026-12-25')}))
    write(pd.DataFrame(check),'fix_audit')
    assert fx.index.is_unique and fx.index.is_monotonic_increasing
    assert fx.loc['2003':].index.to_series().diff().dt.days.max()<=5
    # Relative wealth index. Positive change means own currency outperformed.
    logs=-np.log(fx.where(fx>0))
    rel=pd.DataFrame({a:logs[a]-logs[peers.split()].mean(axis=1,skipna=False)
                      for a,peers in PEERS.items()})
    return rel,fx

def run():
    assert sha256((OUT/'11_ledger.csv').read_bytes()).hexdigest()==PIN
    ledger=pd.read_csv(OUT/'11_ledger.csv',parse_dates=['announced','end'])
    rel,fx=levels()
    t=rel.index
    first=t.searchsorted('2003-01-01')
    bis={k:v[0] for k,v in json.loads((ROOT.parents[1]/'flowcal/bis2025.json').read_text()).items()}
    # Same units and spot column as flowcal/reference.py. BIS April 2025 constant scale.
    states={a:panel(np.exp(rel[a]),TFF.get(TAGS.get(a,a+'=X')),True) for a in PEERS}
    cases=[]; slices=[]; size=[]; setup=[]; setup_turns=[]
    def window(case,group,phase,tag,i,j):
        if i<first or j>=len(t): return
        assert 0<j-i
        target=case.target
        def delta(a,b):
            w=rel[['JPY',target]].iloc[a:b+1]
            return ((w.iloc[-1]-w.iloc[0])*10000).where(w.notna().all()).tolist()
        key=dict(case=case.case,group=group,phase=phase,target=target,window=tag,
                 horizon=j-i,context='background, not caused by the event' if tag not in DAYS else 'dated shock')
        a,b=delta(i,j)
        cases.append(dict(**key,start=t[i],end=t[j],buyer_bp=a,target_bp=b,
                          both=int(a<0 and b>0) if np.isfinite([a,b]).all() else np.nan))
        if t[j].year!=t[i].year:
            cuts=[i]+[t.searchsorted(f'{y+1}-01-01')-1 for y in range(t[i].year,t[j].year)]+[j]
            for part,(start,end) in enumerate(zip(cuts,cuts[1:]),1):
                aa,bb=delta(start,end)
                slices.append(dict(**key,part=part,of=len(cuts)-1,start=t[start],end=t[end],
                                   segment_sessions=end-start,buyer_bp=aa,target_bp=bb))

    for row in ledger.itertuples():
        usd=row.usd_m
        if row.case=='shriram':
            usd=706900/fx.loc[row.end,'JPY']
        size.append(dict(case=row.case,target=row.target,usd_m=usd,
                         buyer_pct_apr25_spot=100*usd/bis['JPY'],
                         target_pct_apr25_spot=100*usd/bis.get(row.target,np.nan),
                         gross_size_rank_within_sample=int(ledger.usd_m.gt(usd).sum()+1) if row.scope!='minority' else None,
                         basis='published gross amount / fixed BIS spot day, not a flow'))
        primary=row.scope!='minority'
        ix={}
        for phase,date in [('A',row.announced),('C',row.end)]:
            if pd.isna(date): continue
            k=t.searchsorted(date)
            assert 0<k<len(t) and 0<=(t[k]-date).days<=5
            ix[phase]=k
            group=('announcement' if phase=='A' else SCOPE[row.endpoint]) if primary else 'minority'
            for tag,(left,right) in (DAYS if phase=='A' else {**DAYS,**CLOSES}).items():
                window(row,group,phase,tag,k+left,k+right)
            for leg,a in [('buyer','JPY'),('target',row.target)]:
                base=dict(case=row.case,group=group,phase=phase,leg=leg,ccy=a,date=t[k],pre=t[k-1])
                setup.append(dict(**base,**states[a].iloc[k-1].to_dict()))
                for name,count in [('week',5),('month',21)]:
                    l=k-1-count
                    if t[l].year<t[k-1].year:
                        y=t.searchsorted(f'{t[k-1].year}-01-01')-1
                        w=rel[a].iloc[l:k]
                        if w.notna().all():
                            setup_turns.append(dict(**base,feature=name,start=t[l],year_end=t[y],stop=t[k-1],
                                pct_to_dec=np.expm1(rel[a].iloc[y]-rel[a].iloc[l])*100,
                                pct_from_dec=np.expm1(rel[a].iloc[k-1]-rel[a].iloc[y])*100))
        if len(ix)==2:
            window(row,SCOPE[row.endpoint] if primary else 'minority','C','A to C',ix['A'],ix['C'])

    data=pd.DataFrame(cases)
    write(data,'peer_paths')
    write(pd.DataFrame(slices),'peer_turns')
    write(pd.DataFrame(setup_turns),'peer_state_turns')
    write(pd.DataFrame(size).sort_values('usd_m',ascending=False),'turnover')
    pre=pd.DataFrame(setup)
    write(pre,'peer_state')
    @lru_cache(None)
    def base(ccy,h):
        x=rel[['JPY',ccy]].iloc[first:]
        ok=(x.rolling(h+1).count()==h+1)
        z=x.diff(h).where(ok).dropna().to_numpy()*1e4
        return z[:,0],z[:,1],(z[:,0]<0)&(z[:,1]>0)
    @lru_cache(None)
    def distribution(combo):
        v=[base(cc,h) for cc,h in combo]
        return [np.concatenate(z) for z in zip(*v)]
    def report(rows,group,phase,tag,condition='all'):
        ok=rows.dropna(subset=['buyer_bp','target_bp'])
        if ok.empty: return
        combo=tuple(sorted(zip(ok.target,ok.horizon)))
        by,tg,both=distribution(combo)
        a,b=ok.buyer_bp.to_numpy(),ok.target_bp.to_numpy()
        # Simple descriptive chance benchmark in the observed direction.
        # Uses one pooled comparable-day probability and independent trials.
        def chance(count,p):
            n=len(ok)
            ix=range(count,n+1) if count>=n*p else range(count+1)
            return sum(math.comb(n,i)*p**i*(1-p)**(n-i) for i in ix)
        return dict(group=group,phase=phase,window=tag,condition=condition,
                    n=len(ok),base_pair_starts=len(by),n_buyer_down=int((a<0).sum()),
                    buyer_down_pct=100*(a<0).mean(),base_buyer_down_pct=100*(by<0).mean(),
                    n_target_up=int((b>0).sum()),target_up_pct=100*(b>0).mean(),
                    base_target_up_pct=100*(tg>0).mean(),n_both=int(ok.both.sum()),
                    both_pct=100*ok.both.mean(),base_both_pct=100*both.mean(),
                    buyer_med_bp=np.median(a),base_buyer_med_bp=np.median(by),
                    target_med_bp=np.median(b),base_target_med_bp=np.median(tg),
                    chance_buyer=chance(int((a<0).sum()),(by<0).mean()),
                    chance_target=chance(int((b>0).sum()),(tg>0).mean()),
                    chance_both=chance(int(ok.both.sum()),both.mean()),
                    thin='THIN' if len(ok)<10 else '',
                    sample=' '.join(r.case+'@'+str(r.start.date())+'..'+str(r.end.date()) for r in ok.itertuples()))
    outputs=[]; ranked=[]; splits=[]
    primary=data.loc[data.group.isin(['documented','reported'])]
    groups=[(name,df) for name,df in data.groupby('group')]+[
        ('close + reported',primary),
        ('Asia targets',data[data.case.isin(ledger.loc[ledger.scope=='Asia','case'])]),
        ('cash announcement',data[(data.group=='announcement')&data.case.isin(ledger.loc[ledger.form=='cash','case'])]),
        ('cash close + reported',primary[primary.case.isin(ledger.loc[ledger.form=='cash','case'])])]
    for name,q in groups:
        if name in ['announcement','close + reported']:
            groups_extra=[(name+' USD',q[q.target.eq('USD')]),(name+' ex USD',q[~q.target.eq('USD')])]
            # Ex-US target market includes Bermuda (USD payment) and
            # Australian-listed Altium. Also report a stricter sample
            # that excludes Altium with its US headquarters.
            non_us=(~q.target.eq('USD')|q.case.eq('endurance'))
            groups_extra.extend([(name+' ex US venue',q[non_us]),
                                 (name+' ex US venue and Altium',q[non_us&~q.case.eq('altium')])])
            for sub,f in groups_extra:
                for (phase,tag),rows in f.groupby(['phase','window']):
                    outputs.append(report(rows,sub,phase,tag))
        for (phase,tag),rows in q.groupby(['phase','window']):
            outputs.append(report(rows,name,phase,tag))
            if name not in ['announcement','close + reported'] or tag not in DAYS: continue
            for leg in ['buyer','target']:
                ev=rows.merge(pre.loc[(pre.leg==leg)&(pre.phase==phase)],on=['case','phase','group'],validate='one_to_one')
                for label,mask in conditions(ev):
                    splits.append(report(ev[mask],name,phase,tag,leg+' '+label))
                if tag=='D0':
                    for ccy,sub in ev.groupby('ccy'):
                        d=nearest(sub.set_index('date'),states[ccy].iloc[-1])
                        for rank,r in enumerate(d.itertuples(),1):
                            line=dict(phase=phase,leg=leg,ccy=ccy,as_of=t[-1],rank=rank,case=r.case,
                                      date=r.Index,distance=r.distance,blocks=r.blocks)
                            resp=q[q.case.eq(r.case)&q.window.isin(DAYS)].set_index('window')
                            for k in DAYS:
                                line[k+'_end']=resp.loc[k,'end']
                                line[k+'_bp']=resp.loc[k,leg+'_bp']
                            ranked.append(line)
    write(pd.DataFrame([x for x in outputs if x]),'peer_stats')
    write(pd.DataFrame([x for x in splits if x]),'peer_splits')
    write(pd.DataFrame(ranked),'peer_nearest')

if __name__=='__main__': run()
