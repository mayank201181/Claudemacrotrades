const {test} = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const {JSDOM} = require('../../../tests/node_modules/jsdom');

const seed = String(20261217);
const stamp = mins => new Date(Date.UTC(+seed.slice(0,4),+seed.slice(4,6)-1,+seed.slice(6),0,mins))
  .toISOString().replace('.000Z','Z');
const asof = stamp(-1).slice(0,10);
const coverage = {asof,at:stamp(20),n:6,affected:3,state:'matched',prior:stamp(0),before:3,
  sources:{treasury:[2,2,1],boe:[1,0,0],rba:[0,1,null]}};
const row = {tab:'History',status:'warn',as_of:asof,accepted_utc:stamp(28),rows:6,stale:2,failed:2,
  affected:3,top_sources:{treasury:2,rba:1},coverage};

async function fixture(t) {
  const {window:w} = new JSDOM('<nav id="mainTabs"><button data-tab="history">History</button></nav>',
    {runScripts:'outside-only'});
  t.after(()=>w.close());
  w.fetch=async()=>({ok:false});
  w.Date.now=()=>Date.parse(stamp(31));
  w.eval(fs.readFileSync('site/health.js','utf8'));
  await new Promise(setImmediate);
  const b=w.document.querySelector('button');
  const show=(patch={},checked_utc=stamp(30))=>{
    w.MacroDeskHealth.mark({checked_utc,tabs:[{...row,...patch}]});
    assert.doesNotMatch(b.textContent,/\d/);
    return b.title;
  };
  return {show,b,w};
}

test('per-publisher churn is dated and confined to the History tooltip',async t=>{
  const {show,b,w}=await fixture(t);
  const title=show();
  assert.match(title,/Newly late \/ recovered \/ still missing/);
  assert.match(title,/US Treasury · 1 \/ 1 \/ 1/);
  assert.match(title,/Bank of England · 0 \/ 1 \/ 0/);
  assert.match(title,/RBA · unknown \(window changed\)/);
  assert.ok(title.includes('Last accepted edition · '+asof) && title.includes('00:28 UTC'));
  b.focus();
  assert.equal(w.document.querySelector('[role=tooltip]')?.textContent,title);
  w.document.dispatchEvent(new w.KeyboardEvent('keydown',{key:'Escape'}));
  assert.equal(w.document.querySelector('[role=tooltip]'),null);
  assert.equal(b.textContent,'History');
});

test('changed universes, invalid stamps, expired watchdogs and forged counts show unknown',async t=>{
  const {show}=await fixture(t);
  assert.match(show({coverage:{...coverage,state:'universe'}}),/universe changed/);
  assert.match(show({coverage:{...coverage,state:'window'}}),/window changed/);
  const outage=show({status:'fail',as_of:null,accepted_utc:null,last_accepted:{as_of:asof,accepted_utc:stamp(28)}});
  assert.match(outage,/received .*00:28 UTC/);
  assert.doesNotMatch(outage,/Newly late/);
  assert.doesNotMatch(show({},stamp(-150)),/Newly late/);
  for (const patch of [{status:'fail'},{coverage:null},{expected:stamp(1440).slice(0,10)},
      {accepted_utc:stamp(32)},{rows:5},{top_sources:{treasury:3}},
      ...[{prior:stamp(29)},{at:stamp(33)},{before:2},{sources:{secret:[3,3,2]}},
        {sources:{treasury:[3,3,4]}}].map(extra=>({coverage:{...coverage,...extra}}))]) {
    const title=show(patch);
    assert.match(title,/change unknown/);
    assert.doesNotMatch(title,/Newly late|secret/);
  }
});

test('both scans must follow the 17:00 NY close, including DST',async t=>{
  const {show,w}=await fixture(t);
  for (const [offset,hour] of [[0,22],[-26*7*1440,21]]) {
    const at=m=>stamp(offset-(24-hour)*60+m), day=at(0).slice(0,10);
    w.Date.now=()=>Date.parse(at(30));
    const replay=(a,b)=>show({as_of:day,accepted_utc:at(28),
      coverage:{...coverage,asof:day,prior:at(a),at:at(b)}},at(30));
    assert.match(replay(0,1),/Newly late/);
    assert.match(replay(-1,1),/change unknown/);
    assert.match(replay(-2,-1),/change unknown/);
  }
});
