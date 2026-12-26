"""Independent audit of clocks, raw output, scoring, scenarios and published files."""
from __future__ import annotations
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile
import re
import numpy as np
import pandas as pd
from design import ASOF,ROOT,RULES,LIVE,engine,cutoff26
from sources import D,T,CACHE
from run_lean import calculate,apply,read_updates,kind
from scenarios import SCENARIOS
import alfred


def file(name):
    return pd.read_csv(T/(name+'.csv'))


def windows():
    df=file('market_windows')
    assert not df.duplicated(['asset','time_utc']).any()
    for h in ('m30','m60'):
        has=df[h].notna()
        assert has.equals(df[h+'_feed'].notna())
        a=df[h+'_from']
        b=df[h+'_to']
        expected=np.where(df.asset.eq('US10Y'),100*(b-a),10000*(b/a-1))
        np.testing.assert_allclose(df[h],expected,rtol=0,atol=2e-6,equal_nan=True)
    c=file('market_clocks')
    for key,g in c.groupby(['asset','reference','zone']):
        ok=g.shift_min==0
        ref=g[ok].iloc[0]
        assert ref['corr']>g.loc[~ok,'corr'].abs().max() or ref.same_change>.95,key
    p=file('pricing_reference')
    assert not p[(p.model=='calendar')&p.window.isin(['drift','long_drift'])].shape[0]
    prices=file('market_reference_events')
    assert prices[prices.drift.notna()].session_gap.between(0,2).all()
    assert not prices[(prices.session_gap<=2)&prices.long_drift.notna()].shape[0]
    assert df[df.basis=='prior_session_close'].m30.isna().all()
    bad=file('market_sources').query("status!='ok' and status!='empty'")
    assert bad.empty
    r=file('revision_packet')
    assert (r.ff_revision-r.prior_revision_alfred).abs().dropna().max()==0
    assert r.two_month_revision.notna().sum()==202
    o=file('offset_dates')
    assert len(o)==8 and (o.TU_m60*o.U3<0).all()
    assert (o.with_both*o.NFP<=0).all() and (o.with_both*o.alt_net<0).sum()==1
    assert (o.AHE*o.U3<0).sum()==5 and o.AHE.eq(0).sum()==2
    v=file('prior_vintages').query("vintage=='first' and time_utc>='2010'")
    assert v.nfp_change.eq(v.archive_nfp).all()
    for name in ['rate_residual','ahe_residual']:
        assert v[name].abs().dropna().max()<=.0501
    fed=file('federal_dates')
    assert fed.dropna(subset=['surprise','ucfe_initial']).shape[0]==41
    assert fed.loc[fed.ucfe_initial.idxmax(),'period']=='2025-10'
    assert not file('input_clocks').series.str.contains('ucfe|_revised|_audit').any()
    print('Market endpoints, overlap clocks, BLS vintages and revision packets verified')


def scores():
    w=file('walk')
    done=w[w.surprise.notna()]
    assert w.year.min()==2010 and done.year.max()==2026
    assert not w.duplicated(['point','run','release','model','period']).any()
    assert not w[(w.run=='ex2020_21')&w.year.isin([2020,2021])].shape[0]
    called=w.lean!=0
    assert w.loc[called,'ready'].all()
    assert (w.loc[called,'raw'].abs()>.5*w.loc[called,'rule_sd']).all()
    assert w.loc[~called,'p'].isna().all() and w.loc[~called,'correction'].eq(0).all()
    assert (w.loc[called,'raw']*w.loc[called,'lean']>0).all()
    assert not w.loc[called,'p'].isna().any()
    x=file('input_clocks')
    t=pd.to_datetime(x.time_utc,utc=True)
    assert (t<pd.to_datetime(x.time_utc_target,utc=True)).all()
    assert (t<=pd.Timestamp(ASOF)).all()
    cut={k:cutoff26(*k) for k in set(zip(x.period,x.release))}
    assert x.by_26th.eq(t<=pd.Series([cut[k] for k in zip(x.period,x.release)])).all()
    ism=file('ism_timing')
    a=ism[ism.release.eq('NFP') & ism.series.eq('ism_m')]
    b=ism[ism.release.eq('NFP') & ism.series.eq('ism_s')]
    assert len(a)==len(b)==203 and (a.minutes_before==-90).sum()==13
    assert (a.minutes_before>0).sum()==190 and a.component_utc.count()==143
    assert (b.minutes_before>0).sum()==b.component_utc.count()==135
    tests=file('placebo')
    np.testing.assert_allclose(engine.benjamini_hochberg(tests.p_shuffle),tests.q,rtol=2e-10)
    assert tests.q.le(.1).equals(tests.pass_10pct)
    assert tests.draws.eq(10000).all()
    for r in file('grades').itertuples():
        g=done[(done.run==r.run)&(done.point==r.point)&(done.release==r.release)&
                       (done.model==r.model)&done.ready]
        assert len(g)==r.eligible
        assert (g.lean!=0).sum()==r.n and (g.lean*g.surprise>0).sum()==r.hits
        assert r.hits+r.wrong+r.ties==r.n
        if len(g):
            assert np.isclose((g.surprise.abs()-(g.surprise-g.correction).abs()).mean(),r.gain,atol=2e-8)
        for sign in [1,-1]:
            a=g[g.lean==sign].sort_values('time_utc')
            prior=(a.surprise*sign>0).cumsum().shift(fill_value=0)
            np.testing.assert_allclose(a.p,(prior+1)/(np.arange(len(a))+2),atol=1e-9)
    print(len(tests),'pooled tests. Timing, grades, priors, signs and endpoints verified')
    return w


