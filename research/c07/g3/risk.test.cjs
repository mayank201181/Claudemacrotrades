const {test} = require('node:test');
const assert = require('node:assert/strict');
const {calculate} = require('../../../site/analogs-portfolio.js');
const {match} = require('../../../site/analogs-worker.js');
const day=86400000, seed=20261217;
const legs=[
  {symbol:'A',type:'price',unit:'%',direction:1,weight:50},
  {symbol:'B',type:'bond',unit:'bp',direction:-1,weight:-25,duration:10},
  {symbol:'C',type:'price',unit:'%',direction:1,weight:20}
];
function line(index,sigma,correlations,tail=0) {
  return {sigma,correlations,dates:Array.from({length:21+tail},(_,i)=>(index+i-20)*day),
    riskDates:Array.from({length:61},(_,i)=>(index+i-60)*day),moves:legs.map(()=>new Float64Array(21+tail))};
}
const fixture=()=>({width:20,lines:[line(300,[1,10,1],[0,0,0]),line(100,[2,5,3],[.5,-.2,.3],60)]});
const compare=(r,l=legs)=>calculate(r,l,{mode:'custom'}).comparisons[0];
const near=(a,b)=>assert.ok(Math.abs(a-b)<1e-10,`${a} differs from ${b}`);
test('signed covariance gap uses reference exposures, yield sign and edited durations exactly once',()=>{
  const r=fixture(), v=compare(r);
  near(v.reference,Math.sqrt(252*(.25+.0625+.04)));
  near(v.rescaled,Math.sqrt(252*(.25+.0625+.04+.125-.04+.03)));
  near(v.historical,Math.sqrt(252*(1+.125**2+.36+.125-.24+.045)));
  assert.deepEqual([v.largest.i,v.largest.j],[0,1]);
  near(v.largest.pp,252*.125/(v.rescaled+v.reference));
  near(v.pairs.reduce((s,p)=>s+p.pp,0),v.rescaled-v.reference);
  const smaller=compare(r,legs.map(l=>({...l,duration:2})));
  near(smaller.rescaled,Math.sqrt(252*(.25+.0025+.04+.025-.04+.006)));
  assert.deepEqual([smaller.largest.i,smaller.largest.j],[0,2]);
  const custom=calculate(r,legs,{mode:'custom',rescale:true,horizon:250});
  assert.deepEqual(custom.comparisons[0],v);
});
test('singular or incomplete samples withhold the new estimates without removing the paths',()=>{
  for(const change of [r=>r.lines[0].correlations=[1,0,0], r=>r.lines[1].correlations=[0,1,0],
    r=>r.lines[1].riskDates.shift(),r=>r.lines[1].riskDates[4]=r.lines[1].riskDates[3],
    r=>r.lines[1].riskDates[60]+=day,r=>r.lines[1].dates[0]-=day,r=>delete r.lines[1].correlations]) {
    const r=fixture();change(r);
    const b=calculate(r,legs,{mode:'custom'});
    assert.equal(b.comparisons[0],null);
    assert.equal(b.paths.length,2);
  }
});
test('60 returns on the intersection, no influence from subsequent observations',()=>{
  const n=700;
  const query={win:20,method:'vol',legs:legs.map((l,k)=>{
    const dates=Array.from({length:n},(_,i)=>(i+1)*day).filter(d=>k!==1 || d/day%9!==0);
    return {...l,dates,values:dates.map(d=>100+Math.sin(d/day*(k+1)+seed)+Math.cos(d/day/7+k))};
  })};
  const result=match(query), row=result.lines[1], end=row.dates[20];
  assert.deepEqual(Array.from(row.riskDates),query.legs[1].dates.filter(d=>d<=end).slice(-61));
  const base=compare(result);
  assert.ok(base);
  const i=query.legs[0].dates.indexOf(end);
  query.legs[0].values[i+1]+=10;
  const x=match(query), j=x.lines.findIndex(l=>l.dates[20]===end);
  assert.ok(j>0);
  assert.deepEqual(calculate(x,legs,{mode:'custom'}).comparisons[j-1],base);
});
