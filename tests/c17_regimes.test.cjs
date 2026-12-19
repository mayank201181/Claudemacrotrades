// Synthetic panels and prices only. node --test tests/c17_regimes.test.cjs
'use strict';
const {test} = require('node:test');
const assert = require('node:assert/strict');
const {JSDOM} = require('jsdom');
const {readFileSync} = require('node:fs');
const path = require('node:path');
const {pastStates,pathResult,pathDrawer,dailyPage} = require('../site/analogs.js');

const day = '2025-02-03', first = '2025-01-31', last = '2025-02-05';
function edition() {
  return {as_of:last,cutoff:last+'T10:00:00Z',regimes:{
    observed:{VIX:first,US10Y:first},first,through:last,
    codes:Buffer.from([0,0,0,3+16*(8+3),0,0]).toString('base64')}};
}

test('independent states preserve exact prior dates and reject future, malformed and stale sources',()=>{
  const idx=edition(), at=pastStates(idx);
  assert.deepEqual(at(day),[{state:0,stamp:first},{state:2,stamp:first}]);
  assert.deepEqual(at(first),[null,null]);
  assert.deepEqual(at(last),[null,null]);
  assert.deepEqual(at('2030-01-01'),[null,null]);
  idx.regimes.observed.VIX='2025-01-30';
  assert.deepEqual(pastStates(idx)(day),[null,{state:2,stamp:first}]);
  idx.regimes.codes='!!!!';
  assert.deepEqual(pastStates(idx)(day),[null,null]);
  assert.deepEqual(pastStates({...edition(),cutoff:'2999-01-01T00:00:00Z'})(day),[null,null]);
});

function line(y) {
  return {end:day,through:last,x:[-1,0,1,2],zero:1,y:[-99,...y],sigma:2,move:y.at(-1),
    dates:['2025-01-30',day,'2025-02-04',last]};
}

test('worst and best measured from zero through horizon, signs retained in quote, exact strips checked',()=>{
  const l=line([0,-2,3]);
  assert.deepEqual(pathResult(l,2),{mae:-2,mfe:3,low:1,high:2,move:3,scale:2*Math.sqrt(2)});
  assert.equal(pathResult(line([0,-2,-5]),2).mfe,0);
  assert.equal(pathResult(line([0,5,3]),2).mae,0);
  assert.equal(pathResult(line([0,0,0]),2).mfe,0);
  assert.equal(pathResult(line([0,null,3]),2),null);
  assert.equal(pathResult(l,5),null);
  assert.equal(pathResult({...l,through:'2025-02-06'},2),null);
  assert.equal(pathResult({...l,dates:[first,day,day,last]},2),null);
  assert.equal(pathResult({...l,extrema:[[1,-13],[2,3]],precision:.01},2),null);
  const exact=pathResult({...l,extrema:[[1,-2.002],[2,3]],precision:.003},2);
  assert.equal(exact.mae,-2.002);
});

test('a shared strip is clipped to the selected horizon, independent of the plot scale',()=>{
  const values=new Int16Array(100);
  values[11]=-3;
  values[12]=2;
  values[30]=1;
  values[31]=90;
  const strip={data:Buffer.from(values.buffer).toString('base64'),step:.25,sigma:2,moves:{20:.5,60:0}};
  const dates={count:100,start:'2024-01-01',breaks:[],gaps:Buffer.alloc(50,0x11).toString('base64')};
  const book={units:['bp'],legs:['US10Y'],dates,groups:{10:{vol:{60:{refs:[[10,1,60]]}}}},
    traces:{10:{legs:[strip],past:10},99:{legs:[strip],past:10}}};
  for (const native of [false,true]){
    const view=dailyPage(book,{symbol:'US10Y'},{win:10,method:'vol',forward:20,native});
    const measured=pathResult(view.lines[1],20);
    assert.equal(view.native,'bp');
    assert.equal(measured.mae,-1.5);
    assert.equal(measured.mfe,1);
    assert.equal(measured.move,.5);
    const partial=dailyPage(book,{symbol:'US10Y'},{win:10,method:'vol',forward:120,native});
    assert.equal(pathResult(partial.lines[1],120),null);
  }
});

test('packed ties with the terminal quote keep their first dates on both plot scales',()=>{
  for (const bp of [false,true]) for (const sign of [-1,1]) {
    const symbol=bp?'US10Y':'SYN', unit=bp?'bp':'%', step=bp?1e-6:1e-8;
    const data=Buffer.alloc(193*4), code=sign*(bp?7000000:1000000);
    const move=bp?code*step:Number((100*Math.expm1(code*step)).toFixed(6));
    // A distinct near miss, two identical extremes, and an opposite excursion.
    for (const [j,v] of [[1,code-sign],[2,code],[3,-code],[20,code]]) data.writeInt32LE(v,(60+j)*4);
    const dates={count:193,start:'2024-01-01',breaks:[],gaps:Buffer.alloc(96,0x11).toString('base64')};
    const meta={symbol,packed:true,n:193,first:dates.start,last:'2024-07-11'};
    const strip={sigma:3,moves:{20:move}};
    const book={units:[unit],legs:[symbol],dates,groups:{20:{vol:{60:{refs:[[60,1,60]]}}}},
      history:{codec:bp?'bp':'log',step,data:data.toString('base64')},
      traces:{60:{legs:[strip],past:20},192:{legs:[{sigma:3,moves:{}}],past:20}}};
    const results=[false,true].map(native=>{
      const view=dailyPage(book,meta,{win:20,method:'vol',forward:20,native});
      return pathResult(view.lines[1],20);
    });
    for (const r of results) {
      assert.equal(r.move,move);
      assert.equal(r.low,sign<0?2:3);
      assert.equal(r.high,sign>0?2:3);
      assert.equal(sign<0?r.mae:r.mfe,move);
    }
    assert.deepEqual(...results);
  }
});

