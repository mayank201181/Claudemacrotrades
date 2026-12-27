// node paired.cjs SCRATCH [5] [before,v1,v2,v3b]
// One independent change per scratch site, five paired repetitions. Rows are JSON.
const {serve}=require('./local.cjs');
const {chromium}=require('playwright');
const assert=require('node:assert/strict');
const path=require('node:path');
const [dir,n='5',tags='before,v1,v2,v3b']=process.argv.slice(2);
const work=path.resolve(dir);
function ready() {
  window.mark=(selector,origin=performance.now())=>{
    const output=window.ready={};
    const observer=new MutationObserver(()=>{
      if(!document.querySelector(selector))return;
      observer.disconnect();
      requestAnimationFrame(()=>requestAnimationFrame(()=>{
        const el=document.querySelector(selector);
        if(!el||!el.getClientRects().length)return;
        output.ms=performance.now()-origin;
        output.top=el.getBoundingClientRect().y;
        output.rows=document.querySelectorAll(selector).length;
      }));
    });
    observer.observe(document,{childList:true,subtree:true});
  };
  mark('#feedBody .sixty .rich',0);
}
async function trial(browser,lab,run,key){
  const ctx=await browser.newContext({viewport:{width:390,height:844},hasTouch:true,
      isMobile:true,timezoneId:'Asia/Singapore',serviceWorkers:'block'});
  try{
    await ctx.addInitScript(ready);
    const page=await ctx.newPage();
    const c=await ctx.newCDPSession(page);
    await c.send('Network.enable');
    await c.send('Emulation.setCPUThrottlingRate',{rate:4});
    await c.send('Network.emulateNetworkConditions',{offline:false,latency:150,
      downloadThroughput:1250000,uploadThroughput:1250000,connectionType:'cellular4g'});
    const events=[],errors=[];
    page.on('pageerror',e=>errors.push(e.name));
    page.on('response',r=>{if(r.status()>=400)errors.push(r.status())});
    lab.log=events;
    const first=async (tab,warm,from)=>{
      await page.waitForFunction(()=>window.ready?.ms,null,{timeout:90000});
      const row=await page.evaluate(()=>window.ready);
      const requests=events.slice(from);
      assert.deepEqual(errors,[]);
      if(tab==='seasonality'){
        assert.ok(row.rows>0);
        const cached=key==='v2'&&warm;
        assert.equal(requests.some(v=>v.endsWith('/screen.json')),!cached);
        assert.equal(requests.some(v=>v.endsWith('/upcoming.json')),!cached&&key!=='v1');
      }else assert.equal(requests.filter(v=>v.endsWith('/dash_feed_index')).length,key==='v3b'?1:2);
      console.log(JSON.stringify({run,key,warm,tab,...row,requests}));
    };
    for(const warm of key==='before'||key==='v2'?[false,true]:[false]){
      if(warm)await page.evaluate(()=>localStorage.setItem('tab','themes'));
      let start=events.length;
      await page.goto(lab.origin+'/',{waitUntil:'domcontentloaded',timeout:90000});
      await first('load',warm,start);
      if(key==='v3b')break;
      start=events.length;
      await page.evaluate(()=>{
        localStorage.setItem('analyticsTab','seasonality');
        mark('#ssBody tbody tr');
        document.querySelector('[data-group="analytics"]').click();
        if(!document.querySelector('[data-tab="seasonality"].active'))throw Error('Inactive tab');
      });
      await first('seasonality',warm,start);
    }
    assert.equal(lab.missing.size,0);
  }finally{await ctx.close()}
}
(async()=>{
  const keys=tags.split(','),labs={};
  for(const k of keys){
    const lab=labs[k]=await serve(path.join(work,k),work);
    lab.server.on('stream',(s,h)=>lab.log?.push(h[':path'].split('?')[0]));
  }
  let browser;
  try{
    browser=await chromium.launch({executablePath:process.env.CHROMIUM||'/usr/bin/chromium',
      args:['--ignore-certificate-errors-spki-list='+keys.map(k=>labs[k].pin).join(','),
        '--disable-background-networking','--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1']});
    for(let i=0;i<+n;i++){
      // Rotate to avoid attributing the same order effect to one variant.
      const offset=i%keys.length;
      for(const k of keys.slice(offset).concat(keys.slice(0,offset)))await trial(browser,labs[k],i+1,k);
    }
  }finally{
    await browser?.close();
    for(const lab of Object.values(labs))lab.server.close();
  }
})().catch(e=>{console.error(e);process.exitCode=1});
