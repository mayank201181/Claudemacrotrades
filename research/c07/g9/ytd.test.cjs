// Generated records only. Exercise the same callback and year boundary as Trades.
const {test} = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const {JSDOM} = require('../../../tests/node_modules/jsdom');
const ytd = require('../../../site/ytd.js');
const seed = 20261217, year = Math.floor(seed/10000);
const d = i => new Date(Date.UTC(year+1,0,i)).toISOString().slice(0,10);
const now = d(6)+'T04:00:00Z';
const base = (pid,kind='tactical') => ({pid,tclass:kind,status:'open',model:'fixture',
  opened:d(-4),filled:d(-3),live:{as_of:now,r:1.25},meta:{['ye'+year]:{d:d(0),r:0.25,mark:1}}});
const close = (pid,kind='tactical') => ({...base(pid,kind),status:'closed',closed:d(2),result_r:-.25});
const source = name => fs.readFileSync('site/'+name,'utf8');
async function app(t, trades, clock=now) {
  const {window:w} = new JSDOM(source('index.html'), {runScripts:'outside-only',url:'https://example.invalid/'});
  t.after(()=>w.close());
  w.matchMedia=()=>({});
  w.Date.now=()=>Date.parse(clock);
  w.HTMLCanvasElement.prototype.getContext=()=>({});
  w.DASH_CONFIG={};
  w.supabase={createClient:()=>({auth:{onAuthStateChange(){}},rpc:async()=>({data:{trades}})})};
  w.MacroDeskYTD=ytd;
  w.eval(source('app.js').replace(/\n  boot\(\);\s*\n\}\)\(\);\s*$/,
    '\n  window.api={state,annualValue,bookAsOf,renderTrades};\n})();'));
  Object.assign(w.api.state,{tab:'trades',period:'ytd'});
  await w.api.renderTrades();
  const view = (rows,day=d(6)) => ytd.ytdView({trades:rows},day,null,w.api.annualValue).period.bridge;
  return {...w.api,view,el:w.document.querySelector('#annualBridge')};
}

test('same closed/open set per unit, no sized, pending, no-fill or prior exit contamination',async t=>{
  const trades = [base('A'),close('B'),close('C','structural'),base('D','macro'),base('E','convexity'),
    {...close('F'),closed:d(1)+' 07:59 SGT'}, {...base('G'),status:'pending'}, {...base('H'),status:'void'},
    {...close('I'),filled:d(1)+' 08:00 SGT',meta:{size:7}}];
  const original=structuredClone(trades);
  const {view,el,state,renderTrades}=await app(t,trades);
  const [a,b,c]=view(trades);
  assert.deepEqual([a,b,c].map(s=>[s.name,s.n,s.total]),[['Linear',3,.25],['Durable',2,.5],['Premium',1,1]]);
  assert.deepEqual([a.inception,a.opening,a.realised.r,a.marked.r,a.residual],[.75,.5,-.75,1,0]);
  assert.deepEqual(a.freezes.dates,[d(0),d(0)]);
  assert.deepEqual(trades,original);
  assert.equal(el.querySelectorAll('article').length,3);
  assert.match(el.textContent,/Verified freezes · 2/);
  assert.ok(el.textContent.includes(d(6)) && el.textContent.includes(d(0)));
  state.period='itd';
  await renderTrades();
  assert.equal(el.textContent,'');
});

test('provisional, missing, duplicate, stale and unmarked each withhold totals',async t=>{
  const book = {...base('B'),meta:{},marks:[{d:d(0),r:1},{d:d(-1),r:.5},{d:d(1),r:2}]};
  const missing = {...close('M'),meta:{}};
  const {view,el}=await app(t,[book,missing]);
  const [s]=view([book,missing]);
  assert.equal(s.books.r,1);
  assert.equal(s.paired,1);
  assert.equal(s.marked.r,.25);
  assert.equal(s.total,null);
  assert.match(el.textContent,/1 missing opening basis/);
  assert.match(el.textContent,/Withheld/);
  for (const bad of [book,missing,base('A'),{...base('X'),live:{as_of:d(1)+'T05:00:00Z',r:2}},
      {...close('X'),result_r:null},{...close('Y'),closed:d(7)},{...base('Z'),live:null}]) {
    assert.equal(view([base('A'),bad])[0].total,null);
  }
});

