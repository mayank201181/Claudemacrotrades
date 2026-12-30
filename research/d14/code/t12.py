"""Frozen calendar-year low screen. Reactions, other-month lows, and every eligible December."""
from t12_freeze import *
from paths import paths
from scipy.stats import binom
SHA='05cc5816ecf16a5ba59f53fd2de2684e0325b6295ed090202ecbd5d62f5bad73'
def join():
    assert SHA==seal()
    f=pd.read_csv(T/'12_formation.csv',parse_dates=['date','prior','dx_date','range_start'])
    signals=pd.read_csv(T/'12_signal.csv',parse_dates=['date'])
    pd.testing.assert_frame_equal(mini(f),signals[signals.low|signals.dec].reset_index(drop=True))
    assert (f.dx_date<f.date).all()
    out=[]
    for asset,g in f.groupby('asset',sort=False):
        x=load(asset)
        p=paths(x,(4,19)).shift(-1)
        p=p.rename(columns={k:k.replace('d4','d5').replace('d19','d20') for k in p})
        g=g.set_index('date').join(p.drop(columns=['d0_date','pre_px','pre']))
        g['h5_in_next_month']=g.d5_date.dt.to_period('M')==g.index.to_period('M')+1
        g['h20_in_next_month']=g.d20_date.dt.to_period('M')==g.index.to_period('M')+1
        g['negative_in_range']=g.range_lo.le(0)
        out.append(g.reset_index())
    z=pd.concat(out,ignore_index=True)
    z['year']=z.date.dt.year
    write(z[['date','asset','symbol','class','dec','low','direction','dxy','mark','negative_in_range']+
            [k for k in z.columns if k.startswith(('d5','d20','h5','h20'))]],'paths')
    return z

def masks(df):
    s=df.symbol
    for name,z in df.groupby('class',sort=False):
        yield name,z
    yield 'Russell',df[s=='^RUT']
    yield 'all ex Russell',df[s!='^RUT']
    yield 'all',df
    yield 'equity ex Russell',df[(df['class']=='equity')&(s!='^RUT')]
    yield 'non-equity',df[df['class']!='equity']
    yield 'bonds combined',df[df['class'].isin(['bond','bond abroad'])]
    yield 'metals',df[s.isin(['GC=F','SI=F','HG=F','PL=F'])]
    yield 'G10 FX',df[s.isin(FX[:9])]
    yield 'other FX',df[(df['class']=='FX')&~s.isin(FX[:9])]
    yield 'non-US equity',df[(df['class']=='equity')&~s.isin(['^GSPC','^IXIC','^RUT','^DJI'])]
    yield 'continuing universe',df[(df['class']!='bond abroad')&(s!='CC=F')]
def states(g):
    yield 'all',g
    for k in ['down','up','flat']:
        if (g.direction==k).any():yield 'month '+k,g[g.direction==k]
    for k in ['above','below','flat']:
        if not (g.dxy==k).any():continue
        sub=g[g.dxy==k]
        yield 'DXY '+k,sub
        for j in ['down','up']:
            yield 'month '+j+' | DXY '+k,sub[sub.direction==j]
def summarize(df,cls,h,split='all'):
    y=df['d'+str(h)]
    dec=df.dec&df.low
    groups={'':dec,'other_':~df.dec&df.low,'base_':df.dec}
    d={'class':cls,'h':h,'split':split}
    for pre,mask in groups.items():
        v=y[mask&y.notna()]
        d[pre+'n']=len(v)
        d[pre+'positive']=int(v.gt(0).sum())
        d[pre+'median']=v.median() if len(v) else np.nan
        d[pre+'mean']=v.mean()
    d['thin']='THIN' if 0<d['n']<=10 else ''
    dates=df.loc[dec&y.notna(),['symbol','date']].sort_values(['date','symbol'])
    d['dates']=' '.join(x+'@'+str(t.date()) for x,t in dates.values) if len(dates)<=10 else ''
    d['years']=dates.date.dt.year.nunique()
    d['eligible_dec']=int(dec.sum())
    d['iid_tail_vs_other']=np.nan
    d['iid_tail_vs_dec']=np.nan
    if d['n']:
        k,n=d['positive'],d['n']
        for label,key in [('other','other_'),('dec','base_')]:
            if not d[key+'n']:continue
            p=d[key+'positive']/d[key+'n']
            d['iid_tail_vs_'+label]=binom.sf(k-1,n,p) if k>=n*p else binom.cdf(k,n,p)
    return d

def month_basket(b,cls,n,label):
    # Basket date labels the last of the local closes in that month.
    # Means use the known returns at each horizon, so constituents can differ.
    def basket(d):
        return d.groupby(['month','dec'],as_index=False).agg(date=('date','max'),d5=('d5','mean'),d20=('d20','mean'))
    all_dec=basket(b[b.dec]).assign(low=False,symbol='basket')
    lows=basket(b[b.low]).assign(low=True,symbol='basket')
    event=summarize(lows,cls,n,label)
    base=summarize(all_dec,cls,n)
    for k in ['base_n','base_positive','base_median','base_mean']:
        event[k]=base[k]
    event['iid_tail_vs_dec']=np.nan
    if event['n'] and event['base_n']:
        y=event['positive']
        p=base['base_positive']/base['base_n']
        event['iid_tail_vs_dec']=binom.sf(y-1,event['n'],p) if y>=event['n']*p else binom.cdf(y,event['n'],p)
    return event

def output(z):
    a=[summarize(g,name,n) for name,g in masks(z) for n in (5,20)]
    out=pd.DataFrame(a);write(out,'summary')
    print(out.iloc[:,:14].round(3).to_string(index=False))
    c=[summarize(b,name,n,l) for name,g in masks(z) for l,b in states(g) for n in (5,20) if l!='all']
    write(pd.DataFrame(c),'conditioned')
    d=[summarize(g,name,n) for name,g in z.groupby('symbol') for n in (5,20)]
    write(pd.DataFrame(d).rename(columns={'class':'symbol'}),'per_asset')
    robustness=[]
    # Sensitivity to clusters, calendar spillovers and concentration. No dates are added to the ledger.
    for cls,g in masks(z):
        for n in (5,20):
            for label,sample in [('ends in next calendar month',g[g['h'+str(n)+'_in_next_month']]),
                                 ('1990–2010',g[g.year<=2010]),('2011–25',g[g.year>2010]),
                                 ('without 2008–09',g[~g.year.isin([2008,2009])])]:
                robustness.append(summarize(sample,cls,n,label))
            robustness.append(month_basket(g,cls,n,'one vote per month'))
    write(pd.DataFrame(robustness),'sensitivity')
    # The dollar is shared by all FX rows. Give each calendar month one vote
    # under the requested month-direction and prior DXY cuts as well.
    grouped=[]
    for cls,g in masks(z):
        if cls not in ['all','FX','commodity','equity','metals','bonds combined']:continue
        for label,b in states(g):
            if label=='month flat' or b.empty:continue
            for n in (5,20):
                grouped.append(month_basket(b,cls,n,label))
    write(pd.DataFrame(grouped),'by_month')
if __name__=='__main__':output(join())
