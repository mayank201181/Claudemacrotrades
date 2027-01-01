// Gemini's Themes grouped by the age of the news (23 Dec 2026). Made-up text only; no digest text here.
// Run: cd tests && npm ci && node gemini_themes_view.test.cjs
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { JSDOM, VirtualConsole } = require('jsdom');
const site = path.join(__dirname, '..', 'site');
const read = (f) => fs.readFileSync(path.join(site, f), 'utf8');
// Arrays made inside jsdom belong to its own realm, so compare them as JSON.
const same = (a, b, m) => assert.equal(JSON.stringify(a), JSON.stringify(b), m);
const page = read('index.html').replace(/<script[^>]*><\/script>/g, '');

const NEW_THEMES = `<p><b>THEMES OF THE DAY</b></p>
<h3 style="color:#1e3a8a">NEW (last 24 hours)</h3>
<h4 style="color:#0f172a">THEME 1: Alpha bank raised its rate by 25bp</h4>
<p style="color:#1a1a1a">First sentence. As said in <b>Theme 2</b>, more follows.</p>
<p style="color:#64748b">Why here: new today · Next: 24 Dec, 09:00 SGT · Also in Attention: ALPHA, two-year high · Sources: <a href="https://news.test/a">News A</a></p>
<h4>THEME 2: Beta exports beat the forecast</h4><p>Body two.<br><span style="color:#64748b">Why here: new today</span></p>
<h3>SECOND DAY (1)</h3>
<p><b>THEME 3: Gamma talks go on.</b> Body three in the same paragraph.</p>
<h3>THIRD TO FIFTH DAY</h3>
<p>THEME 4: ${'Delta sentence without a bold headline. '.repeat(14)}</p>
<h3>RUNNING LONGER</h3>
<p><b>THEME 5:</b> <b>Epsilon strike</b> Body five. <b>New:</b> nothing.</p>
<p><b>Moved without a clear reason:</b> Zeta +2%</p>
<h4>ASIA RADAR</h4><p>KR | Eta item</p>`;
// The layout of 25 Dec as it is stored: <div> is kept as <p>, <small> loses its tag, the shell stays open at the cut.
const PAGE = `<p style="font-size:16px"><p style="font-size:24px;font-weight:700">Themes of the day</p>
<p>Friday 25 December 2026 · Gemini, Neon · 4 items, newest first.<br>Closes of Thursday.</p>
<h3>New in the last 24 hours (2)</h3>
<p><b>1. Alpha bank raised its rate by 25bp to 3.00%.</b> First sentence with <a href="https://news.test/i">a link</a>.<br>Second line.<br>new today · Wednesday 21:30 · Move: ALPHA +1% · Attention: ALPHA, two-year high · Sources: <a href="https://news.test/a">News A</a>, News B</p>
<p><b>2. Beta exports beat the forecast.</b> Body two.</p>
<h3>Forecasts that banks and others changed (1)</h3>
<p><b>3. House C sees 3 cuts instead of 2.</b> <a href="https://news.test/c">News C</a></p>
<h3>Other records, and highs and lows of three months or more (1)</h3>
<p><b>4. Gamma rate at 1.20%, the lowest since 2009.</b></p>
<h3>Next 48 hours, Singapore time</h3><p><b>Friday 25 December</b><br>07:30 Delta prices</p>
<h3>Key data</h3><p>Epsilon 3.1%, 2.8% expected</p>
<h3>What was read</h3><p>800 of 801 sources<br>On the page: 4</p>
<h3>Miscellaneous: shows, podcasts and newsletters not used above (2)</h3><h4>Podcasts: with a point that is not above (1)</h4>
<p>40% of zeta comes from one port. <a href="https://news.test/z">Zeta show: Episode 9</a> · 24 Dec</p><h4>YouTube: nothing for markets, title only (1)</h4><p><a href="https://news.test/y">Eta show: Cooking</a> · 24 Dec</p>`;
const OLD_THEMES = '<h3>Theme 1: Old one</h3><p><b>1. Mechanism:</b> m</p><h3>Theme 2: Old two</h3><p>n</p>';
const feed = (source, d, themes, extra = {}) => ({ family: 'takeaways', source, d, subject: `Edition ${source} ${d}`, sent_at: `${d}T00:00:00Z`, parsed_at: `${d}T00:05:00Z`,
  intro: '<p style="color:#0f172a">MACRO TAKEAWAYS header line</p><p><b>TOP LINE:</b> Alpha moved.</p>',
  sections: [{ title: '1. TRADE BOOK', html: '<p>Book text</p>' }, { title: '2. THE LAST 24H IN 60 SECONDS', html: extra.sixty || '<p>All of today&#39;s themes are in section 3: 2 new.</p>' },
    { title: '3. THEMES', html: themes }, { title: '8. CROSS-THEME SYNTHESIS & HONEST CAVEATS', html: '<p>Links</p>' }] });

