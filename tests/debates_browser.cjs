// Themes tab (lasting debates, 27 Dec 2026): reasons with who gives them, latest views, longest held. Made-up rows.
// node tests/debates_browser.cjs [SCREENSHOT_DIR] [DATA_JSON]
'use strict';
const { chromium } = require('playwright');
const assert = require('node:assert/strict');
const fs = require('node:fs'), path = require('node:path');
const site = path.join(__dirname, '..', 'site'), shots = process.argv[2], real = process.argv[3];
const ago = (n) => new Date(Date.now() + 8 * 36e5 - n * 864e5).toISOString().slice(0, 10);
const v = (n, s, r, d, x = {}) => ({ n, a: 'Zoo Weekly', d, s, r, t: `${n} says so.`, u: 'https://example.test/v', since: '', was: '', ...x });
const DATA = real ? JSON.parse(fs.readFileSync(real, 'utf8')) : {
  d: ago(0), since: '2026-12-01', before: { 'zebra|a1': 1, 'zebra|a2': 1, 'zebra|b1': 1 },
  themes: [
    { k: 'quiet', name: 'Quiet', q: 'Still here?', sides: [{ t: 'Yes', why: [] }, { t: 'No', why: [] }], voices: [v('Kim', 'a', [], ago(90))] },
    { k: 'zebra', name: 'Zebra prices', q: 'Up or down?', sides: [{ t: 'Up', why: [['a2', 'Rain'], ['a1', 'Fewer zebras <b>now</b>'], ['a3', 'Nobody says this']] }, { t: 'Down', why: [['b1', 'More zebras']] }],
      voices: [v('Ann', 'a', ['a1', 'a2'], ago(7)), v('Bob', 'a', ['a1'], ago(5), { since: '2025-03-04', y: 'Saw <i>none</i> at the zoo.' }), v('Cid', 'a', ['a1'], ago(17), { was: 'down on rain', c: ago(17), o: ago(3) }),
        ...'DEFG'.split('').map((n, i) => v(n + 'x', 'a', [], ago(26 - i), { u: 'javascript:alert(1)', y: ['', 'none', 'unread', 'Price.'][i] })), v('Zed', 'a', ['a2'], ago(40), { was: 'down' }), v('Hal', 'b', ['b1'], ago(6), { since: '2024-01-02' })] },
    { k: 'okapi', name: 'Okapi', q: 'Rare?', track: [{ t: 'Odds <i>', v: '9%', d: ago(1), u: 'https://example.test/o' }, { t: 'Herds', v: '4', d: ago(6), u: 'javascript:alert(1)' }], sides: [{ t: 'Yes', why: [] }, { t: 'No', why: [] }], voices: [v('Ida', 'a', [], ago(3)), v('Jo', 'b', [], ago(33))] },
  ],
};
if (!real) Object.assign(DATA, { local: [{ c: 'Borneo', q: 'trees', v: [{ n: 'Ora', a: 'Ape Daily', d: ago(1), t: 'Fewer <b>trees</b>.', u: 'javascript:alert(1)' }, { n: 'Ora', a: 'Ape Daily', d: ago(9), t: 'More trees.', u: '', e: 1 }] }, { c: 'Lemuria', q: 'lemurs', t: ['lemur'], v: [] }, { c: 'Zebraland', q: 'zebras', t: ['zebra'], v: [] }], themes: [...DATA.themes, { k: 'lemur', g: 'local', name: 'Lemurs', q: 'Where?', sides: [{ t: 'Here', why: [['a1', 'Fruit']] }, { t: 'There', why: [] }], voices: [v('Lea', 'a', ['a1'], ago(2))] }] });
const c = (k, n, s, m, g, x = {}) => ({ k, n, a: 'Zoo Weekly', d: g, g, s, r: [], t: `${n} speaks.`, y: '', u: 'https://example.test/c', x: 'YouTube', m, was: '', ...x });
const RECENT = process.argv[4] ? JSON.parse(fs.readFileSync(process.argv[4], 'utf8')) : { d: ago(0), built_at: 'x', first: ago(31), start: ago(5), rows: [
  c('zebra', 'Again', 'a', 'a', ago(0)), c('zebra', 'Newcomer', 'a', 'n', ago(0), { y: 'Saw <i>two</i>.' }), c('zebra', 'Reasoner', 'b', 'r', ago(0), { r: ['b1'], f: ['b1'] }), c('zebra', 'Turner', 'b', 'c', ago(0), { was: 'up', u: 'javascript:alert(1)' }),
  c('okapi', 'Yesterday', 'b', 'p', ago(1)), c('zebra', 'Older', 'a', '', ago(9)), ...'1234567'.split('').map((i) => c('okapi', `Week${i}`, 'a', 'n', ago(4)))],
  who: { solo: 'Always <i>against</i> zebras' },
  few: [{ id: 'one', k: 'zebra', x: '', t: 'Zebras <i>fly</i>.', q: 'They <i>do</i> fly.', c: 'Look up.', p: 'Not checked.', r: ['zebra:a2'], o: 'none', ot: 'Nobody else.', ou: 'javascript:alert(1)', w: [{ n: 'Solo', a: 'Zoo', d: ago(2), u: 'https://example.test/s' }] },
    { id: 'two', k: '', x: 'Gnus', t: 'Gnus wait.', c: 'Ask.', p: 'No.', o: 'open', ot: '', ou: '', w: [{ n: 'Duo', a: '', d: ago(1), u: '', o: ago(0), was: 'gnus <i>run</i>' }] },
    { id: 'told', l: 1, k: 'zebra', x: '', t: 'Old news.', c: 'Read.', p: 'Yes.', o: 'known', ot: 'In the press.', ou: 'https://example.test/p', w: [{ n: 'Late', a: '', d: ago(1), u: '' }] },
    { id: 'three', k: 'okapi', x: '', t: 'Okapi run.', c: 'Count.', p: 'No.', o: 'none', ot: '', ou: '', w: ['P', 'Q', 'R'].map((n) => ({ n, a: '', d: ago(1), u: '' })) },
    { id: 'isle', k: '', x: 'Borneo apes', t: 'Apes swim.', c: 'Look.', p: 'No.', o: 'none', ot: '', ou: '', w: [{ n: 'Swimmer', a: '', d: ago(1), u: '' }] },
    { id: 'gone', k: 'zebra', x: '', t: 'Long ago.', c: 'Dig.', p: 'No.', o: 'none', ot: '', ou: '', w: [{ n: 'Past', a: '', d: ago(60), u: '' }] },
    { id: 'share', k: '', x: 'Emus', t: 'Emus hop.', c: 'Look.', p: 'No.', o: 'none', ot: '', ou: '', m: { n: 4, of: 90, t: '4 of 90 people, <i>up</i> from 1 in November', d: ago(0) }, w: ['E1', 'E2', 'E3', 'E4'].map((n) => ({ n, a: '', d: ago(3), u: '' })) },
    { id: 'most', k: '', x: 'Emus', t: 'Emus eat.', c: 'Look.', p: 'No.', o: 'none', ot: '', ou: '', m: { n: 30, of: 90, t: '30 of 90 people', d: ago(0) }, w: [{ n: 'E5', a: '', d: ago(3), u: '' }] },
    { id: 'stale', k: '', x: 'Emus', t: 'Emus slept.', c: 'Look.', p: 'No.', o: 'none', ot: '', ou: '', m: { n: 30, of: 90, t: '30 of 90 then', d: ago(50) }, w: [{ n: 'E6', a: '', d: ago(55), u: '' }] }],
  up: [{ k: 'zebra', c: 'a1', was: 2, on: ago(1), w: ['Ann', 'Bob', 'Cid'].map((n) => ({ n, a: '', d: ago(5), u: '' })) }],
  old: [{ k: 'zebra', n: 'Noter', a: '', d: ago(20), t: 'USD <b>short</b>', u: '', x: 'X' }] };

