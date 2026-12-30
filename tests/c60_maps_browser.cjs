// Offline desk checks. Optional arguments: directory containing replay maps5.json or maps.json + vol.json, PNG directory.
// Screenshots are taken only from the supplied replay. Synthetic rows never enter a preview.
'use strict';
const assert = require('node:assert/strict');
const {existsSync,readFileSync,mkdirSync} = require('node:fs');
const path = require('node:path');
const {chromium} = require('playwright');
const [source,out] = process.argv.slice(2);
const site = path.resolve(__dirname,'../site');
const read = name=>JSON.parse(readFileSync(path.join(source,name)));
const terms = {gamma:['1W','2W','1M','2M','3M'],vega:['6M','1Y','2Y'],fva:['1M1M','2M1M','3M3M','6M6M'],
  correlation:['3M','6M','1Y'],spread:['3M','6M','1Y']};
const fixtureIndex={build_id:'b'.repeat(20),as_of:'2026-12-28'};
const rank=(value,p)=>({value,p,n:34,first:'2026-02-01'});
function fixture(fiveDay) {
  const doc={v:1,...fixtureIndex,preview:false,maps:{}};
  for (const [key,list] of Object.entries(terms)) {
    const maps=doc.maps[key]={};
    for (const t of list) {
      const looks=maps[t]={};
      for (const look of ['1Y','2Y']) {
        const missing=[{pair:'AUDJPY',reason:'No common IV date <img src=X>'}];
        const rows=['EURJPY','GBPJPY','AUDCHF','EURCHF','AUDCAD','GBPAUD','EURGBP','NZDJPY','NZDAUD'].map((pair,i)=>{
          const [a,b]=[[0,0],[0,0],[90,90],[90,90],[80,60],[60,35],[35,65],[50,50],[55,45]][i];
          const corr=key==='correlation';
          const extra=key==='gamma'?{range:2,premium:1,high_date:'2026-12-23',low_date:'2026-12-21',
            high_out:'2027-01-12',low_out:'2027-01-10',flat:rank(.51,20)}:key==='spread'?{rv:7}:corr?{realised:.25}:{};
          return {pair,score:100-a-b,watch:i<2?'Buy watch':i<5?'Sell watch':'Mixed',x:rank(corr ? .3 : 8,a),y:rank(corr ? .05 : .5,b),
            date:'2026-12-28',age:0,basis:'mixed',flags:i?[]:['Under 5 prints'],carry:pair.includes('JPY'),
            inputs:[{symbol:pair,tenor:t.slice(0,2),iv:8,n:i?10:3,forward:i?8:2,pool:1,
              ...(fiveDay?{days:4,first:'2026-12-22',last:'2026-12-28',last_iv:9+i,prints:30}:{})}],extra};
        });
        looks[look]={rows:t==='2Y'?[]:rows,missing};
      }
    }
  }
  return doc;
}

async function checkLayout(page,width) {
  const bounds=await page.evaluate(()=>{
    const boxes=[...document.querySelectorAll('.mp-chart svg text')].map(n=>n.getBoundingClientRect());
    return {
      overflow:document.documentElement.scrollWidth>innerWidth,
      overlaps:boxes.some((b,i)=>boxes.slice(i+1).some(a=>a.x<b.right && b.x<a.right && a.y<b.bottom && b.y<a.bottom)),
      n:document.querySelectorAll('.mp-label text').length,
      dots:document.querySelectorAll('.mp-dot').length,
      rows:document.querySelectorAll('.mp tbody tr').length
    };
  });
  assert.equal(bounds.overflow,false);
  assert.equal(bounds.overlaps,false);
  assert.equal(bounds.dots,bounds.rows);
  if (width===1280) assert.equal(bounds.n,bounds.dots);
  else assert(bounds.n>=Math.min(bounds.dots,3) && bounds.n<=4);
}

