"""Release windows. Each instrument stays in its own native unit and at its own clock."""
from study import *

STATES=['hike','bond','dollar','stock','joint']


def add_stats(u, prefix=''):
    z=np.asarray(u,float)
    z=z[np.isfinite(z)]
    return {prefix+'n':len(z),prefix+'mean':z.mean() if len(z) else None,
            prefix+'median':np.median(z) if len(z) else None,prefix+'positive':int((z>0).sum()),
            prefix+'flat':int((z==0).sum())}


def paired(a,b):
    mask=np.isfinite(a)&np.isfinite(b)
    return dict(paired=int(mask.sum()),paired_mean=a[mask].mean() if mask.any() else None,
                ordinary=b[mask].mean() if mask.any() else None,
                ordinary_positive=int((b[mask]>0).sum()),ordinary_ties=int((b[mask]==0).sum()),
                difference=(a[mask]-b[mask]).mean() if mask.any() else None)


def groups(g,level):
    # Fixed bins and side. Aggregates are prespecified questions about the packet.
    yield 'all','all',np.ones(len(g),dtype=bool)
    s=g['size'].to_numpy()
    side=g.side.to_numpy()
    if level=='first':
        for size,sign in sorted(set(zip(s,side))):
            yield size,sign,(s==size)&(side==sign)
    else:
        for size in sorted(set(s)):
            yield size,'both',s==size


def response(m,family):
    rows=[]
    follow=[]
    for (release,asset),g in m.groupby(['release','asset']):
        dates=g.day.to_numpy()
        years=g.year.to_numpy()
        unit,cost=UNITS[asset][0::2]
        direction=g.direction.to_numpy()
        data={k:g[k].to_numpy(dtype=float) for k in g.columns if k.startswith(('m5','m15','m30','m60','close','next',
            'pre','follow','fade','c_')) and pd.api.types.is_numeric_dtype(g[k])}
        for size,side,b in groups(g,'first'):
            for span,sel in split(years):
                ix=sel&b
                if not ix.any():
                    continue
                dates1=dates[ix]
                for h in HORIZONS+['pre']:
                    if h=='pre' and side=='flat':
                        continue
                    v=data[h][ix]
                    if not np.isfinite(v).any():
                        continue
                    control=data['c_'+h][ix]
                    part='F5' if h=='pre' else 'F1'
                    # Pool in the direction of the surprise. Per bin F1 is in raw native units.
                    orient=h=='pre' or size=='all'
                    if orient:
                        mult=np.where(direction[ix]!=0,direction[ix],np.nan)
                        v=v*mult
                        control=control*mult
                    if not np.isfinite(v).any():
                        continue
                    k=[release,asset,span,size,side,h]
                    tail='both'
                    test=family.add(part,k+['event'],v,dates1,tail)
                    match=family.add(part,k+['paired'],v-control,dates1,tail)
                    rows.append(dict(release=release,asset=asset,span=span,size=size,side=side,horizon=h,
                               basis='oriented' if orient else 'raw',unit=unit,**add_stats(v),
                               **paired(v,control),event_id=test,paired_id=match))
        if cost is None:
            continue
        for size,side,b in groups(g,'follow'):
            for span,sel in split(years):
                ix=sel&b
                if not ix.any():
                    continue
                for h in ['close','next']:
                    for mode in ['follow','fade']:
                        v=data[mode+'_'+h][ix]
                        if not np.isfinite(v).any():
                            continue
                        control=data['c_'+mode+'_'+h][ix]
                        k=[release,asset,span,size,h,mode]
                        test=family.add('F3',k+['net'],v,dates[ix])
                        match=family.add('F3',k+['paired'],v-control,dates[ix])
                        follow.append(dict(release=release,asset=asset,span=span,size=size,horizon=h,rule=mode,
                              unit=unit,cost=cost,**add_stats(v),**paired(v,control),net_id=test,paired_id=match))
    save('F1_F5',rows,True)
    save('F3',follow,True)


def match(g):
    # On each release use the closest earlier unmatched observation. Ties use the most recent.
    free={-1:[],1:[]}
    for r in g.sort_values('time_utc').itertuples():
        side=np.sign(r.z)
        if not np.isfinite(r.z) or not side:
            continue
        other=free[-side]
        if other:
            prev=min(other,key=lambda a:(abs(abs(a.z)-abs(r.z)),-a.time_utc.value))
            if abs(abs(prev.z)-abs(r.z))<=.25+1e-12:
                other.remove(prev)
                yield (prev,r) if side>0 else (r,prev)
                continue
        free[side].append(r)


