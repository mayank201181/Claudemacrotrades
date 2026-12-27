// Replay data-dependent controls after the parent tab has loaded. Only interfere with a
// request observed behind that exact control in the successful walk. A miss is not a pass.
const fs=require('node:fs'),path=require('node:path');
const {browse,open,out,save,failures}=require('./button_lab.cjs');
const {annotate,init,inspect}=require('./button_routes.cjs');
const repeat=!!process.env.BATCH;
const family=n=>n.replace(/(\/[^/]+)\/[^/]+\.json$/,'$1/*');
function requests(width){
  const found=new Map();
  for(const file of ['walk','revisit','press','follow']){
    const name=path.join(out,file+'-'+width+'-ok.json');
    if(!fs.existsSync(name))continue;
    const walk=JSON.parse(fs.readFileSync(name)),pathways={};
    function add(ref,r,calls,weight){
      const old=found.get(ref);
      if(!ref||!calls?.length||ref.includes('index.html:72:')||ref.includes('app.js:644:'))return;
      if(old&&old.weight>=weight)return;
      found.set(ref,{ref,tab:r.tab,step:r.step,calls,weight,path:[...pathways[r.tab]||[]]});
    }
    for(const r of walk.results){
      if(r.step==='open'||r.step.startsWith('group ')||r.tab==='boot')continue;
      add(r.key,r,r.calls,2);
      if(r.key)(pathways[r.tab]??=[]).push(r.key);
    }
    for(const r of walk.presses||[])add(r.ref,r,r.effects,1);
  }
  const groups=new Map(),actions=[...found.values()].sort((a,b)=>a.tab.localeCompare(b.tab));
  if(!process.env.SAMPLE)return actions;
  for(const action of actions){
    const site=action.ref.split(/\/(?:button|select|input|summary|b|form|tr|th|div|span)#/)[0];
    const wires=[...new Set(action.calls.map(family))].sort();
    const key=[action.tab,process.env.SAMPLE==='2'?'':site,...wires].join(' ');
    if(!groups.has(key))groups.set(key,{...action,similar:[]});
    else groups.get(key).similar.push(action.ref);
  }
  const order=['technicals','seasonality','analogs','vol','hybrid','movers','asiaflows','attention','voices','positioning','cftc','youtube','grok','themes','search'];
  const rank=t=>order.includes(t)?order.indexOf(t):order.length;
  return [...groups.values()].sort((a,b)=>!repeat?0:rank(a.tab)-rank(b.tab));
}
function status(before){
  const root=document.querySelector('dialog[open]')||document.querySelector('#searchBox:not([hidden])')||document.querySelector('main');
  const lines=root.innerText.split('\n').map(t=>t.trim()).filter(Boolean);
  if(before){window.c53previous=new Set(lines);return}
  const added=lines.filter(t=>!window.c53previous.has(t));
  const warning=/does not|retry|again|can.t|unavailable|not (available|found|loaded)|could not|failed|no (?:data|history)|offline|problem|error|HTTP [45]|JSON|unexpected token|missing|timeout/i;
  const machine=/SyntaxError|Unexpected (?:end|token)|in JSON|error\w*:|HTTP [45]|Failed to fetch/i;
  const loading=added.some(t=>/\b(?:loading|fetching|checking|looking up|preparing)\b.{0,70}…/i.test(t));
  const retry=[...root.querySelectorAll('button')].some(x=>x.getClientRects().length&&/retry|try again/i.test(x.innerText));
  return {loading,retry,technical:added.some(t=>machine.test(t)),message:(added.find(t=>warning.test(t))||'').slice(0,140),
    changed:!!added.length,blank:!lines.length};
}
async function replay(browser,width,mode){
  const stamp=(process.env.RUN||'reads')+'-'+width+'-',rows={};
  let expected=null;
  const app=await open(browser,width,{start:'health',annotate,init,clock:repeat||mode==='hold',fault:fn=>expected?.has(repeat?family(fn):fn)?mode:''});
  const {p,calls,errors,held}=app;
  const run=ref=>p.evaluate(inspect,{ref,action:'run'}).then(r=>r&&!Array.isArray(r)&&typeof r==='object'?r:null);
  async function close(){
    for(let i=0;i<3&&await p.locator('dialog[open],#searchBox:visible').count();i++){
      await p.keyboard.press('Escape');await app.settle(55);
    }
  }
  async function visit(tab){
    await close();
    const target=p.locator('[data-tab="'+tab+'"]');
    if(!await target.isVisible()){
      const group=await target.evaluate(e=>e.closest('.subtabs')?.id);
      if(group){
        const id=group==='sourceTabs'?'sources':group.replace('Tabs','');
        await p.locator('[data-group="'+id+'"]').evaluate(e=>e.click());
        await app.settle(80);
      }
    }
    await target.evaluate(e=>e.click());await app.settle(105);
    await p.evaluate(inspect,{action:'cache'});
  }
  try{
    await p.waitForSelector('.close-health');
    let current='';
    const variants=repeat?failures.filter(m=>new RegExp(process.env.ONLY||'.').test(m+'-'+width)):[mode];
    for(const action of requests(width)){
      const {tab,ref,step}=action;
      if(process.env.TABS&&!new RegExp('^('+process.env.TABS+')$').test(tab))continue;
      // In batch mode keep the parent page alive and repeat that action under each failure.
      // If an action disappears, reopen it from the healthy tab. Never score a cache hit.
      for(const test of variants){
        mode=test;
        let row={tab,ref,step,similar:action.similar,byWire:process.env.SAMPLE==='2'};
        try{
          if(current!==tab){await visit(tab);current=tab}
          const visible=async()=>!Array.isArray(await p.evaluate(inspect,{ref,action:'focus'}));
          if(ref.includes('search.js:')&&!await p.locator('#searchBox').isVisible()){
            await p.locator('#searchBtn').evaluate(b=>b.click());await app.settle(120);
            await p.fill('#searchBox input','demo');await p.keyboard.press('Enter');await app.settle(150);
          }else if(!await visible()){
            await visit(tab);
            if(!await visible())for(const key of action.path.slice(0,14)){
              if(key!==ref&&await run(key))await app.settle(85);
              if(await visible())break;
            }
          }
          const start=calls.length,err=errors.length;
          await p.evaluate(status,true);
          expected=new Set(repeat?action.calls.map(family):action.calls);
          const clicked=await run(ref);
          if(clicked){
            await app.settle(120);
            if(mode==='hold'&&held.length){await p.clock.fastForward(31000);await app.settle(115)}
            const shot=await p.evaluate(status,false);
            if(shot.loading&&mode!=='hold'){await app.settle(270);Object.assign(shot,await p.evaluate(status,false))}
            row={...row,...clicked,...shot,errors:errors.slice(err),
              injected:calls.slice(start).filter(c=>c.effect===mode).map(c=>c.fn)};
          }
        }catch(e){row.failure=e.message.slice(0,110)}
        expected=null;
        if(held.length){for(const r of held.splice(0))await r.abort('timedout').catch(()=>{});await app.settle(70)}
        (rows[mode]??=[]).push(row);save(stamp+mode+'.json',rows[mode]);
        console.log(stamp+mode,tab,step,row.injected?.length||0,row.loading?'busy':'',row.failure||'');
        await close();
        if(repeat&&!row.injected?.length)break;
      }
    }
  }finally{await app.close()}
}
(async()=>{
  const b=await browse();
  try{for(const mode of repeat?['']:failures)for(const width of (process.env.WIDE?[1280,390]:[390,1280])){
    if(repeat||new RegExp(process.env.ONLY||'.').test(mode+'-'+width))await replay(b,width,mode);
  }}finally{await b.close()}
})()
