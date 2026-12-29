"""Spanish CPI splits. No Eurostat outcome is loaded or tested."""
import numpy as np
import pandas as pd
from t10_marks import D
from common import FIELDS

WINDOWS=['m30','m60','hour_close','C0','C1','C2','C0_C1','C1_C2','de_pre','de_h1',
         'through_de30','through_de60','daily','daily_C1','daily_C2','daily_C0_C1','daily_C1_C2']
STATS=['n','up','down','median_bp','median_abs_bp']


def stats(x):
    a=x.dropna().to_numpy()
    return [len(a),int((a>0).sum()),int((a<0).sum()),
            np.median(a) if len(a) else np.nan,np.median(abs(a)) if len(a) else np.nan]


def splits(g):
    yield 'all',g
    yield 'ordinary',g[g.ordinary]
    yield 'abs ge 0.2',g[~g.ordinary]
    for lbl,b in g.groupby('bin'):yield lbl,b
    for lbl,a in [('cold 1sd',g.z.le(-1)),('hot 1sd',g.z.ge(1)),('within 1sd',g.z.abs().lt(1)),
                  ('no sd yet',g.z.isna()),('hot ge 0.3',g.gap.ge(.3)),('cold le -0.3',g.gap.le(-.3)),
                  ('DE same sign',g.de_mm_gap.mul(g.gap).gt(0)),('DE other sign',g.de_mm_gap.mul(g.gap).lt(0)),
                  ('DE or ES inline',g.de_mm_gap.mul(g.gap).eq(0))]:
        if a.any():yield lbl,g[a]


def samples(g):
    yield 'all',g
    yield 'solo',g[g.solo]
    yield 'same day CPI',g[~g.solo]
    yield 'DE later day',g[g.lag.gt(0)]
    yield 'first',g[g['first']]
    yield 'solo after peer',g[g.solo & ~g['first']]
    yield 'strict',g[g.strict]
    yield 'both calendars solo',g[g.solo & g.both_covered]
    yield 'both calendars first',g[g['first'] & g.both_covered]
    yield 'solo ex 2011 clock',g[g.solo & g.Madrid.eq('09:00')]
    yield 'solo holiday',g[g.solo & g.holiday]
    yield 'solo regular',g[g.solo & ~g.holiday]
    yield 'first holiday',g[g['first'] & g.holiday]
    yield 'first regular',g[g['first'] & ~g.holiday]
    yield 'strict holiday',g[g.strict & g.holiday]
    yield 'strict regular',g[g.strict & ~g.holiday]


def survived(g,start,end):
    a,b=g[start].to_numpy(),g[end].to_numpy()
    mask=np.isfinite(a)&np.isfinite(b)&(a!=0)
    t=a[mask]
    remains=t*b[mask]>0
    if end.startswith('through_de'):
        prior=t*g.de_pre.to_numpy()[mask]>0
        return [len(t),int(remains.sum()),int(prior.sum()),int((prior&remains).sum()),
                int((~prior&remains).sum()),int((prior&~remains).sum())]
    return [len(t),int(remains.sum()),None,None,None,None]


def counts(g,control,log=False):
    r=np.abs((g.m60 if log else g.quote_move).to_numpy())
    b=np.abs(g[control].to_numpy())
    return [int((np.isfinite(r)&np.isfinite(b)).sum()),int((r>b).sum()),int((r==b).sum())]


def tables(q):
    rows=[]
    persistence=[]
    matched=[]
    for asset,g in q.groupby('asset'):
        base={w:stats(g[w]) for w in WINDOWS}
        comparisons={'log vs prior':'nonrelease_m60','price vs prior':'prior_quote_move',
                     'price vs 5':'five_median','log vs preceding hour':'pre60'}
        for pool,v in samples(g):
            normal=v[v.ordinary]
            compare={w:stats(normal[w]) for w in WINDOWS}
            parent={w:stats(v[w]) for w in WINDOWS}
            for split,a in splits(v):
                for w in WINDOWS:
                    if not base[w][0]:continue
                    controls=stats(a['nonrelease_'+w]) if 'nonrelease_'+w in a else [None]*len(STATS)
                    rows.append([asset,pool,split,w,*stats(a[w]),*parent[w],*compare[w],*base[w],*controls])
                for first in ['m30','m60']:
                    for end in ['C0','de_pre','through_de30','through_de60']:
                        one=survived(a,first,end)
                        if not one[0]:continue
                        persistence.append([asset,pool,split,first,end,*one,*survived(v,first,end),
                                            *survived(normal,first,end),*survived(g,first,end)])
                for title,col in comparisons.items():
                    def measure(y):return counts(y,col,title.startswith('log'))
                    matched.append([asset,pool,split,title,*measure(a),*measure(v),*measure(normal),*measure(g)])
    def save(data,filename,fields,keys,ctrl=False):
        names=['','pool_','ordinary_','all_']+(['nonrelease_'] if ctrl else [])
        c=['asset','pool','group']+fields+[prefix+k for prefix in names for k in keys]
        pd.DataFrame(data,columns=c).to_csv(D/('t10_'+filename+'.csv'),index=False,float_format='%.5f')
    save(rows,'reactions',['window'],STATS,True)
    save(persistence,'survival',['first_move','end'],['n','same','intact_pre','both','recovered','lost'])
    save(matched,'matched',['comparison'],['n','larger','tied'])


def states(x):
    rows=[]
    for (k,m),g in x.groupby(['asset','mode']):
        for pool,v in [('solo',g[g.solo]),('first',g[g['first']]),('strict',g[g.strict])]:
            for w in ['m30','m60','C0','through_de60','daily']:
                if not v[w].notna().any():continue
                ref=stats(g[w])
                parent=stats(v[w])
                normal=stats(v[v.gap.abs().le(.1)][w])
                for f in FIELDS:
                    if k!='EURUSD' and f in ['pos','pctile']:continue
                    cut={'pctile':50,'rv':1}.get(f,0)
                    for level,mask in [('high',v[f].gt(cut)),('low',v[f].lt(cut)),
                                       ('flat',v[f].eq(cut)),('unknown',v[f].isna())]:
                        if mask.any():rows.append([k,m,pool,w,f,level,*stats(v.loc[mask,w]),*parent,*normal,*ref])
    c=['asset','mode','pool','window','field','level']+[a+b for a in ('','pool_','ordinary_','all_') for b in STATS]
    pd.DataFrame(rows,columns=c).to_csv(D/'t10_splits.csv',index=False,float_format='%.5f')


def main():
    q=pd.read_csv(D/'t10_paths.csv')
    assert q.shape[0]==187*4 and not q.duplicated(['period','asset']).any()
    assert (q.groupby('asset').solo.sum()==62).all()
    assert q[q.through_de60.notna()].lag.between(0,2).all()
    fields=['asset','period','date','first','strict','holiday','gap','z','m30','m60','hour_close','C0','C1','C2','daily',
            'de_date','lag','de_pre','de_h1','through_de60','prior_60_start','quote_move','prior_quote_move','five_median']
    q[q.solo][fields].to_csv(D/'t10_solo.csv',index=False,float_format='%.5f')
    tables(q)
    states(pd.read_csv(D/'t10_states.csv'))

if __name__=='__main__':main()