def updater():
    default=ROOT/'inputs.csv'
    snap=pd.DataFrame(calculate(default)['forecasts'])
    key=['release','point','model']
    z=snap.merge(file('today').query("run=='all'"),on=key,validate='1:1')
    assert len(z)==30
    for col in ['raw','gate','p']:
        np.testing.assert_allclose(z[col+'_x'],z[col+'_y'],atol=1e-8,equal_nan=True)
    assert (z.approved=='none').all()
    scenarios=file('scenarios')
    CACHE.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=CACHE) as tmp:
        name=Path(tmp)/'updates.csv'
        for scenario,shock in SCENARIOS.items():
            u=pd.read_csv(default)
            for k,v in shock.items():
                use=u.id.eq(k)
                if kind(k) in ['initial','continuing','ADP','JOLTS']:
                    if pd.isna(u.loc[use,'consensus'].item()):
                        u.loc[use,'consensus']=190 if kind(k)=='initial' else 1680
                        u.loc[use,'poll_utc']=ASOF
                    v+=u.loc[use,'consensus'].item()
                u.loc[use,'actual']=v
            u.to_csv(name,index=False)
            now=pd.DataFrame(calculate(name,'2027-01-08T12:00Z')['forecasts'])
            j=now[now.point=='final'].merge(scenarios[scenarios.scenario==scenario],
                                          on=['release','model'],validate='1:1')
            assert len(j)==15
            np.testing.assert_allclose(j.raw_x,j.raw_y,equal_nan=True,atol=1e-8,err_msg=scenario)
            assert j.mechanical_x.eq(j.mechanical_y).all()
        u=pd.read_csv(default)
        u.loc[u.id=='JOLTS','actual']=8
        u.loc[u.id=='ADP','actual']=60
        u.loc[u.id=='ism_m','actual']=55
        u.loc[u.id=='ism_s','actual']=45
        u.loc[u.id=='continuing_31','actual']=1690
        u.to_csv(name,index=False)
        # A future actual is ignored and no release can see a same-clock observation.
        early=calculate(name)
        assert early['forecasts']==calculate(default)['forecasts']
        t=pd.Timestamp('2027-01-05T15:01Z')
        e,f,s,_=apply(read_updates(name,t),t)
        assert s['continuing_31'].startswith('missing') and s['ADP'].startswith('future')
        assert s['JOLTS']=='NFP' and 'JOLTS' not in s['ism_m']
        assert not f[(f.target=='JOLTS')&(f.reference=='ism_m')].shape[0]
        u.loc[u.id=='ADP','poll_utc']='2027-01-06T13:15Z'
        u.to_csv(name,index=False)
        try:
            read_updates(name,pd.Timestamp('2027-01-06T13:30Z'))
        except ValueError:
            pass
        else:
            raise AssertionError('late poll accepted')
    print('All 30 current rows, scenario paths, blank polls and forward clocks verified')


def publication():
    ls=json.loads((ROOT/'leans.json').read_text())
    cr=json.loads((ROOT/'codex_research.json').read_text())
    assert {r['release'] for r in ls}==set(LIVE) and len(ls)==5
    needed={'release','time_utc','consensus','lean','p','n','hits','grade','market','inputs','as_of'}
    assert all(needed<=set(k) for k in ls)
    assert all(k['lean']=='none' and k['p'] is None for k in ls)
    assert all({'topic','headline','n','base_rate','caveat','assets','as_of','grade','why_rejected'}<=set(k) for k in cr)
    for path in ROOT.glob('*.md'):
        for link in re.findall(r'\]\(([^) ]+)\)',path.read_text()):
            if '://' not in link and not link.startswith('#'):
                assert (ROOT/link.split('#')[0]).is_file(),(path,link)
    for r in ls:
        f=file('today')
        g=f[(f.release==r['release'])&f.model.eq(r['reference'])&f.run.eq('all')&f.point.eq('day26')].iloc[0]
        assert (r['n'],r['hits'],r['grade'])==(g.n,g.hits,g.grade)
        assert np.isclose(r['consensus'],g.consensus)
        assert pd.Timestamp(r['time_utc'])==pd.Timestamp(r['time_sgt'])
    print('JSON schemas, numerical references and local links verified')


def main():
    import sys
    assert hashlib.sha256((ROOT/'code/lean_engine.py').read_bytes()).hexdigest()==\
           '45bd515a266f318f4456e227e78cc348c89bc468b9904f45ccbfda0aafd9086b'
    alfred.verify()
    scores()
    windows()
    updater()
    if '--numbers-only' not in sys.argv:
        publication()
    print('PASS')


if __name__=='__main__':
    main()
