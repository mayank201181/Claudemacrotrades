// The Brief shows the page of Opus 5.6; Neon's page stands under Sources, Neon news (owner's words,
// 1 Jan 2027). Opus alone moved to the older pages that day; Carbon is hidden since 29 Dec
// and Antigravity, Grok and Codex since 30 Dec, their pages are kept.
// The older pages and the Comparison are sub-tabs of Sources. Made-up rows only; no page text here.
// Run: cd tests && npm ci && node three_pages_view.test.cjs
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { JSDOM, VirtualConsole } = require('jsdom');
const site = path.join(__dirname, '..', 'site');
const read = (f) => fs.readFileSync(path.join(site, f), 'utf8');
const html = read('index.html').replace(/<script[^>]*><\/script>/g, '');
const page = (d, model) => ({ d, model, effort: 'high', built_at: `${d}T01:30:00Z`, title: `Page of ${model}, ${d}`, groups: [{ id: 'new', label: 'New in the last 24 hours', items: [{ n: 1, h: 'One', t: 'Text', src: [] }] }] });
const PAGES = [page('2026-12-25', 'opus'), page('2026-12-24', 'opus'), page('2026-12-24', 'fable')];
const feed = (d, source) => ({ d, source, family: 'takeaways', subject: 'S', sent_at: `${d}T01:05:00Z`, parsed_at: `${d}T01:15:00Z`, sections: [{ title: 'THEMES', html: `<p>Made-up ${source} ${d}</p>` }] });
const FEEDS = [feed('2026-12-26', 'opus_writer'), feed('2026-12-26', 'neon_writer'), feed('2026-12-26', 'carbon'), feed('2026-12-25', 'opus_writer'), feed('2026-12-24', 'opus_writer'),
  ...['antigravity_neon', 'antigravity_opus_writer', 'neon_writer', 'carbon', 'gemini_opus_writer', 'neon'].map((s) => feed('2026-12-25', s)), feed('2026-12-24', 'carbon'), feed('2026-12-24', 'neon')];