test('drawer excludes partial tails and the reference and uses actual match dates',()=>{
  const p={clock:'Sessions from match',h:2,native:'bp',daily:true,
    lines:[{end:'2025-03-01'},line([0,-2,3]),line([0,null,4]),{...line([0,0,0]),move:null}]};
  const idx={...edition(),as_of:'2025-03-01',cutoff:'2025-03-01T10:00:00Z'};
  const legacy=pathDrawer(p,String,idx);
  assert.match(legacy,/history unavailable/);
  idx.regimes.through=idx.as_of;
  idx.regimes.codes=Buffer.concat([Buffer.from(idx.regimes.codes,'base64'),Buffer.alloc(24)]).toString('base64');
  const dom=new JSDOM(pathDrawer(p,String,idx));
  const doc=dom.window.document;
  assert.match(doc.querySelector('summary').textContent,/\+2 sessions · n 1/);
  assert.match(doc.body.textContent,/VIX Calm 2025-01-31 · US 10y RV Stress 2025-01-31/);
  assert.match(doc.querySelector('table tbody tr').textContent,/\+3.0 bp.*-2.0 bp.*\+3.0 bp/);
  assert.match(doc.body.textContent,/Median finish .*\+3.0 bp · \+1.06σ/);
  assert.equal(doc.querySelectorAll('table:last-of-type td').length,6);
  assert.equal(doc.querySelectorAll('table:first-of-type th[scope]').length,1);
  assert.equal(pathDrawer({...p,clock:'Months from period end'},String,idx),'');
  dom.window.close();
});

function outcome(role, offset=0){
  const h={n:30,up:16,down:14,mean:.1,median:.2,mae:-1,mfe:1,
    mean_raw:.1,median_raw:.2,mae_raw:-1,mfe_raw:1};
  return {role,as_of:last,direction:0,band:'60-75',unit:'%',h2:h,h5:h,h10:h,
    regimes:{observed:{VIX:last,US10Y:last},paths:[2,5,10].map(d=>[
      5,-1*(d+offset),0,null,25,0,12,.2,10,.1,6,.1
    ])}};
}

test('After similar switches horizon and outcome without borrowing another role or breaking older rows',()=>{
  const dom=new JSDOM('<main></main>',{runScripts:'outside-only',url:'https://desk.invalid/'});
  const w=dom.window;
  w.Date.now=()=>Date.parse('2025-02-08T02:00:00Z');
  w.eval(readFileSync(path.join(__dirname,'../site/attention-strip.js'),'utf8'));
  const f=outcome('fx');
  f.others=[outcome('equity',1)];
  const panel=w.document.createElement('div');
  const after=w.MacroDeskAttention.forward();
  const b=after.cell({fwd:f,tab:'countries',label:'ABC',score:65},panel,false,'2025-02-08');
  b.click();
  const grid=()=>panel.querySelector('.af-regimes');
  assert.match(grid().textContent,/5d median.*-5.00σ.*n 5.*—n 0.*0.00σ.*n 25/);
  assert.match(panel.textContent,/2d before NY cutoff/);
  const selector=panel.querySelector('select');
  selector.selectedIndex=1;
  selector.dispatchEvent(new w.Event('change'));
  after.controls.lastElementChild.click();
  assert.match(grid().textContent,/10d median.*-11.00σ/);
  f.others[0].regimes.paths[0][0]=99;
  after.controls.firstElementChild.click();
  assert.equal(grid(),null);
  assert.equal(panel.querySelectorAll('.af-period').length,3);
  f.others[0].regimes.observed.US10Y='2025-02-06';
  after.controls.lastElementChild.click();
  assert.equal(grid(),null);
  w.close();
});

test('regime source age uses the separate Treasury and VIX calendars at the completed NY cut',()=>{
  const dom=new JSDOM('<main></main>',{runScripts:'outside-only',url:'https://desk.invalid/'});
  const w=dom.window, date='2026-11-10';
  // SIFMA is closed on Veterans Day, XNYS is open.
  for (const name of ['lag','attention-strip']) {
    w.eval(readFileSync(path.join(__dirname,'../site/'+name+'.js'),'utf8'));
  }
  function draw(t) {
    w.Date.now=()=>Date.parse(t);
    const f=outcome('fx');
    f.as_of=date;
    f.regimes.observed={VIX:date,US10Y:date};
    const panel=w.document.createElement('div');
    const after=w.MacroDeskAttention.forward();
    after.cell({fwd:f,tab:'countries',label:'ABC',score:65},panel,false,'2026-11-12').click();
    assert.ok(panel.querySelector('.af-regimes'));
    return panel.textContent;
  }
  assert.doesNotMatch(draw('2026-11-11T21:59:00Z'),/stale by/);
  const close=draw('2026-11-11T22:00:00Z');
  assert.match(close,/VIX 2026-11-10 \(stale by 1 session\)/);
  assert.doesNotMatch(close,/US 10y RV 2026-11-10 \(stale/);
  const next=draw('2026-11-12T22:00:00Z');
  assert.match(next,/VIX 2026-11-10 \(stale by 2 sessions\)/);
  assert.match(next,/US 10y RV 2026-11-10 \(stale by 1 session\)/);
  w.close();
});
