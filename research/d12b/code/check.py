"""Independent checks of saved D12b evidence. Runs offline with no .cache.

The simulation is checked directly against event ledgers, not by calling the
permutation engine again. The slower full replay is provided in rebuild.sh.
"""
from collections import Counter
import csv
import json
import math
import re
import sys
from urllib.parse import unquote, urlsplit
from xml.etree import ElementTree

import numpy as np
import pandas as pd
from scipy.stats import false_discovery_control

from shared import ROOT, CHARTS, TABLES, check_task


def load(name):
    return pd.read_csv(TABLES / (name + '.csv'))


def near(x, y, **kw):
    np.testing.assert_allclose(x, y, rtol=2e-6, atol=kw.get('atol', 2e-7), equal_nan=True)


def errors(d, suffix=''):
    """Recreate strictly prior SD from running sums and sums of squares."""
    err = d['actual'+suffix] - d['consensus'+suffix]
    n = err.notna().cumsum().shift(1, fill_value=0)
    total = err.fillna(0).cumsum().shift(1)
    sq = err.fillna(0).pow(2).cumsum().shift(1)
    v = (sq - total.pow(2)/n) / (n-1)
    sd = v.where((n >= 2) & (v > 1e-12)).pow(.5)
    near(err, d['error'+suffix])
    near(n, d.prior_n)
    near(err/sd, d.z)


def india():
    e, jan = load('i1_events'), load('i1_january')
    assert len(e) == 13+300+125 and not e.duplicated(['year','month','asset']).any()
    assert (e.oil_start < e.oil_end).all()
    assert (e.oil_end < e.s1).all() and (e.equity_base < e.s1).all()
    assert (e[['s1','s2','s3','s4','s5']].apply(pd.to_datetime).diff(axis=1)
            .iloc[:,1:] > pd.Timedelta(0)).all().all()
    near((e.s5_px/e.base_px-1)*100, e.return_pct)
    assert ((e.s5_px < e.base_px) == e.down).all()
    assert ((e.oil_end_usd <= .95*e.oil_start_usd + 1e-8) == e.signal).all()
    subset = e[(e.asset == 'Nifty') & (e.month == 1)]
    near(jan.return_pct, subset.return_pct)
    assert (jan.signal.sum(), jan.loc[jan.signal,'down'].sum(), jan.down.sum()) == (7,7,12)
    assert jan.year.tolist() == list(range(2002, 2027))
    near(100*((1+jan.sp_pre_turn_pct/100)*(1+jan.sp_post_turn_pct/100)-1), jan.sp_pct)
    near(jan.sp_end_px/jan.sp_start_px, 1+jan.sp_pct/100)
    ranks = load('i1_contracts').sort_values('date')
    assert len(ranks) == 50 and ranks.groupby('january').size().eq(2).all()
    near(ranks.CO1, ranks.d12_price)
    overlap = ranks.d12_curve_CO2.notna()
    assert overlap.sum() == 42
    near(ranks.loc[overlap,'CO2'], ranks.loc[overlap,'d12_curve_CO2'])
    near(ranks.CO2.to_numpy()[::2], jan.second_oil_start_usd)
    near(ranks.CO2.to_numpy()[1::2], jan.second_oil_end_usd)
    near((jan.second_oil_end_usd/jan.second_oil_start_usd-1)*100, jan.second_oil_pct)
    pooled = load('i1_importers_by_year')
    peers = e[~e.asset.isin(['Nifty','Sensex'])].groupby('year')
    near(peers.size(), np.full(25, 5))
    near(peers.down.mean(), pooled.down)
    dates = load('i1_peer_sessions')
    assert len(dates) == 5*25*6 and dates.close.notna().all()
    pairs = load('i1_matches')
    targets = jan.set_index('year')
    assert not targets.loc[pairs.control].signal.any()
    assert (targets.loc[pairs.control].above.to_numpy() == pairs.above).all()
    assert pairs.within_one_sd.equals(pairs.max_gap_sd <= 1)
    features = targets[['pre21_pct','sp_pct']]
    norm = (features/features.std()).to_numpy()
    for r in pairs.itertuples():
        i = targets.index.get_loc(r.year)
        dist = np.linalg.norm(norm-norm[i], axis=1)
        dist[targets.signal | targets.above.ne(r.above)] = np.inf
        assert targets.index[dist.argmin()] == r.control
        near(dist.min(), r.distance)
    for r in load('i1_fragility').itertuples():
        x = jan.loc[jan.year != r.omitted_year]
        if r.series == 'front CO1 only':
            x = x.loc[x.nearby == 'CO1']
        if r.series == 'second':
            x = x.dropna(subset=['second_oil_pct'])
        flag = x['second_oil_pct' if r.series == 'second' else 'oil_pct'] <= -r.cutoff_pct
        fall = x[f's{r.sessions}_px'] < x.base_px
        assert (sum(flag),sum(fall & flag),len(x),sum(fall)) == (r.n,r.down,r.all_n,r.all_down)
    path = load('i1_path_sessions').groupby('year')
    p = load('i1_paths').set_index('year')
    assert p.index.tolist() == jan.loc[jan.signal,'year'].tolist()
    assert path.size().eq(5).all()
    near(path.high_chg.max().clip(lower=0), p.adverse_pts)
    near((-path.low_chg.min()).clip(lower=0), p.favourable_pts)
    near(p.adverse_atr*p.atr20, p.adverse_pts)
    near(p.favourable_atr*p.atr20, p.favourable_pts)
    today = load('i1_today')
    near(.95*today.start_px, today.boundary_usd)
    assert (today.cent_max_usd <= today.boundary_usd).all()
    assert (today.cent_max_usd + .01 > today.boundary_usd).all()
    near(100*(today.last_px/today.start_px-1), today.mtd_pct)
    assert today.dec31_contract.tolist() == ['Mar-27','Apr-27']
    return jan


