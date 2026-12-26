// Offline Playwright check. node tests/c13_attention_browser.cjs EDITIONS OUTPUT
// EDITIONS contains enriched <tab>/attention.json and attention/desk_attention.json.
'use strict';
const {chromium} = require('playwright');
const assert = require('node:assert/strict');
const {existsSync,readFileSync,mkdirSync} = require('node:fs');
const path = require('node:path');
const [editions,out]=process.argv.slice(2);
const site = path.join(__dirname,'..','site');
const read = name => JSON.parse(readFileSync(path.join(editions,name+'.json')));
const desk=read('attention/desk_attention'), strip=read('cftc/attention');

async function run(browser,width) {
  const mobile=width<=540;
  const page=await browser.newPage({viewport:{width,height:mobile?844:950},hasTouch:mobile,isMobile:mobile,
    colorScheme:width===320?'dark':'light',timezoneId:'Asia/Singapore'});
  const errors=[];
  page.on('pageerror',e=>errors.push(e.message));
  await page.route('**/*', route=>route.request().url()==='https://desk.invalid/'?
    route.fulfill({contentType:'text/html',body:'<meta name="viewport" content="width=device-width,initial-scale=1"><main></main>'}):
    route.abort());
  const start=async()=>{
    await page.goto('https://desk.invalid/');
    await page.addStyleTag({path:path.join(site,'style.css')});
    for (const script of ['attention-strip','attention']) await page.addScriptTag({path:path.join(site,script+'.js')});
    await page.evaluate(([d,s])=>{
      const main=document.querySelector('main');
      window.jumped=false;
      window.fetch=async()=>({ok:true,json:async()=>d});
      window.desk=async()=>{ await MacroDeskAttentionTab.render(main,{active:()=>true}); main.querySelector('[data-view=desk_attention]').click(); };
      window.strip=()=>MacroDeskAttention.create('cftc',()=>true)(main,[{
        built:s.built_at,read:()=>s,match:()=>true,lag:()=>0,
      }],()=>{window.jumped=true;});
    },[desk,strip]);
  };
  const size=async label=>{
    const bad=await page.evaluate(()=>{
      const errors=[];
      for (const el of document.querySelectorAll('html,body,main,main *')) {
        if (!el.clientWidth || !el.getClientRects().length || el.tagName==='SELECT') continue;
        const r=el.getBoundingClientRect();
        if (el.scrollWidth>el.clientWidth+1 || r.right>innerWidth+1 || r.left< -1)
          errors.push([el.className||el.tagName,el.clientWidth,el.scrollWidth,Math.round(r.right)]);
      }
      return errors.slice(0,10);
    });
    assert.deepEqual(bad,[],label+' at '+width+'px');
  };
  const press=el=>mobile?el.tap():el.click();
  await start();
  for (const view of ['desk','strip']) {
    await page.evaluate(view=>window[view](),view);
    const b=page.locator('.af-value:visible').first(), horizon=page.locator('.af-switch [aria-pressed=true]');
    await b.waitFor();
    assert.equal(await horizon.textContent(),view==='desk'?'5d':'10d');
    await size(view);
    await press(b);
    const panel=page.locator('.af-panel:visible');
    await panel.waitFor();
    assert.equal(await panel.locator('[role=cell]').count(),18);
    assert.equal(await panel.locator('.af-chosen').count(),1);
    await size(view+' expanded');
    if ([320,390,1280].includes(width)) {
      await page.screenshot({path:path.join(out,view+'-'+width+'.png')});
    }
    await press(page.locator('.af-switch button').last());
    assert.equal(await panel.locator('.af-chosen').getAttribute('data-days'),'10');
    await size(view+' 10d');
    await b.press('Enter');
    await panel.waitFor({state:'hidden'});
    assert.ok(!await page.evaluate(()=>window.jumped));
    if (width === 320 || width === 1280) {
      // Exercise the longest counts, unusual signals and empty cells too.
      const more=page.locator(view==='desk'?'.att-tab > button.ghost':'.at-more');
      if (await more.count()) await press(more);
      const summaries=page.locator('.af-value:visible');
      await summaries.evaluateAll(bs=>bs.forEach(b=>b.click()));
      assert.equal(await panel.count(),await summaries.count());
      await size(view+' all disclosures');
      assert.deepEqual(await panel.locator('.af-period [role=cell]:last-child').evaluateAll(
        cells=>cells.filter(cell=>{
          const range=document.createRange();
          range.selectNodeContents(cell);
          return range.getClientRects().length>1;
        }).map(cell=>cell.textContent)),[],view+' wrapped n');
      assert.ok(!await page.evaluate(()=>window.jumped));
    }
    if (view==='desk') {
      await start(); // Remember after a fresh page load, not just a redraw.
    } else {
      await press(page.locator('.at-row').first());
      assert.ok(await page.evaluate(()=>window.jumped));
    }
  }
  assert.deepEqual(errors,[]);
  console.log(width+'px · disclosure, 18 cells, persistence, jump and width passed');
  await page.close();
}


