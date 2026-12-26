// Offline Playwright check of Watch > Next 2 days. node tests/nextdays_browser.cjs nextdays.json [SCREENSHOT_DIR]
'use strict';
const {chromium} = require('playwright');
const assert = require('node:assert/strict');
const {readFileSync, mkdirSync} = require('node:fs');
const path = require('node:path');
const site = path.join(__dirname, '..', 'site');
const doc = JSON.parse(readFileSync(process.argv[2])), out = process.argv[3];

async function run(browser, width, dark) {
  const page = await browser.newPage({viewport: {width, height: 900}, colorScheme: dark ? 'dark' : 'light', deviceScaleFactor: 2});
  const errors = [], built = Date.parse(doc.built_at);
  page.on('pageerror', e => errors.push(e.message));
  await page.route('**/*', r => r.request().url() === 'https://desk.invalid/' ? r.fulfill({contentType: 'text/html',
    body: '<meta name="viewport" content="width=device-width"><main></main>'}) : r.abort());
  const start = async clock => {
    await page.goto('https://desk.invalid/');
    await page.addStyleTag({path: path.join(site, 'style.css')});
    await page.addStyleTag({content: 'main{padding:16px}'});
    for (const f of ['nextdays.js', 'attention.js']) await page.addScriptTag({path: path.join(site, f)});
    await page.evaluate(([d, now]) => {
      window.clock = now;
      Date.now = () => window.clock;
      window.edition = d;
      window.fetch = async () => ({ok: true, json: async () => window.edition});
      MacroDeskAttentionTab.render(document.querySelector('main'), {active: () => true});
    }, [doc, clock]);
    await page.waitForSelector('.nd-lead');
  };
  const fits = async name => {
    assert.equal(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), true, `${name}: no sideways scroll at ${width}`);
    if (out) { mkdirSync(out, {recursive: true}); await page.screenshot({fullPage: true, path: path.join(out, `${name}_${width}.png`)}); }
  };
  await start(built + 6e4);
  assert.deepEqual(await page.$$eval('.att-views button', b => b.map(x => x.textContent)), ['Next 2 days', 'Attention']);
  await fits('two');
  await page.click('button:text-is("5 days")');
  const due = doc.events.filter(e => Date.parse(e.utc) < built + 6e4 + 5 * 864e5 && e.tier !== 'none').map(e => e.id + '/' + e.utc);
  const ids = () => page.$$eval('.nd-event', x => x.map(e => e.dataset.id));
  assert.deepEqual(await ids(), due, 'by time, and only releases with a record');
  await page.click('button:text-is("By critical level")');
  const crit = Object.fromEntries(doc.events.map(e => [e.id + '/' + e.utc, e.crit])), order = (await ids()).map(i => crit[i]);
  assert.deepEqual(order, [...order].sort((a, b) => b - a));
  await page.click('button:text-is("By time")');
  await fits('five');
  for (const s of await page.$$('details summary')) await s.click();
  await fits('open');
  await page.click('.nd-chips button:text-is("All Asia")');
  assert(!(await page.textContent('.nd-lead')).includes('US '));
  assert.equal(await page.$$eval('details[open]', d => d.length), 2, 'a filter keeps the folds open');
  assert.doesNotMatch(await page.textContent('main'), /undefined|NaN|null|Invalid/);
  await start(built + 22 * 3600e3);
  assert.match(await page.textContent('.toolbar'), /STALE \(22h old\)/);
  // Left open: the age is written again on every look, with the same edition and beside the button for a newer one.
  await start(built + 6e4);
  const look = change => page.evaluate(async x => {
    window.clock = x.clock;
    if (x.built) window.edition = {...window.edition, built_at: x.built};
    document.dispatchEvent(new Event('visibilitychange'));
    await new Promise(r => setTimeout(r, 50));
    return document.querySelector('.toolbar').textContent;
  }, change);
  assert.doesNotMatch(await look({clock: built + 36e5}), /STALE/);
  assert.match(await look({clock: built + 20.5 * 36e5}), /STALE \(20h old\)(?!.*Show the edition)/);
  const newer = new Date(built + 21 * 36e5).toISOString();
  assert.match(await look({clock: built + 21 * 36e5 + 6e4, built: newer}), /STALE \(21h old\).*Show the edition of/);
  assert.match(await look({clock: built + 23 * 36e5}), /STALE \(23h old\).*Show the edition of/);
  await page.click('.toolbar button:has-text("Show the edition of")');
  await page.waitForFunction(() => !/STALE|Show the edition/.test(document.querySelector('.toolbar').textContent));
  assert.deepEqual(errors, []);
  await page.close();
}
(async () => {
  const browser = await chromium.launch();
  await Promise.all([[1280, false], [390, false], [320, true]].map(([w, dark]) => run(browser, w, dark)));
  await browser.close();
  console.log('ok');
})().catch(e => { console.error(e); process.exit(1); });
