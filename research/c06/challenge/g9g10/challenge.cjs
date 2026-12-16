// Offline red team. Node 24, jsdom from checkout's tests/node_modules. No credentials or I/O outside local checkout.
// Args: base checkout, G9 checkout, G10 checkout, optional combined checkout.
const fs = require('node:fs');
const path = require('node:path');
const assert = require('node:assert/strict');
const {execFileSync} = require('node:child_process');
const [base,g9,g10,combined] = process.argv.slice(2).map(p=>path.resolve(p));
if(!base||!g9||!g10) throw Error('Pass the pinned main, G9 and G10 checkout directories');
const {JSDOM}=require(path.join(g10,'tests/node_modules/jsdom'));
// With no combined checkout, merge the two app edits to stdout only. No index, file or branch is modified.
const read=(dir,p)=> dir === 'merged' && p === 'site/app.js'
  ? execFileSync('git', ['merge-file','-p', ...[g9,base,g10].map(d=>path.join(d,p))], {encoding:'utf8'})
  : fs.readFileSync(path.join(dir === 'merged' ? g9 : dir,p),'utf8');
const seed='20261216', year=Number(seed.slice(0,4));
const origin=Date.UTC(year,+seed.slice(4,6)-1,+seed.slice(-2));
const day=(n)=>new Date(origin+n*86400000).toISOString().slice(0,10);
const stamp=(n)=>new Date(origin+n*3600000).toISOString();
const dec=(n)=>new Date(Date.UTC(year+1,0,n)).toISOString().slice(0,10);
const fixtureN=+seed.slice(-2)+1;
const levels=' Entry '+fixtureN+' · Stop '+(fixtureN-1)+' · Target '+(fixtureN+1);
const card=(header='AAA/BBB',pid='P91')=>pid+' Long '+header+' (0.5R)'+levels;
const sample=(text)=>'<p>'+text+'</p>';
function parseCases(dir){
  const {parseGeminiTrades}=require(path.join(dir,'supabase/functions/_shared/gemini.ts'));
  const parse=(s)=>parseGeminiTrades(s,day(0));
  const rows={};
  for(const [label,status,expected] of [
    ['linkPending','WHY: hedge for S92 · PENDING','pending'],
    ['linkVoid','WHY: hedge for S92 · VOID','void'],
    ['linkClosed','WHY: hedge for S92 · CLOSED','closed-view'],
    ['linkKill','WHY: linked to S92 · KILL: break · PENDING','pending'],
    ['narrative','WHY: previous attempt MISSED · KILL: break · OPEN','open'],
    ['pendingMissed','PENDING FIRST-HOUR FILL · MISSED at first-hour fill','missed'],
    ['voidIf','PENDING FIRST-HOUR FILL · VOID IF late','pending'],
    ['openMissed','OPEN · add-on MISSED','open'],
    ['missedDash','MISSED - first-hour fill','missed'],
    ['missedColon','MISSED: first-hour fill','missed'],
  ]){
    const t=parse(sample(card()+' · '+status))[0];
    rows[label]=(t?.status===expected && (!['missed','pending','void'].includes(expected) || t.filled==null));
  }
  const orphan=sample('P91 Long AAA/BBB (0.5R) no levels yet');
  for(const [k,name] of [['seq','S92 — Long CCC/DDD'],['badName','S92 Long ?'],['badSide','S92 UNKNOWN'],['badSideCell','<b>S92</b><b>UNKNOWN</b>'],['noSide','S92 CCC/DDD'],['badSidePipe','S92 | UNKNOWN']]){
    rows[k]=!parse(orphan+sample(name+levels)).some(t=>t.pid==='P91');
  }
  for(const [label,name] of [
    ['spread','AAA/BBB put spread'],['dual','AAA/BBB vs CCC/DDD'],['pair','Fund (ABC) / SHORT Fund (DEF)'],
    ['ratio','Fund (ABC) / Fund (DEF) Ratio'],['hedged','Fund (ABC) hedged with SHORT Fund (DEF)'],
    ['riskReversal','AAA/BBB 1M Risk Reversal'],['touch','AAA/BBB One-Touch'],['volatility','AAA/BBB Implied Volatility'],
    ['variance','AAA/BBB Variance'],['calendar','AAA/BBB 1M Calendar Spread'],['postPipe','AAA/BBB | Put Spread'],['alias','AAA/BBB (AAABBB=X) · SHORT CCC/DDD'],
  ]){
    const t=parse(sample(card(name)))[0]; rows[label]=t!=null && t.proxy==null && !!t.meta.proxy_unmapped;
  }
  return rows;
}
function app(dir, url='https://example.invalid/') {
  const {window:w}=new JSDOM(read(dir,'site/index.html'),{runScripts:'outside-only',url,pretendToBeVisual:true});
  let now=origin, sources={};
  w.Date.now=()=>now; w.matchMedia=()=>({}); w.setInterval=()=>{};
  w.HTMLCanvasElement.prototype.getContext=()=>({});
  w.DASH_CONFIG={};
  w.supabase={createClient:()=>({auth:{onAuthStateChange(){}},rpc:async (fn,args)=>({data:await sources[fn](args)})})};
  w.eval(read(dir,'site/ytd.js'));
  const src=read(dir,'site/app.js');
  w.eval(src.replace(/\n  boot\(\);\s*\n\}\)\(\);\s*$/, '\n  window.api={state,bookAsOf,curR,openMarks,renderTrades,renderThemes,renderScores,renderFeed,renderAnalytics,tradeDetail,bookDays,renderEntered,TFILTERS};\n})();'));
  Object.assign(w.api.state, {tab:'trades',period:'ytd'});
  return {...w.api,w,sources,setNow:(t)=>now=t,close:()=>w.close(),$:sel=>w.document.querySelector(sel)};
}
function yearCases(dir){
 const {bookAsOf,curR,tradeDetail,w,close,TFILTERS,setNow,bookDays}=app(dir);
 setNow(Date.parse(dec(5)));
 const key='ye'+year, freeze={r:1,mark:fixtureN,d:dec(0)};
 const base={pid:'X',model:'fable',opened:dec(-10),filled:dec(-8),status:'open',tclass:'tactical'};
 const current=t=>w.MacroDeskYTD.ytdView({trades:[t]},dec(3));
 const book=t=>bookAsOf({trades:[t]},dec(0)).trades[0];
 const quality={};
 for(const [id,d] of [['valid',dec(0)],['future',dec(2)],['empty',''],['missing',undefined],['malformed',dec(0).slice(0,5)+'00-00'],['expired',dec(-12)]]){
   const t={...base,marks:[{r:0,d:dec(-1)}],meta:{[key]:{...freeze,d}}};
   const prior=curR(book(t)), carry=current(t).trades[0].carry;
   quality[id+'PriorMatchesNext']=prior===carry?.r;
   quality[id+'Validated']=id==='valid' ? carry?.r===freeze.r : carry?.r===0;
 }
 const unord={...base,marks:[{r:1,d:dec(0)},{r:0,d:dec(-1)}]};
 quality.unsortedPriorMatchesNext=curR(book(unord))===current(unord).trades[0].carry.r;
 const invalid={...base,marks:[{r:1,d:dec(-1)},{r:null,d:dec(0)}]};
 quality.nullPriorMatchesNext=curR(book(invalid))===current(invalid).trades[0].carry.r;
 const missed={...base,filled:null,status:'missed',closed:dec(1)+' 07:59 SGT'};
 quality.earlyMissedOnce=Number(book(missed)?.status==='missed')+current(missed).trades.length===1;
 const card={...base,meta:{[key]:freeze},status:'closed-view',closed:dec(1)+' 07:59 SGT',result_r:1};
 quality.earlyOnce=Number(book(card)?.status==='closed-view')+current(card).trades.length===1;
 quality.historicalFreezeHidden=!tradeDetail(bookAsOf({trades:[card]},dec(-1)).trades[0]).includes('Year-end '+year);
 const carried=current({...card,closed:dec(2),result_r:1.01}).trades[0];
 if(TFILTERS.flat) quality.rebasedFlat=TFILTERS.flat.test(carried);
 quality.earlyDateSelectable=bookDays({trades:[card]}).includes(dec(0));
 close(); return quality;
}
function markCases(dir){
 const {openMarks,close}=app(dir);
 const base={pid:'X',model:'fable',opened:day(-10),filled:day(-8),status:'open',tclass:'macro'};
 const weekly={d:day(-5),r:0.3};
 const check=t=>openMarks([{...base,...t}]).total;
 const q={
   validWeekly:check({marks:[weekly]})===weekly.r,
   futureWeeklyExcluded:check({marks:[{...weekly,d:day(1)}]})==null,
   missingWeeklyExcluded:check({marks:[{r:weekly.r}]})==null,
   malformedWeeklyExcluded:check({marks:[{...weekly,d:day(-1)+'oops'}]})==null,
   preFillWeeklyExcluded:check({marks:[{...weekly,d:day(-9)}]})==null,
   futureHourlyExcluded:check({live:{r:weekly.r,as_of:stamp(1)}})==null,
   expiredHourlyExcluded:check({live:{r:weekly.r,as_of:stamp(-5)}})==null,
   touchedFrozenRetained:check({tclass:'convexity',live:{r:weekly.r,touched_at:stamp(-6),as_of:stamp(-5)}})===weekly.r,
   hourlyPreferred:check({marks:[weekly],live:{r:0.5,as_of:stamp(-1)}})===0.5,
   staleHourlyNotReplaced:check({marks:[weekly],live:{r:0.5,as_of:stamp(-5)}})==null,
 };
 close(); return q;
}
const replay = combined || 'merged';
const cases = {
  baseParser:parseCases(base), baseMarks:markCases(base), baseYear:yearCases(base),
  g10Parser:parseCases(g10), g10Marks:markCases(g10), g9Year:yearCases(g9),
  combinedMarks:markCases(replay), combinedYear:yearCases(replay),
};
for (const [key, results] of Object.entries(cases)) {
  const failed = Object.keys(results).filter(k=>!results[k]);
  console.log(key, Object.keys(results).length, 'cases, failed', failed.join(',') || 'none');
  if (!key.startsWith('base')) assert.deepEqual(failed, []);
}
assert.equal(cases.combinedYear.rebasedFlat, true);
