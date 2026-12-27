// The name + code gate of the three share links (?view=trades, ?view=all, ?view=scan) in site/app.js, in Chromium
// with the database stubbed. Codes are 8 characters since supabase/migrations/035_share_code_length.sql.
// Run: node tests/share_gate.cjs   (needs the preinstalled `playwright`; every name, key and code below is made up)
const fs = require('fs');
const path = require('path');
const assert = require('assert');
const { chromium } = require('playwright');

const site = process.env.SHARE_GATE_SITE || path.join(__dirname, '..', 'site'); // SHARE_GATE_SITE=/path/to/another/site checks that copy
const KEY = 'k'.repeat(32);
const FN = { trades: ['dash_trades_access', 'dash_trades_unlock'], all: ['dash_all_access', 'dash_all_unlock'], scan: ['dash_scan_access', 'dash_scan_unlock'] };

// `answers`: what the access call and each unlock call return, in order. Every rpc call is recorded on the page.
async function open(browser, view, answers, opts = {}) {
  const ctx = await browser.newContext();
  const page = await ctx.newPage();
  if (opts.named) await page.addInitScript(() => { try { localStorage.setItem('visitorName', 'Ann'); } catch { /* opaque origin */ } });
  const [ACC, UNL] = FN[view];
  const stub = `window.__calls=[];window.__ans=${JSON.stringify(answers)};
    window.supabase={createClient:()=>({auth:{getSession:async()=>({data:{session:null}}),onAuthStateChange(){},signOut:async()=>({})},
      rpc:async(fn,args)=>{window.__calls.push({fn,args});
        if(fn==='${ACC}'||fn==='${UNL}'){const a=window.__ans[fn].shift();if(a==='THROW')return{data:null,error:{message:'not authorised'}};return{data:a,error:null};}
        return {data:fn==='dash_share_trades'?{trades:[],tested:[],book:null}:fn==='dash_share_all'&&args.p_fn==='dash_index'?{digests:[]}:null,error:null};}})};`;
  await page.route('**/*', (route) => {
    const u = new URL(route.request().url());
    if (u.hostname !== 'desk.test') return /supabase/.test(u.pathname) ? route.fulfill({ contentType: 'text/javascript', body: stub }) : route.abort();
    const name = u.pathname === '/' ? 'index.html' : u.pathname.slice(1);
    const file = path.join(site, name);
    if (!fs.existsSync(file) || fs.statSync(file).isDirectory()) return route.fulfill({ status: 404, body: '' });
    return route.fulfill({ contentType: /\.html$/.test(name) ? 'text/html' : /\.css$/.test(name) ? 'text/css' : 'text/javascript', body: fs.readFileSync(file) });
  });
  await page.goto(`https://desk.test/?view=${view}&k=${KEY}`);
  const calls = (fn) => page.evaluate((f) => window.__calls.filter((c) => c.fn === f).map((c) => c.args), fn);
  const submit = async (code) => {
    await page.fill('#visitorCode', code);
    const typed = await page.inputValue('#visitorCode');
    await page.click('#codeForm button[type=submit]');
    await page.waitForTimeout(60);
    return typed;
  };
  const gate = () => page.evaluate(() => ({ name: !document.querySelector('#nameGate').hidden, code: !document.querySelector('#codeGate').hidden,
    app: !document.querySelector('#app').hidden, msg: document.querySelector('#codeMsg')?.textContent ?? null, text: document.querySelector('#codeGate').innerText }));
  return { page, calls, submit, gate, ACC, UNL, close: () => ctx.close() };
}

