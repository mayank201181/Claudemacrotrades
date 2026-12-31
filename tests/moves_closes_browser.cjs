// Offline authenticated UI. Generate the substitute session and reading inside the page.
const {chromium} = require('playwright');
const assert = require('node:assert/strict');
const path = require('node:path');
const root = path.join(__dirname,'..','site');

async function run(browser, mode) {
  const page = await browser.newPage({viewport:{width:390,height:844}});
  await page.route('**/*', route => route.fulfill({contentType:'text/html',
    body:'<!doctype html><meta charset="utf-8"><main></main>'}));
  await page.goto('https://desk.invalid/');
  for (const file of ['moves.js','chart-data.js']) await page.addScriptTag({path:path.join(root,file)});
  await page.evaluate(mode => {
    window.calls = 0;
    const reader = window.MacroDeskChartData;
    const session = mode === 'anonymous' ? null : {access_token:crypto.randomUUID(),user:{id:crypto.randomUUID()}};
    reader.configure({auth:{getSession:async()=>({data:{session}}),onAuthStateChange:fn=>{ window.authChanged=fn; }}},
      {},{shared:mode==='shared'});
    const last = '2026-12-23', built_at = last+'T22:00:00Z';
    const quote = {name:'Market',id:'M',last,group:'FX',unit:'%',move:Array(5).fill(.3),sigma:Array(5).fill(.6)};
    window.fetch = async (url,opts) => {
      if (url.startsWith('/api/moves/')) {
        window.calls++;
        if (mode === 'error') throw Error('Offline');
        if (!opts.headers.Authorization || opts.cache !== 'no-store') throw Error('Unsafe request');
        return Response.json({built_at:mode==='stale'?'':built_at,date:'latest',rows:{M:[Math.random(),'']}});
      }
      if (!url.includes('/moves.json?')) return new Response(null,{status:404});
      return Response.json({version:1,asof:last,built_at,horizons:[1,2,5,10,20],rows:[quote]});
    };
    MacroDeskMoves.tab(document.querySelector('main'),{active:()=>true});
  },mode);
  await page.locator('.mv-table tbody tr').first().waitFor();
  const heading = page.locator('.mv-table thead th').filter({hasText:'Close'});
  if (mode === 'member') {
    await heading.waitFor();
    await page.evaluate(()=>window.authChanged('SIGNED_OUT'));
  }
  assert.equal(await heading.count(),0);
  assert.equal(await page.evaluate(()=>window.calls),['anonymous','shared'].includes(mode)?0:1);
  await page.close();
}
(async () => {
  const browser = await chromium.launch();
  try { for (const mode of ['anonymous','shared','stale','error','member']) await run(browser,mode); }
  finally { await browser.close(); }
  console.log('Private column access and fallback passed');
})().catch(e=>{console.error(e);process.exit(1);});