async function checkHybrid(browser,width) {
  const page=await browser.newPage({viewport:{width,height:840},isMobile:width<480,hasTouch:true});
  const errors=[], seen=[];
  page.on('pageerror',e=>errors.push(e.message));
  await page.route('**/*', route=>{
    const url=new URL(route.request().url());
    if (url.origin==='https://desk.invalid') return route.fulfill({contentType:'text/html',
      body:'<meta name="viewport" content="width=device-width,initial-scale=1"><main></main>'});
    const m=/^\/mayank201181\/Claudemacrotrades\/hybrid-data\/([A-Za-z0-9_./^-]+\.json)$/.exec(url.pathname);
    if (url.origin!=='https://raw.githubusercontent.com'||!m||m[1].includes('..')) return route.abort();
    seen.push(m[1]);
    return route.fulfill({path:path.join(editions,'hybrid',m[1]),headers:{'access-control-allow-origin':'*'}});
  });
  await page.goto('https://desk.invalid/');
  await page.addStyleTag({path:path.join(site,'style.css')});
  for (const script of ['lag','attention-strip','hybrid']) await page.addScriptTag({path:path.join(site,script+'.js')});
  await page.evaluate(()=>MacroDeskHybrid.render(document.querySelector('main'),{
    active:()=>true,store:()=>JSON.stringify({evMode:'attention'}),
    esc:x=>String(x).replace(/[<>&"]/g,''),
  }));
  const b=page.locator('tr[data-evrow] .af-value').first();
  await b.tap();
  const panel=page.locator('.af-panel:visible');
  assert.equal(await panel.locator('.af-pick option').count(),3);
  assert.equal(await panel.locator('[role=cell]').count(),18);
  assert.deepEqual(seen,['hybrid.json','evolving/attention/1Y.json']);
  for (const index of [1,2,0]) {
    await panel.locator('.af-pick').selectOption({index});
    assert.ok(await panel.evaluate(el=>el.scrollWidth<=el.clientWidth+1 &&
      el.getBoundingClientRect().right<=innerWidth+1 && document.documentElement.scrollWidth<=innerWidth+1));
  }
  await b.press('Space');
  await panel.waitFor({state:'hidden'});
  assert.equal(await page.locator('.hy-detailrow').count(),0);
  await page.locator('tr[data-evrow]').first().press('Enter');
  await page.locator('.hy-detailrow svg[role=img]').first().waitFor();
  assert.deepEqual(errors,[]);
  console.log(width+'px · Hybrid shortlist, both legs, joint and chart jump passed');
  await page.close();
}

(async()=>{
  mkdirSync(out,{recursive:true});
  const browser=await chromium.launch({headless:true});
  try {
    if (existsSync(path.join(editions,"hybrid/evolving/attention/1Y.json")))
      for (const width of [320,1280]) await checkHybrid(browser,width);
    for (const width of [320,390,768,980,981,1100,1280]) await run(browser,width);
  } finally {await browser.close();}
})().catch(error=>{console.error(error);process.exitCode=1;});