def rates():
    x = load('i2_events')
    assert not x.duplicated(['series','release']).any()
    for _, s in x.groupby('series'):
        assert s.release.is_monotonic_increasing
        errors(s)
    cash = x.loc[x.bp60.notna()]
    near(100*(cash.at60-cash.pre), cash.bp60)
    near(100*(cash.high-cash.pre).clip(lower=0), cash.adverse_bp)
    near(100*(cash.pre-cash.low).clip(lower=0), cash.favourable_bp)
    near(cash.adverse_atr*cash.atr_bp, cash.adverse_bp)
    near(cash.favourable_atr*cash.atr_bp, cash.favourable_bp)
    assert (cash.atr_last < cash.release).all()
    # Reconstruct each cash true range using the extrema of H, L and prior C.
    tr = load('i2_atr_sessions').set_index('day')
    marks = tr[['high','low','prev_close']].to_numpy()
    near(np.ptp(marks,axis=1)*100, tr.tr_bp)
    for r in cash.itertuples():
        bars = tr.loc[r.atr_start:r.atr_last]
        assert len(bars) == 20
        near(bars.tr_bp.mean(), r.atr_bp)
        if r.atr_start[:4] != r.release[:4]:
            assert r.tr_n_pre_turn+r.tr_n_post_turn == 20
            near(r.tr_sum_pre_turn+r.tr_sum_post_turn, 20*r.atr_bp)
    zn = x.dropna(subset=['zn_ticks60'])
    near(64*(zn.zn_60-zn.zn_pre), zn.zn_ticks60, atol=2e-5)
    near(zn.zn_tr_n_pre_turn + zn.zn_tr_n_post_turn, 20)
    near(zn.zn_tr_sum_pre_turn+zn.zn_tr_sum_post_turn, 20*zn.zn_atr_ticks)
    m = x.loc[x.series == 'ISM manufacturing']
    turns = m.dropna(subset=['week_year_end'])
    near(turns.week_to_year_end+turns.week_from_year_end, turns.week_bp)
    for r in load('i2_fragility').itertuples():
        sample = m.loc[m.release >= ('2019' if r.scope == 'All timed' else '2020')]
        a = sample.dropna(subset=[r.measure,'z'])
        for group, mask in [('signal',a.z <= -r.cutoff), ('ordinary',a.z.abs() < r.cutoff)]:
            v = a.loc[mask, r.measure]
            assert len(v) == getattr(r,group+'_n')
            assert (v.gt(0) if r.measure.startswith('zn') else v.lt(0)).sum() == getattr(r,group+'_hits')
    pairs = load('i2_matched').query('matched == True')
    assert pairs.ordinary_release.is_unique and pairs.miss_release.is_unique
    near(abs(pairs.miss_week_bp-pairs.ordinary_week_bp), pairs.gap_bp)
    assert pairs.gap_bp.le(5).all() and pairs.ordinary_z.abs().lt(1).all()
    n = load('i2_next').iloc[0]
    near(n.consensus-m.error.std(), n.unrounded_cut)
    assert n.maximum_qualifying_print <= n.unrounded_cut < n.maximum_qualifying_print + .1
    assert str(n.release_ny).startswith('2027-01-05T10:00')
    return m.reset_index(drop=True)


