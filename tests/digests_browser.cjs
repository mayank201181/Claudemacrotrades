// Podcast and YouTube as main tabs (his ask, 30 Dec 2026): the Opus digest opens first, what stands before its first words is
// closed behind "Notes & data", one line of warning stays in sight. Made-up rows, no network.
// node tests/digests_browser.cjs [SCREENSHOT_DIR]
'use strict';
const { chromium } = require('playwright');
const assert = require('node:assert/strict');
const fs = require('node:fs'), path = require('node:path');
const site = path.join(__dirname, '..', 'site'), shots = process.argv[2];
const DAYS = ['2026-12-30', '2026-12-29', '2026-12-28', '2026-12-27', '2026-12-26'], D = DAYS[0], NOW = Date.parse(`${D}T14:00:00Z`);
const sec = (title, n = 3) => ({ title, html: `<p>${`Made-up words under ${title}. `.repeat(12 * n)}</p>` });
const INTRO = {
  youtube: { opus: '<p style="color:#1a1a1a">\r\n<p>[Opus] Window 1 to 2 · 400 channels · <b>58 items digested</b>, all from transcripts. No hand-off exists for 28 December, so Sunday\'s videos are not covered here.</p><p>Reading key: <span>yellow</span> = skim layer · 🔴 = stale since recording.</p><p>🔴 <b>Most of these tapes were made before the auction, which went badly.</b> It cleared at <b>4.985%</b>.</p>',
    gemini: '<p>\r\n<p>Wednesday · 51 episodes</p><p><b>ADMIN FLAGS</b><ul><li>closes_latest: 22.8h old, NOT stale; PAIR MISMATCH/STALE omitted</li></ul></p><p><b>Desk Synthesis:</b> The made-up story of the day.</p>' },
  podcast: { opus: '<p><b>Bold text is the skim layer</b>.</p><p>Run stats: 6 episodes, all digested · 0 still processing · nothing outstanding.</p>',
    gemini: '<p>Podcast Digest · 5 episodes · <span>closes_latest stale (&gt;20h)</span></p>' },
};
const row = (family, source, d) => ({ family, source, d, gmail_id: `${family}-${source}-${d}`, subject: 'Made-up digest', sent_at: `${d}T00:10:00Z`, parsed_at: `${d}T00:15:00Z`,
  intro: INTRO[family][source], sections: source === 'opus' ? [d === DAYS[1] ? TAKE : sec('The take'), sec('Stance shifts vs ledger'), ...(d === DAYS[1] && family === 'youtube' ? [PART] : []), sec('1. A show', 20), sec('2. Another show', 60)]
    : [sec('Market Snapshot'), d === DAYS[1] ? { title: 'Neon show', html: `<p><a href="https://www.youtube.com/watch?v=neonshow-_1">Watch on YouTube</a></p>` + sec('x', 9).html } : sec('Part 1')] });
// Yesterday's digest holds the shows that a News link may name.
const TAKE = { title: 'The take', html: sec('The take', 30).html + '<p>1. <a href="https://podcasts.apple.com/us/podcast/x/id1?i=1000810273712">One</a></p><p>2. <a href="https://podcasts.apple.com/us/podcast/x/id1?i=1000810290604">Two</a></p><p>3. <a href="https://youtu.be/headshow_-1">Head</a></p><p>4. <a href="https://youtu.be/linesho_w-1?t=9">Line only</a></p>' };
const PART = { title: 'PART 1', html: sec('Part', 20).html + '<h3>Rates: <a href="https://youtu.be/headshow_-1">Head</a>, with <a href="https://youtu.be/linesho_w-1">Line only</a></h3><p>Long words.</p>' + sec('the heading', 60).html };
const LIST = { read: 3, note: 'Made-up note of the reader.', groups: [{ t: 'Rates', items: [['A made-up takeaway.', [['A show', 'A title', D, '']]]] }], other: [], none: [] };

