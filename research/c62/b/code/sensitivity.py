"""Supplementary diagnostics after seeing pooled B outputs. No new model fits.
Compare fresh turns with all dates, hold monitoring consistent across matched
sets, document match quality and test transport of the fixed score by class."""
from state_B import *
from core import gap,compare,as_sign,matchmean,avg
from paths import paths
from lead import model_report
from touch import groups
def run():
    s=pd.read_pickle(WORK/'state.pkl')
    b=states.read()
    sig=as_sign(s.W_last_trend)
    dm=as_sign(s.D_mom)
    w=np.asarray((s.index-pd.Timestamp(BASE)).days//7)
    early=np.asarray(s.index.year<=2018)
    fresh=s.turn_mom.to_numpy()!=0
    allrows=np.ones(len(s),bool)
    masks=[allrows,early,~early]
    idx=np.load(WORK/'match.npy')
    q10=np.load(WORK/'last.npy')
    rank=np.load(WORK/'rank.npy')
    distance=s.distance.to_numpy()
    p=paths(b,s,20)
    # In every arm compare identical events to the mean of their own five donors.
    rows=[];balance=[]
    full=p.high_low.to_numpy()==1
    fullset=full&full[idx].all(axis=1)
    base=np.isfinite(p.range_u)&(sig*dm!=0)&(idx[:,0]>=0)
    base=base.to_numpy()
    metrics={}
    for field in ['range_u','rv_ratio','range_scaled','close_range_u','end_1u','high_low']:
        x=p[field].to_numpy()
        metrics[field]=(x,matchmean(x,idx))
    for label,up,down in [('weekly','up2','down2'),('other','down2','up2'),('close_weekly','close_up2','close_down2')]:
        a=p[up].to_numpy()
        b0=p[down].to_numpy()
        metrics[label]=(np.where(sig>0,a,b0),np.where(sig>0,matchmean(a,idx),matchmean(b0,idx)))
    for period,mask in zip(PERIODS,masks):
        for sample,sel in [('all',allrows),('fresh',fresh),('full_set',fullset),('fresh_full_set',fullset&fresh)]:
            for key,(x,y) in metrics.items():
                ok=base&mask&sel&np.isfinite(y)&np.isfinite(x)
                l=np.flatnonzero(ok&(sig*dm<0))
                r=np.flatnonzero(ok&(sig*dm>0))
                a=gap(w,l,x,r,x)
                v=gap(w,l,y,r,y)
                z=compare(a,v,1)
                rows.append(dict(period=period,sample=sample,measure=key,**a[0],matched_left=v[0]['left'],
                    matched_right=v[0]['right'],matched_gap=v[0]['gap'],residual=z['increment'],se_residual=z['increment_se'],
                    lo95_residual=z['increment']-1.96*z['increment_se'],hi95_residual=z['increment']+1.96*z['increment_se']))
        paired=pd.read_csv(OUT/'events_B.csv.gz',usecols=['p10_event']).p10_event.to_numpy()
        for sample,sel,donors in [('options',base,idx),('P10',paired,q10)]:
            i=np.flatnonzero(sel&mask)
            j=donors[i]
            delta=np.abs(distance[i,None]-distance[j])
            dr=np.abs(rank[i,None]-rank[j])
            dt=(s.index.to_numpy(dtype='datetime64[D]')[i,None]-s.index.to_numpy(dtype='datetime64[D]')[j]).astype(int)
            balance.append(dict(period=period,sample=sample,events=len(i),weeks=np.unique(w[i]).size,
                links=j.size,unique_donors=np.unique(j).size,median_age_days=np.median(dt),age_p90=np.quantile(dt,.9),
                median_distance_gap_U=np.median(delta),p90_distance_gap_U=np.quantile(delta,.9),
                median_rank_gap=np.nanmedian(dr),p90_rank_gap=np.nanquantile(dr,.9),
                cross_era_links=(early[j]!=early[i,None]).sum(),clock_type_changed=(s.clock.to_numpy()[j]!=s.clock.to_numpy()[i,None]).mean()))
    save('matched_sensitivity.csv',rows)
    save('balance.csv',balance)
    # Re-rank within class using the original probabilities, with fractional ties.
    event=pd.read_csv(OUT/'feature_events.csv.gz')
    by=[]
    for (period,cl),d in event.groupby(['period','class']):
        for model in ['full','best_single']:
            z=model_report(d.week.to_numpy(),d.hit.to_numpy(),d['p_'+model].to_numpy(),d.p_base.iat[0])
            by.append(dict(period=period,group=cl,model=model,**z))
    save('feature_classes.csv',by)
    # Paired Brier comparison of frozen full and best single.
    inc=[]
    for period,d in event.groupby('period'):
        value=(d.hit-d.p_best_single)**2-(d.hit-d.p_full)**2
        diff,n,score=avg(d.week.to_numpy(),value.to_numpy())
        inc.append(dict(period=period,n=len(d),weeks=n,full_gain_over_single=diff,lo95=diff-1.96*hac(score),hi95=diff+1.96*hac(score)))
    save('model_difference.csv',inc)
if __name__=='__main__':run()
