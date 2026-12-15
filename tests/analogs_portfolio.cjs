// Run with node tests/analogs_portfolio.cjs. Generated paths only.
'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const {calculate, correlations} = require('../site/analogs-portfolio.js');

const annual = Math.sqrt(252);
const price = {symbol:'EQ', type:'price', unit:'%', direction:1, weight:60};
const bond = {symbol:'US10Y', type:'bond', unit:'bp', direction:1, duration:8.5, weight:40};
const fx = {symbol:'FX', type:'price', unit:'%', direction:-1, weight:-25};
const level = {symbol:'VIX', type:'level', unit:'%', direction:1};
const legs = [price,bond];
const width = 2;
function line(sigma, corr, tail=0) {
  const dates = Float64Array.from({length:width+1+tail}, (_,i) => (i-tail*5)*86400000);
  return {sigma, correlations:corr, dates, moves:sigma.map(() => new Float64Array(dates.length))};
}
function sample() {
  const ref = line([2,5],[.5]), past = line([1,10],[-.2],250);
  ref.moves[0][0] = -10;
  ref.moves[1][0] = 50;
  const [equity, yieldBp] = past.moves;
  equity[0] = 25;
  yieldBp[0] = 40;
  equity[width+1] = 10;
  yieldBp[width+1] = 25;
  equity.fill(-5,width+2);
  yieldBp.fill(-100,width+2);
  equity.fill(4,width+20);
  yieldBp.fill(-30,width+20);
  equity.fill(8,width+60);
  yieldBp.fill(10,width+60);
  equity.fill(-12,width+120);
  yieldBp.fill(80,width+120);
  return {width, lines:[ref,past]};
}

function near(actual, expected) {
  if (Array.isArray(expected)) {
    assert.equal(actual.length, expected.length);
    expected.forEach((v,i) => near(actual[i],v));
  } else {
    assert.ok(Number.isFinite(actual) && Math.abs(actual-expected)<1e-10, actual+' ≠ '+expected);
  }
}

test('equal volatility uses 60-day leg risk, bond correlation and the selected annual target', () => {
  const s = sample(), result = calculate(s,legs);
  // +0.5 with yields gives -0.5 with the bond. Two unit risks have variance 2-1.
  near(correlations(s.lines[0],legs),[-.5]);
  near(result.vols,[2*annual,.425*annual]);
  near(result.weights,[500/annual,1000/(.425*annual)]);
  near(result.vol,10);
  near(result.shares,[50,50]);
  const short = calculate(s,[price,{...bond,direction:-1}],{target:15});
  near(short.vol,15);
  near(short.weights,[750/Math.sqrt(3*252), -1500/(.425*Math.sqrt(3*252))]);
  near(short.shares,[50,50]);
  // A duration edit changes risk per dollar, with no gross leverage clamp.
  const shorter = calculate(s,[price,{...bond,duration:4.25}]);
  near(shorter.weights[1],2*result.weights[1]);
  near(shorter.paths[1].y[width+20],result.paths[1].y[width+20]);
});

test('custom 60/40 uses a static NAV base, signed Euler shares, and peak-to-trough NAV drawdown', () => {
  const b = calculate(sample(), legs, {mode:'custom', horizon:20});
  near(b.weights,[60,40]);
  // Daily risks 1.2% and 0.17%. Variance 1.44 + 0.0289 - 0.204.
  near(b.vol,Math.sqrt(1.2649*252));
  near(b.shares,[100*1.338/1.2649,-100*.0731/1.2649]);
  const [ref,past] = b.paths;
  near(ref.y,[-7.7,0,0]);
  assert.equal(ref.drawdown,null);
  assert.deepEqual(ref.contributions,{});
  assert.equal(past.y.length,width+21);
  near(past.y[0],13.64);
  near(past.y[width+1],5.15);
  near(past.y[width+2],.4);
  near(past.y.at(-1),3.42);
  near(past.drawdown,100*(100.4/105.15-1));
  near(past.contributions[20],[2.4,1.02]);
  near(past.contributions[60],[4.8,-.34]);
  near(past.contributions[120],[-7.2,-2.72]);
  near(past.contributions[250],[-7.2,-2.72]);
  const full = calculate(sample(), legs, {mode:'custom', horizon:250});
  near(full.paths[1].drawdown,100*(90.08/105.15-1));
});

