// Run with node tests/analogs_worker.cjs. PYTHON selects the analogs environment.
const assert = require('node:assert/strict');
const {execFileSync} = require('node:child_process');
const path = require('node:path');
const {match} = require('../site/analogs-worker.js');

const root = path.join(__dirname, '..');
const pythonPath = [root, process.env.PYTHONPATH].filter(Boolean).join(path.delimiter);
const fixtures = JSON.parse(execFileSync(process.env.PYTHON || 'python',
  ['tests/analogs_joint_reference.py'], {
    cwd:root, env:{...process.env, PYTHONPATH:pythonPath}, maxBuffer:16*1024*1024
  }));

// Python and JS use different accumulation orders for sample moments.
const tolerance = 1e-9;
let comparisons = 0, distances = 0, maxError = 0;
function near(actual, expected, label) {
  const err = Math.abs(actual-expected);
  if (!Number.isFinite(actual) || !(err <= tolerance))
    assert.fail(`${label}: ${actual} vs ${expected}`);
  maxError = Math.max(maxError, err);
}

for (const {legs, common, jobs} of fixtures) {
  for (const leg of legs) {
    leg.dates = Float64Array.from(leg.dates);
    leg.values = Float64Array.from(leg.values);
  }
  const levels = legs.map(l=>new Map(Array.from(l.dates, (d,i)=>[d,l.values[i]])));
  for (const {win, width, kind, method, minimum, eligible, lines} of jobs) {
    const label = [legs.length, win, method, minimum].join('/');
    const scores = new Map(), progress = [];
    const result = match({legs, win, method, minimum}, p=>progress.push(p),
      (date,d)=>scores.set(date,d));
    assert.equal(progress[0], 0);
    assert.equal(progress.at(-1), 100);
    assert.ok(progress.every((p,i)=>Number.isInteger(p) && (!i || p>=progress[i-1])));
    assert.equal(result.first, common[0], label);
    assert.equal(result.width, width, label);
    assert.equal(result.kind, kind, label);
    assert.equal(result.n, eligible.length, label);
    assert.equal(scores.size, eligible.length, label);
    // Compare every eligible date, including the losers.
    for (const [date, score] of eligible) near(scores.get(date), score, label);
    if (method==='comove' && win===120 && minimum===60) {
      const base=new Map(jobs.find(j=>j.method==='vol' && j.win===win && j.minimum===minimum).eligible);
      const combined=new Map(eligible);
      for (const penalty of [.25,1,2]) {
        const weighted=match({legs,win,method,minimum,penalty},null,(d,value)=>{
          const gap=2*(combined.get(d)-base.get(d));
          near(value,base.get(d)+penalty*gap,label);
        });
        assert.equal(weighted.n,eligible.length);
      }
    }
    assert.equal(result.lines.length, lines.length, label);
    for (const [rank, {i, tail, sigma, correlations}] of lines.entries()) {
      const line = result.lines[rank];
      const dates = common.slice(i-width, i+tail+1);
      assert.deepEqual(Array.from(line.dates), dates, label);
      assert.equal(line.distance, rank ? scores.get(common[i]) : null, label);
      assert.equal(line.sigma.length, sigma.length);
      assert.equal(line.correlations.length, correlations.length);
      sigma.forEach((v,k)=>near(line.sigma[k],v,label));
      correlations.forEach((v,k)=>near(line.correlations[k],v,label));
      assert.equal(line.moves.length, legs.length);
      for (const [k, leg] of legs.entries()) {
        const base = levels[k].get(common[i]);
        assert.equal(line.moves[k].length, dates.length);
        for (const [j,date] of dates.entries()) {
          const delta = levels[k].get(date)-base;
          near(line.moves[k][j], leg.unit==='bp' ? delta : 100*delta/Math.abs(base), label);
        }
      }
    }
    comparisons++;
    distances += scores.size;
    // Alter the first subsequent quote for a candidate. Its score, including
    // the correlation penalty, must be unchanged even if its rank moves.
    if (win===120 && minimum===60) {
      const i = lines[1].i, changed = structuredClone(legs);
      const leg = changed.find(l=>l.unit==='bp');
      leg.values[leg.dates.indexOf(common[i+1])] += 100;
      const after = new Map();
      match({legs:changed, win, method, minimum}, null, (d,v)=>after.set(d,v));
      assert.equal(after.get(common[i]), scores.get(common[i]), label);
    }
  }
}

// Every even close ties exactly. The first wins, then every 60th common
// session, with the last tail clipped just before the volatility sample.
const legs = ['A','B'].map((symbol,k)=>({
  symbol, unit:k?'bp':'%',
  dates:Float64Array.from({length:423}, (_,i)=>i*86400000),
  values:Float64Array.from({length:423}, (_,i)=>1+(i+k)%2)
}));
const query = {legs, win:20, method:'vol'};
assert.throws(()=>match({...query,method:'comove',penalty:-1}),/settings/i);
const picks = match(query).lines.slice(1);
assert.deepEqual(picks.map(l=>l.dates[20]/86400000), [60,120,180,240,300]);
assert.equal(picks.at(-1).dates.at(-1), legs[0].dates.at(-62));
assert.throws(()=>match({...query, win:'turn'}), /turn/i);
assert.throws(()=>match({...query, win:250}), /common/i);
assert.throws(()=>match({...query, legs:[legs[0], legs[0]]}), /different/i);
const flat = structuredClone(legs);
flat[0].values.fill(1, -61);
assert.throws(()=>match({...query, legs:flat}), /volatility/i);

// At the minimum history length the only eligible close is session 60.
// A negative futures price uses the absolute denominator on the rebound.
const tight = legs.map(l=>({...l, dates:l.dates.slice(0,182), values:l.values.slice(0,182)}));
tight[0].values[60] = -1;
const one = match({...query, legs:tight});
assert.equal(one.n, 1);
assert.equal(one.lines[1].moves[0][21], 300);
tight[0].values[60] = 0;
assert.throws(()=>match({...query, legs:tight}), /eligible/i);
console.log(`PASS · ${comparisons} joint searches, ${distances} distances, max absolute error ${maxError}`);
