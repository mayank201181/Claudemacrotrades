// node speed_review.cjs LOCAL_CJS FIXTURE_DIR STOCK_CHECKOUT [SETS=5] [CASES=123]
// FIXTURE_DIR contains data/, fonts, the local client and v1/site, v2/site, v3/site.
// A separately labelled v3b/site takes priority over the original v3/site if both exist.
// Use CHROMIUM_PATH to select a system browser. The common server supplies a local TLS
// pin so Chromium stores ordinary HTTP responses. No browser route interception here.
// Time navigation for case 3 and the Analytics click for cases 1 and 2. The second
// animation frame is a paint proxy. A rendered table can still be below the fold.
// The News and Seasonality fixtures must be the same for every arm of a pair.
'use strict';
const assert = require('node:assert/strict');
const {chromium} = require('playwright');
const path = require('node:path');
const fs = require('node:fs');
assert(process.argv[4], 'Expected local.cjs, fixture directory and stock checkout');
const {serve} = require(path.resolve(process.argv[2]));
const lab = path.resolve(process.argv[3]);
const stock = path.resolve(process.argv[4]);
const sets = Number(process.argv[5] || 5);
function hostUse() {
  try {return Number(fs.readFileSync('/sys/fs/cgroup/cpu.stat','utf8').match(/usage_usec (\d+)/)[1]);}
  catch{return null;}
}
function delta(begin,end) {
  return Object.fromEntries(['requests','bodyBytes','wire'].map(k=>[k,end[k]-begin[k]]));
}
const subset = (process.argv[6] || '123').split('').map(Number);
assert(Number.isInteger(sets) && sets>0 && subset.length>0);
assert(subset.every(i=>[1,2,3].includes(i)) && new Set(subset).size===subset.length);
const print = row => console.log(JSON.stringify({...row, stamp:new Date().toISOString()}));
function installMarks() {
  function firstPaint(kind) {
    return new Promise((resolve,reject)=>{
      const t0 = kind === 'news' ? 0 : performance.now();
      const timeout = setTimeout(()=>reject(new Error(kind + ' not rendered')),120000);
      const observer = new MutationObserver(probe);
      let waiting = false;
      function probe() {
        if (waiting) return;
        const item = document.querySelector(kind === 'news' ? '#feedBody':'#ssBody tbody');
        if (!item || (kind === 'news' ? !item.textContent.includes('Fictional blue square') :
             !(item.rows?.length && item.querySelector('td')))) return;
        waiting = true;
        const dom = performance.now()-t0;
        requestAnimationFrame(()=>{
          const rect = item.getBoundingClientRect();
          if (!item.isConnected || !(rect.width > 0 && rect.height > 0) || getComputedStyle(item).visibility !== 'visible') {
            waiting=false;
            return probe();
          }
          observer.disconnect();
          const frame = performance.now() - t0;
          requestAnimationFrame(()=>{
            const paint = performance.now() - t0;
            clearTimeout(timeout);
            resolve({dom,frame,paint,rows:item.rows?.length||0,y:Math.round(rect.y),width:Math.round(rect.width),
                     bodyY:Math.round(document.querySelector(kind==="news"?"#feedBody":"#ssBody").getBoundingClientRect().y),
                     vph:innerHeight,vpw:innerWidth,dpr:devicePixelRatio});
          });
        });
      }
      observer.observe(document,{childList:true,subtree:true});
      probe();
      if(kind==='seasonality') document.querySelector('#mainTabs [data-group=analytics]').click();
    });
  }
  window.__firstNews=firstPaint('news');
  window.__firstTable=()=>{localStorage.analyticsTab='seasonality';return firstPaint('seasonality')};
}
async function createServer(code) {
  const base = code===0 ? stock : path.join(lab, code===3 && fs.existsSync(path.join(lab,'v3b/site/app.js')) ? 'v3b':'v'+code);
  const instance = await serve(base,lab);
  const seen=[];
  instance.server.on('stream',(s,h)=>{
    const item = {p:h[':path'].split('?')[0],conditional:!!h['if-none-match']};
    seen.push(item);
    s.on('close',()=>{item.status=s.sentHeaders?.[':status'];item.zipped=s.sentHeaders?.['content-encoding']==='gzip';});
  });
  assert(instance.pin,'Expected the local fixture TLS pin');
  return {...instance,seen};
}
async function measure(browser,instance,kind,variant,set,attempt) {
  const began=Date.now(), initialUse=hostUse();
  const {seen,origin} = instance;
  const context=await browser.newContext({viewport:{width:390,height:844},deviceScaleFactor:1,isMobile:true,
    hasTouch:true,timezoneId:'Asia/Singapore',serviceWorkers:'block'});
  await context.addInitScript(installMarks);
  const page=await context.newPage();
  const errors=[];
  page.on('pageerror',e=>errors.push(e.message.slice(0,120)));
  const remote=[];
  page.on('request',r=>{if(!r.url().startsWith(origin) && /^https?:/.test(r.url())) remote.push(new URL(r.url()).origin)});
  const cdp=await context.newCDPSession(page);
  await cdp.send('Network.enable');
  await cdp.send('Network.setCacheDisabled',{cacheDisabled:false});
  await cdp.send('Network.emulateNetworkConditions',{offline:false,latency:150,
          downloadThroughput:1250000,uploadThroughput:1250000,connectionType:'cellular4g'});
  await cdp.send('Emulation.setCPUThrottlingRate',{rate:4});
  const cachedIds=new Set(), requests=new Map(), pending=new Set(), insecure=[];
  cdp.on('Network.requestWillBeSent',x=>{
    requests.set(x.requestId,new URL(x.request.url).pathname);
    pending.add(x.requestId);
  });
  cdp.on('Network.loadingFinished',x=>pending.delete(x.requestId));
  cdp.on('Network.loadingFailed',x=>pending.delete(x.requestId));
  cdp.on('Network.requestServedFromCache',x=>cachedIds.add(x.requestId));
  cdp.on('Network.responseReceived',x=>{if(x.response.fromDiskCache)cachedIds.add(x.requestId); if(x.response.securityState!=='secure')insecure.push(requests.get(x.requestId))});
  const rounds=[];
  try {
    for (const heat of kind===2 ? ['cold','warm'] : ['cold']) {
      if (heat==='warm') await page.evaluate(()=>{localStorage.tab='themes'});
      const before=seen.length, preNav=instance.counters();
      cachedIds.clear();
      await page.goto(origin+'/',{waitUntil:'domcontentloaded',timeout:120000});
      const news=await page.evaluate(()=>window.__firstNews);
      news.cost=delta(preNav,instance.counters());
      assert.deepEqual([news.vpw,news.vph,news.dpr],[390,844,1]);
      const feeds=seen.slice(before).filter(r=>r.p==='/rest/v1/rpc/dash_feed_index').length;
      assert.equal(feeds,variant===3 ? 1:2);
      let table=null,details=[];
      if(kind!==3) {
        await page.waitForTimeout(250);
        const start=seen.length, preClick=instance.counters();
        table=await page.evaluate(()=>window.__firstTable());
        table.cost=delta(preClick,instance.counters());
        details=seen.slice(start).filter(r=>r.p.includes('/snap/')).map(r=>r.p.split('/').pop()+':'+r.status);
        assert(table.rows>0);
        const served=seen.slice(start).filter(r=>r.p.includes('/snap/seasonality-data/'));
        for (const r of served) if(r.status===200) assert(r.zipped,r.p);
        assert.equal(served.some(r=>r.p.endsWith('upcoming.json')),variant!==1 && !(variant===2 && heat==='warm'));
        if(heat==='cold') assert(served.some(r=>r.p.endsWith('screen.json') && r.status===200));
        if(heat==='warm') {
          const verified=served.filter(x=>/(upcoming|screen)\.json$/.test(x.p));
          assert.equal(verified.length,variant===2?0:2);
          for(const r of verified) assert(r.conditional && r.status===304);
        }
      }
      const cache=[...cachedIds].map(id=>requests.get(id)).filter(p=>p?.includes('/snap/')).map(p=>p.split('/').pop());
      if(heat==='warm' && variant===2) assert(cache.includes('screen.json') && cache.includes('upcoming.json'));
      rounds.push({heat,news,feeds,table,details,cache});
    }
    assert.equal(remote.length,0);
    assert.deepEqual(insecure,[]);
    assert.equal(errors.length,0,errors.join(','));
    assert.equal(instance.missing.size,0,[...instance.missing].join(','));
    const result=kind===3 ? rounds.at(-1).news : rounds.at(-1).table;
    const wall=Date.now()-began;
    const cores=initialUse?Number(((hostUse()-initialUse)/1000/wall).toFixed(3)):null;
    print({set,kind,variant,attempt,rounds,ms:result.paint,wall,cores});
  } catch(error) {
    const state=await page.evaluate(()=>({readyState:document.readyState,feedLength:document.querySelector('#feedBody')?.textContent?.length,tableRows:document.querySelector('#ssBody tbody')?.rows?.length})).catch(()=>null);
    // Preserve every timeout in the result. Retry a navigation once in a new context.
    // Render failures, bad fixture data and assertion failures stop the run.
    const retry=attempt===1 && error.name==='TimeoutError' && error.message.includes('page.goto') &&
      !errors.length && !instance.missing.size && !remote.length;
    print({set,kind,variant,attempt,retry,error:String(error),errors,missing:[...instance.missing],
      remote,rounds,state,seen:seen.slice(-11),pending:[...pending].map(k=>requests.get(k))});
    if(retry) return 'retry';
    throw error;
  } finally {await context.close()}
}
async function run() {
  const instances=new Map();
  let browser;
  try {
    for (const code of [0,...subset]) instances.set(code,await createServer(code));
    const pins=Array.from(instances.values(),s=>s.pin);
    browser=await chromium.launch({executablePath:process.env.CHROMIUM_PATH || process.env.CHROMIUM || '/usr/bin/chromium',
      args:['--ignore-certificate-errors-spki-list='+pins.join(','),'--disable-background-networking','--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1']});
    print({browser:browser.version(),sets,subset});
    for (let set=1;set<=sets;set++) {
      const order = subset.map((_,i)=>subset[(set-1+i)%subset.length]);
      for(const kind of order) {
        for(const variant of (set+kind)%2 ? [kind,0] : [0,kind]) {
          const a=[browser,instances.get(variant),kind,variant,set];
          if (await measure(...a,1)==='retry') await measure(...a,2);
        }
      }
    }
  } finally {
    await browser?.close();
    for(const x of instances.values()) x.server.close();
  }
}
run().catch(e=>{console.error(e);process.exitCode=1});
