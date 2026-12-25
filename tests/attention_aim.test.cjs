// A tag on the Themes page opens the market itself, not only its tab (owner's ask, 25 Dec 2026). Made-up rows only.
// Run: cd tests && npm ci && node attention_aim.test.cjs
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { JSDOM } = require('jsdom');
const read = (f) => fs.readFileSync(path.join(__dirname, '..', 'site', f), 'utf8');
const dom = new JSDOM('<div id="scores"><div data-attention></div></div><div id="page"></div>', { url: 'https://example.test/', runScripts: 'outside-only' });
const w = dom.window;
w.eval(read('attention-strip.js')); w.eval(read('theme-pages.js'));
const A = w.MacroDeskAttention, slot = () => w.document.querySelector('[data-attention]');
const row = (more) => ({ tab: 'technicals', id: 'AAA', signal: 'EXTREME HIGH', obs_date: '2026-12-18', x: { frame: 'W', direction: 1 }, ...more });
(async () => {
  // Side: extremes by direction, counts by three to one, strength studies have none.
  assert.equal(A.side(row()), 1);
  assert.equal(A.side(row({ signal: 'EXTREME LOW', x: { direction: -1 } })), -1);
  assert.equal(A.side(row({ x: { direction: 0 } })), 0);
  assert.equal(A.side(row({ signal: 'CONFLUENCE', x: { direction: 1, n_low: 8, n_high: 1 } })), -1);
  assert.equal(A.side(row({ signal: 'CONFLUENCE', x: { direction: 1, n_low: 3, n_high: 4 } })), 0);
  assert.equal(A.side(row({ tab: 'cftc' })), 0);
  // The tag prints it, and hands its row to the app.
  const page = w.document.querySelector('#page'), item = (n, att) => ({ n, g: 'G', b: 'B', day: 'New', why: 'W', att });
  page.innerHTML = w.MacroDeskThemePages.html({ title: 'T', groups: [{ id: 'new', label: 'New', items: [
    item(1, [{ go: 'technicals', t: 'one', row: row({ place: { pct: 8.7 } }) }, { go: 'technicals', t: 'two', row: row({ id: 'BBB', signal: 'EXTREME LOW', x: { frame: 'D', direction: -1 }, place: { pct: 5 } }) }]),
    item(2, [{ go: 'trend', t: 'old kind' }])] }] });
  const tags = [...page.querySelectorAll('[data-go]')], got = [];
  assert.match(tags[0].textContent, /one ▲ HIGH side week to 18 Dec, price at 9% of its 52-week range$/);
  assert.match(tags[1].textContent, /two ▼ LOW side 18 Dec$/);
  assert.equal(tags[2].textContent, 'Attention: old kind');
  w.MacroDeskThemePages.bind(page, (t, r) => got.push([t, r?.id]));
  tags.forEach((b) => b.click());
  assert.deepEqual(got, [['technicals', 'AAA'], ['technicals', 'BBB'], ['trend', undefined]]);
  // The tab takes the row once, on its first draw; another tab does not.
  let jumps = [];
  const draw = (tab, active = () => true) => A.create(tab, active, 'Main')(slot(), [], (r) => jumps.push(r.id));
  A.aim('technicals', row());
  draw('cftc'); await 0; await 0; assert.deepEqual(jumps, []);
  w.document.querySelector('#scores').innerHTML = '<div data-attention></div>';
  draw('technicals'); await 0; await 0; assert.deepEqual(jumps, ['AAA']);
  assert.equal(A.take('technicals'), undefined);
  // A request that is left lying does not open anything a minute later.
  A.aim('hybrid', row()); const now = w.Date.now; w.Date.now = () => now() + 61000;
  assert.equal(A.take('hybrid'), undefined); w.Date.now = now;
  console.log('attention aim ok'); w.close();
})().catch((e) => { console.error(e); process.exit(1); });
