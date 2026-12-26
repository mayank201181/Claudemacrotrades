// Public relative paths only. No histories, exposures or underlying moves leave memory.
const fs=require('node:fs'), path=require('node:path'), vm=require('node:vm');
const {execFileSync}=require('node:child_process'), assert=require('node:assert/strict');
const root=path.resolve(process.argv[2]);
const data=path.join(process.env.C06_CACHE,'analogs');
const load=p=>JSON.parse(fs.readFileSync(path.join(data,p+'.json')));
const {universe}=load('index');
const meta=new Map(universe.map(a=>[a.symbol,a]));
const day=86400000,seed=20261216;
function decode(symbol) {
  const b=load('assets/'+symbol).data;
  const slots=Buffer.from(b.dates.gaps,'base64').toString('hex');
  const raw=Buffer.from(b.history.data,'base64');
  const dates=[Date.parse(b.dates.start)], values=[];
  let next=0;
  for(let i=0;i<b.dates.count;i++) {
    const v=raw.readInt32LE(4*i)*b.history.step;
    values.push(b.units[0]==='bp'?v:(b.history.negative?.includes(i)?-1:1)*Math.exp(v));
    if(i<b.dates.count-1) dates.push(dates[i]+day*(slots[i]==='f'?b.dates.breaks[next++]:parseInt(slots[i],16)));
  }
  assert.equal(dates.at(-1),Date.parse(meta.get(symbol).last));
  return {symbol,dates,values,unit:b.units[0],map:new Map(dates.map((d,i)=>[d,values[i]]))};
}

function run(ref) {
  const source=f=>ref?execFileSync('git',['show',ref+':site/'+f],{cwd:root,encoding:'utf8'}):
    fs.readFileSync(path.join(root,'site',f),'utf8');
  const moduleOf=f=>{
    const module={exports:{}};
    vm.runInNewContext(source(f),{module});
    return module.exports;
  };
  const {match}=moduleOf('analogs-worker.js'), {calculate}=moduleOf('analogs-portfolio.js');
  const api={};
  vm.runInNewContext(source('analogs-multi.js').replace('={create};','={create,makeLeg,type};'),{window:api});
  const {makeLeg,type}=api.AnalogsMulti;
  const out={ref:ref||'fix',seed,bondBooks:0,matchOnly:0,joined:0,partial:0,target:0,changedDuration:0,maxError:0};
  let random=seed;
  const rng=()=>((random=(Math.imul(1664525,random)+1013904223)>>>0)/2**32);
  const price=decode('SPX'), fx=decode('USDJPY');
  const close=(x,y)=>{
    out.maxError=Math.max(out.maxError,Math.abs(x-y));
    assert.ok(Number.isFinite(x)&&Number.isFinite(y)&&out.maxError<1e-8);
  };
  for (const a of universe.filter(a=>a.packed && ['Rates','Volatility'].includes(a.group))) {
    const leg=makeLeg(a.symbol), role=type(leg,a);
    const tenor=Number(a.name.match(/^[A-Z]+ (\d+)Y(?: zero)?$/)?.[1]);
    if(!tenor) { assert.equal(role,'level');out.matchOnly++;continue; }
    assert.equal(role,'bond');
    assert.equal(leg.duration,({2:1.9,5:4.5,10:8.5,30:17})[tenor]);
    out.bondBooks++;
    const legs=[price,decode(a.symbol),fx];
    const dates=price.dates.filter(d=>legs.every(l=>l.map.has(d)));
    const result=match({legs,win:60,method:'vol'});
    const edge=dates.at(-1);
    assert.equal(result.lines[0].dates.at(-1),edge);
    for(const [i,line] of result.lines.entries()) {
      const start=dates.indexOf(line.dates[0]);
      assert.ok(start>=0 && line.dates.every((d,j)=>d===dates[start+j] && (!j||d-line.dates[j-1]<=14*day)));
      if(i) {
        assert.ok(line.dates.at(-1)<dates.at(-61));
        if(line.dates.length<311) out.partial++;
      }
      out.joined++;
    }
    for(const direction of [1,-1]) for(const rescale of [false,true]) {
      const labels=legs.map((l,i)=>({symbol:l.symbol,unit:l.unit,direction:i===1?direction:1,
        type:i===1?'bond':'price',duration:i===1?leg.duration:undefined}));
      const cfg={target:5+10*rng(),horizon:250,rescale};
      const base=calculate(result,labels,cfg);
      const returns=dates.slice(-60).map((d,i)=>{
        const prev=dates.at(i-61);
        return legs.reduce((sum,l,j)=>{
          const q=l.map.get(d), old=l.map.get(prev);
          return sum+base.weights[j]*(j===1?-leg.duration*(q-old)/10000:q/old-1);
        },0);
      });
      const mean=returns.reduce((a,b)=>a+b)/60;
      close(Math.sqrt(252*returns.reduce((a,b)=>a+(b-mean)**2,0)/59),cfg.target);
      out.target++;
      const mult=.5+2*rng();
      const changed=labels.map((l,i)=>i===1?{...l,duration:l.duration*mult}:l);
      const resized=calculate(result,changed,cfg);
      close(base.weights[1],resized.weights[1]*mult);
      const custom=calculate(result,changed.map((l,i)=>({...l,weight:base.weights[i]})),{...cfg,mode:'custom'});
      base.paths.forEach((p,i)=>{
        p.y.forEach((v,j)=>close(v,resized.paths[i].y[j]));
        for(const [h,byLeg] of Object.entries(p.contributions)) {
          close(byLeg[1]*mult,custom.paths[i].contributions[h][1]);
          out.changedDuration++;
        }
      });
    }
  }
  return out;
}
for (const ref of ['6ca027b',null]) console.log(JSON.stringify(run(ref)));
