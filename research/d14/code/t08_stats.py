"""D14.8 exact event windows, ordinary controls, publication-day state splits and tone checks."""
import pandas as pd
import math
import numpy as np
from t08_inputs import D, save
from t08_quotes import LABEL, CLOSE
from states import nearest, conditions
from event_stats import summarize, release_bases

def groups(q):
    return {'all':q,'ordinary':q[~q.selected],'selected':q[q.selected],
            'December':q[q.december],'hike':q[q.hike],'two or more dissents':q[q.two_plus],
            'December hike':q[q.december&q.hike],
            'unanimous December hike':q[q.december&q.hike&q.n_dissent.eq(0)],
            '26-31 December':q[q.holiday],'hike confirmed clock':q[q.hike&q.status.eq('official')],
            'December hike confirmed clock':q[q.december&q.hike&q.status.eq('official')],
            'hawkish vs chair':q[q.chair_comparison.eq('hawkish')],
            'other vs chair':q[q.chair_comparison.isin(['flat','dovish'])]}

def detail(frame,measure,retention=False):
    a=frame[measure].dropna()
    if retention:return [len(a),int(a.sum())]
    return [len(a),int(a.gt(0).sum()),a.median() if len(a) else np.nan,a.abs().median() if len(a) else np.nan]

def thin(t,x,measure):
    a=t[measure].dropna()
    b=x[measure].dropna()
    n=len(a)
    if n==0 or n>10:return ['', '', np.nan]
    p=b.gt(0).mean()
    k=a.gt(0).sum()
    tail=range(k,n+1) if k>=n*p else range(k+1)
    return ['THIN',' '.join(a.index.strftime('%Y-%m-%d')),sum(math.comb(n,i)*p**i*(1-p)**(n-i) for i in tail)]

def run():
    dates=pd.read_csv(D/'08_calendar.csv',parse_dates=['date']).set_index('date')
    dates=dates[~dates.scheduled_only]
    cal=dates.join(pd.read_csv(D/'08_tone.csv',parse_dates=['date']).set_index('date')[['chair_comparison','opening_comparison']])
    marks=pd.read_csv(D/'08_marks.csv',parse_dates=['date'])
    states=pd.read_csv(D/'08_state_paths.csv',parse_dates=['anchor']).drop_duplicates(['asset','anchor'])
    targets=pd.read_csv(D/'08_targets.csv').set_index('asset')
    rows=[]
    keep=[]
    split=[]
    near=[]
    tone=[]
    controls=cal[~cal.selected]
    for sample,t in groups(cal).items():
        for comp in ['chair_comparison','opening_comparison']:
            out={'sample':sample,'comparison':comp}
            for z,stem in [(t,''),(controls,'ordinary_'),(cal,'base_')]:
                a=z[comp].dropna()
                out.update({stem+'n':len(a),stem+'hawkish':a.eq('hawkish').sum(),
                            stem+'flat':a.eq('flat').sum(),stem+'dovish':a.eq('dovish').sum()})
            tone.append(out)
    for sym,key in LABEL.items():
        st=states[states.asset.eq(sym)].set_index('anchor')
        fields=['state_date','week','month','ma50','ma200','rv','y2w','y2m','yield_date','net','change','pctile','published','position']
        x=marks[marks.asset.eq(key)].set_index('date').join(cal).join(st[fields])
        assert len(x)==len(dates) and x.index.is_unique
        # Retaining a sign can happen after partial reversal. Test true extension separately.
        for end in ['release_close','release_next']:
            good=x.m30.notna()&x.m30.ne(0)&x[end].notna()
            x['extend_m30_'+end]=(x.m30*(x[end]-x.m30)>0).astype(float).where(good)
        ordinary=x[~x.selected]
        windows={'m30':'14:00 to 14:30 NY','m60':'14:00 to 15:00 NY',
                 'release_close':f'14:00 to {CLOSE[key]}:00 NY same date',
                 'release_next':f'14:00 to next session {CLOSE[key]}:00 NY within two calendar days',
                 'next_leg':f'{CLOSE[key]}:00 NY to next session same clock within two calendar days',
                 'D0':'previous vendor close to release date close',
                 'next_day':'release date to next vendor close within two calendar days'}
        names=['n','up','median','abs_median']
        short=['n','held']
        for label,t in groups(x).items():
            for field,window in windows.items():
                rows.append([key,label,field,window]+detail(t,field)+detail(ordinary,field)+detail(x,field)+thin(t,x,field))
            for field in [k for k in x if k.startswith(('keep_','extend_'))]:
                keep.append([key,label,field]+detail(t,field,True)+detail(ordinary,field,True)+detail(x,field,True)+thin(t,x,field))
            if label in ['all','ordinary','selected','December','hike','two or more dissents','December hike','unanimous December hike']:
                for category,mask in [('all',t.index.notna()),*conditions(t)]:
                    part=t.loc[mask]
                    for field in ['m30','m60','release_close','release_next']:
                        sr=summarize(part,x,field,windows[field]+' (%)',category,key)
                        sr['abs_median']=part[field].abs().dropna().median() if sr['n'] else np.nan
                        sr['base_abs_median']=x[field].abs().median()
                        split.append({'sample':label,**sr})
                chosen=nearest(t,targets.loc[sym]).copy()
                chosen['as_of']=targets.loc[sym,'as_of']
                chosen['rank']=np.arange(1,len(chosen)+1)
                chosen['sample']=label
                near.append(chosen.reset_index()[['date','meeting','sample','asset','rank','as_of','distance','blocks',*fields,
                                                'm30','m60','release_close','release_next','D0','next_day','source','chair_comparison']])
    save(pd.DataFrame(rows,columns=['asset','sample','metric','window']+[a+b for a in ['','ordinary_','base_'] for b in names]+['thin','dates','iid_chance']),'summary')
    save(pd.DataFrame(keep,columns=['asset','sample','metric']+[a+b for a in ['','ordinary_','base_'] for b in short]+['thin','dates','iid_chance']),'retention')
    save(pd.DataFrame(tone),'tone_summary')
    save(release_bases(pd.DataFrame(split),'all','ordinary'),'intraday_splits')
    save(pd.concat(near,ignore_index=True),'intraday_nearest')

if __name__=='__main__':run()
