// Offline, no dashboard session. Pass directories containing <tab>/ publications,
// <tab>/attention.json (and any rebuilt tab files), and an output outside the checkout.
// node tests/c11_attention_browser.cjs PUBLIC EDITIONS OUTPUT [tab ...]
'use strict';
const { chromium } = require('playwright');
const assert = require('node:assert/strict');
const { existsSync, mkdirSync, readFileSync } = require('node:fs');
const path = require('node:path');
const [base, editions, out, ...tabs] = process.argv.slice(2);
const site = path.join(__dirname,'..','site');
const modules = {cftc:'Cftc', trend:'Trend', technicals:'Technicals', countries:'Countries', analogs:'Analogs', attention:'Attention'};
const stub = `window.supabase={createClient:()=>({
  auth:{getSession:async()=>({data:{session:null}}),onAuthStateChange(){},signOut:async()=>({})},
  rpc:async fn=>fn==='dash_all_access'||fn==='dash_scan_access'
    ? new Promise(resolve=>{window.approve=()=>resolve({data:'approved'})})
    : {data:{book:{},digests:[]}}
})};`;
const file = (tab, name) => {
  const own = path.join(editions,tab,name);
  return existsSync(own) ? own : path.join(base,tab,name);
};
const rows = tab => JSON.parse(readFileSync(file(tab,'attention.json'))).rows;

// Fixed, synthetic editions for the full dashboard. No private session or live calendar needed.
const stamp = {built_at:'2026-12-18T06:15:00+08:00',as_of:'2026-12-18'};
const reading = {tab:'trend',id:'SAMPLE',label:'Example FX',signal:'EXTREME HIGH',score:96.5,obs_date:'2026-12-17',
  reason:'Sample',x:{},stale:false,places:[{date:'2026-12-17',pct:0,name:'LONGESTNAME'},{date:'2026-12-11',pct:100,name:'USDINR',late:true}]};
const count = {...reading,tab:'technicals',id:'EURJPY',label:'EURJPY · Weekly Extreme count, low side',signal:'CONFLUENCE',
  places:[{date:'2026-12-17',pct:3.9}],x:{frame:'W',n:900,n_low:10,n_high:0,direction:-1}};
// A rare stay (attention/stays.py). Made-up numbers, the full shape.
const plain = 'EURJPY has spent 41 sessions in the bottom tenth of its 52-week range, since 28 October, with 2 closes outside it. 87 of 106 such stays since 1999 ended sooner.';
const stay = {market:'EURJPY',side:'low',day:41,start:'2026-10-28',asof:'2026-12-17',unit:'%',
  left:{n:87,label:'ended before day 41 (82%)',text:['First 5 sessions after the last close in the zone: +3.1%, up in 81 of 87.']},
  right:{n:19,label:'reached day 41 (18%)',text:['Next 5 sessions from there: 12 up (+0.8%), 7 down (−0.7%). Average +0.2%, worst −7.3%.']},
  note:'Sizes in brackets are medians.',other:[['Positioning','<img src=x> Speculators are near their smallest net long.'],['Company','Euro at its weak end against 7 of 11 currencies: '+'USD day 67, '.repeat(6)]],
  combo:['Same end, positioning and season together','30 October 2008: −10.1% after 10 sessions, +22.3% after 60.'],
  regime:[['Our dollar basket above its 50-day average','10 of the 19 cases, 4 up after 10 sessions']],now:['below','above','flat'],reached:true,
  table:[['2018-09-06',56,.5,-11.1,-31.8,'above','cross','inv.'],['2016-01-08',101,-.2,null,0,'below','above','flat']],foot:'Closes to 17 December 2026.'};
const hist = {n:22,median_sd:-.4,up:7,down:15,read:'nothing',role:'own',unit:'%',base_n:690,base_median_sd:.08,
  without_n:146,without_median_sd:-.03,as_of:'2026-12-15'};
