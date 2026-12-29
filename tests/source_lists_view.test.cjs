// The Antigravity, Grok and Codex buttons on YouTube, Podcast and Substack (owner's asks, 25 and 28 Dec 2026). Made-up rows only.
// Run: cd tests && npm ci && node source_lists_view.test.cjs
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { JSDOM, VirtualConsole } = require('jsdom');
const site = path.join(__dirname, '..', 'site');
const read = (f) => fs.readFileSync(path.join(site, f), 'utf8');
const shell = read('index.html').replace(/<script[^>]*><\/script>/g, '');
const row = (source, d) => ({ gmail_id: source + d, family: 'youtube', source, d, subject: source, sent_at: `${d}T21:00:00Z`, parsed_at: `${d}T21:05:00Z`, intro: '', sections: [{ title: 'Overview', html: `<p>${source} digest of ${d}</p>` }] });
const src = (n, url = `https://youtu.be/${n}`) => [`Show ${n}`, `Title ${n}`, '25 Dec 01:00', url];
const LIST = { d: '2026-12-25', family: 'youtube', built_at: '2026-12-25T01:20:00Z', read: 12, note: '12 videos read',
  groups: [{ t: 'Rates', items: [['Alpha says <b>x</b> & y.', [src('a'), src('b', ''), src('c'), src('d')]], ...[1, 2, 3, 4, 5, 6].map((n) => [`Line ${n}.`, [src('r' + n)]])] }, { t: 'Oil', items: [['Bad link.', [src('z', 'javascript:alert(1)')]]] }],
  other: [['A film review.', [src('f')]]], none: [src('q')] };
