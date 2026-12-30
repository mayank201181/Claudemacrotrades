"""C12 state by market at the last close before the Spanish release."""
import holidays
import numpy as np
import pandas as pd
from common import AUDIT,END,FIELDS,state,nearest,y2
from t01_scan import read
from t10_marks import FXNAME,FUT,OTHER,ASSETS,FX,XE,D,W,raw
from t01_scan import yearlegs


def curve(n):
    a=pd.read_csv(W/f'de{n}_official.csv',index_col=0,parse_dates=True,comment='#').value
    b=pd.read_csv(W/'de_yield.csv',index_col=0,parse_dates=True)[f'yield_{n}_year']
    x=a.loc['2009-01-01':END]
    assert x.index.is_unique and x.index.is_monotonic_increasing
    assert (x-b.reindex(x.index)).abs().lt(.0001).all()
    closed=XE[(XE>='2009-01-01')&~XE.isin(x.index)]
    assert all(d.date() in holidays.DE(years=d.year) for d in closed)
    return x


def native(k):
    """Forward-link with previous close of new contract. Leave every missing date blank."""
    r=raw(k).between_time('23:00','23:00').copy()
    r.index=r.index.normalize()
    r=r.reindex(XE[XE>='2008-01-01'])
    roll=r.PRICE_CONTRACT.ne(r.PRICE_CONTRACT.shift()) & r.PRICE.notna() & r.PRICE.shift().notna()
    valid=r.FORWARD_CONTRACT.shift().eq(r.PRICE_CONTRACT)
    # Express new prices in old units. Link only where both marks were observed.
    adj=(r.PRICE.shift()/r.FORWARD.shift()).where(roll&valid,1).cumprod()
    return (r.PRICE*adj).mask(roll&~valid)


def pre_states(k,s,dates,code=None,proxy=False):
    z=state(-s if proxy else s,code,early=k!=FXNAME,yield_asset=proxy)
    prior=s.index.searchsorted(dates)-1
    early=z.iloc[prior].copy()
    early['pre_date']=early.index
    early.index=dates
    assert (early.pre_date<early.index).all()
    return early,z.loc[END]


def main():
    x=pd.read_csv(D/'t10_paths.csv',parse_dates=['date'])
    audit=pd.DataFrame(index=AUDIT)
    audit['fx_day']=audit.index.isin(FX)
    audit['eurex_day']=audit.index.isin(XE)
    audit['US2Y']=y2()
    target=[]
    histories=[]
    by_state=[]
    near=[]
    turns=[]
    for k in ASSETS:
        z=x[x.asset.eq(k)].set_index('date')
        if k==FXNAME:
            s=read(k).state_c
            audit[k]=s
            sets=[('direct',s,'099741',False)]
        else:
            n=2 if k=='FGBS' else 10
            y=curve(n)
            audit['DE'+str(n)+'Y']=y
            sets=[('inverse curve',y,None,True)]
            if k in FUT:
                s=native(k)
                audit[k+'_direct']=s
                sets.append(('direct',s,None,False))
        for mode,s,code,is_proxy in sets:
            before,t=pre_states(k,s,z.index,code,is_proxy)
            row=t.to_dict()|dict(asset=k,mode=mode,last=s.last_valid_index(),asof=END)
            target.append(row)
            a=z.join(before)
            a['mode']=mode
            histories.append(a)
            if not is_proxy:
                turns.append(yearlegs(k,s,z))
            else:
                legs=yearlegs(k+' inverse curve',s,z)
                for l,r,col in [('start','dec31_or_final_close','first_bp'),('dec31_or_final_close','pre_end','second_bp')]:
                    legs[col]=100*(legs[l].map(s)-legs[r].map(s))
                turns.append(legs)
            if t[FIELDS[:5]].notna().sum()>=3:
                for label,mask in [('solo',a.solo),('first',a['first']),('strict',a.strict),('all',a.gap.notna())]:
                    h=a[mask&a.m60.notna()].copy()
                    best=nearest(h,t)
                    assert len(best)==5
                    best['pool']=label
                    near.append(best)
    p=pd.concat(histories)
    fields=['period','asset','mode','pre_date',*FIELDS,'gap','z','solo','first','strict','holiday',
            'm30','m60','C0','daily','through_de60']
    p[fields].to_csv(D/'t10_states.csv',float_format='%.7f')
    pd.DataFrame(target).to_csv(D/'t10_targets.csv',index=False,float_format='%.7f')
    pd.concat(near)[['pool','distance','blocks',*fields]].to_csv(D/'t10_nearest.csv',float_format='%.7f')
    audit.to_csv(D/'t10_audit.csv',index_label='date',float_format='%.7f')
    if any(len(t) for t in turns):
        pd.concat(turns).to_csv(D/'t10_preturn.csv',index=False,float_format='%.7f')
    print(audit.T.to_string())
    print(pd.DataFrame(target).to_string(index=False))

if __name__=='__main__':main()
