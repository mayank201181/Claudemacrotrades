// npm ci --prefix tests; node tests/technicals_render.cjs [sample_out] [repo/site]
'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const {JSDOM, VirtualConsole} = require('jsdom');
const [sample, siteArg] = process.argv.slice(2);
const site = path.resolve(siteArg || path.join(__dirname, '../site'));
const script = fs.readFileSync(path.join(site, 'technicals.js'), 'utf8');
const groups = ['All', 'FX G10', 'FX Asia/EM', 'Metals', 'Indices', 'Commodities', 'Rates'];
const safe = value => String(value).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;');
const sides = ['bull','bear','fresh'];
const labelOf = (study,text) => study.id === 'td'
  ? text.replace(/\bbuy\b/gi,'Downside').replace(/\bsell\b/gi,'Upside') : text;
const labels = {bull:'Bullish',bear:'Bearish',neutral:'Neutral'};
const errors = [], report = [];
const shown = n => n == null ? '—' : String(Number(n.toFixed(n && Math.abs(n)<0.001 ? 6 : 3)));
const compareId = (a,b) => a < b ? -1 : a > b ? 1 : 0;
const stamp = (a,t) => (t === 'D' ? a.daily : (a.weeklySession || a.weekly)) || '—';
const fresh = (a,t) => (t === 'D' ? a.status : a.weeklyStatus) === 'fresh';

function expectedBoard(idx,t,group,side) {
  const rank = id => {
    const v = idx.confluence[t][id];
    return [side === 'bull' ? -v.net : side === 'bear' ? v.net : -v.fresh, -v.fresh, -Math.abs(v.net)];
  };
  return idx.assets.filter(a => {
    const v = idx.confluence[t][a.id];
    return (group === 'All' || a.group === group) && fresh(a,t) && v.available &&
      (side === 'fresh' ? v.fresh > 0 : side === 'bull' ? v.net > 0 : v.net < 0);
  }).map(a => a.id).sort((a,b) => {
    const x = rank(a), y = rank(b);
    return x[0]-y[0] || x[1]-y[1] || x[2]-y[2] || compareId(a,b);
  }).slice(0,20);
}

// Deterministic UI-only cases for clocks, ties, empty/null rows and stale flags.
function fixture() {
  const ids = [['EURUSD','FX G10'],['SPX','Indices'],['US10Y','Rates'],['STALE','Rates'],['NEW','Rates'],['USDCNH','FX Asia/EM'],['AUDCNH','FX Asia/EM'],
    ['USDHKD','FX Asia/EM'],['USDTRY','FX Asia/EM'], ...Array.from({length:26},(_,i) => ['F'+String(i).padStart(2,'0'),'FX G10'])];
  const studies = [['rsi','RSI (14)'],['ichimoku','Ichimoku (9,26,52)'],['outside','Outside reversal bar']]
    .map(([id,name]) => ({id,name,help:'Definition for '+name,unit:'Test unit',family:id,flags:{
      up:{label:'Crossed up',side:'bull'},inside:{label:'Contracted',side:'neutral'},down:{label:'Crossed down',side:'bear'}}}));
  const assets = ids.map(([id,group],i) => ({id,group,name:'Test '+id,
    daily:i===3?'2001-11-16':i===4?null:'2001-11-23',weekly:'2001-11-23',weeklySession:'2001-11-22',
    ...(['USDCNH','AUDCNH'].includes(id)?{historyWarning:true}:{}),status:i===3?'stale':i===4?'unavailable':'fresh',weeklyStatus:i===3?'stale':'fresh'}));
  const idx={schema:1,build_id:'synthetic',as_of:'2001-11-23',studies,assets,confluence:{D:{},W:{}},leaders:{D:{},W:{}}};
  const files={'indicators.json':idx};
  for (const s of studies) files['indicator-studies/'+s.id+'.json']={schema:1,build_id:idx.build_id,study:s.id,rows:{}};
  for (const [i,a] of assets.entries()) {
    const card={schema:1,build_id:idx.build_id,asset:a.id,rows:{}};
    files['indicator-assets/'+a.id+'.json']=card;
    for (const [j,s] of studies.entries()) {
      const cells={};
      for (const [off,t] of ['D','W'].entries()) {
        const code=(i+j+off)%7, fs=code===0?['up','inside']:code===1||i===3?['down']:code===4?['inside']:[];
        const reading=i===4&&t==='D'?null:(i%13)+j+off/2;
        const ages=Object.keys(s.flags).map((k,n)=>fs.includes(k)?0:n===1?null:code+n+1);
        cells[t]=[reading,reading==null?null:['bull','bear','neutral'][code%3],fs,ages,'Test reading '+a.id+' '+s.id+' '+t,1];
      }
      card.rows[s.id]=cells;
      files['indicator-studies/'+s.id+'.json'].rows[a.id]=cells;
    }
    for (const t of ['D','W']) {
      const v={bull_studies:[],bear_studies:[],fresh_studies:[],available:0};
      for (const s of studies) {
        const c=card.rows[s.id][t];
        if (c[1] != null) v.available++;
        for (const dir of ['bull','bear']) if(c[1]===dir || c[2].some(k=>s.flags[k].side===dir)) v[dir+'_studies'].push(s.id);
        if(c[2].length) v.fresh_studies.push(s.id);
      }
      for (const dir of sides) v[dir]=v[dir+'_studies'].length;
      v.net=v.bull-v.bear;
      idx.confluence[t][a.id]=v;
    }
  }
  for (const t of ['D','W']) for(const side of sides) idx.leaders[t][side]=expectedBoard(idx,t,'All',side);
  return files;
}

