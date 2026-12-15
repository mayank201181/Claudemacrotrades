// Exercise the two display clocks across the Singapore date change.
const {test} = require('node:test'), assert = require('node:assert/strict');
const {readFileSync} = require('node:fs'), vm = require('node:vm');
const seed = String(20261215), iso = t => new Date(t).toISOString().slice(0,10);
const anchor = Date.UTC(+seed.slice(0,4),+seed.slice(4,6)-1,+seed.slice(6));
const ny = new Intl.DateTimeFormat('en-CA',{hourCycle:'h23',hour:'numeric',timeZone:'America/New_York'});
for (const weeks of [0,26]) test('US session clocks at seed minus '+weeks+' weeks',()=>{
  const day = anchor-weeks*7*86400000, last = iso(day-86400000);
  let now = day;
  const ctx = vm.createContext({window:{},Date:class extends Date {static now(){return now;}}});
  const code = name=>readFileSync('site/'+name+'.js','utf8');
  vm.runInContext(code('lag'),ctx);
  for (const [file,fn] of [['trend','liveLag'],['technicals','sessionLag']])
    vm.runInContext(code(file).replace(/\}\)\(\);\s*$/,`window.${fn}=${fn};})();`),ctx);
  const problems = [];
  for (const [id,cls,bell] of [['EURUSD','fx',17],['DXY','fx',17],['WTI','commodities',17],
      ['GOLD_FUT','commodities',17],['VIX','ratio',17],['US2Y10Y','ratio',17],['US10Y','rates',17],
      ['SPX','equities',16],['MOVE','volatility',18]]) {
    const close = Array.from({length:24},(_,i)=>day+i*3600000).find(t=>Number(ny.format(t))===bell);
    assert.ok(close);
    const r = {id,technical_id:id,asset:id,cls,group:cls==='fx'?'FX G10':'',last_bar_date:last,
      daily:last,status:'fresh',sessions_behind:0};
    for (const expected of [0,1]) {
      now = close - (1-expected)*1000;
      for (const fn of ['sessionLag','liveLag']) {
        const lag = ctx.window[fn](r,'D');
        if (lag!==expected) problems.push({id,fn,lag,expected});
        assert.ok(ctx.window[fn]({...r,sessions_behind:2},'D')>=2);
      }
    }
  }
  assert.deepEqual(problems,[]);
});
