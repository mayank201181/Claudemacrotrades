"""Read-only, offline release checks. Run from research/d07b in a clone with branch history."""
from collections import Counter, defaultdict
import csv
from datetime import date
from itertools import product
import json
from math import ceil, comb, fsum, isclose, prod, sqrt
from pathlib import Path
import re
from statistics import median

import numpy as np
import pandas as pd
from PIL import Image
from scipy.stats import false_discovery_control, t as student

from family import PRIMARY, SPECS, collect, freeze_index, grades, read
from inference import SAMPLES
from inputs_d07 import FREEZE, ROOT, blob, git, verify
from scorecard import percent, scorecard


def compare(a, b, label=''):
    if pd.isna(a) and pd.isna(b):
        return
    assert isclose(a, b, rel_tol=3e-7, abs_tol=3e-9), (label, a, b)


def check_stats(r, events, lag):
    """Independent pair summation, including same-day and adjacent exposures."""
    n = len(events)
    returns = [e.net for e in events]
    assert r.n == n and r.hits == sum(v > 0 for v in returns)
    if not n:
        assert not r.disjoint and all(pd.isna(getattr(r, k)) for k in ('hit_pct','mean','median','se','t','p'))
        return
    compare(r.hit_pct, r.hits*100/n)
    assert r.first == events[0].date and r.last == events[-1].date
    avg = fsum(returns)/n
    for value, reference in [(r.mean, avg), (r.median, median(returns)),
                             (r.best, max(returns)), (r.worst, min(returns)),
                             (r.avg_cost, fsum(e.cost for e in events)/n),
                             (r.gross_mean, fsum(e.gross for e in events)/n),
                             (r.gross_median, median(e.gross for e in events))]:
        compare(value, reference, r.variant)
    a = [(date.fromisoformat(e.entry).toordinal(), date.fromisoformat(e.exit).toordinal(),
          e.net - avg) for e in events]
    L = max(lag, max(b - t for t,b,_ in a))
    assert r.lag_days == L
    count, last = 0, -1
    for t, b, _ in sorted(a, key=lambda it: it[1]):
        if t > last:
            last = b
            count += 1
    assert r.disjoint == count
    if n < 2 or max(returns) == min(returns):
        assert all(pd.isna(v) for v in (r.t, r.se, r.p))
        return
    total = fsum(u*u for _,_,u in a)
    # Sorted entry times permit a banded sum without the estimator's matrix product.
    a.sort()
    for i,(t,_,u) in enumerate(a):
        for j in range(i+1, n):
            h = a[j][0] - t
            if h > L:
                break
            total += 2*u*a[j][2]*(L+1-h)/(L+1)
    se = sqrt(max(total, 0.)/(n*(n-1)))
    compare(r.se, se)
    compare(r.t, avg/se, r.variant)
    compare(r.p, student.cdf(-avg/se, n-1))


def strata(e):
    yield 'decade', e.date[:3] + '0s'
    yield 'w', 'unknown' if pd.isna(e.w) else ('up' if e.w > 0 else 'flat_or_down')
    for key in ('ma50', 'ma200'):
        value = getattr(e, key)
        yield key, 'unknown' if pd.isna(value) else ('above' if value else 'at_or_below')
    states = {(1,1): 'above_both', (0,0): 'below_both', (1,0): 'above_50_only', (0,1): 'above_200_only'}
    yield 'trend', states.get((e.ma50, e.ma200), 'unknown')


def check_draws(r, rows, cells, kind):
    get = lambda key: getattr(r, kind + '_' + key)
    calendar = kind == 'matched'
    def group(e):
        dt = date.fromisoformat(e.date)
        return (e.stratum, dt.month, dt.weekday()) if calendar else (e.stratum,)
    expected = Counter(map(group, rows))
    assert len(expected) == len(cells)
    for c in cells:
        key = (c.stratum, c.month, c.weekday) if calendar else (c.stratum,)
        assert expected.pop(key) == c.events
        assert c.pool == c.non_events + (0 if calendar else c.events)
        assert c.replacement == (calendar and 0 < c.pool < c.events)
    assert get('min_pool') == min((c.non_events for c in cells), default=0)
    assert get('missing_cells') == sum(c.non_events == 0 for c in cells)
    assert get('short_cells') == sum(c.replacement for c in cells)
    if not rows or get('missing_cells'):
        assert not get('draws') and pd.isna(get('p')) and pd.isna(get('rank'))
        return
    assert get('draws') == 1000 and 0 <= get('below') <= get('below')+get('tied') <= 1000
    compare(get('p'), (1001-get('below'))/1001)
    compare(get('rank'), (get('below')+.5*get('tied'))/10)
    assert get('q05') <= get('q95')


