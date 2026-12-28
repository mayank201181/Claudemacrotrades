"""Release clocks, run after condition.py 1. Bring the exact same state variables onto exact intraday windows."""
import pandas as pd
import numpy as np
from t01_calendar import D, save
from states import nearest, conditions
from event_stats import summarize, release_bases

def run():
    state=pd.read_csv(D/'01_state_paths.csv',parse_dates=['anchor']).rename(columns={'anchor':'date'})
    marks=pd.read_csv(D/'01_marks.csv',parse_dates=['date'])
    targets=pd.read_csv(D/'01_targets.csv').set_index('asset')
    releases=pd.read_csv(D/'01_releases.csv',parse_dates=['date']).fillna({'flags':''}).set_index('date')
    fields=['state_date','week','month','ma50','ma200','rv','y2w','y2m','yield_date','net','change','pctile','published','position']
    rows=[]
    matched=[]
    for sym,key in [('ZT=F','TU'),('ZN=F','TY'),('EURUSD=X','EURUSD')]:
        windows={'m30':'09:00','m60':'09:30','release_close':('17:00' if key=='EURUSD' else '15:00')}
        src=marks[marks.asset.eq(key)].set_index('date')
        x=state[state.asset.eq(sym)].set_index('date')[fields].join(src[list(windows)+['source','D0','next','hour_08_09','hour_08_close']]).join(releases[['group','flags','surprise','z']])
        assert x.index.is_unique and len(x)==1036
        x=x.sort_index()
        groups={'all surveyed':x,'last Dec':x[x.group.eq('last Dec')],'first Jan':x[x.group.eq('first Jan')],
                'unflagged':x[x.group.eq('ordinary')],'cutover':x[x.group.eq('cutover')],
                'first full week':x[x['flags'].str.contains('return1')],
                'estimated':x[x['flags'].str.contains('estimated')],
                'after estimate':x[x['flags'].str.contains('postEstimate1')],
                'storm':x[x['flags'].str.contains('storm')]}
        for label,s in groups.items():
            for split,mask in [('all',s.index.notna()),*conditions(s)]:
                sample=s.loc[mask]
                for metric,end in windows.items():
                    result=summarize(sample,x,metric,'08:30 to '+end+' NY, release day, %',split,key)
                    result['abs_median']=sample[metric].abs().dropna().median() if result['n'] else np.nan
                    result['base_abs_median']=x[metric].abs().median()
                    rows.append({'sample':label,**result})
            near=nearest(s,targets.loc[sym]).copy()
            near['rank']=np.arange(1,len(near)+1)
            near['asset']=key
            near['sample']=label
            near['as_of']=targets.loc[sym,'as_of']
            matched.append(near.reset_index())
    save(release_bases(pd.DataFrame(rows),'all surveyed','unflagged'),'intraday_splits')
    save(pd.concat(matched,ignore_index=True),'intraday_nearest')

if __name__=='__main__':run()
