// Offline Playwright check of the posts behind Grok's links. node tests/posts_browser.cjs
'use strict';
const { chromium } = require('playwright');
const assert = require('node:assert/strict');
const path = require('node:path');
const site = path.join(__dirname, '..', 'site');
const post = (n, words) => `<a href="https://x.com/someone/status/${n}">${words}</a>`;
const card = `<div class="rich">
 <p>Breadth breaks out. ${post(1111111, 'View @someone chart on X →')}</p>
 <p>A remark on rates. ${post(2222222, 'Post')}</p>
 <p>Nothing drawn, no new chart. ${post(3333333, 'Post')}</p>
 <p><a href="https://pbs.twimg.com/media/AbC-1_2?format=jpg&amp;name=small">Chart image</a></p>
 <p><a href="https://pbs.twimg.com.evil.invalid/media/AbC?format=jpg">chart</a> <a href="https://evil.invalid/x.com/a/status/4444444">chart</a>
    <a href="https://x.com/someone">chart</a></p>
 <p>The same chart again: ${post(1111111, 'chart')}</p>
 <div style="height:4000px"></div><p>A late chart ${post(5555555, 'Post')}</p></div>`;

(async () => {
  const browser = await chromium.launch();
  for (const width of [390, 1280]) {
    const page = await browser.newPage({ viewport: { width, height: 800 } });
    const asked = [], errors = [];
    page.on('pageerror', (e) => errors.push(e.message));
    await page.route('**/*', (r) => {
      const u = new URL(r.request().url());
      if (u.host === 'desk.invalid') return r.fulfill({ contentType: 'text/html', body: '<!doctype html><meta name="viewport" content="width=device-width"><main></main>' });
      asked.push(u);
      if (u.host === 'platform.twitter.com') return r.fulfill({ contentType: 'text/html', body: '<script>parent.postMessage({"twttr.embed":{method:"twttr.private.resize",params:[{height:777}]}},"*")</script>' });
      if (u.host === 'pbs.twimg.com') return r.fulfill({ contentType: 'image/svg+xml', body: '<svg xmlns="http://www.w3.org/2000/svg" width="900" height="500"/>' });
      return r.abort();
    });
    await page.goto('https://desk.invalid/');
    await page.addStyleTag({ path: path.join(site, 'style.css') });
    await page.addScriptTag({ path: path.join(site, 'posts.js') });
    await page.evaluate((h) => {
      const m = document.querySelector('main'); m.innerHTML = h;
      MacroDeskPosts.wire(m); MacroDeskPosts.wire(m);
      window.postMessage({ 'twttr.embed': { method: 'twttr.private.resize', params: [{ height: 5000 }] } }, '*'); // not X: ignored
    }, card);
    await page.waitForFunction(() => document.querySelector('iframe')?.style.height === '777px');
    await page.waitForFunction(() => document.querySelector('.px-box img')?.naturalWidth > 0);
    const ids = () => asked.filter((u) => u.host === 'platform.twitter.com').map((u) => u.searchParams.get('id'));
    assert.deepEqual(ids(), ['1111111'], 'only the chart near the screen opens, once');
    assert.equal(await page.locator('.px-btn').count(), 2, 'the other two have a button');
    await page.locator('.px-btn').first().click();
    await page.waitForFunction(() => document.querySelectorAll('iframe').length === 2);
    assert.deepEqual(ids(), ['1111111', '2222222']);
    await page.locator('.px-btn').first().click();
    assert.equal(await page.locator('.px-box[data-post="2222222"]').isVisible(), false);
    await page.evaluate(() => window.scrollTo(0, document.body.scrollHeight));
    await page.waitForFunction(() => document.querySelectorAll('iframe').length === 3);
    assert.equal(ids().at(-1), '5555555');
    await page.evaluate((h) => { const m = document.querySelector('main'); m.innerHTML = h; window.scrollTo(0, 0); MacroDeskPosts.wire(m, true); }, card);
    assert.equal(await page.locator('.px-btn').count(), 0, 'a viral mail opens all its posts');
    await page.waitForFunction(() => document.querySelectorAll('iframe').length === 3);
    assert.ok(asked.every((u) => ['platform.twitter.com', 'pbs.twimg.com'].includes(u.host)));
    assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), 'no sideways scroll');
    assert.deepEqual(errors, []);

    // The News pages: one post under the text of an item; the mail's "Chart:" line opens it, other posts have the button.
    await page.evaluate((h) => { const m = document.querySelector('main'); m.innerHTML = h; window.scrollTo(0, 0); MacroDeskPosts.items(m); MacroDeskPosts.items(m); },
      `<article class="tt-item"><p class="tt-text"><b>Breadth.</b> Says and more ${post(7000001, "a post")}<br>${post(7000002, 'Chart: @someone on X')}</p></article>
       <article class="tt-item"><p class="tt-text">A remark ${post(7000003, 'he says')} here.</p><details class="tt-src"><div class="rich">${post(7000004, 'chart')}</div></details></article>
       <article class="tt-item"><p class="tt-text">No post, though a chart is named.</p></article>`);
    await page.waitForFunction(() => document.querySelectorAll('iframe').length === 1);
    assert.deepEqual(await page.$$eval('.px-box', (l) => l.map((b) => [b.dataset.post, b.hidden, b.previousElementSibling.className])),
      [['7000002', false, 'tt-text'], ['7000003', true, 'tt-text']]);
    assert.equal(await page.locator('.px-btn').count(), 1);
    await page.locator('.px-btn').click();
    await page.waitForFunction(() => document.querySelectorAll('iframe').length === 2);

    // A market named by the writer: one year of its price, drawn from the closes that the link carries; nothing is asked of a server.
    const ABC = 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_';
    const pack = (v) => v.map((x, i) => { const d = x - (i ? v[i - 1] : 0); let n = d >= 0 ? 2 * d : -2 * d - 1, s = ''; do { s += ABC[(n & 31) | (n > 31 ? 32 : 0)]; n >>= 5; } while (n); return s; }).join('');
    // 460 weekdays from Thu 27 Mar 2025 to Thu 31 Dec 2026, with one holiday (Mon 31 Mar) left out.
    const prices = Array.from({ length: 460 }, (_, i) => 15000 + i * 2 + (i % 2 ? -7 : 7));
    const price = (id, d = '') => `<a href="https://macro-desk-lake.vercel.app/?view=analogs&amp;chart=${id}${d && '#' + d.replace(/&/g, '&amp;')}">Price chart: ${id}</a>`;
    const good = `n=USD%2FJPY&d=2&f=20250327&g=2.4&c=${pack(prices)}&m=50.200&w=12&l=155.5&ln=${encodeURIComponent('<b>high</b>')}&t=2026-10-01&tn=turned`;
    const before = asked.length;
    await page.evaluate((h) => { const m = document.querySelector('main'); m.innerHTML = h; window.scrollTo(0, 0); MacroDeskPosts.items(m); },
      `<article class="tt-item"><p class="tt-text">Yen. ${post(7000005, 'a post')}<br>${price('USDJPY', good)}</p></article><article class="tt-item"><p class="tt-text">Broken. ${price('NOPE', 'c=*')}</p></article>
       <article class="tt-item"><p class="tt-text">A page of an earlier day. ${price('OLD')}</p></article>`);
    await page.waitForFunction(() => document.querySelector('[data-market="USDJPY"] svg') && /could not/.test(document.querySelector('[data-market="NOPE"]').textContent));
    const drawn = await page.locator('[data-market="USDJPY"]').textContent();
    assert.match(drawn, /USD\/JPY: 159\.11, 17:00 New York, 31 Dec 2026\. Daily closes, one year\./, 'the price itself, with its date');
    assert.match(drawn, /155\.50 <b>high<\/b>/); assert.match(drawn, /1 Oct: turned/);
    assert.match(drawn, /50-day average 158\.69 +200-day average 157\.19/);
    assert.doesNotMatch(drawn, /distance|stale|NaN/);
    assert.equal(await page.locator('[data-market="USDJPY"] path').count(), 3);
    assert.equal(await page.locator('.px-market').count(), 2, 'a page without closes keeps its link and has no chart');
    assert.equal(await page.locator('.px-btn').count(), 1, 'the words "Price chart" do not open the post');
    assert.equal(asked.length, before, 'no request for a price chart');
    assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), 'no sideways scroll');

    // The research behind an item: closed under its text, its words as plain text; one that can't be read stays a link.
    const research = (v) => `<a href="https://macro-desk-lake.vercel.app/?tab=seasonality&amp;at=GOLD#card=${v}">Research card: Gold</a>`;
    const says = encodeURIComponent(JSON.stringify({ t: 'Gold, 5 to 12 January', f: 'Up in 18 of 20 years', l: [['Reason', 'Index <i>funds</i> buy'], ['', 'More']], s: [['Reuters', 'https://example.com/a'], ['Bad', 'javascript:alert(1)']] }));
    await page.evaluate((h) => { const m = document.querySelector('main'); m.innerHTML = h; MacroDeskPosts.items(m); MacroDeskPosts.items(m); },
      `<article class="tt-item"><p class="tt-text">Gold rises.<br>${price('GOLD', good)}<br>${research(says)}</p></article><article class="tt-item"><p class="tt-text">Broken.<br>${research('%7Bx')}</p></article>`);
    assert.deepEqual(await page.$$eval('.tt-item:first-child > *', (l) => l.map((e) => e.className)), ['tt-text', 'px-box px-market', 'px-card'], 'text, chart, card');
    const cardBox = page.locator('.px-card');
    assert.equal(await cardBox.count(), 1); assert.equal(await cardBox.evaluate((d) => d.open), false);
    await cardBox.locator('summary').click();
    assert.match(await cardBox.innerText(), /Gold, 5 to 12 January Up in 18 of 20 years[^]*Reason Index <i>funds<\/i> buy[^]*Sources: Reuters$/);
    assert.equal(await cardBox.locator('a').count(), 1, 'only web addresses become links');
    assert.doesNotMatch(await page.locator('.tt-item').first().locator('.tt-text').textContent(), /Research card/);
    assert.match(await page.locator('.tt-item').last().textContent(), /Research card: Gold/);

    // X stays silent: a frame off the screen keeps waiting, one he can see gives way to a line of text.
    await page.unroute('**/*');
    await page.route('**/*', (r) => r.fulfill({ contentType: 'text/html', body: '' }));
    await page.clock.install();
    await page.evaluate((h) => { const m = document.querySelector('main'); m.innerHTML = '<div style="height:900px"></div>' + h; window.scrollTo(0, 0); MacroDeskPosts.wire(m); }, card);
    const box = page.locator('.px-box[data-post="1111111"]');
    await box.locator('iframe').waitFor({ state: 'attached' });
    await page.waitForTimeout(200);
    await page.clock.fastForward(20000);
    assert.equal(await box.locator('iframe').count(), 1, 'off the screen: still waiting');
    await box.scrollIntoViewIfNeeded();
    await page.waitForTimeout(200);
    await page.clock.fastForward(20000);
    assert.match(await box.textContent(), /did not show/);
    await page.close();
  }
  await browser.close();
  console.log('posts: ok');
})().catch((e) => { console.error(e); process.exit(1); });
