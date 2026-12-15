"""Offline public-release replay of Trend. No account, live RPC or network required.

Usage: PYTHONPATH=. python research/c05/ui/c05_trend_ui.py TREND_DATA TEMP [--baseline]
Use a real or locally reconstructed price-free release. The TM1 rows below
are synthetic, seeded from session labels. All test output stays outside Git.
"""
import argparse
import datetime as dt
import json
from pathlib import Path

import numpy as np
from playwright.sync_api import sync_playwright, expect

SITE = Path.cwd() / 'site'
SEED = 20261215


def fixture(labels):
    rng = np.random.default_rng(SEED)
    states = []
    for r in labels['rows']:
        if r['asset'] not in ('USDJPY', 'EURUSD', 'UST10Y', 'WTI', 'SPX'):
            continue
        mid = float(rng.uniform(.8, 1.2))
        states.append(dict(asset_id=r['asset'], asset_class=r['cls'], last_date=r['last_date'], state='UP',
                           status='OK', state_age=5, prev_state='NEUTRAL', level=mid, high_52w=mid*1.1,
                           low_52w=mid*.9, rv20=10, rv60=8, rv20_pct3y=42, dist200_sig=-.75, px_dp=4))
    barriers = [dict(pair=r['asset_id'], last_date=r['last_date'], spot=r['level'], k=k, side=side,
                     barrier=r['level']*(1+(.01 if side=='up' else -.01)*k), rv60=r['rv60'],
                     fair_per100=25/k, vol_mult=1., p_model=.25/k, p_adj=.25/k, lookup_hit='Y')
                for r in states if r['asset_class']=='fx' for side in ('up', 'down') for k in (1, 2)]
    return dict(run=dict(run_date=labels['run_date'], run_utc=labels['generated_utc'], n_assets=len(states),
                         n_events=1, params_version='TM1', fetch_errors={}, status='OK'),
                states=states, barriers=barriers, events=[dict(asset_id='EURUSD', event_type='STATE_CHANGE',
                                                               prev=-1, value=1, detail='Synthetic event')])


def setup(browser, release, width, theme, *, mode='normal', later=0):
    labels = json.loads((release/'labels.json').read_bytes())
    page = browser.new_page(viewport={'width': width, 'height':880}, timezone_id='Asia/Singapore', has_touch=True)
    errors = []
    page.on('pageerror', lambda e: errors.append(str(e)))
    fixed = dt.datetime.fromisoformat(labels['generated_utc']) + dt.timedelta(days=later)
    page.clock.set_fixed_time(fixed)
    page.route('**/*', lambda route: route.abort())
    page.set_content(f'<html data-theme="{theme}"><meta name="viewport" content="width=device-width,initial-scale=1">'
                     '<body><main id="pane"></main></body></html>')
    page.add_style_tag(path=SITE/'style.css')
    page.add_script_tag(path=SITE/'lag.js')
    page.add_script_tag(path=SITE/'trend.js')
    snapshots = {p.name: json.loads(p.read_bytes()) for p in release.glob('*.json')
                 if p.name in ('labels.json', 'ta_summary.json', 'ta_context.json')}
    if mode in ('mixed','context'):
        snapshots['ta_'+('summary' if mode=='mixed' else 'context')+'.json']['as_of'] = (
            fixed - dt.timedelta(days=1)).isoformat()
    page.evaluate("""({snapshots, run, mode}) => {
      window.hits = []; let date = '';
      window.fetch = async url => {
        const name = url.split('/').at(-1).split('?')[0]; hits.push(name);
        const result = snapshots[name];
        if (!result || (mode === 'missing' && name === 'ta_summary.json')) return {ok:false, status:404};
        return {ok:true, json:async () => structuredClone(result)};
      };
      const deps = {
        esc: v => String(v ?? '').replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;')
                       .replaceAll('"','&quot;').replaceAll("'",'&#39;'),
        active: () => true, store: (k,v) => v === undefined ? date : (date = v),
        rpc: async () => { if(mode==='down') throw new Error('offline'); return run; }
      };
      window.MacroDeskTrend.render(document.querySelector('main'), deps);
    }""", dict(snapshots=snapshots, run=fixture(labels), mode=mode))
    page.locator('#trRefresh').wait_for()
    return page, errors


def measure(page):
    return page.evaluate("""() => {
      const rows = [...document.querySelectorAll('#tlBox tbody tr')];
      return {width: innerWidth, page: document.body.scrollWidth,
        widestTables:[...document.querySelectorAll('.tablewrap')].map(x => x.scrollWidth-x.clientWidth),
        labels:rows.length, lastDates:rows.filter(x=>/20\\d\\d-\\d\\d-\\d\\d/.test(x.innerText)).length,
        staleLabels:rows.filter(x=>x.matches('.tl-stale')).length,
        staleNotices: [...document.querySelectorAll('.tl-rev li b')].filter(b=>
          rows.some(x=>x.matches('.tl-stale') && x.querySelector('b').dataset.full===b.innerText)).length,
        chipDates: [...document.querySelectorAll('.tr-chip')].filter(x=>/20\\d\\d-/.test(x.innerText)).length,
        strips:document.querySelectorAll('[data-desk-asset]').length};
    }""")


