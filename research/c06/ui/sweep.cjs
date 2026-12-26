// Node + Playwright. Audit real owner navigation, DOM, scripts and CSS at 390 CSS pixels.
// Neither Chromium nor this Node script is allowed to download data. See README for cache setup.
const fs = require('node:fs');
const path = require('node:path');
const assert = require('node:assert/strict');
const {chromium} = require('playwright');
const {sample,install,seed} = require('./sample.cjs');
const {createHash}=require('node:crypto');
const root = path.resolve(process.argv[2] || '.');
const site = path.join(root,'site');
const data = path.resolve(process.env.C06_CACHE || path.join(__dirname,'../../../../data'));
const health = JSON.parse(fs.readFileSync(path.join(data,'health/health.json')));
const now = Date.parse(health.checked_sgt.replace(' ','T')+'+08:00');
assert.ok(Number.isFinite(now));
const synthetic=sample(now);
const modes = (process.env.MODES || 'baseline,late,missing,history-only,delayed,slow-history,slow-analogs,slow-css,economies').split(',');
const origin = 'https://desk.invalid/';
const width = 390;
const pilot = process.env.PILOT==='1';
const json = process.argv[3]==='--json';
const log=json?console.error:console.log;
const extras = new Set(), used = new Set();
const fill = (route,body,status=200) => route.fulfill({status,contentType:'application/json',
  headers:{'Access-Control-Allow-Origin':'*'},body});
const stamp = t => new Date(t+8*3600000).toISOString().slice(0,16).replace('T',' ');
const tracked=['history','analogs','technicals','trend','hybrid','vol','cftc','drivers','countries','altdata','asiaflows','seasonality'];
const receipt=(status,clock)=>{
  const tabs=health.tabs.map(t=>({...t,status,expected:stamp(clock-86400000).slice(0,10)}));
  for(const name of ['Analogs','Seasonality','Technicals 4H']) {
    if(!tabs.some(t=>t.tab===name)) tabs.push({tab:name,status,as_of:stamp(now-86400000).slice(0,10)});
  }
  return {...health,tabs,status,checked_utc:new Date(clock).toISOString(),checked_sgt:stamp(clock),
    repairs:[],failing_jobs:[]};
};

async function open(browser,mode) {
  const missing=mode==='missing', late=mode==='late';
  const clock=now+(late?7:0)*86400000;
  let delayedStatus='ok';
  // Test both orders on a cold page. Hold the response until the selected tab has actually painted.
  const waitFor=mode==='slow-css'?'/history.css':mode.startsWith('slow-')?'/health.json':null;
  const hold=Promise.withResolvers(),held=new Set();
  const ctx=await browser.newContext({viewport:{width,height:844},deviceScaleFactor:1,
    offline:true,hasTouch:true,isMobile:true,serviceWorkers:'block',timezoneId:'Asia/Singapore'});
  const page=await ctx.newPage();
  page.setDefaultTimeout(5000);
  const errors=[],pending=new Set();
  page.on('pageerror',e=>errors.push(e.name+': '+e.message));
  page.on('request',r=>pending.add(r));
  for(const name of ['requestfailed','requestfinished']) page.on(name,r=>pending.delete(r));
  await page.clock.setFixedTime(new Date(clock));
  await page.addInitScript(install,{fixture:synthetic.fixture,missing});
  await ctx.route('**/*',async route=>{
    const u=new URL(route.request().url());
    if(waitFor && u.pathname.endsWith(waitFor)){
      held.add(route.request());
      pending.delete(route.request());
      await hold.promise;
      pending.add(route.request());
    }
    if(u.origin+'/'===origin) {
      if(u.pathname==='/config.js') return route.fulfill({contentType:'text/javascript',body:''});
      if(u.pathname==='/api/history/read') return missing?fill(route,'{}',503)
        :fill(route,JSON.stringify(u.searchParams.has('id')?synthetic.series:synthetic.index));
      const file=u.pathname==='/'?'index.html':u.pathname.slice(1);
      if(!/^[\w./-]+\.(html|css|js|mjs)$/.test(file)||file.includes('..')||file.startsWith('api/'))
        return route.abort();
      const type=/\.css$/.test(file)?'text/css':/\.html$/.test(file)?'text/html':'text/javascript';
      return route.fulfill({path:path.join(site,file),contentType:type});
    }
    const match=u.pathname.match(/^\/mayank201181\/Claudemacrotrades\/([\w-]+)-data\/([\w./-]+\.json)$/);
    if(u.hostname!=='raw.githubusercontent.com'||!match||match[2].includes('..')) return route.abort();
    if(missing) return fill(route,'{}',503);
    const key=match[1]+'/'+match[2];
    if(key==='health/health.json' && mode==='delayed') {
      if(delayedStatus==='missing')return fill(route,'{}',503);
      return fill(route,JSON.stringify(delayedStatus==='expired'?receipt('ok',clock-4*3600000):
        receipt(delayedStatus,clock)));
    }
    if(key==='health/health.json' && (late || mode==='history-only' || waitFor)){
      const doc=receipt('fail',clock);
      if(mode==='history-only')for(const t of doc.tabs)if(t.tab!=='History')t.status='ok';
      return fill(route,JSON.stringify(doc));
    }
    const file=path.join(data,key);
    if(!fs.existsSync(file)){extras.add(key);return fill(route,'{}',404);}
    used.add(key);
    return fill(route,fs.readFileSync(file));
  });
  async function settle() {
    // Route completion, JSON decoding, layout/paint; no mocked DOM or synthetic clicks.
    for(let i=0;i<60;i++){
      await page.evaluate(()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(()=>r()))));
      if(!pending.size) {
        await page.waitForTimeout(40);
        if(!pending.size && !await page.locator('main [aria-busy="true"]:visible, main [role=status]:visible').evaluateAll(ns=>
          ns.some(n=>n.getAttribute('aria-busy')==='true'||/^Loading/.test(n.innerText))))return;
      }
    }
    throw Error('Unsettled routes');
  }
  await page.goto(origin);
  await page.locator('#app').waitFor();
  await settle();
  async function reload(status) {
    // Call the public entry point used by the 15-minute timer, after the tab has rendered.
    delayedStatus=status;
    await page.evaluate(()=>window.MacroDeskHealth.load());
    await settle();
  }
  async function release(){
    assert.equal(held.size,1);
    hold.resolve();
    await settle();
  }
  return {page,ctx,errors,settle,reload,release};
}