test('annual replay reads matching historical marks, catches a rebased amount that drifts',async t=>{
  const input={...close('A','macro'),marks:[{d:d(1),r:1.123456},{d:d(4),r:5}]};
  const {view,bookAsOf,annualValue}=await app(t,[input]);
  const {trades}=bookAsOf({trades:[input]},d(1));
  const [s]=view(trades,d(1));
  assert.equal(s.marked.r,.8735);
  assert.equal(s.inception,1.123456);
  assert.ok(Math.abs(s.residual)<.00005);
  assert.equal(s.total,.8735);
  const bad={...ytd.ytdView({trades},d(1)).trades[0],marks:[{d:d(1),r:5}]};
  const [broken]=ytd.reconcile([[trades[0],bad]],annualValue,d(1),d(1),d(0));
  assert.equal(broken.broken,true);
  assert.equal(broken.total,null);
});

test('rejects a nonzero pre-fill freeze, duplicate amounts, stale replay and cancelling residual errors',async t=>{
  const {view,bookAsOf,annualValue}=await app(t,[]);
  const raw=base('X');
  const early=r=>({...raw,meta:{['ye'+year]:{r,d:d(-4)}}});
  for (const bad of [early(.5),early(' '),early(true),{...raw,filled:d(2)},{...raw,filled:null}])
    assert.equal(view([bad])[0].missing,1);
  assert.equal(view([early(0)])[0].total,1.25);
  const [dup]=view([raw,raw]);
  assert.equal(dup.paired,0);
  assert.equal(dup.freezes.r,0);
  const old=bookAsOf({trades:[{...raw,marks:[{d:d(1),r:.75}]}]},d(4));
  assert.equal(view(old.trades,d(4))[0].stale,1);
  const trades=[base('A'),base('B')];
  const shifted=ytd.ytdView({trades},d(6)).trades;
  shifted[0].live.r+=.01;
  shifted[1].live.r-=.01;
  const [s]=ytd.reconcile(trades.map((t,i)=>[t,shifted[i]]),annualValue,d(6),d(1),d(0));
  assert.equal(s.residual,0);
  assert.equal(s.total,null);
});

test('honours stamped SGT events, the hourly bar start and date-only trades',async t=>{
  const {view}=await app(t,[]);
  const at=h=>d(6)+' '+h+' SGT';
  const ticket={...base('A'),meta:{},filled:at('11:15'),live:{as_of:d(6)+'T03:00:00Z',r:1}};
  const done={...ticket,status:'closed',closed:at('11:42'),result_r:1};
  for (const card of [ticket,done,{...done,closed:d(6)},{...ticket,filled:d(6)}])
    assert.equal(view([card])[0].total,1);
  for (const card of [{...ticket,filled:at('12:01')},{...done,closed:at('12:01')},
      {...done,closed:at('11:14')},{...ticket,live:{as_of:d(6)+'T02:15:00Z',r:1}}])
    assert.equal(view([card])[0].total,null);
  const replay=await app(t,[],d(0)+'T23:40:00Z');
  const prior=time=>replay.bookAsOf({trades:[{...close('A'),closed:d(1)+' '+time+' SGT'}]},d(0));
  assert.equal(replay.view(prior('07:40').trades,d(0))[0].total,-.25);
  assert.equal(replay.view(prior('07:41').trades,d(0))[0].total,null);
});

