const test = require('node:test');
const assert = require('node:assert/strict');
const {readFileSync} = require('node:fs');
const {JSDOM} = require('jsdom');

const seed = '20261219';
const start = Date.UTC(+seed.slice(0,4), +seed.slice(4,6)-1, +seed.slice(6));
const cut = new Date(start - 86400000).toISOString().slice(0,10);
const tabs = ['technicals','hybrid','vol','history','drivers'];
const members = Object.fromEntries(tabs.map(name => [name, {state:'ok', d:cut, group:'A'}]));
function board() {
  return {checked_utc:new Date(start).toISOString(), tabs:[], ny17:{session:cut, status:'warn', change_1w:-1,
    verified:tabs, pairs:[
      {id:'EURUSD', status:'match', members, prices:'match', wide:[]},
      {id:'USDJPY', status:'wide', members:{...members, drivers:{d:cut, state:'ok', group:'B'}},
        prices:'wide', wide:[['vol','drivers']]},
    ]}};
}
async function run(callback) {
  const {window:w} = new JSDOM('<nav class=subtabs id=sourceTabs><button data-tab="health">Health</button></nav><main></main>',
                              {runScripts:'outside-only'});
  try {
    let now = start;
    const d = board();
    w.Date.now = () => now;
    w.fetch = async () => ({ok:true, json:async () => d});
    for (const name of ['close-health','health']) w.eval(readFileSync('site/'+name+'.js','utf8'));
    const el = w.document.querySelector('main');
    let active = true;
    w.MacroDeskCloseHealth.render(el, {active:() => active});
    await w.MacroDeskHealth.load();
    await callback({w, el, d, setNow:t=>{now=t;}, leave:()=>{active=false;}});
  } finally { w.close(); }
}

test('C10 disagreement, side-by-side dates, filter, search, and passive unmount', async () => run(({w,el,leave,d}) => {
  assert.match(w.document.querySelector('nav').textContent, /Health ⚠/);
  assert.match(el.textContent, /-1 flags vs 1w/);
  assert.equal(el.querySelectorAll('.ch-pair')[0].textContent, 'USD/JPY');
  assert.equal(el.querySelectorAll('time[datetime="'+cut+'"]').length,10);
  [...el.querySelectorAll('button')].find(b => b.textContent === 'Flags 1').click();
  assert.equal(el.querySelectorAll('.ch-pair').length,1);
  const search = el.querySelector('input');
  search.value = 'EUR/USD'; search.dispatchEvent(new w.Event('input'));
  assert.match(el.textContent, /No pairs/);
  leave(); el.textContent = 'Different tab';
  w.MacroDeskHealth.mark(d);
  assert.equal(el.textContent, 'Different tab');
}));

test('C10 aging, rollover and malformed public editions fail closed', async () => run(({w,el,d,setNow}) => {
  const show = x => w.MacroDeskHealth.mark(x);
  setNow(start+7200001); show(d);
  assert.match(el.textContent, /Stale watchdog/);
  assert.equal(el.querySelectorAll('.ch-pair').length,0);
  setNow(start); show({...d,ny17:{...d.ny17,session:new Date(start-2*86400000).toISOString().slice(0,10)}});
  assert.match(el.textContent, /Awaiting a check/);
  d.ny17.pairs[0].id = '<img onerror=1>'; show(d);
  assert.match(el.textContent, /unavailable/);
  assert.equal(el.querySelectorAll('img').length,0);
  show(null);
  assert.match(el.textContent, /unavailable/);
}));

test('C10 mixed key versions display no green badge', async () => run(({w,el,d}) => {
  d.ny17.status = 'partial';
  d.ny17.key_change = true; d.ny17.verified = [];
  for (const r of d.ny17.pairs) {
    r.status = 'partial'; r.prices = 'unverified'; r.wide = [];
    r.members = {history:{state:'missing', d:null}};
  }
  w.MacroDeskHealth.mark(d);
  assert.match(el.textContent, /different key versions/);
  assert.doesNotMatch(el.textContent, /Match\b/);
  assert.match(w.document.querySelector('nav').textContent, /⚠/);
}));
