// Run from repo root. No connections to the desk or external sources.
const {test, afterEach} = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const {JSDOM} = require('../../tests/node_modules/jsdom');
const seed = 20261216;
const hour = 3600000;
const now = Date.UTC(Math.floor(seed / 10000), Math.floor(seed / 100) % 100 - 1, seed % 100, 10);
const iso = ms => new Date(ms).toISOString();
const date = days => iso(now - days*24*hour).slice(0,10);
const windows = new Set();
afterEach(() => {
  for (const w of windows) w.close();
  windows.clear();
});

async function render(laggards, drivers = {targets: []}, flows, clock) {
  const {window:w} = new JSDOM('<main></main>', {runScripts:'outside-only'});
  windows.add(w);
  w.Date.now = () => clock?.at ?? now;
  if (clock) {
    w.setTimeout = (fn, ms) => (clock.timer = {fn, ms});
    w.clearTimeout = id => { if (clock.timer === id) clock.timer = null; };
  }
  w.AbortSignal.timeout = () => new w.AbortController().signal;
  w.fetch = async url => ({ok:true, json:async()=>url.includes('laggards') ? laggards :
    url.includes('flows-data') ? flows : drivers});
  for (const name of ['lag','cftc','drivers',...(flows ? ['flows'] : [])])
    w.eval(fs.readFileSync('site/'+name+'.js','utf8'));
  const el = w.document.querySelector('main');
  w.MacroDeskDrivers.render(el, {esc:String, active:()=>true, store:()=>null});
  await new Promise(resolve => setImmediate(resolve));
  return el;
}

test('COT expiry removes the stale headline bit on the minute and after resume', async () => {
  const release = now + 10.5 * hour;
  for (const resumed of [false,true]) {
    const clock = {at:release-1};
    const tag='test A; CFTC USD test; test B';
    const dollar = {regime:{tag}, cftc:{lev:{as_of:date(8)},am:{as_of:date(8)}}};
    const el = await render(null, {targets:[],dollar}, undefined,clock);
    const w = el.ownerDocument.defaultView, title = el.querySelector('.dv-tag');
    const flows = el.querySelector('#dvFlows');
    assert.equal(title.textContent,tag);
    assert.equal(clock.timer.ms,1);
    clock.at = release;
    if (resumed) w.document.dispatchEvent(new w.Event('visibilitychange'));
    else clock.timer.fn();
    assert.equal(title.textContent,'test A; CFTC signal withheld · late · expected '+date(2)+'; test B');
    assert.equal(el.querySelectorAll('[data-dv-cot]').length,2);
    for(const b of el.querySelectorAll('[data-dv-cot]')) assert.ok(b.textContent.includes(date(2)));
    assert.equal(flows,el.querySelector('#dvFlows'));
    assert.equal(dollar.regime.tag,tag);
  }
});

test('a delayed manager row never invalidates a current leveraged reading', async () => {
  const tag='CFTC USD test';
  const dollar={regime:{tag}, cftc:{lev:{as_of:date(8)},am:{as_of:date(15)}}};
  const el=await render(null,{targets:[],dollar});
  assert.equal(el.querySelector('.dv-tag').textContent,tag);
  assert.equal(el.querySelector('[data-dv-cot="lev"]').textContent,'');
  assert.ok(el.querySelector('[data-dv-cot="am"]').textContent.includes(date(8)));
  const unverified=await render(null,{targets:[],dollar:{regime:{tag}}});
  assert.match(unverified.querySelector('.dv-tag').textContent,/signal withheld.*unverified/);
});

test('expired builds never leave the old trigger visible', async () => {
  const observation = date(1);
  const row = {
    key:'USDSGD', obs_date:observation, flag:'laggard', horizon:'1w', h:{'1w':{date:observation}},
    trigger:{status:'TRIGGERED',date:observation}
  };
  const scan = {fx:[row], built_at:iso(now-30*hour)};
  assert.match((await render(scan)).textContent, /TRIGGERED/);
  scan.built_at = iso(now-30*hour-1);
  const el = await render(scan);
  assert.match(el.textContent, /Stale scan/);
  assert.doesNotMatch(el.textContent,/TRIGGERED|ARMED/);
  assert.match((await render(null)).textContent, /scan unavailable/);
});

test('idle and suspended scans expire without remounting flows or the market table', async () => {
  const row = {key:'EURUSD', flag:'laggard', obs_date:date(1), horizon:'1w',
    h:{'1w':{date:date(1)}}, trigger:{status:'ARMED',date:date(1)}};
  for (const resume of [false, true]) {
    const clock = {at:now};
    const el = await render({fx:[row],built_at:iso(now-30*hour)}, undefined, undefined, clock);
    const w = el.ownerDocument.defaultView;
    const box = el.querySelector('#dvLaggards'), table = box.querySelector('table');
    const flows = el.querySelector('#dvFlows'), market = el.querySelector('.dv-chips');
    const visible = () => w.document.dispatchEvent(new w.Event('visibilitychange'));
    assert.match(table.textContent,/ARMED/);
    visible();
    assert.equal(box.querySelector('table'),table);
    assert.equal(clock.timer.ms,1);
    clock.at += resume ? hour : 1;
    if (resume) visible();
    else clock.timer.fn();
    assert.match(box.textContent,/Stale scan/);
    assert.doesNotMatch(box.textContent,/ARMED/);
    assert.equal(el.querySelector('#dvFlows'),flows);
    assert.equal(el.querySelector('.dv-chips'),market);
    assert.equal(clock.timer,null);
  }
});