const measure = require("./observe.cjs");
async function run(browser,mode) {
  const {page,ctx,errors,settle,reload,release}=await open(browser,mode);
  const result=[];
  const tabs=await page.locator('#mainTabs [data-tab]').evaluateAll(nodes=>nodes.map(n=>n.dataset.tab));
  const capture=async(tab,subview,selector)=>{
    if(selector) await page.locator(selector).first().click();
    await settle();
    if(mode==='baseline' && tab==='analogs' && subview==='multi'){
      await page.locator('.ag-ma-tabs button[data-ma=book]').waitFor({timeout:20000});
      await settle();
    }
    const {marker_present,hidden_types,no_comparison_keys,undated_keys,...record}=await page.evaluate(measure,tab);
    const issues=errors.splice(0);
    if(pilot) log(mode,tab,subview,record.overflow_px,record.scroll_boxes,record.table_rows,
      record.selected_rows,record.dated_rows,record.dated_in_width,record.body_date,record.lag_text,record.tab_alert,
      marker_present ? record.nav_overflow_px:'',record.unpaired_fields+'/'+record.checked_fields,record.invalid_text?'INVALID':'',hidden_types,issues);
    if(mode==='economies') {
      record.no_comparison_keys=no_comparison_keys.sort();
      record.undated_keys=undated_keys.sort();
    }
    assert.equal(record.width,width);
    result.push({mode,tab,subview,...record,exceptions:issues.length});
  };
  try {
    for(const tab of tabs){
      if(process.env.ONLY && !process.env.ONLY.split(',').includes(tab)) continue;
      if(mode.startsWith('slow-')){
        if(tab!==(mode==='slow-analogs'?'analogs':'history'))continue;
        await page.locator('#mainTabs [data-tab="'+tab+'"]').click();
        await settle();
        await release();
        await capture(tab,'open');
        continue;
      }
      if(mode==='economies'){
        if(tab!=='countries')continue;
        await page.locator('#mainTabs [data-tab=countries]').click();
        await settle();
        const chips=await page.locator('.cty-chips button').allTextContents();
        for(const code of chips) {
          if(!/^[A-Z]{2}$/.test(code))throw Error('Unexpected economy chip');
          await page.locator('.cty-chips').getByRole('button',{name:code,exact:true}).click();
          // Open collapsed sections via user actions. The app remembers previously opened blocks.
          const summaries=page.locator('details.cty-block:not([open]) > summary');
          while(await summaries.count())await summaries.first().click();
          await capture(tab,code);
        }
        continue;
      }
      if(mode==='history-only' && tab!=='history') continue;
      if(mode==='delayed'){
        if(!tracked.includes(tab)) continue;
        await page.locator('#mainTabs [data-tab="'+tab+'"]').click();
        await settle();
        for(const state of ['fail','ok','missing','ok','expired','ok']){
          await reload(state);
          if(state!=='ok')await capture(tab,state);
          else assert.equal(await page.locator('#mainTabs .active').innerText().then(s=>s.includes('⚠')),false);
        }
        continue;
      }
      await capture(tab,'open','#mainTabs [data-tab="'+tab+'"]');
      if(mode!=='baseline') continue;
      const check=(sub,sel)=>capture(tab,sub,sel);
      const panel=async (selector,attr,skipActive=true)=>{
        const ids=await page.locator(selector).evaluateAll((nodes,{attr,skipActive})=>
          nodes.filter(n=>n.getClientRects().length && !n.disabled &&
            (!skipActive || !(n.classList.contains('active')||n.getAttribute('aria-pressed')==='true')))
            .map(n=>n.getAttribute(attr)),{attr,skipActive});
        for(const id of ids){
          await check(id,selector+'['+attr+'="'+id+'"]');
          if(tab==='analogs' && id==='multi')await check('portfolio','.ag-ma-tabs button[data-ma=book]');
        }
      };
      if(['themes','questions','trades'].includes(tab)){
        await panel('#modelSeg [data-model]','data-model');
        await page.locator('#modelSeg [data-model=fable]').click();
        await settle();
        if(tab==='trades'){
          await check('ytd','#periodSeg [data-p=ytd]');
          await check('tested','#tradeSeg [data-sub=tested]');
        }
      }
      if(['grok','youtube','podcast','substack'].includes(tab)) await panel('#sourceSeg button','data-src');
      if(tab==='voices') await panel('#vscopeSeg button','data-s');
      if(tab==='positioning') await check('invalid-refresh','#posRefresh');
      if(tab==='cftc'){
        await panel('#cfS button','data-v');
        await check('detail','#scoresBody tr.click[data-id] td:first-child');
      }
      if(tab==='history'){
        await check('table','.hist [data-table]');
        await check('chart','.hist-view [data-chart]');
        await page.locator('.history-chart [data-close]').click();
      }
      if(tab==='countries') await panel('#ctyView button','data-v');
      if(tab==='analogs'){
        await panel('.ag-choose button[data-set=view]','data-value');
        await check('case','.ag-case:not(:disabled)');
      }
      if(tab==='hybrid') await check('attention','#scoresBody button[data-mode=attention]');
      if(['trend','seasonality','hybrid','vol'].includes(tab)) await panel('#scoresBody button[data-view]','data-view');
      if(tab==='technicals') {
        await panel('#scoresBody button[data-ovtf]','data-ovtf');
        await panel('#scoresBody button[data-study]','data-study');
        await check('weekly-study','#scoresBody button[data-frame=W]');
      }
      if(tab==='drivers') {
        await check('flows','#dvFlows details.eqf-more summary');
        await check('market','#scoresBody tr[data-k] td:first-child');
      }
      if(tab==='altdata'||tab==='asiaflows'){
        const src=tab==='altdata'?'alt/alt.json':'asiaflows/asiaflows.json';
        const {series}=JSON.parse(fs.readFileSync(path.join(data,src)));
        const target=series.find(p=>tab==='altdata'?p.kind==='weekly':p.ytd!=null&&p.ytd_prev==null);
        assert.ok(target && /^[a-zA-Z0-9_\-]+$/.test(target.id));
        const row='#scoresBody tr.click[data-id="'+target.id+'"]';
        await check('detail',row+' td:first-child');
        await page.locator(row+' + tr + tr.detail').waitFor();
      }
    }
  } finally { await ctx.close(); }
  return result;
}
(async()=>{
  const browser=await chromium.launch({args:['--host-resolver-rules=MAP * ~NOTFOUND','--disable-background-networking']});
  try {
    log('Chromium',browser.version(),'size',width,'SGT',health.checked_sgt,'seed',seed);
    const records=[];
    for(const mode of modes) records.push(...await run(browser,mode));
    if(extras.size) log('Missing local snapshots:',[...extras].sort().join(' '));
    if(pilot) log('Inputs:',[...used].sort().join(' '));
    log('Checks',records.length,'local inputs',used.size,'overflow',records.filter(x=>x.overflow_px>0).length,
      'errors',records.reduce((a,x)=>a+x.exceptions,0));
    assert.equal(extras.size,0);
    assert.ok(records.length);
    if(json) {
      const files=[...used].sort().map(key=>({
        branch:key.split('/')[0],path:key.slice(key.indexOf('/')+1),
        sha256:createHash('sha256').update(fs.readFileSync(path.join(data,key))).digest('hex')
      }));
      console.log(JSON.stringify({records,files}));
    }
  } finally { await browser.close(); }
})().catch(e=>{console.error(e);process.exitCode=1;});
