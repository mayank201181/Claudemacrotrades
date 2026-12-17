// Offline public edition from spot.py --preview. No credentials, requests or live site.
const {chromium}=require('playwright');
const assert=require('node:assert/strict');
const path=require('node:path');
const fs=require('node:fs');
const [edition,output]=process.argv.slice(2);
const host='https://fixture.invalid', branch='/mayank201181/Claudemacrotrades/analogs-data/';
const page=`<!doctype html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
  <link rel="stylesheet" href="style.css"><link rel="stylesheet" href="analogs.css"></head><body><main></main>
  <script src="analogs-portfolio.js"></script><script src="analogs-multi.js"></script><script src="analogs.js"></script>
  <script>MacroDeskAnalogs.render(document.querySelector('main'),{esc:v=>String(v??''),store:()=>'',active:()=>true})</script></body></html>`;
async function check(browser,theme) {
  const p=await browser.newPage({viewport:{width:390,height:844},colorScheme:theme,isMobile:true,hasTouch:true});
  p.setDefaultTimeout(60000);
  const errors=[];
  p.on('pageerror',e=>errors.push(e.message));
  await p.route('**/*',r=>{
    const u=new URL(r.request().url()), f=u.pathname;
    if (u.origin===host && f==='/') return r.fulfill({body:page,contentType:'text/html'});
    if (u.origin===host && /^\/(style|analogs[-\w]*)\.(css|js)$/.test(f)) return r.fulfill({path:path.join('site',f)});
    if (u.hostname==='raw.githubusercontent.com' && f.startsWith(branch)) return r.fulfill({path:path.join(edition,f.slice(branch.length))});
    return r.abort();
  });
  const capture=async (name,selector)=>{
    const q=p.locator(selector).first();
    await q.waitFor();
    await q.evaluate(el=>el.scrollIntoView({block:'start'}));
    const width=await p.evaluate(()=>document.documentElement.scrollWidth);
    assert.equal(await p.evaluate(()=>document.characterSet),'UTF-8');
    assert.equal(width,390,name);
    assert.equal(await q.evaluate(el=>el.scrollWidth<=el.clientWidth+1),true,name);
    if (output) await p.screenshot({path:path.join(output,theme+'-'+name+'.png')});
  };
  await p.goto(host);
  await p.click('.ag-episodes summary');
  await capture('asset','.ag-episodes');
  await p.click('[data-value=basket]');
  await p.click('.ag-episodes summary');
  const context=JSON.parse(fs.readFileSync(path.join(edition,'index.json'))).analog_context;
  assert.ok((await p.locator('.ag-episodes summary').textContent()).includes(`${context.distinct} dates from ${context.appearances} appearances`));
  await capture('basket','.ag-episodes');
  await p.locator('[data-episode]').first().click();
  await p.waitForSelector('.ag-selected');
  await p.click('[data-value=multi]');
  await p.click('.ag-episode-slot > button');
  await capture('multi','.ag-episodes');
  await p.locator('[data-episode]').first().click();
  await p.waitForSelector('.ag-selected');
  await p.click('[data-ma=book]');
  await capture('risk','[data-table=covariance]');
  assert.equal(await p.locator('.ag-risk-levels').count(),5);
  await p.click('[data-value=macro]');
  for(const design of ['broad','percentiles','long']) {
    await p.click('[data-set=panel][data-value='+design+']');
    await p.click('.ag-blocks > summary');
    await p.locator('.ag-blocks details summary').first().click();
    await p.locator('.ag-blocks details summary').last().click();
    await capture('blocks-'+design,'.ag-blocks');
    await capture('omission-'+design,'.ag-blocks h4:nth-of-type(2)');
  }
  assert.deepEqual(errors,[]);
  await p.close();
  console.log(theme,'10 states at 390px');
}
(async()=>{
  const browser=await chromium.launch(process.env.CHROMIUM?{executablePath:process.env.CHROMIUM}:{});
  try { for(const theme of ['light','dark']) await check(browser,theme); }
  finally { await browser.close(); }
})().catch(e=>{console.error(e);process.exitCode=1;});
