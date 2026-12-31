"""Prespecified P1–P9 and labelled secondary estimates."""
from stats_A import *
import sys

def estimated(x,key,judge,h):
    y,g,valid=basepair(x,key,judge,h)
    w,c=x['week'],x['cost']
    def compute(i,group=g,outcome=y,cost=c):
        return spread(w[i],outcome[i],cost[i],group[i])
    return y,g,valid,compute

def core(a):
    primary={}; controls=[]; cs={}; byclass=[]; modes=[]; thin=[]; yearly=[];details=[]
    for j,(key,field) in enumerate(SPEC):
        judge='W_last_'+field
        e=a[a['turn_'+key]!=0]
        x=arrays(e)
        allx=arrays(a[['turn_mom','turn_vote',judge,'week','year','cost','y5','y20','y60']])
        cls=np.unique(x['class'])
        cm={k:x['class']==k for k in cls}
        fx=np.isin(x['class'],FX)
        markets={market:x['market']==market for market in np.unique(x['market'])}
        regimes={'vol_high':x['vol_high']==1,'vol_low':x['vol_high']==0,
                 'above_200':x['side200']==1,'below_200':x['side200']==-1,
                 'USD_up':x['usd']==1,'USD_down':x['usd']==-1,
                 'D20_100_with':x['D_long']*x['turn_'+key]>0,'D20_100_against':x['D_long']*x['turn_'+key]<0}
        for hi,h in enumerate(H):
            i=j*3+hi
            y,g,ok,est=estimated(x,key,judge,h)
            c=x['cost'];sg=x['turn_'+key]
            base=dict(test='P'+str(i+1),turn=key,judge=judge,h=h)
            for p,period in periods(x).items():
                b=dict(**base,period=p)
                z=ok&period
                observed=est(z)
                primary[i,p]=dict(**b,**observed[0])
                # Match on daily characteristics, preserve treatment label and direction.
                for name,label in [('C1','D_proxy'),('C2','matches'),('C4','W_now_'+field)]:
                    if name=='C2':
                        use=z&np.isfinite(x['mat'+str(h)])&np.isfinite(x['mat_cost'])
                        ctr=est(use,g,x['mat'+str(h)]*sg,x['mat_cost'])
                        common=ctr
                        overlap=np.nan
                    else:
                        other=arm(x,key,label)
                        use=period&np.isfinite(y)&np.isfinite(c)&(other!=0)
                        ctr=est(use,other)
                        use=use&z
                        common=est(use,other)
                        overlap=np.mean(g[use]==other[use])
                    compare=common_delta(est(use),common)
                    rec=dict(**b,control=name,alternative=label,**ctr[0],common_events=int(use.sum()),judge_agreement=overlap,
                             alternative_common=common[0]['gross_gap'],**compare)
                    controls.append(rec)
                    cs[i,p,name]=rec
                u=allx
                use=(u['turn_mom']==0)&(u['turn_vote']==0)&periods(u)[p]&np.isfinite(u['y'+str(h)])&(np.nan_to_num(u[judge])!=0)
                weekly=one(u['week'][use],u['y'+str(h)][use]*np.sign(u[judge][use]),u['cost'][use])[0]
                controls.append(dict(**b,control='C3',alternative='weekly_only_no_turn',**{'weekly_'+k:v for k,v in weekly.items()}))
                for k,mask in cm.items():
                    byclass.append(dict(**b,group=k,measure='raw',**est(z&mask)[0]))
                    if k in FX:
                        adj=sg*x['fx'+str(h)]
                        byclass.append(dict(**b,group=k,measure='USD_residual',**est(z&mask&np.isfinite(adj),g,adj)[0]))
                for k,mask in regimes.items():
                    modes.append(dict(**b,regime=k,**est(z&mask)[0]))
                years={}
                for year in np.unique(x['year'][z]):
                    score=est(z&(x['year']==year))[0]
                    years[year]=score['gross_gap']
                    if p=='all':yearly.append(dict(**base,year=year,**score))
                best=sorted([k for k,v in years.items() if np.isfinite(v)],key=years.get,reverse=True)[:2]
                masks={'drop_best_two':~np.isin(x['year'],best),'drop_2008_2020':~np.isin(x['year'],[2008,2020]),
                       **{'drop_'+k:~v for k,v in cm.items()},'NY_verified_FX_only':x['eligible_clock'],
                       'NY_FX_subset':fx&x['eligible_clock'],'no_FX':~fx,
                       'no_lagged_benchmarks':~np.isin(x['class'],['energy','yields'])&(x['market']!='COPPER'),
                       'Mon_Thu':pd.DatetimeIndex(x['date']).day_of_week.to_numpy()<4}
                for name,mask in masks.items():
                    thin.append(dict(**b,stress=name,omitted_years=','.join(map(str,best)) if name=='drop_best_two' else '',**est(z&mask)[0]))
                if h==20:
                    late=np.isfinite(x['delayed'])&z
                    thin.append(dict(**b,stress='entry_t4_all',**est(late,g,sg*x['delayed'])[0]))
                if p=='all':
                    for m,mask in markets.items():
                        details.append(dict(**b,market=m,**est(z&mask)[0]))
        print('controls and slices',key,field,flush=True)
    save('controls',controls);save('by_class',byclass);save('regimes',modes);save('thin',thin)
    save('by_year',yearly);save('by_market',details)
    placebo(a,primary)
    ps=[primary[i,'all']['placebo_p'] for i in range(9)]
    for i,(worst,best) in enumerate(zip(bh(ps+[1]*3)[:9],bh(ps+[0]*3)[:9])):
        row=primary[i,'all']
        train=primary[i,'through_2018']['gross_gap']
        hold=primary[i,'2019_2026']['gross_gap']
        positive=row['gross_gap']>0
        fdr=worst<=.1 and positive
        stable=train>0 and hold>0
        beats=all(cs[i,'all',k]['increment_lo90']>0 for k in ['C1','C2'])
        count=int(fdr)+int(stable)+int(beats)
        grade='D' if not positive or (train>0 and hold<=0) else ['C','C','B','A'][count]
        row.update(bh12_upper=worst,bh12_lower=best,passes_cut=fdr,positive_both=stable,beats_C1_C2=beats,grade=grade)
    save('tests_A',[primary[i,p] for i in range(9) for p in PERIODS])

