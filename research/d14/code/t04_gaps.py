"""Relative-price restoration, direction of contribution, year-end splits and regime data."""
import numpy as np
import pandas as pd
from t04_freeze import prices, RULES, CONTROL
from t04_verify import W,T,SIG,save,price

HORIZONS=(5,20)
REGIMES=['spx50','dxy50','ust50','curve252','curve_positive','vix252','move252']

def read():
    return pd.read_csv(W/'frozen.csv',parse_dates=['date','start','episode'])

def state(dates):
    x=price('^GSPC')
    curve=(price('10y')-price('2y'))*100
    data={'spx50':x,'dxy50':price('DX-Y.NYB'),'ust50':price('10y'),
          'curve252':curve,'curve_positive':curve,'vix252':price('^VIX'),'move252':price('MOVE_JOINT')}
    # Use only sessions no later than each reference date. No earlier lookup around an explicit blank.
    out=pd.DataFrame(index=dates)
    for k,s in data.items():
        if k=='curve_positive':
            ref=pd.Series(0.,index=s.index)
        elif k.endswith('50'):
            ref=s.rolling(50).mean()
        else:
            ref=s.shift().rolling(252).median()
        values=pd.DataFrame({k+'_date':s.index,k+'_value':s,k+'_ref':ref})
        values[k]=(s>ref).astype(float).where(s.notna()&ref.notna())
        out=out.join(values.reindex(dates,method='ffill',tolerance=pd.Timedelta(days=5)))
    return out

def interval(x,y,dates,i,j,tag):
    good=(j>=0)&(j<len(dates))
    start=i.clip(0,len(dates)-1)
    stop=j.clip(0,len(dates)-1)
    end=dates.take(stop)
    year=dates.take(start).year
    turn=(year!=end.year)&good
    last=dates.searchsorted(pd.to_datetime(year.astype(str)+'-12-31'),'right')-1
    vals={tag+'end':end.where(good),tag+'turn':dates.take(last).where(turn)}
    for k,z in [('chip',x),('spx',y),('rel',x/y)]:
        vals[tag+k]=np.where(good,100*(z[stop]/z[start]-1),np.nan)
        vals[tag+k+'_dec']=np.where(turn,100*(z[last]/z[start]-1),np.nan)
        vals[tag+k+'_jan']=np.where(turn,100*(z[stop]/z[last]-1),np.nan)
        agg=(1+vals[tag+k+'_dec']/100)*(1+vals[tag+k+'_jan']/100)-1
        assert np.allclose(agg[turn]*100,vals[tag+k][turn])
    return vals

def gaps(x,signals):
    out=[]
    for chip,rows in signals.groupby('chip'):
        n=len(x)
        px=x[chip].to_numpy()
        sp=x['^GSPC'].to_numpy()
        ratio=px/sp
        a=rows.serial.to_numpy()
        assert x.index.take(a).equals(pd.DatetimeIndex(rows.date))
        assert np.allclose((ratio[a-5]/ratio[a]-1)*100,rows.ratio_lag_pct)
        base=rows[['date','start','group','chip','first','first20','chip5','^GSPC','gap_pp','ratio_lag_pct']].rename(columns={'^GSPC':'spx5'}).reset_index(drop=True)
        base['era']=np.where(base.date.dt.year.gt(2015),'2016+','1995-2015')
        base['p90_ready']=rows[chip+'_p90'].notna().to_numpy()
        for level in ['p90','p95']:
            base['over_'+level]=rows.gap_pp.ge(rows[chip+'_'+level]).to_numpy()
        for h in HORIZONS:
            end=a+h
            ok=end<n
            forward=a[:,None]+np.arange(1,h+1)
            levels=ratio[forward.clip(0,n-1)]
            reached=levels>=ratio[a-5,None]
            high=reached.any(axis=1)&ok
            offset=reached.argmax(axis=1)+1
            hits=np.where(high,a+offset,-1)
            d=base.copy()
            d['h']=h
            d['complete']=ok
            d['closed']=np.where(ok,high.astype(float),np.nan)
            d['delay']=np.where(high,offset,np.nan)
            d['retained']=np.where(ok,reached[:,-1].astype(float),np.nan)
            d['narrower']=np.where(ok,(levels[:,-1]>ratio[a]).astype(float),np.nan)
            d['recovered_fraction']=np.where(ok,np.log(levels[:,-1]/ratio[a])/np.log(ratio[a-5]/ratio[a]),np.nan)
            rise=np.log(px[hits]/px[a])
            broad=-np.log(sp[hits]/sp[a])
            # Alternative absolute question. Did each leg return to its own pre-week level?
            # This is distinct from a recovery of the relative price ratio.
            up=px[forward.clip(0,n-1)]>=px[a-5,None]
            down=sp[forward.clip(0,n-1)]<=sp[a-5,None]
            opposite=(rows['^GSPC'].to_numpy()>0)&(rows.chip5.to_numpy()<0)
            for label,v in [('chip',up),('spx',down)]:
                d[label+'_reset']=np.where(ok&opposite,v.any(axis=1).astype(float),np.nan)
                d[label+'_reset_day']=np.where(ok&opposite&v.any(axis=1),v.argmax(axis=1)+1,np.nan)
            d['leader']=np.select([~ok,~high,rise>broad,broad>rise],['unknown','open','chip','SPX'],default='tie')
            assert (d.leader=='tie').sum()==0
            d['chip_led']=np.where(ok,d.leader.eq('chip').astype(float),np.nan)
            d['spx_led']=np.where(ok,d.leader.eq('SPX').astype(float),np.nan)
            legs=interval(px,sp,x.index,a,end,'fwd_')
            legs.update(interval(px,sp,x.index,a-5,a,'week_'))
            legs.update(interval(px,sp,x.index,a,hits,'hit_'))
            d=pd.concat([d,pd.DataFrame(legs)],axis=1)
            assert np.allclose(d.week_chip,d.chip5)
            assert np.allclose(d.week_spx,d.spx5)
            assert (d.loc[ok,'closed']==d.loc[ok,'chip_led']+d.loc[ok,'spx_led']).all()
            out.append(d)
    return pd.concat(out,ignore_index=True).sort_values(['date','group','h'])

