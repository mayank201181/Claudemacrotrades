// "All shows read" under the digests of YouTube and Podcast (his yes, 1 Jan 2027): closed, read when opened, searchable, and the
// landing of a News link whose show the digests do not have. Made-up rows, no network.
// node tests/all_shows_browser.cjs [SCREENSHOT_DIR [PAYLOAD.json]]   (a payload of the day, for a look only)
'use strict';
const { chromium } = require('playwright');
const assert = require('node:assert/strict');
const fs = require('node:fs'), path = require('node:path');
const site = path.join(__dirname, '..', 'site'), [, , shots, real] = process.argv;
const D = '2027-01-01', OLD = '2026-12-30', NOW = Date.parse(`${D}T07:00:00Z`);
const id = (n) => `madeup-${String(n).padStart(4, '0')}`;
const made = (n, mk) => [`Channel ${n}`, `Title ${n}`, '1 Jan 06:00', `https://youtu.be/${id(n)}`, [`Made-up summary ${n} on a made-up subject.`], mk, 'topic'];
const SHOWS = { read: 102, note: 'x', groups: [], shows: real ? JSON.parse(fs.readFileSync(real)).shows : [
  ['Alpha <b>TV</b>', 'Long tape', '1 Jan 05:00', `https://youtu.be/${id(900)}`, ['First part on the José effect.', 'Second part.', 'Third part, on EUR/USD.'], 1, 'Vincent Made-up,euro'],
  ...Array.from({ length: 60 }, (_, n) => made(n, 1)), ...Array.from({ length: 41 }, (_, n) => made(100 + n, 0))] };
const row = (source, d) => ({ family: 'youtube', source, d, gmail_id: source + d, subject: 'Made-up digest', sent_at: `${d}T00:10:00Z`, parsed_at: `${d}T00:15:00Z`, intro: '',
  sections: [{ title: 'The take', html: '<p><a href="https://youtu.be/indigest_-1">In the digest</a> made-up words</p>' }, { title: 'Another', html: '<p>More words.</p>' }] });
