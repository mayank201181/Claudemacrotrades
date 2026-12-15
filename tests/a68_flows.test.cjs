// Run from repo root with tests/package.json dependencies installed.
// Aggregate-only synthetic data. No contact with the desk or any publisher.
const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const { JSDOM } = require('jsdom');

function fixture() {
  const report = { status:'ok', stale_days:0, as_of:'2026-12-14', due:'2026-12-14', next_due_utc:'2026-12-15T22:15:00Z' };
  const weekly = Array.from({length:120}, (_,i) => {
    const date = new Date(Date.parse('2026-12-11') - (119-i)*604800000).toISOString().slice(0,10);
    const flow = {value:i%2 ? 1 : -.2, pct:70, z:.5, avg4:.4, pct4:46, z4:-.2};
    return {date, dxy:100+i/10, series:{total:flow, Japan:{...flow, fx_pct:-.25, fx_rank:9}}};
  });
  return { version:1, generated_utc:'2026-12-14T23:00:00Z', as_of:'2026-12-14', week_end:'2026-12-11',
    coverage:{as_of:'2026-12-14', classes:7, Japan:15, Europe:65, total:80, hedged:4, unhedged:76,
      pct:5, private_ready:false, prospective:{}, mufg:{registered:0,failed:0,refused:false}},
    scope:'Synthetic <script> text', verdict:'DESCRIPTIVE ONLY', finding:'Test <img> only.',
    origins:{Japan:{...report, pair:'USDJPY'}, Europe:{...report,status:'unavailable',as_of:null}},
    weekly, daily:[{date:'2026-12-14',series:{total:{value:0,pct:5,z:-1.2}}}],
    thresholds:{low:null,high:null} };
}

function page(data, now = '2026-12-15T02:00:00Z') {
  const {window:w} = new JSDOM('<main></main>', {runScripts:'outside-only'});
  const el = w.document.querySelector('main');
  const urls = [];
  w.Date.now = () => Date.parse(now);
  w.AbortSignal.timeout = () => new w.AbortController().signal;
  w.fetch = async (url, opts) => {
    urls.push([url,opts]);
    if (url.includes('/flows-data/')) return {ok:!!data, json:async()=>data};
    return {ok:true, json:async()=>url.includes('laggards') ? null : {targets:[]}};
  };
  for (const name of ['lag','flows','drivers']) {
    w.eval(fs.readFileSync(require.resolve('../site/'+name+'.js'), 'utf8'));
  }
  const esc = x => { const p = w.document.createElement('span'); p.textContent = x; return p.innerHTML; };
  const deps = {active:()=>true, esc, store:()=>null};
  return {el, w, urls, deps, mount:() => w.MacroDeskFlows.mount(el,deps)};
}

test('A68 draws a signed quote, ranked readings, daily zero and absent buckets without interpreting markup', async () => {
  const {el, urls, mount} = page(fixture());
  await mount();
  assert.match(urls[0][0], /\/flows-data\/flows.json\?/);
  assert.equal(urls[0][1].credentials,'omit');
  assert.match(el.textContent, /USD 1.00bn \(p70 · \+0.5σ\)/);
  assert.match(el.textContent, /No validated desk band/);
  assert.match(el.textContent, /2 below, 0 above/);
  assert.match(el.textContent, /−0.25%USDJPY p9/);
  assert.match(el.textContent, /14 Dec 2026/);
  assert.match(el.textContent, /Unavailable · Europe/);
  assert.match(el.textContent, /Hedged US———/);
  assert.match(el.querySelector('details table').textContent, /Unhedged US0p5/);
  assert.equal(el.querySelector('script,img'),null);
  assert.match(el.querySelector('a').href,/\/flows\/study.md$/);
  assert.equal(el.querySelector('.eqf-alert'),null);
});