def fits(page):
    result = page.evaluate("""() => {
      const nodes=[...document.querySelectorAll('#trendDesk :is(.dr-grid,.dr-cell,.dr-metrics,.dr-row>summary,.dr-tools,.dr-groups,.dr-events,.dr-nav)')]
        .filter(x=>x.clientWidth && x.scrollWidth>x.clientWidth+1);
      return [document.body.scrollWidth-innerWidth,nodes.slice(0,3).map(x=>[x.className,x.scrollWidth-x.clientWidth])];
    }""")
    assert result == [0, []], result


def exercise(page, args, stats):
    doc = json.loads((args.release/'ta_summary.json').read_bytes())
    ctx = json.loads((args.release/'ta_context.json').read_bytes())
    rows = {r['asset']:r for r in doc['rows']}
    assert stats['labels'] == stats['lastDates'] and not stats['staleNotices']
    assert stats['chipDates'] and stats['strips'] == len(rows) and not any(stats['widestTables'])
    desk = page.locator('#trendDesk')
    strips = desk.locator('[data-desk-asset]')
    def ids():
        return strips.evaluate_all("els=>els.map(x=>x.dataset.deskAsset)")
    initial = ids()
    assert sorted(initial) == sorted(rows)
    fits(page)
    events = desk.locator('.dr-events li:has(time)')
    if len(doc['changes']) > 4:
        desk.locator('[data-more]').click()
        fits(page)
    assert events.count() == len(doc['changes']), events.count()
    rendered = events.evaluate_all("els=>els.map(x=>[x.querySelector('span').innerText,x.querySelector('time').innerText])")
    assert rendered == [[c['line'],c['last_bar_date'][5:]] for c in doc['changes']]
    if len(doc['changes']) > 4:
        desk.locator('[data-more]').click()
    assert 'ta_context.json' not in page.evaluate('hits')
    for group in {r['cls'] for r in rows.values()}:
        desk.locator(f'[data-class="{group}"]').click()
        assert sorted(ids()) == sorted(a for a,r in rows.items() if r['cls']==group)
    desk.locator('[data-class=all]').click()
    select = desk.locator('select')
    for key in ['asset','age','near','net','residual','mtf','lag','change','ext']:
        select.select_option(key)
        assert sorted(ids()) == sorted(rows)
        if key=='asset':
            assert ids()==sorted(rows)
        if key=='change':
            assert ids()==initial
    for reverse in (True, False):
        ranks = [rows[a]['extension'].get('20',{}).get('pct') for a in ids() if rows[a]['status']=='fresh']
        ranks = [x for x in ranks if x is not None]
        assert ranks == sorted(ranks,reverse=reverse)
        desk.locator('[data-dir]').click()
    # Open every strip against actual reconstructed rows, including absent coverage.
    strips.evaluate_all("els=>els.forEach(x=>x.open=true)")
    page.wait_for_function("n=>document.querySelectorAll('.dr-expand>p:first-child').length===n",arg=len(rows))
    fits(page)
    assert 'ta_context.json' not in page.evaluate('hits')
    select.select_option('asset')
    name = next(a for a,r in rows.items() if r.get('cftc') and r.get('laggard') and r.get('flips')
                and r.get('divergence',{}).get('status')=='ok' and r['status']=='fresh')
    search = desk.locator('input')
    search.fill(name.lower())
    assert name in ids()
    article = desk.locator(f'[data-desk-asset="{name}"]')
    article.locator(':scope>summary').click()
    detail = article.locator('.dr-expand')
    expect(detail).to_contain_text('CFTC')
    expect(detail).to_contain_text('52w range')
    expect(detail).to_contain_text('Peers')
    for label in ('Flip ladder','Driver contributions'):
        detail.locator('summary').filter(has_text=label).click()
    expect(detail).to_contain_text('Actual CTA holdings')
    expect(detail).to_contain_text('through '+rows[name]['divergence']['5d']['fit_to'])
    fits(page)
    article.evaluate("e=>e.scrollIntoView()")
    page.screenshot(path=args.temp/f'detail-{stats["width"]}.png')
    article.locator('[data-context] summary').click()
    cells = article.locator('.dr-cell')
    expect(cells).to_have_count(24)
    ref = next(x for x in ctx['rows'] if x['asset']==name)
    expected = ref['cells'] + ctx['pools'][ref['pool_key']]['cells']
    for text,cell in zip(cells.all_inner_texts(),expected,strict=True):
        assert 'CONTEXT ONLY' in text and 'A58/C01 found no tradable edge' in text
        assert ('too few' in text) == (cell['n']<40) == ('Median' not in text)
        assert ('90% CI' in text) == (cell['n']>=40)
    fits(page)
    article.locator('[data-context]').evaluate("e=>e.scrollIntoView()")
    page.screenshot(path=args.temp/f'context-{stats["width"]}.png')
    for _ in range(2):
        article.locator('[data-context] summary').click()
    expect(cells).to_have_count(24)
    assert page.evaluate('hits').count('ta_context.json')==1
    search.fill('@@')
    assert not ids()
    search.fill('')
    for key in ('breadth','strength'):
        desk.locator(f'[data-view="{key}"]').click()
        expect(desk.locator('.dr-group')).to_have_count(len(doc[key]))
        expect(desk.locator('.dr-group .dr-clock')).to_have_count(len(doc[key]))
        desk.locator('.dr-results').evaluate('e=>e.scrollIntoView()')
        page.screenshot(path=args.temp/f'{key}-{stats["width"]}.png')
        fits(page)
    desk.locator('[data-view="divergence"]').click()
    assert len(ids()) == sum(1 for row in rows.values() if row['divergence'])
    assert sum('flagged' in t for t in strips.all_inner_texts()) == sum(
        1 for r in rows.values() if (r.get('divergence') or {}).get('flag'))
    desk.locator('.dr-results').evaluate('e=>e.scrollIntoView()')
    page.screenshot(path=args.temp/f'divergence-{stats["width"]}.png')
    fits(page)
    desk.locator('[data-view="read"]').click()
    page.locator('#tlBox table').evaluate('e=>e.scrollIntoView()')
    page.screenshot(path=args.temp/f'labels-{stats["width"]}.png')
    page.locator('.tr-chip').first.click()
    expect(page.locator('.tr-detail').first).to_contain_text('of prior range')
    assert 'oos hit21' not in page.locator('main').inner_text().lower()
    page.locator('.tr-detail').first.evaluate('e=>e.scrollIntoView()')
    page.screenshot(path=args.temp/f'stored-{stats["width"]}.png')
    fits(page)
    date = dt.date.fromisoformat(doc['run_date']) - dt.timedelta(days=1)
    page.locator('#trDate').fill(date.isoformat())
    page.locator('#trDate').dispatch_event('change')
    expect(desk).to_have_count(0)
    assert page.evaluate('hits').count('ta_summary.json')==1
    page.locator('#trLatest').click()
    expect(strips).to_have_count(len(rows))
    page.locator('#trRefresh').click()
    expect(strips).to_have_count(len(rows))
    assert page.evaluate('hits').count('ta_summary.json')==2
    stats.update(events=len(rendered),context_cells=24,views=4,groups=len(set(r['cls'] for r in rows.values())))