async function run(browser,width,dark,fiveDay,replay=false,full=true) {
  const page=await browser.newPage({viewport:{width,height:width>640?1100:1430},hasTouch:width===390,
    isMobile:width===390,colorScheme:dark?'dark':'light',timezoneId:'Asia/Singapore'});
  page.setDefaultTimeout(5000);
  const errors=[];
  page.on('pageerror',e=>errors.push(e.message));
  // Keep only the desk shell, access checks, lag calendar and Maps in this isolated test.
  const html=readFileSync(path.join(site,'index.html'),'utf8').replace(/<script[^>]*><\/script>/g,'')
    .replace(/<link[^>]*>/g,'').replace('</head>','<link rel="stylesheet" href="style.css"><link rel="stylesheet" href="maps.css">'+
      '<script src="lag.js"></script><script src="maps.js"></script><script src="app.js"></script></head>');
  const index=replay?read('vol.json'):fixtureIndex;
  const mapFile=fiveDay?'maps5.json':'maps.json';
  const doc=replay?read(mapFile):fixture(fiveDay);
  const otherFile=fiveDay?'maps.json':'maps5.json';
  const other=!replay?fixture(!fiveDay):existsSync(path.join(source,otherFile))?read(otherFile):null;
  const script=readFileSync(path.join(site,'maps.js'),'utf8');
  const useTheme=dark?'dark':'light';
  await page.addInitScript(([theme,asOf])=>{
    Date.now=()=>Date.parse(asOf+'T23:59:00Z');
    localStorage.setItem('theme2',theme);
    window.DASH_CONFIG={};
    const session={user:{id:'test'}};
    window.supabase={createClient:()=>({
      auth:{getSession:async()=>({data:{session}}),onAuthStateChange(){}},
      rpc:async name=>({data:name==='dash_index'?{digests:[],book:{}}:[]})
    })};
  },[useTheme,index.as_of]);
  let mode='ok';
  await page.route('**/*',route=>{
    const req=route.request(),url=new URL(req.url()),file=url.pathname;
    if (url.origin==='https://desk.invalid') {
      if (file==='/') return route.fulfill({contentType:'text/html',body:html});
      if (file==='/maps.js') return route.fulfill({contentType:'text/javascript',
        body:fiveDay?script:script.replace("edition = '5-day', fiveDay = true","edition = '1-day', fiveDay = false")});
      if (['/style.css','/maps.css','/app.js','/lag.js'].includes(file)) return route.fulfill({path:path.join(site,file)});
    }
    if (url.origin==='https://raw.githubusercontent.com' && file.includes('/vol-data/')) {
      const headers=req.headers();
      if (headers.authorization || headers.cookie || headers.referer) errors.push('private request');
      if (file.endsWith('/vol.json')) return route.fulfill({json:index});
      if (other && file.endsWith('/'+otherFile)) return route.fulfill({json:other});
      if (file.endsWith('/'+mapFile)) {
        if (url.searchParams.get('v')!==index.build_id) errors.push('wrong edition');
        if (mode==='missing') return route.fulfill({status:404});
        if (mode==='broken') return route.fulfill({body:'{"incomplete":'});
        if (mode==='mismatch') return route.fulfill({json:{...doc,build_id:'c'.repeat(20)}});
        if (mode==='damaged' || mode==='badWindow') {
          const damaged=structuredClone(doc);
          const row=damaged.maps.gamma['1M']['1Y'].rows[0];
          if (mode==='badWindow') row.inputs[0].days=2;
          else row.x.p=101;
          return route.fulfill({json:damaged});
        }
        return route.fulfill({json:doc});
      }
      errors.push('unexpected Vol request '+file);
    }
    return route.fulfill({status:404});
  });
  const open=()=>page.goto('https://desk.invalid/?tab=maps');
  const select=(k,t)=>page.selectOption('.mp select[data-key='+k+']',t);
  const tap=locator=>width===390?locator.tap():locator.click();
  const selected=async pair=>{
    assert.equal(await page.locator('.mp-panel h2').innerText(),pair);
    for (const selector of ['.mp-dot[aria-pressed=true]','.mp-label.mp-on','.mp tr[aria-current=true]'])
      assert.equal(await page.locator(selector).getAttribute('data-id'),pair);
  };
  try {
    if (!full) {
      // The live page: Gamma 1M alone, old or short-history pairs one tap away.
      await open();
      await page.locator('.mp-output').waitFor();
      assert.equal(await page.locator('[data-key=map],[data-key=term]').count(),0);
      const title=await page.locator('.mp-head h1').innerText();
      assert.match(title,/Gamma 1M/);
      assert.equal(title.includes('5-day median vol'),fiveDay);
      const note=await page.locator('.mp-note').innerText();
      assert.match(note,fiveDay?/5-session median.*about two days behind the market/:/one day’s median.*dots jump/);
      if (!replay && fiveDay) {
        for (const selector of ['.mp-inputs','.mp tr[aria-current=true]']) {
          const description=await page.locator(selector).innerText();
          assert.match(description,/median of 4 days, 22 to 28 Dec/);
          assert.match(description,/Latest 1-day IV 9.00%/);
        }
        assert.match(await page.locator('.mp-inputs').innerText(),/30 prints[\s\S]*3 prints · 2 forward/);
        await tap(page.locator('.mp tr[data-id=AUDCAD]'));
        assert.match(await page.locator('.mp-inputs').innerText(),/Latest 1-day IV 13.00%/);
      }
      const all=doc.maps.gamma['1M']['1Y'].rows, now=all.filter(r=>r.age<=7 && r.x.n>=20);
      assert.equal(await page.locator('.mp-dot').count(),now.length);
      await checkLayout(page,width);
      if (replay && out) await page.screenshot({path:path.join(out,'live-'+width+'.png')});
      await select('show','all');
      assert.equal(await page.locator('.mp-dot').count(),all.length);
      await checkLayout(page,width);
      if (other) {
        // The Vols box swaps the file and keeps the other choices.
        const vols=page.locator('[data-key=vols]');
        const count=d=>d.maps.gamma['1M']['1Y'].rows.length;
        for (const [k,d] of [[fiveDay?'1-day':'5-day',other],[fiveDay?'5-day':'1-day',doc]]) {
          assert.notEqual(await vols.inputValue(),k);
          await select('vols',k);
          await page.waitForFunction(k=>document.querySelector('.mp-note') && document.querySelector('[data-key=vols]').value===k &&
            /5-day median vol/.test(document.querySelector('.mp-head h1').textContent)===(k==='5-day'),k);
          assert.equal(await page.locator('[data-key=show]').inputValue(),'all');
          assert.equal(await page.locator('.mp-dot').count(),count(d));
          await checkLayout(page,width);
        }
      }
      assert.deepEqual(errors,[]);
      console.log(width,useTheme,mapFile,'Gamma 1M passed');
      return;
    }
    await page.addInitScript(t=>addEventListener('DOMContentLoaded',()=>Object.assign(window.MacroDeskMaps.shown,t)),terms);
    await open();
    await page.locator('.mp-output').waitFor();
    assert.equal(await page.locator('[data-tab=vol] + [data-tab=maps].active').count(),1);
    assert.equal(await page.locator('html').getAttribute('data-theme'),useTheme);
    for (const [key,list] of Object.entries(terms)) {
      await select('map',key);
      await select('show','all');
      if (replay) {
        await checkLayout(page,width);
        const selector='.mp tbody tr[data-id=EURUSD]';
        if (await page.locator(selector).count()) await tap(page.locator(selector));
        if (key==='correlation' && !await page.locator('.mp-dot').count()) await tap(page.locator('.mp-missing summary'));
        if (out && (width===1280 || ['gamma','fva'].includes(key))) {
          await page.evaluate(()=>scrollTo(0,0));
          await page.mouse.move(0,0);
          await page.screenshot({path:path.join(out,key+'-'+width+'.png')});
        }
        for (const t of list) {
          await select('term',t);
          await checkLayout(page,width);
        }
        continue;
      }
      await checkLayout(page,width);
      assert.equal(await page.locator('.mp-thin').count(),1);
      if (key==='gamma') assert.match(await page.locator('.mp-flat').innerText(),/Next session flat.*[\s\S]*High[\s\S]*Low/);
      if (key==='correlation') assert.match(await page.locator('.mp-note').innerText(),/refer to correlation/);
      if (key==='spread') assert.match(await page.locator('.mp-note').innerText(),/daily closes, not fixings; ATM vol, not a swap strike/);
      if (key==='vega') assert.match(await page.locator('.mp-axis').first().innerText(),/6M IV \/ 3M IV/);
      await tap(page.locator('.mp-dot[data-id=AUDCAD] .mp-mark'));
      await selected('AUDCAD');
      await tap(page.locator('.mp tr[data-id=EURJPY]'));
      await selected('EURJPY');
      await tap(page.locator('.mp-dot[aria-pressed=true] .mp-mark'));
      await selected('GBPJPY');
      await tap(page.locator('.mp tr[data-id=EURGBP]'));
      await selected('EURGBP');
      await checkLayout(page,width);
      await select('look','2Y');
      await select('quadrant','LL');
      assert.equal(await page.locator('.mp-dot').count(),2);
      await tap(page.locator('.mp-currencies summary'));
      await tap(page.locator('[data-ccy=GBP]'));
      assert.equal(await page.locator('.mp-dot').count(),1);
      await tap(page.locator('[data-ccy=EUR]'));
      assert.equal(await page.locator('.mp-dot').count(),2);
      await checkLayout(page,width);
      await tap(page.locator('[data-ccy=""]'));
      await select('quadrant','all');
      await select('look','1Y');
      await tap(page.locator('.mp-missing summary'));
      assert.equal(await page.locator('.mp img').count(),0);
      for (const t of list) {
        await select('term',t);
        await checkLayout(page,width);
      }
    }
    if (!replay) {
      for (mode of ['missing','broken','mismatch','damaged',...(fiveDay?['badWindow']:[])]) {
        await open();
        await page.locator('.mp [role=alert]').waitFor();
        assert((await page.locator('.mp [role=alert]').innerText()).includes(mapFile+' is missing'));
        assert.equal(await page.locator('.mp-dot').count(),0);
      }
      mode='ok';
      await tap(page.locator('.mp [role=alert] button').first());
      await page.locator('.mp-output').waitFor();
      mode='missing';
      await open();
      await tap(page.locator('.mp [role=alert] [data-other]'));
      await page.locator('.mp-output').waitFor();
    }
    assert.deepEqual(errors,[]);
    console.log(width,useTheme,mapFile,replay?'local files':'fixtures','passed');
  } catch (e) {
    console.error(errors,(await page.locator('body').innerText()).slice(0,650));
    throw e;
  } finally {
    await page.close();
  }
}

(async()=>{
  const browser=await chromium.launch();
  try {
    for (const fiveDay of [true,false]) for (const dark of [false,true]) {
      await Promise.all([390,1280].map(async width=>{
        await run(browser,width,dark,fiveDay,false,false);
        await run(browser,width,dark,fiveDay);
      }));
    }
    if (source) {
      if (out) mkdirSync(out,{recursive:true});
      const fiveDay=existsSync(path.join(source,'maps5.json'));
      await run(browser,1280,false,fiveDay,true,false);
      await run(browser,390,true,fiveDay,true,false);
      await run(browser,1280,false,fiveDay,true);
      await run(browser,390,true,fiveDay,true);
    }
  } finally { await browser.close(); }
})().catch(e=>{console.error(e);process.exitCode=1;});
