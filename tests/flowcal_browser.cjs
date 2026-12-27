// Offline test. node tests/flowcal_browser.cjs [flowcal.json] [screenshot directory]
'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const {chromium} = require('playwright');
const site = path.join(__dirname, '..', 'site');
const doc = JSON.parse(fs.readFileSync(process.argv[2] || path.join(site,'../flowcal/sample/flowcal.json')));
const out = process.argv[3];
const HOUR = 36e5, DAY = 24 * HOUR, built = Date.parse(doc.built_at);
const clock = Math.max(built + HOUR / 4, Date.parse('2026-12-27T03:00:00Z'));
const index = fs.readFileSync(path.join(site,'index.html'), 'utf8');
assert.ok(index.includes('flowcal.js') && index.indexOf('flowcal.js') < index.indexOf('attention.js'));

async function check(browser, width, theme) {
  const page = await browser.newPage({viewport:{width,height:900}, colorScheme:theme});
  page.setDefaultTimeout(6000);
  const errors = [];
  page.on('pageerror', e => errors.push(e.message));
  await page.route('**/*', r => r.request().url() === 'https://desk.invalid/' ?
    r.fulfill({contentType:'text/html',body:'<meta name="viewport" content="width=device-width"><main></main>'}) : r.abort());
  await page.goto('https://desk.invalid/');
  await page.addStyleTag({path:path.join(site,'style.css')});
  for (const script of ['flowcal.js','attention.js']) await page.addScriptTag({path:path.join(site,script)});
  await page.evaluate(([data,now]) => {
    window.clock = now;
    Date.now = () => window.clock;
    window.edition = data;
    window.requests = [];
    window.fetch = async (url,opts) => {
      window.requests.push([url,opts.credentials,opts.referrerPolicy,opts.redirect]);
      if (window.failed) throw new Error('offline');
      if (window.slow) await new Promise(resolve => { window.release = resolve; });
      return {ok:true,json:async () => structuredClone(window.edition)};
    };
    window.MacroDeskNextDays = {render:async (box,meta) => { box.textContent = 'Next days here'; meta.textContent = ''; }};
    return window.MacroDeskAttentionTab.render(document.querySelector('main'),{active:() => true});
  },[doc,clock]);
  const tab = page.getByRole('button',{name:'Money due',exact:true});
  const next = page.getByRole('button',{name:'Next 2 days',exact:true});
  const mode = k => page.locator('[data-period="' + k + '"]');
  const row = id => page.locator('.fc-row[data-id="' + id + '"]');
  const refresh = async () => {
    await tab.click();
    await page.waitForSelector('.fc-wrap');
  };
  const dates = () => page.locator('.fc-wrap > .fc-day').evaluateAll(els => els.map(s => s.dataset.day));
  const fits = async where => {
    const wide = await page.evaluate(() => [...document.querySelectorAll('html,body,main,.fc-wrap,.fc-line,.fc-detail,.fc-reveal,.fc-links')]
      .filter(e => e.clientWidth && e.scrollWidth > e.clientWidth + 1).map(e => [e.className,e.scrollWidth,e.clientWidth]));
    assert.deepEqual(wide,[],where + ' ' + width + ' ' + JSON.stringify(wide.slice(0,3)));
  };
  assert.deepEqual(await page.locator('.att-views button').allTextContents(), ['Next 2 days','Attention','Money due']);
  assert.equal(await next.getAttribute('aria-pressed'),'true');
  await refresh();
  const [[url,...opts]] = await page.evaluate(() => window.requests);
  assert.match(url,/\/flowcal-data\/flowcal\.json\?t=/);
  assert.deepEqual(opts,['omit','no-referrer','error']);
  assert.equal(await mode('five').getAttribute('aria-pressed'),'true');
  const five = await dates();
  assert.ok(five.includes('2026-12-31') && five.at(-1) === '2027-01-04');
  assert.equal(await page.locator('.fc-lead').count(),3);
  assert.match(await page.locator('.fc-foot summary').innerText(),/Sources read 27 Dec/);
  const key = 'kr:000660:2026q3';
  assert.match(await page.locator('.fc-lead').first().innerText(), /SK hynix/);
  assert.equal(await page.locator('.fc-more[open]').count(),0);
  assert.match(await page.locator('[data-day="2026-12-31"] .fc-marker').innerText(),/TSMC.*7 January/);
  assert.equal(await row('tw:2330:2026-12-10').count(),0,'only the earlier date is in this window');
  assert.equal(await page.locator('.fc-wrap > .fc-day .fc-fill').count(),
    doc.rows.filter(r => five.includes(r.date) && r.pct > 1).length);
  for (const [day, ids, count] of await page.locator('.fc-wrap > .fc-day').evaluateAll(days =>
    days.map(s => [s.dataset.day,[...s.querySelectorAll(':scope > .fc-row')].map(e=>e.dataset.id),
      s.querySelector('.fc-more summary')?.textContent]))) {
    const rows = doc.rows.filter(r => r.date===day);
    const ordered = rows.filter(r => r.pct).sort((a,b)=>b.pct-a.pct);
    assert.deepEqual(ids,ordered.map(r => r.id));
    if (rows.length > ordered.length) assert.equal(parseInt(count),rows.length-ordered.length);
  }
  await fits('five days');
  if (theme === 'dark') {
    await row(key).locator('summary').click();
    await row(key).locator('.fc-detail').waitFor();
    assert.match(await row(key).innerText(),/Press estimate/);
    assert.match(await row(key).innerText(),/past case/);
    assert.match(await row(key).innerText(),/Public by|First public/);
  }
  if (out) {
    fs.mkdirSync(out,{recursive:true});
    await page.evaluate(() => scrollTo(0,0));
    await page.screenshot({fullPage:true, path:path.join(out,'money_due_' + width + '_' + theme + '.png')});
  }
  await mode('four').click();
  const four = await dates();
  assert.ok(four.includes('2027-01-07') && four.includes('2027-01-22') && four.every(d => d < '2027-01-24'));
  assert.equal(await page.locator('.fc-wrap > .fc-day .fc-lead').count(),0);
  assert.match(await page.locator('.fc-marker[data-id="reminder-au:SDF:scheme"]').innerText(),/Steadfast.*19 January/);
  assert.equal(await row('au:SDF:scheme').count(),1);
  assert.match(await page.locator('[data-day="2027-01-14"] .fc-marker').innerText(), /TotalEnergies.*22 January/);
  assert.equal(await row('au:SDF:scheme').locator('.fc-track').count(),0);
  assert.match(await row('au:SDF:scheme').innerText(),/0\.996%/);
  assert.equal(await row('au:SDF:scheme').locator('..').getAttribute('data-day'),'2027-01-19');
  const legs = await page.locator('.fc-wrap > .fc-day .fc-row:has(.fc-track)').evaluateAll(els => els.map(e => [
    e.dataset.id,parseFloat(e.querySelector('.fc-fill').style.width),
    getComputedStyle(e.querySelector('.fc-fill')).backgroundColor]));
  assert.ok(legs.length>=3);
  const factors = legs.map(([id,bar]) => bar/doc.rows.find(r => r.id===id).pct);
  assert.ok(Math.max(...factors)-Math.min(...factors)<.001,'one comparison scale across days');
  assert.ok(new Set(legs.map(a => a[2])).size>=2,'side changes the colour');
  await fits('four weeks');
  await mode('all').click();
  assert.equal((await dates()).at(-1),doc.through);
  await page.evaluate(() => document.querySelectorAll('.fc-wrap details').forEach(d => { d.open=true; }));
  await page.waitForFunction(() => document.querySelectorAll('.fc-row').length===document.querySelectorAll('.fc-row .fc-detail').length);
  await fits('all open');
  const words = await page.locator('.fc-wrap').innerText();
  assert.doesNotMatch(words,/—|→|←|⇒|\$0(?:\.00)?\b(?!\.)|undefined|NaN/);
  assert.match(words,/not published/);
  assert.match(words,/Bank for International Settlements 2025/);
  assert.match(words,/Eurosystem/);
  assert.match(words,/No past case/);
  assert.ok(await page.locator('.fc-detail a').evaluateAll(links=>links.length>20 &&
    links.every(a => a.href.startsWith('https://') && a.rel.includes('noreferrer'))));
  await mode('five').click();
  await page.evaluate(() => {
    window.clock += 18 * 36e5;
    const r = window.edition.rows.find(r=>r.id==='kr:000660:2026q3');
    Object.assign(r,{checked:'2026-11-01',carried:true,read_at:'2026-12-26T11:00:00Z',
      conversion_date:'2026-12-22',event:'<img src=x onerror=alert(1)>',url:'javascript:alert(1)'});
    window.edition.sources.tw.state = 'carried';
    const base = {...r, event:'Test payment.', side:'buys', carried:false, checked:'2026-12-27', url:'https://example.org/'};
    window.edition.rows.push({...base,id:'one',pct:1}, {...base,id:'over',pct:1.01});
    window.edition.rows.push({...r,id:'forecast',date:'2026-12-30',pct:null,amount:null,usd:null,foreign_usd:null,
      fraction:null,prior:{date:'2025-12-30',amount:210},status:'expected'});
  });
  await refresh();
  assert.match(await page.locator('[role=status]').innerText(),/Stale file|hours old/);
  const target = row(key);
  assert.match(await target.innerText(),/Last checked 1 Nov 2026/);
  assert.match(await target.innerText(),/Last good read/);
  assert.match(await target.innerText(),/Conversion stale by/);
  await target.locator('summary').click();
  await target.locator('.fc-detail').waitFor();
  assert.equal(await target.locator('img').count(),0);
  assert.match(await target.innerText(),/Link unavailable/);
  assert.match(await page.locator('.fc-foot summary').innerText(),/Taiwan/);
  assert.equal(await row('forecast').locator('.fc-track').count(),0);
  assert.equal(await row('one').locator('.fc-track').count(),0);
  assert.equal(await row('over').locator('.fc-track').count(),1);
  assert.notEqual(await row('over').locator('.fc-fill').evaluate(e => getComputedStyle(e).backgroundColor),
    await row(key).locator('.fc-fill').evaluate(e => getComputedStyle(e).backgroundColor));
  await row('forecast').locator('..').locator('> summary').click();
  assert.match(await row('forecast').innerText(), /Expected, not announced/);
  await fits('stale');
  await page.evaluate(() => { window.clock = Date.parse('2026-12-28T21:59:59Z'); });
  await refresh();
  assert.ok((await dates()).includes('2026-12-28'));
  await page.evaluate(() => { window.clock = Date.parse('2026-12-28T22:00:00Z'); });
  await refresh();
  assert.ok(!(await dates()).includes('2026-12-28'),'rolled at the New York close');
  await page.evaluate(() => { window.failed=true; window.clock+=10*86400e3; });
  await refresh();
  assert.match(await page.locator('[role=status]').innerText(),/Refresh failed/);
  assert.equal(await row(key).count(),0);
  assert.equal(await row('au:CKF:2027h1').count(),1,'manual notices have separate check dates');
  assert.match(await row('au:CKF:2027h1').textContent(), /Dollar calculation expired/);
  assert.equal(await page.locator('.fc-row[data-id^="tw:"]').count(),0,'expired feed');
  await page.evaluate(() => { window.failed=false; window.slow=true; window.clock+=600000; });
  await tab.click();
  await page.waitForFunction(() => typeof window.release === 'function');
  await next.click();
  await page.evaluate(() => window.release());
  await page.waitForSelector('.att-tab:text("Next days here")');
  assert.equal(await page.locator('.fc-wrap').count(),0,'late response cannot paint over a different tab');
  assert.deepEqual(errors,[]);
  console.log(width + ' ' + theme + ' passed');
  await page.close();
}

(async () => {
  const browser = await chromium.launch({headless:true});
  try {
    for (const width of [390,1280]) for (const theme of ['light','dark']) await check(browser,width,theme);
  } finally { await browser.close(); }
})().catch(e => { console.error(e); process.exitCode=1; });
