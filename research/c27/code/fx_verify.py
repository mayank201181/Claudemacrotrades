"""Independent checks from the stored USD legs and factor panels, without estimator imports."""
from itertools import combinations
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import false_discovery_control

ROOT = Path(__file__).resolve().parents[1]


def tab(name):
    return pd.read_csv(ROOT/'tables'/('fx_'+name+'.csv'))


def eq(a,b,precision=2e-7):
    np.testing.assert_allclose(a,b,atol=precision,rtol=0,equal_nan=True)


def input_panel():
    panels={}
    d = pd.concat([pd.read_csv(ROOT/'inputs'/('fx_'+name+'.csv.gz'),parse_dates=['date'])
                   for name in ['daily','europe']])
    for k,f in d.groupby('clock'):
        f=f.sort_values('date').dropna(subset=['EURAUD']).set_index('date')
        assert f.index.is_unique and f.index.max()<=pd.Timestamp('2026-12-24')
        eq(f.EURAUD,f.EUR/f.AUD)
        panels[k]=f
    return panels


def schedule(panels):
    t=tab('turns')
    main=t[t['sample'].isin(['fresh','spent'])]
    assert len(main)==41*7 and not main.duplicated(['pair','year']).any()
    assert len(t)==len(t.drop_duplicates(['pair','clock','year']))
    for r in t.itertuples():
        f=panels[r.clock]
        y=r.year
        i=f.index[f.index>pd.Timestamp(y,12,25)][0]
        j=f.index[f.index<=pd.Timestamp(y,12,31)][-1]
        k=f.index[f.index<=pd.Timestamp(y+1,1,8)][-1]
        assert [str(d.date()) for d in (i,j,k)]==[r.entry,r.split,r.exit]
        assert len(f.loc[i:k])==r.sessions+1
        v,w = r.pair[:3],r.pair[3:]
        x=f.loc[[i,j,k],v].values/f.loc[[i,j,k],w].values
        eq(x,[r.start,r.boundary,r.end])
        eq(100*(x[2]/x[0]-1),r.ret_pct)
        eq(r.ret_pct,r.dec_pct+r.jan_pct+r.dec_pct*r.jan_pct/100)
    l=tab('legs')
    assert len(l)==len(main)*3
    eq(l.base_log_bp+l.quote_log_bp,l.pair_log_bp,2e-6)
    eq(1e4*np.log1p(l.pair_pct/100),l.pair_log_bp,2e-6)
    eq(l.pair_pct,100*((1+l.base_vs_usd_pct/100)/(1+l.quote_vs_usd_pct/100)-1))
    a=tab('c18_replay')
    assert len(a)==21 and a.error_bp.abs().max()<1e-5
    eq(a.c18_composed_pct,a.c18_dec+a.c18_jan+a.c18_dec*a.c18_jan/100)
    eq(a.computed_pct,main.query("pair=='EURAUD' and sample=='spent'").sort_values('year').ret_pct)
    print('Turn, C18 and leg checks passed for',len(t),'clock/pair/year rows')


def other_ends(panels):
    m=tab('months')
    assert len(m[m.pair=='EURAUD'])==41*12 and not m.duplicated(['year','month','pair']).any()
    for c,rows in m.groupby('clock'):
        f=panels[c]
        j=f.index.get_indexer(pd.to_datetime(rows.boundary))
        assert np.array_equal(f.index[j-3],pd.to_datetime(rows.entry))
        assert np.array_equal(f.index[j+5],pd.to_datetime(rows.exit))
        assert (f.index[j+1].month!=f.index[j].month).all()
        lab=np.select([rows.month.eq(12),rows.month%3==0],['Y','Q_ex_Y'],default='M_ex_Q')
        assert np.array_equal(lab,rows.family)
        eq(rows.ret_pct,rows.before_pct+rows.after_pct+rows.before_pct*rows.after_pct/100)
    g=tab('dates')
    assert len(g)==41*24 and not g.duplicated(['year','offset','jan_day']).any()
    for c,rows in g.groupby('clock'):
        f=panels[c]
        k=f.index.searchsorted(pd.to_datetime((rows.year+1).astype(str)+'-01-'+rows.jan_day.astype(str)),side='right')-1
        i=f.index.searchsorted(pd.to_datetime(rows.year.astype(str)+'-12-25'),side='right')+rows.offset.values
        eq(100*(f.EURAUD.values[k]/f.EURAUD.values[i]-1),rows.ret_pct.values)
    print('Checked',len(m),'month ends and',len(g),'date perturbations')