function setup(read,theme,html='<main></main>',url='https://desk.test/') {
  const vc = new VirtualConsole();
  vc.on('jsdomError',e=>errors.push(String(e)));
  const dom = new JSDOM(html,{url,runScripts:'outside-only',pretendToBeVisual:true,virtualConsole:vc});
  const w=dom.window, d=w.document, requests=[];
  Object.defineProperties(w,{innerWidth:{value:390},innerHeight:{value:844}});
  w.matchMedia=()=>({matches:false,addEventListener(){}});
  w.scrollTo=()=>{};
  d.documentElement.dataset.theme=theme;
  w.fetch=async(raw,options)=>{
    const uri=new URL(raw), prefix='/mayank201181/Claudemacrotrades/technicals-data/';
    assert.equal(uri.origin,'https://raw.githubusercontent.com');
    assert.ok(uri.pathname.startsWith(prefix));
    assert.equal(options.credentials,'omit');
    const key=decodeURIComponent(uri.pathname.slice(prefix.length));
    requests.push(key);
    const item=await read(key);
    return item ? {ok:true,json:async()=>item} : {ok:false,status:404};
  };
  w.eval(script);
  return {dom,w,d,requests,host:d.querySelector('main')};
}
async function until(fn,label) {
  for(let i=0;i<300;i++) {
    if(fn()) return;
    await new Promise(resolve=>setTimeout(resolve,5));
  }
  throw Error('Timed out waiting for '+label);
}
const q=(ctx,s)=>ctx.host.querySelector(s);
const all=(ctx,s)=>[...ctx.host.querySelectorAll(s)];
function click(ctx,s){const el=q(ctx,s);assert.ok(el,s);el.click();}
function compareStamp(tr,asset,t){assert.equal(tr.querySelector('time').textContent,stamp(asset,t));
  if(tr.matches('tr')) {
    const notices=[...tr.querySelectorAll('.ti-warning')].map(x=>x.textContent);
    assert.equal(notices.includes('History caution'),Boolean(asset.historyWarning && (asset.id!=='AUDCNH' || t==='W')));
    if (asset.bar_note && stamp(asset,t)===asset.daily) assert.ok(notices.includes(asset.bar_note));
  }
}
function board(ctx,idx,t,group) {
  for (const side of sides) {
    const expected=expectedBoard(idx,t,group,side), rows=all(ctx,'[data-block="'+side+'"] tr[data-row]');
    assert.deepEqual(rows.map(r=>r.dataset.row),expected,group+' '+t+' '+side+' leaders');
    for(const tr of rows) {
      const id=tr.dataset.row,v=idx.confluence[t][id],a=idx.assets.find(a=>a.id===id);
      assert.deepEqual(Array.from(tr.cells).slice(1,5).map(td=>Number(td.textContent)),[v.net,v.bull,v.bear,v.fresh]);
      assert.equal(tr.querySelector('.ti-class').textContent,a.group);
      compareStamp(tr,a,t);
      assert.equal(tr.cells[5].firstChild.textContent,v[side+'_studies'].map(id=>idx.studies.find(s=>s.id===id).name).join(' · ')||'—');
    }
  }
}
function studyView(ctx,read,idx,id,t,group,expandHigh=false) {
  const s=idx.studies.find(s=>s.id===id), shard=read('indicator-studies/'+id+'.json');
  assert.equal(q(ctx,'.ti-intro h2').textContent,s.name);
  assert.equal(q(ctx,'.ti-intro p').textContent,s.help);
  const assets=idx.assets.filter(a=>group==='All'||a.group===group);
  const tradable=assets.filter(a=>fresh(a,t));
  const numbers=tradable.filter(a=>Number.isFinite(shard.rows[a.id][t][0]) && shard.rows[a.id][t][1] != null);
  for(const [side,dir] of [['high',-1],['low',1]]) {
    const ordered=numbers.slice().sort((a,b)=>dir*(shard.rows[a.id][t][0]-shard.rows[b.id][t][0])||compareId(a.id,b.id));
    const want=side==='high'&&expandHigh?ordered:ordered.slice(0,15);
    const rows=all(ctx,'[data-block="'+side+'"] tr[data-row]');
    assert.deepEqual(rows.map(tr=>tr.dataset.row),want.map(a=>a.id),s.name+' '+side);
    for (const [i,tr] of rows.entries()) {
      const a=want[i], c=shard.rows[a.id][t];
      assert.equal(tr.cells[1].firstChild.textContent,shown(c[0]));
      const rank=idx.extra?.[a.id]?.[t]?.ranks[id];
      if(rank?.[0]!=null) assert.equal(tr.cells[1].querySelector('.ti-prior')?.dataset.ownRank,String(rank[0]));
      assert.equal(tr.cells[1].title,String(c[0]));
      assert.equal(tr.cells[2].textContent,labels[c[1]]||'Unavailable');
      assert.equal(tr.cells[3].textContent,c[2].map(id=>s.flags[id].label).join(' · ')||'—');
      if(c[3].some(Number.isInteger)) {
        const min=Math.min(...c[3].filter(Number.isInteger));
        assert.equal(tr.cells[4].querySelector('small').textContent,min===0?'This bar':min+(min===1?' bar ago':' bars ago'));
      } else assert.equal(tr.cells[4].textContent,'—');
      compareStamp(tr,a,t);
    }
  }
  for (const dir of Object.keys(labels)) {
    const expected=tradable.filter(a=>shard.rows[a.id][t][2].some(k=>s.flags[k].side===dir)).map(a=>a.id).sort();
    assert.deepEqual(all(ctx,'[data-side="'+dir+'"] tr[data-row]').map(tr=>tr.dataset.row),expected,id+' '+t+' flags '+dir);
  }
  const stale=assets.filter(a=>!fresh(a,t)).map(a=>a.id).sort();
  assert.deepEqual(all(ctx,'details.ti-coverage tr.ti-stale').map(el=>el.dataset.row).sort(),stale);
}
async function page(ctx,selector,expected) {
  click(ctx,selector);
  await until(()=>q(ctx,'.ti-intro h2')?.textContent===expected,'view '+expected);
}
async function pick(ctx,id) {
  const select=q(ctx,'[data-picker]');
  select.value=id;select.dispatchEvent(new ctx.w.Event('change',{bubbles:true}));
  await until(()=>q(ctx,'[data-card-title]')?.textContent.split(' · ')[0]===id,'card '+id);
}
function testCard(ctx,read,idx,id) {
  const asset=idx.assets.find(a=>a.id===id),shard=read('indicator-assets/'+id+'.json');
  const tallies=all(ctx,'.ti-tally'),rows=all(ctx,'.ti-card-table tbody tr');
  assert.equal(rows.length,idx.studies.length);
  assert.ok(all(ctx,'[data-frame]').every(button=>button.disabled && button.getAttribute('aria-pressed')==='true'));
  assert.equal(Boolean(q(ctx,'.ti-intro [role="note"]')),Boolean(asset.historyWarning));
  if(asset.historyWarning) assert.match(q(ctx,'.ti-intro [role="note"]').textContent,asset.id==='AUDCNH'?/ADX\/DMI state/:/15 Dec 2025 to 7 Jan 2026/);
  for(const [i,t] of ['D','W'].entries()) {
    const v=idx.confluence[t][id],tag=tallies[i];
    compareStamp(tag,asset,t);
    assert.equal(tag.classList.contains('ti-stale'),!fresh(asset,t));
    assert.equal(tag.querySelector('p').textContent,'Net '+(v.available?(v.net>0?'+':'')+v.net:'—')+' · Bull '+v.bull+' · Bear '+v.bear+' · Fresh '+v.fresh);
    for(const [j,s] of idx.studies.entries()) {
      const cell=rows[j].cells[i+1], actual=shard.rows[s.id][t];
      assert.equal(rows[j].cells[0].childNodes[0].textContent,s.name);
      compareStamp(cell,asset,t);
      assert.equal(cell.querySelector('.ti-number').textContent,shown(actual[0]));
      assert.equal(cell.querySelector('.ti-badge,.ti-muted').textContent,labels[actual[1]]||'Unavailable');
      assert.equal(cell.querySelector('.ti-card-text').textContent,labelOf(s,actual[4]));
      assert.equal(cell.querySelector('.ti-card-flags')?.textContent||'',actual[2].map(k=>labelOf(s,s.flags[k].label)).join(' · '));
      assert.deepEqual([...cell.querySelectorAll('dt')].map(x=>x.textContent),Object.values(s.flags).map(f=>labelOf(s,f.label)));
      assert.deepEqual([...cell.querySelectorAll('dd')].map(x=>x.textContent),actual[3].map(n=>n==null?'—':n+(n===1?' bar':' bars')));
    }
  }
}