def audit_item(item, audit):
    ev, s, checks = (read(item, name) for name in ('events','summary','robustness'))
    cells = pd.read_csv(ROOT / item / 'cells.csv', dtype={'stratum': str})
    ev.stratum = ev.stratum.astype(str)
    assert len(s) == 4*len(SPECS[item])
    assert not ev.duplicated(['variant','date']).any()
    assert set(ev.variant) <= SPECS[item]
    assert set(zip(s.variant, s['sample'])) == set(product(SPECS[item], SAMPLES))
    assert ev.cost.ge(0).all() and ev.direction.isin([1,-1]).all()
    assert ev.entry.le(ev.exit).all() and ev.exit.le('2026-12-18').all()
    np.testing.assert_allclose(ev.direction*ev.gross - ev.cost, ev.net, atol=1e-8, rtol=1e-8)
    windows, controls = defaultdict(list), defaultdict(list)
    robust = {(r.variant, r.sample, r.split, r.bucket):r for r in checks.itertuples()}
    assert len(robust) == len(checks)
    for e in ev.sort_values('date').itertuples():
        assert (e.era == 'pre') == (e.sample == 'pre')
        windows[e.variant,e.sample].append(e)
        if e.era == 'main':
            windows[e.variant,'main'].append(e)
    for c in cells.itertuples():
        controls[c.variant,c.sample,c.null].append(c)
    for r in s.itertuples():
        rows = windows[r.variant,r.sample]
        full = windows[r.variant,'main']
        num = ceil(len(full)*.30)
        if r.sample == 'holdout':
            assert rows == full[len(full)-num:]
        if r.sample == 'is':
            assert rows == full[:len(full)-num]
        lag = {'i01':7, 'i02':35, 'i03':60, 'i04':100 if r.variant.endswith('h60') else 35,
               'i05':7, 'i06':45}[item]
        check_stats(r, rows, lag)
        for kind in ('matched','shuffle'):
            group = controls.pop((r.variant, r.sample, kind), [])
            check_draws(r, rows, group, kind)
            if r.variant == PRIMARY[item] and r.sample == 'holdout':
                record = audit.loc[item,kind]
                sizes = [int(c.pool)**int(c.events) if c.replacement else comb(c.pool,c.events) for c in group]
                assert int(record.possible) == prod(sizes)
                assert record.variant == r.variant and record.n == len(rows)
                compare(record.net_mean_pct, r.mean)
                compare(record.mc_p, getattr(r, kind+'_p'))
                assert record.resolved and record.mc_pass == record.finite_pool_pass == (record.p_upper <= .05)
                assert 0 <= record.p_lower <= record.p_upper <= 1
                if record.exact:
                    compare(int(record.at_least)/int(record.possible), record.p_lower)
                    assert record.p_lower == record.p_upper
        if not rows:
            continue
        best = max(rows, key=lambda e: e.net)
        other = [e for e in rows if e is not best]
        drop = robust.pop((r.variant,r.sample,'drop_best','remaining'))
        assert drop.dropped == best.date
        check_stats(drop, other, lag)
        groups = defaultdict(list)
        for e in rows:
            for pair in strata(e):
                groups[pair].append(e)
        for pair, sub in groups.items():
            check_stats(robust.pop((r.variant,r.sample,*pair)), sub, lag)
    assert not robust and not controls
    return np.array([len(ev), len(s), len(checks), len(cells)])


def same(x, y):
    pd.testing.assert_frame_equal(x, y, check_dtype=False, check_exact=False, rtol=1e-9, atol=1e-10)