function load(url, rows, storage = {}) {
  const dom = new JSDOM(page, { url, runScripts: 'outside-only', pretendToBeVisual: true, virtualConsole: new VirtualConsole() });
  const w = dom.window;
  for (const [k, v] of Object.entries(storage)) w.localStorage.setItem(k, v);
  w.matchMedia = () => ({ matches: false, addEventListener() {} });
  w.scrollTo = () => {};
  w.fetch = async () => ({ ok: false, status: 404, json: async () => null, text: async () => '' });
  w.DASH_CONFIG = { supabaseUrl: 'https://example.test', supabaseKey: 'test' };
  w.supabase = { createClient: () => ({
    rpc: async (k, a) => {
      if (k === 'dash_index') return { data: { digests: [], book: {} }, error: null };
      if (k === 'dash_feed_index') return { data: rows.map((x) => ({ d: x.d, sources: [x.source], family: x.family, sent_at: x.sent_at, parsed_at: x.parsed_at })), error: null };
      if (k === 'dash_feed') return { data: rows.filter((x) => x.d === a.p_d), error: null };
      return { data: [], error: null };
    },
    auth: { onAuthStateChange() {}, getSession: async () => ({ data: { session: { user: { email: 'owner@example.test' } } } }) },
  }) };
  for (const f of ['themes-view.js', 'gemini-themes.js', 'app.js']) w.eval(read(f));
  return { w, d: w.document };
}
async function until(fn, label) { for (let i = 0; i < 400; i++) { if (fn()) return; await new Promise((r) => setTimeout(r, 5)); } throw new Error(`timed out: ${label}`); }

