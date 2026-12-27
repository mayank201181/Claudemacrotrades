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
    if(process.env.REFRESH&&width===1280){
      // Verify late cache additions through the actual picker. Count only the file
      // served, not a second success for the row gesture that originally requested it.
      const walk=JSON.parse(fs.readFileSync(path.join(out,'follow-1280-ok.json')));
      const late=[...new Set(walk.miss)].filter(f=>/^technicals-data\/indicator-assets\/[\w.-]+\.json$/.test(f));
      const confirmed=[];
      if(late.length)await visit('technicals');
      for(const name of late){
        const start=calls.length;
        const picker=p.locator('main select[data-picker]:visible').first();
        try{await picker.selectOption(path.basename(name,'.json'),{timeout:12000})}
        catch(e){console.warn('Picker did not resolve',e.name);continue}
        await app.settle(260);
        if(!app.miss.includes(name)&&calls.slice(start).some(c=>c.fn===name&&c.effect==='ok'))confirmed.push(name);
      }
      save('picker-check.json',confirmed);
    }
    let current='';
    const variants=repeat?failures.filter(m=>new RegExp(process.env.ONLY||'.').test(m+'-'+width)):[mode];
    for(const action of requests(width)){
      const {tab,ref,step}=action;
      const layout=process.env.REFRESH&&ref.includes('app.js:1220:')&&step.match(/^\[data-(layout=\w+)\]$/)?.[1];
      if(process.env.REFRESH&&!ref.includes('trend.js:828:')&&!layout)continue;
      if(process.env.TABS&&!new RegExp('^('+process.env.TABS+')$').test(tab))continue;
      // In batch mode keep the parent page alive and repeat that action under each failure.
      // If an action disappears, reopen it from the healthy tab. Never score a cache hit.
      for(const test of variants){
        mode=test;
        if(layout&&['details','targeted'].some(pass=>{
          const file=path.join(out,pass+'-'+width+'-'+mode+'.json');
          return fs.existsSync(file)&&JSON.parse(fs.readFileSync(file)).some(
            e=>e.area===tab&&e.choice===layout&&e.injected?.length);
        }))continue;
        let row={tab,ref,step,similar:action.similar,byWire:process.env.SAMPLE==='2'};
        try{
          if(current!==tab){await visit(tab);current=tab}
          if(layout){
            // Select a fresh version if the earlier gesture hit an already cached page.
            for(const model of ['carbon','opus']){
              await p.locator('[data-model='+model+']:visible').first().click({timeout:5000});
              await app.settle(280);
            }
            await p.evaluate(inspect,{action:'cache'});
          }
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
        if(repeat&&!layout&&!row.injected?.length)break;
      }
    }
  }finally{await app.close()}
}
// Fresh pages for selectors whose second use can close a detail or hit the first result's cache.
// These recipes use the stock markup and inject only the named request after the gesture.
async function detail(browser,width,mode){
  const stamp=(process.env.TARGETED?'targeted-':'details-')+width+'-'+mode, rows=[];
  let fail=null;
  const app=await open(browser,width,{start:'health',bundle:true,clock:mode==='hold',searchTab:true,
    fault:f=>fail?.test(f)?mode:''});
  const {p,calls,held,errors}=app;
  const active=async(css,change=false)=>{
    const click=()=>p.evaluate(({css,change})=>{
      const el=[...document.querySelectorAll(css)].find(x=>!x.disabled&&x.getClientRects().length);
      if(!el)return false;
      el.focus({preventScroll:true});
      if(change){
        el.selectedIndex=(el.selectedIndex+1)%el.options.length;
        el.dispatchEvent(new Event('change',{bubbles:true}));
      }else el.click();
      return true;
    },{css,change});
    if(!await click()){
      await app.settle(270);
      if(!await click())return false;
    }
    await app.settle(85);
    return true;
  };
  const close=async()=>{
    if(await p.locator('dialog[open],#searchBox:visible').count()){
      await p.keyboard.press('Escape');await app.settle(100);
    }
  };
  let current='';
  const visit=async tab=>{
    if(tab===current)return;
    await close();
    const target='[data-tab="'+tab+'"]';
    const group=await p.evaluate(s=>{const b=document.querySelector(s);return b?.getClientRects().length?'':b?.closest('.subtabs')?.id},target);
    if(group)await active('[data-group="'+(group==='sourceTabs'?'sources':group.replace('Tabs',''))+'"]');
    await active(target); current=tab;
    await app.settle(110);
  };
  // Enter these before any other tab has primed their caches. In particular the
  // seasonal text and an opened card can ask for the same edition.
  const definitions=process.env.TARGETED?[
    ['trades','app.js:2209:1','','#tradesBody tr.click[data-id]',/^dash_digest$/,['[data-v=list]']],
    ['themes','app.js:1220:1','layout=max','[data-layout=max]',/^dash_theme_page$/,['[data-model=carbon]','[data-model=opus]']],
    ['themes','app.js:1220:1','layout=old','[data-layout=old]',/^dash_digest$/,['[data-model=carbon]','[data-model=opus]']],
    ['seasonality','app.js:1446:1','cm=model cmv=gemini','[data-cm=model][data-cmv=gemini]',/^dash_digest$/,['.ss-views [data-view=commentary]']],
    ['technicals','technicals.js:164:1','','[data-chart]',/^api\/technicals\/candles$/],
    ['technicals','technicals.js:627:1','','tr[data-row]',/^(technicals-data\/indicator-assets\/|api\/technicals\/candles)/],
    ['podcast','app.js:987:1','src=antigravity','[data-src=antigravity]',/^dash_source_list$/],
  ]:[
    ['voices','app.js:2803:1','','tr[data-voice]',/^dash_voice$/],
    ['voices','app.js:2849:2','s=live','#vscopeSeg [data-s=live]',/^dash_voices$/],
    ['positioning','positioning.js:164:1','','tr[data-series]',/^dash_positioning_series$/],
    ['positioning','positioning.js:391:1','','#posRefresh',/^dash_positioning$/],
    ['cftc','cftc.js:423:1','','tr.click[data-id]',/^cftc-data\/hist\.json$/],
    ['cftc','cftc.js:415:1','','#cfRefresh',/^cftc-data[\/]/],
    ['countries','countries.js:363:1','','.cty-row:not(.cty-txt)',/^countries-data\/hist\//],
    ['trend','trend.js:554:1','','.tg-row',/^technicals-data\/indicators\.json$/],
    ['hybrid','hybrid.js:323:1','','tr[data-evrow]',/^hybrid-data\/evolving\//],
    ['hybrid','hybrid.js:64:1','key=imShow','select[data-key=imShow]',/^hybrid-data\/implied\//,['[data-view=implied]']],
    ['attention','nextdays-history.js:380:1','','.nd-release .nd-link',/^api\/history\/read$/,['.nd-fold summary','.nd-link']],
    ['asiaflows','asiaflows-history.js:46:1','Event date','.asf-dates tbody th button',/^api\/history\/read$/,['.asf-cell']],
    ['altdata','altdata.js:429:1','','#altRefresh',/^alt-data[\/]/],
    ['drivers','drivers.js:405:1','','#dvRefresh',/^drivers-data[\/]/],
    ['history','history.js:971:1','','[data-table=DEMOA]',/^api\/history\/read$/],
    ['analogs','analogs.js:378:1','','[data-case]',/^analogs-data\/cases\.json$/],
    ['analogs','analogs.js:637:2','action=retry','.ag-tools [data-action=retry]',/^analogs-data\/index\.json$/],
    ['seasonality','seasonality.js:687:1','view=commentary','[data-view=commentary]',/^dash_digest$/],
    ['seasonality','seasonality.js:144:1','ssRefresh=','[data-ss-refresh]',/^seasonality-data[\/]/],
    ['comparison','index.html:132:1','','#prevDay',/^dash_edition_compare$/],
    ['trades','index.html:76:1','model=fable','[data-model=fable]',/^dash_trades$/],
    ['technicals','technicals.js:288:1','picker=','select[data-picker]',/^technicals-data\/indicator-assets[\/]/],
    ...['youtube','podcast','substack','themes','grok','olderpages','questions'].map(tab=>
      [tab,'index.html:143:1','','#feedPrev',/^dash_feed$/,tab==='grok'?['[data-report]']:
       ['olderpages','questions'].includes(tab)?['[data-model=gemini]']:[]]),
    ['olderpages','index.html:132:1','','#prevDay',/^dash_digest$/,['[data-model=fable]']],
    ['themes','app.js:1220:1','layout=max','[data-layout=max]',/^dash_theme_page$/,['[data-model=opus]']],
    ['themes','app.js:1220:1','layout=old','[data-layout=old]',/^dash_digest$/],
    ['search','search.js:194:1','in=all','#searchBox [data-in=all]',/^dash_(feed|source_list|source_lists)$/,['#searchBtn']]
  ];
  try{
    await p.waitForSelector('.close-health');
    for(const [area,source,choice,css,match,steps=[]] of definitions){
      if(process.env.TABS&&!new RegExp('^('+process.env.TABS+')$').test(area))continue;
      if(process.env.TARGETED){
        if((area==='podcast'||source==='technicals.js:164:1')&&mode!=='hold')continue;
        if(area==='seasonality'&&!['hold','bad'].includes(mode))continue;
      }
      const row={area,source,choice};
      try{
        await visit(area==='search'?'health':area);
        if(process.env.TARGETED){
          if(source==='technicals.js:627:1')await close();
          await app.settle(140);
        }
        for(const step of steps)await active(step);
        if(['attention','asiaflows'].includes(area))await app.settle(490);
        await p.evaluate(status,true);
        const n=calls.length,e=errors.length;
        fail=match;
        if(await active(css,css.startsWith('select'))){
          await app.settle(140);
          if(held.length){await p.clock.fastForward(31000);await app.settle(190)}
          Object.assign(row,await p.evaluate(status,false));
          if(row.loading&&mode!=='hold'){await app.settle(320);Object.assign(row,await p.evaluate(status,false))}
          row.injected=calls.slice(n).filter(q=>q.effect===mode).map(q=>q.fn);
          row.errors=errors.slice(e);
        }
      }catch(e){row.failure=e.message.slice(0,100)}
      fail=null;
      if(held.length){for(const r of held.splice(0))await r.abort('timedout').catch(()=>{});await app.settle(90)}
      rows.push(row);save(stamp+'.json',rows);
      console.log(stamp,area,source,row.injected?.length||0,row.loading?'busy':'',row.failure||'');
    }
  }finally{await app.close()}
}

(async()=>{
  const b=await browse();
  try{for(const mode of repeat?['']:process.env.TARGETED?[...failures].reverse():failures)for(const width of (process.env.WIDE?[1280,390]:[390,1280])){
    if(repeat||new RegExp(process.env.ONLY||'.').test(mode+'-'+width)){
      await (process.env.DETAIL?detail:replay)(b,width,mode);
    }
  }}finally{await b.close()}
})()