def fallbacks(browser,args):
    for mode in ('mixed','missing','down','context','aged'):
        page, errors = setup(browser,args.release,390,'dark',mode=mode,later=8 if mode=='aged' else 0)
        page.locator('#tlBox table').wait_for()
        desk = page.locator('#trendDesk')
        if mode in ('mixed','missing'):
            expect(desk).to_contain_text('Desk read unavailable')
            expect(desk.locator('.dr-row')).to_have_count(0)
        elif mode=='context':
            desk.locator('[data-desk-asset=EURUSD]>summary').click()
            desk.locator('[data-context] summary').click()
            expect(desk).to_contain_text('No matching state context')
            expect(desk.locator('.dr-cell')).to_have_count(0)
        elif mode=='aged':
            assert desk.locator('.dr-row').count()>0
            expect(desk.locator('.dr-row:not(.dr-delayed)')).to_have_count(0)
            expect(desk.locator('.dr-events li:has(time)')).to_have_count(0)
            assert not measure(page)['staleNotices']
        else:
            assert desk.locator('.dr-row').count()>0
            expect(page.locator('.tr-chip')).to_have_count(0)
        fits(page)
        assert not errors, errors
        page.close()



def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('release', type=Path)
    parser.add_argument('temp', type=Path)
    global SITE
    parser.add_argument('--site', type=Path, default=SITE)
    parser.add_argument('--baseline', action='store_true')
    args = parser.parse_args()
    SITE = args.site
    if args.temp.resolve().is_relative_to(Path.cwd().resolve()):
        parser.error('Use a directory outside the checkout')
    args.temp.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        results=[]
        for width, theme in ((390,'light'),(1366,'dark')):
            page, errors = setup(browser, args.release, width, theme)
            page.locator('#tlBox table').wait_for()
            page.screenshot(path=args.temp/f'scan-{width}.png')
            results.append(measure(page))
            if not args.baseline:
                exercise(page,args,results[-1])
            assert not errors, errors
            page.close()
        if not args.baseline:
            fallbacks(browser,args)
        print(json.dumps(results,indent=2))
        browser.close()


if __name__=='__main__':
    main()