def secondary(a):
    paths=[];cases=[];variations=[]
    for key in ['mom','vote','rsi','macd']:
        x=arrays(a[a['turn_'+key]!=0])
        sg=x['turn_'+key]
        for p,period in periods(x).items():
            alts={'mom':['W_last_vote','W_last_macd','W_last_rsi','D_long'],'vote':['W_last_trend','W_last_mom'],
                  'macd':['W_last_trend','W_last_macd'],'rsi':['W_last_trend','W_last_rsi']}[key]
            for judge in alts:
                for h in H:
                    y,g,ok,est=estimated(x,key,judge,h)
                    variations.append(dict(period=p,turn=key,judge=judge,h=h,**est(ok&period)[0]))
            if key not in ['mom','vote']:continue
            cells={k:x['class']==k for k in np.unique(x['class'])}
            cells['all']=np.ones(len(sg),bool)
            for field in ['trend','mom','vote']:
                y,g,ok,_=estimated(x,key,'W_last_'+field,20)
                mae=np.where(sg>0,x['mae1'],x['mae-1'])
                for side in [1,-1]:
                    valid=period&ok&(g==side)&np.isfinite(mae)
                    groups={**cells,'all_intraday':x['path_hl']==1,'closing_or_mixed':x['path_hl']==0}
                    for label,select in groups.items():
                        ix=valid&select
                        if not ix.any():continue
                        week=x['week'][ix]
                        z=mae[ix];order=np.argsort(z)
                        weights=1/np.bincount(week)[week[order]]
                        pct=np.cumsum(weights)/weights.sum()
                        q=z[order][np.searchsorted(pct,[.5,.9,.95])]
                        st=one(week,y[ix],x['cost'][ix])[0]
                        paths.append(dict(period=p,turn=key,judge=field,group=label,alignment='WITH' if side==1 else 'AGAINST',
                                          **st,hl_share_events=x['path_hl'][ix].mean(),mae_mean=np.average(z[order],weights=weights),
                                          mae50=q[0],mae90=q[1],mae95=q[2]))
            for h in H:
                y=sg*x['y'+str(h)]
                valid=np.isfinite(y)&period
                for t in [1,-1]:
                    for m in [1,-1]:
                        for direction in [1,-1]:
                            ix=valid&(x['W_last_trend']==t)&(np.sign(x['W_last_mom'])==m)&(sg==direction)
                            cases.append(dict(period=p,turn=key,h=h,case='weekly_cross',trend=t,mom=m,direction=direction,
                                              **one(x['week'][ix],y[ix],x['cost'][ix])[0],
                                              mae20_mean=one(x['week'][ix],mae[ix],x['cost'][ix])[0]['gross'] if h==20 else np.nan))
    save('path',paths);save('secondary_variants',variations)
    x=arrays(a)
    for k in ['full','nine']:
        for p,per in periods(x).items():
            for h in H:
                y=x[k]*x[f'y{h}']
                for first in [True,False]:
                    ix=per&np.isfinite(y)&(x[k]!=0)&((x['first_'+k]!=0)==first)
                    cases.append(dict(period=p,turn='agreement',h=h,case=k+('_first' if first else '_later'),**one(x['week'][ix],y[ix],x['cost'][ix])[0]))
    save('cases',cases)

if __name__=='__main__':
    cache=Path(sys.argv[1])
    b=read()
    s=pd.read_pickle(cache) if cache.is_file() else build(b)
    a=prepare(s,b)
    print('event tables saved',flush=True)
    core(a)
    secondary(a)
