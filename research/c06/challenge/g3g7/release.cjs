// Offline simulated COT clocks and an older duplicate reporting week. Emits counts only.
const fs = require('node:fs'), path = require('node:path'), {execFileSync} = require('node:child_process');
const fix = path.resolve(process.argv[2]);
const {JSDOM} = require(path.join(fix, 'tests/node_modules/jsdom'));
const {meta} = JSON.parse(fs.readFileSync(path.join(process.env.C06_CACHE,'cftc/cftc.json')));
const text = fs.readFileSync(path.join(__dirname,'../../g7/calendar_check.txt'),'utf8');
const [_, mon, stamp] = text.match(/switch (\S+) first due (\S+)/);
const due = Date.parse(stamp), minute = 60000, day = 1440 * minute;
const date = t => new Date(t).toISOString().slice(0,10);
const flush = () => new Promise(r=>setImmediate(r));
const deps = {esc:String, active:()=>true, store:()=>null};

function mount(ref, start) {
  const {window:w} = new JSDOM('<main></main>',{runScripts:'outside-only',pretendToBeVisual:true});
  const el = w.document.querySelector('main'), jobs = new Map();
  let now = start, serial = 0;
  const Native = w.Date;
  w.Date = class extends Native {
    constructor(...args) { super(...(args.length ? args : [now])); }
    static now() { return now; }
  };
  w.setTimeout = (fn,ms)=>{ jobs.set(++serial, {fn, at:now+ms}); return serial; };
  w.setInterval = (fn,ms)=>{ jobs.set(++serial, {fn, at:now+ms, ms}); return serial; };
  w.clearTimeout = w.clearInterval = id => jobs.delete(id);
  for (const file of ['site/cftc.js','site/positioning.js']) {
    w.eval(ref ? execFileSync('git', ['show',ref+':'+file],{cwd:fix,encoding:'utf8'}) : fs.readFileSync(path.join(fix,file),'utf8'));
  }
  return {w, el, tick:async (t, resume=false)=>{
    now=t;
    if (resume) w.document.dispatchEvent(new w.Event('visibilitychange'));
    else for (const [id,job] of [...jobs]) if (now >= job.at) {
      if (job.ms) job.at=now+job.ms; else jobs.delete(id);
      job.fn();
    }
    await flush();
  }};
}

const position = d => ({label:'CFTC fixture',id:'fixture',market:'FX_UNIT',asset:'UNIT',kind:'spec',
  v:1,f:'W',stale:false,ext:1,pct:.94,d});
async function boundary(ref, resume) {
  const start = due - minute;
  const c = mount(ref,start), p = mount(ref,start);
  let tableReads=0, boardReads=0;
  c.w.fetch = async () => ({ok:true,json:async()=>{tableReads++;return {meta,rows:[]};}});
  c.w.MacroDeskCftc.render(c.el,deps);
  p.w.MacroDeskPositioning.render(p.el,{...deps,rpc:async()=>{
    boardReads++;
    return {asof:new Date(start).toISOString(),rows:[position(meta.report_date)]};
  }});
  await flush();
  const summary = () => ({cotClaimsCurrent:c.el.querySelector('.stat .s')?.textContent.includes('current') || false,
    positionStandouts:p.el.querySelectorAll('[data-jump]').length,tableReads,boardReads});
  const before = summary();
  for (const page of [c,p]) await page.tick(due+minute,resume);
  const after = summary();
  for (const page of [c,p]) await page.tick(due+91*minute,resume);
  const expiredCountsHidden = p.el.querySelector('.stat .v')?.textContent === '—';
  c.w.close();p.w.close();
  return {before,after,expiredCountsHidden};
}

async function mixed(ref) {
  // The last four weekly gaps and total observations both look plausible.
  // The first semiweekly cutover pair survives farther back in the sample.
  const first=Date.parse(mon), end=first+37*day, now=end+3*day;
  const days=Array.from({length:125},(_,i)=>end-(124-i)*7*day)
    .map(t=>t<first?t-day:t).concat(first).sort((a,b)=>a-b);
  const observations=days.map((t,i)=>[date(t),i<117?0:i===117||i===days.length-1?1:2]);
  const row={...position(date(end)),d4:date(end-28*day),n3:observations.length};
  const {w,el}=mount(ref,now);
  w.MacroDeskPositioning.render(el,{...deps,rpc:async name=>name==='dash_positioning' ?
    {asof:new Date(now).toISOString(),rows:[row]}:{id:row.id,pts:observations}});
  await flush();
  const count=()=>el.querySelectorAll('[data-jump]').length;
  const before=count();
  el.querySelector('tr[data-series]').click();await flush();
  const after=count(), flagged=el.querySelector('tr[data-series]').textContent.includes('Mixed');
  el.querySelector('#posRefresh').click();await flush();
  const sameSnapshot=count();
  w.close();
  return {observations:days.length,weeks:new Set(days.map(t=>Math.floor((t-first)/(day*7)))).size,
    before,after,flagged,sameSnapshot};
}

async function sparse(ref) {
  // Send the exact synthetic gap metadata from the new producer to each reader.
  const stats=JSON.parse(fs.readFileSync(path.join(__dirname,'windows.jsonl'),'utf8').trim().split('\n').at(-1));
  const {w,el}=mount(ref,due-minute);
  const g=Object.fromEntries(['lev','nc','am','dealer','cm'].map(k=>[k,{net:1,p3y:95}]));
  Object.assign(g.lev,{fz:stats.flow_above_threshold?3:0,flow_span:stats.flow_span,poi_span:stats.ratio_span});
  const row={d:meta.report_date,report:'tff',key:'test',name:'test',asset:'FX',grp:'FX',
    g,oi:100,oi_spans:{'3y':stats.oi_span}};
  w.fetch=async()=>({ok:true,json:async()=>({meta,rows:[row]})});
  w.MacroDeskCftc.render(el,deps);await flush();
  const [net,legacy,flow]=[...el.querySelectorAll('.stat .v')].slice(1).map(e=>Number(e.textContent));
  const text=el.querySelector('tr[data-id] td').textContent;
  const ratioMarked=text.includes('Net %OI 3y'),oiMarked=text.includes('· OI 3y');
  w.close();
  return {net,legacy,flow,ratioMarked,oiMarked};
}
(async()=>{
  for (const ref of ['6ca027b','3aa42a2',null]) {
    console.log(JSON.stringify({revision:ref||'fix',timer:await boundary(ref,false),
      resume:await boundary(ref,true),mixed:await mixed(ref),sparse:await sparse(ref)}));
  }
})().catch(e=>{console.error(e);process.exitCode=1;});