const reports = {
  'desk_attention.json':{...stamp,count:2,rows:[reading,{...count,plain,stay}]},
  'potential_trades.json':{...stamp,count:3,desk_checked:2,additional_changes:2,rows:[
    {...reading,desk_rank:2,watch:'A second close below the five-day average.',catalysts:[
      {kind:'meeting',what:'BoE',when:'2026-12-24',hist},
      {kind:'data',what:'AU CPI',when:'2026-12-23',hist:{...hist,n:19,up:5,down:14}},
      {kind:'data',what:'AU wages',when:'2026-12-24',hist:{...hist,n:19,up:5,down:14}},
      {kind:'momentum',what:'5d MA turned',hist:null},
      {kind:'runup',what:'Run-up 1.8σ',hist},
    ]},
    {...reading,tab:'cftc',id:'JPY',x:{instrument:'USDJPY'},signal:'FLIP',label:'Example change',
      score:53.4,watch:'A follow-through reading.',catalysts:[
      {kind:'data',what:'AU CPI',when:'2026-12-23',hist},
      {kind:'change',what:'CFTC flip',hist:null},
    ]},
    {...reading,tab:'technicals',label:'<img src=x>'+'X'.repeat(70),watch:'Expired prompt',catalysts:[
      {kind:'leader',what:'SPX turned first',lead:'SPX',hist:null},
      {kind:'seasonality',what:'Seasonal flips',hist:null},
    ],x:{frame:'H4',stale_after:'2026-12-17T23:59:59Z'}},
  ]},
};

