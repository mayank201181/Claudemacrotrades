// Compare the same local Tuesday morning and afternoon against each version of Technicals.
// Usage: node ny_release_check.cjs ORIGINAL_ROOT ASSEMBLED_ROOT
const {readFileSync} = require('node:fs'), vm = require('node:vm'), path = require('node:path');
const assert = require('node:assert/strict');
const seed = String(20261215), iso = t => new Date(t).toISOString().slice(0,10);
const anchor = Date.UTC(+seed.slice(0,4),+seed.slice(4,6)-1,+seed.slice(6));
const ny = new Intl.DateTimeFormat('en-CA',{hourCycle:'h23',hour:'numeric',timeZone:'America/New_York'});
const results = [];
for (const [version,root] of [['original',process.argv[2]],['candidate',process.argv[3]]]) {
  let now = anchor;
  const ctx = vm.createContext({window:{},Date:class extends Date {static now(){return now;}}});
  const src = name => readFileSync(path.join(root,'site',name+'.js'),'utf8');
  vm.runInContext(src('lag'),ctx);
  vm.runInContext(src('technicals').replace(/\}\)\(\);\s*$/,'window.fn=sessionLag;})();'),ctx);
  for (const weeks of [0,26]) {
    const day = anchor - weeks*7*86400000, last = iso(day-86400000);
    const early = [], late = [];
    for (const [id,bell] of [['EURUSD',17],['DXY',17],['WTI',17],['GOLD_FUT',17],['VIX',17],
                             ['US2Y10Y',17],['US10Y',17],['SPX',16],['MOVE',18]]) {
      const close = Array.from({length:24},(_,i)=>day+i*3600000).find(t=>Number(ny.format(t))===bell);
      const row = {id,group:'EURUSD'===id?'FX G10':'',daily:last,status:'fresh',sessions_behind:0};
      now=close-1000;
      if (ctx.window.fn(row,'D')!==0) early.push(id);
      now=close;
      if (ctx.window.fn(row,'D')!==1) late.push(id);
    }
    if(version==='candidate') assert.deepEqual([early,late],[[],[]]);
    results.push({version,ny_date:iso(day),premature:early,missed:late});
  }
}
console.log(JSON.stringify(results,null,2));
