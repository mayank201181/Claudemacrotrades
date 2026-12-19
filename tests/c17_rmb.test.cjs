// Generated dates and derived-only observations. No network or dashboard session.
const {test} = require('node:test');
const assert = require('node:assert/strict');
const {JSDOM} = require('jsdom');
const fs = require('node:fs');
const path = require('node:path');
const day = 86400000, seed = Date.UTC(2026,11,19);
const stamp = days => new Date(seed + day*days).toISOString().slice(0,10);
const asof = stamp(-1), built = asof+'T22:40:00+00:00', expires = stamp(2)+'T22:00:00+00:00';
const ids = ['USDCNH','USDCNY'];
const script = name => path.join(__dirname,'../site/',name);
const settle = () => new Promise(resolve => setImmediate(resolve));

function documents() {
  const rmb = {as_of:asof, n:64, basis:-12, pct:0, first:stamp(-100), last:stamp(-2), next_close:expires,
    w1:{base:stamp(-8), cnh:-1, cny:0}, w4:{base:stamp(-29), cnh:.2, cny:.4},
    fix:{d:asof, base:stamp(-8), cnh:-10, cny:2, cnh_change:0, cny_change:-2}};
  const targets = ids.map(key => ({key,name:key,group:'asia',last_date:asof,unit:'%',moves:{},drivers:[]}));
  const drivers = {built_at:built, as_of:asof, targets, input_dates:Object.fromEntries(ids.map(id=>[id,asof])), rmb};
  const assets = ids.map(id => ({id,daily:asof,weekly:asof,status:'fresh',weeklyStatus:'fresh',group:'FX Asia/EM'}));
  const votes = Object.fromEntries(ids.map(id=>[id,{net:0,bull:0,bear:0,fresh:0,available:1}]));
  const study={id:'rsi',name:'RSI',help:'RSI',unit:'RSI',flags:{}};
  const index = {schema:1, build_id:'a'.repeat(20), assets, studies:[study], as_of:asof, confluence:{D:votes,W:votes}};
  const cell=[0,'neutral',[],[],'RSI',1];
  const shard = {schema:1, build_id:index.build_id, asset:ids[0], rows:{rsi:{D:cell,W:cell}}};
  return {drivers,index,shard};
}

function page(t, docs) {
  const {window:w} = new JSDOM('<main></main>',{runScripts:'outside-only',pretendToBeVisual:true});
  t.after(()=>w.close());
  const el = w.document.querySelector('main'), calls=[];
  w.Date.now=()=>seed;
  w.fetch = async (url,opts) => {
    calls.push([url,opts]);
    return {ok:true,json:async()=>url.includes('drivers.json') ? docs.drivers :
      url.includes('indicators.json') ? docs.index : url.includes('indicator-assets/') ? docs.shard : null};
  };
  for (const name of ['lag','drivers','rmb','technicals']) w.eval(fs.readFileSync(script(name+'.js'),'utf8'));
  let selection;
  const deps = {active:()=>true,esc:String,store:(_,s)=>s===undefined ? selection : selection=s};
  return {el,w,deps,calls};
}

test('Drivers compares the proper two legs, dates, signs, zeroes and expiry', async t=>{
  const docs = documents(), {el,w,deps,calls}=page(t,docs);
  w.MacroDeskDrivers.render(el,deps);
  await settle();
  assert.equal(calls.filter(([u])=>u.includes('/drivers.json')).length,1);
  el.querySelector('[data-g="asia"]').click();
  const panel=el.querySelector('.rmb-panel');
  assert.equal(panel.querySelector('details').open,true);
  assert.match(panel.querySelector('summary').textContent,/USDCNH − USDCNY · −12.0 pips · P0.0 · n=64/);
  assert.match(panel.querySelector('summary').textContent,new RegExp(asof));
  const data = [...panel.querySelectorAll('tbody tr')].map(row=>[...row.querySelectorAll('td')].map(x=>x.textContent));
  assert.deepEqual(data,[['−1.000%','0.000%'],['+0.200%','+0.400%'],['−10.0','+2.0'],['0.0','−2.0']]);
  const age=panel.querySelector('[data-rmb-age]');
  assert.equal(age.textContent,'');
  let now=Date.parse(expires)-1;
  w.Date.now=()=>now;
  w.document.dispatchEvent(new w.Event('visibilitychange'));
  assert.equal(age.textContent,'');
  now++;
  w.document.dispatchEvent(new w.Event('visibilitychange'));
  assert.match(age.textContent,/stale by 1/);
});

test('Technicals maintains its original cards and fetches Drivers once, without credentials', async t=>{
  const docs=documents(), {w,el,deps,calls}=page(t,docs);
  await w.MacroDeskTechnicals.render(el,deps);
  await settle();
  assert.equal(el.querySelector('.rmb-panel details').open,false);
  el.querySelector('[data-group="FX G10"]').click();
  await settle();
  assert.equal(el.querySelector('.rmb-panel'),null);
  el.querySelector('[data-group="FX Asia/EM"]').click();
  await settle();
  assert.equal(el.querySelector('.rmb-panel details').open,true);
  el.querySelector('.rmb-panel [data-open="USDCNH"]').click();
  await settle();
  assert.match(el.querySelector('[data-card-title]').textContent,/USDCNH/);
  assert.match(el.querySelector('.rmb-panel').textContent,/PBoC fix/);
  const reads=calls.filter(([url])=>url.includes('drivers.json'));
  assert.equal(reads.length,1);
  assert.equal(reads[0][1].credentials,'omit');
});

