// Synthetic links only. Every request is fulfilled locally or blocked.
const { test } = require('node:test');
const assert = require('node:assert/strict');
const { chromium } = require('playwright');
const { randomUUID } = require('node:crypto');
const path = require('node:path');
const site = path.join(__dirname, '..', 'site');

for (const view of ['themes', 'grok', 'trades', 'all', 'scan']) {
  test(view + ' clears key before vendor startup and preserves the first key for the gate', async () => {
    const browser = await chromium.launch();
    try {
      const page = await browser.newPage();
      const key = randomUUID();
      await page.addInitScript(() => localStorage.setItem('visitorName', 'fixture'));
      const stub = `window.beforeVendor = location.href;
        window.seen = [];
        window.supabase = {createClient: () => ({auth:{onAuthStateChange(){}}, rpc: async (fn,args) => {
          if (args.p_k) window.seen.push(args.p_k);
          return {data:null, error:{message:'inactive'}};
        }})};`;
      await page.route('**/*', route => {
        const url = new URL(route.request().url());
        if (url.hostname !== 'desk.test') return url.pathname.endsWith('/supabase.min.js')
          ? route.fulfill({contentType:'text/javascript', body:stub}) : route.abort();
        return route.fulfill({path:path.join(site, url.pathname === '/' ? 'index.html' : url.pathname)});
      });
      const base = 'https://desk.test/?view=' + view;
      await page.goto(base + '&k=' + key + '&k=duplicate#sample');
      assert.equal(page.url(), base + '#sample');
      assert.equal(await page.evaluate(() => window.beforeVendor), page.url());
      assert.equal(await page.locator('meta[name=referrer]').getAttribute('content'), 'no-referrer');
      await page.waitForFunction(() => window.seen.length > 0, null, {timeout:3000});
      assert.equal(await page.evaluate(() => window.seen[0]), key);
      const saved = await page.evaluate(() => JSON.stringify([localStorage,sessionStorage,history.state]));
      assert.equal(saved.includes(key), false);
      await page.reload();
      assert.match(await page.locator('#codeGate').innerText(), /original link/);
      assert.equal(await page.evaluate(() => window.seen.length), 0);
    } finally { await browser.close(); }
  });
}
