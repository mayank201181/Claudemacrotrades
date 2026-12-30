"""Descriptive scan. Consume only the previously audited list (t05_freeze)."""
from hashlib import sha256
from functools import lru_cache
from scipy.stats import binom
from t05_freeze import pd,np,NYX,FILE,CODES,OUT,END,pmc
from common import nearest,FIELDS

FROZEN='92610333ba713811a8f50418ac0397d85ef576a671598a4c65136247e0ba50fc'
assert sha256((OUT/'t05_cases.csv').read_bytes()).hexdigest()==FROZEN
p,pre,levels=pd.read_pickle(FILE)
I=p.index
N=len(p)
DATES=pmc.get_calendar('NYSE').valid_days('1996-12-31','2027-01-31').tz_localize(None)
assert NYX.equals(DATES[:N]) and I.equals(NYX)
BASE=('wide','quiet','joint','strict','lowVVIX','jointLow')
SPLITS=('joint','jointLow','lowVVIX','wide','quiet')
LINKS=('RUT','BKX','USDJPY','AUDJPY','Y10')
HORIZONS=(5,10,20)
HALL=(0,1,2,*HORIZONS)
METRIC={'HY':'bp','VIX':'pts','VVIX':'pts','Y10':'bp'}
DIRECTION={'HY':'down'}
ii=np.arange(N)
epoch={'all':I.year>=1997,'2016+':I.year>=2016}
starts={tag:p[tag+'_start'].to_numpy(dtype=bool) for tag in BASE}
eligible={tag:p[tag+'_ok'].to_numpy(dtype=bool) for tag in BASE}
selected=np.any(list(starts.values()),axis=0)
assert np.array_equal(I[selected].strftime('%Y-%m-%d'),pd.read_csv(OUT/'t05_cases.csv').date)
grid={a:p[a].to_numpy() for a in CODES}
empty=np.full(N,np.nan)
# An ordinary Treasury holiday is a non-session, only endpoints must be quoted.
# An unknown native close inside any interval invalidates the measurement.
bad={a:levels[a].isna().reindex(I,fill_value=a!='Y10').astype(int).cumsum().to_numpy() for a in CODES}
yearend=pd.Series(np.arange(len(DATES)),index=DATES).groupby(DATES.year).max()
lastyear=yearend.reindex(I.year).to_numpy()


def span(h):
    return (ii-1,ii) if h==0 else (ii,ii+h)


def nonturn(h):
    s,e=span(h)
    return (s>=0)&(e<N)&(DATES.year[s]==DATES.year[e])


@lru_cache(None)
def move(a,left,right):
    s,e=ii+left,ii+right
    lo,hi=s.clip(0,N-1),e.clip(0,N-1)
    x=grid[a]
    val=100*(x[hi]-x[lo]) if a in ('HY','Y10') else (
        x[hi]-x[lo] if a in ('VIX','VVIX') else 100*(x[hi]/x[lo]-1))
    valid=(s>=0)&(e<N)&(bad[a][hi]==bad[a][lo])
    return np.where(valid,val.round(7),np.nan)


def outcome(a,h):
    return move(a,-1,0) if h==0 else move(a,0,h)


def fraction(x,n):
    return x/n if n else np.nan


def raw_stats(x,mask,sign):
    z=x[mask&np.isfinite(x)]
    if not len(z):return (0,0,0,np.nan,np.nan)
    successes=int((sign*z>0).sum())
    return (len(z),successes,int((z==0).sum()),successes/len(z),np.median(z))


def compare(x,a,cases,base):
    sign=-1 if a=='HY' else 1
    n,k,t,r,v=raw_stats(x,cases,sign)
    bn,bk,bt,br,bv=raw_stats(x,base,sign)
    assert n<=bn
    # Chance of at least as many in the observed direction. Descriptive only.
    chance=(binom.sf(k-1,n,br) if r>=br else binom.cdf(k,n,br)) if n and bn else np.nan
    return dict(n=n,hits=k,flat=t,rate=r,median=v,all_n=bn,all_hits=bk,all_flat=bt,
                all_rate=br,all_median=bv,pp_delta=100*(r-br),binomial_tail=chance)


