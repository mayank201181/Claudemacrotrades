// node research/c07/g2/phone.cjs /path/to/derived-output [screenshot-folder]
// Run test_alignment.py --out first. Browser traffic stays in this process.
const {chromium} = require('playwright');
const fs = require('node:fs');
const path = require('node:path');
const assert = require('node:assert/strict');
const [dir,images] = process.argv.slice(2);
const meta = JSON.parse(fs.readFileSync(path.join(dir,'meta.json')));
async function check(browser, theme){
  const ctx=await browser.newContext({viewport:{width:390,height:844},isMobile:true,hasTouch:true,colorScheme:theme});
  const page=await ctx.newPage(), errors=[];
  page.on('pageerror',e=>errors.push(e.message));
  await page.route('**/*', route=>{
    const url=new URL(route.request().url());
    if(url.host==='desk.invalid') return route.fulfill({contentType:'text/html',
      body:'<meta name="viewport" content="width=device-width, initial-scale=1"><main style="padding:12px"></main>'});
    const name=url.pathname.split('/seasonality-data/')[1];
    if(name!=='meta.json' && !Object.hasOwn(meta.sha256,name)) return route.abort();
    return route.fulfill({contentType:'application/json',path:path.join(dir,name),headers:{'Access-Control-Allow-Origin':'*'}});
  });
  await page.goto('https://desk.invalid/');
  await page.addStyleTag({path:'site/style.css'});
  await page.addScriptTag({path:'site/seasonality.js'});
  await page.evaluate(()=>window.MacroDeskSeasonality.render(document.querySelector('main'),
    {active:()=>true,esc:v=>String(v).replaceAll('<','&lt;')}));
  const verify=async label=>{
    await page.locator('.ss-month summary').first().click();
    const item=page.locator('.ss-pairs li').first();
    await item.scrollIntoViewIfNeeded();
    const {width,bad,draws,boxes}=await page.evaluate(()=>({
      width:document.documentElement.scrollWidth,
      bad:/NaN|undefined|Invalid Date/.test(document.body.innerText),
      draws:document.querySelector('.ss-breadth')?.textContent,
      boxes:[...document.querySelectorAll('.ss-drawer,.ss-pairs li,.ss-blocks>div')].map(node=>{
        const {left,right}=node.getBoundingClientRect();return {left,right};
      })}));
    assert.equal(width,390);
    assert.equal(bad,false);
    assert.ok(boxes.length>0 && boxes.every(b=>b.left>=0 && b.right<=390),JSON.stringify(boxes));
    if(label!=='deep') assert.match(draws,/annual sign symmetry/);
    assert.match(await item.textContent(),/Original .*bp.*Matched .*bp/s);
    if(images) await page.screenshot({path:path.join(images,theme+'-'+label+'.png')});
  };
  for(const view of ['briefing','upcoming']){
    await page.click('[data-view="'+view+'"]');
    await page.click('[data-k=lb] [data-v="5"]');
    await page.click('[data-k=hit] [data-v="60"]');
    await page.locator('[data-compare]').first().click();
    await verify(view);
  }
  await page.click('[data-view=deep]');
  await verify('deep');
  assert.deepEqual(errors,[]);
  await ctx.close();
  console.log('390 px',theme,meta.asof,'Briefing, Upcoming, Deep dive passed');
}
(async()=>{
  const browser=await chromium.launch();
  try { for(const theme of ['light','dark']) await check(browser,theme); }
  finally { await browser.close(); }
})().catch(e=>{console.error(e);process.exitCode=1;});
