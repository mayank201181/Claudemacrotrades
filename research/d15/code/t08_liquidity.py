"""Compare government bond timing to the earliest identified gross cash report."""
import pandas as pd
import numpy as np
from common import D
from t08_inputs import save,events,assemble


def timing(x):
    liquidity=pd.read_csv(D/'market_liquidity.csv',parse_dates=['date','asia_day','reported'])
    ev=events().merge(liquidity,how='left',on=['id','date','asia_day'],validate='one_to_one')
    assert len(ev)==130
    marks=[]
    comps=[]
    for k in ['CGB10','CGB30']:
        y=x[k]
        idx=y.index
        n=len(y)
        def match(i,offset):
            if i<1 or i+offset+2>=n:
                return None
            start=i-1
            cut=i+offset
            m=cut+2
            z=y.iloc[start:m+1]
            if z.isna().any():
                return None
            prior=y.iat[start]
            lower=np.flatnonzero(z.to_numpy()[1:]<prior)
            when=idx[i+lower[0]] if len(lower) else pd.NaT
            onset='none by +2'
            if len(lower):
                onset='before' if lower[0]<offset else ('same day' if lower[0]==offset else 'after')
            turn=idx[start].year!=idx[m].year
            def delta(a,b):
                if idx[a].year!=idx[b].year:
                    return np.nan
                return 100*(y.iat[b]-y.iat[a])
            split=idx.searchsorted(pd.Timestamp(idx[start].year+1,1,1))-1
            return dict(day=idx[i],pre=idx[start],cash_close=idx[cut],after2=idx[m],first_lower=when,
                        timing=onset,net_pre_bp=delta(start,cut-1),cash_day_bp=delta(cut-1,cut),
                        through2_bp=delta(cut,m),cross=turn,dec_close=idx[split] if turn else None,
                        to_dec_bp=delta(start,split) if turn else None,from_dec_bp=delta(split,m) if turn else None)

        ordered=ev.sort_values(['first','date'],ascending=[False,True])
        for r in ordered.itertuples():
            i=idx.searchsorted(r.asia_day)
            rec=dict(id=r.id,asset=k,first=r.first,asia_day=r.asia_day,reported=r.reported,
                     lag_calendar=r.lag_calendar,gross_bn=r.gross_bn,net_bn=r.net_bn)
            if pd.isna(r.reported):
                marks.append(dict(**rec,timing='no report identified'))
                continue
            j=idx.searchsorted(r.reported)
            outcome=match(i,j-i)
            if outcome is None:
                msg='right censored' if j+2>=n else 'missing yield'
                marks.append(dict(**rec,timing=msg))
                continue
            marks.append(dict(**rec,**outcome,offset=j-i))
        panel=pd.DataFrame([r for r in marks if r['asset']==k])
        for label,sel in [('first',panel['first']),('all',panel['first'].notna())]:
            main=panel[sel & panel.offset.notna() & panel['cross'].eq(False)].drop_duplicates('day')
            # Each observed delay receives equal weight per case, with an ordinary-date
            # counterfactual of the same session lag. Exclude calendar turns in both.
            compare={}
            for off,w in main.offset.astype(int).value_counts().items():
                valid=y.notna().rolling(off+4).sum().shift(-off-2).eq(off+4)
                valid &= idx.to_series().shift().dt.year.eq(idx.to_series().shift(-off-2).dt.year)
                pre=y.shift()
                before=y.rolling(off).min().shift(1-off).lt(pre) if off else pd.Series(False,index=idx)
                same=y.shift(-off).lt(pre) & ~before
                after=y.rolling(2).min().shift(-off-2).lt(pre)&~same&~before
                groups={'before':before,'same day':same,'after':after,'none by +2':~(before|same|after)}
                for a,flag in groups.items():
                    compare[a]=compare.get(a,0)+w*flag[valid].mean()/len(main)
            for a,p in compare.items():
                comps.append(dict(asset=k,pool=label,timing=a,observed=int(main.timing.eq(a).sum()),
                                  n=len(main),ordinary_pct=100*p,ordinary_weight='same lag mix'))
    save(pd.DataFrame(marks).sort_values(['asset','id']),'timing')
    save(pd.DataFrame(comps),'timing_summary')


if __name__=='__main__':
    timing(assemble())