def publication(family, grade):
    report = Path('verdicts.md').read_text()
    intro = report.split('\n')
    assert intro[0].startswith('| Item | Grade | Holdout') and intro[7].startswith('| [6')
    assert len(re.findall(r'^## [1-6] · ', report, re.M)) == 6
    assert report.count('](charts/') == 6
    digest = json.loads(Path('codex_research.json').read_text())
    assert len(digest) == 6 and len({d['topic'] for d in digest}) == 6
    for n, (item, key) in enumerate(PRIMARY.items(), 1):
        g = grade.loc[grade.item == item].iloc[0]
        h, = family[family.variant == key].itertuples()
        assert scorecard(item) in report
        places = 3 if n <= 2 else 2
        row = [s.strip() for s in intro[n+1].split('|')[1:-1]]
        assert len(row) == 7 and row[1] == f'**{g.grade}**'
        assert row[2] == f'{h.hits}/{h.n} · {percent(h.mean, places)}'
        assert row[3] == f'{h.matched_rank:.1f} / {h.shuffle_rank:.1f}'
        assert row[4].strip('*').startswith('Yes' if h.bh10 else 'No')
        assert abs(float(row[4].strip('*').split()[-1])-h.q) < .000501
        d = digest[n-1]
        assert set(d) == {'topic','headline','n','caveat','assets','as_of','grade'}
        assert d['as_of'] == '2026-12-18' and d['grade'] == g.grade and type(d['n']) is int and d['n'] == h.n
        assert isinstance(d['assets'], list) and d['assets'] and all(isinstance(v,str) for v in d['assets'])
        assert f'{h.hits}/{h.n}' in d['headline'] and d['caveat']
        assert (percent(h.mean,places) in d['headline'] if n!=2 else f'{abs(h.mean*100):.1f} bp' in d['headline'])
    charts = list(Path('charts').glob('*.png'))
    assert len(charts) == 6
    for path in charts:
        assert f']({path})' in report
        with Image.open(path) as chart:
            assert chart.width >= 1400 and chart.height >= 700
            chart.verify()
    for md in ROOT.rglob('*.md'):
        for link in re.findall(r'\]\(([^)]+)\)', md.read_text()):
            if link.startswith(('https://','http://','#')):
                continue
            assert not link.startswith('/') and (md.parent/link.split('#')[0]).exists(), (md,link)
    for path in ROOT.rglob('*.csv'):
        with path.open(newline='',encoding='utf-8-sig') as f:
            entries = csv.reader(f,strict=True)
            cols = next(entries)
            assert len(set(cols)) == len(cols) and all(len(row)==len(cols) for row in entries), path


def main():
    verify()
    same(pd.read_csv('freeze.csv'), freeze_index())
    previous = git('rev-parse', FREEZE+'^').decode().strip()
    review = pd.read_csv('prior_research.csv')
    for item in PRIMARY:
        name = item + '/prior_research.csv'
        assert blob(previous, 'research/d07b/'+name) == Path(name).read_bytes()
        prior = read(item, 'prior_research')
        same(review[review.item.eq(int(item[1:]))].drop(columns='item').reset_index(drop=True), prior)
        assert prior.notna().all().all() and prior.URL.str.contains('github').any()
    panels = pd.read_csv('code/panels.csv')
    receipts = pd.read_csv('code/market_sources.csv')
    assert len(panels)==15 and len(receipts)==125
    assert receipts.sha256.str.fullmatch('[0-9a-f]{64}').all()
    assert pd.to_datetime(receipts.fetched_utc, utc=True, format='mixed').min() > pd.Timestamp('2026-12-21T03:09:11Z')
    f = pd.read_csv('variants.csv')
    same(f, collect())
    raw_p = np.where((f.n>=3) & f.t.notna(), student.cdf(-f.t, f.n-1), 1.)
    np.testing.assert_allclose(raw_p, f.p_for_bh, atol=1e-10)
    adj = false_discovery_control(raw_p, method='bh')
    np.testing.assert_allclose(adj, f.q, atol=1e-10)
    assert np.array_equal(adj <= .10, f.bh10)
    g = pd.read_csv('grades.csv', keep_default_na=False)
    same(g, grades(f))
    audit = pd.read_csv('null_audit.csv',dtype={'possible':str}).set_index(['item','null'],verify_integrity=True)
    assert len(audit) == 12
    tally = sum(audit_item(item,audit) for item in PRIMARY)
    publication(f,g)
    print(f'Checked {len(review)} prior works, {len(f)} variants, {int(f.bh10.sum())} global BH passes')
    print('Validated %d event rows, %d summaries, %d robustness rows and %d placebo cells' % tuple(tally))
    print('All 12 primary placebo decisions confirmed. Report, digest, figures and local links verified.')


if __name__ == '__main__':
    main()