async function until(fn, label) { for (let i = 0; i < 400; i++) { if (fn()) return; await new Promise((r) => setTimeout(r, 5)); } throw new Error('timed out: ' + label); }
function load(url, { storage = {}, feeds = FEEDS, now = '2026-12-26T02:30:00Z', fail = null, approved = false } = {}) {
  const w = new JSDOM(html, { url, runScripts: 'outside-only', pretendToBeVisual: true, virtualConsole: new VirtualConsole() }).window;
  const RealDate = w.Date, at = Date.parse(now), calls = [];
  w.Date = class extends RealDate { constructor(...a) { if (a.length) super(...a); else super(at); } static now() { return at; } };
  for (const [k, v] of Object.entries(storage)) (k === 'page' ? w.sessionStorage : w.localStorage).setItem(k, k === 'page' && !v.includes(' ') ? `${v} ${new RealDate(at + 288e5).toISOString().slice(0, 10)}` : v);
  w.matchMedia = () => ({ matches: false, addEventListener() {} });
  w.scrollTo = () => {};
  w.fetch = async () => ({ ok: false, status: 404, json: async () => null, text: async () => '' });
  w.DASH_CONFIG = { supabaseUrl: 'https://example.test', supabaseKey: 'test' };
  const index = [...new Set(feeds.map((x) => x.d))].map((d) => ({ d, sources: feeds.filter((x) => x.d === d).map((x) => x.source) }));
  w.supabase = { createClient: () => ({
    rpc: async (k, a) => { calls.push(k);
      if (approved && k === 'dash_all_access') return { data: 'approved', error: null };
      if (k === 'dash_share_all') { k = a.p_fn; a = a.p_args; }
      if (fail === k) return { data: null, error: new Error('down') };
      const data = { dash_index: { digests: [], book: {} }, dash_theme_pages: PAGES.map(({ d, model, effort, built_at }) => ({ d, model, effort, built_at })),
        dash_theme_page: PAGES.find((x) => x.model === a?.p_model && x.d === a?.p_d) ?? null, dash_feed_index: a?.p_family === 'takeaways' ? index : [],
        dash_feed: a?.p_family === 'takeaways' ? feeds.filter((x) => x.d === a?.p_d) : [],
        dash_feed_of: feeds.filter((x) => x.d === a?.p_d && a.p_sources?.includes(x.source)).map((x) => (a.p_text ? x : { ...x, intro: undefined, sections: undefined, has_text: true })) };
      return { data: k in data ? data[k] : [], error: null }; },
    auth: { onAuthStateChange() {}, getSession: async () => ({ data: { session: { user: { email: 'owner@example.test' } } } }) },
  }) };
  for (const k of ['Vol', 'Positioning', 'AttentionTab']) w['MacroDesk' + k] = { render() {}, unmount() {} };
  for (const f of ['themes-view.js', 'gemini-themes.js', 'brief.js', 'theme-pages.js', 'app.js']) w.eval(read(f));
  const d = w.document, $ = (s) => d.querySelector(s);
  return { w, d, $, calls, press: (m) => (m === 'neon_writer' ? $('#sourceTabs [data-tab="neonnews"]') : $(`#modelSeg [data-model="${m}"]`)).click(), brief: () => $('#mainTabs [data-tab="themes"]').click(), feedText: () => $('#feedBody').textContent, days: (s) => [...d.querySelectorAll(`${s} option`)].map((x) => x.value),
    seg: () => [...d.querySelectorAll('#modelSeg button')].filter((b) => !b.hidden).map((b) => b.textContent.replace(/\s+/g, ' ').trim()) };
}
(async () => {
  // Saturday 26 Dec, 10:30: today's Opus 5.6 page opens by itself, with its day above it (first since 1 Jan 2027); Opus alone names the day of its last page.
  const o = load('https://desk.test/', { storage: { model: 'fable' } }), { $ } = o;
  await until(() => /Made-up opus_writer 2026-12-26/.test(o.feedText()), 'Opus 5.6 first');
  assert.match($('#feedBody .page-day').textContent, /^Opus 5.6, today, Sat,? 26 Dec/); assert.equal($('#feedBody .page-day.past'), null);
  assert.ok($('#modelSeg').hidden, 'one writer, no row of writers'); assert.ok(!$('#briefSeg').hidden); assert.deepEqual([...o.d.querySelectorAll('#briefSeg button')].map((b) => b.textContent + b.classList.contains('active')), ['Newstrue', 'Showsfalse', 'Aheadfalse', 'Signalsfalse', 'Uniquefalse', 'Commentsfalse']);
  assert.equal($('#freshness').textContent, '', 'no book line on Themes');
  // Delivery times and the rest of the small text wait behind one button.
  const about = $('#view-feed .tt-about');
  assert.equal(about.hidden, false); assert.ok($('#app').classList.contains('notes-shut'));
  about.click(); assert.ok(!$('#app').classList.contains('notes-shut')); assert.equal(about.getAttribute('aria-expanded'), 'true'); about.click();
  assert.deepEqual(o.days('#feedDate'), ['2026-12-26', '2026-12-25', '2026-12-24']);
  assert.equal($('#sourceSeg').hidden, true, 'one page, no second switch');
  assert.match($('#feedMeta').textContent, /Opus 5.6 · (indexed|accepted)/);
  assert.doesNotMatch($('#feedMeta').textContent, /Carbon|outside active list/);
  assert.equal($('#alertBar').hidden, true, 'neither the stopped Fable nor the paused Opus raises the bar');

  o.press('neon_writer');
  await until(() => /Made-up neon_writer 2026-12-26/.test(o.feedText()), 'Neon');
  // Under Sources since 1 Jan 2027, whole, without the sub-tabs of the Brief and without a row of writers.
  assert.ok($('#briefSeg').hidden && $('#modelSeg').hidden && !('brief' in $('#feedBody').dataset)); assert.ok($('#mainTabs [data-group="sources"]').classList.contains('active'));
  o.brief(); await until(() => /Made-up opus_writer 2026-12-26/.test(o.feedText()), 'Opus again'); o.press('neon_writer');
  await until(() => /Made-up neon_writer 2026-12-26/.test(o.feedText()), 'Neon');
  assert.deepEqual(o.days('#feedDate'), ['2026-12-26', '2026-12-25'], 'only the days it has');

  // Opus alone, the other pages of 25 Dec, and Fable's, under Sources.
  const older = (m) => { $('#sourceTabs [data-tab="olderpages"]').click(); o.press(m); };
  older('opus');
  await until(() => /Page of opus, 2026-12-25/.test($('#themesBody').textContent), 'last Opus page');
  assert.match($('#digestMeta').textContent, /stopped, last run 2026-12-25[\s\S]*No further run planned/);
  older('gemini');
  await until(() => /Made-up antigravity_neon 2026-12-25|Made-up neon 2026-12-25|Made-up gemini_opus_writer 2026-12-25/.test(o.feedText()), 'other pages');
  assert.deepEqual([...o.d.querySelectorAll('#sourceSeg button')].map((b) => b.dataset.src).sort(), ['antigravity_neon', 'gemini_opus_writer', 'neon']);
  assert.deepEqual(o.days('#feedDate'), ['2026-12-25', '2026-12-24'], 'no day that only has the daily pages');
  o.d.querySelector('#sourceSeg [data-src="gemini_opus_writer"]').click();
  await until(() => /Made-up gemini_opus_writer 2026-12-25/.test(o.feedText()), 'Gemini + Opus');
  assert.deepEqual(o.seg(), ['Hybrid (antigravity + opus) to 28 Dec', 'Fable 5.2 to 24 Dec', 'Opus 5.6 high to 25 Dec', 'Others Neon, Gemini + Opus and more, to 25 Dec']);
  // Hybrid left News; its days stand here, and a visit that still remembers it opens News on Opus 5.6.
  older('antigravity_opus_writer');
  await until(() => /Made-up antigravity_opus_writer 2026-12-25/.test(o.feedText()), 'old Hybrid page');
  assert.deepEqual(o.days('#feedDate'), ['2026-12-25']);
  // A visit that still remembers Neon in the Brief opens on Opus 5.6.
  for (const [page, first] of [['neon_writer 2026-12-26', 'opus_writer'], ['neon_writer 2026-12-25', 'opus_writer']]) { const k = load('https://desk.test/', { storage: { page } }); await until(() => k.feedText().includes(`Made-up ${first} 2026-12-26`), page); }
  const kept = load('https://desk.test/', { storage: { page: 'antigravity_opus_writer' } });
  await until(() => /Made-up opus_writer 2026-12-26/.test(kept.feedText()), 'Opus 5.6, not Hybrid');
  for (const page of ['carbon', 'antigravity_writer']) {
    const was = load('https://desk.test/', { storage: { page }, feeds: [feed('2026-12-26', 'antigravity_writer'), ...FEEDS] });
    await until(() => /Made-up opus_writer 2026-12-26/.test(was.feedText()), `Opus 5.6, not ${page}`);
    assert.ok(was.$('#modelSeg [data-model="opus_writer"]').classList.contains('active')); assert.ok(was.$(`#modelSeg [data-model="${page}"]`).hidden);
  }
  older('fable');
  await until(() => /Page of fable, 2026-12-24/.test($('#themesBody').textContent), 'Fable page');
  assert.ok($('#mainTabs [data-group="sources"]').classList.contains('active'));
  assert.equal($('#themesBody .rest-note'), null);

  // The Trades and Questions switch is a choice of its own; coming back opens the page he had.
  $('#mainTabs [data-tab="themes"]').click(); o.press('opus_writer');
  $('#sourceTabs [data-group="analytics"]').click(); $('#analyticsTabs [data-tab="trades"]').click();
  assert.deepEqual(o.seg(), ['Fable 5.2', 'Opus 5.6', 'Gemini']);
  assert.equal($('#app').classList.contains('notes-shut'), false);
  assert.ok($('#modelSeg [data-model="fable"]').classList.contains('active'));
  o.press('opus');
  assert.equal(o.w.localStorage.getItem('model'), 'opus'); assert.equal(o.w.sessionStorage.getItem('page'), 'opus_writer 2026-12-26');
  $('#mainTabs [data-tab="themes"]').click();
  assert.ok($('#modelSeg [data-model="opus_writer"]').classList.contains('active'));
  await until(() => /Made-up opus_writer 2026-12-26/.test(o.feedText()), 'Opus 5.6 again');
  // The Gemini switch on Questions still shows every Gemini edition of the day.
  $('#mainTabs [data-group="sources"]').click(); $('#sourceTabs [data-tab="questions"]').click(); o.press('gemini');
  await until(() => o.d.querySelectorAll('#sourceSeg button').length === 3, 'all sources of the day on Questions');

  // Grok's and Codex's pages are hidden since 30 Dec 2026, also when they have one; a button names its last day once it is not today's.
  const g = load('https://desk.test/', { feeds: [feed('2026-12-26', 'grok_writer'), feed('2026-12-26', 'codex_writer'), ...FEEDS.filter((x) => x.source !== 'opus_writer' || x.d < '2026-12-26')] });
  await until(() => /Made-up opus_writer 2026-12-25/.test(g.feedText()), 'Opus 5.6 of the day before opens first');
  assert.match(g.$('#feedBody .page-day.past').textContent, /^Opus 5.6, Fri,? 25 Dec · today's page is not up yet$/);
  assert.ok(g.$('#modelSeg').hidden);
  g.$('#feedPrev').click(); await until(() => /Made-up opus_writer 2026-12-24/.test(g.feedText()), 'the day before that');
  assert.match(g.$('#feedBody .page-day.past').textContent, /24 Dec · an earlier page$/);
  g.press('neon_writer');
  await until(() => /Made-up neon_writer 2026-12-26/.test(g.feedText()), 'Neon of the day');

  // Fable 5.2 max writes one page (30 Dec 2026): its button comes with that page, beside Opus.
  const f = load('https://desk.test/', { feeds: [feed('2026-12-26', 'fable_writer'), ...FEEDS] });
  await until(() => /Made-up opus_writer 2026-12-26/.test(f.feedText()), 'Opus 5.6 still opens first');
  assert.deepEqual(f.seg(), ['Opus 5.6', 'Fable 5.2 max']); assert.ok(!f.$('#modelSeg').hidden, 'a second writer brings the row back');
  f.press('fable_writer');
  await until(() => /Made-up fable_writer 2026-12-26/.test(f.feedText()), 'Fable');

  // The other writers on the same notes: a button each; Carbon's, Antigravity's and Grok's pages show nowhere, also not under Others.
  const six = load('https://desk.test/', { feeds: [...['antigravity_writer', 'carbon_writer', 'grok_writer'].map((x) => feed('2026-12-26', x)), ...FEEDS] });
  await until(() => /Made-up opus_writer 2026-12-26/.test(six.feedText()), 'Opus 5.6 first');
  assert.deepEqual(six.seg(), ['Opus 5.6']);
  six.$('#sourceTabs [data-tab="olderpages"]').click(); six.press('gemini'); await until(() => /2026-12-25/.test(six.feedText()), 'Others');
  assert.equal(six.days('#feedDate').includes('2026-12-26'), false);

  // From 10:30 a missing Neon or Opus 5.6 page is said; before that, or with an unreadable list, nothing is.
  const gone = FEEDS.filter((x) => x.d < '2026-12-26');
  const late = load('https://desk.test/', { feeds: gone });
  await until(() => /Made-up opus_writer 2026-12-25/.test(late.feedText()), 'the day before');
  assert.match(late.$('#alertBar').textContent, /^No Neon or Opus 5.6 Macro Takeaways for Sat,? 26 Dec.*Latest: Neon Fri,? 25 Dec, Opus 5.6 Fri,? 25 Dec/);
    const early = load('https://desk.test/', { feeds: gone, now: '2026-12-26T02:29:00Z' });
  await until(() => /Made-up opus_writer/.test(early.feedText()), 'early'); assert.equal(early.$('#alertBar').hidden, true);
  const down = load('https://desk.test/', { fail: 'dash_feed_index' });
  await until(() => down.$('#retry-feed'), 'a retry'); assert.equal(down.$('#alertBar').hidden, true);
  // Opus alone has ended, so no later day misses it.
  const back = load('https://desk.test/', { now: '2026-12-31T02:30:00Z', feeds: [feed('2026-12-31', 'neon_writer'), feed('2026-12-31', 'opus_writer'), ...FEEDS] });
  await until(() => /2026-12-31/.test(back.feedText()), 'Thu 31 Dec'); assert.equal(back.$('#alertBar').hidden, true);

  // Links with one tab keep their switch and never show the new buttons, whatever is saved.
  for (const u of ['https://desk.test/?view=themes&k=abc', 'https://desk.test/?view=trades&k=abc']) {
    const s = load(u, { storage: { page: 'carbon', model: 'carbon', tab: 'olderpages', visitorName: 'Desk Reader' } });
    await new Promise((r) => setTimeout(r, 60));
    for (const m of ['antigravity_opus_writer', 'carbon', 'grok_writer', 'codex_writer', 'opus_writer', 'antigravity_writer', 'neon_writer', 'fable_writer']) assert.ok(s.$(`#modelSeg [data-model="${m}"]`).hidden, `${u} ${m}`);
    assert.ok([...s.d.querySelectorAll('.tt-about')].every((x) => x.hidden), u); assert.ok(!s.$('#app').classList.contains('notes-shut'), u);
    assert.ok(s.$('#briefSeg').hidden); for (const x of ['neonnews', 'olderpages', 'comparison']) assert.ok(s.$(`#sourceTabs [data-tab="${x}"]`).hidden, u);
  }
  // The whole-dashboard link (28 Dec 2026): the same tabs in the same order and the same writers as the signed-in view, on the same page.
  const mine = load('https://desk.test/', { feeds: [feed('2026-12-26', 'grok_writer'), ...FEEDS] }), seen = load('https://desk.test/?view=all&k=abcdefgh', { feeds: [feed('2026-12-26', 'grok_writer'), ...FEEDS], storage: { visitorName: 'Desk Reader', tradesDevice: 'd'.repeat(32) }, approved: true });
  for (const x of [mine, seen]) await until(() => /Made-up opus_writer 2026-12-26/.test(x.feedText()), 'Opus 5.6 first');
  const tabs = (x) => [...x.d.querySelectorAll('#mainTabs button, .subtabs button')].filter((b) => !b.hidden).map((b) => b.dataset.tab || b.dataset.group || b.id);
  assert.deepEqual(tabs(seen), tabs(mine).filter((t) => !['history', 'admin'].includes(t))); assert.ok(tabs(mine).includes('history')); assert.equal(tabs(mine).filter((t) => t !== 'admin').length, tabs(mine).length - 1, 'Admin is his alone');
  assert.deepEqual(seen.seg(), mine.seg()); assert.ok(!seen.$('#briefSeg').hidden && tabs(seen).includes('neonnews'));
  assert.ok(seen.$('#signout').hidden); assert.ok(seen.calls.every((k) => /^dash_(share_all|all_access)$/.test(k)), 'every read goes through the link\'s own door');
  console.log('three pages view: all checks passed');
  process.exit(0);
})().catch((e) => { console.error(e); process.exit(1); });
