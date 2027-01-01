// Taps every link of the two News pages that leads into our own dashboard, as the owner does it: phone size, real browser, News
// first, then the tap, and judges what stands on the screen of the tab that opens (his ask, 1 Jan 2027, 16:07 SGT).
// node tap_links.cjs data.json OUT_DIR [--site DIR] [--only TEXT] [--jobs N]   (--only inside: just the tables and charts)
//   data.json  what the signed-in reads would answer (README.md says how it is made). Never in this repo.
//   --site     a local copy of site/ instead of the live one, to test a change or an old version
// OUT_DIR/taps.json has one row a place, OUT_DIR/*.png a picture of each that is not OK.
//   OK      the right tab, the right entry on the screen, with words in it
//   BROKEN  an empty page, an error, the wrong tab, or not the entry that the address names
//   LOOK    the tab opens but the page itself says that the market has no row there, or the entry is off the screen
//   NOT TESTED  the tab needs a read that data.json does not hold
'use strict';
const { chromium } = require('playwright');
const fs = require('node:fs'), path = require('node:path');
const [file, out, ...rest] = process.argv.slice(2), opt = (k, d) => { const i = rest.indexOf(k); return i < 0 ? d : rest[i + 1]; };
const D = JSON.parse(fs.readFileSync(file, 'utf8')), HOME = 'https://macro-desk-lake.vercel.app', SITE = opt('--site', ''), ONLY = opt('--only', ''), JOBS = Number(opt('--jobs', 10));
fs.mkdirSync(out, { recursive: true });
const TYPES = { '.html': 'text/html', '.css': 'text/css', '.js': 'text/javascript', '.svg': 'image/svg+xml', '.png': 'image/png' };

// The answers of the signed-in reads, from data.json. Anything else is refused and noted.
function answer(fn, a = {}) {
  const feeds = [...(D.pages || []), ...(D.dash_feed || [])];
  if (fn === 'dash_index') return { digests: [], book: {}, now: new Date().toISOString() };
  if (fn === 'dash_theme_pages') return [];
  if (fn === 'dash_research') return D.dash_research;
  if (fn === 'dash_feed_index') return D.dash_feed_index[a.p_family] || [];
  if (fn === 'dash_source_lists') return D.dash_source_lists;
  if (fn === 'dash_source_list') return (D.dash_source_list || []).find((x) => x.family === a.p_family && x.d === a.p_d);
  if (fn === 'dash_feed') return feeds.filter((x) => x.family === a.p_family && x.d === a.p_d);
  if (fn === 'dash_feed_of') return feeds.filter((x) => x.family === a.p_family && x.d === a.p_d && a.p_sources.includes(x.source));
  return undefined;
}
// What needs no reader: a study or show by its own number, a chart of the market it names, a market tab that stands on the first market named.
const half = (r) => r.verdict === 'OK' && (r.unread || []).includes('dash_trend') && /[?&]tab=trend\b/.test(r.to); // the tab opens, its marked row needs a read that we don't have
function settled(r) {
  if (r.verdict !== 'OK') return false;
  if (r.inside || half(r)) return true;
  const u = new URL(r.to), q = u.searchParams, plain = (x) => String(x || '').toUpperCase().replace(/^US?T?(\d+Y).*/, 'US$1').replace(/[^A-Z0-9]/g, '');
  if (q.get('study') || q.get('show') || q.get('at') === 'UPCOMING') return true;
  const want = plain(q.get('chart') || (q.get('at') || '').split('.')[0]);
  return !!want && String(r.landed).split(/[\s|·]+/).slice(0, 12).some((w) => plain(w) === want);
}
// The place a link lands on is the element the site itself scrolls to (MacroDeskAttention.reveal).
const WATCH = () => { let m; Object.defineProperty(window, 'MacroDeskAttention', { configurable: true, get: () => m, set: (v) => { m = v; const f = v?.reveal; if (f) v.reveal = (el, ...a) => { window.__landed = el; return f(el, ...a); }; } }); };
const STUB = `window.supabase={createClient:()=>({auth:{getSession:async()=>({data:{session:{access_token:'x',user:{email:'check@example.test'}}}}),getUser:async()=>({data:{user:{email:'check@example.test'}}}),
  onAuthStateChange:()=>({data:{subscription:{unsubscribe(){}}}}),signOut:async()=>({})},from:()=>({select:()=>({})}),
  rpc:async(fn,args)=>{const t=await window.__answer(fn,JSON.stringify(args||{}));return t===null?{data:null,error:{message:'not in the test data'}}:{data:JSON.parse(t),error:null}}})};`;

