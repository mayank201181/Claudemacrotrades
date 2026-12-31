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
const initial=()=>file('index.json').attention ? ['index.json','attention.json'] : ['index.json'];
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
    // Explicitly model a healthy receipt. A refused watchdog request now adds a
    // warning to the tab, independently of the permission state tested here.
    if (u.hostname==='raw.githubusercontent.com' && u.pathname==='/mayank201181/Claudemacrotrades/health-data/health.json') {
      const headers=r.request().headers();
      if (r.request().url().includes(key) || headers.authorization || headers.cookie || (headers.referer||'').includes(key))
        leaks.push('health');
      return r.fulfill({json:{checked_utc:new Date().toISOString(),tabs:[{tab:'Analogs',status:'ok'}]}});
    }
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
    assert.deepEqual(await p.locator('#mainTabs button:visible, .subtabs button:visible').allTextContents(),['Analogs']);
    await p.evaluate(()=>document.querySelector('[data-tab=trades]').click());
    assert.equal(await p.locator('.ag-svg').isVisible(),true);
    // The key stays in the address of a link with a code gate, so a reload or a home screen icon meets the gate again.
    assert.deepEqual(new URL(p.url()).searchParams.getAll('k'),[key]);
    await p.reload();
    await p.waitForFunction(()=>window.release);
    assert.equal(await p.locator('#login').isVisible(),false);
    assert.equal(await p.locator('#app').isVisible(),false);
    assert.deepEqual(downloads,[...initial(),'assets/SPX.json']);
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
    await p.click('[data-value=multi]');
    await p.waitForFunction(()=>location.hash.startsWith('#legs='));
    assert.deepEqual(new URL(p.url()).searchParams.getAll('k'),[key]);
    await close();
  }
  {
    const {p,close}=await open('https://desk.test/?view=all&k='+key);
    await p.click('[data-group=sources]');
    await p.click('[data-group=analytics]');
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

async function multiNavigation() {
  const first=app+'#legs=SPX:L,US10Y:L&w=custom&weights=60,40&plot=portfolio';
  const other=app+'#legs=SPX:L,US2Y:S,DXY:L&w=custom&weights=20,-25,35&plot=portfolio';
  const {p,close}=await open(first,{signed:true});
  const field=name=>p.locator('[data-field='+name+']');
  const picked=()=>p.locator('.ag-leg-id b').allTextContents();
  await p.waitForSelector('.ag-median');
  await p.click('[data-ma=mode][data-v=eqvol]');
  assert.equal(await p.locator('[data-ma=preset][data-v="1"]').getAttribute('aria-pressed'),'false');
  await p.click('[data-ma=mode][data-v=custom]');
  await field('duration').fill('');
  await field('weight').first().fill('-45.3');
  await p.click('[data-ma=fwd][data-v="120"]');
  await p.waitForSelector('.ag-stage [role=alert]');
  assert.equal(await field('weight').first().inputValue(),'-45.3');
  assert.equal(await p.locator('.ag-svg').count(),0);
  await p.click('[data-ma=discard]');
  await p.waitForSelector('.ag-median');
  // A second pasted link can be a fragment navigation, with no new load.
  await p.goto(other);
  await p.waitForSelector('[data-ma=leg][data-v="2"]');
  assert.deepEqual(await picked(),['SPX','US2Y','DXY']);
  assert.equal(await field('weight').nth(1).inputValue(),'-25');
  assert.equal(await field('duration').inputValue(),'1.9');
  await p.click('[data-ma=find][data-v="1"]');
  await p.fill('.ag-picker-results input','US2Y');
  await p.locator('.ag-picker-results input').press('Enter');
  assert.deepEqual(await picked(),['SPX','US2Y','DXY']);
  await p.click('[data-tab=vol]');
  assert.equal(p.url(),app);
  assert.equal(await p.locator('.ag').count(),0);
  // Sign out from a fresh signed-in view. Size fields must not survive it.
  await p.reload();
  await p.waitForSelector('.ag-svg');
  await p.goto(first);
  await p.waitForSelector('.ag-median');
  await p.click('#signout');
  await p.waitForURL(app);
  assert.equal(p.url(),app);
  await close();
  const tagged=app+'&source=desk';
  const extra=await open(first.replace(app,tagged),{signed:true});
  await extra.p.waitForSelector('.ag-median');
  await extra.p.locator('[data-field=weight]').first().fill('55');
  await extra.p.waitForURL(/weights=55,40/);
  await extra.p.click('[data-tab=vol]');
  await extra.p.waitForURL(tagged);
  await extra.close();
}

async function multiCharts() {
  const idx=file('index.json');
  if (!idx.universe.some(m=>m.packed)) {
    // Client-first rollout against the previous public edition.
    const {p,close}=await open(app,{signed:true});
    await p.click('[data-value=multi]');
    await p.waitForSelector('.ag-stage .ag-empty');
    assert.match(await p.locator('.ag-stage').innerText(),/next weekly history/);
    await p.click('[data-value=basket]');
    await p.waitForSelector('.ag-svg');
    return close();
  }
  const query='&legs=SPX:L,US10Y:L,DXY:L&w=eqvol';
  await multiNavigation();
  {
    const {p,downloads,close}=await open(app+query);
    await p.waitForSelector('#login:not([hidden])');
    assert.deepEqual(downloads,[]);
    assert.equal(p.workers().length,0);
    await close();
  }
  {
    const {p,downloads,close}=await open(app+query,{signed:true,mixed:true});
    await p.waitForSelector('.ag-stage [role=alert]');
    assert.match(await p.locator('.ag-stage').innerText(),/editions differ/i);
    assert.equal(downloads.filter(x=>x==='index.json').length,2);
    assert.equal(await p.locator('.ag-svg').count(),0);
    await close();
  }
  {
    const {p,downloads,close}=await open(app+'&legs=SPX:L,SPX:S',{signed:true});
    await p.waitForSelector('.ag-stage [role=alert]');
    assert.deepEqual(downloads,initial());
    assert.equal(await p.locator('[data-ma=copy]').isDisabled(),true);
    await close();
  }
  for (const width of [320,390,1280]) {
    const keyed=width===390;
    const {p,downloads,close}=await open(app+query+(keyed?'&k='+key:''),{signed:!keyed,width});
    const find=(name,v)=>p.locator(`[data-ma="${name}"]`+(v==null?'':`[data-v="${v}"]`));
    const cmd=(name,v)=>find(name,v).click();
    const dates=()=>p.locator('.ag-entry strong').allTextContents();
    const ready=async()=>{
      await p.waitForSelector('.ag-stage .ag-legend, .ag-stage [role=alert]');
      assert.equal(await p.locator('.ag-stage [role=alert]').count(),0,await p.locator('.ag-stage').innerText());
      const stamps=await dates();
      assert.ok(stamps.length>=2 && stamps.length<=6);
      for (const range of stamps) assert.match(range,/^\d{1,2} \w+ \d{4} – \d{1,2} \w+ \d{4}$/);
      for (const detail of (await p.locator('.ag-entry small:first-of-type').allTextContents()).slice(1))
        assert.match(detail,/Through \d{1,2} \w+ \d{4}/);
      assert.deepEqual(await p.evaluate(()=>[
        document.documentElement.scrollWidth<=innerWidth,
        [...document.querySelectorAll('.ag-multi button')].every(b=>b.scrollWidth<=b.clientWidth+1),
        !/(NaN|Infinity|undefined)/.test(document.querySelector('.ag-stage').innerHTML)
      ]),[true,true,true]);
      assert.equal(await p.locator('[data-table=pairs] tbody tr').count(),stamps.length);
      return stamps;
    };
    const original=await ready();
    assert.deepEqual([...downloads].sort(),[...initial(),'assets/DXY.json','assets/SPX.json','assets/US10Y.json'].sort());
    assert.equal(await p.locator('[data-table=pairs] tr:first-child td').count(),3);
    const marketRho=await p.locator('[data-table=pairs] tbody').innerText();
    await cmd('leg',1);
    await p.check('[data-ma=native]');
    assert.match(await p.locator('.ag-plot-head').innerText(),/Long US10Y bond.*duration 8\.5/s);
    assert.deepEqual(await ready(),original);
    await cmd('book');
    await ready();
    assert.equal(await p.locator('[data-risk]').textContent(),'Ex-ante vol 10.00%');
    const shares=(await p.locator('[data-share]').allTextContents()).map(v=>parseFloat(v));
    assert.ok(Math.abs(shares.reduce((a,b)=>a+b)-100)<.02);
    assert.equal(await p.locator('[data-table^=pnl]').count(),4);
    assert.equal(await p.locator('.ag-entry small').filter({hasText:'Max drawdown'}).count(),original.length-1);
    await p.click('[data-zoom=in]');
    await p.locator('.ag-svg').press('ArrowRight');
    assert.match(await p.locator('.ag-tip').innerText(),/Median/);
    await p.click('[data-range]');
    assert.equal(await p.locator('.ag-envelope').count(),0);
    await p.click('[data-line="1"]');
    assert.equal(await p.locator('.ag-svg .ag-line1').count(),0);
    await p.click('[data-unhide]');
    await p.click('[data-range]');
    assert.equal(await p.locator('.ag-median').count(),1);
    await p.click('[data-zoom=reset]');
    const target=p.locator('[data-field=target]');
    await target.fill('0');
    assert.equal(await p.locator('.ag-svg').count(),0);
    assert.equal(await find('copy').isDisabled(),true);
    await target.fill('12.5');
    assert.match(await p.locator('[data-risk]').textContent(),/12\.50%/);
    const dur=p.locator('[data-field=duration]');
    await dur.fill('7.2');
    await cmd('mode','custom');
    const weights=p.locator('[data-field=weight]');
    for (const [n,val] of [55,-45,23].entries()) await weights.nth(n).fill(String(val));
    assert.equal(await find('short',1).getAttribute('aria-pressed'),'true');
    assert.equal(await p.locator('[data-table=pairs] tbody').innerText(),marketRho);
    const historical=await p.locator('.ag-entry b').allTextContents();
    await cmd('scale','rescaled');
    const scaled=await p.locator('.ag-entry b').allTextContents();
    assert.notDeepEqual(scaled,historical);
    assert.deepEqual(await ready(),original);
    for (const cells of await p.locator('[data-table^=pnl] tbody tr').evaluateAll(rows=>rows.map(r=>
      [...r.querySelectorAll('td')].map(c=>c.textContent)))) {
      if (cells.includes('—')) assert.ok(cells.every(v=>v==='—'));
      else assert.ok(Math.abs(cells.slice(0,-1).reduce((a,v)=>a+Number(v),0)-Number(cells.at(-1)))<.021);
    }
    assert.equal(downloads.length,initial().length+3);
    await p.context().grantPermissions(['clipboard-write','clipboard-read']);
    await cmd('copy');
    const shared=await p.evaluate(()=>navigator.clipboard.readText());
    assert.equal(new URL(shared).search,'?view=analogs');
    assert.match(shared,/#legs=SPX:L,US10Y:S,DXY:L&w=custom&weights=55,-45,23/);
    assert.equal(shared.includes(key),false);
    assert.equal((await p.evaluate(()=>JSON.stringify([localStorage,sessionStorage]))).includes('weights='),false);
    const second=await open(shared,{signed:true,width});
    await second.p.waitForSelector('.ag-median');
    assert.deepEqual(await second.p.locator('.ag-entry b').allTextContents(),scaled);
    assert.equal(await second.p.locator('[data-field=duration]').inputValue(),'7.2');
    await second.close();
    await cmd('long',1);
    await ready();
    assert.equal(await weights.nth(1).inputValue(),'45');
    for (const h of [20,120,250,60]) {
      await cmd('fwd',h);
      assert.deepEqual(await ready(),original);
      if (h===250) {
        await p.check('[data-ma=full]');
        await ready();
        assert.equal((await p.locator('.ag-entry b').allTextContents()).slice(1).includes('—'),false);
        await p.uncheck('[data-ma=full]');
        await ready();
      }
    }
    await cmd('method','comove'); await ready();
    assert.equal(await find('penalty').inputValue(),'0.5');
    await find('penalty').selectOption('1');
    await ready();
    assert.match(p.url(),/penalty=1/);
    await cmd('method','vol'); await ready();
    assert.match(p.url(),/penalty=1/);
    await cmd('method','comove'); await ready();
    assert.equal(await find('penalty').inputValue(),'1');
    await find('penalty').selectOption('0.5');
    await ready();
    await cmd('win',250); await ready();
    await cmd('method','dtw'); await ready();
    await cmd('method','shape'); await ready();
    await cmd('method','vol'); await ready();
    for (const win of ['turn',20,60,120]) {
      await cmd('win',win); await ready();
    }
    await cmd('preset',1); await ready();
    assert.equal(await weights.count(),2);
    assert.equal(await weights.nth(0).inputValue(),'60');
    assert.equal(await weights.nth(1).inputValue(),'40');
    await cmd('find',2);
    const search=p.locator('input[aria-label="Find a leg"]');
    await search.fill('EUR/USD'); await search.press('Enter');
    await ready();
    assert.equal(await weights.count(),0);
    assert.deepEqual(await p.locator('.ag-leg-id b').allTextContents(),['SPX','US10Y','EURUSD']);
    await cmd('find',2); await search.fill('VIX'); await search.press('Enter');
    await ready();
    assert.equal(await find('book').isDisabled(),true);
    assert.match(await p.locator('.ag-ma-panel').innerText(),/non-investable/);
    await cmd('remove',2); await ready();
    await cmd('find',1); await search.fill('US2Y10Y'); await search.press('Enter');
    await ready();
    assert.equal(await find('book').isDisabled(),true);
    const all=idx.universe.filter(m=>m.packed).map(m=>m.symbol);
    for (const [i,syms] of [
      [0,['SPX','US10Y','DXY']], [2,['SPX','US10Y','BRENT']], [3,['SPX','DXY','GOLD']],
      [4,['NKY','USDJPY','JP10Y']], [5,['KOSPI','USDKRW','US10Y']],
      [6,[all.includes('SOX')?'SOX':'NDX','US10Y','DXY']]
    ]) {
      await cmd('preset',i);
      assert.deepEqual(await p.locator('.ag-leg-id b').allTextContents(),syms);
      const missing=syms.find(sym=>!all.includes(sym));
      if (missing) {
        await p.waitForSelector('.ag-stage [role=alert]');
        assert.match(await p.locator('.ag-stage').innerText(),new RegExp(missing));
        assert.equal(await p.locator('.ag-svg').count(),0);
      } else await ready();
    }
    await p.click('[data-value=basket]'); await p.waitForSelector('.ag-svg');
    assert.equal(new URL(p.url()).hash,'');
    assert.equal(await p.locator('.ag-legs button').count(),6);
    await close();
  }
}
(async()=>{
  try {
    if(tmp) execFileSync(process.env.PYTHON||'python',['-c',
      'import runpy,sys,pathlib; m=runpy.run_path(sys.argv[1]); m["write"](pathlib.Path(sys.argv[2]),m["make_edition"]())',
      fixture,dir],{cwd:root});
    browser=await chromium.launch(process.env.CHROMIUM?{executablePath:process.env.CHROMIUM}:{});
    await gateChecks();await charts();await multiCharts();
    console.log('PASS · access, edition integrity, charts, Multi, Portfolio, shared views and tab changes');
  }finally{
    await browser?.close();
    if(tmp) rmSync(tmp,{recursive:true,force:true});
  }
})().catch(err=>{console.error(err);process.exitCode=1;});
