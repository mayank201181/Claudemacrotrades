"""Validate the committed study from its public, price-free exports. No downloads."""
from functools import lru_cache
import json
from pathlib import Path
import subprocess
import sys

import numpy as np
import pandas as pd
import pytest

from match_shock import SLUGS, match_shock
from news.assemble import check,read
from rules import ASSET, CLASSES, CUTOFF, DRAWS, HORIZONS, KINDS, MARKETS, ROOT, STATES


@lru_cache(None)
def tab(name):
    return pd.read_csv(ROOT/(name+'.csv'),low_memory=False)


def equal(a,b,eps=1.5e-5):
    np.testing.assert_allclose(a,b,atol=eps,rtol=eps,equal_nan=True)


def test_source_coverage():
    check(read(ROOT/'events.csv'),read(ROOT/'policy.csv'))
    facts=tab('markets')
    assert len(facts)==len(MARKETS) and set(facts.market)==set(MARKETS)
    assert (facts.n>=facts.n_any_ohlc).all() and (facts.n_any_ohlc>=facts.n_ohlc).all()
    assert (facts[['floor','round_trip','n_any_ohlc']]>0).all().all()
    timestamps=tab('sources/market_clocks')
    assert timestamps.market.is_unique and set(timestamps.market)==set(MARKETS)
    fx=tab('sources/fx_clock')
    assert set(fx.market)==set(CLASSES['FX'].split())
    ny=timestamps[timestamps.market.isin(fx.market)]
    assert ny.normal_local.eq('17:00').all() and ny.zone.eq('America/New_York').all()
    for row in fx.dropna(subset=['previous_bp','same_bp','next_bp']).itertuples():
        a=min(('previous','same','next'),key=lambda s:getattr(row,s+'_bp'))
        assert row.closest==a
    roll=tab('roll_days')
    assert len(roll)==facts.rolls.sum()
    assert not roll.duplicated(['market','date']).any()
    assert (roll.dropna(subset='paired_as_of').eval('paired_as_of < date',engine='python')).all()
    for k in ['market_receipts','intraday_sources','options_receipts','range_sources','paper_sources',
              'asia_policy_source','nber_sources']:
        receipts=tab('sources/'+k)
        assert receipts.url.str.startswith('https://').all()
        assert receipts.sha256.str.fullmatch('[a-f0-9]{64}').all()


def test_temporal_integrity():
    m=tab('moves')
    assert len(m)==len(tab('events'))*56 and not m.duplicated(['id','market']).any()
    retro=m.precision.eq('retrospective')
    assert m.loc[retro,['h1_z','close_z','d20_z','half_by_5','tired']].isna().all().all()
    assert m.loc[~retro,'after_operation_z'].isna().all()
    t=pd.to_datetime(m.date+' '+m.time_utc,utc=True)
    first=pd.to_datetime(m.close_utc,utc=True)
    known=pd.to_datetime(m.close_available_utc,utc=True)
    prev=pd.to_datetime(m.previous_close_utc,utc=True)
    a=m.close_z.notna()
    assert (first[a]>t[a]).all() and (prev[a]<t[a]).all()
    assert (first[a]<=known[a]).all() and (known[a]<=CUTOFF).all()
    assert m.loc[a,'close_age_hours'].eq(0).all()
    for h in ['close','next','d5','d20']:
        u=pd.to_datetime(m[h+'_utc'],utc=True)
        assert (u.notna()==m[h+'_z'].notna()).all()
        assert (u.dropna()<=CUTOFF).all()
        assert ((u.dt.year>=2019) & (t.dt.year<2019)).sum()==0
        if h!='close':
            assert not (u<=first).any()
    hour=m[m.h1_z.notna()]
    assert hour.precision.eq('minute').all()
    refs=tab('sources/intraday_coverage')
    assert (hour.hour_source_row>0).all()
    assert np.array_equal(refs.market.to_numpy()[hour.hour_source_row-1],hour.market)
    strict=m[m.market.isin(CLASSES['FX'].split()) & a]
    ny=first[strict.index].dt.tz_convert('America/New_York')
    assert ny.dt.hour.eq(17).all() and ny.dt.minute.eq(0).all()
    # Per-control timestamps, no substituted hour or calendar day.
    blank=set(m.loc[~retro,'date'])
    for field,max_weeks in [('hour_controls',30),('h1_fade_controls',52)]:
        shifted=m[field].dropna().str.split('|',regex=False).explode()
        stamp=pd.to_datetime(shifted,utc=True)
        gap=t.loc[stamp.index]-stamp
        assert gap.between(pd.Timedelta(weeks=5),pd.Timedelta(weeks=max_weeks)).all()
        assert (gap % pd.Timedelta(weeks=1)).eq(pd.Timedelta(0)).all()
        assert not set(stamp.dt.strftime('%Y-%m-%d')) & blank
    for field in ('control_closes','fade_controls'):
        dates=m[field].dropna().str.split('|',regex=False).explode()
        assert (dates.to_numpy()<m.loc[dates.index,'date'].to_numpy()).all()