test('provisional closing basis is dated and separate, ambiguous book marks cannot reconcile',async t=>{
  const card={...base('A'),meta:{},marks:[{d:d(0),r:1}]};
  const {state,renderTrades,el,view,bookAsOf}=await app(t,[card]);
  state.asof=d(0);
  await renderTrades();
  assert.match(el.textContent,/Withheld[\s\S]*provisional book close/);
  assert.ok(el.textContent.includes('Book close (ITD) · 1'+d(0)));
  for (const day of [0,5]) {
    const dup={...base('X'),marks:[{d:d(day),r:1},{d:d(day),r:2}]};
    if (!day) {
      dup.meta={};
      assert.equal(view([dup])[0].duplicate,true);
    }
    const [s]=view(bookAsOf({trades:[dup]},d(day)).trades,d(day));
    assert.equal(s.duplicate,true);
    assert.equal(s.total,null);
  }
});

test('match the writer on both sides of a late FX session, signed planned risk and zero-at-entry',async t=>{
  const {dueDate}=require('../../../supabase/functions/_shared/mark_session.ts');
  const {sessionClose,oneR}=require('../../../supabase/functions/_shared/marks.ts');
  const {yearEndLinear,yeCaptureFrom}=require('../../../supabase/functions/_shared/yearend.ts');
  const {view,bookAsOf}=await app(t,[]);
  const proxy='IDR=X', end=d(0), capture=yeCaptureFrom(end);
  const sd=dueDate([proxy],capture), ce=sessionClose(sd,'America/New_York',proxy);
  assert.ok(sd<end);
  const totals=card=>[view(bookAsOf({trades:[card]},end).trades,end)[0].total,view([card])[0].total];
  for (const dir of [1,-1]) for (const minutes of [-60,-1,0,1]) {
    const fillTs=ce+minutes*60000, entry=10, stop=entry-dir, risk='.75';
    const filled=new Date(fillTs+8*3600000).toISOString().slice(0,16).replace('T',' ')+' SGT';
    const freeze=yearEndLinear([{sd,ce,c:11}],{dir,entry,oneR:oneR(entry,stop,risk),fillTs},end,sd);
    const raw={...base('A'),proxy,entry,stop,direction:dir,filled};
    const card=patch=>({...raw,meta:{risk,['ye'+year]:{...freeze,at:new Date(capture).toISOString(),...patch}}});
    assert.deepEqual(totals(card()),[freeze.r,Math.round(1e4*(1.25-freeze.r))/1e4]);
    for (const bad of [{r:freeze.r ? -freeze.r : 1},{mark:null},{at:d(7)+'T00:00:00Z'},
        {basis:'model value at the 22:00 UTC close'}, {basis:minutes<0 ? 'filled after the last close of the year: entry' : 'daily close'}])
      assert.deepEqual(totals(card(bad)),[null,null]);
    if (minutes<0) {
      assert.deepEqual(totals({...card(),direction:-dir}),[null,null]);
      assert.deepEqual(totals(card({r:dir})),[null,null]);
      assert.deepEqual(totals({...card(),tclass:'convexity'}),[null,null]);
    }
  }
});

test('real CMT year boundary, one-bp normalization, long and short writer/reader',
  {skip:!process.env.C07_TREASURY_DIR},async t=>{
  const {year,closes}=require('./treasury.cjs');
  const {yearEndLinear}=require('../../../supabase/functions/_shared/yearend.ts');
  const {view}=await app(t,[]);
  for (const tenor of ['2 Yr','5 Yr','10 Yr','30 Yr']) {
    const series=closes(tenor);
    const at=series.findIndex(([d])=>d.startsWith(year+'-'));
    assert.ok(at>20 && series.length>at+10);
    const [entryDay,entry]=series[at-20], [prev,freeze]=series[at-1], [end,exit]=series[at+10];
    for (const dir of [1,-1]) {
      const base=yearEndLinear(series.map(([sd,c])=>({sd,c})),{dir,entry,oneR:1,fillTs:null},prev,prev);
      const input={pid:'fixture',filled:entryDay,closed:end,entry,direction:dir,stop:entry-dir,status:'closed',result_r:dir*(exit-entry),
        meta:{['ye'+(year-1)]:base}};
      const [s]=view([input],end);
      assert.equal(s.opening,dir*(freeze-entry));
      assert.equal(s.total,dir*(exit-freeze));
      assert.equal(s.residual,0);
      assert.equal(s.freezes.dates[0],prev);
    }
  }
});