def base_group(name):
    if name in ['fixed_SOX','fixed_SMH']:return 'opposite_'+name[-3:]
    return 'opposite'

def cases(x,name,era='all'):
    y=x if era=='all' else x[x.era.eq(era)]
    event=y[y.group.eq(name)&y['first']]
    base=y[y.group.eq(base_group(name))]
    if name in ['p90','p95']:
        base=base[base.p90_ready]
    return event,base

def binary(q,measure,prefix):
    v=q[measure].dropna()
    return {prefix+'n':len(v),prefix+'hits':int(v.sum()),prefix+'rate':v.mean() if len(v) else np.nan}

def summarize_one(q,prefix):
    ready=q[q.complete]
    n=len(ready)
    closed=ready[ready.closed.eq(1)]
    result={prefix+'n':n,prefix+'closed':len(closed),prefix+'chip_led':int(ready.chip_led.sum()),
            prefix+'spx_led':int(ready.spx_led.sum()),prefix+'retained':int(ready.retained.sum()),
            prefix+'narrower':int(ready.narrower.sum()),prefix+'open':n-len(closed),
            prefix+'chip_up':ready.fwd_chip.gt(0).sum(),prefix+'spx_down':ready.fwd_spx.lt(0).sum(),
            prefix+'close_rate':len(closed)/n if n else np.nan,
            prefix+'median_first_close':closed.delay.median() if len(closed) else np.nan}
    for side in ['chip','spx']:
        z=side+'_reset'
        result[prefix+z]=int(ready[z].sum()) if ready[z].count()==n else np.nan
        result[prefix+z+'_n']=ready[z].count()
    for z in ['fwd_chip','fwd_spx','fwd_rel','gap_pp','recovered_fraction']:
        result[prefix+'median_'+z]=ready[z].median() if n else np.nan
    return result

def summarize(x):
    out=[]
    for h,g in x.groupby('h'):
        for name in RULES:
            for era in ['all','1995-2015','2016+']:
                q,b=cases(g,name,era)
                pos=g[g.group.eq('positive_gap')&((g.era==era)|(era=='all'))]
                if name in ['p90','p95']:size=pos[pos['over_'+name]]
                else:size=pos[pos.gap_pp.ge(5)]
                obs=summarize_one(q,'')
                out.append(dict(group=name,era=era,h=h,**obs,**summarize_one(b,'opposite_'),
                                **summarize_one(b[b['first']],'opposite_episode_'),
                                **summarize_one(q[q.first20],'quiet20_'),
                                **summarize_one(pos,'any_lag_'),**summarize_one(size,'large_lag_')))
    return pd.DataFrame(out)

def run():
    x=prices()
    f=read()
    # Keep all eligible dates for controls, and first observations only for event groups.
    f=f[f.group.isin(CONTROL)|f['first']&f.group.isin(RULES)]
    z=gaps(x,f)
    anchors=x.index[x.index>='1995']
    pre=state(x.index).shift().loc[anchors].rename_axis('date').reset_index()
    current=state(x.index).loc[[x.index[-2],SIG]].rename_axis('date').reset_index()
    save(current,'regime_now')
    save(pre[pre.date.isin(z.loc[z.group.isin(RULES),'date'])],'regimes')
    z=z.merge(pre[['date',*REGIMES]],on='date',validate='m:1')
    z.to_pickle(W/'gaps.pkl')
    save(z[z.group.isin(RULES)],'paths')
    summary=summarize(z)
    save(summary,'closure')
    print(summary.query('group in ["fixed","p95","p90"]')[['group','h','era','n','closed','chip_led','spx_led','retained','narrower','median_fwd_chip','median_fwd_spx','opposite_n','opposite_closed','large_lag_n','large_lag_closed']].round(2).to_string(index=False))
    print(current[[*REGIMES,'curve252_value','curve252_ref']].to_string(index=False))
if __name__=='__main__':run()