async function runData(read,label) {
  const published=read('indicators.json');
  // The desk excludes these managed pairs from the rankings, boards and picker.
  const idx={...published,assets:published.assets.filter(a=>!['USDHKD','USDTRY'].includes(a.id))};
  const modern = idx.assets.some(a=>'sessions_behind' in a);
  if (modern) idx.extra=read('ta_comparisons.json').rows;
  const name=id=>idx.studies.find(s=>s.id===id).name;
  for(const theme of ['light','dark']) {
    const ctx=setup(read,theme);
    await ctx.w.MacroDeskTechnicals.render(ctx.host,{esc:safe,active:()=>true});
    assert.equal(ctx.d.documentElement.dataset.theme,theme);
    assert.equal(ctx.w.innerWidth,390);assert.equal(ctx.w.innerHeight,844);
    assert.deepEqual(ctx.requests,modern?['indicators.json','ta_comparisons.json']:['indicators.json']);
    assert.equal(!!q(ctx,'[data-sort]'),modern);
    assert.deepEqual(all(ctx,'[data-study]').map(b=>b.title||b.textContent),['Confluence',...idx.studies.map(s=>s.name)]);
    assert.deepEqual(all(ctx,'[data-group]').map(b=>b.textContent),groups);
    assert.deepEqual(all(ctx,'[data-picker] option').slice(1).map(op=>op.value).sort(),idx.assets.map(a=>a.id).sort());
    assert.equal(q(ctx,'[data-frame="D"]').getAttribute('aria-pressed'),'true');
    board(ctx,idx,'D','All');
    await page(ctx,'[data-group="FX G10"]','Confluence');board(ctx,idx,'D','FX G10');
    await page(ctx,'[data-frame="W"]','Confluence');board(ctx,idx,'W','FX G10');
    await page(ctx,'[data-group="All"]','Confluence');board(ctx,idx,'W','All');
    await page(ctx,'[data-frame="D"]','Confluence');
    await page(ctx,'[data-study="rsi"]',name('rsi'));studyView(ctx,read,idx,'rsi','D','All');
    if(q(ctx,'[data-more="high"]')) {
      click(ctx,'[data-more="high"]');await until(()=>q(ctx,'[data-more="high"]')?.getAttribute('aria-expanded')==='true','show all');
      studyView(ctx,read,idx,'rsi','D','All',true);
    }
    await page(ctx,'[data-group="FX G10"]',name('rsi'));studyView(ctx,read,idx,'rsi','D','FX G10');
    const first=q(ctx,'[data-block="high"] tr[data-row]');
    assert.ok(first,'RSI needs a ranked FX observation');first.cells[1].click();
    await until(()=>q(ctx,'[data-card-title]'),'row opens card');
    testCard(ctx,read,idx,first.dataset.row);await page(ctx,'[data-back]',name('rsi'));
    assert.equal(q(ctx,'[data-group="FX G10"]').getAttribute('aria-pressed'),'true');
    await page(ctx,'[data-group="All"]',name('rsi'));
    await page(ctx,'[data-study="ichimoku"]',name('ichimoku'));studyView(ctx,read,idx,'ichimoku','D','All');
    await page(ctx,'[data-frame="W"]',name('ichimoku'));
    await page(ctx,'[data-study="outside"]',name('outside'));studyView(ctx,read,idx,'outside','W','All');
    for(const id of ['EURUSD','SPX','US10Y']) {await pick(ctx,id);testCard(ctx,read,idx,id);}
    for(const a of idx.assets.filter(a=>a.historyWarning)) {await pick(ctx,a.id);testCard(ctx,read,idx,a.id);}
    const stale=idx.assets.find(a=>a.status==='stale');
    if(stale) {await pick(ctx,stale.id);testCard(ctx,read,idx,stale.id);}
    assert.doesNotMatch(ctx.host.textContent,/NO EDGE|OOS hit|Also live today|Stop ATR/);
    assert.equal(ctx.requests.filter(k=>k==='indicators.json').length,1);
    assert.equal(ctx.requests.filter(k=>k==='indicator-studies/rsi.json').length,1);
    ctx.dom.window.close();
    report.push(label+' '+idx.as_of+' / '+idx.build_id+' ('+idx.assets.length+' assets × '+idx.studies.length+' studies) '+theme+' 390×844: both confluence timeframes, all/class rankings, RSI high/low, flag splits and ages, Ichimoku, weekly outside bars, row link and three picker cards');
  }
}