def thai():
    x = load('i3_events')
    assert x.release_utc.is_unique and x.release_utc.is_monotonic_increasing
    errors(x, '_bn')
    assert x.classification.eq('miss').equals((x.z <= -1) & (x.actual_bn < 0))
    assert x.classification.eq('ordinary').equals(x.z.abs() < 1)
    assert x.loc[x.first_utc.notna(),'lead_min'].between(0, 10).all()
    assert x.loc[x.spot_d1.notna(),'spot_d0'].notna().all()
    ok = x.spot_d1.notna()
    near((x.thb_d1/x.thb_start-1)*100, x.spot_d1)
    assert x.loc[ok,'after'].gt(x.loc[ok,'day']).all()
    end = pd.to_datetime(x.loc[ok, 'path_to_utc'], utc=True).dt.tz_convert('America/New_York')
    assert end.dt.hour.eq(17).all() and end.dt.strftime('%Y-%m-%d').equals(x.loc[ok,'after'])
    assert (x.loc[ok,'day'].str[:4] == x.loc[ok,'after'].str[:4]).all()
    assert (x.loc[ok,'d1_low_thb'] >= (x.thb_start+x.adverse_thb)[ok]-1e-7).all()
    assert (x.loc[ok,'d1_high_thb'] <= (x.thb_start+x.favourable_thb)[ok]+1e-7).all()
    assert pd.isna(x.iloc[-1].spot_d0) and pd.isna(x.iloc[-1].spot_d1)
    assert x.iloc[-1].day == '2026-12-25' and x.iloc[-1].classification == 'miss'
    near(x.adverse_thb/x.atr20_thb, x.adverse_atr)
    near(x.favourable_thb/x.atr20_thb, x.favourable_atr)
    near(x.loc[ok, 'spot_d1'].abs()/x.loc[ok, 'rv20_daily_pct'], x.loc[ok,'abs_end_in_daily_sigma'])
    legs = load('i3_risk_legs').groupby('release_day')
    assert legs.n.sum().eq(20).all()
    near(legs.contribution_to_atr20_thb.sum(), x.atr20_thb)
    near(((legs.log_return_sum_sq_pct2.sum()-legs.log_return_sum_pct.sum()**2/20)/19)**.5,
         x.rv20_daily_pct)
    for r in load('i3_fragility').itertuples():
        a = x.dropna(subset=[r.measure,'z'])
        for g, flag in [('miss',(a.z <= -r.cut) & (a.actual_bn < 0)),('ordinary',a.z.abs() < r.cut)]:
            v = a.loc[flag, r.measure].abs()
            assert len(v) == getattr(r, g+'_n')
            near(v.median(), getattr(r, g+'_median_abs'))
    for _, group in load('i3_transfer_events').groupby('report'):
        errors(group)
        assert group.loc[group.timed_pct.notna(), 'exclusion'].isna().all()
    return x


def exact_cash_tail(us):
    """Audit the annual shuffle with exact integer counts, independent of RNG.

    In year y allocate the observed number of declines among miss, ordinary and
    beat dates. Every such allocation of signs is equally likely. Convolve the
    yearly frequency gaps using the fixed full-sample denominators.
    """
    x = us.dropna(subset=['z','bp60'])
    m, o, down = x.z.le(-1), x.z.abs().lt(1), x.bp60.lt(0)
    M, O = int(m.sum()), int(o.sum())
    observed = int((m & down).sum())*O - int((o & down).sum())*M
    counts = Counter({0:1})
    total = 1
    for _, g in x.groupby(x.release.str[:4]):
        a, b = int(g.z.le(-1).sum()), int(g.z.abs().lt(1).sum())
        d, c = int(g.bp60.lt(0).sum()), len(g)-a-b
        local = Counter()
        for i in range(a+1):
            for j in range(b+1):
                k = d-i-j
                if 0 <= k <= c:
                    local[i*O-j*M] += math.comb(a,i)*math.comb(b,j)*math.comb(c,k)
        total *= math.comb(len(g),d)
        new = Counter()
        for prev, n in counts.items():
            for step, w in local.items():
                new[prev+step] += n*w
        counts = new
    assert sum(counts.values()) == total
    return sum(n for gap,n in counts.items() if gap >= observed)/total


