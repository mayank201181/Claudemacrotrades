"""Cross-foot the rendered scan and frozen ledgers. No downloads or writes."""
import csv
from hashlib import sha256
import json
from pathlib import Path
import re
from subprocess import check_output
from urllib.parse import unquote, urlparse

import numpy as np
import pandas as pd
from PIL import Image

ROOT = Path.cwd()
CODE = Path('code')
END = '2026-12-18'
TASK = '61acde6ad136f6f446afb963d5ce5b75d40f10f0:astra_tasks/D05_daily_2026-12-19.md'
TASK_SHA = '545880f7e19022e6b8bc5efaac16f842d650d056009696cb86be2eb861210c81'
SECTIONS = ['holiday', 'boj', 'bot', 'pce', 'exports', 'cpi', 'funding', 'gaps']


def read(base):
    return pd.read_csv(CODE / (base + '.csv'))


def documents():
    scan = Path('stands_out.md').read_text()
    leads = re.findall(r'^\d+\. (.+)$', scan.split('\n## ')[0], flags=re.M)
    digest = json.loads(Path('codex_research.json').read_text())
    assert len(leads) == len(digest) == len({d['topic'] for d in digest}) == 8
    assert [d['n'] for d in digest] == [13, 119, 6, 18, 147, 8, 21, 46]
    for lead, row in zip(leads, digest, strict=True):
        assert set(row) == set('topic headline n caveat assets as_of'.split())
        assert row['headline'] in lead and row['caveat'] in lead and f"(n={row['n']})" in lead
        assert type(row['n']) is int and row['as_of'] == END
        assert row['assets'] and len(set(row['assets'])) == len(row['assets'])
    parts = scan.split('\n## ')
    assert len(parts) == 10 and parts[-1].startswith('Sources wanted')
    for n, tag in enumerate(SECTIONS, 1):
        body = parts[n]
        assert body.startswith(str(n) + '.') and '\n|---' in body and 'code/pre_event.md#' in body
        assert body.count('![') == 1 and f'(charts/{tag}.png)' in body
        with Image.open(f'charts/{tag}.png') as image:
            assert image.width >= 1600 and image.height >= 700
            image.verify()
    assert len(list(Path('charts').glob('*.png'))) == 8
    for p in [Path('stands_out.md'), *CODE.glob('*.md')]:
        start = None
        for line in p.read_text().splitlines():
            if line.startswith('|'):
                if start is None:
                    start = line.count('|')
                assert line.endswith('|') and start == line.count('|'), (p, line)
            else:
                start = None
        for raw in re.findall(r'\]\(([^)\s]+)\)', p.read_text()):
            url = urlparse(raw)
            if url.scheme:
                assert url.scheme == 'https' and url.hostname and not url.username, raw
                continue
            dest = (p.parent / unquote(url.path) if url.path else p).resolve()
            assert dest.is_relative_to(ROOT) and dest.is_file(), (p, raw)
            if url.fragment:
                heads = re.findall(r'^#+ (.*)$', dest.read_text(), re.M)
                assert url.fragment in [h.lower().replace(' ', '-') for h in heads], raw
    print('Eight ranked leads agree with JSON, eight tables and charts rendered, local links resolve.')


def controls():
    for path in CODE.glob('*.csv'):
        with path.open(newline='') as f:
            it = csv.reader(f, strict=True)
            cols = next(it)
            assert len(set(cols)) == len(cols)
            assert all(len(row) == len(cols) for row in it), path
        d = pd.read_csv(path)
        if 'pre' in d:
            assert d.pre.max() <= END and d.pre.notna().all(), path
            for name in ['released', 'ydate']:
                if name in d:
                    q = d[d[name].notna()]
                    assert (q[name] <= q.pre).all(), (path, name)
            if 'report' in d:
                q = d[d.report.notna()]
                assert (q.report <= q.released).all(), path
        if path.name.endswith('_splits.csv'):
            assert d.n.eq(d.up + d.down + d.flat).all() and d.n.ge(0).all(), path
            features = d['feature' if 'feature' in d else 'split']
            assert set('w m zw zm ma50 ma200 y5 y21 rv net pctile change'.split()) <= set(features)
        if path.name.endswith('_nearest.csv'):
            group = [c for c in ['asset', 'state_series', 'neighbour_pool', 'sample'] if c in d]
            for name, sub in d[d['rank'] > 0].groupby(group):
                assert sub.distance.is_monotonic_increasing and sub.blocks.ge(3).all(), (path, name)
                assert sub['rank'].tolist() == list(range(1, len(sub) + 1)), (path, name)
                assert 5 <= len(sub) <= 10 or (path.name == 'gaps_nearest.csv' and len(sub) == 4)
    print('Event clocks, counts, split coverage and nearest distances checked.')


