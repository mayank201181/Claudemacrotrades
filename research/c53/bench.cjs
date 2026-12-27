// node bench.cjs SCRATCH CHECKOUT [390|1280] [runs] [comma-separated tabs, or "load"]
// stdout is JSON lines, one row per trial. Use the data and two fonts described in speed.md.
const {chromium} = require('playwright'), {serve} = require('./local.cjs');
const path=require('node:path'),fs=require('node:fs');
const [cache,root,width='390',runs='5',subset='']=process.argv.slice(2);
const tabs=[...fs.readFileSync(path.resolve(root,'site/index.html'),'utf8')
  .matchAll(/<button data-tab="([^"]+)"/g)].map(x=>x[1]);
const phone=width==='390', want=t=>!subset||subset.split(',').includes(t);
function instrument(){
  performance.setResourceTimingBufferSize(3000);
  window.phase = (tab,zero=performance.now())=>{
    const out=window.measure={tab,zero,first:0,changed:0};
    const host=['load','themes','youtube','podcast','substack','deepdive'].includes(tab)?'#feedBody':
      ['olderpages','comparison'].includes(tab)?'#themesBody':tab==='trades'?'#analytics, #tradesBody':'#scoresBody';
    out.host=host;
    window.changes?.disconnect();
    window.changes=new MutationObserver(records=>{
      if(!records.some(r=>r.target.closest?.(host) ||
        r.type==='characterData' && r.target.parentElement?.closest(host)))return;
      if(out.queued)return;
      out.queued=true;
      requestAnimationFrame(()=>{
        out.queued=false;
        if(tab==='load'&&!document.querySelector('#feedBody .sixty .rich'))return;
        if(tab==='seasonality'&&!document.querySelector('#ssBody tbody tr'))return;
        if(['hybrid','vol','analogs'].includes(tab)&&!document.querySelector('#scoresBody tbody'))return;
        if(tab==='attention'&&!document.querySelector('#scoresBody .nd-built'))return;
        const txt=[...document.querySelectorAll(host)].map(x=>x.innerText.trim()).join(' ').trim();
        if(!txt||/^(?:loading|reading|checking|fetching|please wait|opening)[^ \n]*(?: [^\n]*)?$/i.test(txt))return;
        out.changed=performance.now()-zero;
        requestAnimationFrame(()=>{out.last=performance.now()-zero;if(!out.first)out.first=out.last});
      });
    });
    changes.observe(document,{childList:true,characterData:true,subtree:true});
  };
  phase('load',0);
}
const delay=ms=>new Promise(r=>setTimeout(r,ms));
const metrics=async c=>Object.fromEntries((await c.send('Performance.getMetrics')).metrics.map(m=>[m.name,m.value]));
async function series(browser,lab,run){
  const ctx=await browser.newContext({viewport:{width:+width,height:phone?844:900},isMobile:phone,
    hasTouch:phone,timezoneId:'Asia/Singapore',serviceWorkers:'block'});
  await ctx.addInitScript(instrument);
  const page=await ctx.newPage(), c=await ctx.newCDPSession(page);
  const pending=new Set(), errors=[], tasks=[], threads=new Set(), rows=[];
  let last=0, log=[], observed=[];
  page.on('pageerror',e=>errors.push(e.message.slice(0,100)));
  page.on('request',r=>{pending.add(r);last=Date.now();log.push(new URL(r.url()).pathname)});
  function end(r){pending.delete(r);last=Date.now()}
  page.on('requestfinished',end); page.on('requestfailed',end);
  page.on('response',r=>{if(r.status()>=400)errors.push(r.status()+' '+new URL(r.url()).pathname)});
  await c.send('Performance.enable');await c.send('Network.enable');
  if(phone && !process.env.SMOKE){
    await c.send('Emulation.setCPUThrottlingRate',{rate:4});
    await c.send('Network.emulateNetworkConditions',{offline:false,latency:150,
      downloadThroughput:1250000,uploadThroughput:1250000,connectionType:'cellular4g'});
  }
  c.on('Tracing.dataCollected',({value})=>{
    for(const t of value){
      if(t.name==='thread_name'&&t.args.name==='CrRendererMain')threads.add(t.pid+':'+t.tid);
      if(t.ph==='X' && /^(?:RunTask|ThreadControllerImpl::RunTask)$/.test(t.name))
        tasks.push([t.ts/1e6,t.dur/1000,t.pid+':'+t.tid,t.name]);
    }
  });
  await c.send('Tracing.start',{categories:'-*,toplevel,disabled-by-default-devtools.timeline',transferMode:'ReportEvents'});
  async function sample(tab,warm){
    const load=tab==='load', started=Date.now();
    errors.length=0;log=[];last=started;
    const counters=lab.counters(),before=await metrics(c);
    if(load) {
      if(warm)await page.evaluate(()=>{localStorage.setItem('tab','themes')});
      await page.goto(lab.origin+'/',{waitUntil:'domcontentloaded',timeout:90000});
    } else {
      await page.evaluate(t=>{
        const b=document.querySelector('button[data-tab="'+t+'"]');
        if(!b||b.hidden)throw Error('Missing tab '+t);
        phase(t);
        const nav=b.closest('.subtabs');
        if(nav && nav.hidden){
          const group={sourceTabs:'sources',analyticsTabs:'analytics',researchTabs:'research'}[nav.id];
          localStorage.setItem(group==='sources'?'sourceTab':group+'Tab',t);
          document.querySelector('[data-group="'+group+'"]').click();
        }else b.click();
        if(!b.classList.contains('active'))throw Error('Inactive '+t);
      },tab);
    }
    while(Date.now()-started<65000){
      if(!pending.size && Date.now()-last>160){
        const valid=await page.evaluate(()=>!!window.measure?.first);
        if(!pending.size && Date.now()-last>200 && (valid || Date.now()-last>30000))break;
      }
      await delay(55);
    }
    const after=await metrics(c),received=lab.counters();
    const m=await page.evaluate(()=>{
      const {first,zero,changed,host}=measure;
      const src=performance.getEntriesByType('navigation').concat(performance.getEntriesByType('resource'))
        .filter(r=>r.startTime>=zero && r.name.startsWith(location.origin));
      const sum=k=>src.reduce((x,r)=>x+r[k],0);
      const msg=[...document.querySelectorAll(host)].map(x=>x.innerText.trim()).join(' ').trim();
      return {first,changed,final:measure.last,resources:src.length,hits:src.filter(r=>r.transferSize===0).length,
        estimate:sum('transferSize'),decoded:sum('decodedBodySize'),encoded:sum('encodedBodySize'),
        end:Math.max(0,...src.map(r=>r.responseEnd-zero)),length:msg.length,
        fcp:performance.getEntriesByName('first-contentful-paint')[0]?.startTime,
        flagged:/^(could not|loading|unable|no connection|failed|unavailable)|try again|index unavailable/i.test(msg.slice(0,140)),
        diagnostic:msg.slice(0,70),protocol:performance.getEntriesByType('navigation')[0].nextHopProtocol};
    });
    if(process.env.DIAG)console.error(tab,m.diagnostic.replaceAll('\n',' '),Math.round(m.first),log.filter(x=>x.includes('.json')),errors);
    delete m.diagnostic;
    for(const key in counters)m[key]=received[key]-counters[key];
    if(!load)delete m.fcp;
    if(want(tab))rows.push({...m,tab,width:+width,run,warm,paths:log,errors:[...errors],
      pending:pending.size,from:before.Timestamp,to:after.Timestamp,
      task:(after.TaskDuration-(load?0:before.TaskDuration))*1000});
  }
  try{
    for(const warm of [false,true]){
      await sample('load',warm);
      const chosen=tabs.filter(want);
      for(const t of chosen.filter(t=>t!=='themes'))await sample(t,warm);
      if(chosen.includes('themes'))await sample('themes',warm);
    }
    const done=new Promise(r=>c.once('Tracing.tracingComplete',r));
    await c.send('Tracing.end');await done;
    for(const r of rows){
      const spans=tasks.filter(t=>threads.has(t[2]) && t[0]>=r.from && t[0]<r.to);
      r.longest=Math.max(0,...spans.map(t=>t[1]));r.events=spans.length;
      if(!r.first||!r.events||r.errors.length||r.pending||r.flagged)console.error('Inspect',r.tab,r.warm,r.first,r.events,r.errors,r.pending,r.flagged);
      console.log(JSON.stringify(r));
    }
  }finally{await ctx.close()}
}
async function sweep(i){
  const lab=await serve(path.resolve(root),path.resolve(cache));
  const browser=await chromium.launch({executablePath:process.env.CHROMIUM||'/usr/bin/chromium',
    args:['--ignore-certificate-errors-spki-list='+lab.pin,'--disable-background-networking','--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1']});
  try{
    console.error(browser.version(),tabs.length+' tabs');
    await series(browser,lab,i);
  }finally{
    console.error('Missing assets', [...lab.missing]);
    await browser.close();lab.server.close();
  }
}
(async()=>{
  for(let i=1;i<=+runs;i++)await sweep(i + Number(process.env.FIRST_RUN||1)-1);
})().catch(e=>{console.error(e);process.exitCode=1});
