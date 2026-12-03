/* Run from the repo with jsdom pinned in tests/package-lock.json.
 * node tests/technicals_render.cjs [sample_out] [patched site directory]
 */
'use strict';
const fs = require('node:fs');
const path = require('node:path');
const assert = require('node:assert/strict');
const {JSDOM, VirtualConsole} = require('jsdom');

const root = path.resolve(__dirname, '..');
const source = fs.readFileSync(path.join(root, 'site/technicals.js'), 'utf8');
const css = fs.readFileSync(path.join(root, 'site/style.css'), 'utf8');
const sample = process.argv[2], patchedSite = process.argv[3];
const notes = [];
const errors = [];
const BASE = 'https://raw.githubusercontent.com/mayank201181/Claudemacrotrades/technicals-data/';
const esc = s => String(s).replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));

function controls() {
  // These are fixed UI branch controls, never research or market observations.
  const assets = [['EURUSD', 'FX G10'], ['SPX', 'Indices'], ['UST10Y', 'Rates']]
    .map(([id, group]) => ({id, group, name: id, status: 'ok', daily: '2020-01-10', weekly: '2020-01-10'}));
  const catalog = [['A', 'D', 'long'], ['B', 'W', 'short'], ['C', 'D', 'short'], ['D', 'D', 'long']]
    .map(([name, timeframe, direction], id) => ({id,name,timeframe,direction,definition:'Frozen control ' + name + ' < & >.'}));
  const columns = ['asset','id','bars','n','hit','mean','label','stop','target','marker'];
  const live = [['EURUSD', 0, 0, 40, .55, .21, 'WATCH', 1, 2, 'new'],
                ['SPX', 1, 1, 80, .59, .32, 'PASS', 1, 2, null],
                ['UST10Y', 2, 0, 4, .25, -.36, 'NO EDGE', 1, 2, 'new']];
  const ended = [['EURUSD',3,1,25,.40,-.22,'NO EDGE',1,2,'ended']];
  const index = {schema:1,as_of:'2020-01-10',build_id:'fixture',assets,catalog,columns,live,ended};
  const responses = {'index.json':index};
  const rowCols = ['id','live','bars','is_n','is_hit','is_mean','q','n','hit','mean','label','stop','target','marker'];
  for (const a of assets) {
    const rows = catalog.map(({id}) => {
      const r = [...live,...ended].find(r=>r[0]===a.id && r[1]===id);
      return [id,r ? r[9] !== 'ended' : false,r?.[2] ?? null,45,.53,.08,.11,r?.[3] ?? 0,
        r?.[4] ?? null,r?.[5] ?? null,r?.[6] ?? 'NO EDGE',1,2,r?.[9] ?? null];
    });
    responses['assets/'+a.id+'.json'] = {asset:a.id,as_of:index.as_of,build_id:index.build_id,
      state:{D:{bb_pct:77.5,high52_atr:2.4},W:{tsmom12:'Positive'}},columns:rowCols,rows};
  }
  return responses;
}

function setup(snapshot, theme, html='<main></main>', url='https://desk.test/') {
  const vc = new VirtualConsole();
  vc.on('jsdomError', error=>errors.push(String(error)));
  const dom = new JSDOM(html, {url, runScripts:'outside-only', virtualConsole:vc, pretendToBeVisual:true});
  const w=dom.window, doc=w.document;
  Object.defineProperty(w,'innerWidth',{value:390});
  Object.defineProperty(w,'innerHeight',{value:844});
  w.matchMedia=()=>({matches:false,addEventListener(){}});
  doc.documentElement.dataset.theme=theme;
  const style = doc.createElement('style');
  style.textContent=css;doc.head.append(style);
  const requests = [];
  w.fetch=async(address,opts)=>{
    assert.equal(opts.credentials,'omit'); assert.equal(opts.cache,'no-cache');
    assert.ok(address.startsWith(BASE),address);
    const rel=decodeURIComponent(address.slice(BASE.length).split('?')[0]);
    assert.match(rel,/^(?:index\.json|assets\/[\w.=-]+\.json)$/);
    requests.push(rel);
    const result=await snapshot(rel);
    return result==null ? {ok:false,status:404} : {ok:true,json:async()=>structuredClone(result)};
  };
  w.eval(source);
  return {w,doc,dom,requests,host:doc.querySelector('main')};
}

const until = async (fn, name) => {
  for (let i=0;i<180;i++) {
    if(fn()) return;
    await new Promise(resolve=>setTimeout(resolve,12));
  }
  throw Error('Timed out waiting for '+name);
};
const table = (fixture, name) => fixture.host.querySelector('table[aria-label="'+name+'"]');
const tableIds = (fixture,name) => [...(table(fixture,name)?.querySelectorAll('tbody tr')||[])].map(r=>Number(r.dataset.id));
async function pick(f,id) {
  const select=f.host.querySelector('[data-picker]');
  select.value=id; select.dispatchEvent(new f.w.Event('change',{bubbles:true}));
  if (id) await until(()=>table(f,'Signal catalogue') || f.host.querySelector('.te-issue'),id);
}
const click = (f,selector) => {
  const el=f.host.querySelector(selector);assert.ok(el,selector);el.click();return el;
};
const makeDeps = () => ({esc,store:()=>null,active:()=>true});