async function chartOrigins(files) {
  const ctx=setup(key=>files[key],'light');
  let opened, mounted;
  ctx.w.MacroDeskCharts={
    open:(_asset,opts)=>{opened=opts;},
    mount:(_host,_asset,opts)=>{mounted=opts;return ()=>{};}
  };
  await ctx.w.MacroDeskTechnicals.render(ctx.host,{esc:safe,active:()=>true});
  const origin=(selector,study,frame)=>{
    opened=undefined;
    click(ctx,selector);
    assert.ok(opened,selector);
    assert.equal(opened.study,study);
    assert.equal(opened.frame,frame);
    assert.equal(opened.build,files['indicators.json'].build_id);
    assert.equal(opened.catalog,files['indicators.json'].studies);
  };
  origin('.ti-leaders [data-chart]');
  await page(ctx,'[data-study="rsi"]','RSI (14)');
  origin('[data-block="high"] [data-chart]','rsi','D');
  await page(ctx,'[data-frame="W"]','RSI (14)');
  origin('[data-block="flags"] [data-chart]','rsi','W');
  click(ctx,'[data-block="high"] [data-open]');
  await until(()=>mounted,'inline asset chart');
  assert.equal(mounted.study,undefined);
  origin('.ti-intro [data-chart]');
  ctx.dom.window.close();
  report.push('Chart defaults match daily rankings and weekly flags. Confluence and both asset-card charts open price only.');
}

