"""Same-tenor controls and C12 states. No 2026 year-end sales in outcomes."""
import math
import numpy as np
import pandas as pd
from t09_list import T
from t09_auction import save
from states import conditions,nearest
from event_stats import summarize

WINDOWS={
 'btc':'Auction bid-to-cover ratio',
 'btc_vs5':'Sale ratio less mean of prior five same-tenor auctions',
 'pd_pct':'Dealer percent of accepted competitive bids at auction',
 'pd_pct_vs5':'Dealer share less mean of prior five same-tenor auctions (pp)',
 'prior_leg_bp':'Penultimate to last Treasury close before sale (bp)',
 'into_bp':'Prior CMT close to inferred prebid (bp)',
 'tu_selloff':'Prior TU mark minus prebid TU mark (price points)',
 'stop_minus_prior_bp':'Stop less prior CMT close (bp)',
 'proxy_tail_bp':'Stop less inferred prebid (bp), positive proxy tail',
 'proxy_verified_clock_bp':'Stop less inferred prebid (bp), time on file only',
 'tail_above_fit_noise_bp':'Stop less inferred prebid less prior daily fit RMSE (bp)',
 'through_beyond_fit_noise_bp':'Inferred prebid less stop less prior daily fit RMSE (bp)',
 'close_from_stop_bp':'Stop to auction-date CMT close (bp)',
 'close_from_prebid_bp':'Estimated prebid to auction-date CMT close (bp)',
 'd0':'Prior to auction-date CMT close (bp)',
 'next_leg_bp':'Auction-date to next CMT close (bp)',
 'd1':'Prior to next CMT close (bp)',
 'd1_fall':'Prior less next CMT close (bp), positive for yield fall',
 'next_from_stop_bp':'Stop to next CMT close (bp)',
 'next_from_prebid_bp':'Estimated prebid to next CMT close (bp)',
 'd2':'Prior to second following CMT close (bp)',
 'd2_dec':'Prior to final December CMT close for +2 across year-end (bp)',
 'd2_jan':'Final December to second following CMT close for +2 across year-end (bp)'}
FOCUS=['btc_vs5','pd_pct_vs5','into_bp','proxy_tail_bp','close_from_prebid_bp','close_from_stop_bp','next_leg_bp','d0','d1','d2','d2_dec','d2_jan']

def paired(b,field,prefix):
    y=b[field].dropna()
    return {prefix+'n':len(y),prefix+'up':y.gt(0).sum(),prefix+'down':y.lt(0).sum(),
            prefix+'median':y.median() if len(y) else np.nan,prefix+'abs_median':y.abs().median() if len(y) else np.nan}

def chance(trial,n,k):
    if not len(trial) or not n:return np.nan
    p=trial.gt(0).mean()
    sel=range(k,n+1) if k>=n*p else range(k+1)
    return sum(math.comb(n,i)*p**i*(1-p)**(n-i) for i in sel)

def run():
    states=pd.read_csv(T/'09_state_paths.csv',parse_dates=['anchor'])
    targets=pd.read_csv(T/'09_targets.csv').set_index('asset')
    fields=['state_date','week','month','ma50','ma200','rv','y2w','y2m','yield_date','net','change','pctile','published','position']
    x=pd.read_csv(T/'09_marks.csv',parse_dates=['date'])
    x=x.merge(states[['anchor','asset',*fields]],left_on=['date','asset'],right_on=['anchor','asset'],validate='1:1')
    x['tu_selloff']=x.prior_tu-x.prebid_tu
    x['d1_fall']=-x.d1
    assert len(x)==len(states)==784
    out=[]
    parts=[]
    closest=[]
    for tenor,c in x.groupby('asset'):
        c=c.set_index('date')
        f=c.group.eq('festive')
        for group,which,regime in [
                ('all',True,True),('ordinary',~f,True),('festive',f,True),
                ('all_after_hike',True,c.raising),('all_no_hike',True,~c.raising),
                ('festive_after_hike',f,c.raising),('festive_no_hike',f,~c.raising),
                ('festive_hike_within_92d',f,c.raising_92d),
                ('festive_known_cutoff',f,c.published_time)]:
            chosen=c.loc[f|~f] if group=='all' else c.loc[which&regime]
            pool=c if regime is True else c[regime]
            ordinary=pool[pool.group.eq('ordinary')]
            for k,window in WINDOWS.items():
                b=summarize(chosen,c,k,window,'all',tenor)
                n=b['n']
                row=dict(group=group,**b)
                row.update(paired(ordinary,k,'ordinary_'))
                row.update(paired(pool,k,'same_filter_'))
                row.update(paired(c,k,'all_'))
                row['down']=chosen[k].lt(0).sum()
                row['abs_median']=chosen[k].abs().median() if n else np.nan
                row['iid_same_filter']=chance(pool[k].dropna(),n,b['above']) if 0<n<=15 else np.nan
                if 10<n<=15:
                    row['dates']=' '.join(str(dt)[:10] for dt in chosen.index[chosen[k].notna()])
                    row['iid_chance_same_or_more_extreme']=chance(c[k].dropna(),n,b['above'])
                out.append(row)
            if group not in ('all','festive','festive_after_hike'):continue
            all_masks={'all':c.index.notna(),**dict(conditions(c))}
            for name,mask in [('all',chosen.index.notna()),*conditions(chosen)]:
                for k in FOCUS:
                    rec=summarize(chosen.loc[mask],c,k,WINDOWS[k],name,tenor)
                    matches=c.loc[all_masks[name]]
                    rec.update(paired(matches,k,'same_state_'))
                    rec['iid_same_state']=chance(matches[k].dropna(),rec['n'],rec['above']) if 0<rec['n']<=10 else np.nan
                    parts.append(dict(group=group,**rec))
            rank=nearest(chosen,targets.loc[tenor])
            rank['rank']=np.arange(1,len(rank)+1)
            rank['as_of']=targets.loc[tenor,'as_of']
            rank['sample']=group
            closest.append(rank.reset_index()[['date','asset','as_of','sample','rank','distance','blocks',*fields,*FOCUS]])
    save(pd.DataFrame(out),'summary')
    save(pd.DataFrame(parts),'auction_splits')
    save(pd.concat(closest),'auction_nearest')
    print(pd.DataFrame(out).query('asset=="2y" and group in ["festive","festive_after_hike"] and metric in ["tu_selloff","into_bp","d0","close_from_stop_bp","next_leg_bp","d1"]').loc[:,['metric','group','n','above','median','base_n','base_above','base_median','iid_chance_same_or_more_extreme','iid_same_filter']].to_string(index=False))

if __name__=='__main__':run()