(async () => {
  const { w, d } = load('https://desk.test/', []);
  const G = w.MacroDeskGeminiThemes;
  // --- the parser on its own ---
  const p = G.parse(NEW_THEMES);
  same([...p.groups].map((g) => [g.id, g.items.length]), [['new', 2], ['second', 1], ['third', 1], ['running', 1]]);
  const items = p.groups.flatMap((g) => [...g.items]);
  same(items.map((x) => x.n), ['1', '2', '3', '4', '5']);
  same(items.map((x) => x.title), ['Alpha bank raised its rate by 25bp', 'Beta exports beat the forecast', 'Gamma talks go on.', '', 'Epsilon strike']);
  assert.match(items[0].body.textContent, /As said in Theme 2, more follows/, 'a mention of another theme is not a heading');
  assert.equal(items[2].body.textContent.trim(), 'Body three in the same paragraph.');
  assert.match(items[3].body.textContent, /^Delta sentence/, 'the badge goes, the text stays');
  assert.match(items[4].body.textContent, /Body five\. New: nothing\./, 'a bold "New:" inside a sentence is not a group');
  assert.doesNotMatch(items[4].body.textContent, /Zeta|Eta/);
  same([...p.tail].map((x) => x.textContent.replace(/\s+/g, ' ').trim()), ['Moved without a clear reason: Zeta +2%', 'ASIA RADARKR | Eta item']);
  assert.equal(p.lead.textContent.trim(), '', 'the section label is not repeated');
  // Every word of the section is still on the page once, bar the labels that became headings.
  const out = d.createElement('div'); out.innerHTML = G.html(feed('neon', '2026-12-23', NEW_THEMES), { canGo: true });
  for (const word of ['Alpha bank', 'First sentence', 'Body two', 'Body three', 'Delta sentence', 'Body five', 'Zeta', 'Eta item', 'News A', 'Links', 'Book text', 'Alpha moved']) assert.ok(out.textContent.includes(word), word);
  assert.equal(out.textContent.split('Epsilon strike').length, 2, 'a headline prints once');
  assert.equal(out.querySelectorAll('.gt-body [style]').length, 0, "the email's own colours are dropped");
  assert.equal(out.querySelector('.gt-body a').getAttribute('href'), 'https://news.test/a');
  assert.equal(out.querySelectorAll('.gt-meta').length, 2);
  assert.doesNotMatch(out.textContent, /60 SECONDS|MACRO TAKEAWAYS header/, 'the one-line summary section and the mail header are left out');
  assert.equal([...out.querySelectorAll('.section-grid summary')].map((x) => x.textContent).join(' | '), '8. CROSS-THEME SYNTHESIS & HONEST CAVEATS | 1. TRADE BOOK');
  // The sources sit behind a button, with what each one said; the rest of the small line stays open.
  const src = out.querySelector('details.tt-src');
  assert.equal(src.querySelector('summary').textContent.trim(), 'Sources (1)');
  assert.equal(src.querySelector('.rich').textContent.trim(), 'News A');
  assert.match(src.previousElementSibling.textContent.replace(/\s+/g, ' '), /Also in Attention ALPHA, two-year high$/);
  const said = d.createElement('div');
  said.innerHTML = G.html(feed('neon', '2026-12-24', `<h3>NEW (last 24 hours)</h3><h4>THEME 1: Alpha</h4><p>Body one.</p>
    <p>Why here: day 2<br>What is new: a second bank joined<br>Priced: 12bp<br>Sources: <a href="https://news.test/a">News A</a>: up 25bp · <a href="https://news.test/b">Pod B, a guest</a>: no more this year</p>
    <h4>THEME 2: Beta</h4><p>The data sources: a survey. <b>Sources:</b> none given</p><p><b>ALSO NOTED</b></p><p>Small fact</p><p><b>WHAT WAS READ</b></p><p>YouTube: 9 of 9</p>`));
  same([...said.querySelectorAll('.tt-src')].map((x) => x.querySelector('.rich').textContent.replace(/\s+/g, ' ').trim()), ['News A: up 25bp · Pod B, a guest: no more this year', 'none given']);
  assert.match(said.querySelector('.gt-meta').textContent, /What is new: a second bank joinedPriced: 12bp/);
  assert.match(said.querySelectorAll('.gt-body')[1].textContent, /The data sources: a survey\./, 'only the last label counts');
  same([...said.querySelectorAll('.gt-tail .gt-body')].map((x) => x.textContent.replace(/\s+/g, ' ').trim()), ['ALSO NOTEDSmall fact', 'WHAT WAS READYouTube: 9 of 9']);
  // Layouts it must leave to the old view.
  assert.equal(G.html(feed('neon', '2026-12-22', OLD_THEMES)), null);
  assert.equal(G.html(feed('neon', '2026-12-22', '<h3>NEW (last 24 hours)</h3><p>No theme headings</p>')), null);
  assert.equal(G.html({ source: 'neon', sections: [] }), null);
  // Wording older editions really use: a "New:" label after another label, and a table cell that says "new".
  assert.equal(G.html(feed('neon', '2026-12-22', `${OLD_THEMES}<p><b>New vs echo.</b> <i>New:</i> x</p><table><tr><td><span>new</span></td></tr></table>`)), null);
  // A long 60-second section is kept, closed.
  const long = d.createElement('div'); long.innerHTML = G.html(feed('neon', '2026-12-23', NEW_THEMES, { sixty: `<p>${'Long item. '.repeat(60)}</p>` }));
  assert.ok([...long.querySelectorAll('.section-grid summary')].some((x) => /60 SECONDS/.test(x.textContent)));
  assert.equal(long.querySelector('[data-gt-go]'), null, 'no Attention button where that tab is not on the page');
  // Wrapped headings, other tags, a repeated group list on top and a missing first heading.
  const q = G.parse(`<div><p>NEW: 1</p><p>SECOND DAY: 1</p></div><div><p><b><span>NEW (LAST 24 HOURS):</span></b></p><div><p><strong>THEME 1 — Kappa</strong></p><p>k</p></div><p><b>SECOND DAY</b><br><b>THEME 2. Lambda</b><br>l</p></div>`);
  same([...q.groups].map((g) => [g.id, [...g.items].map((x) => `${x.n} ${x.title} ${x.body.textContent.trim()}`)]), [['new', ['1 Kappa k']], ['second', ['2 Lambda l']]]);
  const m = G.parse('<h4>THEME 1: Mu</h4><p>m</p><h3>SECOND DAY</h3><h4>THEME 2: Nu</h4><p>n</p>');
  same([...m.groups].map((g) => [g.label, g.items.length]), [['Themes', 1], ['Second day', 1]]);
  // --- the page layout since 25 Dec ---
  const e = { ...feed('neon', '2026-12-25', ''), intro: '', sections: [{ title: 'Overview', html: PAGE }, { title: '1. TRADE BOOK', html: '<p>Book text</p>' }, { title: '2. TAPE', html: '<p>Tape</p>' }] };
  const pg = G.pageOf(PAGE);
  same([...pg.groups].map((g) => [...g.items].map((x) => `${x.n}|${x.title}`)), [['1|Alpha bank raised its rate by 25bp to 3.00%.', '2|Beta exports beat the forecast.'], ['3|House C sees 3 cuts instead of 2.'], ['4|Gamma rate at 1.20%, the lowest since 2009.']]);
  same([...pg.parts].map((x) => x.label), ['Next 48 hours, Singapore time', 'Key data', 'What was read', 'Miscellaneous: shows, podcasts and newsletters not used above (2)']);
  const misc = d.createElement('div'); misc.innerHTML = G.html(e);
  const folds = [...misc.querySelectorAll('details.tt-fold')], last = folds.find((x) => /^Miscellaneous/.test(x.querySelector('summary').textContent));
  assert.ok(last && !last.open && last.querySelectorAll('a').length === 2, 'Miscellaneous stands closed, with its links');
  assert.ok(misc.querySelector('.tt-group').compareDocumentPosition(last) & 4, 'and after the items');
  const v = d.createElement('div'); v.innerHTML = G.html(e, { canGo: true });
  assert.equal(v.querySelector('[data-part]'), null, 'no small tabs'); assert.equal(v.querySelectorAll('.tt-days > .tt-group > h3').length, 3, 'every group under its heading');
  for (const word of ['Closes of Thursday', 'Delta prices', 'Epsilon 3.1%', '800 of 801']) assert.match(v.querySelector('[data-about]').textContent, new RegExp(word));
  assert.match(v.querySelector('.gt-item').textContent, /First sentence with a link\.Second line\./);
  assert.match(v.querySelector('.gt-item .gt-meta').textContent, /^new today · Wednesday 21:30 · Move: ALPHA \+1% · Attention ALPHA, two-year high$/);
  assert.equal(v.querySelector('.gt-item .tt-src .rich').textContent.trim(), 'News A, News B, news.test');
  assert.equal(v.querySelector('.gt-item .tt-btn').textContent, 'Sources (2)');
  assert.equal(v.querySelector('.gt-item').querySelectorAll('.tt-src .rich a').length, 2, 'a link of the text stands in the box too');
  const own = [...v.querySelectorAll('.gt-item')].find((x) => /House C/.test(x.textContent));
  assert.equal(own.querySelector('.tt-src').textContent.trim(), 'Sources (1)News C', 'an entry without a small line gets its box');
  const links = d.createElement('div');
  links.innerHTML = G.html({ ...e, sections: [{ title: '', html: PAGE.replace('Body two.', 'Said by <a href="https://x.com/someone/status/1234567">a post</a>, <a href="https://news.test/r">Reuters</a>, <a href="https://news.test/r">Reuters</a> and <a href="https://macro-desk-lake.vercel.app/?view=analogs&amp;chart=EURUSD">Price chart: EURUSD</a>.') }] });
  assert.equal(links.querySelectorAll('.gt-item')[1].querySelector('.tt-src .rich').textContent, '@someone on X, Reuters', 'once each, no price chart');
  links.innerHTML = G.html({ ...e, sections: [{ title: '', html: PAGE.replace('Body two.', 'Said by <a href="https://news.test/r">Reuters</a>, <a href="https://news.test/p">AP</a>.<br>new today · Sources: Reuters News, Reuters (no public link), AP') }] });
  assert.equal(links.querySelectorAll('.gt-item')[1].querySelector('.tt-src .rich').innerHTML, 'Reuters News, <a href="https://news.test/r">Reuters</a>, <a href="https://news.test/p">AP</a>', 'a bare name takes the link');
  for (const word of ['Closes of Thursday', 'Delta prices', 'Epsilon 3.1%', '800 of 801', 'Book text', 'Tape']) assert.equal(v.textContent.split(word).length, 2, word);
  assert.ok(G.html({ ...e, intro: PAGE, sections: e.sections.slice(1) }), 'a short page stands in the intro');
  assert.equal(G.pageOf('<p>Themes of the day</p><h3>Group</h3><p>no item</p>'), null);
  // A hybrid page is stored as one section: untitled, or under its own title.
  for (const title of ['', 'Themes of the day']) {
    const one = d.createElement('div'); one.innerHTML = G.html({ ...e, sections: [{ title, html: title ? PAGE.replace(/themes of the day/i, '') : PAGE }] });
    assert.equal(one.querySelectorAll('.gt-item').length, 4, `one section titled "${title}"`);
  }
  const noTab = d.createElement('div'); noTab.innerHTML = G.html(e); assert.equal(noTab.querySelector('[data-gt-go]'), null);
  // --- in the app: the new edition by age, the older one as before ---
  const o = load('https://desk.test/', [feed('neon', '2026-12-23', NEW_THEMES), feed('neon', '2026-12-22', OLD_THEMES)], { tab: 'olderpages' });
  await until(() => !o.d.querySelector('#app').hidden, 'owner app');
  o.d.querySelector('#modelSeg [data-model="gemini"]').click();
  await until(() => o.d.querySelector('#feedBody .tt-group'), 'new layout drawn');
  const jumps = [...o.d.querySelectorAll('#feedBody [data-gt-jump]')];
  same(jumps.map((b) => b.textContent), ['New 2', 'Second day 1', 'Third to fifth day 1', 'Running longer 1']);
  let to = null; o.w.scrollTo = (x) => { to = x.top; };
  const third = o.d.getElementById('gt-neon-0-2'); third.getBoundingClientRect = () => ({ top: 700 });
  Object.defineProperty(o.d.querySelector('.topbar'), 'offsetHeight', { value: 105 });
  jumps[2].click(); assert.equal(to, 585, 'a jump stops below the top bar');
  o.d.querySelector('#feedPrev').click();
  await until(() => o.d.querySelector('#feedBody article.theme'), 'old layout drawn');
  assert.equal(o.d.querySelector('#feedBody .tt-group'), null);
  assert.match(o.d.querySelector('#feedBody').textContent, /The last 24h in 60 seconds[\s\S]*1\. Old one/);
  o.d.querySelector('#feedNext').click();
  await until(() => o.d.querySelector('#feedBody [data-gt-go]'), 'back on the new edition');
  o.d.querySelector('#feedBody [data-gt-go]').click();
  assert.ok(o.d.querySelector('#analyticsTabs [data-tab="attention"]').classList.contains('active'), 'the tag opens Attention');
  console.log('ok gemini themes by age');
  process.exit(0);
})().catch((e) => { console.error(e); process.exit(1); });
