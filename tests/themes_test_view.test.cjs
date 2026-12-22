// Themes test tab (22 Dec 2026): the new Themes layout, owner only. Made-up rows only; no digest text here.
// Run: cd tests && npm ci && node themes_test_view.test.cjs
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { JSDOM, VirtualConsole } = require('jsdom');
const site = path.join(__dirname, '..', 'site');
const html = fs.readFileSync(path.join(site, 'index.html'), 'utf8').replace(/<script[^>]*><\/script>/g, '');
const read = (f) => fs.readFileSync(path.join(site, f), 'utf8');
const item = (n, more) => ({ n, was: n + 10, g: `Gist ${n}.`, b: `Body ${n}.`, day: 'New', age: '09:00 SGT', why: `Why ${n}`, mv: [], att: [], src: [], ...more });
const DAY = {
  d: '2026-12-22', title: 'Themes of the day', basis: 'Made-up page.',
  evening: { asof: '23:00 SGT', levels: [['Aaa', '1.00', '+0.5%'], ['Bbb', '2.00', '-0.5%'], ['Ccc', '3.00', 'unchanged']] },
  next48: [{ day: 'Wed 23 Dec', rows: [['02:00', 'An auction']] }],
  check: { sub: '95 markets', groups: [{ h: 'Moved', rows: [['Aaa', '+1%', '2.0 times', 'Item 1']] }] },
  groups: [
    { id: 'new', label: 'New in the last 24 hours', short: 'New', items: [
      item(1, { b: 'See [the <b>paper</b>](https://a.test/x?y=1&z="2") and [bad](javascript:alert(1)).', mv: ['Aaa +1%, 2.0 times normal'],
        att: [{ go: 'technicals', t: 'Aaa at a high' }, { go: 'nowhere', t: 'Not a tab' }], late: 'It moved.',
        src: [{ k: 'News', who: 'Wire', t: 'one', u: 'javascript:alert(1)' }, { k: 'YouTube', who: 'A & B', t: 'two', u: 'https://v.test/1' }, { k: 'YouTube', who: 'C', t: 'three', u: null }],
        more: 'Detail with [a link](https://m.test/1) and <i>tags</i>.', fresh: 'New: this.', priced: 'Priced: that.' }),
      item(2, { g: '<img src=x>' })] },
    { id: 'd2', label: 'Second day', items: [item(3, { day: 'Day 2', more: 'Only a detail.' })] },
    { id: 'empty', label: 'Nothing here', items: [] }],
  key: 'Key line',
};
// The same day on two models, and the list of what each version had (migration 054).
const page = (model, more) => ({ ...DAY, model, title: `Page of ${model}`, ...more });
const COV = [{ s: 'Podcasts', given: 1200, full: 1100, skim: 100, finds: 40, items: 9, note: 'Not read: <b>one</b>' }, { s: 'Papers', given: 5, full: 5, skim: 0, finds: 2, items: 1 }];
const LEFT = [{ t: 'A small <i>thing</i>', who: 'Wire', why: 'Known since Friday', topic: 'Japan', u: 'https://l.test/1' }, { t: 'Another', who: 'Blog', why: 'No source', topic: 'Japan', u: 'javascript:alert(1)' }, { t: 'Third', who: 'X', why: 'Echo' }];
const CMP = { d: DAY.d, model: 'compare', title: 'What each version had', basis: 'Made-up list.',
  versions: [{ id: 'fo', name: 'Fable old', note: 'as emailed' }, { id: 'fn', name: 'Fable new', page: 'fable' }, { id: 'oo', name: 'Opus old' }, { id: 'on', name: 'Opus new', page: 'opus' }],
  tables: [{ h: 'Sources linked', note: 'Made-up <i>counts</i>.', head: ['Source', 'Fable old', 'Fable new'], rows: [['Videos <b>x</b>', 7, 70], ['Papers', 0, 1]] }],
  groups: [{ h: 'Missing somewhere', rows: [{ s: 'Story <b>one</b>', big: true, have: { fo: '', fn: '3', oo: 'theme 2', on: 'later' }, note: 'A note' }, { s: 'Story two', have: { fo: '1', fn: 'left out', oo: '1', on: '2' } }] },
    { h: 'In all four', rows: [{ s: 'Story three', big: true, have: { fo: '2', fn: '1', oo: '4', on: '1' } }] }] };
