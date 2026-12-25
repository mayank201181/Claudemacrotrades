"""Independent invariants on every saved forecast, episode and placebo."""
from model import *
from freeze import digest
from score import blocks,losses
def audit():
    d=read('daily.csv')
    f=pd.read_csv(ROOT/'predictions.csv.gz',parse_dates=['date'])
    s=pd.read_csv(ROOT/'model_oos.csv',dtype={'fold':str})
    o=read('episodes.csv')
    a=pd.read_csv(ROOT/'folds.csv',parse_dates=['last_train_target','last_train_release'])
    raw=read('operations.csv')
    assert o.index.equals(d.index[d.episode.eq(1)])
    assert not d.buy[d.certified==0].any()
    assert a.last_train_target.dropna().dt.year.lt(a.loc[a.last_train_target.notna(),'year']).all()
    pub=a.query('sample=="published"').dropna(subset=['last_train_release'])
    assert (pub.last_train_release.dt.year<pub.year).all()
    for e,r in o.iterrows():
        i=d.index.get_loc(e)
        assert np.isclose(r.prior_close,d.close.iloc[i-1]) and not d.buy.iloc[i-20:i].any()
        assert d.buy.iloc[i]==1
        for h in (1,5,10,20):
            assert np.isclose(r[f'close{h}'],d.close.iloc[i+h-1])
            if h==20:continue
            v=d.low.iloc[i:i+h]
            if v.notna().all():assert np.isclose(r[f'low{h}'],v.min())
            else:assert pd.isna(r[f'low{h}']) and np.isfinite(r[f'supplemental_low{h}'])
    assert np.array_equal(np.sort(raw.query('side=="buy"').index.unique()),np.sort(d.index[d.buy==1]))
    assert not f.duplicated(['date','horizon','universe','sample']).any()
    for (u,h,sample),rows in f.groupby(['universe','horizon','sample']):
        locs=d.index.get_indexer(rows.date)
        assert locs.min()>=0
        seq=locs[:,None]+np.arange(1,h+1)
        assert d.certified.to_numpy()[seq].all()
        assert (rows.y.to_numpy()==d.buy.to_numpy()[seq].max(axis=1)).all()
        if u=='A':assert d[('public_' if sample=='published' else '')+'regime'].iloc[locs].all()
        scores=s.loc[(s.universe==u)&(s.horizon==h)&(s['sample']==sample)&(s.fold=='pooled')]
        for score in scores.itertuples():
            p=rows[score.model].values
            assert ((p>=0)&(p<=1)).all()
            y=rows.y.values
            assert np.isclose(((y-p)**2).mean(),score.brier,atol=1e-10)
            assert np.isclose(-np.log(np.where(y==1,p,1-p).clip(1e-15,1)).mean(),score.logloss,atol=1e-10)
            assert score.n_hit_episodes==rows.loc[rows.y==1,'episode_block'].nunique()
    z=pd.read_csv(ROOT/'buckets.csv')
    for (u,h,sample,start),g in z.groupby(['universe','horizon','sample','from_year']):
        y,_,_=labels(d,h)
        mask=(d.index.year>=start)&y.notna()
        if u=='A':mask&=d[('public_' if sample=='published' else '')+'regime'].eq(1)
        assert g.n_origins.sum()==mask.sum() and g.hits.sum()==y[mask].sum()
    placebo=pd.read_csv(ROOT/'placebo.csv')
    for _,r in placebo.groupby(['era','metric']):
        assert sorted(r.draw)==list(range(1001))
        main=r[r.draw==0].iloc[0]
        assert np.isclose(main.upper_tail_p_plus_one,(1+main.ties+main.higher)/(1+main.valid_draws))
    t=json.loads((ROOT/'today.json').read_text())
    assert t['bar_date']==str(LAST) and t['close']==d.close.iloc[-1]
    assert np.isclose(t['close'],pd.read_csv(ROOT/'redteam_close_check.csv').bid.iloc[0])
    curve=pd.read_csv(ROOT/'redteam_curve.csv')
    for r in [t['now']]+t['scenarios']:
        for h in H:
            test=curve.loc[(curve.horizon==h)&np.isclose(curve.close,r['close']),'p']
            assert len(test)==1 and abs(float(test.iloc[0])-r['p'+str(h)])<1e-6
    assert not pd.read_csv(ROOT/'reconciliation.csv').mismatches.any()
    assert check()['literature_sha256']==digest(ROOT/'prior_research.csv')
    print('Checked',len(f),'forecast records,',len(s),'score rows,',len(o),'episodes,',len(placebo)-4,'placebo statistics and all headline scenarios')
if __name__=='__main__':
    audit()
