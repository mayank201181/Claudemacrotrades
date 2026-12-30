"""Offline, independent checks on the published ledgers. Run from research/d14b."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
from pathlib import Path
import re
import struct

import numpy as np
import pandas as pd
from scipy.stats import hypergeom, false_discovery_control

from decision import bh, grade, joint
from fx_verify import verify as fx_verify
from mincheck import check as minutes_check

TASK = Path("../../astra_tasks/D14b_confirm_2026-12-28.md")
DIGEST = "6410004482925b2e8bea73551ec72fd7c1b93f1a75edf311b20f2aee08e895ac"


def table(name):
    return pd.read_csv(f"tables/{name}.csv", keep_default_na=False, na_values=[""])


def equal(x,y,atol=2e-7):
    np.testing.assert_allclose(np.asarray(x,dtype=float),np.asarray(y,dtype=float),
                               rtol=2e-7,atol=atol,equal_nan=True)


def mc_check(published, exact, trials):
    # Conservative independent check of the Monte Carlo tail, including plus-one rounding.
    assert abs(published-exact) <= 6*(exact*(1-exact)/trials)**.5 + 2/(trials+1)


def sale():
    cp = table("1_coupon")
    us = cp[cp.country.eq("US")]
    base = table("1_us_sales")
    two = base[base.asset.eq("2y")].copy()
    assert two.date.is_unique and two.week_id.is_unique
    assert set(two.date) == set(us.loc[us.asset.eq("2y"),"date"])
    assert two.holiday.eq(two.date.str[5:].between('12-26','12-31')).all()
    equal(two.d0,100*(two.close_pct-two.prior_pct))
    for horizon in ["d0","d1","d2","month"]:
        cross = base[horizon+"_turn"].notna()
        equal(base.loc[cross,horizon],(base[horizon+"_dec"]+base[horizon+"_jan"])[cross])
    early = two[two.date.lt("2003-01-01")]
    assert early.groupby(early.date.str[:4]).size().eq(12).all()
    assert len(early)==276 and early.also_fiscal.all()
    assert early[early.holiday].d0.to_list()==[8,-8,-13,0,-7]
    assert len(early[~early.holiday])==271 and early[~early.holiday].d0.gt(0).sum()==131
    modern = two[two.date.ge("2003-01-01")]
    replay = table("1_d14_replay")
    assert modern.date.to_list()==replay.date.to_list()
    equal(modern.d0, replay.d0)
    equal(modern.month, replay.month)
    for a, nh, k, n, m in [(modern,13,11,287,121),(modern[modern.month.gt(0)],9,9,148,69)]:
        assert (a.holiday.sum(),a.loc[a.holiday,'d0'].gt(0).sum(),len(a),a.d0.gt(0).sum())==(nh,k,n,m)
    dec = table("1_december")
    assert dec.no_coupon.eq(~dec.date.isin(us.date)).all()
    assert dec.loc[dec.after & dec.no_coupon].groupby(dec.date.str[:4]).date.first().to_list()==dec[dec.first_free].date.to_list()
    assert dec.loc[dec.after].groupby(dec.date.str[:4]).date.first().to_list()==dec[dec["first"]].date.to_list()
    for country,n in [('CA',379),('DE',282),('UK',75)]:
        s=cp[(cp.country==country)&(cp.date<'2026-01-01')]
        assert s.date.nunique()==n and not s.date.str[5:].ge('12-26').any()
    matches = table("1_matches")
    assert matches.match.is_unique and len(matches)==65 and matches.groupby('date').size().eq(5).all()
    assert matches.match.str[5:7].ne("12").all() and matches.month.gt(0).eq(matches.match_month.gt(0)).all()
    equal(matches.match_d0,matches.match.map(modern.set_index("date").d0))
    paths = table("1_paths")
    assert paths.date.to_list()==two[two.holiday].date.to_list()
    equal(paths.cash_d0_bp,two[two.holiday].d0)
    equal(paths.cash_net_bp,paths.cash_d0_bp-.25)
    # Raw reference prices rounded for CSV. One unit is 1/256 of a price point.
    for dest,px in [('prior_bid','bid_px'),('prior_close','close_px'),('prior_next','next_px')]:
        equal(paths[dest],256*(paths.prior_px-paths[px]),atol=.0003)
    equal(paths.bid_next,256*(paths.bid_px-paths.next_px),atol=.0003)
    for window in ['daily','rth']:
        for ext in ['min','max']:
            equal(paths[f'{ext}_{window}_net_adr'], paths[f'{ext}_{window}_net_ticks']/paths[f'{window}_adr20_ticks'])
    assert paths.roll_ticks.dropna().eq(0).all() and paths.roll_next_ticks.dropna().eq(0).all()
    proxy = table("1_asia")
    equal(proxy.asia_close,256*(proxy.asia-proxy.close),atol=.0003)
    equal(proxy.asia_close_net,proxy.asia_close-2)
    assert proxy.lag_min_asia.dropna().between(0,5).all()
    # Convolve exact stratum distributions independently of simulation code.
    pmf = np.array([1.])
    for _,a in modern.groupby(modern.month.gt(0)):
        take=a.holiday.sum()
        pmf=np.convolve(pmf,hypergeom.pmf(range(take+1),len(a),a.d0.gt(0).sum(),take))
    chance=table("1_chance").set_index("null")
    cal=np.array([1.])
    for y in modern.loc[modern.holiday,"date"].str[:4]:
        g=dec[dec.date.str.startswith(y)].d0.dropna()
        rate=g.gt(0).mean()
        cal=np.convolve(cal,[1-rate,rate])
    for name,dist in [('sales',pmf),('December',cal)]:
        r=chance.loc[name]
        mc_check(r.p_raw,dist[11:].sum(),r.draws)
        equal(r.p_raw,(r.raw_exceed+1)/(r.draws+1))
        equal(r.p_search,(r.max_exceed+1)/(r.draws+1))
        assert r.draws>=10000 and r.p_raw<=r.p_search
        print(name,"exact tail",round(dist[11:].sum(),7),"simulation",r.p_raw,"max",r.p_search)
    family=table("1_family")
    assert family.groupby('null').size().to_dict()==chance.family_size.to_dict()
    assert grade(1/5-131/271,True,chance.p_search.max(),1)=='D'
    print("Auction calendars, prices, five-per-case matches, split legs and outcomes verified.")


def auction_controls():
    modern=table('1_d14_replay')
    days=pd.to_datetime(modern.date)
    moves=pd.to_datetime(table('1_fed_moves').decision)
    assert moves.is_monotonic_increasing and moves.is_unique
    lag=days.apply(lambda d:(d-moves[moves<d].max()).days)
    assert lag.ne(modern.days_fed).sum()==26
    lookup=dict(zip(modern.date,lag))
    pairs=table('1_matches_all_moves')
    assert pairs.match.is_unique and len(pairs)==65 and pairs.groupby('date').size().eq(5).all()
    assert pairs.date.map(lookup).eq(pairs.days_all).all()
    assert pairs.match.map(lookup).eq(pairs.match_days_all).all()
    assert pairs.month.gt(0).eq(pairs.match_month.gt(0)).all() and pairs.match.str[5:7].ne('12').all()
    equal(pairs.match_d0,pairs.match.map(modern.set_index('date').d0))
    assert (pairs.match_d0.gt(0).sum(),pairs[pairs.month.gt(0)].match_d0.gt(0).sum())==(21,13)
    assert len(set(pairs.match)-set(table('1_matches').match))==1
    # Independent simultaneous assignment check from the published input features.
    from scipy.optimize import linear_sum_assignment
    covariates=modern.assign(logdays=np.log1p(lag))[['month','logdays','vol20_bp']]
    donors=covariates[days.dt.month.ne(12)]
    scale=donors.std()
    donors=donors.dropna()
    cases=covariates[modern.holiday]
    a=(cases/scale).to_numpy().repeat(5,axis=0)
    b=(donors/scale).to_numpy()
    costs=np.linalg.norm(a[:,None,:]-b[None,:,:],axis=2)
    costs[(a[:,0]>0)[:,None]!=(b[:,0]>0)[None,:]]=np.inf
    i,j=linear_sum_assignment(costs)
    equal(costs[i,j].sum(),pairs.distance.sum())
    cash=table('1_cash_quote').iloc[0]
    assert cash.date=='2026-12-24' and cash.par_yield_pct==4.85 and cash.change_21_bp==22
    assert pd.Timestamp(cash.record_updated_ny)==pd.Timestamp(cash.record_updated_sgt)==pd.Timestamp(cash.record_updated_utc)
    q=table('1_quote').set_index('symbol')
    receipt=table('1_receipts').set_index('key')
    assert set(q.index)=={'ZTH27.CBT','ZT=F'}
    for k,r in q.iterrows():
        assert r.asof_sgt.startswith('2026-12-28') and 'Mar-2027' in r.contract
        assert pd.Timestamp(r.asof_sgt)<=pd.Timestamp(receipt.loc[k,'download_utc'])
    print('Fed decision lags, minimum-cost assignment and timestamp receipts verified.')


def fx_coverage():
    # The blank rows and restored cases must be distinct. A negative excess
    # here must remain visible alongside the frozen singleton result.
    gaps=table('2_h10_blanks')
    assert gaps.date.is_unique and len(gaps)==33 and gaps.h10_prints.eq(0).all()
    assert gaps.h15_tenors_printed.isna().all()
    early=table('2_h10_members')
    for r in table('2_h10_check').itertuples():
        sub=early[early.calendar.eq(r.calendar)&early.universe.eq(r.universe)&early.clock.eq(r.clock)]
        sub=sub[sub.month.str.endswith('-12').eq(r.test=='December')]
        ret=sub.groupby('month').r5.mean().dropna()
        assert set(ret.index)==set(r.months.split())
        assert len(ret)==r.n and ret.lt(0).sum()==r.hits
        equal([r.mean,r.median],[ret.mean(),ret.median()])
    extra=table('2_h10_paths').set_index('month')
    steps=table('2_h10_path_legs').groupby('month')[[f'r{n}' for n in range(1,6)]].mean()
    equal(-steps-.05,extra[[f'net{n}' for n in range(1,6)]])
    assert len(extra)==6 and extra.post_turn.lt(0).sum()==3
    legs=table('2_funding_legs')
    assert len(legs)==82 and legs.rate.notna().sum()==69 and legs.chart_estimate.sum()==1
    assert legs.days.eq(legs.days_dec+legs.days_jan).all() and legs.r5_dec.eq(0).all()
    growth=(1+legs.r5/100)*(1+legs.rate_pct*legs.days/36500)/(1+legs.usd_rate*legs.days/36500)
    equal(100*(growth-1),legs.total_pct)
    equal(growth,(1+legs.funded_dec_pct/100)*(1+legs.funded_jan_pct/100))
    funded=table('2_funding_years').set_index('month')
    equal(legs.groupby('month').total_pct.mean(),funded.funded_pct)
    equal(1+funded.funded_pct/100,(1+funded.dec_pct/100)*(1+funded.jan_pct/100))
    assert funded.funded_pct.lt(0).sum()==13
    assert funded.funded_ex_chart_pct.dropna().index.equals(funded.index.drop('1997-12'))
    assert funded.funded_ex_chart_pct.lt(0).sum()==12
    daily=table('2_duka_days')
    assert daily.date.lt(daily.entry).all() and not daily.duplicated(['file','date']).any()
    equal(100*(daily.high/daily.low-1),daily.daily_span_pct)
    leg=table('2_range_legs').set_index(['month','symbol'])
    d=leg[leg.source.eq('Dukascopy')]
    actual=daily.groupby(['month','symbol']).daily_span_pct
    assert actual.size().reindex(d.index).eq(20).all()
    equal(actual.mean().reindex(d.index),d.adr_supplement)
    scale=table('2_path_scales').set_index('month')
    assert scale.augmented.count()==12 and scale.adr20.count()==8
    equal(leg.adr_supplement.groupby(level=0).mean().where(scale.n==scale.available),scale.augmented)
    equal(scale.worst_net/scale.scale_pct,scale.worst_units)
    equal(scale.best_net/scale.scale_pct,scale.best_units)
    for name in ['2_years','2_lag_years']:
        y=table(name)
        assert y.dx_dec.eq(0).all() and y.dec_leg.eq(0).all()
        equal(y.dx_jan,y.dx_ret)
        equal(y.jan_leg,y.ret)
    print('H.10 exclusions, supplementary paths, independent daily ranges and ACT/365 legs verified.')


def minute_coverage():
    r=table('3_treasury_audit')
    assert r.shape[0]==88 and not r.duplicated(['year','quarter']).any()
    assert len(set(r.estimate_url)|set(r.statement_url))==176
    assert r.statement_time_et.value_counts().to_dict()=={'08:30':54,'09:00':33,'NOT STATED':1}
    assert r.estimate_time_et.value_counts().to_dict()=={'15:00':1,'NOT STATED':87}
    x=table('3_hike_paths')
    assert x.date.is_unique and x.hit.sum()==15 and x.next_hit.count()==26 and x.next_hit.sum()==11
    assert (x.end_price_bp.gt(0).sum(),x.end_price_bp.eq(0).sum(),x.end_price_bp.lt(0).sum())==(11,4,13)
    assert x.worst_adr.notna().all() and x.best_adr.notna().all()
    assert (x.worst_adr<=x.end_adr+1e-6).all() and (x.end_adr<=x.best_adr+1e-6).all()
    nxt=x.dropna(subset=['next_hit'])
    assert nxt.next_date.str[:4].eq(nxt.date.str[:4]).all()
    roll=nxt.proxy_roll_points.dropna()
    assert len(roll)==24 and roll.eq(0).sum()==22
    equal(roll[roll.ne(0)]*32,[-4.5,1.5])
    full=table('3_minutes')
    equal(full.proxy_raw_points-full.proxy_roll_points,full.proxy_ex_roll_points)
    old=full[(full.asset=='TU')&full.action_bp.gt(0)&full.scan_m30.notna()&full.scan_m60.notna()&full.hit.notna()]
    assert len(old)==27 and old.hit.sum()==14 and old.overlap_hit.sum()==26
    for row in table('3_fragility').itertuples():
        s=full[(full.asset==row.sample)&full.action_bp.gt(0)&(full.date.str[:4].astype(int)>=row.since)]
        w=str(row.first_min)
        if row.cutoff:
            s=s[s['first'+w].abs()>row.cutoff*s['usual'+w]]
        hits=s['hit'+w].dropna()
        assert row.n==len(hits) and row.hits==hits.sum()
    print('Minutes fragility, net signs, Treasury release clocks, rolls and next legs verified.')


def results():
    final=table('joint')
    recomputed=pd.DataFrame(joint())
    pd.testing.assert_frame_equal(final,recomputed,check_dtype=False)
    equal(final.q,false_discovery_control(final.search,method='bh'))
    # Include a non-degenerate vector to exercise step-up order and ties.
    equal(bh([.09,.012,.012]),[.09,.018,.018])
    assert not final.fdr_10.any()
    sales=table('1_us_sales')
    holiday=sales[(sales.asset=='2y')&sales.holiday]
    fresh=sales[(sales.asset=='2y')&sales.date.lt('2003-01-01')]
    f1=fresh[fresh.holiday].d0.gt(0).mean()-fresh[~fresh.holiday].d0.gt(0).mean()
    m1=holiday[holiday.date.ge('2003-01-01')].d0.gt(0).mean()>table('1_matches_all_moves').match_d0.gt(0).mean()
    fx=table('2_fresh').set_index('test')
    f2=fx.loc['pre-1990 original','hits']/fx.loc['pre-1990 original','n']-fx.loc['pre-1990 other','hits']/fx.loc['pre-1990 other','n']
    m2=table('2_years').hit.mean()>table('2_matches').hit.mean()
    f3=table('3_hike_paths').hit.mean()-.5
    matched=table('3_matched_summary')
    m3=matched.loc[matched.asset.eq('TU'),'mean_gap'].gt(0).all()
    broker=table('3_dealer')
    supported=broker.loc[broker.asset.eq('TU')&broker.action_bp.gt(0),'hit'].mean()>.5
    grades=[grade(d,m,p,q,s) for d,m,p,q,s in zip([f1,f2,f3],[m1,m2,m3],final.search,final.q,[True,True,supported])]
    data=json.loads(Path('codex_research.json').read_text())
    assert len(data)==3 and [r['grade'] for r in data]==grades==['D','B','C']
    for i,(r,n) in enumerate(zip(data,[13,17,28]),1):
        assert set(r)==set('topic headline n base_rate caveat assets as_of why_rejected grade'.split())
        assert r['topic']==i and r['n']==n and isinstance(r['assets'],list) and all(r.values())
        assert pd.Timestamp(r['as_of'])<=pd.Timestamp('2026-12-28')
    print('Joint Benjamini–Hochberg adjustment, grades and JSON schema verified.',grades)


def files():
    docs=list(Path('code').glob('*.md'))+[Path(n) for n in ['README.md','verdicts.md','protocol.md','completeness.md']]
    for p in docs:
        for url in re.findall(r'\]\(([^)]+)\)',p.read_text()):
            if not url.startswith(('https://','http://','#')):
                assert (p.parent/url.split('#')[0]).is_file(),(p,url)
    report=Path('verdicts.md').read_text()
    assert 'twelve topics' in report[:300] and report.count('![')==3
    summary=report.split('## Joint')[0]
    assert len(re.findall(r'^### [123] ',summary,re.M))==3 and len(re.findall(r'^- ',summary,re.M))==9
    for i in '1234567':
        assert report.count('\n### '+i+'. ')==3
    for i in '123':
        p=Path('charts')/(i+'.png')
        w,h=struct.unpack('>II',p.read_bytes()[16:24])
        assert w>1400 and h>800 and report.count('('+str(p)+')')==1
    checks=Path('completeness.md').read_text().splitlines()
    for i in '123':
        lines=[s for s in checks if s.startswith('| '+i+' |')]
        assert len(lines)>=16 and all(s.split('|')[3].strip() in ('done','partial','not done') for s in lines)
    files=sorted(Path('tables').glob('*.csv'))
    for p in files:
        with p.open(newline='') as f:
            data=csv.reader(f)
            header=next(data)
            assert all(header) and len(set(header))==len(header),p
            widths={len(r) for r in data}
            assert widths=={len(header)},(p,widths)
    print(len(files),'rectangular CSVs, three charts, document links and evidence register verified.')


def source_bytes():
    """Verify the run's cached responses against the published source register."""
    root=Path('.cache')
    checked=0
    def check(path,digest):
        nonlocal checked
        assert hashlib.sha256(path.read_bytes()).hexdigest()==digest,path
        checked+=1
    for name,folder,key in [('1_sources','archive','file'),('1_receipts','sale','key'),
                            ('3_sources','min','file'),('2_funding_sources','archive','file'),
                            ('2_duka_sources','dukascopy','file')]:
        for r in table(name).dropna(subset=['sha256']).to_dict('records'):
            path=root/folder/(r[key]+('.bi5' if folder=='dukascopy' else ''))
            if name=='1_receipts' and r[key] in ('TU-5minHLV.csv','US2.zip'):
                path=root/'min'/r[key]
            check(path,r['sha256'])
    for r in table('3_treasury_audit').itertuples():
        for source in ('estimate','statement'):
            file=root/'min'/'metadata'/f'{source}{r.year}Q{r.quarter}.html'
            check(file,getattr(r,source+'_sha256'))
    check(root/'sale'/'quote_monthly',table('1_cash_quote').iloc[0].sha256)
    fx={}
    for receipt in (root/'fx').glob('*.json'):
        item=json.loads(receipt.read_text())
        if 'url' in item:
            fx[item['url']]=receipt.with_suffix('')
    for r in table('2_sources').itertuples():
        check(fx[r.url],r.sha256)
    print(checked,'receipt entries verified against the original response bytes, including reused inputs.')


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--sources',action='store_true',help='Also check existing cached source responses.')
    args=parser.parse_args()
    assert hashlib.sha256(TASK.read_bytes()).hexdigest()==DIGEST
    sale()
    auction_controls()
    fx_verify()
    fx_coverage()
    minutes_check()
    minute_coverage()
    results()
    files()
    if args.sources:
        source_bytes()