(async () => {
  const browser = await chromium.launch();
  await Promise.all([run(390), run(1280), late(), shows()]);
  await browser.close();
  console.log('digests: Opus first, notes closed, warnings in sight OK');

  async function open(width, store = {}, days = DAYS, at = '') {
    const answer = (fn, a) => {
      const x = { dash_index: { digests: [], book: { gemini: { updated: '2026-12-22' } } }, dash_theme_pages: [], dash_trades: { trades: [], tested: [], book: {} },
        dash_feed_index: INTRO[a?.p_family] ? DAYS.map((d) => ({ d, sources: days.includes(d) ? ['gemini', 'opus'] : ['gemini'] })) : [],
        dash_feed: INTRO[a?.p_family] ? ['gemini', ...(days.includes(a.p_d) ? ['opus'] : [])].map((s) => row(a.p_family, s, a.p_d)) : [],
        dash_source_lists: [['youtube', D], ['youtube_neon', D], ['youtube_carbon', D], ['youtube_codex', D], ['youtube_grok', DAYS[1]], ['podcast_grok', D], ['podcast_codex', D]].map(([family, d]) => ({ family, d, built_at: `${d}T01:00:00Z` })), dash_source_list: LIST }[fn];
      return x === undefined ? { error: { message: 'none' } } : { data: x };
    };
    const ctx = await browser.newContext({ viewport: { width, height: 844 }, deviceScaleFactor: 2, hasTouch: width < 600 });
    await ctx.exposeFunction('answer', answer);
    const page = await ctx.newPage(), errors = [];
    page.on('pageerror', (e) => errors.push(e.message));
    await page.route('**/*', (r) => {
      const u = new URL(r.request().url());
      if (u.hostname !== 'desk.invalid') return u.pathname.includes('supabase') ? r.fulfill({ contentType: 'text/javascript', body: `window.supabase = { createClient: () => ({ auth: { getSession: async () => ({ data: { session: { user: { email: 'x' } } } }), onAuthStateChange() {} }, rpc: (f, a) => window.answer(f, a) }) };` }) : r.abort();
      const f = path.join(site, u.pathname === '/' ? 'index.html' : u.pathname);
      return fs.existsSync(f) ? r.fulfill({ path: f }) : r.abort();
    });
    await page.addInitScript(({ s, now }) => { for (const k in s) localStorage.setItem(k, s[k]); const at = performance.now(); Date.now = () => now + performance.now() - at; }, { s: store, now: NOW });
    await page.goto('https://desk.invalid/' + at);
    await page.waitForSelector('#app:not([hidden])');
    return { page, errors, ctx };
  }
  function text(page, sel) { return page.evaluate((s) => document.querySelector(s)?.innerText || '', sel); }
  async function fits(page, what) { assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), `${what}: no sideways scroll`); }
  async function shot(page, name) { if (shots) await page.screenshot({ path: path.join(shots, name + '.png') }); }

  // A link of News to one show: the day, the digest and the place on the page (his ask, 1 Jan 2027).
  async function shows() {
    for (const [tab, key, source, spot, href] of [
      ['youtube', 'headshow_-1', 'Opus 5.6', 'Rates: Head', 'https://youtu.be/headshow_-1'],
      ['youtube', 'linesho_w-1', 'Opus 5.6', '4. Line only', 'https://youtu.be/linesho_w-1?t=9'],
      ['youtube', 'neonshow-_1', 'Neon', 'Neon show', 'https://www.youtube.com/watch?v=neonshow-_1'],
      ['podcast', '1000810290604', 'Opus 5.6', '2. Another show', 'https://podcasts.apple.com/us/podcast/x/id1?i=1000810290604'],
      ['youtube', 'nowhere_-11', 'Opus 5.6', '', 'https://youtu.be/nowhere_-11']]) {
      const { page, errors, ctx } = await open(390, {}, DAYS, `?tab=${tab}&show=${key}&d=${DAYS[1]}`);
      await page.waitForSelector('.dl-note a');
      await page.waitForTimeout(700);
      const got = await page.evaluate(() => { const n = document.querySelector('.dl-note'), b = n.previousElementSibling; return { before: b?.textContent, y: b?.getBoundingClientRect().top, href: n.querySelector('a').href, src: document.querySelector('#sourceSeg .active').textContent, day: document.querySelector('[data-day]').textContent, open: !n.closest('details') || n.closest('details').open }; });
      assert.equal(got.src, source, key); assert.equal(got.href, href); assert(got.open, key); assert.match(got.day, /29 Dec/);
      assert(await page.evaluate((t) => document.querySelector(`#sourceTabs [data-tab="${t}"]`).classList.contains('active') && !document.querySelector('#sourceTabs').hidden, tab), 'in its subtab of Sources');
      if (spot) { assert(got.before.startsWith(spot), `${key}: ${got.before.slice(0, 60)}`); assert(got.y >= 0 && got.y < 500, `${key} at ${got.y}`); }
      await fits(page, key); await shot(page, `show-${key}`); assert.deepEqual(errors, []);
      await ctx.close();
    }
  }

  async function run(width) {
    // The book picked elsewhere is Gemini's; these tabs open on Opus all the same.
    const { page, errors, ctx } = await open(width, { model: 'gemini' });
    await page.click('#mainTabs [data-group="sources"]'); await page.click('#sourceTabs [data-tab="podcast"]');
    await page.waitForSelector('#feedBody >> text=Made-up words under The take');
    assert.equal(await text(page, '#sourceSeg .active'), 'Opus 5.6');
    assert.doesNotMatch(await text(page, '#view-feed'), /Run stats|skim layer|last parse/);
    assert.equal(await page.isVisible('#feedWarn'), false, 'nothing to warn of');
    assert.equal(await text(page, '#freshness'), '', 'the date of the frozen trade book is not about this page');
    await fits(page, 'Podcast'); await shot(page, `podcast-${width}`);

    await page.click('#sourceTabs [data-tab="youtube"]');
    await page.waitForSelector('#feedBody >> text=Made-up words under The take');
    assert.equal(await text(page, '#feedWarn'), "⚠ No hand-off exists for 28 December, so Sunday's videos are not covered here. Most of these tapes were made before the auction, which went badly.");
    assert.doesNotMatch(await text(page, '#feedBody'), /Reading key|400 channels/);
    const about = '#view-feed .tt-about';
    assert.equal(await page.getAttribute(about, 'aria-expanded'), 'false');
    await shot(page, `youtube-${width}`);
    await page.click(about);
    assert.match(await text(page, '#feedBody'), /400 channels[\s\S]*Reading key[\s\S]*4\.985%/);
    assert.match(await text(page, '#feedMeta'), /Opus 5\.6 · accepted/);
    await fits(page, 'YouTube, notes open'); await shot(page, `youtube-notes-${width}`);
    // Open on one tab is not open on the next.
    await page.click('#sourceTabs [data-tab="podcast"]'); await page.click('#sourceTabs [data-tab="youtube"]');
    assert.equal(await page.getAttribute(about, 'aria-expanded'), 'false');

    // Four buttons and no more (his words, 31 Dec 2026), each page with its day in sight. Grok's notes of today are not up: its button
    // stays, with yesterday's notes under yesterday's date, and Opus is back on today's page after it.
    const names = () => page.$$eval('#sourceSeg button', (b) => b.map((x) => x.textContent));
    assert.deepEqual(await names(), ['Opus 5.6', 'Codex', 'Grok', 'Neon']);
    assert.match(await text(page, '[data-day]'), /^Opus 5\.6, today, Wed,? 30 Dec · up since 08:10 SGT$/);
    await page.click('#sourceSeg [data-src="codex"]');
    await page.waitForSelector('#feedBody >> text=A made-up takeaway.');
    assert.doesNotMatch(await text(page, '#feedBody'), /Made-up note/);
    assert.match(await text(page, '[data-day]'), /^Codex, today, Wed,? 30 Dec · up since 09:00 SGT$/);
    await fits(page, 'Codex'); await shot(page, `youtube-codex-${width}`);
    await page.click('#sourceSeg [data-src="grok"]');
    await page.waitForFunction(() => /^Grok, Tue,? 29 Dec · today's notes are not up yet$/.test(document.querySelector('[data-day]')?.innerText || ''));
    await shot(page, `youtube-grok-${width}`);
    await page.click('#sourceSeg [data-src="opus"]');
    await page.waitForFunction(() => /^Opus 5\.6, today/.test(document.querySelector('[data-day]')?.innerText || ''));
    // Gemini's summary of the day stays in sight, its flags do not.
    await page.click('#sourceSeg [data-src="gemini"]');
    await page.waitForSelector('#feedBody >> text=The made-up story of the day');
    assert.match(await text(page, '[data-day]'), /^Neon, today/);
    assert.doesNotMatch(await page.evaluate(() => document.querySelector('#view-feed').textContent), /Gemini/, 'one name for one page');
    assert.doesNotMatch(await text(page, '#feedBody'), /ADMIN FLAGS|51 episodes/);
    assert.equal(await page.isVisible('#feedWarn'), false, 'NOT stale is no warning');
    await fits(page, 'Gemini'); await shot(page, `youtube-gemini-${width}`);
    assert.equal((await page.$$('#feedDate option')).length, DAYS.length);

    // Analytics at this width.
    await page.click('#sourceTabs [data-group="analytics"]');
    await fits(page, 'Analytics'); await shot(page, `analytics-${width}`);
    if (width < 600) assert(await page.evaluate(() => document.querySelector('.topbar').offsetHeight) < 300, 'the top bar leaves the page two thirds of a phone');
    assert.deepEqual(errors, []); await ctx.close();
  }
  // No Opus digest today: a digest of today all the same (Gemini's), and the page says that Opus is late.
  async function late() {
    const { page, ctx } = await open(390, {}, DAYS.slice(1));
    await page.click('#mainTabs [data-group="sources"]'); await page.click('#sourceTabs [data-tab="youtube"]');
    await page.waitForFunction(() => /^Neon, today/.test(document.querySelector('[data-day]')?.innerText || ''));
    assert.deepEqual(await page.$$eval('#sourceSeg button', (b) => b.map((x) => x.textContent)), ['Codex', 'Grok', 'Neon']);
    await page.waitForFunction(() => document.querySelector('#feedWarn').textContent === "⚠ Today's digest by Opus 5.6 is late.");
    await ctx.close();
  }
})().catch((e) => { console.error(e); process.exit(1); });