async function checkPotential(p,width,reads,errors) {
  const box = p.locator('#scoresBody'), views = box.locator('.att-views button'), potential = views.nth(1);
  const width_ok = async name => assert.deepEqual(await box.evaluate(el=>[el,...el.querySelectorAll('*')].filter(e=>{
    const r=e.getBoundingClientRect();
    return e.clientWidth && (e.scrollWidth>e.clientWidth+1 || r.left < -1 || r.right > innerWidth+1);
  }).map(e=>e.className||e.tagName)),[],name+' '+width+'px');
  await box.locator('.att-table').waitFor();
  assert.deepEqual([...reads],['desk_attention.json']);
  assert.equal(await p.locator('#mainTabs button').filter({hasText:'Potential trades'}).count(),0);
  assert.deepEqual(await views.allTextContents(),['Attention','Potential trades']);
  assert.deepEqual(await box.locator('.att-table .att-places').allTextContents(),
    ['LONGESTNAME▼ LOW 0%USDINR▲ HIGH 100% 11 Dec','▼ LOW 4%']);
  assert.equal(await box.locator('.att-table .pill').last().textContent(),'▼ CONFLUENCE LOW');
  const fold = box.locator('details.att-about'), notes = fold.locator('p');
  assert.equal(await notes.first().isVisible(),false,'The notes start folded');
  assert.match(await fold.locator('summary').textContent(),/^How to read · built 2026-12-18 06:15 SGT/);
  await width_ok('Attention');
  await p.screenshot({fullPage:true,path:path.join(out,'attention-'+width+'.png')});
  await fold.locator('summary').click();
  assert.ok(await notes.last().isVisible());
  await width_ok('Notes');
  await p.screenshot({path:path.join(out,'notes-'+width+'.png')});
  await box.locator('.att-filters button').nth(1).click();
  assert.ok(await notes.first().isVisible(),'A filter must not fold the notes');
  await box.locator('.att-filters button').first().click();
  await fold.locator('summary').click();
  assert.equal(await notes.first().isVisible(),false);
  const card = box.locator('.st-card'), more = card.locator('button');
  assert.equal(await card.count(),1);
  assert.match(await card.textContent(),/^EURJPY has spent 41 sessions.*Closes to 17 Dec 2026$/);
  if (width===320) await more.press('Enter');
  else await more.click();
  assert.equal(await more.getAttribute('aria-expanded'),'true');
  const body = card.locator('.st-panel');
  assert.match(await body.textContent(),/split at day 41.*87ended before.*19reached.*Our dollar basket.*6 Sep 2018/);
  assert.deepEqual(await body.locator('.st-row').nth(2).locator('span').allTextContents(),['8 Jan 2016','101','−0.2','—','0.0','below','above','flat']);
  assert.equal(await body.locator('.st-same').count(),3);
  assert.equal(await body.locator('img').count(),0);
  assert.ok(await box.locator('.att-table').isVisible(),'Opening the card must not leave the list');
  await width_ok('Rare stay');
  await p.screenshot({fullPage:true,path:path.join(out,'stay-'+width+'.png')});
  await more.click();
  assert.ok(await body.isHidden());
  if (width===320) await potential.press('Enter');
  else await potential.click();
  const table = box.locator('.att-potential');
  await table.waitFor();
  assert.deepEqual([...reads],Object.keys(reports));
  assert.match(await box.textContent(),/Checked 2 desk rows and 2 other changes/);
  assert.equal(await potential.getAttribute('aria-pressed'),'true');
  assert.equal(await table.locator('tbody').count(),3);
  const first = table.locator('tbody').first();
  assert.match(await first.locator('.att-reading').textContent(),/Example FX.*EXTREME HIGH.*96\.5/);
  assert.match(await first.locator('.att-tag').first().textContent(),/BoE Thu 24 Dec/);
  assert.match(await first.locator('.att-history').first().textContent(),/5d median -0\.4σ · 7↑ 15↓ · n 22.*Without.*146.*Baseline.*690/);
  assert.equal(await first.locator('.att-tag').nth(1).locator('.pill').count(),2);
  assert.match(await first.locator('.att-history').nth(1).textContent(),/thin · n 19 · 5↑ 14↓/);
  assert.match(await first.locator('.att-history').nth(2).textContent(),/History unavailable/);
  assert.match(await first.locator('.att-watch').textContent(),/second close/);
  assert.equal(await table.locator('img').count(),0);
  assert.equal(await table.locator('tbody').last().locator('.att-history').count(),1);
  assert.match(await table.locator('tbody').last().textContent(),/Expired.*<img src=x>.*Check the source/);
  assert.doesNotMatch(await table.textContent(),/Expired prompt/);
  await width_ok('Potential trades');
  await p.screenshot({fullPage:true,path:path.join(out,'potential-'+width+'.png')});
  const source = box.getByLabel('All sources'), kind = box.getByLabel('All catalysts');
  await kind.selectOption('data');
  assert.equal(await table.locator('tbody:visible').count(),2);
  await source.selectOption('cftc');
  assert.match(await table.locator('tbody:visible').textContent(),/#2 .*JPY vs USD/);
  await box.getByLabel('Desk list only').check();
  assert.equal(await table.isVisible(),false);
  await source.selectOption('');
  assert.equal(await table.locator('tbody:visible').count(),1);
  await views.first().click();
  await box.locator('.att-table').waitFor();
  assert.equal(await table.count(),0);
  assert.deepEqual(errors,[]);
  console.log('attention',width+'px · potential trades, gate, dates, comparisons and width passed');
  await p.close();
}

async function run(browser, tab, width) {
  const phone = width <= 680;
  const short = tab==='trend' && width===320;
  const p = await browser.newPage({viewport:{width,height:short?568:phone?844:960},isMobile:phone,hasTouch:phone,
    colorScheme:width===320?'dark':'light',timezoneId:'Asia/Singapore'});
  p.setDefaultTimeout(8000);
  const errors = [], reads = new Set();
  if (tab==='attention') {
    await p.clock.setFixedTime(new Date('2026-12-18T00:00:00Z'));
    if (width===320) await p.addInitScript(()=>localStorage.setItem('theme2','dark'));
  }
  p.on('pageerror',e=>errors.push(e.message));
  await p.route('**/*', route => {
    const req = route.request(), url = new URL(req.url()), h = req.headers();
    if (url.origin==='https://desk.invalid') {
      if (url.pathname==='/config.js') return route.fulfill({contentType:'text/javascript',body:'window.DASH_CONFIG={}'});
      const asset = url.pathname==='/' ? 'index.html' : url.pathname.slice(1);
      return /^[\w.-]+\.(js|html|css)$/.test(asset) ? route.fulfill({path:path.join(site,asset)}) : route.abort();
    }
    if (url.hostname==='cdn.jsdelivr.net' && url.pathname.endsWith('/supabase.min.js'))
      return route.fulfill({contentType:'text/javascript',body:stub});
    if (url.hostname==='fonts.googleapis.com') return route.abort();
    const m = /^\/mayank201181\/Claudemacrotrades\/([a-z0-9-]+)-data\/([\w./-]+\.json)$/.exec(url.pathname);
    if (m?.[1]==='health' && m[2]==='health.json')
      return route.fulfill({json:{checked_utc:new Date().toISOString(),tabs:[{tab:modules[tab],status:'ok'}]}});
    if (url.origin !== 'https://raw.githubusercontent.com' || !m ||
        !(m[1]===tab || m[1]==='technicals-h4' && ['trend','technicals'].includes(tab)) || m[2].includes('..')) {
      errors.push('unexpected request');
      return route.abort();
    }
    if (tab==='attention' && Object.hasOwn(reports,m[2])) {
      if (h.referer || h.authorization || h.cookie || url.searchParams.has('k')) errors.push('non-public request');
      reads.add(m[2]);
      return route.fulfill({json:reports[m[2]],headers:{'access-control-allow-origin':'*'}});
    }
    if (m[2] === 'attention.json') {
      if (h.referer || h.authorization || h.cookie || url.searchParams.has('k')) errors.push('non-public request');
      reads.add(m[1]);
    }
    const target = file(m[1],m[2]);
    return existsSync(target) ? route.fulfill({path:target,headers:{'access-control-allow-origin':'*'}}) : route.abort();
  });
  // Trend is available via the full dashboard. Technicals also has a scan-only gate.
  const view = ['trend','attention'].includes(tab) ? 'all' : tab==='technicals' && width===320 ? 'scan' : tab;
  const keyed = ['all','scan','analogs'].includes(view);
  if (view==='all') await p.addInitScript(t=>localStorage.setItem('tab',t),tab);
  await p.goto('https://desk.invalid/?view='+view+(keyed?'&k=offline':''));
  if (keyed) await p.waitForFunction(()=>window.approve);
  else await p.locator('#visitorName').waitFor();
  assert.equal(reads.size,0);
  assert.equal(await p.locator('.at-strip').count(),0);
  if (keyed) await p.evaluate(()=>window.approve());
  else {
    await p.fill('#visitorName','Synthetic visitor');
    await p.click('#nameForm button');
  }
  if (tab==='attention') return checkPotential(p,width,reads,errors);
  const strip = p.locator('.at-strip');
  const docs = tab==='technicals' ? [tab,'technicals-h4'] : [tab];
  const inputs = docs.flatMap(rows);
  const n = Math.min(50,new Set(inputs.map(r=>r.id)).size), shown = Math.min(20,n);
  const selector = p.locator('.at-tabs');
  const tabsEnabled = tab !== 'trend';
  if (tabsEnabled) {
    await selector.waitFor();
    assert.ok(await p.locator('.at-main').isVisible());
    assert.ok(await strip.isHidden());
    if (tab==='technicals') await p.screenshot({path:path.join(out,'studies-'+width+'.png')});
    await selector.locator('[data-sub=attention]').press('Enter');
    assert.ok(await p.locator('.at-main').isHidden());
    assert.ok(await selector.evaluate(el=>el.scrollWidth<=el.clientWidth+1 && el.getBoundingClientRect().right<=innerWidth));
  }
  await strip.waitFor({state:'visible'});
  if (tab==='technicals') await p.waitForFunction(()=>{
    const text = document.querySelector('.at-info')?.textContent;
    return text?.includes('D/W') && text.includes('4H');
  });
  assert.deepEqual(reads,new Set(docs));
  assert.deepEqual(errors,[]);
  const visible = p.locator('.at-row:visible');
  assert.equal(await visible.count(),shown,tab);
  const checkWidth = async () => {
    const defects = await strip.evaluate(box=>[box,...box.querySelectorAll('*')].filter(e =>
      e.clientWidth && (e.scrollWidth>e.clientWidth+1 || e.getBoundingClientRect().right>innerWidth+1))
      .map(e=>e.className));
    assert.deepEqual(defects,[],tab+' '+width+'px');
  };
  await checkWidth();
  await p.mouse.move(0,0);
  if (tabsEnabled) await p.screenshot({path:path.join(out,tab+'-attention-'+width+'.png')});
  await strip.screenshot({path:path.join(out,tab+'-'+width+'.png')});
  if (n>20) {
    await p.locator('.at-more').press('Enter');
    assert.equal(await visible.count(),n);
    await checkWidth();
  }
  if (!n) return p.close();
  const labels = await visible.locator('.at-label').allTextContents();
  const selected = labels.map(label=>inputs.find(r=>r.label===label));
  assert.equal(new Set(selected.map(r=>r.id)).size,n);
  const jumps = new Set();
  let hasStale = false, previous = Infinity;
  for (const [i,r] of selected.entries()) {
    const item = visible.nth(i);
    const stale = await item.evaluate(b=>b.classList.contains('at-stale'));
    assert.ok(!hasStale || stale,'stale rows last');
    if (stale!==hasStale) previous=Infinity;
    assert.ok(r.score<=previous);
    previous=r.score;
    hasStale=stale;
    assert.equal(await item.locator('.at-chip').textContent(),r.signal);
    assert.equal(await item.locator('.at-score').textContent(),r.score.toFixed(1));
    assert.equal(await item.locator('.at-pctl').textContent(),r.pctl==null?'—':r.pctl.toFixed(1));
    const observed = await item.locator('.at-date').textContent();
    assert.ok(observed.startsWith(r.obs_date));
    if (stale) assert.match(observed,/stale.*\d/);
    // Test every destination at the requested phone size and each available frame elsewhere.
    const frame = r.x.frame || tab;
    if (width!==390 && jumps.has(frame)) continue;
    jumps.add(frame);
    if (short) await item.press('Enter');
    else await item.click();
    if (tabsEnabled) {
      assert.ok(await p.locator('.at-main').isVisible());
      assert.ok(await strip.isHidden());
    }
    if (tab==='cftc') {
      await p.locator('tr.at-target').waitFor();
      assert.equal(await p.locator('tr.at-target').getAttribute('data-id'),r.id);
      assert.ok(await p.locator('tr.at-target + tr.detail').count());
    } else if (tab==='trend') {
      assert.equal(await p.locator('tr.at-target .tl-name').getAttribute('data-full'),r.id);
      assert.ok(await p.locator('tr.at-target').evaluate(el=>{
        const y = el.getBoundingClientRect().top;
        return el === document.activeElement && y >= document.querySelector('.topbar').getBoundingClientRect().bottom && y < innerHeight;
      }), 'Focused market must be visible below the sticky controls');
    } else if (tab==='countries') {
      assert.equal(await p.locator('.cty-row.at-target').getAttribute('data-k'),r.id);
    } else if (tab==='analogs') {
      await p.locator('.ag-stage .ag-svg').waitFor();
      assert.equal(await p.locator('.ag-picker > select').inputValue(),r.id);
      for (const key of ['win','method','forward']) {
        assert.equal(await p.locator('[data-set='+key+'][aria-pressed=true]').getAttribute('data-value'),r.x[key]);
      }
    } else if (r.x.frame==='H4') {
      await p.locator('.at-target').waitFor();
      if (await p.locator('[data-card-title].at-target').count()) {
        assert.equal(await p.locator('[data-picker]').inputValue(),r.id);
        assert.match(await p.locator('[data-content]').textContent(),/4-hour overview unavailable/);
      } else assert.equal(await p.locator('.at-target [data-open]').getAttribute('data-open'),r.id);
    } else {
      await p.locator('[data-card-title]').waitFor();
      assert.equal(await p.locator('[data-picker]').inputValue(),r.id);
      assert.equal(await p.locator('tr.at-target').getAttribute('data-card-study'),r.x.study);
    }
    if (tabsEnabled) await selector.locator('[data-sub=attention]').click();
  }
  assert.deepEqual(errors,[]);
  console.log(tab,width+'px',n+' rows, '+await p.locator('.at-stale').count()+' stale,',
    width===390?n:jumps.size,'jumps verified');
  await p.close();
}

(async () => {
  mkdirSync(out,{recursive:true});
  const browser = await chromium.launch({headless:true});
  try {
    for (const tab of tabs.length ? tabs : Object.keys(modules))
      for (const width of tab==='attention'?[320,390,540,541,860,861,1280]:[390,1280,320]) await run(browser,tab,width);
  } finally { await browser.close(); }
})().catch(err=>{ console.error(err); process.exitCode=1; });
