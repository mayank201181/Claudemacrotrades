"""Reconcile each reported return to its exact, unbroken Treasury-session interval."""
from hashlib import sha256
import json
import re
import numpy as np
import pandas as pd
from t07_scan import CAL,PRESS,SIGNATURE,CACHE_FILE,I,ALL,OUT,ROOT,MAIN


def run():
    assert sha256(CAL.read_bytes()+PRESS.read_bytes()).hexdigest()==SIGNATURE
    marks=pd.read_pickle(CACHE_FILE)
    c=pd.read_csv(CAL,parse_dates=['start','S1','S5','S10','jobs_date'])
    paths=pd.read_csv(OUT/'t07_paths.csv',parse_dates=['start'])
    summary=pd.read_csv(OUT/'t07_comparison.csv')
    splits=pd.read_csv(OUT/'t07_state.csv')
    assert not paths.duplicated(['month','kind','asset']).any()
    assert len(c)==378 and c['month'].nunique()==349
    assert c[c.month.str.endswith('-01')].forecast_record.eq('unknown').all()
    assert c.loc[c.status=='complete','jobs_date'].isna().sum()==1
    assert np.array_equal(ALL.get_indexer(c.start)+5,ALL.get_indexer(c.S5))
    assert np.array_equal(ALL.get_indexer(c.start)+10,ALL.get_indexer(c.S10))
    assert c.iloc[-1].S5==pd.Timestamp('2027-01-08') and c.iloc[-1].jobs_5
    assert c.iloc[-1].S10==pd.Timestamp('2027-01-15') and pd.isna(c.iloc[-1].distance_10y_MA50_bp)
    assert c[c.status=='complete'].distance_10y_MA50_bp.notna().all()
    assert not paths.loc[paths.status.eq('pending'),['bp1','bp2','bp5','bp10']].notna().any(axis=None)
    assert marks.Y30direct.isna().sum()==994 and marks.Y30.notna().all()
    assert np.allclose(marks.Curve,marks.Y30-marks.Y5)
    jan=paths[(paths.kind=='Jan')&paths.status.eq('complete')]
    for a in ('Y10','Y30','Curve'):
        assert jan[jan.asset==a].bp10.notna().sum()==29
    for a in ('Swap10','Swap30'):
        assert jan[jan.asset==a].bp10.notna().sum()==26
    for a in ('LIB10','OIS10','LIB30','OIS30'):
        assert len(jan[(jan.asset==a)&jan.bp5.notna()])==(23 if a.startswith('LIB') else 8)
    for source,x in paths.groupby('series'):
        values=marks[source].values
        dates=I.get_indexer(x.start)
        for n in (1,2,5,10):
            exp=[]
            for i in dates:
                v=values[i:i+n+1]
                exp.append(100*(v[-1]-v[0]) if i>=0 and len(v)==n+1 and np.isfinite(v).all() else np.nan)
            assert np.allclose(exp,x[f'bp{n}'],equal_nan=True,atol=1e-5),source
    for r in summary.query('split=="none"').itertuples():
        data=paths[paths.asset==r.asset]
        for name,mask in [('jan',data.kind=='Jan'),('other',data.kind=='Others'),
                          ('labor',data.kind=='Labor'),('all',data.kind!='Labor')]:
            x=data.loc[mask,f'bp{r.h}'].dropna()
            assert len(x)==getattr(r,name+'_n')
            assert x.gt(0).sum()==getattr(r,name+'_up')
            assert x.eq(0).sum()==getattr(r,name+'_flat')
            assert np.isclose(x.median(),getattr(r,name+'_median_bp'),equal_nan=True)
    for z in (splits,summary[summary.split.isin(['jobs_5','jobs_10','jobs_week','jobs5_and_10y','distance_10y_MA50_bp'])]):
        cols=['jan_n','jan_up','other_n','other_up','all_n','all_up','labor_n','labor_up']
        y=z.groupby(['asset','split','h'],as_index=False)[cols].sum()
        compared=y.merge(summary[summary.split=='none'],on=['asset','h'],suffixes=('_bucket',''))
        for k in cols:
            assert compared[k].eq(compared[k+'_bucket']).all(),k
    audit=pd.read_csv(OUT/'t07_audit.csv')
    assert audit.groupby('market').date.nunique().eq(8).all()
    peer=pd.read_csv(OUT/'t07_nearest.csv')
    assert (peer[peer.match_market=='Y10'].groupby('asset').size()==5).all()
    assert not peer.duplicated(['match_market','asset','rank']).any()
    for file in ('t07_sources.csv','t07_early.csv'):
        for src in pd.read_csv(OUT/file).itertuples():
            if src.status=='ok':
                assert sha256((ROOT/src.file).read_bytes()).hexdigest()==src.sha256
    for file in ('t07.md','t07_tables.md'):
        for link in re.findall(r'\]\(([^)]+)\)',(OUT/file).read_text()):
            local=link.split('#')[0]
            if local and '://' not in local:
                assert (OUT/local).is_file(),local
    print('Verified',len(c),'anchors,',len(paths),'market paths,',len(summary),'comparison rows,',len(splits),'state rows.')


if __name__=='__main__':
    run()