test('A68 calendar ranges, disconnected lines, keyboard readout and missing weekly flows', async () => {
  const d = fixture();
  d.weekly.at(-2).dxy = null;
  d.weekly.at(-2).series.total = {};
  const {el, w, mount} = page(d);
  await mount();
  assert.doesNotMatch(el.textContent,/Last 4 weeks/);
  for (const [name,n] of [['1Y',52],['6M',26],['2Y',104],['Max',120]]) {
    el.querySelector('[data-weeks="'+name+'"]').click();
    assert.equal(el.querySelector('[aria-pressed=true]').textContent,name);
    assert.equal(el.querySelectorAll('rect').length,n-1);
    for (const path of el.querySelectorAll('path')) assert.equal(path.getAttribute('d').split('M').length,3);
  }
  const plot = el.querySelector('[role=slider]');
  plot.dispatchEvent(new w.KeyboardEvent('keydown',{key:'ArrowLeft'}));
  assert.match(plot.getAttribute('aria-valuetext'),/4 Dec 2026.*Wk —.*DXY —/);
  assert.doesNotMatch(el.innerHTML,/NaN|undefined|Infinity/);
});

test('A68 ages a stopped feed after its exact UTC deadline, skipping weekends and local holidays', async () => {
  for (const [now, expected] of [['2026-12-23T22:14:59Z',0], ['2026-12-23T22:15:00Z',1],
    ['2026-12-24T22:14:59Z',1], ['2026-12-28T23:00:00Z',2], ['2026-12-29T22:15:00Z',3]]) {
    const d = fixture();
    d.origins.Europe = { ...d.origins.Japan, next_due_utc:'2026-12-23T22:15:00Z', pair:'EURUSD' };
    const {el,mount} = page(d,now);
    await mount();
    assert.equal(el.textContent.includes('Europe stale by ' + expected + ' day'),expected > 0);
    if (!expected) assert.doesNotMatch(el.textContent,/Europe stale/);
  }
  const d = fixture();
  Object.assign(d.origins.Japan, {status:'stale', stale_days:2, as_of:'2026-12-10'});
  const {el,mount} = page(d,'2026-12-15T22:15:00Z');
  await mount();
  assert.match(el.textContent,/Japan stale by 3 days/);
});

