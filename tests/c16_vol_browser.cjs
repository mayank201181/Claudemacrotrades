// node tests/c16_vol_browser.cjs PATH_TO_REPLAY SCREENSHOT_DIRECTORY
// Exercise the app's name gate and the real Vol and Attention scripts offline.
'use strict';
const assert = require('node:assert/strict');
const {existsSync, mkdirSync, readFileSync} = require('node:fs');
const path = require('node:path');
const {chromium} = require('playwright');
const [root, out] = process.argv.slice(2);
const site = path.resolve(__dirname, '../site');
const report = JSON.parse(readFileSync(path.join(root, 'attention.json')));
const stamp = new Date(report.built_at);
const stub = 'window.supabase={createClient:()=>({auth:{getSession:async()=>({data:{session:null}}),onAuthStateChange(){}},rpc:async()=>({data:{}})})};';

async function run(browser, width) {
  const p = await browser.newPage({viewport:{width,height:width > 640 ? 960 : 844},
    isMobile:width<=640, hasTouch:width<=640, timezoneId:'Asia/Singapore'});
  await p.clock.setFixedTime(stamp);
  p.setDefaultTimeout(8000);
  const errors = [], requests = [];
  p.on('pageerror', err => errors.push(err.message));
  if (width===320) await p.addInitScript(()=>localStorage.setItem('theme2','dark'));
  await p.route('**/*', route=>{
    const req=route.request(), url=new URL(req.url()), headers=req.headers();
    if (url.origin==='https://desk.invalid') {
      if (url.pathname==='/config.js') return route.fulfill({contentType:'text/javascript',body:'window.DASH_CONFIG={}'});
      const name = url.pathname==='/' ? 'index.html' : url.pathname.slice(1);
      return /^[\w.-]+\.(js|html|css)$/.test(name) ? route.fulfill({path:path.join(site,name)}) : route.abort();
    }
    if (url.hostname==='cdn.jsdelivr.net' && url.pathname.endsWith('/supabase.min.js'))
      return route.fulfill({contentType:'text/javascript',body:stub});
    if (url.hostname==='fonts.googleapis.com') return route.abort();
    if (url.pathname.endsWith('/health-data/health.json'))
      return route.fulfill({json:{checked_utc:stamp.toISOString(),tabs:[{tab:'Vol',status:'ok'}]}});
    const match=/^\/mayank201181\/Claudemacrotrades\/vol-data\/([\w./-]+\.json)$/.exec(url.pathname);
    if (url.origin!=='https://raw.githubusercontent.com'||!match||match[1].includes('..')) {
      errors.push('unexpected request '+url.pathname);
      return route.abort();
    }
    if (headers.referer||headers.authorization||headers.cookie||url.searchParams.has('k')) errors.push('non-public request');
    requests.push(match[1]);
    const file=path.join(root,match[1]);
    return existsSync(file) ? route.fulfill({path:file,headers:{'access-control-allow-origin':'*'}}) : route.abort();
  });
  try {
    await p.goto('https://desk.invalid/?view=vol&sub=attention');
    await p.locator('#visitorName').waitFor();
    assert.equal(requests.length,0);
    await p.fill('#visitorName','Synthetic visitor');
    await p.click('#nameForm button');
    const scan=p.locator('.at-attention'),main=p.locator('.at-main');
    await scan.locator('.at-strip').waitFor();
    assert.ok(await main.isHidden());
    const visible=scan.locator('.at-row:visible');
    assert.equal(await visible.count(), Math.min(20,report.rows.length));
    assert.equal(await scan.locator('.af-switch').count(),0);
    const widthCheck=async()=>{
      const bad=await scan.evaluate(pane=>[pane,...pane.querySelectorAll('*')].filter(el=>
        el.clientWidth && (el.scrollWidth>el.clientWidth+1 || el.getBoundingClientRect().right>innerWidth+1))
        .map(el=>el.className || el.tagName));
      assert.deepEqual(bad,[],width+'px');
    };
    await widthCheck();
    await p.mouse.move(0,0);
    await p.screenshot({path:path.join(out,'vol-attention-'+width+'.png')});
    if(report.rows.length>20)await scan.locator('.at-more').click();
    const select=async(k,v)=>scan.locator('select[data-field='+k+']').selectOption(v);
    await select('scope','fx');
    assert.ok(await scan.locator('.vd-chips').isVisible());
    await scan.locator('[data-chip=usd]').click();
    await scan.locator('[data-chip=asia]').click();
    await widthCheck();
    await scan.locator('[data-chip=all]').click();
    await select('scope','cross');
    assert.ok(await scan.locator('.vd-chips').isHidden());
    const index=JSON.parse(readFileSync(path.join(root,'vol.json')));
    const fx=new Set(index.universe.filter(r=>r.asset_class==='fx').map(r=>r.symbol));
    assert.equal(await visible.count(),report.rows.filter(r=>!fx.has(r.x.instrument)).length);
    await select('scope','all');
    for (const k of ['Gamma','Vega','all']) {
      await select('kind',k);
      assert.equal(await visible.count(),report.rows.filter(r=>k==='all'||r.x.kind===k).length);
    }
    for (const [look,part] of Object.entries(report.lookbacks)) {
      await select('look',look);
      assert.equal(await visible.count(),part.rows.length);
      if(part.rows.length)assert.equal(await visible.first().locator('.at-label').textContent(),part.rows[0].label);
    }
    await select('look','full');
    await widthCheck();
    const kinds = new Set();
    for(const [i,row] of report.rows.entries()){
      if(width!==390&&kinds.has(row.x.kind))continue;
      const button=visible.nth(i);
      assert.equal(await button.locator('.at-label').textContent(),row.label);
      assert.equal(await button.locator('.at-score').textContent(),row.score.toFixed(1));
      const rank=await button.locator('.at-pctl').textContent();
      await button.click();
      const target=main.locator('tr.at-target');
      await target.waitFor();
      assert.ok(await scan.isHidden());
      assert.equal(await main.locator('[data-field=asset]').inputValue(),row.x.instrument);
      assert.equal(await main.locator('[data-field=tenor]').inputValue(),String(row.x.tenor));
      assert.equal(await main.locator('[data-field=mark]').inputValue(),'completed');
      assert.equal(await target.getAttribute('data-metric'),row.x.metric);
      assert.equal(await target.locator('td').nth(2).textContent(),rank);
      assert.ok(await target.evaluate(el=>el===document.activeElement && el.getBoundingClientRect().top>=
        document.querySelector('.topbar').getBoundingClientRect().bottom && el.getBoundingClientRect().bottom<=innerHeight));
      if(row.x.kind==='Gamma'&&!kinds.has('Gamma'))await p.screenshot({path:path.join(out,'vol-gamma-'+width+'.png')});
      kinds.add(row.x.kind);
      await p.locator('.at-tabs [data-sub=attention]').click();
      await scan.locator('.at-row').first().waitFor();
    }
    assert.equal(requests.filter(r=>r==='attention.json').length,1);
    assert.deepEqual(errors,[]);
    console.log(width, 'px',report.as_of,report.rows.length,'alerts, all histories, filters and jumps passed');
  }catch (err) {
    console.error(errors,requests, (await p.locator('body').innerText()).slice(0,350));
    await p.screenshot({path:path.join(out,'error-'+width+'.png')});
    throw err;
  }finally{await p.close();}
}
(async()=>{
  mkdirSync(out,{recursive:true});
  const browser=await chromium.launch({args:['--no-sandbox']});
  try {for(const width of [390,1280,320,780,781,980,981])await run(browser,width);}
  finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