async function failurePaths(files) {
  let outage=true, mixed=true, release, hold=true;
  const ctx=setup(async key=>{
    if(outage && key==='indicators.json') return null;
    if(mixed && key==='indicator-studies/rsi.json') return {...files[key],build_id:'another-build'};
    if(hold && key==='indicator-studies/ichimoku.json') await new Promise(resolve=>{release=resolve;});
    return files[key];
  },'light');
  await ctx.w.MacroDeskTechnicals.render(ctx.host,{esc:safe,active:()=>true});
  assert.ok(q(ctx,'[data-retry="index"]'));outage=false;
  await page(ctx,'[data-retry="index"]','Confluence');
  // A study file from a newer build than a CDN-stale index: one index retry, then render rather than fail (6 Dec 2026).
  await page(ctx,'[data-study="rsi"]','RSI (14)');
  assert.equal(ctx.requests.filter(f=>f==='indicators.json').length,3);
  mixed=false;
  click(ctx,'[data-study="ichimoku"]');await until(()=>release,'slow shard request');
  await page(ctx,'[data-study="outside"]','Outside reversal bar');
  hold=false;release();
  await new Promise(resolve=>setTimeout(resolve,10));
  assert.equal(q(ctx,'.ti-intro h2').textContent,'Outside reversal bar');
  ctx.dom.window.close();report.push('Failed index retry, generation mismatch tolerated after one index retry, slow request supersession');
}