def describe(a,h):
    return dict(asset=a,h=h,window='D-1 to D0' if h==0 else f'D0 to +{h} NYSE',
                hit=DIRECTION.get(a,'up'),unit=METRIC.get(a,'pct'))


def export(rows,file):
    pd.DataFrame(rows).to_csv(OUT/f't05_{file}.csv',index=False,float_format='%.7g')


def conditions():
    yield 'all', np.ones(N,dtype=bool)
    for name,series in [('SPX50',p.SPX-p.SPX_ma50),('DXY50',p.DXY-p.DXY_ma50),
                        ('Y10_50',p.Y10-p.Y10_ma50),('2s10s',p.curve_bp),
                        ('FedDecision',p.decision_bp),('FedChange',p.change_bp)]:
        yield name+'>0',series.gt(0).to_numpy()
        yield name+'<=0',series.le(0).to_numpy()
    # Intersection of the five requested signs at the last observation.
    for dt in (p.index[p.joint_start][-1],END):
        x=pd.DataFrame({'SPX50':p.SPX-p.SPX_ma50,'DXY50':p.DXY-p.DXY_ma50,
                        'Y10_50':p.Y10-p.Y10_ma50,'curve':p.curve_bp,'fed':p.decision_bp})
        yield f'five@{dt.date()}',(x.notna().all(axis=1)&x.gt(0).eq(x.loc[dt].gt(0)).all(axis=1)).to_numpy()


def layers():
    rows=[]
    gaps=[]
    linked=[]
    for era,t in epoch.items():
        for tag in BASE:
            for name,regime in conditions():
                if tag!='joint' and name!='all':continue
                sample=eligible[tag]&t&regime
                for h in HALL:
                    if h<5 and name!='all':continue
                    b=sample&nonturn(h)
                    c=starts[tag]&b
                    spec=dict(era=era,layer=tag,regime=name)
                    for a in CODES:
                        x=outcome(a,h)
                        rows.append(dict(**spec,**describe(a,h),**compare(x,a,c,b)))
                    if h<5:continue
                    hy,vx=outcome('HY',h),outcome('VIX',h)
                    # Threshold exits versus all flagged dates as well as all eligible dates.
                    z=p.wide_flag.shift(-h).astype(float).to_numpy()
                    y=p.quiet_flag.shift(-h).astype(float).to_numpy()
                    allflag=p.joint_flag.fillna(False).to_numpy(dtype=bool)
                    for method,tight,up,ok in [
                        ('direction',hy<0,vx>0,np.isfinite(hy+vx)),
                        ('exit',z==0,y==0,np.isfinite(z+y+hy+vx))]:
                        for route,mask in [('credit_only',tight&~up),('VIX_only',up&~tight),('both',tight&up),
                                           ('neither',~tight&~up),('credit',tight),('VIX',up)]:
                            row=dict(**spec,h=h,window=f'D0 to +{h} NYSE',measure=method,route=route)
                            for label,group in [('',c),('all_',b),('flagged_',b&allflag)]:
                                m=group&ok
                                n=int(m.sum())
                                k=int((mask&m).sum())
                                row[label+'n']=n
                                row[label+'hits']=k
                                row[label+'rate']=fraction(k,n)
                            gaps.append(row)
                    if tag in ('joint','jointLow','lowVVIX'):
                        for a in LINKS:
                            x=outcome(a,h)
                            for opp,u in [('SPX',outcome('SPX',h)),('inverseVIX',-vx)]:
                                # Shares positive and spreads wider (or vice versa).
                                conflict=(hy*u>0)&np.isfinite(x)
                                m=dict(**spec,h=h,window=f'D0 to +{h} NYSE',asset=a,benchmark=opp)
                                for label,group in [('',c),('all_',b)]:
                                    hit=group&conflict
                                    n=int(hit.sum())
                                    k=int((hit&(x*hy<0)).sum())
                                    sh=int((hit&(x*u>0)).sum())
                                    m.update({label+'n':n,label+'credit':k,label+'shares':sh,
                                              label+'flat':n-k-sh,label+'credit_rate':fraction(k,n),
                                              label+'shares_rate':fraction(sh,n)})
                                linked.append(m)
    export(rows,'layers')
    export(gaps,'gap')
    export(linked,'linked')


