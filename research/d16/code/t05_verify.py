"""Checks of the frozen ledger, dates, exact offsets and all reported sample sizes."""
from hashlib import sha256
import json
import re
import pandas as pd
import numpy as np
from t05_freeze import ROOT,OUT,FILE,CODES

def check():
    p,pre,levels=pd.read_pickle(FILE)
    l=pd.read_csv(OUT/'t05_layers.csv')
    path=pd.read_csv(OUT/'t05_paths.csv',parse_dates=['start','end','signal'])
    bins=pd.read_csv(OUT/'t05_state.csv')
    n=pd.read_csv(OUT/'t05_nearest.csv')
    g=pd.read_csv(OUT/'t05_gap.csv')
    v=pd.read_csv(OUT/'t05_linked.csv')
    assert (v.n==v.credit+v.shares+v.flat).all()
    assert (v.all_n==v.all_credit+v.all_shares+v.all_flat).all()
    assert (v.n<=v.all_n).all()
    four=g[g.route.isin(['credit_only','VIX_only','both','neither'])]
    counts=four.groupby(['era','layer','regime','h','measure']).agg({'n':'first','hits':'sum','all_n':'first','all_hits':'sum'})
    assert counts.n.eq(counts.hits).all() and counts.all_n.eq(counts.all_hits).all()
    assert np.allclose(p.loc['2026-12-29',['HY','VIX','VVIX','curve_bp']].astype(float),[3.51,15.55,81,22])
    assert p[p.VVIX.lt(78.61)].index[-1]==pd.Timestamp('2024-07-09')
    assert p.joint_start.sum()==12 and p.jointLow_start.sum()==2
    for name in ('joint','jointLow','wide','quiet','strict','lowVVIX'):
        days=p.index[p[name+'_start']]
        assert np.array_equal(days,path[path.layer==name].signal.unique())
    assert p.HY.isna().sum()==2 and p.VIX.isna().sum()==0
    assert (p.loc['2026-12-22':,list(CODES)].notna()).all(axis=None)
    assert (path.end>=path.start).all()
    assert not path.loc[path.end>p.index[-1],list(CODES)].notna().any(axis=None)
    assert (path[path.leg=='same'].start.dt.year==path[path.leg=='same'].end.dt.year).all()
    legs=path[path.leg!='same'].groupby(['signal','layer','h']).NYSE_sessions.sum()
    assert (np.maximum(1,legs.index.get_level_values('h').to_numpy())==legs.values).all()
    main=l[(l.regime=='all')&(l.era=='all')]
    for z in main.itertuples():
        sample=path[(path.layer==z.layer)&(path.h==z.h)&(path.leg=='same')][z.asset].dropna()
        assert len(sample)==z.n and z.all_n>=z.n
        assert ((sample<0) if z.asset=='HY' else (sample>0)).sum()==z.hits
        assert np.isclose(sample.median(),z.median,equal_nan=True)
    sums=bins.groupby(['layer','asset','h','split'])[['n','hits','all_n','all_hits']].sum().reset_index()
    both=sums.merge(main,on=['layer','asset','h'],suffixes=['_split',''])
    assert len(sums)==len(both)
    for col in ['n','hits','all_n','all_hits']:
        assert (both[col+'_split']==both[col]).all(),col
    assert (n.query('layer=="joint" and h==5').groupby('asset').size()==5).all()
    assert (n.date<n.target).all()
    assert (n.target_pre<n.target).all()
    for k in ['t05_sources.csv','t05_common.csv']:
        receipts=pd.read_csv(OUT/k)
        for row in receipts.itertuples():
            if k=='t05_sources.csv' and row.status!='ok':continue
            f=ROOT/row.key if k=='t05_sources.csv' else ROOT.parent/'common'/row.file
            assert sha256(f.read_bytes()).hexdigest()==row.sha256
    for name in ['t05_tables.md','t05.md']:
        md=(OUT/name).read_text()
        for url in re.findall(r'\]\(([^)]+)\)',md):
            if '://' not in url:
                assert (OUT/url.split('#')[0]).is_file(),url
    print('Validated',len(path),'path rows,',len(l),'comparisons and',len(bins),'state cells.')


if __name__=='__main__':
    check()