async function shareGate(files) {
  if (!fs.existsSync(path.join(site,'app.js'))) return;
  const html=fs.readFileSync(path.join(site,'index.html'),'utf8');
  const ctx=setup(key=>files[key],'light',html,'https://desk.test/?view=technicals');
  const {w,d}=ctx,calls=[];
  w.HTMLCanvasElement.prototype.getContext=()=>({fillStyle:'#000'});
  w.DASH_CONFIG={supabaseUrl:'https://example.test',supabaseKey:'test'};
  w.supabase={createClient:()=>({rpc:async(k,v)=>{calls.push([k,v]);return {data:null,error:null};},auth:{onAuthStateChange(){},getSession:async()=>({data:{session:null}})}})};
  w.eval(fs.readFileSync(path.join(site,'app.js'),'utf8'));
  await until(()=>!d.querySelector('#nameGate').hidden,'name gate');
  assert.deepEqual(ctx.requests,[]);
  d.querySelector('#visitorName').value='Desk Reader';
  d.querySelector('#nameForm').dispatchEvent(new w.Event('submit',{bubbles:true,cancelable:true}));
  await until(()=>d.querySelector('#scoresBody .ti [data-block="bull"]'),'share route');
  assert.deepEqual([...d.querySelectorAll('#mainTabs button:not([hidden])')].map(b=>b.dataset.tab),['technicals']);
  assert.ok(calls.some(([k,v])=>k==='dash_country_visit' && v.p_name.endsWith(' · Technicals') && v.p_device.startsWith('ta-')));
  ctx.dom.window.close();report.push('Share route gated before first data request, visitor attribution and single-tab scope preserved');
}