def splits():
    rows=[]
    for a in CODES:
        for col in FIELDS:
            if col in ('pos','pctile') and not CODES[a]:
                continue
            x=pre[a][col]
            cut={'rv':1,'pctile':50}.get(col,0)
            for relation,mask in [(f'>{cut}',x.gt(cut)),(f'<{cut}',x.lt(cut)),(f'={cut}',x.eq(cut)),('unknown',x.isna())]:
                if (relation.startswith('=') or relation=='unknown') and not mask.any():continue
                for tag in SPLITS:
                    for h in HORIZONS:
                        b=eligible[tag]&mask.to_numpy()&nonturn(h)
                        rows.append(dict(layer=tag,split=col,bucket=relation,**describe(a,h),
                                         **compare(outcome(a,h),a,b&starts[tag],b)))
    export(rows,'state')


def paths():
    records=[]
    yearlegs=[]
    for tag in BASE:
        for n in np.flatnonzero(starts[tag]):
            for h in HALL:
                s,e=(n-1,n) if h==0 else (n,n+h)
                crossing=DATES[s].year!=DATES[e].year
                segments=[('same',s,e)]
                if crossing:
                    split=yearend.loc[DATES[s].year]
                    segments=[('to_turn',s,split),('from_turn',split,e)]
                for leg,i,j in segments:
                    row={'layer':tag,'signal':DATES[n],'h':h,'leg':leg,'start':DATES[i],
                         'end':DATES[j],'NYSE_sessions':j-i}
                    for a in CODES:
                        x=move(a,i-n,j-n)
                        row[a]=x[n]
                        if crossing:
                            # Comparable year ends have identical offsets from the last US close.
                            pos=np.zeros(N,dtype=bool)
                            anchors=(yearend+n-split).to_numpy()
                            pos[anchors[(anchors>=0)&(anchors<N)]]=True
                            b=pos&eligible[tag]
                            yearlegs.append(dict(layer=tag,signal=DATES[n],h=h,asset=a,unit=METRIC.get(a,'pct'),
                                                 leg=leg,start=DATES[i],end=DATES[j],offset=i-split,
                                                 sessions=j-i,change=x[n],hit=DIRECTION.get(a,'up'),
                                                 **compare(x,a,b&starts[tag],b)))
                    records.append(row)
    export(records,'paths')
    export(yearlegs,'turn')


def neighbors():
    results=[]
    panels=[]
    for a,s in pre.items():
        for tag in SPLITS:
            dt=I[starts[tag]][-1]
            cases=s.loc[starts[tag]].copy()
            cases['asset']=a
            cases['layer']=tag
            panels.append(cases)
            old=cases[cases.index<dt].copy()
            # C12 breaks ties on the date column.
            old.index.name=None
            peers=nearest(old,s.loc[dt])
            for rank,(d,r) in enumerate(peers.iterrows(),1):
                j=I.get_loc(d)
                for h in HORIZONS:
                    segments=[('same',j,j+h)]
                    if DATES[j].year!=DATES[j+h].year:
                        cut=lastyear[j]
                        segments=[('to_turn',j,cut),('from_turn',cut,j+h)]
                    for leg,u,v in segments:
                        z=dict(layer=tag,asset=a,target=dt,target_pre=s.loc[dt,'pre_date'],rank=rank,
                               date=d,pre_date=r.pre_date,distance=r.distance,blocks=r.blocks,h=h,
                               leg=leg,start=DATES[u],end=DATES[v],unit=METRIC.get(a,'pct'),
                               change=move(a,u-j,v-j)[j])
                        results.append(z)
    export(results,'nearest')
    pd.concat(panels).to_csv(OUT/'t05_pre.csv',index=False,float_format='%.7g')


if __name__=='__main__':
    paths()
    neighbors()
    layers()
    splits()
