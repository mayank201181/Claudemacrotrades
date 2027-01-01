// The reader's place survives a phone lock, a timed refresh, a failed read and a reload. Synthetic rows, no network.
// node tests/place_browser.cjs [SCREENSHOT_DIR]
'use strict';
const { chromium } = require('playwright');
const assert = require('node:assert/strict');
const fs = require('node:fs'), path = require('node:path');
const site = path.join(__dirname, '..', 'site'), shots = process.argv[2];
const sgt = (k = 0) => new Date(Date.now() + 8 * 36e5 - k * 864e5).toISOString().slice(0, 10);
const TODAY = sgt(), YDAY = sgt(1), H = 'opus_writer';
const words = (i) => `Synthetic sentence ${i} about nothing in particular. `.repeat(7);
const edition = (d, tag) => ({ family: 'takeaways', source: H, d, gmail_id: `m-${d}-${tag}`, subject: 'Synthetic', sent_at: `${d}T01:00:00Z`, parsed_at: `${d}T01:05:00Z`, intro: '',
  sections: [{ title: '', html: `<p>THEMES OF THE DAY</p><h3>New (30)</h3>${Array.from({ length: 30 }, (_, i) => `<p>${i + 1}. <b>${tag} headline ${i + 1}.</b> ${words(i)}<br>Sources: none</p>`).join('')}<h3>Second day (12)</h3>${
    Array.from({ length: 12 }, (_, i) => `<p>${i + 31}. <b>${tag} older ${i + 31}.</b> ${words(i)}<br>Sources: none</p>`).join('')}` }] });
const trades = { trades: [], tested: [], book: { updated: TODAY } };
const digest = (d) => ({ model: 'fable', d, built: '07:00', sixty: ['a'], themes: Array.from({ length: 25 }, (_, i) => ({ n: i + 1, title: `Digest theme ${i + 1}`, html: `<p>${words(i)}</p>`, lean_html: words(i) })), sections: [] });

(async () => {
  const browser = await chromium.launch();
  await Promise.all([daily(browser, 390), daily(browser, 1280), redrawn(browser)]);
  await browser.close();
  console.log('ok');
})().catch((e) => { console.error(e); process.exit(1); });

function rig(browser) {
  const data = { index: { digests: [{ model: 'fable', d: YDAY }], book: {} }, feedIndex: [{ d: YDAY, sources: [H] }], feed: { [YDAY]: [edition(YDAY, 'Old')] }, fail: false, calls: 0 };
  const answer = (fn, a) => {
    data.calls++;
    if (data.fail) return { error: { message: 'offline' } };
    const x = { dash_index: data.index, dash_feed_index: data.feedIndex, dash_feed: data.feed[a?.p_d] || [], dash_feed_of: (data.feed[a?.p_d] || []).filter((x) => a.p_sources?.includes(x.source)), dash_theme_pages: [], dash_trades: trades, dash_digest: digest(a?.p_d), dash_source_lists: [] }[fn];
    return x === undefined ? { error: { message: 'none' } } : { data: x };
  };
  const open = async (width, height = 800, store = {}) => {
    const ctx = await browser.newContext({ viewport: { width, height }, deviceScaleFactor: 2, hasTouch: width < 600 });
    await ctx.exposeFunction('answer', async (fn, a) => { await new Promise((r) => setTimeout(r, 120)); return answer(fn, a); });
    const page = await ctx.newPage(), errors = [];
    page.on('pageerror', (e) => errors.push(e.message));
    await page.route('**/*', (r) => {
      const u = new URL(r.request().url());
      if (u.hostname !== 'desk.invalid') return u.pathname.includes('supabase') ? r.fulfill({ contentType: 'text/javascript', body: `window.supabase = { createClient: () => ({ auth: { getSession: async () => ({ data: { session: { user: { email: 'x' } } } }), onAuthStateChange() {} }, rpc: (f, a) => window.answer(f, a) }) };` }) : r.abort();
      const f = path.join(site, u.pathname === '/' ? 'index.html' : u.pathname);
      return fs.existsSync(f) ? r.fulfill({ path: f }) : r.abort();
    });
    await page.addInitScript((s) => {
      if (!sessionStorage.seeded) { sessionStorage.seeded = 1; sessionStorage.setItem('page', 'opus_writer ' + new Date(Date.now() + 288e5).toISOString().slice(0, 10)); for (const k in s) localStorage.setItem(k, s[k]); }
      window.ahead = 0; const real = Date.now; Date.now = () => real() + window.ahead;
      let hidden = false; Object.defineProperty(document, 'hidden', { get: () => hidden });
      window.lock = () => { hidden = true; document.dispatchEvent(new Event('visibilitychange')); };
      window.unlock = (min) => { window.ahead += min * 6e4; hidden = false; document.dispatchEvent(new Event('visibilitychange')); window.dispatchEvent(new Event('focus')); };
      window.lowest = () => { window.low = scrollY; const f = () => { window.low = Math.min(window.low, scrollY); requestAnimationFrame(f); }; f(); };
    }, store);
    await page.goto('https://desk.invalid/');
    return { page, errors, ctx };
  };
  // Where an item stands on the screen, in pixels from the top.
  const at = (page, text) => page.evaluate((t) => { const e = [...document.querySelectorAll('main p, main h3')].find((x) => x.textContent.includes(t) && x.getClientRects().length); return e && Math.round(e.getBoundingClientRect().top); }, text);
  const goTo = (page, text) => page.evaluate((t) => { const e = [...document.querySelectorAll('main p, main h3')].find((x) => x.textContent.includes(t) && x.getClientRects().length); scrollBy(0, e.getBoundingClientRect().top - document.querySelector('.topbar').offsetHeight - 30); }, text);
  const lockFor = async (page, min) => { await page.waitForTimeout(400); await page.evaluate(() => { lock(); lowest(); }); await page.waitForTimeout(1100); await page.evaluate((m) => unlock(m), min); await page.waitForTimeout(1200); };
  const near = (a, b, why) => assert(a != null && Math.abs(a - b) <= 3, `${why}: ${b} then ${a}`);
  const note = (page) => page.evaluate(() => document.querySelector('.place-note')?.textContent || '');

  return { data, open, at, goTo, lockFor, near, note };
}

