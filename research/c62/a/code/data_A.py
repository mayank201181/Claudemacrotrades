"""Create fixed exposures, price responses and matches for Part A. Internal price arrays stay in memory."""
from states import *
from calendar_shifts import BASE,NW
H=(5,20,60)
SPEC=[('mom','trend'),('mom','mom'),('vote','vote')]
PERIODS=['all','through_2018','2019_2026']
G10='EURUSD GBPUSD AUDUSD NZDUSD USDJPY USDCHF USDCAD USDSEK USDNOK'.split()
MAP=pd.read_csv(Path(__file__).parent/'technicals/a33_cost_map.csv').set_index('asset').round_trip_quote_units.to_dict()
def costs(m,cls,c):
    if cls=='yields':return np.full(len(c),1.),'1 bp of yield'
    bps={'dollar_pairs':2,'asian_fx':10,'crosses':3,'energy':15,'metals':10,'indices':5}[cls]
    if m in ['USDZAR','USDMXN','USDBRL']:bps=10
    if m=='NATGAS':bps=25
    return np.maximum(2*MAP.get(m,0),abs(c)*bps/10000),f'{bps} bp of absolute level'

def dollar(bars):
    g=bars[bars.market.isin(G10)].pivot(columns='market',values='close').sort_index()[G10]
    # Dollar appreciation is positive. Use verified NY marks for the common factor.
    clock=bars[bars.market.isin(G10)].pivot(columns='market',values='clock')[G10]
    ny=clock.apply(lambda s:s.str.startswith('17:00',na=False))
    r=np.log(g.where(ny)).diff()*np.array([-1 if m.endswith('USD') else 1 for m in G10])
    factor=r.mean(axis=1).where(r.count(axis=1)>=6)
    idx=factor.dropna().cumsum()
    reg=np.sign(idx.rolling(5).mean()-idx.rolling(35).mean())
    return r,reg

def dollar_residual(d,m,factors):
    # Estimate past beta, separately for each pair. Forward factor appears only in the outcome.
    r=factors.drop(columns=[m],errors='ignore')
    f=r.mean(axis=1).where(r.count(axis=1)>=5)
    y=np.log(d.close).diff()
    z=f.reindex(d.index)
    paired=z.where(y.notna())
    beta=(y.rolling(252,min_periods=126).cov(paired)/paired.rolling(252,min_periods=126).var()).shift()
    return f.cumsum().reindex(d.index),beta

def match(s,sel):
    """Five nearest eligible historical dates by blocked exact search."""
    ans=np.full((len(s),5),-1,dtype=np.int32)
    distance=s.distance.to_numpy()
    for tr in (-1,1):
        pool=np.flatnonzero((s.D_trend==tr)&np.isfinite(distance)&(s.unit>0))
        events=pool[sel[pool]]
        if not len(events):continue
        for lo in range(0,len(s),128):
            ii=events[(events>=lo)&(events<lo+128)]
            if not len(ii):continue
            candidates=pool[pool<=lo+127-61]
            if len(candidates)<5:continue
            arr=abs(distance[ii,None]-distance[candidates])
            arr[candidates>ii[:,None]-61]=np.inf
            # Stable tie-breaking by earlier observation.
            nearest=np.argpartition(arr,4,axis=1)[:,:5]
            kth=np.max(np.take_along_axis(arr,nearest,axis=1),axis=1)
            for row in np.flatnonzero(((arr<=kth[:,None]).sum(axis=1)>5)&np.isfinite(kth)):
                nearest[row]=np.argsort(arr[row],kind='stable')[:5]
            nearest=np.sort(nearest,axis=1)
            rank=np.argsort(np.take_along_axis(arr,nearest,axis=1),axis=1,kind='stable')
            nearest=np.take_along_axis(nearest,rank,axis=1)
            ok=np.isfinite(np.take_along_axis(arr,nearest,axis=1)[:,-1])
            ans[ii[ok]]=candidates[nearest[ok]]
    return ans

