"""Date concentration and same-market controls. The original issuer ledger stays fixed."""
import numpy as np
import pandas as pd

from common import D
from t12_get import DOMESTIC
from t12_market import ledger
from t12_scan import HORIZONS, market_panel


def index(sym):
    return DOMESTIC.get(sym.split('.')[-1],DOMESTIC['US'])


def by_date():
    ledger()
    x=pd.read_csv(D/'t12_reactions.csv',parse_dates=['date'])
    g=x[x.role.eq('issuer') & ~x.pending]
    rows=[]
    for batch,events in g.groupby('batch',sort=False):
        assert events.date.nunique()==1
        d=events.date.iloc[0]
        for metric in ['raw','less domestic index']:
            for k in HORIZONS:
                components={}
                for s in events.symbol:
                    a=market_panel(s)[k]
                    if metric!='raw':
                        a=a-market_panel(index(s))[k]
                    components[s]=a
                # Complete observed dates for the identical, equally weighted portfolio.
                base=pd.concat(components,axis=1).dropna().mean(axis=1)
                result=base.get(d,np.nan)
                rows.append(dict(batch=batch,date=d,names=' '.join(events.symbol),metric=metric,horizon=k,
                                 issuer_count=len(events),observed_pct=result,base_n=len(base),
                                 base_up=int(base.gt(0).sum()),base_med_pct=base.median(),
                                 indexes=' '.join(index(s) for s in events.symbol)))
    frame=pd.DataFrame(rows)
    frame.to_csv(D/'t12_dates.csv',index=False,float_format='%.7f')
    summary=[]
    for (metric,horizon),a in frame.groupby(['metric','horizon']):
        a=a.dropna(subset=['observed_pct'])
        probs=np.array([1.])
        for p in a.base_up/a.base_n:
            probs=np.convolve(probs,[1-p,p])
        n=len(a)
        up=int(a.observed_pct.gt(0).sum())
        summary.append(dict(metric=metric,horizon=horizon,up=up,n=n,matched_date_chance=(a.base_up/a.base_n).mean(),
                            base_n=a.base_n.sum(),base_up=a.base_up.sum(),independent_prob_ge=probs[up:].sum()))
    summary=pd.DataFrame(summary)
    summary.to_csv(D/'t12_date_counts.csv',index=False,float_format='%.7f')
    print(summary.to_string(index=False))
    print(frame[frame.horizon.eq('D0')][['batch','metric','observed_pct','base_med_pct','base_n']].to_string(index=False))


def peer_dates():
    x=pd.read_csv(D/'t12_reactions.csv',parse_dates=['date'])
    x=x[x.role.eq('rival') & ~x.pending].drop_duplicates(['batch','date','symbol'])
    out=[]
    for (batch,venue,day),q in x.groupby(['batch','country','date'],sort=False):
        for k in HORIZONS:
            ok=q.dropna(subset=[k])
            if ok.empty:
                continue
            series={s:market_panel(s)[k] for s in ok.symbol}
            # Each venue-date has a single vote. Missing 3454.TW is retained in the admission table.
            basket=pd.concat(series,axis=1).dropna().mean(axis=1)
            assert abs(basket.loc[day]-ok[k].mean())<1e-5
            out.append(dict(batch=batch,country=venue,date=day,horizon=k,names=' '.join(series),
                            observed_pct=basket.loc[day],lines=len(ok),missing=len(q)-len(ok),
                            base_n=len(basket),base_up=basket.gt(0).sum(),base_med_pct=basket.median()))
    frame=pd.DataFrame(out)
    frame.to_csv(D/'t12_peer_dates.csv',index=False,float_format='%.7f')
    rows=[]
    for (venue,horizon),q in frame.groupby(['country','horizon']):
        probs=np.ones(1)
        for p in q.base_up/q.base_n:
            probs=np.convolve(probs,[1-p,p])
        up=int(q.observed_pct.gt(0).sum())
        rows.append(dict(country=venue,horizon=horizon,n=len(q),up=up,base_n=q.base_n.sum(),base_up=q.base_up.sum(),
                         chance_up_le=probs[:up+1].sum(),chance_up_ge=probs[up:].sum(),
                         dates=' '.join(q.date.dt.strftime('%Y-%m-%d'))))
    summary=pd.DataFrame(rows)
    print(summary.to_string(index=False))
    summary.to_csv(D/'t12_peer_counts.csv',index=False,float_format='%.7f')


if __name__=='__main__':
    by_date()
    peer_dates()