async function controlChecks(theme) {
  const responses=controls(), f=setup(rel=>responses[rel], theme);
  await f.w.MacroDeskTechnicals.render(f.host,makeDeps());
  assert.equal(f.w.innerWidth,390);assert.equal(f.doc.documentElement.dataset.theme,theme);
  assert.deepEqual(f.requests,['index.json']);
  assert.equal(f.host.querySelector('[data-label][aria-pressed=true]').textContent,'All labels');
  assert.deepEqual(tableIds(f,'Today'),[1,0]);
  assert.deepEqual(tableIds(f,'Also live today'),[2]);assert.deepEqual(tableIds(f,'Ended today'),[3]);
  assert.ok(!table(f,'Also live today').closest('details'));
  assert.equal(table(f,'Today').querySelector('tbody [data-field="hit"]').textContent,'59.0%');
  assert.match(f.host.textContent,/New today/);assert.match(f.host.textContent,/Ended today/);
  click(f,'[data-group="Rates"]');assert.equal(table(f,'Today'),null);assert.deepEqual(tableIds(f,'Also live today'),[2]);
  click(f,'[data-group="All"]');click(f,'[data-label="PASS only"]');
  assert.deepEqual(tableIds(f,'Today'),[1]);assert.equal(table(f,'Also live today'),null);
  [...f.host.querySelectorAll('[data-label]')].find(b=>b.dataset.label==='PASS + WATCH').click();assert.deepEqual(tableIds(f,'Today'),[1,0]);
  click(f,'[data-label="All labels"]');
  for (const id of ['EURUSD','SPX','UST10Y']) {
    await pick(f,id);assert.ok(f.requests.includes('assets/'+id+'.json'));
    assert.equal(tableIds(f,'Signal catalogue').length,4);
    assert.match(f.host.querySelector('.te-state').textContent,/77\.5%/);
    assert.match(f.host.querySelector('.te-state').textContent,/2\.40 ATR/);
    click(f,'button[data-sort="name"]');assert.deepEqual(tableIds(f,'Signal catalogue'),[0,1,2,3]);
    click(f,'button[data-sort="name"]');assert.deepEqual(tableIds(f,'Signal catalogue'),[3,2,1,0]);
    const sort=f.host.querySelector('[data-sort-select]');sort.value='mean';sort.dispatchEvent(new f.w.Event('change',{bubbles:true}));
    assert.ok(table(f,'Signal catalogue').querySelector('th[aria-sort="descending"] button[data-sort="mean"]'));
    const help=click(f,'button[data-help="2"]');const dialog=f.host.querySelector('dialog[open]');
    assert.ok(dialog);assert.equal(dialog.querySelector('p').textContent,'Frozen control C < & >.');
    dialog.dispatchEvent(new f.w.KeyboardEvent('keydown',{key:'Escape',bubbles:true}));
    assert.ok(!dialog.open);assert.equal(f.doc.activeElement,help);
  }
  click(f,'[data-group="Indices"]');assert.equal(f.host.querySelector('[data-picker]').value,'');
  assert.deepEqual(tableIds(f,'Today'),[1]);
  f.dom.window.close();notes.push(theme+' 390×844: all chips/labels, two open live tables, ranks, new/ended, FX/index/rate panels, sorts and accessible help');
}

async function failureCases() {
  const responses=controls(); let mismatch=true, failedIndex=true;
  const f=setup(rel=>{
    if(rel==='index.json'&&failedIndex)return null;
    const data=responses[rel];
    return data?.asset==='SPX'&&mismatch ? {...data,build_id:'stale-build'} : data;
  },'dark');
  await f.w.MacroDeskTechnicals.render(f.host,makeDeps());assert.match(f.host.textContent,/404/);
  failedIndex=false;click(f,'[data-retry=index]');await until(()=>table(f,'Today'),'recovered snapshot');
  await pick(f,'SPX');assert.match(f.host.textContent,/publication changed/);assert.equal(table(f,'Signal catalogue'),null);
  mismatch=false;click(f,'[data-retry=asset]');await until(()=>table(f,'Signal catalogue'),'recovered shard');
  assert.equal(f.requests.filter(x=>x==='index.json').length,3);f.dom.window.close();
  notes.push('404 retry and mixed-build shard rejection/recovery');
}

