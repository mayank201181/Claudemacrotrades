// Local Chromium only. Run against a private build (ANALOGS_DIR) or generated paths.
const { chromium } = require('playwright');
const { mkdtempSync, readFileSync, rmSync } = require('node:fs');
const { randomUUID } = require('node:crypto');
const { tmpdir } = require('node:os');
const path = require('node:path');
const assert = require('node:assert/strict');
const { execFileSync } = require('node:child_process');

const root=path.join(__dirname,'..');
const site=path.join(root,'site');
const tmp=process.env.ANALOGS_DIR ? null : mkdtempSync(path.join(tmpdir(),'analogs-test-'));
const dir=tmp || path.resolve(process.env.ANALOGS_DIR);
const fixture=path.join(__dirname,'test_analogs_builder.py');
const key=randomUUID();
const app='https://desk.test/?view=analogs';
const branch='/mayank201181/Claudemacrotrades/analogs-data/';
const file=name=>JSON.parse(readFileSync(path.join(dir,name)));
let browser;
async function open(url, {gate='approved', signed=false, deny=false, mixed=false, width=390}={}) {
  const p=await browser.newPage({viewport:{width,height:850},hasTouch:width<600,isMobile:width<600});
  p.setDefaultTimeout(6500);
  const downloads=[], errors=[], leaks=[];
  p.on('pageerror',err=>errors.push(err.message));
  const mock=`window.beforeVendor=location.href; window.calls=[];
    window.supabase={createClient:()=>({auth:{getSession:async()=>({data:{session:${signed?'{user:{}}':'null'}}}),
      onAuthStateChange(){},signOut:async()=>({})},
      rpc:async(fn,args)=>{
        window.calls.push(fn);
        if(fn==='dash_all_access') {
          if (args.p_k!==${JSON.stringify(key)}) throw Error('unexpected key');
          if (${JSON.stringify(gate)}==='delayed') return await new Promise(r=>window.release=()=>r({data:'approved'}));
          return {data:${JSON.stringify(gate)}};
        }
        if(fn==='dash_all_unlock')return {data:'approved'};
        if(${deny})return {error:{message:'denied'}};
        return {data:{book:{},digests:[]}};
      }})};`;
  await p.route('**/*', r=>{
    const u=new URL(r.request().url());
    if (u.hostname==='desk.test') {
      if (u.pathname==='/config.js') return r.fulfill({contentType:'application/javascript',body:'window.DASH_CONFIG={}'});
      const name=u.pathname==='/'?'index.html':u.pathname.slice(1);
      return /^[\w.-]+\.(js|html|css)$/.test(name)?r.fulfill({path:path.join(site,name)}):r.abort();
    }
    if (u.hostname==='cdn.jsdelivr.net' && u.pathname.endsWith('/supabase.min.js'))
      return r.fulfill({contentType:'application/javascript',body:mock});
    if (u.hostname==='raw.githubusercontent.com' && u.pathname.startsWith(branch)) {
      const rel=u.pathname.slice(branch.length), headers=r.request().headers();
      if (r.request().url().includes(key) || headers.referer || headers.authorization || headers.cookie) leaks.push(rel);
      downloads.push(rel);
      if (mixed && rel.startsWith('assets/')) return r.fulfill({body:'{}',contentType:'application/json'});
      return r.fulfill({path:path.join(dir,rel)});
    }
    return r.abort();
  });
  await p.goto(url);
  async function close(){
    assert.deepEqual(errors,[]);assert.deepEqual(leaks,[]);
    assert.equal((await p.evaluate(()=>JSON.stringify([localStorage,sessionStorage,history.state]))).includes(key),false);
    await p.close();
  }
  return {p,downloads,close};
}
async function gateChecks(){
  for(const [url,opts] of [[app,{}],[app+'&k=',{}],[app+'&k='+key,{gate:'revoked'}],[app,{signed:true,deny:true}]]){
    const {p,downloads,close}=await open(url,opts);
    await p.evaluate(()=>document.querySelector('[data-tab=analogs]').click());
    assert.deepEqual(downloads,[]);
    assert.equal(await p.locator('.ag').count(),0);
    await close();
  }
  {
    const {p,downloads,close}=await open(app+'&k='+key+'&k=ignored',{gate:'delayed'});
    await p.waitForFunction(()=>window.release);
    assert.equal(await p.evaluate(()=>window.beforeVendor),app);
    assert.equal(await p.locator('#app').isVisible(),false);
    await p.evaluate(()=>document.querySelector('[data-tab=analogs]').click());
    assert.deepEqual(downloads,[]);
    await p.evaluate(()=>window.release());
    await p.waitForSelector('.ag-svg');
    assert.deepEqual(await p.evaluate(()=>window.calls),['dash_all_access']);
    assert.deepEqual(await p.locator('#mainTabs button:visible').allTextContents(),['Analogs']);
    await p.evaluate(()=>document.querySelector('[data-tab=trades]').click());
    assert.equal(await p.locator('.ag-svg').isVisible(),true);
    await p.reload();
    assert.equal(await p.locator('#login').isVisible(),true);
    assert.deepEqual(downloads,['index.json','assets/SPX.json']);
    await close();
  }
  {
    const {p,downloads,close}=await open(app+'&k='+key,{gate:'pending'});
    await p.waitForSelector('#codeGate:not([hidden])');
    assert.deepEqual(downloads,[]);
    await p.fill('#visitorCode','ABCDEFGH');
    await p.click('#codeForm button[type=submit]');
    await p.waitForSelector('.ag-svg');
    assert.deepEqual(await p.evaluate(()=>window.calls),['dash_all_access','dash_all_unlock']);
    await close();
  }
  {
    const {p,close}=await open('https://desk.test/?view=all&k='+key);
    await p.click('[data-tab=analogs]');
    await p.waitForSelector('.ag-svg');
    assert.equal(await p.locator('[data-tab=history]').isVisible(),false);
    await close();
  }
  {
    const {p,downloads,close}=await open(app,{signed:true,mixed:true});
    await p.waitForSelector('.ag-stage [role=alert]');
    assert.equal(downloads.filter(v=>v==='index.json').length,2);
    assert.equal(await p.locator('.ag-svg').count(),0);
    await close();
  }
}
async function charts(){
  const {p,downloads,close}=await open(app,{signed:true,width:320});
  const cmd=(k,v)=>p.click(`[data-set="${k}"][data-value="${v}"]`);
  const show=async()=>{
    await p.waitForSelector('.ag-svg path');
    assert.equal(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),true);
    for (const range of await p.locator('.ag-entry strong').allTextContents())
      assert.match(range,/^\d{1,2} \w+ \d{4} – \d{1,2} \w+ \d{4}$/);
    assert.equal(await p.locator('.ag-entry').count(),await p.locator('.ag-svg path').count());
    assert.equal(await p.locator('.ag-svg path[d*=NaN]').count(),0);
  };
  await show();
  const start = await p.locator('.ag-entry strong').allTextContents();
  await p.click('.ag-tells summary');
  await p.click('[data-action=chart]');
  const chartTop=async()=>(await p.locator('.ag-explore').boundingBox()).y;
  const top=await chartTop();
  for (const h of [20,120,250,60]) {
    await cmd('forward',h); await show();
    assert.ok(await p.locator('.ag-tells table').isVisible());
    assert.ok(Math.abs((await chartTop())-top)<3);
    assert.deepEqual(await p.locator('.ag-entry strong').allTextContents(),start);
  }
  await cmd('forward',250);
  const book=file('assets/SPX.json').data;
  const refs=book.groups['120'].vol['60'].refs;
  for (const [k,[i,,tail]] of refs.entries()){
    const row=p.locator('.ag-entry').nth(k+1);
    const value=await row.locator('b').textContent();
    const expected=book.traces[i].legs[0].moves['250'];
    if (tail<250) assert.equal(value,'—');
    else assert.equal(parseFloat(value),Number(expected.toFixed(2)));
  }
  await p.check('[data-flag=complete]');
  const full=book.groups['120'].vol['250'].refs;
  if(full.length) {
    await show();
    assert.equal(await p.locator('.ag-entry').count(),1+full.length);
    for (const [k,[i]] of full.entries()){
      const row=p.locator('.ag-entry').nth(k+1);
      assert.equal(parseFloat(await row.locator('b').textContent()),Number(book.traces[i].legs[0].moves['250'].toFixed(2)));
    }
  }else await p.waitForSelector('.ag-stage .ag-empty');
  await p.uncheck('[data-flag=complete]');
  await cmd('forward',60);
  await p.click('[data-action=find]');
  await p.fill('.ag-find input','EUR/USD');
  await p.locator('.ag-find input').press('Enter');
  await p.waitForSelector('.ag-svg');
  assert.equal(await p.locator('.ag-picker > select').inputValue(),'EURUSD');
  await p.selectOption('.ag-picker > select','SPX');
  await show();
  await p.click('[data-zoom=in]');
  assert.equal(await p.locator('[data-zoom=out]').isDisabled(),false);
  await p.locator('.ag-svg').press('ArrowRight');
  assert.equal(await p.locator('.ag-tip').isVisible(),true);
  await p.click('[data-zoom=out]');
  await p.click('.ag-entry[data-line="1"]');
  assert.equal(await p.locator('.ag-svg .ag-line1 path').count(),0);
  await p.click('[data-unhide]');
  for(const m of ['dtw','shape','vol']) {await cmd('method',m);await show();}
  for(const w of [20,60,120,250,'turn']) {
    await cmd('win',w);
    const key=w==='turn'?book.turn:w;
    if(book.groups[key]?.vol?.['60'].refs.length) await show();
  }
  await cmd('win',60);
  await cmd('view','basket');await show();
  await cmd('leg','US10Y');
  await p.check('[data-flag=native]');
  await show();
  assert.match(await p.locator('.ag-plot-head').innerText(),/bp/);
  await p.click('.ag-joint summary');
  assert.equal(await p.locator('.ag-joint tbody tr').count(),6);
  assert.match(await p.locator('.ag-joint .ag-current th').innerText(),/US10Y/);
  assert.equal(await p.locator('.ag-joint .ag-current td').count(),(await p.locator('.ag-entry').count())-1);
  await cmd('leg','DXY');await show();
  assert.ok(await p.locator('.ag-joint table').isVisible());
  assert.match(await p.locator('.ag-joint .ag-current th').innerText(),/DXY/);
  await cmd('view','macro');await show();
  if (await p.locator('[data-type=macro]').count()) {
    await p.click('[data-type=macro] summary');
    assert.deepEqual(await p.locator('.ag-joint tbody th').allTextContents(),['+1m','+3m','+6m']);
  }
  await cmd('view','capex');await show();
  await p.selectOption('[data-input=capex]','capex-cash');
  await show();
  await p.locator('.ag-svg').press('ArrowRight');
  assert.match(await p.locator('.ag-tip').innerText(),/^\+12 · .*\d{1,2} [A-Z][a-z]+ \d{4}/s);
  await p.click('[data-type=capex] summary');
  assert.deepEqual(await p.locator('.ag-joint tbody th').allTextContents(),['+12m','+24m']);
  await cmd('edition','archive');
  await p.click('.ag-tells summary');
  assert.ok(await p.locator('.ag-tells table').isVisible());
  await p.click('.ag-case2');await show();
  assert.equal(await p.locator('.ag-case2').getAttribute('aria-pressed'),'true');
  assert.ok((await chartTop())<235);
  await p.setViewportSize({width:1100,height:850});
  await show();
  assert.ok(['index.json','assets/SPX.json','assets/BASKET.json','macro.json','capex.json','cases.json'].every(s=>downloads.includes(s)));
  const idx=file('index.json'), spx=idx.universe.find(a=>a.symbol==='SPX');
  const [,due]=idx.clocks[spx.clock][1], elapsed=(Date.parse(due)-Date.parse(spx.last))/86400000;
  await p.evaluate(t=>{Date.now=()=>t;},idx.clocks[spx.clock][1][0]*1000);
  await cmd('edition','weekly');await show();
  assert.equal(await p.locator('.ag-brief [data-age]').textContent(),'stale by '+elapsed+' days');
  await p.evaluate(t=>{Date.now=()=>t;},Date.parse(idx.cutoff)+36*86400000);
  await cmd('method','shape');await show();
  assert.match(await p.locator('.ag-local [data-age]').textContent(),/schedule expired/);
  await p.click('[data-tab=vol]');
  assert.equal(await p.locator('.ag').count(),0);
  await close();
}
(async()=>{
  try {
    if(tmp) execFileSync(process.env.PYTHON||'python',['-c',
      'import runpy,sys,pathlib; m=runpy.run_path(sys.argv[1]); m["write"](pathlib.Path(sys.argv[2]),m["make_edition"]())',
      fixture,dir],{cwd:root});
    browser=await chromium.launch(process.env.CHROMIUM?{executablePath:process.env.CHROMIUM}:{});
    await gateChecks();await charts();
    console.log('PASS · access, edition integrity, horizon limits, responsive charts and switching tabs');
  }finally{
    await browser?.close();
    if(tmp) rmSync(tmp,{recursive:true,force:true});
  }
})().catch(err=>{console.error(err);process.exitCode=1;});
