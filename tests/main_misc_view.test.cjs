// The small tabs of each Themes page by the age of the news, and a page made again on the same day (owner's asks, 25 Dec 2026).
// Made-up rows only; no page text here. Run: cd tests && npm ci && node main_misc_view.test.cjs
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { JSDOM, VirtualConsole } = require('jsdom');
const site = path.join(__dirname, '..', 'site');
const read = (f) => fs.readFileSync(path.join(site, f), 'utf8');
const shell = read('index.html').replace(/<script[^>]*><\/script>/g, '');
const mail = (name, miss, head = 'Can miss, one line each (2)') => `<p>Themes of the day</p><p>Made up, ${name}.</p><h3>New in the last 24 hours (2)</h3>
<p><b>1. Alpha rose.</b> Text.<br>Must read · why</p><p><b>2. Beta fell.</b> Text.<br>Good to know</p>
<h3>Second day (1)</h3><p><b>3. Gamma held.</b> Text.<br>Must read</p>
${miss ? `<h3>Other records, and highs and lows (1)</h3><p><b>4. Delta at a low.</b></p><h3>${head}</h3><p><b>5. Epsilon line.</b></p><p><b>6. Zeta line.</b></p>` : '<h3>Also seen, one line each (1)</h3><p><b>4. Old layout line.</b></p>'}
<h3>Next 48 hours, Singapore time</h3><p>07:30 Eta prices</p><h3>Key data</h3><p>Theta 1.0%</p>
<h3>Miscellaneous: shows not used above (1)</h3><p>Iota show</p>`;
const row = (id, source, at, html, d = '2026-12-25') => ({ gmail_id: id, family: 'takeaways', source, d, subject: `Mail ${id}`, sent_at: at, parsed_at: at, intro: '', sections: [{ title: '', html }] });
const FEEDS = [row('c1', 'carbon', '2026-12-25T00:55:00Z', mail('carbon morning')), row('c2', 'carbon', '2026-12-25T07:40:00Z', mail('carbon again', true)),
  row('a1', 'antigravity_opus_writer', '2026-12-25T01:09:00Z', mail('antigravity morning'))];
// The labels are never printed (15:21 the same day); the marker heading is "Misc (n)" from the next page on.
const LABELS = /must read|good to know|can miss/i;
const it = (n, g, pile) => ({ n, g, b: '', day: 'New', why: pile, age: '', src: [] });
const PAGES = [{ d: '2026-12-25', model: 'opus', effort: 'high', built_at: '2026-12-25T01:30:00Z', title: 'Opus page', key: 'Key line', left: [{ t: 'Left out', who: 'Wire', why: 'Echo' }],
  groups: [{ id: 'new', short: 'New', label: 'New in the last 24 hours', items: [it(1, 'Kappa.', 'Must read')] }, { id: 'also', label: 'Can miss, one line each', short: 'Can miss', items: [it(2, 'Lambda.', '')] }] }];
