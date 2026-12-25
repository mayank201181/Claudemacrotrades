"""Cross-lead audit of the checked-in evidence. No download, D07b import or cache."""
from datetime import date
import gzip
import json
import re

import numpy as np
import pandas as pd
from PIL import Image
from scipy.stats import false_discovery_control, t

from pins import ROOT, REPO, verify

LEADS = {'uk': ('eurgbp_up', 'EURGBP', 7), 'gold': ('gold_up63', 'Gold', 60),
         'korea': ('i04_k10_h60', 'KOSPI', 100)}
BLOCKS = ('uk', 'controls', 'g10', 'gold', 'korea')


def read(path):
    return pd.read_csv(ROOT/path, float_precision='round_trip')


def close(left, right):
    np.testing.assert_allclose(left, right, rtol=1e-8, atol=2e-10, equal_nan=True)


def family():
    x = read('variants.csv.gz')
    y = read('counts.csv').set_index('block')
    assert set(x.block) == set(BLOCKS)
    assert x.variant.is_unique and x.primary.sum() == 3
    assert not (x.primary & x.neighbor).any()
    allp = np.ones(len(x))
    usable = x.n.ge(3) & np.isfinite(x.t)
    allp[usable] = t.cdf(-x.loc[usable, 't'], x.loc[usable, 'n'] - 1)
    close(allp, x.p_for_bh)
    close(false_discovery_control(allp), x.q)
    close(false_discovery_control(allp, method='by'), x.q_by)
    close(false_discovery_control(allp[usable]), x.q_if_testable_only[usable])
    assert x.loc[~usable, 'q_if_testable_only'].isna().all()
    assert (x.bh10 == x.q.le(.10)).all()
    assert set(read('bh10.csv').variant) == set(x.loc[x.bh10, 'variant'])
    for block in [*BLOCKS, 'all']:
        b = x if block == 'all' else x[x.block.eq(block)]
        if block != 'all':
            raw = read(block + '/variants.csv.gz').set_index('variant')
            by_id = b.set_index('variant')
            assert len(raw) == len(b) and set(raw.index) == set(by_id.index)
            for col in set(by_id) - {'block','q','bh10','q_by','q_if_testable_only'}:
                pd.testing.assert_series_equal(raw.loc[by_id.index, col], by_id[col],
                                               check_dtype=False, rtol=1e-9, atol=2e-10)
        check = y.loc[block]
        passes = b.n.ge(3) & b.t.notna()
        assert check.registered == len(b) and check.tested == passes.sum()
        assert check.assigned_one == len(b) - passes.sum()
        assert check.positive == (passes & b['mean'].gt(0)).sum()
        assert check.bh10 == b.bh10.sum() and check.by10 == b.q_by.le(.10).sum()
        assert check.testable_bh10 == b.q_if_testable_only.le(.10).sum()
    print(f'Joint adjustment reproduced independently. {len(x):,} directions, {x.bh10.sum()} pass BH.')
    return x


def primary_returns(block, key):
    if block == 'uk':
        e = read('uk/events.csv')
        assert e.variant.eq(key).all() and e.revision_pp.gt(0).all()
        net = 100 * (e.spot - e.end_mark - 1.2e-4) / e.spot
    elif block == 'gold':
        s = read('gold/windows.csv.gz')
        e = s[s['shift'].eq(0) & s.horizon.eq('jan_end') & s.bp63.gt(0)]
        assert e.rate_date.lt(e.entry).all()
        net = 100 * (e.final - e.initial - .4828) / e.initial
    else:
        s = read('korea/events.csv.gz')
        e = s[s.variant.eq(key) & s.era.eq('main')]
        assert e.age.eq(10).all() and e.weak.all() and e.date.eq(e.entry).all()
        net = 100 * (e.exit_level / e.entry_level - 1) - .02
    close(net, e.net)
    assert e.entry.is_monotonic_increasing and e.entry.is_unique
    return e[['entry','exit','net']].reset_index(drop=True)