def test_probabilities_costs_and_reactions():
    m=tab('moves')
    assert set(m.expected)=={1,-1}
    equal(m.big_close.dropna().values,(m.close_z.dropna().abs()>=2).astype(int).values)
    y=m.dropna(subset='d5_z')
    equal(y.close_z+y.late_z,y.d5_z)
    assert not m.half_by_5.dropna().isin([0,1]).eq(False).any()
    assert m.loc[m.half_by_5.notna(),'close_z'].abs().ge(.5-1e-6).all()
    assert m.loc[m.h1_half_by_5.notna(),'h1_z'].abs().ge(.5-1e-6).all()
    assert m.loc[m.half_by_5.eq(1),'first_half_day'].between(1,5).all()
    assert m.loc[m.half_by_5.eq(0),'first_half_day'].eq(0).all()
    for h in HORIZONS:
        z=m[h+'_z']
        fee=m[h+'_cost_z']
        n=m[h+'_n_controls']
        assert n.between(0,3).all()
        assert (n.gt(0)==m[h+'_matched_z'].notna()).all()
        assert fee[z.notna()].gt(0).all()
        equal(z*m.expected-fee,m[h+'_net_z'])
        assert m[h+'_base_hit'].dropna().between(0,1).all()
    for h,value in [('after_operation','after_operation_z'),('asof','asof_close_z')]:
        assert m[h+'_cost_z'][m[value].notna()].gt(0).all()
    proxy=tab('proxy_hours')
    equal(proxy.expected*proxy.z-proxy.round_trip_z,proxy.net_aligned_z)
    assert not proxy.duplicated(['proxy','id']).any()
    assert set(proxy.id)<=set(m.id[m.precision.eq('minute')])


def test_recount_all_return_cells_from_moves():
    m=tab('moves')
    t=tab('tests').set_index(['kind','market','test','measure'])
    for h in HORIZONS:
        d=m.dropna(subset=[h+'_z',h+'_matched_z']).copy()
        d['oriented']=d[h+'_z']*d.expected
        d['oriented_control']=d[h+'_matched_z']*d.expected
        d['win']=(d.oriented>0).astype(float)
        for prefix,period in [('',d),('early_',d[d.date<'2019']),('late_',d[d.date>='2019'])]:
            groups=period.groupby(['kind','market'])
            for measure in ['median','hit']:
                rows=t.xs((h,measure),level=['test','measure'])
                a=rows.loc[rows.index.get_level_values('market').isin(MARKETS)]
                size=groups.size().reindex(a.index,fill_value=0)
                equal(a[prefix+'n'],size)
                pop=a.reindex(groups.size().index)
                if measure=='median':
                    equal(pop[prefix+'event'], groups.oriented.median())
                    equal(pop[prefix+'control'],groups.oriented_control.median())
                else:
                    equal(pop[prefix+'event'],groups.win.mean())
                    equal(pop[prefix+'control'],groups[h+'_base_hit'].mean())
                equal(pop[prefix+'net_z'],groups[h+'_net_z'].median())
                equal(pop[prefix+'quoted_z'],groups[h+'_z'].median())


def test_by_date_breadth_and_follow_up():
    q=tab('asset_drops')
    assert set(q.omit)==set(CLASSES)|{'none'}
    t=tab('tests')
    a=t[(t.market=='BASKET') & (t.test!='fade')].set_index(['kind','test','measure'])
    for item in q[q.omit.eq('none') & q.window.ne('fade')].itertuples():
        field={'early':'early_edge','all':'edge','late':'late_edge'}[item.period]
        equal(a.at[(item.kind,item.window,'hit'),field],item.hit_effect)
        equal(a.at[(item.kind,item.window,'median'),field],item.median_effect)
    s=tab('second_round')
    assert len(s)==len(tab('events')) and s.id.is_unique
    for col in ['same_kind','policy','either']:
        y=s[col+'_next'].notna()
        assert y.equals(s[col].eq(1))
        assert (s.loc[y,col+'_next']>s.loc[y,'date']).all()
        assert s.loc[s.precision.eq('retrospective'),col].isna().all()
        assert s[col+'_control'].dropna().between(0,1).all()
    v=s.dropna(subset=['same_kind','policy','either'])
    equal(v[['same_kind','policy']].max(axis=1),v.either)