def prepare(s,bars):
    r,reg=dollar(bars)
    data=[]; cs=[];matchlog=[]
    for seg,d in bars.groupby('segment',sort=False):
        a=s[s.segment==seg].copy()
        assert a.index.equals(d.index)
        m=d.market.iat[0];cls=d['class'].iat[0]
        scale=100 if cls=='yields' else 1
        c=d.close*scale
        a['week']=((a.index-pd.Timestamp(BASE)).days//7).astype(int)
        a['year']=a.index.year
        a['usd']=reg.reindex(d.index-pd.Timedelta(days=1),method='ffill',tolerance='5D').to_numpy()
        a['eligible_clock']=True
        if cls in FX:
            a['eligible_clock']=d.clock.str.startswith('17:00').rolling(1000).min().eq(1)
            factor,beta=dollar_residual(d,m,r)
        cost,floor=costs(m,cls,c.to_numpy())
        unit=a.unit.where(a.unit>0)
        a['cost']=cost/unit
        a['map_cost']=MAP.get(m,np.nan)/unit
        cs.append([m,cls,MAP.get(m,np.nan),floor,float(np.nanmedian(a.cost)),len(a),seg])
        q=a[['D_trend','D_mom','D_vote','W_last_trend','W_last_mom','W_last_vote']]
        for name,sub in [('full',q),('nine',pd.concat([q,a[['W_now_trend','W_now_mom','W_now_vote']]],axis=1))]:
            side=pd.Series(np.where(sub.gt(0).all(axis=1),1,np.where(sub.lt(0).all(axis=1),-1,0)),index=a.index)
            a[name]=side
            a['first_'+name]=side.where(side.ne(side.shift()),0)
        sel=(a.turn_mom.ne(0)|a.turn_vote.ne(0)).to_numpy()
        mi=match(a,sel)
        good=mi[:,0]>=0
        dates=d.index.strftime('%Y-%m-%d').to_numpy()
        matchlog.extend([[m,dates[i],*dates[j]] for i,j in zip(np.flatnonzero(good),mi[good])])
        entry=c.shift(-1)
        pre=a.year<=2018
        a['entry_date']=d.index.to_series().shift(-1)
        for h in H:
            valid=~pre|(a.year.shift(-1-h)<=2018)
            delta=(c.shift(-1-h)-entry)/unit
            a[f'exit_{h}']=d.index.to_series().shift(-1-h)
            a[f'y{h}']=delta.where(valid)
            if cls in FX:
                a[f'fx{h}']=a[f'y{h}']-entry*beta*(factor.shift(-1-h)-factor.shift(-1))/unit
            a[f'mat{h}']=np.where(good,delta.to_numpy()[mi].mean(axis=1),np.nan)
            if h==20:
                for sign,col,op in [(1,'low','min'),(-1,'high','max')]:
                    extreme=getattr(d[col].rolling(h),op)().shift(-1-h)*scale
                    a['mae'+str(sign)]=((entry-extreme)*sign/unit).clip(lower=0).where(valid)
                a['path_hl']=(d.basis=='high_low').rolling(h).min().shift(-1-h)
                a['delayed']=((c.shift(-24)-c.shift(-4))/unit).where(~pre|(a.year.shift(-24)<=2018))
        a['mat_cost']=np.where(good,a.cost.to_numpy()[mi].mean(axis=1),np.nan)
        data.append(a)
    pd.DataFrame(cs,columns=['market','class','A33_quote_units','floor','median_cost_units','sessions','segment']).to_csv(OUT/'costs.csv',index=False,float_format='%.8g')
    pd.DataFrame(matchlog,columns=['market','date','match1','match2','match3','match4','match5']).to_csv(OUT/'matches.csv.gz',index=False,compression={'method':'gzip','compresslevel':2,'mtime':0})
    a=pd.concat(data).reset_index()
    cols=['market','class','date','segment','basis','clock','unit','D_trend','D_mom','D_vote','W_last_trend','W_last_mom','W_last_vote','W_now_trend','W_now_mom','W_now_vote','D_proxy','turn_mom','turn_vote','entry_date','cost','map_cost','mae1','mae-1','path_hl']+[f'{f}{h}' for h in H for f in ('exit_','y')]
    a.loc[a.turn_mom.ne(0)|a.turn_vote.ne(0),cols].to_csv(OUT/'events_A.csv.gz',index=False,float_format='%.9g',compression={'method':'gzip','compresslevel':2,'mtime':0})
    return a