(async () => {
  const browser = await chromium.launch();
  let n = 0; const ok = (what) => { n++; console.log('ok ' + what); };
  try {
    for (const view of ['trades', 'all', 'scan']) {
      const [ACC, UNL] = FN[view];
      // name -> pending -> three codes stopped on the page -> one refused by the server -> approved
      const g = await open(browser, view, { [ACC]: ['name', 'pending'], [UNL]: ['pending', 'approved'] });
      await g.page.waitForSelector('#nameGate:not([hidden])');
      await g.page.fill('#visitorName', '  Ann   Example ');
      await g.page.click('#nameForm button[type=submit]');
      await g.page.waitForSelector('#codeGate:not([hidden])');
      let s = await g.gate();
      assert.ok(s.code && !s.app && !s.name, JSON.stringify(s));
      assert.match(s.text, /Enter the 8-character code he gives you\./);
      assert.ok(!/4-letter|4-digit|4 letters|4 digits/.test(s.text), s.text);
      const acc = await g.calls(ACC);
      assert.strictEqual(acc.length, 2); assert.strictEqual(acc[1].p_name, 'Ann Example'); assert.strictEqual(acc[1].p_k, KEY);
      assert.ok(acc[1].p_device.length >= 24 && acc[1].p_device.length <= 64, acc[1].p_device);
      const input = await g.page.evaluate(() => { const i = document.querySelector('#visitorCode'); return { max: i.maxLength, mode: i.inputMode }; });
      assert.strictEqual(input.max, 12); assert.strictEqual(input.mode, '', 'no numeric-only keyboard: the code has letters');

      await g.submit('ABCD');
      assert.strictEqual((await g.gate()).msg, 'The code is 8 characters.');
      await g.submit('1234');                                   // the old 4-digit scan code
      assert.strictEqual((await g.gate()).msg, 'The code is 8 characters.');
      await g.submit('ABCDEFGHJ');
      assert.strictEqual((await g.gate()).msg, 'The code is 8 characters.');
      await g.submit('ABCDEFG0');
      assert.strictEqual((await g.gate()).msg, 'The code has no 0, O, 1, I or L. Check it and try again.');
      await g.submit('ABCDEFGL');
      assert.strictEqual((await g.gate()).msg, 'The code has no 0, O, 1, I or L. Check it and try again.');
      assert.deepStrictEqual(await g.calls(UNL), [], 'a code that cannot be right never reaches the server (no try used)');

      const typed = await g.submit('abcd-efg2');                 // lower case with a hyphen fits the field
      assert.strictEqual(typed, 'abcd-efg2');
      s = await g.gate();
      assert.strictEqual(s.msg, 'That code did not match. Check with Mayank and try again.');
      assert.ok(s.code && !s.app); assert.strictEqual(await g.page.inputValue('#visitorCode'), '');
      await g.submit(' wxyz 2345 ');
      await g.page.waitForSelector('#codeGate[hidden]', { state: 'attached' });
      s = await g.gate();
      assert.ok(s.app && !s.code && !s.name, JSON.stringify(s));
      const unl = await g.calls(UNL);
      assert.deepStrictEqual(unl.map((a) => a.p_code), ['ABCDEFG2', 'WXYZ2345']);
      assert.ok(unl.every((a) => a.p_k === KEY && a.p_device === acc[1].p_device));
      assert.strictEqual(await g.page.evaluate(() => document.querySelector('#visitorTag').textContent), 'Ann Example');
      await g.close();
      ok(`${view}: name, then an 8-character code; short, long and 0/O/1/I/L codes stopped on the page; hyphen, spaces and case dropped`);

      // an approved device goes straight in and is never asked for a code
      const a = await open(browser, view, { [ACC]: ['approved'], [UNL]: [] }, { named: true });
      await a.page.waitForFunction(() => !document.querySelector('#app').hidden && document.querySelector('#visitorTag').textContent === 'Ann');
      s = await a.gate(); assert.ok(s.app && !s.code && !s.name);
      assert.deepStrictEqual(await a.calls(UNL), []); await a.close();
      ok(`${view}: an already-approved device opens with no code asked`);

      // the fifth wrong try locks: the page says so and shows nothing else
      const l = await open(browser, view, { [ACC]: ['pending'], [UNL]: ['locked'] }, { named: true });
      await l.page.waitForSelector('#codeGate:not([hidden])');
      await l.submit('ABCDEFGH');
      await l.page.waitForFunction(() => /Too many wrong codes/.test(document.querySelector('#codeGate').innerText));
      s = await l.gate(); assert.ok(s.code && !s.app); assert.match(s.text, /Too many wrong codes\. Ask Mayank for a new link\./);
      assert.strictEqual(await l.page.locator('#visitorCode').count(), 0); await l.close();
      for (const [state, re] of [['locked', /Too many wrong codes/], ['revoked', /no longer active for you/], ['busy', /Too many requests right now\. Try again in an hour\./], ['THROW', /This link is not active\./]]) {
        const d = await open(browser, view, { [ACC]: [state], [UNL]: [] }, { named: true });
        await d.page.waitForFunction((src) => new RegExp(src).test(document.querySelector('#codeGate').innerText), re.source);
        s = await d.gate(); assert.ok(s.code && !s.app, state); assert.deepStrictEqual(await d.calls(d.UNL), []); await d.close();
      }
      ok(`${view}: locked after the fifth wrong try, and locked / revoked / busy / wrong key each show their line and no page`);
    }
    console.log(`\n${n} checks passed`);
  } finally { await browser.close(); }
})().catch((e) => { console.error(e); process.exit(1); });
