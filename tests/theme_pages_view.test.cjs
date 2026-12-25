// New-format pages in the Fable and Opus buttons on Themes (23 Dec 2026), owner only. Made-up rows only; no digest text here.
// Run: cd tests && npm ci && node theme_pages_view.test.cjs
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { JSDOM, VirtualConsole } = require('jsdom');
const site = path.join(__dirname, '..', 'site');
const html = fs.readFileSync(path.join(site, 'index.html'), 'utf8').replace(/<script[^>]*><\/script>/g, '');
const read = (f) => fs.readFileSync(path.join(site, f), 'utf8');
const item = (n, more) => ({ n, was: n + 10, g: `Gist ${n}.`, b: `Body ${n}.`, day: 'New', age: '09:00 SGT', why: `Why ${n}`, mv: [], att: [], src: [], ...more });
const DAY = {
  title: 'Themes of the day', basis: 'Made-up page.',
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
const page = (d, model, more) => ({ ...DAY, d, model, built_at: `${d}T01:30:00Z`, title: `Page of ${model}, ${d}`, ...more });
const old = (d, model) => ({ d, model, subject: 'Old edition', built: '07:40', sixty: [`Old ${model} ${d}`], themes: [], sections: [] });
const COV = [{ s: 'Podcasts', given: 1200, full: 1100, skim: 100, finds: 40, items: 9, note: 'Not read: <b>one</b>' }, { s: 'Papers', given: 5, full: 5, skim: 0, finds: 2, items: 1 }];
const LEFT = [{ t: 'A small <i>thing</i>', who: 'Wire', why: 'Known since Friday', topic: 'Japan', u: 'https://l.test/1' }, { t: 'Another', who: 'Blog', why: 'No source', topic: 'Japan', u: 'javascript:alert(1)' }, { t: 'Third', who: 'X', why: 'Echo' }];
async function until(fn, label) { for (let i = 0; i < 400; i++) { if (fn()) return; await new Promise((r) => setTimeout(r, 5)); } throw new Error('timed out: ' + label); }
function load(url, { storage = {}, pages = [], editions = [], now = '2026-12-24T03:00:00Z' } = {}) {
  const dom = new JSDOM(html, { url, runScripts: 'outside-only', pretendToBeVisual: true, virtualConsole: new VirtualConsole() });
  const w = dom.window, calls = [], world = { w, d: w.document, calls, pages, editions, fail: null };
  const RealDate = w.Date, at = Date.parse(now);
  w.Date = class extends RealDate { constructor(...a) { if (a.length) super(...a); else super(at); } static now() { return at; } };
  // The Fable pages sit behind the Older pages menu since 26 Dec 2026; these checks start there.
  for (const [k, v] of Object.entries({ tab: 'olderpages', ...storage })) w.localStorage.setItem(k, v);
  w.matchMedia = () => ({ matches: false, addEventListener() {} });
  w.scrollTo = () => {};
  w.fetch = async () => ({ ok: false, status: 404, json: async () => null, text: async () => '' });
  w.DASH_CONFIG = { supabaseUrl: 'https://example.test', supabaseKey: 'test' };
  const list = (x) => x.map(({ d, model, effort, built_at }) => ({ d, model, effort, built_at }));
  w.supabase = { createClient: () => ({
    rpc: async (k, a) => { calls.push(a?.p_d ? `${k} ${a.p_model} ${a.p_d}` : k);
      if (world.fail === k) return { data: null, error: new Error('down') };
      const data = { dash_index: { digests: list(world.editions), book: {} }, dash_theme_pages: list(world.pages),
        dash_theme_page: world.pages.find((x) => x.model === a?.p_model && x.d === a?.p_d && (x.effort || '') === a?.p_effort) ?? null,
        dash_digest: world.editions.find((x) => x.model === a?.p_model && x.d === a?.p_d) ?? null };
      return { data: k in data ? data[k] : [], error: null }; },
    auth: { onAuthStateChange() {}, getSession: async () => ({ data: { session: { user: { email: 'owner@example.test' } } } }) },
  }) };
  w.MacroDeskTechnicals = { render: (el) => { el.innerHTML = '<p>technicals</p>'; } };
  for (const k of ['Vol', 'Positioning']) w['MacroDesk' + k] = { render() {}, unmount() {} };
  w.eval(read('themes-view.js')); w.eval(read('theme-pages.js')); w.eval(read('app.js'));
  return world;
}
(async () => {
  // 24 Dec: pages of both models; 23 Dec: Opus only; 22 Dec: both editions as emailed and a trial page of Opus.
  const PAGES = [page('2026-12-24', 'fable', { cov: COV, left: LEFT }), page('2026-12-24', 'opus'), page('2026-12-23', 'opus'), page('2026-12-22', 'opus')];
  const EDITIONS = [old('2026-12-22', 'fable'), old('2026-12-22', 'opus'), old('2026-12-21', 'opus')];
  const o = load('https://desk.test/', { pages: PAGES, editions: EDITIONS }), { d } = o, body = d.querySelector('#themesBody');
  const dates = (x) => [...x.d.querySelectorAll('#dateSel option')].map((y) => y.value), press = (x, m) => { x.d.querySelector('#mainTabs [data-tab="themes"]').click(); x.d.querySelector(`#modelSeg [data-model="${m}"]`).click(); };
  await until(() => d.querySelector('.tt-item'), 'page drawn');
  assert.equal(d.querySelector('[data-tab="themestest"]'), null, 'the test tab is gone');
  assert.match(body.querySelector('.tt-head h2').textContent, /Page of fable, 2026-12-24/);
  assert.deepEqual(dates(o), ['2026-12-24', '2026-12-22'], 'pages and older editions in one list');
  assert.ok(!o.calls.includes('dash_digest fable 2026-12-24'), 'a day with a page only is not looked up among the editions');
  assert.match(d.querySelector('#digestMeta').textContent, /Viewing 2026-12-24 · loaded 2026-12-24 09:30 SGT.*accepted/);
  assert.equal(d.querySelector('#alertBar').hidden, true, 'a page counts as the edition of the day');
  assert.deepEqual([...body.querySelectorAll('[data-part]')].map((x) => `${x.textContent}${x.disabled ? ' off' : ''}`), ['New 2', '2nd day 1', '3rd to 5th day 0 off', 'Longer 0 off', 'Misc 0 off']);
  assert.deepEqual([...body.querySelectorAll('.tt-group h3')].map((x) => x.textContent), ['Key data'], 'the tab says the age, the card does not repeat it');
  assert.ok(body.querySelector('[data-part-body="misc"]').contains(body.querySelector('#tt-left')) && body.querySelector('[data-about]').contains(body.querySelector('#tt-cov')));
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
  await until(() => d.querySelector('#scoresBody').textContent.includes('technicals'), 'technicals opened');
  assert.ok(d.querySelector('[data-tab="technicals"]').classList.contains('active'));
  const reads = o.calls.length; one.querySelector('.tt-src').open = true; jumps.length = 0;
  d.querySelector('[data-tab="olderpages"]').click();
  await until(() => jumps.length, 'back on the page');
  assert.deepEqual(jumps, [640]);
  assert.ok(body.querySelector('#tt-1 .tt-src').open, 'the opened sources stay open');
  assert.ok(!o.calls.slice(reads).some((x) => /^dash_theme_page /.test(x)), 'an unchanged page is not read again');

  // What was read, with totals; what was left out, by topic, escaped, web links only.
  assert.match(body.querySelector('#tt-cov summary').textContent, /1,205 sources, 1,105 read to the end, 42 finds/);
  assert.equal(body.querySelectorAll('#tt-cov tbody tr').length, 2);
  assert.match(body.querySelector('#tt-cov tbody tr').textContent, /Not read: <b>one<\/b>/);
  assert.match(body.querySelector('#tt-left summary').textContent, /Seen but left out 3, each with the reason/);
  assert.deepEqual([...body.querySelectorAll('#tt-left h4')].map((x) => x.textContent), ['Japan', 'Other']);
  assert.match(body.querySelector('#tt-left li').textContent, /A small <i>thing<\/i> Wire\. Left out: Known since Friday/);
  assert.equal(body.querySelectorAll('#tt-left a').length, 1);

  // The Opus button: its own pages, then the older editions in the old layout.
  press(o, 'opus');
  await until(() => /Page of opus, 2026-12-24/.test(body.textContent), 'Opus page');
  assert.equal(body.querySelector('#tt-cov'), null, 'no empty coverage table');
  assert.deepEqual(dates(o), ['2026-12-24', '2026-12-23', '2026-12-22', '2026-12-21']);
  assert.equal(body.querySelector('.tt-layout'), null, 'no switch on a day with one layout');
  d.querySelector('#prevDay').click();
  await until(() => /Page of opus, 2026-12-23/.test(body.textContent), 'the day before');
  // A day that has both opens as emailed before 23 Dec, and the switch shows the page.
  d.querySelector('#prevDay').click();
  await until(() => /Old opus 2026-12-22/.test(body.textContent), 'the old edition');
  assert.deepEqual([...body.querySelectorAll('[data-layout]')].map((x) => x.getAttribute('aria-pressed')), ['false', 'true']);
  body.querySelector('[data-layout="new"]').click();
  await until(() => /Page of opus, 2026-12-22/.test(body.textContent), 'the trial page');
  assert.deepEqual([...body.querySelectorAll('[data-layout]')].map((x) => x.getAttribute('aria-pressed')), ['true', 'false']);
  body.querySelector('[data-layout="old"]').click();
  await until(() => /Old opus 2026-12-22/.test(body.textContent), 'and back');
  d.querySelector('#prevDay').click();
  await until(() => /Old opus 2026-12-21/.test(body.textContent), 'an old edition alone');
  assert.equal(body.querySelector('.tt-layout'), null);

  // Two efforts on one day: one entry in the date list, max first, a switch between them that he keeps from model to model.
  const FOUR = ['fable', 'opus'].flatMap((m) => ['max', 'high'].map((x) => page('2026-12-24', m, { effort: x, title: `Page of ${m} at ${x}` })));
  const t = load('https://desk.test/', { pages: [...FOUR, page('2026-12-23', 'opus', { effort: 'high' }), page('2026-12-22', 'opus')], editions: EDITIONS }), tb = t.d.querySelector('#themesBody');
  const views = () => [...tb.querySelectorAll('[data-layout]')].map((x) => `${x.textContent}${x.getAttribute('aria-pressed') === 'true' ? '*' : ''}`);
  await until(() => /Page of fable at max/.test(tb.textContent), 'max first');
  assert.deepEqual(dates(t), ['2026-12-24', '2026-12-22'], 'one entry a day');
  assert.deepEqual(views(), ['Max effort*', 'High effort']);
  assert.match(t.d.querySelector('#digestMeta').textContent, /Viewing 2026-12-24 · max effort · loaded/);
  tb.querySelector('[data-layout="high"]').click();
  await until(() => /Page of fable at high/.test(tb.textContent), 'high');
  assert.deepEqual(views(), ['Max effort', 'High effort*']);
  press(t, 'opus');
  await until(() => /Page of opus at high/.test(tb.textContent), 'the same effort of the other model');
  t.d.querySelector('#prevDay').click();
  await until(() => /Page of opus, 2026-12-23/.test(tb.textContent), 'a day with one effort');
  assert.equal(tb.querySelector('.tt-layout'), null);
  assert.match(t.d.querySelector('#digestMeta').textContent, /· high effort ·/);
  t.d.querySelector('#prevDay').click();
  await until(() => /Old opus 2026-12-22/.test(tb.textContent), 'as emailed');
  assert.deepEqual(views(), ['New layout', 'As emailed*']);

  // A page that cannot be read says so and can be tried again; a page list that cannot be read leaves the old editions, with a note.
  const e = load('https://desk.test/?view=themestest', { pages: PAGES, editions: EDITIONS }), eb = () => e.d.querySelector('#themesBody').textContent;
  e.fail = 'dash_theme_page';
  await until(() => /Could not load themes/.test(eb()), 'failed page');
  assert.match(e.d.querySelector('#digestMeta').textContent, /Selected page unreadable/);
  e.fail = null; e.d.querySelector('#retry-themes').click();
  await until(() => /Page of fable/.test(eb()), 'tried again');
  const f = load('https://desk.test/', { pages: PAGES, editions: EDITIONS }); f.fail = 'dash_theme_pages';
  await until(() => /Old fable 2026-12-22/.test(f.d.querySelector('#themesBody').textContent), 'editions without pages');
  assert.match(f.d.querySelector('#digestMeta').textContent, /New-format pages could not be loaded/);

  // The bar on top: nothing before 10:00 Singapore time, then the model that has neither page nor edition.
  const part = PAGES.filter((x) => !(x.d === '2026-12-24' && x.model === 'opus'));
  const early = load('https://desk.test/', { pages: part, editions: EDITIONS, now: '2026-12-24T01:59:00Z' });
  await until(() => early.d.querySelector('.tt-item'), 'early'); assert.equal(early.d.querySelector('#alertBar').hidden, true);
  const late = load('https://desk.test/', { pages: part, editions: EDITIONS, now: '2026-12-24T02:00:00Z' });
  await until(() => late.d.querySelector('.tt-item'), 'late'); assert.match(late.d.querySelector('#alertBar').textContent, /^No Opus Macro Takeaways for Thu,? 24 Dec.*Latest: Wed,? 23 Dec/);

  const off = load('https://desk.test/', { pages: PAGES.slice(2), editions: EDITIONS, now: '2026-12-23T09:00:00Z' });
  await until(() => /Old fable/.test(off.d.querySelector('#themesBody').textContent), 'a day left out on purpose'); assert.equal(off.d.querySelector('#alertBar').hidden, true);

  // Share links never ask for a page and never show one, whatever the address or the last tab says.
  for (const u of ['https://desk.test/?view=themes&k=abc', 'https://desk.test/?view=all&k=abc', 'https://desk.test/?view=grok&k=abc', 'https://desk.test/?view=vol']) {
    const s = load(u, { storage: { tab: 'themestest', visitorName: 'Desk Reader' }, pages: PAGES, editions: EDITIONS });
    await new Promise((r) => setTimeout(r, 60));
    assert.ok(!s.calls.some((x) => /theme_page/.test(x)), u);
    assert.equal(s.d.querySelector('.tt-head'), null, u);
  }

  // Trades sits last under Analytics and still opens from there.
  const g = d.querySelector('#mainTabs [data-group="analytics"]'); g.click();
  assert.equal([...d.querySelectorAll('#analyticsTabs button')].at(-1).dataset.tab, 'trades');
  d.querySelector('#analyticsTabs [data-tab="trades"]').click();
  assert.equal(d.querySelector('#view-trades').hidden, false);
  assert.ok(g.classList.contains('active'));
  console.log('theme pages view: all checks passed');
  process.exit(0);
})().catch((e) => { console.error(e); process.exit(1); });