def holidays():
    d = read('holiday_windows')
    assert len(d) == 297 and d.groupby('asset').dec_year.nunique().eq(27).all()
    live = d[d.dec_year == 2026]
    assert len(live) == 11 and live.pre.eq(END).all() and live[['j1', 'j10']].isna().all().all()
    h = d[d.dec_year < 2026]
    assert h.j10_sessions.sub(h.j1_sessions).eq(9).all()
    for x, start, end, ret in [(d, 'mtd_start_level', 'mtd_end_level', 'mtd'),
                               (h, 'level', 'j1_level', 'j1'), (h, 'level', 'j10_level', 'j10')]:
        diff = np.where(x.asset == 'US10Y', x[end] - x[start], x[end] / x[start] - 1)
        np.testing.assert_allclose(100 * diff, x[ret], atol=1e-5)
    k = h[(h.asset == 'USDKRW') & (h.ma200 == 0)]
    g = h[(h.asset == 'Gold') & (h.ma50 == 0)]
    assert len(k) == 13 and (k.j1 < 0).all() and (k.ma50 == 1).sum() == 3
    assert len(g) == 11 and (g.j10 > 0).all()
    paths = read('holiday_paths')
    a = paths[(paths.asset == 'USDKRW') & (paths.ma200 == 0)]
    assert (a.to30_pct < 0).sum() == 12 and round(a.to30_pct.median(), 2) == -.99
    assert (a.krw_less_peers_pp > 0).sum() == 11 and round(a.adverse_pct.max(), 2) == .30
    refs = read('holiday_checks')
    feb = refs[(refs.asset == 'Gold') & refs.primary_below_50.eq(True)].j10.dropna()
    assert len(feb) == 9 and feb.gt(0).all()
    clocks = read('krw_clocks')
    assert (clocks.loc[clocks.ma200 == 0, 'ecb_to30_pct'] < 0).sum() == 12
    local = clocks[clocks.seoul_above_200 == 0]
    assert len(local) == 9 and (local.seoul_to30_pct < 0).all()
    rx = read('krw_reactions')
    b = rx[(rx.event == 'exports') & rx.surprise.gt(0)].dropna(subset=['d5'])
    assert b.groupby(b.w > 0).d5.median().round(2).tolist() == [.34, -.70]
    print('286 completed holiday windows plus 11 provisional setups, risk paths and cross-checks agree.')


def policy():
    bo = read('boj_events')
    h = bo[bo.date < END]
    assert len(h) == 9 and h.mof_bought_jpy_after_d0_to_d20.eq('no').all()
    assert h.distance.is_monotonic_increasing and (h.pre < h.date).all()
    assert bo.loc[bo.date == END, ['d5', 'd10', 'd20']].isna().all().all()
    for mask, lower in [(h.d0 > 0, 2), (h.y5 > 0, 5), (h.lag_y5 > 0, 4)]:
        assert mask.sum() == 6 and (h.loc[mask, 'd5'] < 0).sum() == lower
    for j in [5, 10, 20]:
        np.testing.assert_allclose(100 * (h[f'd{j}_close'] / h.d0_close - 1), h[f'd{j}'], atol=1e-7)
    t = read('bot_events')
    assert t.date.nunique() == len(t) == 126 and t.expect.count() == 117 and t.poll_median.count() == 13
    for asset in ['USDTHB', 'SET']:
        assert (t[asset+'_pre'] < t[asset+'_day0']).all()
        assert (t[asset+'_day0'] < t[asset+'_end1']).all() and (t[asset+'_end1'] < t[asset+'_end5']).all()
        f = 100 * ((1+t[asset+'_d5']/100)/(1+t[asset+'_d0']/100) - 1)
        np.testing.assert_allclose(f, t[asset+'_follow5'], atol=1e-6)
    cuts = t[t.decision_bp < 0]
    surprise, expected = cuts[cuts.gap_bp < 0], cuts[cuts.gap_bp == 0]
    assert (len(surprise), len(expected)) == (10, 8)
    assert (sum(surprise.SET_follow5 < 0), sum(expected.SET_follow5 < 0)) == (9, 2)
    assert pd.concat([surprise, expected]).poll_median.count() == 3
    print('BoJ follow-through and intervention coverage, plus 126 BoT decisions and separate D0 bases checked.')