async function until(fn, label) { for (let i = 0; i < 400; i++) { if (fn()) return; await new Promise((r) => setTimeout(r, 5)); } throw new Error('timed out: ' + label); }
function load(url, storage = {}, days = [DAY]) {
  const dom = new JSDOM(html, { url, runScripts: 'outside-only', pretendToBeVisual: true, virtualConsole: new VirtualConsole() });
  const w = dom.window, calls = [], world = { w, d: w.document, calls, fail: false };
  for (const [k, v] of Object.entries(storage)) w.localStorage.setItem(k, v);
  w.matchMedia = () => ({ matches: false, addEventListener() {} });
  w.scrollTo = () => {};
  w.fetch = async () => ({ ok: false, status: 404, json: async () => null, text: async () => '' });
  w.DASH_CONFIG = { supabaseUrl: 'https://example.test', supabaseKey: 'test' };
  w.supabase = { createClient: () => ({
    rpc: async (k) => { calls.push(k);
      if (k === 'dash_themes_test') return world.fail ? { data: null, error: new Error('down') } : { data: days, error: null };
      return { data: k === 'dash_index' ? { digests: [], book: {} } : [], error: null }; },
    auth: { onAuthStateChange() {}, getSession: async () => ({ data: { session: { user: { email: 'owner@example.test' } } } }) },
  }) };
  w.MacroDeskTechnicals = { render: (el) => { el.innerHTML = '<p>technicals</p>'; } };
  for (const k of ['Vol', 'Positioning']) w['MacroDesk' + k] = { render() {}, unmount() {} };
  w.eval(read('themes-test.js')); w.eval(read('app.js'));
  return world;
}
(async () => {
  const o = load('https://desk.test/'), { d } = o, tab = d.querySelector('[data-tab="themestest"]');
  await until(() => !d.querySelector('#app').hidden && !tab.hidden, 'owner sees the tab');
  assert.ok(!o.calls.includes('dash_themes_test'), 'nothing is read before the tab is opened');
  tab.click();
  await until(() => d.querySelector('.tt-item'), 'page drawn');
  const body = d.querySelector('#scoresBody');
  assert.equal(d.querySelector('#view-scores').hidden, false);
  assert.equal(d.querySelector('#modelSeg').hidden, true, 'no book switch on the test page');
  assert.deepEqual([...body.querySelectorAll('.tt-group h3')].map((x) => x.textContent), ['New in the last 24 hours 2', 'Second day 1', 'Key data'], 'empty groups are left out');
  assert.match(body.querySelector('.tt-jump').textContent, /New 2.*Second day 1.*3 items/);
  // Text is escaped, only web links become links.
  assert.equal(body.querySelector('img'), null);
  assert.equal(body.querySelectorAll('a[href^="javascript"]').length, 0);
  const one = body.querySelector('#tt-1');
  assert.equal(one.querySelector('.tt-text a').textContent, 'the <b>paper</b>');
  assert.ok(one.textContent.includes('[bad](javascript:alert(1))'), 'a link that is not a web address shows as typed');
  // Sources by kind in a fixed order, what is new and what is priced, and the morning number.
  assert.match(one.querySelector('.tt-src summary').textContent, /More, and sources \(3\)\s+YouTube 2 · News/);
  // The detail stands first behind the button, escaped, with its link; an item can have a detail and no source.
  const more = one.querySelector('.tt-src .rich').firstElementChild;
  assert.equal(more.tagName, 'P'); assert.equal(more.textContent, 'Detail with a link and <i>tags</i>.');
  assert.equal(more.querySelector('a').getAttribute('href'), 'https://m.test/1');
  assert.equal(body.querySelector('#tt-3 .tt-src summary .tt-btn').textContent, 'More');
  assert.deepEqual([...one.querySelectorAll('.tt-src h4')].map((x) => x.textContent), ['YouTube', 'News', 'New against repeated', 'Priced and positioned']);
  assert.match(one.querySelector('.tt-src').textContent, /Item 11 in this morning's edition/);
  assert.equal(body.querySelector('#tt-2 .tt-src'), null, 'no empty Sources button');
  assert.ok(body.querySelector('#tt-1 .tt-new') && !body.querySelector('#tt-3 .tt-new'));
  assert.deepEqual([...body.querySelectorAll('.tt-levels .pos, .tt-levels .neg, .tt-levels .muted')].map((x) => x.className), ['pos', 'neg', 'muted']);
  // Open all, close all.
  const all = body.querySelector('#ttAll'), srcs = [...body.querySelectorAll('.tt-src')];
  all.click(); assert.ok(srcs.every((x) => x.open)); assert.equal(all.textContent, 'Close all sources');
  all.click(); assert.ok(srcs.every((x) => !x.open));
  // An Attention tag opens its tab; one that names no tab is plain text. Coming back returns to the same place.
  const at = [...one.querySelectorAll('.tt-att')];
  assert.deepEqual(at.map((x) => x.tagName), ['BUTTON', 'SPAN']);
  const jumps = []; o.w.scrollTo = (x, y) => jumps.push(y);
  Object.defineProperty(o.w, 'scrollY', { value: 640, configurable: true });
  at[0].click();
  await until(() => body.textContent.includes('technicals'), 'technicals opened');
  assert.ok(d.querySelector('[data-tab="technicals"]').classList.contains('active'));
  jumps.length = 0; tab.click();
  await until(() => d.querySelector('.tt-item'), 'back on the page');
  assert.deepEqual(jumps, [640]);

  // The address opens it directly; two days give a day list; a failed read says so.
  const v = load('https://desk.test/?view=themestest', {}, [DAY, { ...DAY, d: '2026-12-21', basis: 'Older page.' }]);
  await until(() => v.d.querySelector('#ttDay'), 'opened from the address');
  v.d.querySelector('#ttDay').value = '2026-12-21'; v.d.querySelector('#ttDay').onchange();
  await until(() => /Older page\./.test(v.d.querySelector('#scoresBody').textContent), 'older day');
  const e = load('https://desk.test/?view=themestest', {}, []);
  await until(() => /No test page yet/.test(e.d.querySelector('#scoresBody').textContent), 'empty state');
  e.fail = true; e.d.querySelector('[data-tab="themestest"]').click();
  await until(() => /Could not load the test page/.test(e.d.querySelector('#scoresBody').textContent), 'failed read');

  // Two models and the comparison: buttons switch between them without a new read, and the day list still works.
  const older = { ...DAY, d: '2026-12-21', model: 'opus', title: 'Older day' };
  const m = load('https://desk.test/?view=themestest', {}, [CMP, page('fable', { cov: COV, left: LEFT }), page('opus'), older]), mb = () => m.d.querySelector('#scoresBody');
  await until(() => m.d.querySelector('[data-tt-model]'), 'model buttons');
  assert.deepEqual([...mb().querySelectorAll('[data-tt-model]')].map((x) => x.textContent), ['Fable 5.2', 'Opus 5.6', 'What each version had']);
  assert.match(mb().querySelector('.tt-head h2').textContent, /Page of fable/);
  assert.equal(mb().querySelector('[data-tt-model="fable"]').getAttribute('aria-pressed'), 'true');
  // What was read, with totals; what was left out, by topic, escaped, web links only.
  assert.match(mb().querySelector('#tt-cov summary').textContent, /1,205 sources, 1,105 read to the end, 42 finds/);
  assert.equal(mb().querySelectorAll('#tt-cov tbody tr').length, 2);
  assert.match(mb().querySelector('#tt-cov tbody tr').textContent, /Not read: <b>one<\/b>/);
  assert.match(mb().querySelector('#tt-left summary').textContent, /Seen but left out 3, each with the reason/);
  assert.deepEqual([...mb().querySelectorAll('#tt-left h4')].map((x) => x.textContent), ['Japan', 'Other']);
  assert.match(mb().querySelector('#tt-left li').textContent, /A small <i>thing<\/i> Wire\. Left out: Known since Friday/);
  assert.equal(mb().querySelectorAll('#tt-left a').length, 1);
  const reads = m.calls.filter((x) => x === 'dash_themes_test').length;
  mb().querySelector('[data-tt-model="opus"]').click();
  await until(() => /Page of opus/.test(mb().textContent), 'Opus page');
  assert.equal(mb().querySelector('#tt-cov'), null, 'no empty coverage table');
  mb().querySelector('[data-tt-model="compare"]').click();
  await until(() => m.d.querySelector('.tt-cmp'), 'comparison');
  // A story that was not out yet when a version was made is not counted against it.
  assert.deepEqual([...mb().querySelectorAll('.tt-sum tbody tr')].map((r) => [...r.querySelectorAll('.num')].map((x) => x.textContent)), [['2 of 3', '1 of 2'], ['2 of 3', '2 of 2'], ['3 of 3', '2 of 2'], ['2 of 2', '1 of 1']]);
  assert.deepEqual([...mb().querySelector('.tt-cmp tbody tr').querySelectorAll('.tt-had')].map((x) => x.textContent), ['missed', '3', 'theme 2', 'later']);
  // Read but left out is shown as such and does not count as a story the version had.
  assert.deepEqual([...mb().querySelectorAll('.tt-cmp tbody tr')[1].querySelectorAll('.tt-had')].map((x) => x.textContent), ['1', 'left out', '1', '2']);
  assert.ok(mb().textContent.includes('Story <b>one</b>') && !mb().querySelector('.tt-cmp b b'));
  assert.deepEqual([...mb().querySelectorAll('.tt-group')].find((x) => /^Sources linked/.test(x.textContent)).querySelectorAll('tbody tr').length, 2);
  assert.ok(mb().textContent.includes('Made-up <i>counts</i>.') && mb().textContent.includes('Videos <b>x</b>'));
  mb().querySelector('#ttOnly').click();
  await until(() => /Show every story/.test(mb().textContent), 'only missed');
  assert.deepEqual([...mb().querySelectorAll('.tt-group h3')].map((x) => x.textContent), ['Sources linked', 'Missing somewhere 2']);
  mb().querySelector('#ttOnly').click();
  await until(() => /In all four/.test(mb().textContent), 'every story again');
  // A place in a new-format page opens that item there.
  const seen = []; m.w.Element.prototype.scrollIntoView = function () { seen.push(this.id); };
  mb().querySelector('[data-tt-item="fable:3"]').click();
  await until(() => /Page of fable/.test(mb().textContent), 'jumped to the item');
  assert.deepEqual(seen, ['tt-3']);
  assert.equal(m.calls.filter((x) => x === 'dash_themes_test').length, reads, 'switching does not read again');
  m.d.querySelector('#ttDay').value = '2026-12-21'; m.d.querySelector('#ttDay').onchange();
  await until(() => /Older day/.test(mb().textContent), 'a day with one model shows it');
  assert.equal(mb().querySelector('[data-tt-model]'), null);
  assert.equal(m.d.querySelectorAll('#ttDay option').length, 2, 'one entry a day');

  // Share links never show it, never ask for it and never restore it, whatever the address or the last tab says.
  for (const u of ['https://desk.test/?view=themes&k=abc', 'https://desk.test/?view=all&k=abc', 'https://desk.test/?view=grok&k=abc', 'https://desk.test/?view=vol']) {
    const s = load(u, { tab: 'themestest', visitorName: 'Desk Reader' });
    await new Promise((r) => setTimeout(r, 60));
    assert.ok(s.d.querySelector('[data-tab="themestest"]').hidden, u);
    s.d.querySelector('[data-tab="themestest"]').click();
    await new Promise((r) => setTimeout(r, 20));
    assert.ok(!s.calls.includes('dash_themes_test'), u);
    assert.equal(s.d.querySelector('.tt-head'), null, u);
  }

  // Trades sits last under Analytics and still opens from there.
  const g = d.querySelector('#mainTabs [data-group="analytics"]'); g.click();
  assert.equal([...d.querySelectorAll('#analyticsTabs button')].at(-1).dataset.tab, 'trades');
  d.querySelector('#analyticsTabs [data-tab="trades"]').click();
  assert.equal(d.querySelector('#view-trades').hidden, false);
  assert.ok(g.classList.contains('active'));
  console.log('themes test view: all checks passed');
  process.exit(0);
})().catch((e) => { console.error(e); process.exit(1); });