test('A68 missing, malformed and inconsistent snapshots fail closed without hiding Drivers', async () => {
  for (const data of [null, {}, {...fixture(), week_end:'2026-12-04'}, {...fixture(), verdict:'EDGE'}]) {
    const {el,w,deps} = page(data);
    w.MacroDeskDrivers.render(el,deps);
    await new Promise(r=>setImmediate(r));
    assert.match(el.textContent, /Flow aggregates unavailable/);
    assert.match(el.textContent, /What's moving each market/);
    assert.equal(el.querySelector('.eqf-plot'),null);
    assert.doesNotMatch(el.textContent, /EDGE/);
  }
});

test('A68 late response cannot replace a refreshed aggregate', async () => {
  const {el,w,mount} = page(null);
  let release;
  w.fetch = () => new Promise(resolve=>{release=resolve;});
  const old = mount();
  w.MacroDeskFlows.reset();
  w.fetch = async()=>({ok:true,json:async()=>({...fixture(),scope:'New sample'})});
  await mount();
  release({ok:true,json:async()=>({...fixture(),scope:'Old sample'})});
  await old;
  assert.match(el.textContent,/New sample/);
  assert.doesNotMatch(el.textContent,/Old sample/);
});

test('A68 Chromium at 390 × 844 in light and dark, with tap and range changes', async () => {
  const browser = await require('playwright').chromium.launch();
  try {
    for (const colorScheme of ['light','dark']) {
      const p = await browser.newPage({viewport:{width:390,height:844},isMobile:true,hasTouch:true,colorScheme});
      await p.setContent('<meta name="viewport" content="width=device-width, initial-scale=1"><main></main>');
      for (const f of ['style.css','flows.css']) await p.addStyleTag({path:require.resolve('../site/'+f)});
      for (const f of ['lag.js','flows.js','drivers.js']) await p.addScriptTag({path:require.resolve('../site/'+f)});
      await p.evaluate(d => {
        window.fetch = async url => ({ok:true,json:async()=>url.includes('flows-data') ? d : null});
        Date.now = () => Date.parse('2026-12-15T02:00:00Z');
        const esc = s => { const span = document.createElement('span'); span.textContent=s; return span.innerHTML; };
        window.MacroDeskFlows.mount(document.querySelector('main'), {active:()=>true,esc});
      }, fixture());
      assert.ok(await p.locator('.eqf-coverage').isVisible());
      assert.match(await p.locator('.eqf-coverage').innerText(),/5.00%/);
      await p.locator('[data-weeks="6M"]').tap();
      assert.equal(await p.locator('rect').count(),26);
      const plot = p.locator('[role=slider]');
      await plot.tap({position:{x:1,y:10}});
      assert.equal(await plot.getAttribute('aria-valuenow'),'0');
      await p.locator('summary').tap();
      assert.ok(await p.locator('details table').isVisible());
      assert.ok(await p.evaluate(() => document.documentElement.scrollWidth === 390));
      await p.close();
    }
  } finally { await browser.close(); }
});

test('A68 coverage is adjacent to unscaled flow, reconciles origin and hedge amounts, and dates the sample', async () => {
  const {el,mount} = page(fixture());
  await mount();
  const coverage = el.querySelector('.eqf-main + .eqf-coverage');
  assert.match(coverage.textContent,/Covers \$80\.0bn · 5\.00% of Nomura’s ~\$1\.6trn/);
  assert.match(coverage.textContent,/Japan \$15\.0bn · Europe \$65\.0bn · 5\.0% hedged/);
  assert.match(coverage.textContent,/14 Dec 2026 · \$76\.0bn unhedged · No rescaling/);
  assert.match(el.querySelector('.eqf-main').textContent,/USD 1\.00bn/);
  assert.match(el.textContent,/MUFG awaits its first runner check/);
  assert.match(el.textContent,/Prospective capture has not started/);
  assert.doesNotMatch(el.textContent,/prospective from/);
  const d = fixture();
  delete d.coverage;
  const legacy = page(d);
  await legacy.mount();
  assert.match(legacy.el.textContent,/Fund coverage unavailable/);
  assert.equal(legacy.el.querySelector('.eqf-coverage'),null);
});

test('A68 prospective dates refer to observed share classes and never double count a historical pilot', async () => {
  const d = fixture();
  const first = {start:'2026-12-11',last:'2026-12-11',active:false};
  const pair = {...first,last:'2026-12-14',active:true};
  Object.assign(d.coverage,{private_ready:true, mufg:{registered:9,failed:3,refused:true},
    prospective:{IE00B6YX5C33:first, IE000XZSV718:pair, IE00B5BMR087:first, IE00B4L5Y983:pair}});
  const {el,mount} = page(d);
  await mount();
  assert.match(el.textContent,/MUFG reported 6 of 9 histories/);
  assert.match(el.textContent,/Access was refused/);
  const list = [...el.querySelectorAll('.eqf-observations li')].map(li=>li.textContent);
  assert.equal(list.length,4);
  assert.match(list[0],/SPY5 · prospective from 11 Dec 2026 · latest 11 Dec 2026 · full issuer history retained, counted once/);
  assert.match(list[1],/SPYL · prospective from 11 Dec 2026 · latest 14 Dec 2026 · full issuer history retained, counted once/);
  assert.match(list[2],/CSPX · prospective from 11 Dec 2026 .*awaiting a second valuation/);
  assert.match(list[3],/SWDA · prospective from 11 Dec 2026 .*multiple observations/);
  assert.match(el.querySelector('.eqf-coverage').textContent,/Covers \$80\.0bn/);
});

test('A68 refuses malformed coverage, future or invented prospective dates and untrusted identifiers',async () => {
  const start = {start:'2026-12-14',last:'2026-12-14',active:false};
  for (const changes of [{Japan:100}, {hedged:0}, {pct:1}, {as_of:'2026-12-13'},
    {private_ready:true, prospective:{IE00B6YX5C33:{...start,active:true}}},
    {private_ready:true, prospective:{IE00B6YX5C33:{...start,last:'2026-12-15',active:true}}},
    {private_ready:true, prospective:{'<img>':start}}]) {
    const d = fixture();
    Object.assign(d.coverage,changes);
    const {el,mount} = page(d);
    await mount();
    assert.match(el.textContent,/Flow aggregates unavailable/);
    assert.equal(el.querySelector('img,.eqf-chart'),null);
  }
});