def asymmetry(m,family):
    events=m.drop_duplicates(['release','day'])
    info=[]
    stats=[]
    coverage=[]
    for release,g in events.groupby('release'):
        g=g[g.z.notna()&g.z.ne(0)]
        if g.empty:
            continue
        for state in STATES:
            a=g[g[state]]
            for span,sub in slices(a):
                matches=[]
                for size in ['small','medium','large']:
                    s=sub[sub['size']==size]
                    pairs=list(match(s))
                    coverage.append(dict(release=release,state=state,span=span,size=size,misses=int((s.z<0).sum()),
                                         beats=int((s.z>0).sum()),pairs=len(pairs)))
                    for mi,be in pairs:
                        matches.append(dict(release=release,state=state,span=span,size=size,miss=mi.day,beat=be.day,
                            miss_z=mi.z,beat_z=be.z,gap=abs(mi.z+be.z),date=max(mi.day,be.day)))
                info.extend(matches)
    save('F2_coverage',coverage)
    pairs=save('F2_pairs',info)
    w=m[['release','asset','day',*HORIZONS,*['c_'+h for h in HORIZONS]]]
    a=pairs.merge(w.rename(columns={'day':'miss'}),on=['release','miss']).merge(
        w.rename(columns={'day':'beat'}),on=['release','beat','asset'],suffixes=('_miss','_beat'))
    params=['release','state','span','asset']
    for by in [params,params+['size']]:
        for key,g in a.groupby(by):
            rel,state,span,asset=key[:4]
            size=key[4] if len(key)==5 else 'all'
            for h in HORIZONS:
                mi=g[h+'_miss'].abs().to_numpy()
                be=g[h+'_beat'].abs().to_numpy()
                d=mi-be
                ok=np.isfinite(d)
                if not ok.any():
                    continue
                ordinary=g['c_'+h+'_miss'].abs().to_numpy()-g['c_'+h+'_beat'].abs().to_numpy()
                k=[rel,state,span,asset,size,h]
                event=family.add('F2',k+['miss_larger'],d,g.date)
                pair=family.add('F2',k+['paired'],d-ordinary,g.date)
                stats.append(dict(release=rel,state=state,span=span,asset=asset,size=size,horizon=h,unit=UNITS[asset][0],
                        avg_miss=mi[ok].mean(),avg_beat=be[ok].mean(),**add_stats(d),**paired(d,ordinary),
                        event_id=event,paired_id=pair))
    save('F2',stats,True)


def disagreements(m,family):
    out=[]
    all_dates=[]
    moves=m[m.release.eq('NFP')&m.asset.isin(['TU','US2','US2CFD','DX','DXY','DollarCFD','DXYd','EURUSD','USDJPY'])].copy()
    for alt,sign in [('U3',-1),('AHE',1)]:
        a=m[m.release.eq(alt)].drop_duplicates('time_utc').set_index('time_utc').surprise
        x=moves.copy()
        x['alt']=alt
        x['other']=x.time_utc.map(a)*sign
        x=x[(x.other*x.surprise)<0].copy()
        for state in ('hike','cycle'):
            active=x[x[state]].copy()
            active['state']=state
            for h in HORIZONS:
                active[h]=active[h]*active.direction
                active['c_'+h]=active['c_'+h]*active.direction
            all_dates.append(active[['alt','state','day','asset','surprise','other',*HORIZONS]])
            for asset,g in active.groupby('asset'):
                for span,d in slices(g):
                    for h in HORIZONS:
                        v=d[h].to_numpy()
                        control=d['c_'+h].to_numpy()
                        key=[alt,state,asset,span,h]
                        test=family.add('F4',key+['payrolls'],v,d.day,'both')
                        match=family.add('F4',key+['paired'],v-control,d.day,'both')
                        out.append(dict(opposed=alt,state=state,asset=asset,span=span,horizon=h,packets=len(d),
                                **add_stats(v),**paired(v,control),event_id=test,paired_id=match))
    save('F4_dates',pd.concat(all_dates))
    save('F4',out)


def run():
    m=pd.read_parquet(BASE/'market.parquet')
    m=m[~m.asset.isin(['EURCHF','EURJPY'])]
    family=Family('market')
    response(m,family)
    print('response',len(family.log),flush=True)
    asymmetry(m,family)
    print('asymmetry',len(family.log),flush=True)
    disagreements(m,family)
    family.finish()
    print('market',len(family.log))


if __name__=='__main__':
    run()