def grades(x):
    grades = read('grades.csv').set_index('block')
    assert set(grades.index) == set(LEADS)
    f = read('selection/summary.csv')
    scans = f[f['mode'].eq('wild_july') & f.benchmark.eq('scan_best')].set_index('name')
    for block, (key, scan, lag) in LEADS.items():
        a = grades.loc[block]
        h = x[x.primary & x.block.eq(block)].iloc[0]
        assert h.variant == key == a.variant and a.prior_grade == 'B'
        e = primary_returns(block, key)
        cut = 7*len(e)//10
        held = e.iloc[cut:]
        vals = held.net.to_numpy()
        assert len(held) == a.held_n == h.n and (vals > 0).sum() == a.hits == h.hits
        close([e.net.iloc[:cut].mean(), vals.mean(), np.median(vals)],
              [a.training_mean, a['mean'], a['median']])
        close([e.net.sort_values().iloc[:-1].mean(), np.sort(vals)[:-1].mean()],
              [a.main_ex_best, a.held_ex_best])
        starts = [date.fromisoformat(s) for s in held.entry]
        exits = [date.fromisoformat(s) for s in held.exit]
        last, n_disjoint = date.min, 0
        for end, start in sorted(zip(exits, starts)):
            if start > last:
                last = end
                n_disjoint += 1
        assert n_disjoint == a.disjoint
        span = max([lag] + [(end - start).days for start, end in zip(starts, exits)])
        u = vals - vals.mean()
        meat = sum(ui*uj*max(0, 1-abs((i-j).days)/(1+span))
                   for i, ui in zip(starts, u) for j, uj in zip(starts, u))
        se = np.sqrt(meat / (len(u)*(len(u)-1)))
        close([se, vals.mean()/se, t.sf(vals.mean()/se, len(vals)-1)],
              [h.se, h.t, a.p])
        close([a.q, a.q_by, a.q_if_testable_only], [h.q, h.q_by, h.q_if_testable_only])
        s = read(block + ('/summary.csv' if block == 'uk' else '/primary.csv'))
        s = s[s.variant.eq(key)].set_index('sample')
        ref = s.loc['holdout']
        for prefix, p in [('matched', a.matched_p), ('shuffle', a.shuffled_p)]:
            assert ref[prefix+'_draws'] == 1000 and ref[prefix+'_missing_cells'] == 0
            close((1001-ref[prefix+'_below'])/1001, p)
        r = read(block + ('/robustness.csv' if block == 'uk' else '/robustness.csv.gz'))
        groups = r[r.variant.eq(key) & r['sample'].eq('main') & r.split.ne('drop_best')
                   & r.bucket.ne('unknown') & r.n.ge(3)]
        robust = min(a.training_mean, a.main_ex_best, a.held_ex_best, groups['mean'].min()) > 0
        robust &= a.disjoint >= 3
        if block != 'gold' and s.at['pre','n'] >= 3:
            robust &= s.at['pre','mean'] > 0
        assert robust == a.robustness
        gates = (len(held) >= 3 and min(a['mean'], a['median']) > 0,
                 len(held) >= 3 and max(a.matched_p, a.shuffled_p) <= .05, a.q <= .1)
        assert gates == (a.H, a.N, a.F)
        if all(gates) and robust:
            grade = 'A'
        elif sum(gates) >= 2:
            grade = 'B'
        elif not any(gates) and len(held) >= 3 and vals.mean() <= 0:
            grade = 'D'
        else:
            grade = 'C'
        assert grade == a.grade
        assert a.scan_label == scan and scans.at[scan, 'trials'] == 1000
        close([a.scan_rank_pct, a.scan_p], [scans.at[scan, 'rank_pct'], scans.at[scan, 'p']])
        near = x[x.block.eq(block) & x.neighbor]
        eligible = near[near.n.ge(3)]
        assert len(near) == a.neighbors and len(eligible) == a.eligible
        assert (eligible['mean'] > 0).sum() == a.positive
        close(100*a.positive/a.eligible, a.plateau_pct)
        print(f'{key} verified. {a.hits}/{a.held_n}, net {a["mean"]:+.4f}%, q {a.q:.5f}, grade {grade}')
    return grades


def stability(x):
    q = read('neighbors.csv.gz')
    table = read('overlap.csv').set_index('block')
    base = x[x.neighbor & (x.n >= 3)].set_index('variant')
    assert q.variant.is_unique and set(q.variant) == set(base.index)
    close(q['mean'], base.loc[q.variant, 'mean'])
    for block in LEADS:
        z = q[q.block == block]
        row = table.loc[block]
        events = [set(m.split('|')) for m in z.units]
        assert list(map(len, events)) == z.n.tolist()
        assert len(set.union(*events)) == row.union
        assert len(set.intersection(*events)) == row.overlap_all
        assert row.unique_subsets == z.units.nunique()
        assert z.held_ex_best.gt(0).sum() == row.after_drop
        path = {'uk':'uk/variants.csv.gz','gold':'gold/variants.csv.gz',
                'korea':'korea/neighborhood.csv.gz'}[block]
        a = read(path).set_index('variant').loc[z.variant]
        units, after = {'uk': ('held_dates','ex_best'), 'gold': ('held_years','drop_best'),
                        'korea': ('origins','mean_drop_best')}[block]
        assert list(a[units].str.replace(' ', '|', regex=False)) == z.units.tolist()
        close(z.held_ex_best, a[after])


