// node guard_speed.cjs LOCAL_CJS FIXTURE_DIR
// Untimed recovery checks only. Route interception disables browser HTTP caching.
// One isolated checkout per change. The third is v3b/site.
'use strict';
const assert=require('node:assert/strict');
const {chromium}=require('playwright');
const path=require('node:path');
const fs=require('node:fs');
assert(process.argv[3],'Expected local.cjs and fixture directory');
const {serve}=require(path.resolve(process.argv[2]));
const lab=path.resolve(process.argv[3]);
const doClick=(page, selector)=>page.locator(selector).first().evaluate(el=>el.click());
const rendered=page=>page.waitForFunction(()=>document.querySelector('#feedBody')?.textContent.includes('Fictional blue square'));
async function probe() {
  let first,second,third,browser;
  try {
    const final=fs.existsSync(path.join(lab,'v3b/site/app.js'))?'v3b':'v3';
    first=await serve(path.join(lab,'v1'),lab);
    second=await serve(path.join(lab,'v2'),lab);
    third=await serve(path.join(lab,final),lab);
    browser=await chromium.launch({executablePath:process.env.CHROMIUM_PATH || process.env.CHROMIUM || '/usr/bin/chromium',args:[
      '--disable-background-networking','--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1',
      '--ignore-certificate-errors-spki-list='+[first.pin,second.pin,third.pin].join(',')]});
    const options={viewport:{width:390,height:844},isMobile:true,hasTouch:true,deviceScaleFactor:1,timezoneId:'Asia/Singapore'};
    const errors=[];
    async function fresh() {
      const p=await browser.newPage(options);
      p.setDefaultTimeout(120000);
      p.on('pageerror',e=>errors.push(e.message.slice(0,120)));
      return p;
    }
    const firstPage=await fresh();
    let upcomingReq=0;
    await firstPage.route('**/snap/seasonality-data/upcoming.json*',r=>++upcomingReq===1?
      r.fulfill({status:503,contentType:'text/plain',body:'Mock outage'}):r.continue());
    await firstPage.goto(first.origin+'/');
    await rendered(firstPage);
    await firstPage.evaluate(()=>{localStorage.analyticsTab='seasonality';document.querySelector('#mainTabs [data-group=analytics]').click();});
    await firstPage.waitForSelector('#ssBody tbody tr td');
    assert.equal(upcomingReq,0);
    console.log('v1 confirmed no Upcoming request at initial table');
    await doClick(firstPage,'button[data-view=upcoming]');
    await firstPage.waitForFunction(()=>document.querySelector('#ssBody')?.textContent.includes('Could not load upcoming dates'));
    assert.equal(upcomingReq,1);
    await doClick(firstPage,'#ssBody button');
    await firstPage.waitForSelector('#ssBody tbody tr td');
    assert.equal(upcomingReq,2);
    console.log('v1 handled the 503, retry loaded Upcoming rows');
    await doClick(firstPage,'button[data-view=briefing]');
    await firstPage.waitForSelector('#ssBody tbody tr td');
    assert.equal(upcomingReq,2);
    console.log('v1 reused Upcoming data on Briefing');
    await firstPage.close();
    for(const legacy of [false,true]) {
      // A cached edition must still be checked. An older manifest without
      // hashes must still use its original revalidation policy.
      const page=await fresh();
      await page.addInitScript(()=>{
        const real=window.fetch;
        window.readPolicy={};
        window.fetch=(url,options)=>{
          const file=String(url).split('?')[0].split('/').at(-1);
          if(['meta.json','screen.json','upcoming.json'].includes(file))readPolicy[file]=options?.cache;
          return real(url,options);
        };
      });
      if (legacy) {
        const meta=JSON.parse(fs.readFileSync(path.join(lab,'data/seasonality-data/meta.json'),'utf8'));
        delete meta.sha256;
        await page.route('**/snap/seasonality-data/meta.json*',r=>r.fulfill({json:meta}));
      } else {
        await page.route('**/snap/seasonality-data/screen.json*',r=>r.fulfill({json:{example:true}}));
      }
      await page.goto(second.origin+'/');
      await rendered(page);
      await page.evaluate(()=>{localStorage.analyticsTab='seasonality';document.querySelector('#mainTabs [data-group=analytics]').click();});
      if(legacy) await page.waitForSelector('#ssBody tbody tr td');
      else await page.waitForFunction(()=>document.querySelector('#ssBody')?.textContent.includes('Seasonality edition changed'));
      const policy=await page.evaluate(()=>window.readPolicy);
      assert.equal(policy['meta.json'],'no-cache');
      for(const file of ['screen.json','upcoming.json'])assert.equal(policy[file],legacy?'no-cache':'default');
      console.log(legacy?'v2 revalidated the older edition and drew the table':'v2 rejected a mismatched screen');
      await page.close();
    }
    for(const malformed of [false,true]) {
      const page=await fresh();
      let calls=0;
      page.on('request',req=>{if(new URL(req.url()).pathname==='/rest/v1/rpc/dash_feed_index')calls++});
      if(malformed) {
        let n=0;
        await page.route('**/rest/v1/rpc/dash_feed_index',r=>++n===1?
          r.fulfill({status:200,contentType:'application/json',body:'{"wrong":"shape"}'}):r.continue());
      }
      await page.goto(third.origin+'/');
      await rendered(page);
      assert.equal(calls,malformed?2:1);
      console.log('Third variant rendered',malformed?'after malformed first index':'with valid index', 'calls', calls);
      await page.close();
    }
    assert.deepEqual(errors,[]);
    console.log('No uncaught page errors');
  } finally {await browser?.close();first?.server.close();second?.server.close();third?.server.close()}
}
probe().catch(e=>{console.error(e);process.exitCode=1});