async function until(fn, label) { for (let i = 0; i < 400; i++) { if (fn()) return; await new Promise((r) => setTimeout(r, 5)); } throw new Error('timed out: ' + label); }
function load(page) {
  const w = new JSDOM(shell, { url: 'https://desk.test/', runScripts: 'outside-only', pretendToBeVisual: true, virtualConsole: new VirtualConsole() }).window;
  const RealDate = w.Date, at = Date.parse('2026-12-25T08:00:00Z');
  w.Date = class extends RealDate { constructor(...a) { if (a.length) super(...a); else super(at); } static now() { return at; } };
  w.sessionStorage.setItem('page', page);
  w.matchMedia = () => ({ matches: false, addEventListener() {} }); w.scrollTo = () => {};
  w.fetch = async () => ({ ok: false, status: 404, json: async () => null, text: async () => '' });
  w.DASH_CONFIG = { supabaseUrl: 'https://example.test', supabaseKey: 'test' };
  w.supabase = { createClient: () => ({
    rpc: async (k, a) => { const data = { dash_index: { digests: [], book: {} }, dash_theme_pages: PAGES.map(({ d, model, effort, built_at }) => ({ d, model, effort, built_at })),
      dash_theme_page: PAGES.find((x) => x.model === a?.p_model && x.d === a?.p_d) ?? null,
      dash_feed_index: a?.p_family === 'takeaways' ? [{ d: '2026-12-25', sources: ['antigravity_opus_writer', 'carbon'] }] : [], dash_feed: a?.p_family === 'takeaways' ? FEEDS : [] };
    return { data: k in data ? data[k] : [], error: null }; },
    auth: { onAuthStateChange() {}, getSession: async () => ({ data: { session: { user: { email: 'owner@example.test' } } } }) } }) };
  for (const k of ['Vol', 'Positioning', 'AttentionTab']) w['MacroDesk' + k] = { render() {}, unmount() {} };
  for (const f of ['themes-view.js', 'gemini-themes.js', 'theme-pages.js', 'app.js']) w.eval(read(f));
  const $ = (s) => w.document.querySelector(s), part = (b, p) => $(`${b} [data-part-body="${p}"]`);
  return { w, $, part, press: (m) => $(`#modelSeg [data-model="${m}"]`).click(), body: () => $('#feedBody').textContent,
    tabs: (b) => [...w.document.querySelectorAll(`${b} [data-part]`)].map((x) => x.textContent), open: (b) => [...w.document.querySelectorAll(`${b} [data-part-body]:not([hidden])`)].map((x) => x.dataset.partBody) };
}
(async () => {
  // The newest mail of the day opens on New.
  const o = load('carbon'), { $, part } = o;
  await until(() => /carbon again/.test(o.body()), 'the newest Carbon page');
  assert.equal(/carbon morning/.test(o.body()), false, 'one page at a time');
  assert.deepEqual(o.tabs('#feedBody'), ['New 2', '2nd day 1', '3rd to 5th day 0', 'Longer 0', 'Misc 3']); assert.deepEqual(o.open('#feedBody'), ['new']);
  assert.match(part('#feedBody', 'new').textContent, /^\s*1 Alpha rose[\s\S]*Beta fell/); assert.match(part('#feedBody', 'd2').textContent, /Gamma held/);
  assert.match($('#feedBody div[data-about]').textContent, /Made up, carbon again[\s\S]*Next 48 hours[\s\S]*Theta/);
  assert.doesNotMatch(part('#feedBody', 'new').textContent, /Gamma|Delta|Epsilon|Iota|Theta|New in the last/);
  assert.match(part('#feedBody', 'misc').textContent, /Delta at a low[\s\S]*Epsilon line[\s\S]*Zeta line[\s\S]*Iota show/);
  assert.doesNotMatch(o.body(), LABELS, 'no label on the page'); assert.match(o.body(), /Text\.\s*why/, 'the reason stays');
  assert.doesNotMatch(o.body(), /·\s*why|One line each\s*,/); assert.match(part('#feedBody', 'misc').textContent, /One line each 2/);
  const V = o.w.MacroDeskThemes, el = o.w.document.createElement('p');
  // Every heading of the pages finds its tab; one that is not known stays with the group above it; no age, no tabs.
  const ages = (...l) => V.ages(l.map((label) => ({ label })))?.map((t) => `${t.id}:${t.groups.map((g) => l.indexOf(g.label)).join('')}`).join(' ');
  assert.equal(ages('New since the last trading day', 'Shown before, since its market last traded', 'Forecasts that banks and others changed', 'Second day', 'Third to fifth day', 'Running longer: what is new', 'Something else', 'Other records, and highs', 'Also seen, one line each', 'Misc'), 'new:012 d2:3 d3:4 run:56 misc:789');
  assert.equal(ages('Themes', 'Other records'), undefined);
  // New empty: the first tab with stories opens, and an empty one cannot be pressed.
  el.innerHTML = V.parts('k', [{ id: 'new', name: 'New', n: 0, html: '' }, { id: 'd2', name: '2nd day', n: 2, html: 'x' }]);
  assert.equal(el.querySelector('[data-part="new"]').disabled, true); assert.equal(el.querySelector('[data-part-body="d2"]').hidden, false); assert.equal(el.querySelector('.active').dataset.part, 'd2');
  assert.equal(V.plain('it weakens the budget · Good to know'), 'it weakens the budget'); assert.equal(V.plain('Must read'), '');
  assert.equal(V.plain('A report traders must read · Move 2.1'), 'A report traders must read · Move 2.1');
  el.innerHTML = '<b>Must read</b> · the reason, <a>good to know if true</a>'; assert.equal(V.unlabel(el).textContent.trim(), 'the reason, good to know if true');
  const again = o.w.MacroDeskGeminiThemes.html(row('c3', 'carbon', '2026-12-25T08:00:00Z', mail('new heading', true, 'Misc (2)')));
  assert.match(again, /data-part="misc"[^>]*>Misc <small>3</); assert.doesNotMatch(again, LABELS);
  // Every jump button leads to a group of its own part.
  for (const b of o.w.document.querySelectorAll('#feedBody [data-gt-jump]')) assert.ok(b.closest('[data-part-body]').contains(o.w.document.getElementById(b.dataset.gtJump)));
  $('#feedBody [data-part="misc"]').click();
  assert.equal(part('#feedBody', 'new').hidden, true); assert.equal(part('#feedBody', 'misc').hidden, false);
  assert.equal($('#feedBody [data-part="misc"]').getAttribute('aria-pressed'), 'true');

  // The morning's page: one press from Notes & data, and one press back to the newest.
  assert.match($('.rest-note[data-about]').textContent, /Made again, mailed 15:40 SGT\. Show the page of 08:55 SGT/);
  $('#feedBody [data-mail="c1"]').click();
  await until(() => /carbon morning/.test(o.body()), 'the morning page');
  assert.match(part('#feedBody', 'misc').textContent, /Old layout line/, 'a page without the marker has the same tabs');
  assert.equal($('.rest-note').hasAttribute('data-about'), false); assert.match($('.rest-note').textContent, /Earlier page of this day, mailed 08:55 SGT/);
  $('#latestPage').click();
  await until(() => /carbon again/.test(o.body()), 'back to the newest');
  assert.deepEqual(o.open('#feedBody'), ['new'], 'another page opens on New');

  // A page made once has no note.
  o.press('antigravity_opus_writer');
  await until(() => /antigravity morning/.test(o.body()), 'Antigravity + Opus');
  assert.equal($('#feedBody .rest-note'), null);

  // The Opus page as data has the same tabs.
  o.press('opus');
  await until(() => /Kappa/.test($('#themesBody').textContent), 'Opus page');
  assert.match(part('#themesBody', 'new').textContent, /Kappa/); assert.match($('#themesBody [data-about]').textContent, /Key line/); assert.match(part('#themesBody', 'misc').textContent, /Lambda[\s\S]*Left out/);
  assert.doesNotMatch($('#themesBody').textContent, LABELS);
  assert.deepEqual(o.open('#themesBody'), ['new']); assert.doesNotMatch(part('#themesBody', 'new').textContent, /Lambda|Left out/);
  o.press('carbon');
  await until(() => /carbon again/.test(o.body()), 'Carbon again');
  assert.deepEqual(o.open('#feedBody'), ['new']);
  console.log('themes tabs by age: all checks passed');
  process.exit(0);
})().catch((e) => { console.error(e); process.exit(1); });
