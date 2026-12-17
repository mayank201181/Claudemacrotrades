// Singapore midnight, 30-hour release expiry and duplicate-safe tab resume.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const {JSDOM} = require('jsdom');
const dom = new JSDOM('<main></main>', {runScripts:'outside-only', pretendToBeVisual:true});
const w = dom.window, root = w.document.querySelector('main');
const seed = String(20261217);
const day = [seed.slice(0,4),seed.slice(4,6),seed.slice(6)].join('-');
const start = Date.parse(day+'T23:59:00+08:00');
let now = start, timer;
const sample = {as_of:day, max_lag:0, id:'tsa', name:'Trial', country:'US', kind:'daily', latest:{}};
const checked_at = new Date(start-29*3600000).toISOString();
const doc = {built_at:checked_at,series:[sample],alerts:['! tsa | Trial | as of '+day+' | clock alert'],
  comparisons:{checked_at,releases:{rows:[],archive:{}}}};
const Real = w.Date;
w.Date = class extends Real {
  constructor(...args) { super(...(args.length ? args : [now])); }
  static now() { return now; }
};
w.setTimeout = (fn,delay)=>{timer={fn,delay};};
w.fetch = async()=>({ok:true,json:async()=>doc});
w.eval(fs.readFileSync('site/altdata.js','utf8'));
(async()=>{
  w.MacroDeskAlt.render(root,{esc:String,active:()=>true});
  await new Promise(resolve=>setImmediate(resolve));
  const card = () => [...root.querySelectorAll('details')].find(d=>d.textContent.includes('US release order'));
  card().open = true;
  assert.ok(root.textContent.includes('clock alert'));
  assert.equal(timer.delay,60000);
  now += 60000;
  timer.fn();
  assert.ok(!root.textContent.includes('clock alert') && root.textContent.includes('STALE by 1 days'));
  assert.ok(card().open && !card().querySelector('summary').textContent.includes('STALE'));
  now += 3600000;
  w.document.dispatchEvent(new w.Event('visibilitychange'));
  assert.ok(card().open && card().querySelector('summary').textContent.includes('STALE'));
  console.log('Alt Singapore midnight and release expiry PASS');
})().catch(e=>{console.error(e);process.exitCode=1;}).finally(()=>w.close());