def macro():
    p = read('pce_events')
    assert len(p) == p.release_date.nunique() == 177 and (p.surprise != 0).sum() == 71
    stats = read('pce_splits')
    v = stats.dropna(subset=['c03_published'])
    assert len(v) == 6
    np.testing.assert_allclose(v.c03_published, v.slope_1sd, atol=1e-7)
    pool = stats[stats.split == 'Pooled'].set_index('asset')
    for asset, r in pool.iterrows():
        assert (p[asset+'_pre'] < p.release_date).all() and (p[asset+'_end'] >= p.release_date).all()
        assert np.isclose(p[asset].cov(p.z) / p.z.var(), r.slope_1sd)
    joint = p[p.y5_bp.gt(0) & p.cpi_surprise.eq(0)]
    assert len(joint) == 32 and joint.surprise.gt(0).sum() == 3
    x = p.dropna(subset=['bridge_fit'])
    assert len(x) == 147 and round((x.actual - x.bridge_fit).abs().mean(), 3) == .067
    reg = x[['core_cpi_actual', 'core_ppi_actual']].assign(const=1)
    coef = np.linalg.lstsq(reg, x.actual, rcond=None)[0]
    assert round(np.dot([.2, .4, 1], coef), 3) == .193
    e = read('exports_bridge')
    assert e.D20_yoy.count() == 119 and e.iloc[-1].month == '2026-12' and pd.isna(e.iloc[-1].D20_yoy)
    assert round((100 + e.iloc[-1].D10_daily_yoy)*e.iloc[-1].D20_days/e.iloc[-13].D20_days - 100, 1) == 72.3
    for col, metric in [('D20_yoy', 6.04), ('D20_bridge', 3.64)]:
        assert round((e[col] - e.M_yoy).abs().mean(), 2) == metric
    r = read('exports_reactions')
    assert r.groupby('asset').size().to_dict() == {'USDKRW': 180, 'KOSPI': 180}
    assert r.groupby('asset').d5.count().to_dict() == {'USDKRW': 180, 'KOSPI': 179}
    c = read('cpi_bridge')
    assert len(c) == 47 and c.iloc[-1].month == '2026-12'
    for key, live, mae in [('all', 2.72, .127), ('ex_food_energy', 2.96, .116)]:
        fit, actual = c[key+'_estimate_yoy'], c[key+'_actual_yoy']
        assert actual.count() == 46 and np.isnan(actual.iloc[-1])
        assert round(fit.iloc[-1], 2) == live and round((fit-actual).abs().mean(), 3) == mae
    assert read('cpi_events').groupby('asset').d0.count().to_dict() == {'USDKRW': 179, 'KOSPI': 178}
    print('C03 slopes, core PCE and both Korean bridges agree with the underlying observations.')


def funding_and_gaps():
    r = read('funding_daily')
    completed = r[r.window != 'current']
    assert completed.groupby('window').size().to_dict() == {str(y): 5 for y in range(2018, 2026)}
    assert completed.loc[completed.window < '2021', 'standing_proxy_bn'].isna().all()
    for item in ['SOFR', 'BGCR', 'TGCR']:
        np.testing.assert_allclose((r[item+'_pct']-r.reserve_pct) * 100, r[item+'_over_reserve_bp'], atol=1e-6)
    assert r.iloc[-1].effective == END and r.iloc[-1].standing_proxy_bn == 1.002
    assert r.iloc[-1][['SOFR_pct', 'BGCR_pct', 'TGCR_pct']].isna().all()
    d = read('funding_dec18')
    above = d[d.SOFR_spread_bp > 0]
    assert above.year.tolist() == [2018, 2025, 2026]
    assert above.BGCR_spread_bp.tolist() == above.TGCR_spread_bp.tolist() == [8, 1, -1]
    assert d.last_SOFR_spread_bp.gt(0).sum() == 3
    g = read('gaps_events')
    assert len(g) == 89 and g.date.nunique() == 79 and g.cluster.nunique() == 21
    assert (g.pre < g.date).all() and (g.date < g.end).all() and (g.end <= END).all()
    assert (g.gap_pct.abs() >= g.abs_threshold_pct).all()
    np.testing.assert_allclose(100*(g.shock_mark/g.prior_mark-1), g.gap_pct, atol=1e-6)
    np.testing.assert_allclose(100*(g.end_mark/g.shock_mark-1), g.post5_pct, atol=1e-6)
    assert read('gaps_incidence').set_index('asset').hits.to_dict() == {
        'DXY': 0, 'USDJPY': 8, 'SPX': 4, 'Brent': 77}
    first = g[g.asset == 'Brent'].sort_values('date').drop_duplicates('season')
    signed = np.sign(first.gap_pct)*first.post5_pct
    assert len(first) == 21 and (signed > 0).sum() == 11 and round(signed.median(), 2) == .07
    w = g.merge(read('wires'), on=['asset', 'date', 'pre', 'end'], validate='1:1')
    assert len(w) == 89 and w.wire_date.count() == w.headline.count() == 85
    assert w.status.str.startswith('reported driver').sum() == 66
    s = read('gaps_settlements')
    assert len(s) == 6 and (s.reported_basis_pct.abs() < 1).sum() == 2
    print('Forty turn dates, publication lags, 89 shocks, headlines and settlement sensitivity checked.')


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Do not skip assertions')
    assert sha256(check_output(['git', 'cat-file', 'blob', TASK])).hexdigest() == TASK_SHA
    controls()
    holidays()
    policy()
    macro()
    funding_and_gaps()
    documents()