def chance(jan, us, fx):
    """Independent identity-plus-random replication of the three raw tests."""
    results = load('chance')
    family = load('search_family')
    near(false_discovery_control(results.p_search, method='bh'), results.bh_q)
    assert (results.pass_10pct == (results.bh_q <= .10)).all()
    assert (results.p_search >= results.p_raw).all()
    assert (results.draws >= 10_000).all()
    near(results.search_count/(results.draws+1), results.p_search)
    near(results.raw_count/(results.draws+1), results.p_raw)
    near(family.groupby('item').statistics.sum(), results.comparisons)
    for row, d in zip(results.itertuples(), [jan,us,fx]):
        y = d[{1:'return_pct',2:'bp60',3:'spot_d1'}[row.item]]
        if row.item == 1:
            target, ref, keep = d.signal, y.notna(), y.notna()
            year = np.zeros(len(d))
        else:
            target = d.z.le(-1)
            if row.item == 3:
                target &= d.actual_bn.lt(0)
            ref, keep = d.z.abs().lt(1), y.notna() & d.z.notna()
            year = pd.to_datetime(d['release' if row.item == 2 else 'day']).dt.year.to_numpy()
        assert (sum(keep),sum(keep & target),sum(keep & ref)) == (row.eligible,row.n,row.control_n)
        rand = np.random.default_rng(row.seed).random((row.draws,len(d)))
        sample = np.flatnonzero(keep)
        # A single lexicographic sort by calendar year then rank differs from
        # the engine's per-block lookup and reconstructs the same assignment.
        order = np.argsort(year[sample]-year[sample].min()+rand[:,sample],axis=1)
        shuffled = y.to_numpy()[sample][order]
        def stat(array):
            if row.item == 3:
                return np.median(abs(array),axis=-1)
            return (array<0).mean(axis=-1)
        observed = stat(y[keep & target].to_numpy())
        benchmark = stat(y[keep & ref].to_numpy())
        near(observed,row.observed)
        near(benchmark,row.control)
        score = stat(shuffled[:,target.to_numpy()[sample]])-stat(shuffled[:,ref.to_numpy()[sample]])
        assert 1+sum(score >= observed-benchmark-1e-11) == row.raw_count
        if row.item in (1,2):
            exact = math.comb(12,7)/math.comb(25,7) if row.item == 1 else exact_cash_tail(us)
            assert abs(exact-row.p_raw) < 5*math.sqrt(exact*(1-exact)/row.draws)
            print(f'Item {row.item} raw tail QA · exact {exact:.7%} · shuffled {row.p_raw:.4%}')


def documents():
    items = json.loads((ROOT/'codex_research.json').read_text())
    fields = {'topic','headline','n','base_rate','caveat','assets','as_of','why_rejected','grade'}
    assert len(items) == 3 and all(set(r) == fields for r in items)
    assert [r['grade'] for r in items] == load('grades').grade.tolist()
    assert [r['n'] for r in items] == load('chance').n.tolist()
    text = (ROOT/'verdicts.md').read_text()
    assert '{{' not in text and '}}' not in text
    assert len(re.findall(r'!\[.+?\]\(charts/.+?\.svg\)',text)) == 3
    for filename in [*ROOT.glob('*.md'), ROOT/'code'/'README.md']:
        body = filename.read_text()
        for link in re.findall(r'\]\(([^\s)]+)\)',body):
            u = urlsplit(link)
            if u.scheme:
                assert u.scheme == 'https'
            elif u.path:
                target = (filename.parent/unquote(u.path)).resolve()
                assert target.is_relative_to(ROOT) and target.exists(), (filename,link)
    rows = [r for r in (ROOT/'completeness.md').read_text().splitlines()
            if re.search(r'\|\s*(?:done|partial|not done)\s*\|', r)]
    assert len(rows) == 21, len(rows)
    assert [(int(r.split('|')[1].strip()[0]),int(r.split('|')[2].strip()[0])) for r in rows] == [
        (i,k) for i in range(1,4) for k in range(1,8)]
    assert re.findall(r'^### (\d)\.',text,re.M) == list('1234567')*3
    for tbl in TABLES.glob('*.csv'):
        with tbl.open() as stream:
            reader = csv.reader(stream)
            header = next(reader)
            assert len(set(header)) == len(header)
            assert all(len(r) == len(header) for r in reader), tbl
    assert len(list(CHARTS.glob('*.svg'))) == 3
    for i in range(1,4):
        fig = ElementTree.parse(CHARTS/f'i{i}.svg')
        assert fig.getroot().tag.endswith('svg')
        assert not fig.findall('.//{*}script') and not fig.findall('.//{*}image')
        assert not re.search(r'\bnan\b', (CHARTS/f'i{i}.svg').read_text(), re.I)
        with (TABLES/f'i{i}_sources.csv').open() as stream:
            for source in csv.DictReader(stream):
                assert re.fullmatch('[0-9a-f]{64}', source['sha256'])
                assert urlsplit(source['url']).hostname in {
                    'api.github.com','raw.githubusercontent.com','query1.finance.yahoo.com',
                    'query2.finance.yahoo.com','data-api.ecb.europa.eu','stooq.com','www.twse.com.tw',
                    'indexes.nikkei.co.jp','www.federalreserve.gov','home.treasury.gov'}


if __name__ == '__main__':
    check_task()
    chance(india(), rates(), thai())
    if '--tables-only' not in sys.argv:
        documents()
    print('PASS · frozen brief, ledgers, controls, grids, clocks, ATR, shuffles and FDR' +
          ('' if '--tables-only' in sys.argv else ', sources, documents and SVGs'))
