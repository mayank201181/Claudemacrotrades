// Run from repo root. No connections to the desk or external sources.
const {test} = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const {JSDOM} = require('../../tests/node_modules/jsdom');
const seed = 20261216;
const hour = 3600000;
const now = Date.UTC(Math.floor(seed / 10000), Math.floor(seed / 100) % 100 - 1, seed % 100, 10);
const iso = ms => new Date(ms).toISOString();
const date = days => iso(now - days*24*hour).slice(0,10);

async function render(laggards, drivers = {targets: []}, flows) {
  const {window:w} = new JSDOM('<main></main>', {runScripts:'outside-only'});
  w.Date.now = () => now;
  w.fetch = async url => ({ok:true, json:async()=>url.includes('laggards') ? laggards :
    url.includes('flows-data') ? flows : drivers});
  for (const name of ['lag','cftc','drivers',...(flows ? ['flows'] : [])])
    w.eval(fs.readFileSync('site/'+name+'.js','utf8'));
  const el = w.document.querySelector('main');
  w.MacroDeskDrivers.render(el, {esc:String, active:()=>true, store:()=>null});
  await new Promise(resolve => setImmediate(resolve));
  return el;
}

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