def audit_paths(panels):
    paths=tab('paths')
    assert len(paths)==41
    for r in paths.itertuples():
        f=panels[r.clock]
        for typ in ['close','range']:
            if typ=='range' and r.clock!='NY17':
                assert pd.isna(r.range_first)
                continue
            p=f.direct_close if typ=='range' else f.EURAUD
            seg=f.loc[r.entry:r.exit].iloc[1:]
            h=seg.direct_high if typ=='range' else seg.EURAUD
            l=seg.direct_low if typ=='range' else seg.EURAUD
            em=np.log(p.loc[:r.entry].tail(21)).diff().dropna().std()*np.sqrt(len(seg))
            eq(100*em,r.direct_em_pct if typ=='range' else r.em_pct)
            eq(max(0,100*(h.max()/p.loc[r.entry]-1)),getattr(r,typ+'_mae_pct'))
            side='neither'
            for hi,lo in zip(h,l):
                upper=hi>=p.loc[r.entry]*(1+em)
                lower=lo<=p.loc[r.entry]*(1-em)
                if upper or lower:
                    side='tie' if upper and lower else ('up' if upper else 'down')
                    break
            assert side==getattr(r,typ+'_first')
    eq(paths.carry_bp,100*paths.days*paths.au_minus_base_pp/365)
    for fee in [0,2,5,10,20]:
        eq(paths[f'short_net_{fee}bp'],paths.carry_bp-100*paths.ret_pct-fee,precision=1e-6)
    print('Close, direct range, first passage and five costs verified')


def audit_factors():
    for name in ['factors','early_factors']:
        a=tab(name)
        assert a.n_fit.between(180,252).all()
        eq(a.raw_log_pct,a.residual_log_pct+a.explained_log_pct)
        eq(a.dec_resid_log_pct+a.jan_resid_log_pct,a.residual_log_pct)
        contrib=a[[s for s in a.columns if s.endswith('_contrib_log_pct')]]
        eq(contrib.sum(axis=1),a.explained_log_pct)
        for key in contrib:
            label=key.removesuffix('_contrib_log_pct')
            eq(a[label+'_beta']*a[label+'_log_pct'],a[key])
            for fld,when in [('start','entry'),('end','exit')]:
                lag=(pd.to_datetime(a[when])-pd.to_datetime(a[label+'_'+fld])).dt.days
                m=lag.notna()
                early=a['sample'].eq('fresh') if 'sample' in a else pd.Series(True,index=a.index)
                assert lag[m&early].between(1,6).all()
                assert lag[m&~early].between(0,5).all()
    print('Control contributions, split residuals and dated inputs verified')


def search():
    s=tab('search')
    h=tab('best_histogram')
    for r in tab('placebo').itertuples():
        a=s[s['sample']==r.sample]
        hist=h[h['sample']==r.sample]
        assert sorted(''.join(sorted([p[:3],p[3:]])) for p in a.pair)==[
            ''.join(x) for x in combinations(sorted('EUR USD GBP AUD CAD CHF SEK NOK JPY NZD'.split()),2)]
        eq(a.bh45_q,false_discovery_control(a.two_sided_p))
        eq((hist.loc[hist.best_count>=r.down,'draws'].sum()+1)/(1+r.draws),r.p_best_count)
        assert len(a)==45 and hist.draws.sum()==r.draws==50000 and a.bh45_q.min()>.1
        eu=a.loc[a.pair=='EURAUD'].iloc[0]
        eq([r.p_single,r.p_max,r.q_45],[eu.two_sided_p,eu.best45_p,eu.bh45_q])
    for name in ['early_peers','peers']:
        a=tab(name)
        eq(a.bh6_q,false_discovery_control(a.one_sided_p))
    a=tab('residual_search')
    eq(a.q_45,false_discovery_control(a.p_two_sided))
    assert len(a)==45 and (a.q_45>.10).all()
    # Recompute the fresh tail using polynomial multiplication instead of convolution.
    fresh=tab('shuffle_anchors').query("year<=2004").down_probability.to_numpy()
    poly=np.poly1d([1.])
    for p in fresh:
        poly*=np.poly1d([p,1-p])
    grade=tab('grade').iloc[0]
    eq(poly.c[:21-grade.down].sum(),grade.exact_one_sided_p)
    assert grade.grade=='C' and not grade.fresh_pass and not grade.search_pass
    print('Verified all pair families, BH, best hit tails, fresh tail and grade')


if __name__=='__main__':
    frames=input_panel()
    schedule(frames)
    other_ends(frames)
    audit_paths(frames)
    audit_factors()
    search()