test('No basis for invalid dates, early build, future release or unavailable leg', async t=>{
  const {el,w} = page(t,documents());
  for (const patch of [{as_of:'<b>bad'},{first:'bad'},{last:asof},{basis:null},{basis:Infinity},
      {next_close:stamp(2)+'T18:00:00+00:00'},{pct:true},{pct:-1},{n:253}]) {
    const {drivers}=documents();
    Object.assign(drivers.rmb,patch);
    await w.MacroDeskRMB.mount(el,{drivers});
    assert.match(el.textContent,/unavailable/);
    assert.equal(el.querySelector('b'),null);
  }
  for (const patch of [{built_at:asof+'T21:59:59Z'},{built_at:expires},{input_dates:{USDCNH:asof}},
      {input_dates:{USDCNH:stamp(2),USDCNY:asof}},
      {rmb:null},{rmb:undefined}]) {
    await w.MacroDeskRMB.mount(el,{drivers:{...documents().drivers,...patch}});
    assert.match(el.textContent,/unavailable/);
  }
  const {drivers}=documents();
  drivers.rmb.n=59;
  await w.MacroDeskRMB.mount(el,{drivers});
  assert.match(el.textContent,/59 of 60/);
  assert.doesNotMatch(el.textContent,/pips/);
});

test('Mismatched, missing and malicious fixes withhold the gap alone', async t=>{
  const {el,w}=page(t,documents());
  for (const patch of [{d:stamp(-2)},{base:stamp(-2)},{cny:999},{cnh_change:null},{cnh_change:'<img>'}]) {
    const {drivers}=documents();
    Object.assign(drivers.rmb.fix,patch);
    await w.MacroDeskRMB.mount(el,{drivers});
    assert.match(el.textContent,/Matched gap unavailable/);
    assert.match(el.textContent,/−12.0 pips/);
    assert.equal(el.querySelector('img'),null);
  }
});

test('The independent Technicals request cannot hold up or replace a later tab', async t=>{
  const docs=documents(), {el,w,deps}=page(t,docs);
  let finish;
  const first=w.fetch;
  w.fetch=async (url,opts)=>url.includes('drivers.json') ? new Promise(done=>{finish=done}) : first(url,opts);
  await w.MacroDeskTechnicals.render(el,deps);
  assert.ok(el.querySelector('.ti-intro'));
  el.textContent='next tab';
  finish({ok:true,json:async()=>docs.drivers});
  await settle();
  assert.equal(el.textContent,'next tab');
});

test('Comparison fits a phone and supports dark mode on both tabs', async t=>{
  const browser = await require('playwright').chromium.launch();
  t.after(()=>browser.close());
  for (const [width,theme] of [[360,'light'],[390,'dark']]) {
    const p=await browser.newPage({viewport:{width,height:844},isMobile:true,hasTouch:true,colorScheme:theme});
    await p.setContent('<meta name="viewport" content="width=device-width, initial-scale=1"><main style="padding:12px"></main>');
    await p.addStyleTag({path:script('style.css')});
    for (const f of ['lag','drivers','rmb','technicals']) await p.addScriptTag({path:script(f+'.js')});
    await p.evaluate(({docs,seed})=>{
      Date.now=()=>seed;
      window.fetch=async u=>({ok:true,json:async()=>u.includes('drivers.json')?docs.drivers:
        u.includes('indicators.json')?docs.index:null});
      window.deps={esc:String,active:()=>true,store:()=>null};
    },{docs:documents(),seed});
    for (const id of ['Drivers','Technicals']) {
      await p.evaluate(id=>window['MacroDesk'+id].render(document.querySelector('main'),window.deps),id);
      await p.locator('.rmb-panel summary').tap();
      const panel=p.locator('.rmb-panel');
      assert.equal(await panel.locator('details').getAttribute('open'),'');
      assert.equal(await panel.evaluate(x=>x.scrollWidth<=x.clientWidth+1 && x.getBoundingClientRect().right<=innerWidth),true);
      assert.match(await panel.innerText(),/09:15 Shanghai/);
    }
    await p.close();
  }
});

test('A mainland holiday cannot age the last matched mark before the next CFETS session', async t=>{
  const {el,w}=page(t,documents());
  const {drivers}=documents();
  const end='2027-02-04', reopens='2027-02-15T22:00:00+00:00';
  drivers.input_dates={USDCNH:end,USDCNY:end};
  drivers.built_at=end+'T22:40:00+00:00';
  Object.assign(drivers.rmb,{as_of:end,next_close:reopens,last:'2027-02-03'});
  let now=Date.parse(reopens)-1;
  w.Date.now=()=>now;
  w.MacroDeskLagLabel=()=>'stale by 7 trading days';
  await w.MacroDeskRMB.mount(el,{drivers});
  const tag=el.querySelector('[data-rmb-age]');
  assert.equal(tag.textContent,'');
  now++;
  w.document.dispatchEvent(new w.Event('visibilitychange'));
  assert.match(tag.textContent,/stale by 1/);
});
