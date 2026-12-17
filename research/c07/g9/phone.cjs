// Offline generated content only. All requests are intercepted before navigation.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const {chromium} = require('playwright');
const src = f=>fs.readFileSync('site/'+f,'utf8');
const seed = 20261217;

async function run(browser,theme) {
  const page = await browser.newPage({viewport:{width:390,height:844},isMobile:true,hasTouch:true,colorScheme:theme});
  page.setDefaultTimeout(5000);
  const errors=[];
  page.on('pageerror',e=>errors.push(e.message));
  const root='http://fixture.invalid/';
  await page.route('**/*',r=>r.request().url()===root
    ? r.fulfill({contentType:'text/html',body:src('index.html').replace(/<script[^>]*><\/script>|<link .*$/gm,'')})
    : r.abort());
  await page.goto(root);
  for (const file of ['style.css','history.css']) await page.addStyleTag({content:src(file)});
  async function check(selector) {
    const item=page.locator(selector);
    await item.scrollIntoViewIfNeeded();
    const box=await item.boundingBox();
    assert.ok(box && box.width>200 && box.x>=0 && box.x+box.width<=390,selector);
    assert.ok(await item.evaluate(el=>el.scrollWidth<=el.clientWidth+1 && document.body.scrollWidth<=390),selector);
    if (process.env.C07_SCREENSHOTS) await item.screenshot({path:process.env.C07_SCREENSHOTS+'/'+theme+selector.slice(1)+'.png'});
  }
  await page.evaluate(seed=>{
    const yr=Math.floor(seed/10000);
    const date=d=>new Date(Date.UTC(yr+1,0,d)).toISOString().slice(0,10);
    const at=minute=>date(5)+'T00:'+minute+':00Z';
    Date.now=()=>Date.parse(at(45));
    const trades=['tactical','macro','convexity'].map((tclass,i)=>({
      tclass,model:'fixture',pid:'card'+i,opened:date(-4),filled:date(-3),status:'open',live:{as_of:at(44),r:.5},
      meta:i===1?{}:{['ye'+yr]:{d:date(0),r:.25,mark:1}},marks:[{d:date(0),r:.25}]}));
    window.DASH_CONFIG={};
    window.supabase={createClient:()=>({auth:{onAuthStateChange(){}},rpc:async()=>({data:{trades}})})};
    document.querySelector('#app').hidden=document.querySelector('#view-trades').hidden=false;
    const asof=date(4), d=[0,1,2,3,4].map(date), blank=d.map(()=>null);
    const meta={id:'UNIT',name:'Generated',asset_class:'Rates',aliases:'UNIT',region:'Test',source:'Fixture',
      first:d[0],last:d.at(-1),rows:d.length,unit:'bp',bar_type:'close',status:'ok',sha256:'a'.repeat(64),stale:0,next:[]};
    const data={id:meta.id,d,c:[8,2,4,9,6],o:blank,h:blank,l:blank,rolls:[]};
    const health={checked_utc:at(40),tabs:[{tab:'History',status:'warn',as_of:asof,accepted_utc:at(30),
      rows:5,stale:3,failed:1,affected:3,top_sources:{treasury:2,boe:1},coverage:{asof,at:at(24),n:5,affected:3,
        state:'matched',prior:at(13),before:2,sources:{treasury:[2,2,1],boe:[0,1,0]}}}]};
    window.fetch=async url=>({ok:true,json:async()=>url.includes('health-data')?health:url.includes('?')?data:{series:[meta],asof,version:1}});
  },seed);
  for (const file of ['ytd','health','history','history-export','history-curves','app'])
    await page.addScriptTag({content:src(file+'.js').replace(/\n  boot\(\);\s*\n\}\)\(\);\s*$/,
      '\n  window.api={state,renderTrades,syncChrome};\n})();')});
  if(theme==='dark') await page.tap('#themeToggle');
  assert.equal(await page.evaluate(()=>document.documentElement.dataset.theme),theme);
  await page.evaluate(()=>{
    Object.assign(api.state,{tab:'trades',period:'ytd',index:{}});
    api.syncChrome();
    return api.renderTrades();
  });
  await page.tap('.annual-bridge summary');
  assert.equal(await page.locator('.annual-bridge article').count(),3);
  await check('.annual-bridge');
  await page.evaluate(async()=>{
    api.state.tab='history';
    api.syncChrome();
    const host=document.querySelector('#view-scores');
    await MacroDeskHistory.render(host,{esc:String,active:()=>true,session:async()=>({user:{id:'fixture'},access_token:'test'})});
  });
  await page.tap('[data-table]');
  await page.locator('[data-to]').evaluate(el=>{
    el.value=el.value.slice(0,8)+'02';
    el.dispatchEvent(new Event('change',{bubbles:true}));
  });
  await page.tap('.hist-ranks summary');
  assert.match(await page.locator('.hist-ranks').innerText(),/66\.7% vs full 40\.0%/);
  await check('.hist-ranks');
  await page.tap('[data-tab=history]');
  assert.match(await page.locator('#historyHealthTip').innerText(),/US Treasury · 1 \/ 1 \/ 1/);
  await check('#historyHealthTip');
  assert.doesNotMatch(await page.locator('[data-tab=history]').textContent(),/\d/);
  await page.tap('[data-tab=history]');
  assert.equal(await page.locator('#historyHealthTip').count(),0);
  assert.match(await page.locator('.hist-ranks').innerText(),/66\.7% vs full 40\.0%/);
  assert.deepEqual(errors,[]);
  await page.close();
  console.log(theme,'390px · annual bridge, selected-end rank, touch tooltip');
}
(async()=>{
  const browser=await chromium.launch({executablePath:process.env.CHROMIUM});
  try { for(const theme of ['light','dark']) await run(browser,theme); }
  finally { await browser.close(); }
})();