async function actualSample() {
  if (!sample) return;
  const read = f=>JSON.parse(fs.readFileSync(path.join(sample,f),'utf8'));
  const idx=read('index.json');const groups=['FX G10','Indices','Rates'];
  for (const theme of ['light','dark']) {
    const f=setup(read,theme);await f.w.MacroDeskTechnicals.render(f.host,makeDeps());
    assert.match(f.host.textContent,new RegExp(idx.as_of));assert.deepEqual(f.requests,['index.json']);
    const pos=Object.fromEntries(idx.columns.map((key,i)=>[key,i]));
    for(const [caption,records] of [
      ['Today',idx.live.filter(r=>['PASS','WATCH'].includes(r[pos.label]))],
      ['Also live today',idx.live.filter(r=>!['PASS','WATCH'].includes(r[pos.label]))],
      ['Ended today',idx.ended]]) {
      const t=table(f,caption);
      if(!records.length){assert.equal(t,null);continue;}
      assert.ok(t && !t.closest('details'),caption+' must be expanded');
      const button=t.closest('section').querySelector('[data-next]');
      if(theme==='light'){
        while(!button.hidden) button.click();
        const all=[...t.tBodies[0].rows].map(tr=>tr.querySelector('button[data-asset]').dataset.asset+'|'+tr.dataset.id);
        const expected=records.map(r=>r[pos.asset]+'|'+r[pos.id]);
        assert.deepEqual(all.sort(),expected.sort(),caption+' omitted/duplicated a published row');
      }
    }
    for (const group of groups) {
      const preferred={'FX G10':'EURUSD',Indices:'SPX',Rates:'US10Y'}[group];
      const a=idx.assets.find(a=>a.id===preferred)||
        idx.assets.find(a=>a.group===group && a.daily && (group!=='FX G10'||a.id.length===6));
      assert.ok(a?.daily,'No dated published asset of the required class '+group);
      await pick(f,a.id);assert.ok(!f.host.querySelector('.te-issue'));
      const s=read('assets/'+a.id+'.json');
      assert.ok(Object.values(s.state.D||{}).some(v=>v!=null),a.id+' has no observed daily state');
      let grow;while((grow=f.host.querySelector('[data-next]:not([hidden])')))grow.click();
      assert.equal(tableIds(f,'Signal catalogue').length,s.rows.length);
      if(s.rows.length) {click(f,'[data-help]');assert.ok(f.host.querySelector('dialog[open] p').textContent);click(f,'[data-close]');}
    }
    f.dom.window.close();
  }
  notes.push('Published snapshot '+idx.as_of+' ('+idx.assets.length+' assets): all Today/Also live/Ended rows, both themes, complete FX/index/rate catalogue row count and tips');
}

async function shareTest() {
  if(!patchedSite)return;
  const site=path.resolve(patchedSite);
  const html=fs.readFileSync(path.join(site,'index.html'),'utf8');
  assert.match(html,/data-tab="vol">Vol<\/button>\s*<button data-tab="technicals"/);
  assert.match(html,/src="technicals\.js"/);
  const samples=controls(),f=setup(rel=>samples[rel],'light',html,'https://desk.test/?view=technicals');
  const {w,doc}=f;const calls=[];
  w.HTMLCanvasElement.prototype.getContext=()=>({fillStyle:'#000'});
  w.supabase={createClient:()=>({rpc:async(name,args)=>{calls.push([name,args]);return {data:null,error:null};},
    auth:{onAuthStateChange(){},getSession:async()=>({data:{session:null}})}})};
  w.DASH_CONFIG={supabaseUrl:'https://example.test',supabaseKey:'test'};
  w.eval(fs.readFileSync(path.join(site,'app.js'),'utf8'));
  await until(()=>!doc.querySelector('#nameGate').hidden,'name gate');assert.deepEqual(f.requests,[]);
  doc.querySelector('#visitorName').value='Desk Reader';
  doc.querySelector('#nameForm').dispatchEvent(new w.Event('submit',{bubbles:true,cancelable:true}));
  await until(()=>doc.querySelector('.te table'),'share link open');
  assert.equal(doc.querySelector('#modelSeg').hidden,true);assert.equal(doc.querySelector('#view-scores').hidden,false);
  assert.deepEqual([...doc.querySelectorAll('#mainTabs button:not([hidden])')].map(b=>b.dataset.tab),['technicals']);
  assert.ok(calls.some(([k,v])=>k==='dash_country_visit' && v.p_name.endsWith(' · Technicals')&&v.p_device.startsWith('ta-')));
  f.dom.window.close();notes.push('Patched app and index route ?view=technicals through existing name gate before any data fetch; isolated tab and independent visitor key');
}

(async()=>{
  await controlChecks('light');await controlChecks('dark');await failureCases();await actualSample();await shareTest();
  assert.deepEqual(errors,[]);console.log(JSON.stringify({engine:'jsdom',result:'PASS',checks:notes},null,2));
})().catch(e=>{console.error(e);process.exitCode=1;});
