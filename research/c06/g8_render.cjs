// node research/c06/g8_render.cjs [path to pinned data root]
const assert = require('node:assert/strict');
const path = require('node:path');
const fs = require('node:fs');
const {JSDOM} = require(require.resolve('jsdom', {paths:[path.resolve('tests')]}));

const seed=String(20261216);
const day=[seed.slice(0,4),seed.slice(4,6),seed.slice(6)].join('-');
const ago=n=>new Date(Date.parse(day)-n*86400000).toISOString().split('T')[0];
const meta={built_at:new Date().toISOString(),errors:[]};
const load=(folder,name)=>JSON.parse(fs.readFileSync(path.join(process.argv[2],folder,name+'.json')));

async function render(file, tab, data) {
  const dom = new JSDOM('<main></main>', {runScripts:'outside-only'});
  const w = dom.window;
  w.innerWidth=390;
  w.fetch=async ()=>({ok:true,json:async()=>data});
  w.eval(fs.readFileSync('site/'+file+'.js','utf8'));
  const root=w.document.querySelector('main');
  w[tab].render(root,{esc:String,active:()=>true});
  await new Promise(resolve=>setImmediate(resolve));
  assert.equal(root.querySelectorAll('tr.click').length,data.series.length);
  return {root,close:()=>w.close()};
}

async function flows() {
  const sample={id:'ph_foreign',name:'Test',ccy:'PHP',freq:'daily',as_of:day,fx_sign:1,
                fx_chg_mid:-.01,fx_window_start:ago(30),fx_window_end:ago(1),backlog:7,last:-.01,missing:2,ytd:15,
                sum_short:2,pct_short:64.5,pct_last:50,read:'Legacy; YTD +15m. More text',
                hist:{d:[ago(2),ago(1),day],v:[-9,1,-.01],mid:[-2,1,11]}};
  const data=process.argv[2]?load('asiaflows','asiaflows'):{...meta,series:[sample]};
  const panel=await render('asiaflows','MacroDeskAsiaFlows',data);
  const {root}=panel;
  assert.ok(!root.textContent.includes('FX same window'));
  assert.ok(!root.textContent.includes('vs USD over the same'));
  const ph=data.series.find(p=>p.id==='ph_foreign');
  if(ph.backlog) assert.ok(root.textContent.includes(ph.backlog+' weeks to go'));
  for(const p of data.series) {
    const tr=root.querySelector('[data-id="'+p.id+'"]');
    assert.ok(tr.cells[2].textContent.includes('pct '+p.pct_last));
    assert.ok(tr.cells[3].textContent.includes('pct '+(p.pct_short ?? (p.n_short===1?p.pct_last:'n/a'))));
    if(p.ytd != null && p.ytd_prev == null) assert.ok(!/YTD [+-]\d/.test(tr.nextElementSibling.textContent));
    if(!tr.nextElementSibling.nextElementSibling?.matches('.detail')) tr.click();
    const detail=root.querySelector('[data-id="'+p.id+'"]').nextElementSibling.nextElementSibling;
    const zero=Number(detail.querySelector('svg line').getAttribute('y1'));
    const ys=[...detail.querySelector('svg path').getAttribute('d').matchAll(/,([\d.]+)/g)].map(m=>Number(m[1]));
    const mids=p.hist.mid.filter(Number.isFinite);
    assert.equal(ys.length,mids.length);
    mids.forEach((m,i)=>{if(Math.abs(ys[i]-zero)>.05) assert.equal(ys[i]<zero,m>0,p.id);});
    if(p.missing) assert.ok(detail.textContent.includes(p.missing+' missing'));
    if(p.ytd != null && p.ytd_prev == null) assert.ok(detail.textContent.includes('prior YTD unavailable'));
  }
  if(!process.argv[2]){
    assert.ok(root.textContent.includes(sample.fx_window_start+' to '+sample.fx_window_end));
    assert.ok(root.textContent.includes('-0.01%'));
    assert.ok(root.textContent.includes('-0.01m'));
  } else {
    assert.ok(root.textContent.includes('classification of investment funds'));
    assert.ok(root.textContent.includes('positive = outflow from JPY'));
  }
  panel.close();
  console.log('Flow conventions and calendar labels PASS',data.series.length);
}

async function alt() {
  const sample={id:'tsa',name:'Trial series',country:'US',kind:'daily',group:'travel',max_lag:4,as_of:day,
    latest:{date:day,pct_start:ago(100),pct_n:50,pct_n_28:39,pct_n_91:20,pct_yoy28_adj:99.5},
    overlay:{series:{2019:[1,2,null,3],2022:[1,2,3,4],2026:[5,4,2,null]},end_offset:1,len:4}};
  const level={...sample,group:'Labour',kind:'level',id:'wei',
    latest:{date:day,value:1.1,yoy_diff:0.1,pct:94.7,chg:-0.5}};
  const orders={...level,id:'tw_orders',unit:'US$ million',country:'TWN',group:'Taiwan'};
  const missing={...sample,id:'claims',kind:'weekly',group:'claims',as_of:ago(30),latest:{seasonal_rank:null}};
  const data=process.argv[2]?load('alt','alt'):{...meta,series:[sample,level,missing,orders],alerts:['! claims | stale fixture']};
  const panel=await render('altdata','MacroDeskAlt',data);
  const {root}=panel;
  const titles=[...root.querySelectorAll('th')].map(t=>t.textContent);
  assert.ok(titles.includes('Level pct'));
  assert.ok(!titles.includes('Shorter / change'));
  assert.ok(!root.textContent.includes('rank null'));
  assert.ok(!root.textContent.includes('stale fixture'));
  assert.ok([...root.querySelectorAll('svg text')].every(t=>t.textContent!=='2022'));
  assert.ok(root.querySelector('[data-id="wei"]').textContent.includes(' pp'));
  for (const p of data.series.filter(p=>p.unit==='US$ million' && !p.error)) {
    const row=root.querySelector('[data-id="'+p.id+'"]');
    assert.equal(row.closest('table').querySelectorAll('th')[3].textContent,'Level pct');
    assert.ok(!row.textContent.includes(' pp'));
    if (p.latest.chg!=null) assert.ok(row.cells[4].textContent.includes(p.unit));
    if (p.latest.yoy_diff!=null) assert.ok(row.cells[2].textContent.includes(p.unit));
  }
  assert.ok(root.querySelector('.detail').textContent.includes('28d pct'));
  if(!process.argv[2]){
    assert.ok(root.textContent.includes('7d n=50 · 28d n=39 · 91d n=20'));
    assert.ok(root.textContent.includes('94.7'));
    assert.ok(root.querySelector('.detail svg path').getAttribute('d').split('M').length===3);
  } else {
    assert.ok(!root.textContent.includes('undefined'));
    root.querySelector('[data-id="jet"]').click();
    assert.ok(root.textContent.includes('4w n='));
  }
  panel.close();
  console.log('Alt comparisons and calendar labels PASS',data.series.length);
}

Promise.all([flows(),alt()]).catch(err=>{console.error(err);process.exitCode=1;});
