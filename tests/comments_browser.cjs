// Comments in the Brief: two models in two sub-tabs, newest first, older days closed, answers under their question, text escaped, fits a phone. Made-up text only.
// Run: node tests/comments_browser.cjs [folder for screenshots]
const assert = require('node:assert/strict'), fs = require('node:fs'), path = require('node:path'), { chromium } = require('playwright');
const site = path.join(__dirname, '..', 'site'), shots = process.argv[2], iso = (h) => new Date(Date.now() - h * 36e5).toISOString();
const say = (model, h, body, slot = 'daily') => ({ model, d: iso(h - 8).slice(0, 10), slot, at: iso(h), body }), long = 'Hay is dear because the zebras ate it, with <b>no</b> real market in it. '.repeat(4);
const idea = { model: 'fable', n: 4, d: '2027-01-01', round: 'morning', status: 'open', log: [], posted: iso(50), body: { size: 1, bet: 'x', market: 'OKA', name: 'OKA/YEN', cls: 'FX', dp: 4, side: 'short', until: '2027-12-01', stop: { atr: 1 }, target: { atr: 2 }, odds: { target: .5, stop: .4, time: .1, time_r: 0 }, why: { fundamental: long }, wrong: 'Rain.', steps: [], links: [] },
  s: { entry: 1.06, entry_at: Date.now() - 1e8, atr: .006, rr: 2, ev: .2, last: 1.05, last_at: Date.now() - 36e5, r: .5, lv: [{ at: 1, stop: 1.0716, target: 1.0446 }] } };
const DATA = { ideas: [idea], rounds: [], comments: [
  say('fable', .1, { question: 'What now, after the stampede?', short: 'Still calm.' }, 'q-1'),
  say('fable', .2, { short: 'Zebras ran.', changed: 'I was calm, now I am not.', news: long, macro: long, watch: [{ what: 'A close above 65,000', then: 'I would buy.' }], positions: [{ n: [4], say: 'Nothing changes.' }], links: [{ t: 'bad', u: 'javascript:alert(1)' }, { t: 'Zoo weekly', u: 'https://example.test/a' }] }),
  say('fable', 24 * 8, { short: 'Old grass.' }), say('neon', 24 * 8, { short: 'A <i>quiet</i> day.' }),
  say('desk', .3, { title: 'Past stampedes', short: 'They end.', table: { head: ['Day', 'Hay', 'Zebra', 'Horse', 'Okapi', 'Gnu'], rows: [['3 Jan 2020', '+4%', '−1%', '+12.5%', '+0.3%', '−11.1%']], note: 'Four cases.' } }, 'stampede')] };
(async () => {
  const browser = await chromium.launch(), today = new Date(Date.now() + 288e5).toISOString().slice(0, 10);
  const open = async (width, height, data, scheme = 'light') => {
    const p = await (await browser.newContext({ viewport: { width, height }, deviceScaleFactor: 1, colorScheme: scheme })).newPage(), errors = []; p.on('pageerror', (e) => errors.push(String(e)));
    await p.addInitScript((t) => { localStorage.setItem('tab', 'themes'); sessionStorage.setItem('part', `comments ${t}`); }, today);
    const stub = `window.DATA=${JSON.stringify(data).replace(/</g, '\\u003c')};window.supabase={createClient:()=>({auth:{getSession:async()=>({data:{session:{user:{email:'o@example.test'}}}}),onAuthStateChange(){},signOut:async()=>({})},
      rpc:async(fn)=>fn==='dash_ideas'&&!window.DATA?{data:null,error:{message:'x'}}:{data:fn==='dash_ideas'?window.DATA:fn==='dash_index'?{digests:[],book:{}}:[],error:null}})};`;
    await p.route('**/*', (route) => {
      const u = new URL(route.request().url());
      if (u.hostname !== 'desk.test') return /supabase/.test(u.pathname) ? route.fulfill({ contentType: 'text/javascript', body: stub }) : route.abort();
      const f = path.join(site, u.pathname === '/' ? 'index.html' : u.pathname.slice(1));
      if (!fs.existsSync(f) || fs.statSync(f).isDirectory()) return route.fulfill({ status: 404, body: '' });
      return route.fulfill({ contentType: /\.html$/.test(f) ? 'text/html' : /\.css$/.test(f) ? 'text/css' : 'text/javascript', body: fs.readFileSync(f) });
    });
    await p.goto('https://desk.test/'); await p.waitForSelector('#view-comments .cm-who'); await p.waitForTimeout(400);
    return { p, errors };
  };
  for (const [w, h, scheme] of [[390, 844, 'light'], [375, 812, 'dark'], [1280, 900, 'light']]) {
    const { p, errors } = await open(w, h, DATA, scheme), text = () => p.innerText('#view-comments');
    const fits = async (what) => { assert.ok(await p.evaluate(() => document.documentElement.scrollWidth <= innerWidth), `${what} fits ${w}px`); assert.doesNotMatch(await text(), /undefined|NaN|\[object|null/, what); if (shots) await p.screenshot({ path: path.join(shots, `comments_${what}_${w}.png`) }); };
    await fits('fable');
    assert.match(await text(), /You asked: What now, after the stampede\?[\s\S]*Still calm\.[\s\S]*Zebras ran\.[\s\S]*Changed since[\s\S]*<b>no<\/b>[\s\S]*A close above 65,000: I would buy[\s\S]*F4 Short OKA\/YEN[\s\S]*Old grass[\s\S]*Next: Signals/);
    assert.equal(await p.locator('#view-comments a[href^="javascript"]').count(), 0); assert.ok(await p.isHidden('#view-feed')); assert.ok(await p.isHidden('#view-themes'));
    await p.click('.cm-past summary'); await p.click('[data-who="neon"]'); assert.match(await text(), /No newer comment: this one is \d+ weekdays old[\s\S]*<i>quiet<\/i>/); await fits('neon');
    await p.click('[data-who="desk"]'); assert.match(await text(), /Past stampedes[\s\S]*Four cases/); await fits('desk');
    await p.click('[data-who="fable"]'); assert.ok(await p.evaluate(() => document.querySelector('.cm-past').open), 'an opened day stays open');
    await p.evaluate(() => { document.querySelector('.cm-one').kept = 1; document.dispatchEvent(new Event('visibilitychange')); }); await p.waitForTimeout(300); assert.equal(await p.evaluate(() => document.querySelector('.cm-one').kept), 1, 'nothing new, left alone');
    await p.click('[data-idea="F4"]'); await p.waitForSelector('#tiSheet[open]'); assert.match(await p.innerText('#tiSheet'), /Short OKA/); await p.click('.ti-close'); assert.ok(await p.isHidden('#view-comments'));
    await p.click('#mainTabs [data-tab="themes"]'); assert.ok(await p.isVisible('#view-comments')); await p.click('#briefSeg [data-part="news"]'); assert.ok(await p.isHidden('#view-comments'));
    assert.ok(await p.isVisible('#view-feed') || await p.isVisible('#view-themes'));
    assert.deepEqual(errors, []);
  }
  const none = await open(390, 844, { ideas: [], rounds: [] }); assert.match(await none.p.innerText('#view-comments'), /No comment of Fable 5\.2 Max yet/);
  const bad = await open(390, 844, null); assert.match(await bad.p.innerText('#view-comments'), /Comments unavailable/);
  await browser.close(); console.log('comments ok');
})().catch((e) => { console.error(e); process.exit(1); });