(async () => {
  const browser = await chromium.launch();
  const page = async (width, height, url = 'https://desk.test/', session = true) => {
    const p = await (await browser.newContext({ viewport: { width, height }, deviceScaleFactor: 1 })).newPage();
    const errors = []; p.on('pageerror', (e) => errors.push(String(e)));
    await p.addInitScript(() => { localStorage.setItem('tab', 'debates'); localStorage.setItem('visitorName', 'Ann'); localStorage.setItem('tradesDevice', 'd'.repeat(32)); });
    const stub = `window.__calls=[];window.supabase={createClient:()=>({auth:{getSession:async()=>({data:{session:${session ? "{user:{email:'o@example.test'}}" : 'null'}}}),onAuthStateChange(){},signOut:async()=>({})},
      rpc:async(fn,a)=>{window.__calls.push(fn+(a&&a.p_fn?':'+a.p_fn:''));if(a&&a.p_fn)fn=a.p_fn;return {data:fn==='dash_debates_recent'?${JSON.stringify(RECENT).replace(/</g, '\\u003c')}:fn==='dash_debates'?${JSON.stringify(DATA).replace(/</g, '\\u003c')}:fn==='dash_index'?{digests:[],book:{}}:fn==='dash_trades'?{trades:[],book:{}}:/access$/.test(fn)?'approved':[],error:null}}})};`;
    await p.route('**/*', (route) => {
      const u = new URL(route.request().url());
      if (u.hostname !== 'desk.test') return /supabase/.test(u.pathname) ? route.fulfill({ contentType: 'text/javascript', body: stub }) : route.abort();
      const f = path.join(site, u.pathname === '/' ? 'index.html' : u.pathname.slice(1));
      if (!fs.existsSync(f) || fs.statSync(f).isDirectory()) return route.fulfill({ status: 404, body: '' });
      return route.fulfill({ contentType: /\.html$/.test(f) ? 'text/html' : /\.css$/.test(f) ? 'text/css' : 'text/javascript', body: fs.readFileSync(f) });
    });
    await p.goto(url);
    return { p, errors };
  };
  if (!real) { // the themes are current but the unique views are five days old: the country page says so
    const day = RECENT.d; RECENT.d = ago(5); const { p } = await page(390, 844); RECENT.d = day;
    await p.click('[data-group="local"]'); await p.click('[data-land="@Borneo"]'); await p.waitForSelector('[data-box="few"]');
    assert.match(await p.innerText('.db-stale'), /Unique views not updated for 5 days/); await p.close();
  }
  for (const [w, h] of [[390, 844], [1280, 900]]) {
    const { p, errors } = await page(w, h);
    await p.waitForSelector('.db-theme');
    const fits = async (what) => {
      assert.ok(await p.evaluate(() => document.documentElement.scrollWidth - innerWidth) <= 0, `${what} fits ${w}px`);
      assert.doesNotMatch(await p.innerText('.debates-tab'), /undefined|NaN|\[object/);
    };
    await fits('list');
    if (shots) await p.screenshot({ path: path.join(shots, `debates_list_${w}.png`) });
    for (const t of DATA.themes) {
      if (DATA.themes.some((x) => x.g === 'local')) await p.click(`[data-group="${t.g === 'local' ? 'local' : 'global'}"]`);
      await p.click(`[data-theme-key="${t.k}"]`);
      const n = await p.evaluate(() => new Set([...document.querySelectorAll('.db-why .db-voices li > div:first-child > b')].map((b) => b.textContent)).size);
      assert.equal(n, new Set(t.voices.map((x) => x.n)).size, `${t.k}: everyone stands under a reason, Other reasons or No reason found`);
      await p.evaluate(() => { document.querySelector('.db-why').open = true; });
      await fits(t.k);
      if (shots && t.k === (real ? 'dollar' : 'zebra')) await p.screenshot({ path: path.join(shots, `debates_theme_${w}.png`), fullPage: true });
      await p.evaluate(() => { document.querySelectorAll('.db-why').forEach((d) => { d.open = false; }); });
      await p.waitForTimeout(20);
      await p.click('.db-back');
    }
    if (DATA.local) {
      await p.click('[data-group="local"]'); await fits('local');
      if (shots) await p.screenshot({ path: path.join(shots, `debates_local_${w}.png`), fullPage: true });
      if (!real) {
        assert.deepEqual(await p.$$eval('.db-theme', (x) => x.map((y) => y.dataset.themeKey)), ['lemur'], 'local themes only');
        assert.match((await p.textContent('[data-countries] summary')).replace(/\s+/g, ' '), /Borneo 2 views, trees\s?Ora, \d+ \w+: Fewer <b>trees<\/b>\./);
        assert.match(await p.textContent('[data-countries] .db-voices'), /earlier view/);
        assert.equal(await p.locator('[data-countries] a').count(), 0);
      }
      const lands = await p.$$eval('[data-land]', (x) => x.map((y) => y.dataset.land)); assert.equal(lands.length, DATA.local.length + 1, 'every country has its tab');
      for (const c of real ? DATA.local : []) {
        await p.click(`[data-land="@${c.c}"]`); await p.waitForSelector('[data-box="few"]'); await fits(c.c);
        assert.equal(await p.locator('[data-views] li').count(), c.v.length, c.c); assert.equal(await p.locator('.db-theme').count(), c.t.length, c.c);
        if (shots && ['India', 'Taiwan', 'Vietnam', 'Indonesia'].includes(c.c)) await p.screenshot({ path: path.join(shots, `country_${c.c}_${w}.png`), fullPage: true });
      }
      if (!real) {
        const text = async () => (await p.innerText('.debates-tab')).replace(/\s+/g, ' ');
        await p.click('[data-land="@Borneo"]'); await p.waitForSelector('[data-box="few"]'); await fits('Borneo');
        assert.match(await text(), /2 views from 1 person or bank so far\. That is little/); assert.deepEqual(await p.$$eval('.db-rare', (x) => x.map((y) => y.dataset.rare)), ['isle']);
        await p.click('[data-land="@Lemuria"]'); assert.match(await text(), /None found yet for Lemuria/); await p.click('[data-theme-key="lemur"]'); await p.click('.db-back'); assert.equal(await p.innerText('.debates-tab h2'), 'Lemuria', 'back to the country');
        await p.click('[data-land="@Zebraland"]'); await p.click('[data-theme-key="zebra"]'); assert.match(await p.innerText('.db-back'), /Zebraland/); await p.click('.db-back'); assert.equal(await p.innerText('.debates-tab h2'), 'Zebraland', 'a global theme opened from a country stays there');
        assert.deepEqual(await p.$$eval('[data-box="few"] .db-rare', (x) => x.map((y) => y.dataset.rare)), ['one'], 'the unique views of its theme');
      }
      await p.click('[data-land=""]'); assert.equal(await p.locator('[data-countries]').count(), 1);
      await p.click('[data-group="global"]'); assert.equal(await p.locator('[data-countries]').count(), 0);
    }
    await p.click('[data-sub="recent"]');
    await p.waitForSelector('.db-part');
    await fits('recent');
    if (shots) await p.screenshot({ path: path.join(shots, `debates_recent_${w}.png`), fullPage: true });
    if (!real) {
      const who = (k) => p.$$eval(`[data-part="${k}"] > .db-voices b:first-child`, (x) => x.filter((y) => y.parentElement.matches('li > div:first-child')).map((y) => y.textContent));
      const parts = () => p.$$eval('.db-part', (x) => x.map((y) => y.dataset.part));
      assert.deepEqual([await parts(), await who('zebra')], [['zebra'], ['Turner', 'Reasoner', 'Newcomer']], 'one day: a changed mind, a new reason, a new voice; the same view stays closed');
      assert.match((await p.innerText('[data-part="zebra"] .db-count')).replace(/\s+/g, ' '), /^2 Up · 2 Down 1 changed mind · 1 new reason · 1 new voice · 1 same view again$/);
      assert.match(await p.innerText('.db-part'), /Points to: More zebras \(new here\)/);
      assert.match(await p.innerText('.db-part'), /Was: up/);
      assert.equal(await p.locator('.db-part a[href^="javascript"], .db-part i').count(), 0);
      await p.click('[data-win="2"]'); assert.deepEqual(await parts(), ['zebra', 'okapi']);
      assert.doesNotMatch(await p.innerText('.debates-tab'), /thinner before/);
      await p.click('[data-win="7"]'); assert.equal((await who('okapi')).length, 6); await p.click('[data-more="okapi|recent"]'); assert.equal((await who('okapi')).length, 8);
      await p.click('[data-win="31"]'); assert.match(await p.innerText('.debates-tab'), /thinner before/); assert.match(await p.innerText('.debates-tab'), /Earlier notes, not sorted by side 1/);
      await fits('a month');
      await p.fill('.db-date', ago(1)); await p.dispatchEvent('.db-date', 'change'); assert.deepEqual(await parts(), ['okapi']);
      await p.click('[data-group="local"]'); assert.deepEqual(await p.$$eval('[data-country]', (x) => x.map((y) => y.dataset.country)), ['Borneo'], 'a country said that day');
      await p.click('[data-land="@Borneo"]'); assert.equal(await p.locator('[data-country]').count(), 1); assert.equal(await p.locator('.db-only').count(), 0);
      await p.click('[data-land="@Lemuria"]'); assert.equal(await p.locator('[data-country]').count(), 0);
      await p.click('[data-group="global"]'); assert.deepEqual(await parts(), ['okapi'], 'back to all global themes');
      await p.selectOption('.db-only', 'quiet'); assert.match(await p.innerText('.debates-tab'), /No comment collected here/);
      await p.selectOption('.db-only', '');
      await p.click('.db-sub [data-sub=""]'); await p.click('[data-theme-key="okapi"]'); await p.click('.db-to-recent'); assert.deepEqual([await parts(), (await who('okapi')).length], [['okapi'], 8], 'from a theme: that theme, one week, everyone');
      assert.equal((await p.evaluate(() => window.__calls)).filter((x) => x === 'dash_debates_recent').length, 1);
    }
    assert.equal(await p.innerText('[data-sub="rare"]'), 'Unique views'); await p.click('[data-sub="rare"]'); await p.waitForSelector('[data-box="few"]');
    await p.selectOption('.db-only', '');
    await p.evaluate(() => { document.querySelectorAll('.db-why').forEach((d) => { d.open = true; }); }); await fits('rare, all open'); assert.doesNotMatch((await p.innerText('.debates-tab')).replace(/Rare\?/g, ''), real ? /Rare (here|views)/ : /\brare\b/i, 'the word is unique since 2 Jan 2027');
    if (shots) { await p.evaluate(() => { document.querySelectorAll('.db-why').forEach((d) => { d.open = false; }); }); await p.screenshot({ path: path.join(shots, `debates_rare_${w}.png`), fullPage: true }); }
    if (!real) {
      const ids = (b) => p.$$eval(`[data-box="${b}"] .db-rare`, (x) => x.map((y) => y.dataset.rare)), box = async (b) => (await p.textContent(`[data-box="${b}"]`)).replace(/\s+/g, ' ');
      assert.deepEqual([await ids('few'), await ids('known'), await ids('quiet')], [['one', 'share', 'two'], ['told'], ['gone', 'stale']], 'four of 90 are few; searched first, known elsewhere apart, earlier shows last');
      assert.match(await box('few'), /No theme yet: Gnus.*Changed mind.*Changed\. Was: gnus <i>run<\/i>/); assert.match(await box('few'), /In their wordsThey <i>do<\/i> fly/);
      assert.match(await box('up'), /Okapi run\. Okapi.*: 3 people of \d+ on this theme.*Fewer zebras <b>now<\/b> Zebra prices: 3 people of \d+, 2 on \d+ \w+/);
      assert.match(await box('few'), /How many say it: 4 of 90 people, <i>up<\/i> from 1 in November counted \d+ \w+/); assert.match(await box('quiet'), /30 of 90 then counted \d+ \w+, not counted again for 50 days/, 'an old count says so and decides nothing'); assert.deepEqual([await ids('up'), await ids('crowd')], [['three'], ['most']], 'the share decides, and nothing is left out');
      assert.match(await box('lone'), /More zebras/); assert.doesNotMatch(await box('lone'), /Rain/, 'a reason already chosen stands once');
      assert.equal(await p.locator('.debates-tab a[href^="javascript"], .db-rare i').count(), 0);
      assert.deepEqual(await p.$$eval('.db-rare .db-person', (x) => x.map((y) => [y.closest('.db-rare').dataset.rare, y.textContent])), [['one', '(Always <i>against</i> zebras)']], 'a note on the person only where there is one');
      // the days: quick buttons, one day, a range in either order, and everything again
      const all = async () => (await Promise.all(['few', 'known', 'apart', 'up', 'crowd', 'quiet'].map((b) => ids(b).catch(() => [])))).flat().sort(), everything = await all();
      await p.click('[data-span="1"]'); assert.deepEqual(await all(), ['two'], 'a name counts on the day its show came out'); assert.match(await p.innerText('.db-days'), /: 1 of \d+ chosen reasons/); await fits('unique, 1 day');
      await p.click('[data-span="3"]'); assert.deepEqual(await all(), ['one', 'told', 'three', 'two'].sort()); assert.equal(await p.locator('[data-box="quiet"]').count(), 0); assert.deepEqual(await ids('apart'), ['told'], 'left out of the Brief, shown apart');
      await p.fill('.db-from', ago(3)); await p.dispatchEvent('.db-from', 'change'); assert.deepEqual(await all(), ['most', 'share'], 'one day, and the boxes still go by 30 days'); assert.equal(await p.locator('[data-span].active').count(), 0);
      await p.fill('.db-to', ago(60)); await p.dispatchEvent('.db-to', 'change'); assert.deepEqual(await all(), ['gone', 'most', 'share', 'stale'], 'the first and the last day in any order');
      await p.click('[data-span="0"]'); assert.deepEqual(await all(), everything); assert.equal(await p.inputValue('.db-from'), '');
      await p.selectOption('.db-only', 'okapi'); assert.match(await box('few'), /None here now/); await p.selectOption('.db-only', '');
      await p.click('[data-group="local"]'); assert.deepEqual(await ids('few'), ['isle'], 'a country without a theme is local'); assert.match(await box('lone'), /Fruit/); await p.click('[data-group="global"]');
    }
    await p.click('.db-sub [data-sub=""]');
    if (!real) {
      const wide = (sel) => p.$$eval(sel, (x) => x.map((y) => Math.round(y.getBoundingClientRect().width)));
      const [up, down] = await wide('[data-theme-key="zebra"] .db-bar'), [okapi, none] = await wide('[data-theme-key="okapi"] .db-bar');
      assert.ok(up > 0 && Math.abs(up / down - 7) < .3 && okapi === down && none === 0, `bars as long as the people, one scale for all themes: ${[up, down, okapi, none]}`);
      assert.match(await p.innerText('[data-theme-key="zebra"]'), /7 Up\s+Fewer zebras <b>now<\/b>\s+1 Down/);
      assert.deepEqual(await p.$$eval('.db-theme', (x) => x.map((y) => y.dataset.themeKey)), ['zebra', 'okapi', 'quiet'], 'a quiet theme moves down and stays');
      await p.click('[data-theme-key="okapi"]');
      assert.match((await p.innerText('.db-track')).replace(/\s+/g, ' '), /^Tracked daily: Odds <i>: 9% \(\d+ \w+\) · Herds: 4 \(\d+ \w+, stale by 6 days\)$/);
      assert.equal(await p.locator('.db-track a').count(), 1);
      await p.click('.db-back');
      await p.click('[data-theme-key="zebra"]');
      assert.equal(await p.locator('.db-track').count(), 0, 'no such line on a theme without tracked figures');
      const why = await p.$$eval('.db-why summary', (x) => x.map((y) => y.textContent.replace(/\s+/g, ' ').trim()));
      assert.deepEqual(why, ['Fewer zebras <b>now</b> 3 people, +2 since 1 Dec', 'Rain 1 person, 1 old', 'Other reasons 1 person', 'No reason found 3 people', 'More zebras 1 person'], 'most people first, then other reasons, none last, unused reasons gone');
      assert.deepEqual((await p.$$eval('.db-why .db-bar', (x) => x.map((y) => y.style.width))), ['100%', '33.3%', '33.3%'], 'reasons on one scale for both sides, no bar where no reason was given');
      await p.click('.db-why summary');
      const said = Object.fromEntries(await p.$$eval('.db-two >> nth=1 >> li', (x) => x.map((y) => [y.querySelector('b').textContent, y.querySelector('.db-because')?.textContent ?? ''])));
      assert.deepEqual([said.Bob, said.Ann, said.Gx, said.Fx, said.Ex], ['Why: Saw <i>none</i> at the zoo.', '', 'Why: Price.', '', ''], 'a Why line only where the person gave the reason, else no line');
      assert.deepEqual(await p.$$eval('.db-why[open] li > div:first-child > b', (x) => x.map((y) => y.textContent)), ['Bob', 'Ann', 'Cid']);
      const names = (i) => p.$$eval('.db-two', (x, i) => [...x[i].querySelectorAll('section:first-child li > div:first-child > b')].map((y) => y.textContent), i);
      assert.deepEqual(await names(1), ['Cid', 'Bob', 'Ann', 'Gx', 'Fx', 'Ex'], 'a changed mind first, then the newest, six at a time');
      assert.equal(await p.$$eval('.db-meta', (x) => x.filter((y) => /show out \d/.test(y.textContent)).every((y) => /Zoo Weekly · \d+ \w{3}, show out \d+ \w{3}/.test(y.textContent)) && x.some((y) => /show out/.test(y.textContent))), true, 'a show that came out later names both days');
      await p.click('[data-more="zebra|new0"]');
      assert.deepEqual((await names(1)).slice(-2), ['Dx', 'Zed'], 'an old view last, a changed mind or not');
      assert.equal(await p.locator('.db-two >> nth=1').locator('.db-old').count(), 1);
      assert.deepEqual(await p.$$eval('.db-why[open]', (x) => x.length), 1, 'the opened reason stays open');
      assert.deepEqual(await names(2), ['Bob']);
      assert.match(await p.innerText('.db-two >> nth=2'), /same view since Mar 2025/);
      assert.match(await p.innerText('.db-was >> nth=0'), /Changed\. Was: down on rain/);
      assert.equal(await p.locator('.debates-tab a[href^="javascript"]').count(), 0);
      assert.doesNotMatch(await p.innerText('.debates-tab'), /wrong if/i);
    }
    assert.deepEqual(errors, []);
  }
  // The whole-dashboard link shows the same tab (28 Dec 2026) and asks for it through its own door.
  const { p } = await page(1280, 900, 'https://desk.test/?view=all&k=' + 'k'.repeat(32), false);
  await p.waitForSelector('.db-theme');
  assert.equal(await p.isVisible('#mainTabs [data-tab="debates"].active'), true);
  assert.deepEqual((await p.evaluate(() => window.__calls)).filter((c) => /debates/.test(c)), ['dash_share_all:dash_debates']);
  assert.equal(await p.locator('.debates-tab [data-sub]').count(), 0, 'the Recent view is the owner\'s only');
  await browser.close();
  console.log('debates tab ok');
})().catch((e) => { console.error(e); process.exit(1); });
