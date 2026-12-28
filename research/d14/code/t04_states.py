"""C12 conditioning for a binary cross-market outcome and pre-outcome nearest links."""
import numpy as np
import pandas as pd
from states import nearest, conditions
from condition import market
from event_stats import summarize
from t04_gaps import cases,HORIZONS
from t04_layers import KEYS
from t04_verify import T,W,SIG,save,price

STATE=['state_date','week','month','ma50','ma200','rv','y2w','y2m','yield_date','net','change','pctile','published','position']
def rank_asset_closes():
    historical=pd.read_csv(T/'04_state_paths.csv',parse_dates=['source_date'])
    targets=pd.read_csv(T/'04_targets.csv',index_col='asset')
    out=[]
    for (key,asset),z in historical.groupby(['group','asset']):
        y=z[z.source_date.lt(SIG)].set_index('source_date')
        top=nearest(y,targets.loc[asset]).copy()
        top['rank']=np.arange(1,len(top)+1)
        top['as_of']=targets.loc[asset,'as_of']
        out.append(top.reset_index())
    return pd.concat(out,ignore_index=True)

def gap_states():
    x=pd.read_pickle(W/'gaps.pkl')
    records=[]
    ranks=[]
    us=price('^GSPC').index
    asof=us[us<SIG].max()
    for focus in ['^SOX','^GSPC']:
        # Use SOX throughout as the continuous semiconductor state, including three ETF-only triggers.
        state=market(focus)[1]
        target=state.loc[asof]
        states=state.copy()
        states['state_date']=states.index
        states=states.reindex(columns=STATE).shift()
        z=x.join(states,on='date').set_index('date')
        for h in HORIZONS:
            table=z[z.h.eq(h)&z.complete]
            for group in KEYS:
                rows,b=cases(table,group)
                for label,ids in [('all',rows.index.notna()),*conditions(rows)]:
                    chosen=rows.loc[ids]
                    base_condition=b.loc[dict(conditions(b))[label]] if label!='all' else b
                    for col in ['closed','narrower','retained','fwd_rel']:
                        rule=f'From divergence close through +{h} US closes. '+dict(
                            closed='Ratio reached pre-week level by deadline.',
                            narrower='Ratio higher at deadline.',
                            retained='Ratio at or above pre-week level at deadline.',
                            fwd_rel='Chip / SPX ratio return at deadline (%).')[col]
                        result=summarize(chosen,b,col,rule,label,focus)
                        if col!='fwd_rel':
                            result.pop('median')
                            result.pop('base_median')
                        result.update(same_state_n=len(base_condition),same_state_positive=base_condition[col].gt(0).sum())
                        records.append(dict(group=group,h=h,**result))
                chosen=nearest(rows,target).copy()
                chosen['as_of']=asof
                chosen['asset_state']=focus
                chosen['rank']=np.arange(1,len(chosen)+1)
                ranks.append(chosen.reset_index()[['group','date','h','rank','asset_state','as_of','distance','blocks',
                         *STATE,'chip','gap_pp','closed','delay','leader','retained','narrower','fwd_chip','fwd_spx','fwd_rel',
                         'fwd_turn','fwd_chip_dec','fwd_chip_jan','fwd_spx_dec','fwd_spx_jan','fwd_rel_dec','fwd_rel_jan']])
    return pd.DataFrame(records),pd.concat(ranks)

def run():
    rec,ranks=gap_states()
    save(rec,'gap_splits')
    save(ranks,'gap_nearest')
    all_pre=rank_asset_closes()
    save(all_pre,'nearest_without_outcome_screen')
    print(all_pre.groupby(['group','asset']).size().unstack().to_string())
    print(ranks.query('group=="fixed" and asset_state=="^SOX" and h==20')[['date','chip','gap_pp','closed','leader','fwd_chip','fwd_spx']].round(2).to_string(index=False))

if __name__=='__main__':run()
