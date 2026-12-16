// Offline 390px replay with pinned aggregate files. No URLs are loaded by Chromium.
const {readFileSync} = require('node:fs');
const {execFileSync} = require('node:child_process');
const path = require('node:path');
const {chromium} = require(require.resolve('playwright', {paths:[path.resolve('tests')]}));
const data = process.env.C06_CACHE || path.resolve(__dirname,'../../../../data');
const read = k => JSON.parse(readFileSync(path.join(data,k + '.json')));
const drivers=read('drivers/drivers'),laggards=read('drivers/laggards'),flows=read('flows/flows');
const html = '<meta name="viewport" content="width=device-width, initial-scale=1"><main></main>';
const tick = new Date(drivers.built_at);
tick.setUTCHours(17,0,0,0); // Singapore date rolled, NY close still outstanding.
const trial = async(browser, ref, colorScheme) => {
  const page = await browser.newPage({viewport:{width:390,height:844},isMobile:true,hasTouch:true,colorScheme});
  await page.route('**/*',r=>r.abort());
  await page.setContent(html);
  const script = name => ref
    ? execFileSync('git',['show',ref+':site/'+name],{encoding:'utf8'})
    : readFileSync(path.resolve('site',name),'utf8');
  for (const f of ['style.css','flows.css']) await page.addStyleTag({content:script(f)});
  for (const f of ['lag.js','cftc.js','flows.js','drivers.js']) await page.addScriptTag({content:script(f)});
  await page.evaluate(({d,l,f,t})=>{
    Date.now=()=>t;
    window.fetch=async url=>({ok:true,json:async()=>url.includes('flows-data')?f:url.includes('laggards')?l:d});
    const esc=s=>{const a=document.createElement('span'); a.textContent=s;return a.innerHTML;};
    window.MacroDeskDrivers.render(document.querySelector('main'),{store:()=>null,active:()=>true,esc});
  },{d:drivers,l:laggards,f:flows,t:+tick});
  await page.locator('.eqf-plot').waitFor();
  const check = await page.evaluate(({day,top})=>{
    const all=document.querySelector('main'), row=all.querySelector('.dv-box .row');
    return {width:document.documentElement.scrollWidth,
      headerUsesGlobalDate:row.textContent.includes(top),
      prematureNYBadge:!!window.MacroDeskLagLabel(day,'USDJPY'),
      laggardNotes:all.textContent.includes('level-matched'),
      explicitWeek: !!document.querySelector('.eqf caption'),
      invalidNumbers:/NaN|undefined|Infinity/.test(all.textContent),
      targets:document.querySelectorAll('tr[data-k]').length};
  },{day:drivers.input_dates.USDJPY, top:drivers.as_of});
  await page.locator('tr[data-k="NKY"]').tap();
  check.moveDateCells = await page.locator('.dv-detail tbody tr td:nth-child(8) .muted').count();
  check.expandedWidth = await page.evaluate(()=>document.documentElement.scrollWidth);
  await page.evaluate(t=>{Date.now=()=>t; document.querySelector('#dvRefresh').click();},
      Date.parse(laggards.built_at)+31*3600000);
  await page.locator('.eqf-plot').waitFor();
  check.flagsAfter31h = await page.locator('table.grid b').evaluateAll(ts=>
    ts.flatMap(t=>t.textContent.match(/\b(?:ARMED|TRIGGERED)\b/g)||[]).length);
  check.staleWarning=await page.locator('main').evaluate(el=>el.textContent.includes('Stale scan'));
  check.cacheRace = await page.evaluate(async()=>{
    const main = document.querySelector('main');
    const next = () => new Promise(r=>setTimeout(r,0));
    const render = () => window.MacroDeskDrivers.render(main,{active:()=>true,esc:String,store:()=>null});
    const future = Date.now()+3600000;
    Date.now = () => future;
    let release, label = 'older';
    window.fetch=async url=>{
      if (url.includes('laggards')) return label==='older' ? new Promise(done=>{release=done;}) : {ok:false};
      if (url.includes('flows-data')) return {ok:false};
      const d={targets:[],dollar:{regime:{tag:label}}};
      return {ok:true,json:async()=>d};
    };
    render();
    label='newer';
    render();
    await next();
    release({ok:false});
    await next();
    render();
    return document.querySelector('.dv-tag').textContent;
  });
  console.log(ref || 'working-tree',colorScheme,JSON.stringify(check));
  await page.close();
};
(async()=>{
  const browser=await chromium.launch();
  try {
    for(const ref of ['6ca027b',null]) for(const theme of ['light','dark']) await trial(browser,ref,theme);
  } finally {await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