def india():
    d = read('korea/india_reports.csv.gz').set_index('date')
    assert d.index.is_unique and d.index.is_monotonic_increasing
    assert d.index[0] == '2003-01-01' and d.older_total.last_valid_index() == '2026-02-27'
    assert d.unsplit.count() == 1714 and d.secondary.count() == 3914
    assert d.difference.dropna().size == 520 and d.difference.dropna().eq(0).all()
    close(d.older_total, d.unsplit.fillna(d.subtotal))
    close(d.equity_inr, d.existing_total.fillna(d.older_total))
    assert (d.secondary + d.primary_other - d.subtotal).abs().max() < .10001
    sources = read('korea/india_sources.csv').set_index('file')
    assert sources.at['nsdl.parquet','bytes'] == 585025
    assert sources.at['nsdl.parquet','sha256'] == '1474bec781c6223ad1be21df9d5d1edfb90323d69ccba4ec8bd09fd49f686266'



def snapshot():
    """Check the dated prices and release vintages in the decision table."""
    cal = read('uk/calendar.csv').iloc[0]
    receipts = read('sources/checks.csv').set_index('file')
    te = receipts.loc['te_updated.json']
    assert cal.te_recheck_commit in te.url and te.http_status == 200
    assert te.fetched_utc == cal.last_check_utc and len(te.sha256) == 64
    for feed in ['myfx','fxstreet']:
        assert receipts.at[feed+'_now.json','sha256'] == receipts.at[feed+'_final.json','sha256']
    assert pd.Timestamp(cal.te_updated_utc) < pd.Timestamp(cal.te_recheck_utc)
    assert pd.Timestamp(cal.te_recheck_utc) < pd.Timestamp(cal.last_check_utc) < pd.Timestamp(cal.release_utc)
    release = pd.Timestamp(cal.release_utc)
    assert (release + pd.Timedelta(minutes=30)).tz_convert('Asia/Singapore').strftime('%F %H:%M') == '2026-12-22 15:30'
    close([cal.q3_consensus_qoq,cal.mfb_recheck_qoq,cal.q3_first_qoq,cal.q2_final_qoq,
           cal.current_account_gbp_bn,cal.investment_qoq,cal.borrowing_ex_banks_gbp_bn],
          [.7,.7,.7,.5,-20.1,.4,10.9])
    current = read('uk/state.csv').set_index('asset')
    assert current.loc['EURGBP','stale_days'] == 0
    now = read('gold/current.csv').iloc[0]
    assert current.at['EURGBP','date'] == now.pre == now.same_real_date == '2026-12-18'
    assert now.entry == '2026-12-21' and now.expiry == '2027-01-29'
    close(100*(now.same_real_pct - now.same_real63_base), now.same_real63_bp)
    close(100*(now.same_real_pct - now.same_real21_base), now.same_real21_bp)
    assert now.same_real63_bp > 0 and now.same_real21_bp < 0
    k = read('korea/state.csv')
    assert k.date.is_monotonic_increasing and k.date.is_unique and len(k) == 12
    assert k.date.iloc[-1] == now.entry and k.price.notna().all()
    assert k.pre.iloc[1:].tolist() == k.date.iloc[:-1].tolist()
    close(k.prior.iloc[1:], k.price.iloc[:-1])
    for window in (50,200):
        close(k[f'avg{window}'].iloc[1:], k[f'ma{window}_today'].iloc[:-1])
    assert k.weak.equals(k.prior.le(k.avg50) & k.prior.le(k.avg200))
    close(k.low_close, k.price.cummin())
    close(k.net_since_start_tn,k.flow.cumsum(skipna=False)/10000)
    close(k.turnover_tn, k.turnover.cumsum(skipna=False))
    close(k.share_sold_pct, -100*k.net_since_start_tn / k.turnover_tn)
    close(k.last2.iloc[1:],-k.flow.rolling(2).sum().iloc[1:])
    close(k.prev2.iloc[3:],k.last2.shift(2).iloc[3:])
    assert k.trigger.equals(k.age.eq(10) & k.weak)
    signal = k.loc[k.trigger].iloc[0]
    assert signal.date == '2026-12-17' and signal.last2 < signal.prev2
    assert k.flow.lt(0).all() and k.age.tolist() == list(range(1,13))
    assert k.trigger.sum() == 1
    last = k.iloc[-1]
    close([last.flow/10, last.last2/10, last.net_since_start_tn, last.turnover],
          [-426.834, 694.344, -12.61044, 14.524559])
    korea = read('korea/sources.csv').set_index('file')
    for name, stamp in [('krx_close_21.csv', '07:05:24'), ('krx_check_foreign_flow.csv', '07:06:04')]:
        receipt = korea.loc[name]
        assert receipt.source_utc == f'2026-12-21T{stamp}Z' and receipt.status == 200
        assert pd.Timestamp(receipt.source_utc) < pd.Timestamp(receipt.fetch_utc)
        assert len(receipt.sha256) == 64
    close(k.sessions,np.arange(-9,3))
    close(k.gross_from_signal.iloc[-3:],100*(k.price.iloc[-3:]/signal.price - 1))
    marks = read('korea/option_marks.csv')
    close(marks.spot, k.price.iloc[-3:])
    assert list(marks.vol_day) == list(k.date.iloc[-4:-1])
    text = (ROOT/'verdicts.md').read_text()
    assert f"{current.at['EURGBP','level']:.5f}" in text
    assert f'{now.level:,.2f}' in text and f'{now.same_real_pct:.2f}%' in text
    assert f'{k.price.iloc[-1]:,.2f}' in text and f'{signal.price:,.2f}' in text
    for label in [f'{-last.flow/10:,.2f}bn', f'{last.last2/10:,.2f}bn',
                  f'{-last.net_since_start_tn:,.2f}tn', '07:05 UTC', '424.19bn', '07:06 UTC']:
        assert label in text, label
    print('Verified UK release and forecasts, prior gold signal, KRX state, clocks and marks.')