async function daily(browser, width) {
  const { data, open, at, goTo, lockFor, near, note } = rig(browser);
  const { page, errors, ctx } = await open(width);
  await page.waitForSelector('text=Old headline 16.');
  await goTo(page, 'Old headline 16.');
  const y = await at(page, 'Old headline 16.');
  let calls = data.calls;
  await lockFor(page, 2);
  assert(data.calls > calls, 'the unlock did check for a new page');
  near(await at(page, 'Old headline 16.'), y, 'unlock');
  assert(await page.evaluate(() => low) > 1000, 'never jumped, not even for a frame');
  assert.equal(await note(page), '');
  // The network is often not back yet when the phone wakes.
  data.fail = true; await lockFor(page, 2);
  near(await at(page, 'Old headline 16.'), y, 'failed read');
  assert.match(await note(page), /Could not check for updates/);
  data.fail = false; await page.click('.place-note .primary'); await page.waitForTimeout(700);
  near(await at(page, 'Old headline 16.'), y, 'retry'); assert.equal(await note(page), '');
  // The browser threw the page away while the phone was locked: a reload of the same visit.
  await page.evaluate(() => lock()); await page.reload(); await page.waitForSelector('text=Old headline 16.'); await page.waitForTimeout(500);
  near(await at(page, 'Old headline 16.'), y, 'reload');
  // The same further down, among the older days.
  await goTo(page, 'Old older 38.'); const y2 = await at(page, 'Old older 38.');
  await page.waitForTimeout(400); await page.reload(); await page.waitForSelector('text=Old older 38.'); await page.waitForTimeout(500);
  near(await at(page, 'Old older 38.'), y2, 'reload, older days');
  await page.waitForTimeout(700);
  // Today's page arrives: offered, not forced.
  data.feedIndex = [{ d: TODAY, sources: [H] }, { d: YDAY, sources: [H] }]; data.feed[TODAY] = [edition(TODAY, 'Fresh')];
  await lockFor(page, 11);
  near(await at(page, 'Old older 38.'), y2, 'new page waits');
  assert.match(await note(page), /New page for .* is ready/);
  if (shots) { fs.mkdirSync(shots, { recursive: true }); await page.screenshot({ path: path.join(shots, `place_${width}.png`) }); }
  assert(await page.evaluate(() => { const r = document.querySelector('.place-note').getBoundingClientRect(); return r.left >= 0 && r.right <= innerWidth && document.documentElement.scrollWidth <= innerWidth; }), 'the offer fits');
  await page.click('.place-note .primary'); await page.waitForSelector('text=Fresh headline 1.'); await page.waitForTimeout(500);
  assert.equal(await page.evaluate(() => scrollY), 0); assert.equal(await note(page), '');
  // At the top a corrected page opens by itself.
  data.feed[TODAY] = [edition(TODAY, 'Fixed')]; await lockFor(page, 11);
  assert(await at(page, 'Fixed headline 1.') != null);
  // Another tab is his own move: it starts at the top.
  await goTo(page, 'Fixed headline 20.'); await page.waitForTimeout(300);
  await page.click('#mainTabs [data-group="sources"]'); await page.click('#sourceTabs [data-tab="health"]'); await page.waitForTimeout(800);
  assert(await page.evaluate(() => scrollY) < 50, 'another tab starts at the top');
  assert.equal(await page.evaluate(() => document.querySelector('main').style.minHeight), '');
  assert.deepEqual(errors, []);
  await ctx.close();
}

// An older tab that draws itself again on every refresh, with an opened box above the place.
async function redrawn(browser) {
  const { open, at, goTo, lockFor, near } = rig(browser);
  const { page, errors, ctx } = await open(390, 800, { tab: 'olderpages', older: 'fable' });
  await page.waitForSelector('text=Digest theme 20');
  await page.click('#themesBody details.tfull >> nth=2'); await page.waitForTimeout(1200);
  await goTo(page, 'Digest theme 20'); const y = await at(page, 'Digest theme 20');
  await lockFor(page, 2);
  near(await at(page, 'Digest theme 20'), y, 'redrawn tab');
  assert(await page.evaluate(() => low) > 1000, 'redrawn without a jump');
  assert.equal(await page.evaluate(() => document.querySelectorAll('#themesBody details.tfull')[2].open), true);
  assert.deepEqual(errors, []);
  await ctx.close();
}