def test_draws_one_bh_family_and_grades():
    o=tab('shifts')
    assert len(o)==DRAWS==2000 and len(o.drop_duplicates())==DRAWS and (o>=5).all().all()
    t=tab('tests')
    assert t.id.is_unique and (t.usable_draws<=DRAWS).all()
    state=t.test.isin(STATES)
    ok=((~state & (t.n>=10)) | (state & (t.n>=5) & (t.ref_n>=5))) & t.p.notna()
    assert ok.equals(t.q.notna())
    grid=t.p.dropna()*(1+DRAWS)
    assert (grid-grid.round()).abs().max()<.0002
    def reconcile_bh(column):
        group=t[t[column].notna()].sort_values('p',ascending=False)
        # Reconstruct exact integer ranks from the rounded p value column.
        p=(group.p.to_numpy()*(DRAWS+1)).round()/(DRAWS+1)
        adj=(p*len(p)/np.arange(len(p),0,-1)).clip(0,1)
        equal(group[column],np.minimum.accumulate(adj),1e-7)
    reconcile_bh('q')
    for name in CLASSES:
        column='q_without_'+name
        reconcile_bh(column)
        assert t.loc[t.market.map(ASSET).eq(name)|t.market.eq('BASKET'),column].isna().all()
    assert (t['passes_cut']==(t.q<=.1)).all()
    assert t.loc[~ok,'grade'].eq('C').all()
    assert t.loc[t.grade.eq('A'),['passes_cut','beats_matched','holds']].all().all()
    assert t.loc[t.grade.isin(['C','D']),'explanation'].fillna('').str.len().gt(15).all()
    assert set(t.id)==set(tab('robustness').id)


def test_all_thin_cells_accounted_for():
    t=tab('tests')
    t=t[~t.market.isin(['BASKET','NEWS'])]
    expected=set()
    for period in ['all','early','late']:
        prefix='' if period=='all' else period+'_'
        for which,key in ((1,'n'),(0,'ref_n')):
            n=prefix+key
            for k,what,num in t.loc[t[n].between(3,9),['id','test',n]].itertuples(index=False):
                expected.add((k,period,str(which) if what in STATES else 'all',int(num)))
    x=tab('thin')
    assert len(x)==len(expected)
    assert set(zip(x.id,x.period,x.arm.astype(str),x.n))==expected
    assert x.chance_one_sided.between(0,1).all() and x.chance_two_sided.between(0,1).all()
    for r in x.itertuples():
        dates=[s.split('=')[0] for s in r.dates_case_vs_baseline.split('|')]
        assert len(set(dates))==r.n==len(dates)
        assert len(r.aligned_z.split('|'))==r.n and len(r.cost_z.split('|'))==r.n


def test_cards_and_isolated_cli(tmp_path):
    cards=json.loads((ROOT/'shock_cards.json').read_text())
    events=tab('events')
    assert list(cards)==list(SLUGS)
    for k,slug in enumerate(SLUGS,1):
        item=cards[slug]
        rows=events[events.kind.eq(k)].sort_values('date',ascending=False)
        assert [r['date'] for r in item['latest_three']]==rows.date.tolist()[:3]
        assert item['cases']==len(rows)
        assert item['public_dates']==rows.precision.ne('retrospective').sum()
        assert len({r['market'] for r in item['surest_markets']})==3
        assert item['watched_market']['market'] not in {r['market'] for r in item['surest_markets']}
        assert item['one_sentence'] and item['what_cancels_it']
        assert [r['date'] for r in match_shock(k)['closest_five']]==rows.date.tolist()[:5]
    out=subprocess.check_output([sys.executable,'-I','-S',str(ROOT/'match_shock.py'),'--kind','4'],
                                cwd=tmp_path,text=True)
    assert json.loads(out)==match_shock('weak jobs')
