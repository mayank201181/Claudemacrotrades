// Offline Chromium at 390 px. Public pinned CFTC aggregate, synthetic Positioning data.
const {readFileSync} = require('node:fs');
const {execFileSync} = require('node:child_process');
const path = require('node:path');
const {chromium} = require(require.resolve('playwright',{paths:[path.resolve('tests')]}));
const data = process.env.C06_CACHE || path.resolve(__dirname,'../../../../data');
const read = name => JSON.parse(readFileSync(path.join(data,'cftc',name+'.json')));
const doc = read('cftc'), hist = read('hist');
const trial = async (browser, ref, colorScheme) => {
  const page = await browser.newPage({viewport:{width:390,height:844},isMobile:true,hasTouch:true,colorScheme});
  await page.route('**/*',r=>r.abort());
  const script = name => ref ? execFileSync('git',['show',ref+':site/'+name],{encoding:'utf8'}) : readFileSync('site/'+name,'utf8');
  await page.setContent('<meta name="viewport" content="width=device-width, initial-scale=1"><main></main>');
  await page.addStyleTag({content:script('style.css')});
  for(const file of ['cftc.js','positioning.js']) await page.addScriptTag({content:script(file)});
  const counts = await page.evaluate(async ({doc,hist})=>{
    const el = document.querySelector('main');
    const deps = {active:()=>true,store:()=>null,esc:String};
    const Native = Date;
    let now = Date.parse(doc.meta.generated), historyLoads = 0;
    window.Date = class extends Native {
      constructor(...argv){super(...(argv.length ? argv : [now]));}
      static now(){return now;}
    };
    const wait = ()=>new Promise(r=>setTimeout(r,0));
    const click = async selector=>{el.querySelector(selector).click();await wait();};
    const overflow = ()=>document.documentElement.scrollWidth>390;
    const out = {};
    window.fetch = async url=>({ok:true,json:async()=>{
      if (url.includes('hist.json')) {historyLoads++;return structuredClone(hist);}
      return structuredClone(doc);
    }});
    const render = ()=>window.MacroDeskCftc.render(el,deps);
    render(); await wait();
    out.datedRows = [...el.querySelectorAll('tr[data-id]')].filter(t=>t.cells[0].textContent.includes(doc.meta.report_date)).length;
    out.sparseMarked = el.querySelector('tr[data-id=NKY]').textContent.includes('Sparse');
    await click('tr[data-id=NKY]');
    out.longGapChartDrawn = !!el.querySelector('svg[role=img]');
    out.mobileOverflow = overflow();
    now += 31*60000;
    render(); await wait();
    out.loadsAfterExpiry = historyLoads;
    await click('#cfRefresh');
    out.refreshAutoChart = !!el.querySelector('svg[role=img]');
    hist.NKY.d[hist.NKY.d.length-1] = hist.NKY.d.at(-2);
    await click('#cfRefresh');
    if (!el.querySelector('[role=img]') && !el.textContent.includes('Chart unavailable')) {
      await click('tr[data-id=NKY]'); await click('tr[data-id=NKY]');
    }
    out.mismatchedHistoryDrawn = !!el.querySelector('svg[role=img]');
    const original = doc.meta.report_date;
    const synthetic = (key,d,net)=>({key,d,name:key,asset:'FX',grp:'FX',report:'tff',oi:200,
      g:Object.fromEntries(['lev','am','dealer','nc','cm'].map(k=>[k,{net,p3y:95,fz:3}]))});
    doc.rows=[synthetic('NEW',original,1),synthetic('OLD',doc.rows[0].prev,1),synthetic('MISSING',original,null)];
    await click('#cfRefresh');
    out.cotSummaryCounts = [...el.querySelectorAll('.stat .v')].slice(1).map(e=>e.textContent);
    now = Date.parse('2026-12-23T21:00Z');
    out.sevenDaysLate = window.MacroDeskCftc.freshness(original).state;
    now = Date.parse('2026-12-16T20:31Z');
    const row = (d, id, extra={})=>({d,id,market:'FX_UNIT',asset:'UNIT',label:'CFTC test',f:'W',kind:'spec',
      v:11,ext:1,pct:.94,read:'most long UNIT in 3 years',stale:false,...extra});
    const fresh = row('2026-12-14','new');
    const mixed = row('2026-12-14','mixed',{d4:'2026-11-24'});
    const snapshots = [null,
      {rows:[fresh,row(original,'old'),mixed]},
      {asof:'broken',rows:[row(original,'bad')]},
      {rows:[row('2026-12-15','us',{label:'US daily',market:'EQ_SPX',f:'D'})]},
      {rows:[fresh]}
    ];
    const rpc = async name=>{
      if(name==='dash_positioning_series') return {pts:[[original,2],[fresh.d,12]]};
      const snapshot=snapshots.shift();
      if(!snapshot)throw new Error('synthetic');
      return {asof:new Date(now).toISOString(), ...snapshot};
    };
    window.MacroDeskPositioning.render(el,{...deps,rpc});await wait();
    out.invalidTimeCold = el.textContent.includes('Invalid Date');
    await click('#posRefresh');
    out.posVisibleDate = el.querySelector('tr[data-series=new] td').textContent.includes(fresh.d);
    out.posOutliers = [...el.querySelectorAll('tr[data-jump]')].map(t=>t.dataset.jump);
    out.posSuperlative = el.textContent.includes('most long UNIT');
    out.pos10yrLabel = el.textContent.includes('10y pct');
    out.posOlderDateFlag = el.querySelector('tr[data-series=old]').textContent.includes('LATE');
    out.posMixedFlag = el.querySelector('tr[data-series=mixed]').textContent.includes('Mixed');
    out.posOverflow = overflow();
    await click('#posRefresh');
    out.badRefreshReplacedSnapshot = !!el.querySelector('tr[data-series=bad]');
    now = Date.parse('2026-12-16T20:40Z');
    await click('#posRefresh');
    out.usStaleBeforeClose = el.textContent.includes('stale by');
    now += 50*60000;
    await click('#posRefresh');
    await click('tr[data-series=new]');
    out.posRevisedChartDrawn = !!el.querySelector('svg[role=img]');
    now += 120*60000;
    window.MacroDeskPositioning.render(el,{...deps,rpc:async()=>({
      asof:new Date(now-120*60000).toISOString(),rows:[fresh]})});
    await wait();
    out.expiredCount = el.querySelector('.stat .v').textContent;
    return out;
  },{doc,hist});
  console.log(ref||'G7 fix',colorScheme,JSON.stringify(counts));
  await page.close();
};
(async()=>{
  const browser=await chromium.launch();
  try{
    for (const ref of ['6ca027b',null]) for(const theme of ['light','dark']) await trial(browser,ref,theme);
  }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