test('UTC midnight expires only overdue rows, then schedules the file deadline', async () => {
  const row = (key, days) => ({key, flag:'laggard', obs_date:date(days), horizon:'1w',
    h:{'1w':{date:date(days)}}, trigger:{status:'ARMED',date:date(days)}});
  const clock = {at:now};
  const scan = {fx:[row('USDJPY',2),row('EURUSD',1)],built_at:iso(now)};
  const el = await render(scan, undefined, undefined, clock);
  const table = () => el.querySelector('#dvLaggards table').textContent;
  assert.match(table(),/USDJPY/);
  assert.equal(clock.timer.ms,14*hour);
  clock.at += clock.timer.ms;
  clock.timer.fn();
  assert.doesNotMatch(table(),/USDJPY/);
  assert.match(table(),/EURUSD/);
  assert.equal(clock.timer.ms,16*hour+1);
  el.replaceChildren();
  clock.timer.fn();
  assert.equal(clock.timer,null);
});

test('UTC session expiry rechecked independently for each row', async () => {
  const row = (k,d,flag='laggard') => ({
    key:k, flag, obs_date:date(d), horizon:'1w', h:{'1w':{date:date(d)}},
    trigger:{status:'ARMED',date:date(d)}
  });
  const scan = {built_at:iso(now-hour), fx:[
    row('EURUSD',5), row('USDJPY',2), row('USDCAD',1,'near'), row('USDMXN',1,'leader')
  ]};
  const el = await render(scan);
  assert.match(el.querySelector('.ti-lag:last-of-type')?.textContent || el.textContent, /stale/i);
  assert.ok(el.textContent.includes('EURUSD ('+date(5)+')'));
  assert.ok(el.textContent.includes('USDCAD ('+date(1)+')'));
  assert.ok(el.textContent.includes('USDMXN ('+date(1)+')'));
  assert.match(el.querySelector('table').textContent, /USDJPY.*ARMED/s);
  assert.doesNotMatch(el.querySelector('table').textContent, /EURUSD/);
});

test('dollar headline, pair correlation, driver move and position each carry their own cut', async () => {
  const driver = {key:'SPX', name:'SPX', unit:'%', last_common:date(2), driver_1m:1};
  const dxy = {key:'DXY', name:'DXY', last_date:date(1), moves:{}, drivers:[driver]};
  const el = await render(null, {
    as_of:date(0), input_dates:{SPX:date(1)}, targets:[dxy],
    dollar:{cftc:{lev:{as_of:date(30)}}}
  });
  assert.ok(el.querySelector('.dv-box .row').textContent.includes('DXY to '+date(1)));
  assert.match(el.querySelector('.dv-box').textContent, /expected/);
  el.querySelector('[data-k="DXY"]').click();
  const cells = el.querySelector('.dv-detail tbody tr').cells;
  assert.ok(cells[0].textContent.includes(date(2)));
  assert.ok(cells[7].textContent.includes(date(1)));
});

test('a superseded render cannot replace the Drivers cache when its scan arrives last', async () => {
  const {window:w} = new JSDOM('<main></main>', {runScripts:'outside-only'});
  w.eval(fs.readFileSync('site/drivers.js','utf8'));
  const el = w.document.querySelector('main');
  const render = () => w.MacroDeskDrivers.render(el,{esc:String,active:()=>true,store:()=>null});
  let resolve, label = 'old release';
  w.fetch = async url => {
    if (url.includes('laggards')) return label === 'old release'
      ? new Promise(done => {resolve = done;}) : {ok:false};
    const d = {targets:[], dollar:{regime:{tag:label}}};
    return {ok:true,json:async()=>d};
  };
  render();
  label = 'new release';
  render();
  await new Promise(done => setImmediate(done));
  resolve({ok:false});
  await new Promise(done => setImmediate(done));
  render();
  assert.equal(el.querySelector('.dv-tag').textContent,label);
});

// Optional real check using public C06 receipts downloaded by snapshot.py.
if (process.env.C06_CACHE) test('pinned public Drivers and Flows sections render together',async () => {
  const get = key => JSON.parse(fs.readFileSync(process.env.C06_CACHE+'/'+key+'.json','utf8'));
  const doc = get('drivers/drivers');
  const el = await render(get('drivers/laggards'),doc,get('flows/flows'));
  assert.equal(el.querySelectorAll('[data-k]').length, doc.targets.length);
  const dxy = doc.targets.find(r => r.key === 'DXY');
  assert.ok(el.querySelector('.dv-box .row').textContent.includes(dxy.last_date));
  assert.ok(el.querySelector('.eqf caption').textContent.includes('Week ended'));
  assert.ok(el.querySelector('.eqf table').textContent.includes('Latest report'));
  assert.doesNotMatch(el.textContent,/NaN|undefined|Infinity/);
  const clock = {at:now+10.5*hour};
  const later=await render(null,doc,undefined,clock);
  assert.ok(doc.dollar.regime.bits.some(bit=>bit.startsWith('CFTC ')));
  assert.ok(later.querySelector('.dv-tag').textContent.includes('CFTC signal withheld'));
  for (const bit of doc.dollar.regime.bits.filter(bit=>!bit.startsWith('CFTC '))) {
    assert.ok(later.querySelector('.dv-tag').textContent.includes(bit));
  }
});