test('rescaling uses the reference to match volatility ratio for every leg on both sides of zero', () => {
  const s = sample(), before = structuredClone(s);
  const b = calculate(s, legs, {mode:'custom', horizon:20, rescale:true});
  const [ref,past] = b.paths;
  near(ref.y,[-7.7,0,0]);
  near(past.y[0],29.32);
  near(past.y[width+1],11.575);
  near(past.y[width+2],-4.3);
  near(past.y.at(-1),5.31);
  near(past.drawdown,100*(95.7/111.575-1));
  near(past.contributions[20],[4.8,.51]);
  near(past.contributions[60],[9.6,-.17]);
  assert.deepEqual(s,before);
});

test('three-leg pair order, signed directions and custom short weights applied once', () => {
  const group = [...legs,fx];
  const make = tail => line([2,5,1],[.5,-.25,.25],tail);
  const s = {width, lines:[make(0),make(60)]};
  s.lines[1].moves[2][width+20] = 8;
  s.lines[1].moves[1][width+20] = -100;
  near(correlations(s.lines[0],group),[-.5,-.25,-.25]);
  near(correlations(s.lines[0],group,true),[-.5,.25,.25]);
  near(correlations(s.lines[0],[price,bond,level]),[-.5,-.25,-.25]);
  const eq = calculate(s, group);
  near(eq.shares,[25,25,50]);
  near(eq.weights,[500,1000/.425,-1000].map(x => x/Math.sqrt(3*252)));
  const custom = calculate(s,[price,{...bond,weight:-40},fx],{mode:'custom'});
  near(custom.paths[1].contributions[20],[0,-3.4,-2]);
  near(custom.paths[1].y[width+20],-5.4);
  near(custom.shares.reduce((a,b) => a+b),100);
});

test('pointwise median and bounds include only available analogs without filling missing tails', () => {
  const analogs = [60,61,119,120,121].map((len,i) => {
    const past = line([1,1],[0],len);
    past.moves[0].fill([-4,-2,2,8,10][i],width+1);
    return past;
  });
  const s = {width, lines:[line([1,1],[0]), ...analogs]};
  const b = calculate(s,[{...price,weight:100},{...bond,weight:0}],{mode:'custom',horizon:250});
  const at = h => ['low','mid','high','count'].map(k => b.band[k][h]);
  assert.deepEqual(at(0),[0,0,0,5]);
  assert.deepEqual(at(60),[-4,2,10,5]);
  assert.deepEqual(at(61),[-2,5,10,4]);
  assert.deepEqual(at(120),[8,9,10,2]);
  assert.deepEqual(at(121),[10,10,10,1]);
  assert.deepEqual(at(122),[null,null,null,0]);
  assert.equal(b.paths[1].y.length,width+61);
  assert.deepEqual(Object.keys(b.paths[1].contributions),['20','60']);
  assert.equal(b.band.count.length,251);
});

test('exact hedge, zero custom book and linear losses beyond initial NAV', () => {
  const s = sample();
  s.lines[0].correlations = [1];
  s.lines[0].sigma = [1,10];
  const group = [{...price,weight:200},{...bond,duration:10,weight:200}];
  assert.throws(() => calculate(s,group),/offset/);
  const hedged = calculate(s,group,{mode:'custom'});
  near(hedged.vol,0);
  assert.deepEqual(hedged.shares,[null,null]);
  const blank = calculate(s,legs.map(l => ({...l,weight:0})),{mode:'custom'});
  near(blank.vol,0);
  assert.deepEqual(blank.shares,[null,null]);
  near(blank.paths[1].y.at(-1),0);
  s.lines[1].moves[0][width+1] = -70;
  s.lines[1].moves[1][width+1] = 0;
  const loss = calculate(s,group,{mode:'custom',horizon:20});
  near(loss.paths[1].drawdown,-140);
});

test('unavailable levels, malformed histories and invalid inputs fail explicitly', () => {
  assert.throws(() => calculate(sample(),[price,level]),/level/);
  assert.throws(() => calculate(sample(),[price,price]),/different/);
  assert.throws(() => calculate(sample(),[price,{...bond,duration:0}]),/duration/);
  assert.throws(() => calculate(sample(),[price,{...bond,weight:NaN}],{mode:'custom'}),/weight/);
  assert.throws(() => calculate(sample(),legs,{target:0}),/target/);
  assert.throws(() => correlations({correlations:[.8,.8,-.8]}, [...legs,fx]),/Inconsistent/);
  for (const alter of [
    s => s.lines[1].sigma[1] = 0,
    s => s.lines[1].moves[1][4] = NaN,
    s => {s.lines[1].moves[0] = [...s.lines[1].moves[0]]; s.lines[1].moves[0][4] = null;},
    s => s.lines[1].moves[0][width] = 1,
    s => s.lines[1].moves.pop(),
    s => s.lines[0].correlations[0] = 1.5,
  ]) {
    const s = sample();
    alter(s);
    assert.throws(() => calculate(s,legs));
  }
});
