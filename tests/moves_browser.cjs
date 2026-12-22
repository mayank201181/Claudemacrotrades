// Offline Playwright check of Attention > Moves. node tests/moves_browser.cjs moves.json [SCREENSHOT_DIR]
'use strict';
const {chromium} = require('playwright');
const assert = require('node:assert/strict');
const {readFileSync, mkdirSync} = require('node:fs');
const path = require('node:path');
const site = path.join(__dirname, '..', 'site');
const doc = JSON.parse(readFileSync(process.argv[2])), out = process.argv[3];

async function run(browser, width, dark) {
  const page = await browser.newPage({viewport: {width, height: 900}, colorScheme: dark ? 'dark' : 'light', deviceScaleFactor: 2});
  const errors = [];
  page.on('pageerror', e => errors.push(e.message));
  await page.route('**/*', r => r.request().url() === 'https://desk.invalid/' ? r.fulfill({contentType: 'text/html',
    body: '<meta name="viewport" content="width=device-width"><main></main>'}) : r.abort());
  const start = async (data, clock) => {
    await page.goto('https://desk.invalid/');
    await page.addStyleTag({path: path.join(site, 'style.css')});
    for (const s of ['moves', 'attention']) await page.addScriptTag({path: path.join(site, s + '.js')});
    await page.evaluate(([d, now]) => {
      window.clock = now;
      Date.now = () => window.clock;
      window.fetch = async () => ({ok: true, json: async () => d});
      MacroDeskAttentionTab.render(document.querySelector('main'), {active: () => true});
    }, [data, Date.parse(clock)]);
    await page.click('.att-views button:text-is("Moves")');
  };
  await start({...doc, built_at: '2026-12-21T23:25:00+00:00'}, '2026-12-22T01:00:00Z');
  await page.waitForSelector('.mv-table tbody tr');
  const shown = i => page.$$eval('.mv-table tbody tr', (rows, i) => rows.map(r => Math.abs(parseFloat(r.cells[i + 1].querySelector('strong').textContent) || 0)), i);
  for (let i = 0; i < 5; i++) {
    await page.click(`.mv-table thead th:nth-child(${i + 2}) button`);
    const v = await shown(i);
    assert.equal(v.length, 30);
    assert.deepEqual(v, [...v].sort((a, b) => b - a), `sorted by column ${i}`);
  }
  await page.click('.mv-table thead th:nth-child(2) button');
  assert(!(await page.textContent('.att-tab .small')).includes('undefined'));
  assert.equal(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), true, 'no sideways scroll at ' + width);
  const clipped = await page.$$eval('.mv-table td, .mv-table th', c => c.filter(x => x.scrollWidth > x.clientWidth + 1).map(x => x.textContent));
  assert.deepEqual(clipped, [], 'clipped at ' + width);
  assert(!(await page.textContent('.toolbar')).includes('STALE'));
  if (out) { mkdirSync(out, {recursive: true}); await page.screenshot({path: path.join(out, `moves_${width}.png`)}); }
  await page.click('.mv-filters button:text-matches("^Commodities")');
  assert((await page.textContent('.mv-table')).includes('CLG27'));
  await page.click('.mv-filters button:text-is("Down")');
  assert((await page.$$eval('.mv-table td.mv-on strong', c => c.map(x => x.textContent))).every(t => t.startsWith('-') || parseFloat(t) === 0));
  // Two days later the same file must call itself stale.
  await start({...doc, built_at: '2026-12-21T23:25:00+00:00'}, '2026-12-24T01:05:00Z');
  await page.waitForSelector('.mv-table tbody tr');
  assert((await page.textContent('.toolbar')).includes('STALE by 2d'));
  // Left open past the next edition's deadline: stale even when the reload fails, then the new edition replaces it.
  await start({...doc, built_at: '2026-12-21T23:25:00+00:00'}, '2026-12-22T01:00:00Z');
  await page.waitForSelector('.mv-table tbody tr');
  const wake = (clock, data) => page.evaluate(([now, d]) => {
    window.clock = now;
    window.fetch = async () => { if (!d) throw new Error('offline'); return {ok: true, json: async () => d}; };
    document.dispatchEvent(new Event('visibilitychange'));
  }, [Date.parse(clock), data]);
  await wake('2026-12-23T01:05:00Z', null);
  await page.waitForFunction(() => document.querySelector('.toolbar').textContent.includes('STALE by 1d'));
  assert.equal((await shown(0)).length, 30, 'table kept when a reload fails');
  await wake('2026-12-23T01:10:00Z', {...doc, asof: '2026-12-22', built_at: '2026-12-22T23:25:00+00:00'});
  await page.waitForFunction(() => document.querySelector('.toolbar').textContent.includes('Tue 22 Dec'));
  assert(!(await page.textContent('.toolbar')).includes('STALE'));
  assert.deepEqual(errors, []);
  await page.close();
}
(async () => {
  const browser = await chromium.launch();
  for (const [w, dark] of [[1280, false], [390, false], [320, true]]) await run(browser, w, dark);
  await browser.close();
  console.log('ok');
})().catch(e => { console.error(e); process.exit(1); });