// Market overview (15 Dec 2026): strength from raw study votes, abs-strength order, side and flip filters.
async function marketOverview(base) {
  const files=JSON.parse(JSON.stringify(base)), idx=files['indicators.json'];
  for (const t of ['D','W']) for (const [i,a] of idx.assets.entries()) {
    const v=idx.confluence[t][a.id], b=i%4, r=(i*3)%5;
    Object.assign(v,{bull_raw:b,bear_raw:r,strength:b+r?Math.round(1000*(b-r)/(b+r))/10:0,fresh_s1:i%2,fresh_s2:i%3,fresh_s3:i%4,fresh_s5:i%5});
  }
  const ctx=setup(k=>files[k],'light');
  await ctx.w.MacroDeskTechnicals.render(ctx.host,{esc:safe,active:()=>true});
  await until(()=>q(ctx,'[data-block="overview"]'),'overview');
  const live=idx.assets.filter(a=>!['USDHKD'].includes(a.id) && fresh(a,'D') && idx.confluence.D[a.id].available>0);
  const rows=()=>all(ctx,'[data-block="overview"] tbody tr').map(tr=>tr.dataset.row);
  const abs=id=>Math.abs(idx.confluence.D[id].strength);
  const got=rows();
  assert.equal(got.length,Math.min(25,live.length));
  for (let i=1;i<got.length;i++) assert.ok(abs(got[i-1])>=abs(got[i]),'abs strength order');
  assert.equal(all(ctx,'.ti-tile b')[0].textContent,String(live.filter(a=>idx.confluence.D[a.id].strength>0).length));
  click(ctx,'[data-ovside="bear"]');await until(()=>q(ctx,'[data-ovside="bear"][aria-pressed="true"]'),'bear');
  assert.ok(rows().every(id=>idx.confluence.D[id].strength<0));
  click(ctx,'[data-ovflip="1"]');await until(()=>q(ctx,'[data-ovflip="1"][aria-pressed="true"]'),'flip');
  assert.ok(rows().every(id=>idx.confluence.D[id].fresh_s1>0));
  click(ctx,'[data-ovsort="name"]');await until(()=>q(ctx,'[data-ovsort="name"][aria-pressed="true"]'),'sort');
  assert.deepEqual(rows(),rows().slice().sort());
  // 4-hour frame: lazy fetch of the separate branch, current rows only
  const h4={generated_utc:new Date().toISOString(),assets:{EURUSD:{current:true,confluence:{...idx.confluence.D.EURUSD,strength:-50,bull_raw:1,bear_raw:3}},
    SPX:{current:false,confluence:{...idx.confluence.D.SPX}}}};
  const f0=ctx.w.fetch;
  ctx.w.fetch=async(u,o)=>String(u).includes('technicals-h4-data')?{ok:true,json:async()=>h4}:f0(u,o);
  click(ctx,'[data-ovside="all"]');await until(()=>q(ctx,'[data-ovside="all"][aria-pressed="true"]'),'all');
  click(ctx,'[data-ovflip="0"]');await until(()=>q(ctx,'[data-ovflip="0"][aria-pressed="true"]'),'any');
  click(ctx,'[data-ovtf="H4"]');await until(()=>rows().length===1,'h4 rows');
  assert.deepEqual(rows(),['EURUSD']);
  assert.match(q(ctx,'[data-block="overview"] h3').textContent,/4-hour/);
  ctx.dom.window.close();report.push('Market overview: abs-strength order, tiles, bearish and flipped-last-bar filters, name sort, 4-hour frame from its own branch');
}

(async()=>{
  const files=fixture();
  await marketOverview(files);
  await runData(k=>files[k],'synthetic');
  await chartOrigins(files);await failurePaths(files);await shareGate(files);
  if(sample) await runData(k=>JSON.parse(fs.readFileSync(path.join(sample,k),'utf8')),'published snapshot');
  assert.deepEqual(errors,[]);
  console.log(JSON.stringify({engine:'jsdom',result:'PASS',checks:report},null,2));
})().catch(err=>{console.error(err);process.exitCode=1;});
