"""Reconcile T02 counts, event clocks and first-to-own-following-date uncertainty.

For the optional receipt check, point --sources to a directory of archived bytes
named exactly as in 02_sources.csv. For repo blob links use git show at that pin.
"""
import argparse
import hashlib
import math
from pathlib import Path

import numpy as np
import pandas as pd

from t02 import ASSETS, FIRST, LAST, OUT, price, read, save


def check_prices(panel):
    for asset,sym in ASSETS.items():
        x=price(sym)
        rows=panel[panel.asset.eq(asset)]
        a=x.index.get_indexer(rows.from_close)
        b=x.index.get_indexer(rows.to_close)
        assert a.min()>=0 and (b-a==rows.sessions).all()
        bad=np.r_[0,np.cumsum(x.isna().to_numpy())]
        ok=bad[a]==bad[b+1]
        y=np.where(ok,100*(x.to_numpy()[b]/x.to_numpy()[a]-1),np.nan)
        assert np.allclose(y,rows.pct,rtol=1e-6,equal_nan=True)
        assert (rows.dec_close.notna()==(rows.from_close.dt.year!=rows.to_close.dt.year)).all()
        for row in rows[rows.dec_close.notna()].itertuples():
            assert row.dec_close==x.loc[str(row.from_close.year)].index[-1]
            if pd.notna(row.pct):
                assert np.isclose(100*((1+row.to_dec_pct/100)*(1+row.from_dec_pct/100)-1),
                                  row.pct,atol=1e-5)


def timing(panel):
    china=pd.read_csv(OUT/'02_action_keys.csv',parse_dates=['date'])
    out=[]
    for asset,sym in ASSETS.items():
        x=price(sym).loc[:LAST]
        ordinary=x.pct_change(fill_method=None).loc[FIRST:].dropna()*100
        for mode in ('same-day earliest','main','following-day latest'):
            if mode=='main':
                rows=panel[(panel.asset==asset)&(panel.phase=='answer')&(panel.sessions==1)]
                dates=pd.DatetimeIndex(rows.to_close)
            else:
                dates=x.index[x.index.searchsorted(china.date,side='left' if mode=='same-day earliest' else 'right')]
            d=ordinary.reindex(dates.unique()).dropna()
            n,k=len(d),int((d<0).sum())
            f=(ordinary<0).mean()
            tail=range(k,n+1) if k>=n*f else range(k+1)
            out.append(dict(asset=asset,rule=mode,window='previous own close to first responsive close',
                      n=n,down=k,pct_down=100*k/n,base_n=len(ordinary),base_down=(ordinary<0).sum(),
                      base_pct_down=f*100,median_pct=d.median(),base_median=ordinary.median(),
                      iid_chance=sum(math.comb(n,j)*f**j*(1-f)**(n-j) for j in tail),
                      dates=' '.join(str(t.date()) for t in dates.unique())))
    save(pd.DataFrame(out),'clock_bounds')


def pair_summary():
    pairs=pd.read_csv(OUT/'02_paired_size.csv')
    out=[]
    for (asset,group),d in pairs.groupby(['asset','group']):
        x=d.dropna(subset=['difference_pp'])
        n,k=len(x),int((x.difference_pp<0).sum())
        p=x.base_start_smaller_pct.mean()/100
        tail=range(k,n+1) if k>=n*p else range(k+1)
        out.append(dict(asset=asset,group=group,
            window='absolute start D0 minus absolute first notice D0 in pp',
            n=n,smaller=k,base_smaller_pct=100*p,
            median_difference_pp=x.difference_pp.median(),
            base_median_difference_pp=x.base_abs_difference_pp.median(),
            control_n_low=x.base_n.min(),control_n_high=x.base_n.max(),
            thin='THIN' if n<=10 else '',start_closes=' '.join(x.first_close) if n<=10 else '',
            iid_chance=sum(math.comb(n,j)*p**j*(1-p)**(n-j) for j in tail)))
    save(pd.DataFrame(out),'paired_summary')


def run():
    pars=argparse.ArgumentParser()
    pars.add_argument('--sources',type=Path)
    args=pars.parse_args()
    if args.sources:
        for r in pd.read_csv(OUT/'02_sources.csv').itertuples():
            assert hashlib.file_digest((args.sources/r.key).open('rb'),'sha256').hexdigest()==r.sha256
    policy=read('rules',['announce','start'])
    chinese=read('answers',['date'])
    filings=read('register_check',['filed','first_date_in_dates'])
    tech=read('tariff_check',['announce','start'])
    audit=pd.DataFrame({'core_notice':policy.announce.dt.year.value_counts(),
        'core_start':policy.start.dt.year.value_counts(),
        'China_issuer_start':policy[policy.issuer.eq('CN')].start.dt.year.value_counts(),
        'China_action':chinese.date.dt.year.value_counts(),
        'GTA_technical':tech[tech.technical].start.dt.year.value_counts(),
        'FR_filed':filings.filed.dt.year.value_counts()}).sort_index().fillna(0).astype(int)
    assert set(audit.index)==set(range(2017,2027))
    save(audit.rename_axis('year').reset_index(),'coverage')
    d=pd.read_csv(OUT/'02_windows.csv',parse_dates=['from_close','to_close','dec_close'])
    assert not d.duplicated(['asset','id','phase','sessions']).any()
    check_prices(d)
    timing(d)
    pair_summary()
    print('Verified',len(d),'dated windows and',d.dec_close.notna().sum(),'year turns including unavailable returns.')


if __name__=='__main__':
    run()