def publish_check(g):
    doc = (ROOT/'verdicts.md').read_text()
    rows = doc.splitlines()
    assert rows[0].startswith('|') and 'Lead' in rows[0] and 'Plateau' in rows[0]
    assert rows[1].startswith('|') and all(s.startswith('|') for s in rows[2:5])
    digest = json.loads((ROOT/'codex_research.json').read_text())
    assert len(digest) == len(g) == 3
    states = {'uk': read('uk/state.csv').date.iat[0], 'gold': read('gold/current.csv').pre.iat[0],
              'korea': read('korea/state.csv').date.iloc[-1]}
    symbols = {'uk': 'EURGBP', 'gold': 'Gold', 'korea': 'KOSPI'}
    for block, symbol in symbols.items():
        obj, = [v for v in digest if symbol in v['assets']]
        assert set(obj) == {'topic','headline','n','caveat','assets','as_of','grade'}
        assert all(obj[k] for k in obj) and obj['n'] == g.at[block, 'held_n']
        assert obj['as_of'] == states[block] and obj['grade'] == g.at[block,'grade']
        row, = [s for s in rows[2:5] if symbol.casefold() in s.casefold()]
        assert f"| B | {obj['grade']} |" in row and f"{g.at[block,'scan_rank_pct']:.1f}" in row
        assert f"{g.at[block,'positive']}/{g.at[block,'eligible']}" in row
        assert f"{g.at[block,'hits']}/{g.at[block,'held_n']}" in row
    for p in ROOT.rglob('*'):
        if not p.is_file():
            continue
        assert not p.is_symlink()
        if p.suffix == '.md':
            for table in re.findall(r'(?:^\|.*\n){2,}', p.read_text(), flags=re.MULTILINE):
                assert len({row.count('|') for row in table.splitlines()}) == 1, p
            for link in re.findall(r'\]\(([^) #]+)', p.read_text()):
                if link.startswith('https://'):
                    continue
                target = (p.parent/link).resolve()
                assert target.is_relative_to(REPO) and target.exists(), (p, link)
        elif p.suffix == '.png':
            assert p.parent == ROOT/'charts'
            with Image.open(p) as im:
                assert im.format == 'PNG' and min(im.size) >= 560
                im.verify()
        elif p.suffix == '.gz':
            assert p.name.endswith('.csv.gz')
            with gzip.open(p, 'rt') as handle:
                assert sum(1 for _ in handle) > 0
        elif p.suffix == '.csv':
            assert p.stat().st_size < 100_000
        elif p.suffix in ('.py','.sh'):
            assert p.is_relative_to(ROOT/'code')
    assert '## Sources wanted' in doc
    assert all(tag in doc for tag in ('EURGBP','KOSPI','Gold'))
    print('Verified three digest records, report table, local links, PNGs and compressed ledgers.')


if __name__ == '__main__':
    verify()
    ledger = family()
    results = grades(ledger)
    stability(ledger)
    india()
    snapshot()
    publish_check(results)