const GROK = { read: 1, note: '1 video read by Grok', groups: [{ t: 'Rates', items: [['Grok line.', [src('g')], ['Fact <i>one</i>', 'View two']]] }], other: [], none: [] };
async function until(fn, label) { for (let i = 0; i < 400; i++) { if (fn()) return; await new Promise((r) => setTimeout(r, 5)); } throw new Error('timed out: ' + label); }
function load(url, { lists = [{ d: '2026-12-25', family: 'youtube', built_at: LIST.built_at }], fail = '', session = { user: { email: 'owner@example.test' } } } = {}) {
  const w = new JSDOM(shell, { url, runScripts: 'outside-only', pretendToBeVisual: true, virtualConsole: new VirtualConsole() }).window, calls = [];
  const RealDate = w.Date, at = Date.parse('2026-12-25T08:00:00Z');
  w.Date = class extends RealDate { constructor(...a) { if (a.length) super(...a); else super(at); } static now() { return at; } };
  w.localStorage.setItem('tab', 'youtube');
  w.matchMedia = () => ({ matches: false, addEventListener() {} }); w.scrollTo = () => {};
  w.fetch = async () => ({ ok: false, status: 404, json: async () => null, text: async () => '' });
  w.DASH_CONFIG = { supabaseUrl: 'https://example.test', supabaseKey: 'test' };
  w.supabase = { createClient: () => ({
    rpc: async (k, a) => { calls.push(k); if (k === fail) return { data: null, error: { message: 'no' } };
      const data = { dash_index: { digests: [], book: {} }, dash_feed_index: a?.p_family === 'youtube' ? [{ d: '2026-12-25', sources: ['gemini', 'opus'] }, { d: '2026-12-24', sources: ['gemini', 'opus'] }] : [],
        dash_feed: a?.p_family === 'youtube' ? [row('gemini', a.p_d), row('opus', a.p_d)] : [], dash_source_lists: lists, dash_source_list: a?.p_family === 'youtube_grok' ? GROK : LIST };
      return { data: k in data ? structuredClone(data[k]) : [], error: null }; },
    auth: { onAuthStateChange() {}, getSession: async () => ({ data: { session } }) } }) };
  for (const k of ['Vol', 'Positioning', 'AttentionTab', 'Trend']) w['MacroDesk' + k] = { render() {}, unmount() {} };
  for (const f of ['themes-view.js', 'gemini-themes.js', 'theme-pages.js', 'source-lists.js', 'app.js']) w.eval(read(f));
  const d = w.document, $ = (s) => d.querySelector(s);
  return { w, d, $, calls, body: () => $('#feedBody').textContent, names: () => [...d.querySelectorAll('#sourceSeg button')].map((b) => b.textContent) };
}
(async () => {
  const o = load('https://desk.test/'), { $, d } = o;
  await until(() => /digest of 2026-12-25/.test(o.body()), 'the tab as before');
  assert.deepEqual(o.names(), ['Gemini', 'Opus 5.6', 'Antigravity']);
  assert.notEqual($('#sourceSeg .active').textContent, 'Antigravity', 'the tab still opens on a digest');
  assert.equal(o.calls.includes('dash_source_list'), false, 'the list is read only when it is asked for');
  $('#sourceSeg [data-src="antigravity"]').click();
  await until(() => /Alpha says/.test(o.body()), 'the list');
  assert.match($('#feedMeta').textContent, /Viewing Antigravity · 2026-12-25 · on the dashboard since 2026-12-25 09:20 SGT/);
  assert.match(o.body(), /Alpha says <b>x<\/b> & y\./, 'text is escaped');
  assert.deepEqual([...d.querySelectorAll('#feedBody h3')].map((x) => x.textContent), ['Rates 10', 'Oil 1']);
  assert.equal(d.querySelectorAll('#feedBody .sl-more .sl-item').length, 1); assert.match($('.sl-item details').textContent, /1 more on this[\s\S]*Show d/); assert.match($('.sl-more summary').textContent, /1 more/);
  assert.equal($('#feedBody a[href^="javascript"]'), null); assert.equal($('#feedBody a').getAttribute('href'), 'https://youtu.be/a');
  assert.match(o.body(), /Not about markets 1[\s\S]*A film review[\s\S]*title only 1[\s\S]*Show q/);
  for (const b of d.querySelectorAll('#feedBody [data-gt-jump]')) assert.ok(d.getElementById(b.dataset.gtJump));
  // A day without a list has the two digests, and going back finds the list again.
  $('#feedDate').value = '2026-12-24'; $('#feedDate').dispatchEvent(new o.w.Event('change'));
  await until(() => /digest of 2026-12-24/.test(o.body()), 'the day before'); assert.deepEqual(o.names(), ['Gemini', 'Opus 5.6']);
  // Grok's and Codex's lists have a button each, with what they noted under every show; a podcast list stays off YouTube.
  const g = load('https://desk.test/', { lists: ['youtube', 'youtube_grok', 'youtube_codex', 'youtube_neon', 'youtube_carbon', 'podcast_grok', 'youtube_other'].map((family) => ({ d: '2026-12-25', family, built_at: LIST.built_at })) });
  await until(() => /digest of 2026-12-25/.test(g.body()), 'with three lists');
  assert.deepEqual(g.names(), ['Gemini', 'Opus 5.6', 'Antigravity', 'Grok', 'Codex', 'Neon'], 'Carbon is hidden since 29 Dec');
  g.$('#sourceSeg [data-src="grok"]').click();
  await until(() => /Grok line/.test(g.body()), "Grok's list");
  assert.match(g.body(), /2 noted[\s\S]*Fact <i>one<\/i>[\s\S]*View two/); assert.match(g.$('#feedMeta').textContent, /Viewing Grok · 2026-12-25 · on the dashboard since/);
  // The lists cannot be read: the tab works as before.
  const f = load('https://desk.test/', { fail: 'dash_source_lists' });
  await until(() => /digest of 2026-12-25/.test(f.body()), 'without lists'); assert.deepEqual(f.names(), ['Gemini', 'Opus 5.6']);
  // A link with one tab never asks for them.
  const s = load('https://desk.test/?view=grok&k=abc', { session: null });
  await new Promise((r) => setTimeout(r, 300));
  assert.equal(s.calls.some((k) => /source_list/.test(k)), false);
  console.log('source lists view: all checks passed');
  process.exit(0);
})().catch((e) => { console.error(e); process.exit(1); });
