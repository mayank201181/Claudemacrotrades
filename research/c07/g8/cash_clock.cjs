// Offline expiry on an open tab, a mobile resume and a manual refresh.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const {JSDOM} = require('jsdom');
const dom = new JSDOM('<main></main>', {runScripts:'outside-only', pretendToBeVisual:true});
const w = dom.window, root = w.document.querySelector('main');
const seed = String(20261217);
const day = [seed.slice(0,4), seed.slice(4,6), seed.slice(6)].join('-');
const cutoff = Date.parse(day+'T19:30:00+08:00');
let now = cutoff-60000, timer;
const asof = new Date(cutoff-86400000).toISOString().slice(0,10);
const p = {id:'kr_foreign_kospi', name:'Example', ccy:'KRW', freq:'daily', as_of:asof, overdue:0,
  cash_expires_at:new Date(cutoff).toISOString(), cash_share:[{venue:'KRX + NXT', first:asof, end:asof,
    windows:[{days:5, share:-.015, pct:33, valid:2, possible:2}]}]};
const doc = {built_at:new Date(now).toISOString(),series:[p]};
w.Date.now = () => now;
w.setTimeout = (fn, delay) => { timer = {fn, delay}; };
w.fetch = async () => ({ok:true,json:async()=>doc});
w.eval(fs.readFileSync('site/asiaflows.js','utf8'));
async function refresh() {
  w.MacroDeskAsiaFlows.render(root,{esc:String,active:()=>true});
  await new Promise(resolve=>setImmediate(resolve));
}
(async()=>{
  for (const trigger of ['timer','visibilitychange','pageshow']) {
    now = cutoff-60000;
    await refresh();
    assert.ok(root.textContent.includes('-1.500%'));
    assert.equal(timer.delay,60000);
    now = cutoff;
    if (trigger === 'timer') timer.fn();
    else (trigger === 'pageshow' ? w : w.document).dispatchEvent(new w.Event(trigger));
    // The dated ratio stays, marked as waiting for the newer print (owner, 22 Dec 2026: it had read "unavailable").
    assert.ok(root.textContent.includes(asof+' (new print due)') && root.textContent.includes('-1.500%'));
    assert.ok(!root.textContent.includes('unavailable ·'));
  }
  console.log('Asia cash expiry and tab resume PASS');
})().catch(e=>{console.error(e);process.exitCode=1;}).finally(()=>w.close());