(async () => {
  const browser = await chromium.launch(), ctx = await browser.newContext({ viewport: { width: 390, height: 844 }, deviceScaleFactor: 1, isMobile: true, hasTouch: true });
  ctx.setDefaultTimeout(20000);
  await ctx.addInitScript(WATCH);
  const unfed = new Map(), errors = new Map(), note = (m, p, x) => m.set(p, [...(m.get(p) || []), x]);
  await ctx.exposeBinding('__answer', ({ page }, fn, args) => { const r = answer(fn, JSON.parse(args)); if (r === undefined) { note(unfed, page, fn); return null; } return JSON.stringify(r ?? null); });
  ctx.on('page', (p) => p.on('pageerror', (e) => note(errors, p, String(e).slice(0, 160))));
  const kept = new Map(); // a data file is fetched once for all taps
  await ctx.route('**/*', async (route) => {
    const q = route.request(), u = new URL(q.url());
    try {
      if (/supabase(\.min)?\.js$/.test(u.pathname)) return await route.fulfill({ contentType: 'text/javascript', body: STUB });
      if (u.hostname.endsWith('.supabase.co')) return await route.abort();
      if (u.origin === HOME && u.pathname.startsWith('/api/')) { note(unfed, q.frame().page(), u.pathname); return await route.fulfill({ status: 401, contentType: 'application/json', body: '{}' }); }
      if (u.origin === HOME && SITE) {
        const f = path.join(SITE, u.pathname === '/' ? 'index.html' : u.pathname);
        return await (fs.existsSync(f) ? route.fulfill({ contentType: TYPES[path.extname(f)] || 'application/octet-stream', body: fs.readFileSync(f) }) : route.fulfill({ status: 404, body: '' }));
      }
      if (u.origin !== HOME && u.hostname !== 'raw.githubusercontent.com' && u.hostname !== 'cdn.jsdelivr.net') return await route.abort(); // posts, pictures, fonts
      const k = u.origin + u.pathname;
      if (!kept.has(k)) kept.set(k, route.fetch({ timeout: 45000 }).then(async (r) => ({ status: r.status(), headers: r.headers(), body: await r.body() })));
      const r = await kept.get(k);
      if (r.status !== 200) kept.delete(k);
      const h = { ...r.headers }; delete h['content-encoding']; delete h['content-length'];
      await route.fulfill({ status: r.status, headers: h, body: r.body });
    } catch { kept.delete(u.origin + u.pathname); await route.abort().catch(() => {}); }
  });

  const rows = [], work = [];
  const judge = async (p, row) => {
    const u = new URL(row.to), tab = u.searchParams.get('view') === 'analogs' ? 'analogs' : u.searchParams.get('tab'), study = u.searchParams.get('study') || '', show = u.searchParams.get('show') || '';
    await p.waitForLoadState('domcontentloaded').catch(() => {});
    const read = () => p.evaluate(({ study, show }) => {
      const vis = (e) => { if (!e) return false; const r = e.getBoundingClientRect(), bar = document.querySelector('.topbar')?.getBoundingClientRect().bottom || 0; return r.height > 0 && r.bottom > bar && r.top < innerHeight; };
      const t = (e) => (e?.innerText || '').replace(/\s+/g, ' ').trim(), body = [...document.querySelectorAll('[id^="view-"]')].filter((x) => !x.hidden && x.offsetParent !== null);
      const marks = [...document.querySelectorAll('.dl-mark'), ...(window.__landed?.isConnected ? [window.__landed] : [])], mark = marks.find(vis), say = document.querySelector('.dl-note:not([hidden])');
      const cards = [...document.querySelectorAll('.st-card')];
      const near = say && show ? (say.previousElementSibling?.nodeName === 'SUMMARY' ? say.parentElement : say.previousElementSibling) : null, head = near?.nodeName === 'DETAILS' ? near.querySelector('summary') : near;
      const under = (e) => { let x = t(e); for (let n = say.nextElementSibling; n && x.length < 700 && !/^H[1-4]$/.test(n.nodeName); n = n.nextElementSibling) x += ' ' + t(n); return x; };
      return { tab: [...document.querySelectorAll('[data-tab].active')].map((x) => x.dataset.tab), words: body.map(t).join(' ').length, text: body.map(t).join(' ').slice(0, 3000),
        note: t(say), marks: marks.length, mark: mark ? t(mark).slice(0, 260) : '', cards: cards.length, card: cards.length === 1 ? { key: cards[0].dataset.study, text: t(cards[0]), seen: vis(cards[0].querySelector('h3')) } : null,
        show: near ? { text: under(near), seen: vis(head), has: !!near.querySelector(`a[href*="${show}"]`) || !!say.querySelector(`a[href*="${show}"]`) } : null,
        chart: [...document.querySelectorAll('#view-scores h2, #view-scores h3, #view-scores select option:checked')].filter((x) => x.offsetParent || x.nodeName === 'OPTION').map((x) => x.textContent.trim()).join(' | ').slice(0, 200),
        season: t(document.querySelector('#ssBody h3')), busy: /^(?:Loading|Opening)|Loading…/.test(body.map(t).join(' ').slice(-400)), day: document.querySelector('#feedDate')?.value || '', wide: document.documentElement.scrollWidth - innerWidth };
    }, { study, show }).catch((e) => ({ gone: String(e).slice(0, 120) }));
    let s = {}, same = 0;
    for (let i = 0; i < 60; i++) { // until the page has stood still for two seconds, at most 30
      await p.waitForTimeout(500);
      const n = await read(), still = n.words === s.words && n.mark === s.mark && n.note === s.note && !n.busy && n.words > 60;
      s = n; same = still ? same + 1 : 0;
      if (same >= 4 && (i >= 9 || study || (show && s.note))) break;
    }
    let v = 'OK', why = '';
    const bad = (x, w) => { if (v !== 'BROKEN') { v = x; why = w; } };
    const at = u.searchParams.get('at') || '';
    if (s.gone) bad('BROKEN', s.gone);
    else if (!s.tab.includes(tab)) bad('BROKEN', `opened ${s.tab.join('+') || 'nothing'} instead of ${tab}`);
    else if (study) {
      if (!s.card) bad('BROKEN', s.cards ? `${s.cards} studies instead of ${study}` : `empty: no study ${study}`);
      else if (s.card.key.split('|')[1].toLowerCase() !== study.toLowerCase() && !s.card.text.includes(study) && !(D.dash_research.studies || []).some((x) => `${x.by}|${x.id}` === s.card.key && (x.runs || []).includes(study))) bad('BROKEN', `opened ${s.card.key} instead of ${study}`);
      else if (s.card.text.length < 120) bad('BROKEN', 'the study has no words');
      else if (!s.card.seen) bad('LOOK', 'the study is off the screen');
    } else if (show) {
      if (/not in the summaries/.test(s.note) || !s.show?.has) bad('BROKEN', `the show ${show} has no summary there`);
      else if (s.show.text.length < 150) bad('LOOK', 'the summary of the show is very short');
      else if (!s.show.seen) bad('LOOK', 'the show is off the screen');
      if (u.searchParams.get('d') && s.day && s.day !== u.searchParams.get('d')) bad('BROKEN', `opened the day ${s.day}`);
    } else if (s.words < 200 || /could not (?:be )?(?:read|loaded|load)|Nothing matches|Nothing for this date|(?:^|\. )[A-Z][a-z ]{2,24} unavailable\./i.test(s.text.slice(0, 600))) bad(unfed.has(p) ? 'NOT TESTED' : 'BROKEN', `empty or failed: ${s.text.slice(0, 120)}`);
    else if (/has no row of its own|not on the attention list/.test(s.note)) bad('LOOK', s.note.slice(0, 200));
    else if (at && at !== 'UPCOMING' && !s.mark && !['seasonality', 'technicals', 'hybrid', 'movers', 'trend', 'analogs'].includes(tab)) bad('LOOK', s.marks ? 'the marked row is off the screen' : 'no row is marked');
    if (errors.has(p)) bad(v === 'OK' ? 'LOOK' : v, `${why} script error: ${errors.get(p)[0]}`.trim());
    Object.assign(row, { verdict: v, why, landed: (s.card?.text || s.show?.text || s.mark || s.season || s.chart || s.text || '').slice(0, 260), note: s.note || '', unread: [...new Set(unfed.get(p) || [])] });
    if (v !== 'OK' || rest.includes('--pictures')) { row.picture = `${row.page}_${row.n}.png`; await p.screenshot({ path: path.join(out, row.picture) }).catch(() => {}); }
    await p.close().catch(() => {});
  };

  // What opens inside the page itself: a tap on a market in a table must open its card, with words and a drawn price chart; and every price
  // chart of the page must draw.
  // The Brief shows one page in sub-tabs: before a tap, the sub-tab that holds the element is opened by its own button.
  const stand = async (news, el) => {
    const part = await el.evaluate((e) => { const b = e.closest('#feedBody[data-brief]'), p = e.closest('[data-brief-part]')?.dataset.briefPart; return b && p && p !== b.dataset.brief ? p : ''; });
    if (part) { await news.locator(`#briefSeg [data-part="${part}"]`).click({ timeout: 6000 }); await news.waitForTimeout(150); }
  };
  const inside = async (news, page) => {
    const found = [], add = (words, verdict, why, x = {}) => found.push({ n: `in${found.length + 1}`, inside: true, page, words, item: x.item || '', around: '', to: HOME + '/', also: [], verdict, why, landed: x.text || '', note: '', unread: [] });
    const parts = news.locator('#briefSeg button:visible');
    for (let i = 0; i < await parts.count(); i++) {
      const name = (await parts.nth(i).textContent()).trim();
      await parts.nth(i).click({ timeout: 6000 }).catch(() => {}); await news.waitForTimeout(200);
      const k = await news.locator('#feedBody article.gt-item:visible').count();
      add(`Sub-tab ${name}`, k ? 'OK' : 'BROKEN', k ? '' : 'the sub-tab shows no item', { text: `${k} items` });
    }
    const refs = news.locator('#feedBody a.item-ref'), r = await refs.count();
    for (let i = 0; i < r; i++) { // "item 18" in a text opens item 18, in whichever sub-tab it stands
      const a = refs.nth(i), to = await a.getAttribute('data-item');
      await stand(news, a);
      await a.evaluate((e) => { const row = e.closest('.nt-more')?.previousElementSibling; if (row && !row.classList.contains('on')) row.querySelector('.nt-m').click(); for (let d = e.closest('details'); d; d = d.parentElement.closest('details')) d.open = true; e.scrollIntoView({ block: 'center' }); }); // its card and its closed Sources open first
      await news.waitForTimeout(500); // the charts around it have drawn and nothing moves under the finger
      const err = await a.tap({ timeout: 6000 }).then(() => '', (e) => String(e).split('\n')[0].slice(0, 100)); await news.waitForTimeout(200);
      const ok = await news.evaluate((n) => { const e = [...document.querySelectorAll('#feedBody article.gt-item')].find((x) => x.querySelector('.tt-n')?.textContent.trim() === n), b = e?.getBoundingClientRect(); return !!b && b.height > 20 && b.top > 0 && b.top < innerHeight / 2; }, to);
      add(`${await a.textContent()} in a text`, ok && !err ? 'OK' : 'BROKEN', err ? 'hard to tap: ' + err : ok ? '' : `item ${to} is not at the top of the screen`);
    }
    await news.evaluate(() => document.querySelectorAll('.nt-row.on .nt-m').forEach((m) => m.click()));
    const marks = news.locator('#feedBody .nt-row .nt-m'), n = await marks.count();
    for (let i = 0; i < n; i++) {
      const m = marks.nth(i), name = (await m.textContent()).trim();
      await stand(news, m);
      const err = await m.tap({ timeout: 6000 }).then(() => '', (e) => String(e).split('\n')[0].slice(0, 100));
      const see = () => m.evaluate((el) => {
        const row = el.closest('.nt-row'), card = row.nextElementSibling?.matches('.nt-more') ? row.nextElementSibling : null, charts = [...(card?.querySelectorAll('.px-market') || [])];
        const box = charts.find((c) => !c.firstChild); if (box) box.scrollIntoView({ block: 'center' });
        return { item: (row.closest('article,.tt-item')?.querySelector('b')?.textContent || '').slice(0, 130), open: !!card && card.getBoundingClientRect().height > 20, text: (card?.innerText || '').replace(/\s+/g, ' ').trim(),
          charts: charts.length, drawn: charts.filter((c) => c.querySelector('svg path')).length, wide: document.documentElement.scrollWidth - innerWidth };
      });
      let x = await see();
      for (let k = 0; k < 12 && (!x.open || x.drawn < x.charts); k++) { await news.waitForTimeout(250); x = await see(); }
      const why = err ? 'hard to tap: ' + err : !x.open ? 'the tap opened no card' : x.text.length < 80 ? 'the card is empty' : x.drawn < x.charts ? `${x.charts - x.drawn} price chart(s) did not draw` : '';
      const look = x.wide > 2 ? 'the open card is wider than the screen' : !x.charts && !/no (?:\w+ ){0,3}chart/i.test(x.text) ? 'the card has no price chart and does not say why' : '';
      add(name, why ? 'BROKEN' : look ? 'LOOK' : 'OK', why || look, { item: x.item, text: x.text.slice(0, 260) });
      if (why || look) await news.screenshot({ path: path.join(out, `${page}_in${found.length}.png`) }).catch(() => {});
    }
    const charts = news.locator('#feedBody .px-market'), all = await charts.count(); let drawn = 0;
    for (let i = 0; i < all; i++) {
      const c = charts.nth(i);
      if (await c.evaluate((e) => !!e.closest('.nt-more'))) { drawn += await c.locator('svg path').count() ? 1 : 0; continue; } // judged with its card
      await stand(news, c);
      await c.scrollIntoViewIfNeeded({ timeout: 3000 }).catch(() => {});
      const ok = await c.locator('svg path').first().waitFor({ state: 'attached', timeout: 4000 }).then(() => true, () => false);
      if (ok) drawn++; else add('Price chart: ' + await c.getAttribute('data-market'), 'BROKEN', 'the price chart did not draw');
    }
    console.log(`${page}: ${await parts.count()} sub-tabs, ${r} "item N" links, ${n} markets in tables opened by tap, ${drawn} of ${all} price charts drawn`);
    return found;
  };

  for (const [page, label, at] of [['opus_writer', 'Opus 5.6', '/'], ['neon_writer', 'Neon', '/?tab=neonnews']]) {
    const news = await ctx.newPage();
    await news.goto(HOME + at, { waitUntil: 'domcontentloaded' });
    await news.waitForFunction((w) => document.querySelectorAll('#feedBody .tt-item').length > 3 && document.querySelector('#feedBody [data-day]')?.textContent.includes(w), label);
    await news.waitForTimeout(1500);
    if (!ONLY || ONLY === 'inside') rows.push(...await inside(news, page));
    await news.evaluate(() => document.querySelectorAll('.nt-row:not(.on) .nt-m[role="button"]').forEach((m) => m.click())); // whatever a tap did not open, so that its links are still checked
    const links = await news.evaluate((home) => {
      document.querySelectorAll('#feedBody details').forEach((d) => { d.open = true; });
      let n = 0; const inside = (a) => { try { const u = new URL(a.href, location.href); return u.origin === home && (u.searchParams.has('tab') || u.searchParams.has('view')); } catch { return false; } };
      return [...document.querySelectorAll('#feedBody a[href], #feedBody [data-gt-go]')].filter((a) => a.dataset.gtGo || inside(a)).map((a) => {
        a.dataset.tap = ++n; const it = a.closest('article,.tt-item,li,p'), b = a.closest('p,li,div');
        const all = (b?.textContent || '').replace(/\s+/g, ' '), i = all.indexOf(a.textContent.trim());
        return { n, to: a.dataset.gtGo ? `${home}/?tab=${a.dataset.gtGo}&at=${a.dataset.at || ''}` : new URL(a.href, home).href.split('#card=')[0], button: !!a.dataset.gtGo, words: a.textContent.trim().slice(0, 120),
          item: (it?.querySelector('h3,h4,summary,b')?.textContent || it?.textContent || '').replace(/\s+/g, ' ').trim().slice(0, 130), around: all.slice(Math.max(0, i - 160), i + 60), sources: !!a.closest('.tt-src,.nt-src,.nt-after,small,details') };
      });
    }, HOME);
    const total = links.length, first = new Map();
    for (const l of links) { l.page = page; if (ONLY && !l.to.includes(ONLY)) continue; const k = l.to; if (first.has(k)) first.get(k).also.push(l.n); else { l.also = []; first.set(k, l); } }
    console.log(`${label}: ${total} links into the dashboard, ${first.size} different places`);
    for (const row of first.values()) {
      rows.push(row);
      while (work.length >= JOBS) await Promise.race(work);
      const a = news.locator(`[data-tap="${row.n}"]`), t0 = Date.now();
      await stand(news, a);
      let p;
      if (row.button) { p = await ctx.newPage(); await p.goto(row.to, { waitUntil: 'domcontentloaded' }); row.how = 'address'; } // the button goes there inside the same page; the address lands the same way
      else {
        const opens = ctx.waitForEvent('page', { timeout: 9000 }).catch(() => null);
        await a.click({ timeout: 6000 }).catch(async (e) => { row.how = 'hard to tap: ' + String(e).split('\n')[0].slice(0, 100); await a.evaluate((x) => x.click()).catch(() => {}); });
        p = await opens;
        if (!p) { Object.assign(row, { verdict: 'BROKEN', why: 'the tap opened nothing', landed: '', note: '', unread: [] }); continue; }
      }
      const job = judge(p, row).catch((e) => Object.assign(row, { verdict: 'BROKEN', why: String(e).slice(0, 160) })).finally(() => { work.splice(work.indexOf(job), 1); row.ms = Date.now() - t0; });
      work.push(job);
    }
    await Promise.all(work); await news.close();
  }
  await browser.close();
  fs.writeFileSync(path.join(out, 'taps.json'), JSON.stringify(rows, null, 1));
  fs.writeFileSync(path.join(out, 'to_read.txt'), rows.filter((r) => !settled(r)).map((r) => `${r.verdict} | ${r.page.slice(0, 4)} ${r.n} | ${r.words.slice(0, 40)} | ${r.to.replace(HOME, '').split('#')[0].slice(0, 70)} | SAYS ${r.around.slice(-150)} | OPENS ${(r.landed || '').slice(0, 110)}`).join('\n') + '\n');
  const c = {}; rows.forEach((r) => { c[r.verdict] = (c[r.verdict] || 0) + 1; }); console.log(JSON.stringify(c));
  if (rows.some(half)) console.log(`${rows.filter(half).length} links to Trend: the tab opens; whether it stands on the right market is not tested`);
  for (const r of rows.filter((x) => x.verdict !== 'OK')) console.log(`${r.verdict} | ${r.page} | ${r.item.slice(0, 60)} | "${r.words.slice(0, 50)}" | ${r.to.replace(HOME, '')} | ${r.why}${r.how ? ' | ' + r.how : ''}`);
  process.exitCode = rows.some((r) => r.verdict === 'BROKEN') ? 1 : 0;
})().catch((e) => { console.error(e); process.exit(2); });