(async () => {
  const browser = await chromium.launch();
  async function open(width, at = '', fail = false) {
    const ctx = await browser.newContext({ viewport: { width, height: 844 }, deviceScaleFactor: 1, hasTouch: width < 600 }), page = await ctx.newPage(), errors = [], calls = [];
    const box = { fail };
    await ctx.exposeFunction('answer', (fn, a) => {
      calls.push(fn);
      if (box.fail && fn === 'dash_source_list') return { error: { message: 'no' } };
      const yt = a?.p_family === 'youtube', x = { dash_index: { digests: [], book: {} }, dash_theme_pages: [], dash_trades: { trades: [], tested: [], book: {} }, dash_feed_index: yt ? [D, OLD].map((d) => ({ d, sources: ['gemini', 'opus'] })) : [],
        dash_feed: yt ? [row('gemini', a.p_d), row('opus', a.p_d)] : [], dash_source_lists: [D, OLD].map((d) => ({ family: 'youtube_codex', d, built_at: `${d}T01:00:00Z` })),
        dash_source_list: a?.p_d === D ? SHOWS : { read: 1, groups: [{ t: 'Rates', items: [['Old form.', [['A show', 'A title', '', '']]]] }] } }[fn];
      return x === undefined ? { error: { message: 'none' } } : { data: x };
    });
    page.on('pageerror', (e) => errors.push(e.message));
    await page.route('**/*', (r) => {
      const u = new URL(r.request().url());
      if (u.hostname !== 'desk.invalid') return u.pathname.includes('supabase') ? r.fulfill({ contentType: 'text/javascript', body: `window.supabase = { createClient: () => ({ auth: { getSession: async () => ({ data: { session: { user: { email: 'x' } } } }), onAuthStateChange() {} }, rpc: (f, a) => window.answer(f, a) }) };` }) : r.abort();
      const f = path.join(site, u.pathname === '/' ? 'index.html' : u.pathname);
      return fs.existsSync(f) ? r.fulfill({ path: f }) : r.abort();
    });
    await page.addInitScript((now) => { const at = performance.now(); Date.now = () => now + performance.now() - at; }, NOW);
    await page.goto('https://desk.invalid/' + at);
    await page.waitForSelector('#feedBody >> text=made-up words', { state: 'attached' });
    return { page, errors, calls, ctx, box };
  }
  const seen = (page) => page.$$eval('#allShows .sl-item', (x) => x.filter((e) => e.checkVisibility()).length);
  const fits = async (page) => assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), 'no sideways scroll');
  const shot = async (page, name) => { if (shots) await page.screenshot({ path: path.join(shots, `${name}.png`) }); };
  const n = SHOWS.shows.length, mk = SHOWS.shows.filter((x) => x[5]).length;
  for (const width of [390, 1280]) {
    const { page, errors, calls, ctx, box } = await open(width, '?tab=youtube', true);
    assert.equal(await page.$eval('#allShows', (x) => x.open), false, 'closed by default');
    assert(await page.$eval('#allShows', (x) => x === x.parentElement.lastElementChild), 'under the digest');
    assert(!calls.includes('dash_source_list'), 'read only when it is opened');
    await shot(page, `closed-${width}`);
    await page.click('#toAllShows'); await page.waitForSelector('#allShows >> text=could not be read');
    box.fail = false; await page.click('#allShows > summary'); await page.click('#allShows > summary');
    await page.waitForSelector('#allShows input'); await fits(page);
    assert.match(await page.innerText('#allShows'), /Codex's own summaries[\s\S]*Opus has not checked them against the transcripts/);
    assert.equal(await page.$$eval('#allShows .sl-item', (x) => x.length), n); assert.equal(await seen(page), Math.min(40, mk) + Math.min(40, n - mk));
    await page.$eval('#allShows', (x) => x.scrollIntoView()); await shot(page, `open-${width}`);
    if (!real) {
      assert.equal(await page.$('#allShows .sl-item b b'), null, 'escaped');
      for (const [q, want] of [['summary 140', 1], ['vincent', 1], ['jose eurusd', 1], ['madeup', 0], ['made', 102], ['', 80]]) { await page.fill('#allShows input', q); assert.equal(await seen(page), want, q); }
      await page.fill('#allShows input', 'nothing like it'); assert.match(await page.innerText('#allShows'), /No show found/);
    } else { await page.fill('#allShows input', 'collum'); await shot(page, `find-${width}`); }
    await fits(page);
    // The Codex button opens the same list; a day before it began keeps the old form, on the button alone.
    await page.click('#sourceSeg [data-src="codex"]'); await page.waitForSelector('#feedBody > .sl-shows input'); await fits(page);
    await page.selectOption('#feedDate', OLD); await page.waitForSelector('#feedBody >> text=Old form.');
    await page.click('#sourceSeg [data-src="opus"]'); await page.waitForSelector('#feedBody >> text=made-up words'); assert.equal(await page.$('#allShows'), null);
    assert.deepEqual(errors, []); await ctx.close();
  }
  // Links of News: a show far down the list, one in the digest, one in neither.
  const far = SHOWS.shows[real ? 500 : 50], key = far[3].slice(-11);
  for (const [k, says] of [[key, /Codex's summary of the show you came for\. Opus has not checked it/], ['indigest_-1', /^The summary of the show you came for/], ['nowhere_-11', /not in the summaries/]]) {
    const { page, errors, ctx } = await open(390, `?tab=youtube&show=${k}&d=${D}`);
    await page.waitForSelector('.dl-note a'); await page.waitForTimeout(700);
    assert.match(await page.innerText('.dl-note'), says); await fits(page); await shot(page, `link-${k}`);
    if (k === key) { const b = await page.$eval('.dl-note', (x) => ({ t: x.previousElementSibling.textContent, y: x.previousElementSibling.getBoundingClientRect().top })); assert(b.t.includes(far[1]), b.t); assert(b.y >= 0 && b.y < 500, `at ${b.y}`); }
    else assert.equal(await page.$eval('#allShows', (x) => x.open), false);
    assert.deepEqual(errors, []); await ctx.close();
  }
  await browser.close(); console.log('all shows: closed, searchable, reached from News OK');
})().catch((e) => { console.error(e); process.exit(1); });
