// Offline UI replay of a matched Technicals / TL1 / 4H release. No navigation or live services.
'use strict';
const fs = require('node:fs');
const path = require('node:path');
const {JSDOM} = require(require.resolve('jsdom',{paths:[path.resolve('tests')]}));
const base = process.env.C06_CACHE || path.join(__dirname,'../../../../data');
const load = (group,name) => JSON.parse(fs.readFileSync(path.join(base,group,name),'utf8'));
const idx = load('technicals','indicators.json');
const comp = load('technicals','ta_comparisons.json');
const h4 = load('technicals-h4','h4.json');
const labs = load('trend','labels.json');
const summary = load('trend','ta_summary.json');
const db = {'indicators.json':idx,'ta_comparisons.json':comp,'labels.json':labs,'ta_summary.json':summary,'h4.json':h4};
const asof = Date.parse(h4.generated_utc);
const HOUR = 3600000;
const stamp = s => String(s).slice(0,16).replace('T',' ');
const settle = () => new Promise(r=>setImmediate(r));
const ids = new Map(idx.assets.map(a=>[a.id,a]));
const report = {asof:h4.generated_utc};
function screen(tab,fail=false){
  const dom=new JSDOM('<main></main>',{url:'https://example.invalid/',runScripts:'outside-only',pretendToBeVisual:true});
  const w=dom.window,root=w.document.querySelector('main');
  let now=asof,hits=0;
  w.Date.now=()=>now;
  w.fetch=async(url,opts)=>{
    const id=new URL(url).pathname.split('/').at(-1);
    if (id==='h4.json'){
      hits++;
      if (fail) {
        if(hits>=3) return new Promise(()=>{}); // bound the failing-request probe
        return {ok:false,status:503};
      }
    }
    if (!db[id] || opts.credentials!=='omit') throw Error('Unexpected request');
    return {ok:true,json:async()=>structuredClone(db[id])};
  };
  w.eval(fs.readFileSync(path.resolve('site',tab+'.js'),'utf8'));
  const deps={active:()=>true,esc:x=>String(x??'').replace(/[<>&"]/g,''),store:()=>'',rpc:async()=>({})};
  const app=tab==='technicals'?w.MacroDeskTechnicals:w.MacroDeskTrend;
  return {open:async()=>{await app.render(root,deps);await settle();},hits:()=>hits,
          click:async s=>{root.querySelector(s)?.click();await settle();},
          later:()=>{now+=4*HOUR;},close:()=>w.close(),one:s=>root.querySelector(s),all:s=>Array.from(root.querySelectorAll(s))};
}
async function technicals(){
  const ui=screen('technicals');
  await ui.open();
  const rows=()=>ui.all('.ti-overview tbody tr');
  const showAll=()=>ui.one('[data-more=overview]')?.getAttribute('aria-expanded')==='false'?ui.click('[data-more=overview]'):settle();
  report.comparison_warning=!!ui.one('.ti-comparison-issue');
  await showAll();
  report.daily_visible=rows().length;
  report.neutral_only_contraction=rows().filter(r=>comp.rows[r.dataset.row].D?.new?.join()==='contraction').length;
  report.flag_described_as_flip=/flip on the last bar|flipped last bar/i.test(ui.one('[data-block=overview]').textContent);
  await ui.click('[data-ovtf=W]');
  await showAll();
  report.weekly_rows=rows().length;
  report.wrong_weekly_date=rows().filter(r=>r.querySelector('time')?.textContent!==ids.get(r.dataset.row).weeklySession).length;
  await ui.click('[data-ovtf=H4]');
  await showAll();
  report.h4_rows=rows().length;
  report.missing_h4_close=rows().filter(r=>!r.textContent.includes(stamp(h4.assets[r.dataset.row].last_bar_end_utc))).length;
  report.h4_marked_daily_stale=rows().filter(r=>r.querySelector('.ti-lag')).length;
  report.coverage_text=ui.all('.ti-tile b').at(-1)?.textContent;
  ui.later();
  await ui.click('[data-ovsort=name]');
  report.expired_h4_rows=rows().length;
  ui.close();
  const retry=screen('technicals',true);
  await retry.open();await retry.click('[data-ovtf=H4]');
  report.h4_fetches_on_one_failure=retry.hits();
  retry.close();
}
async function trend(){
  const ui=screen('trend');
  await ui.open();
  const rows=()=>ui.all('.tl-grid tbody tr');
  const id=r=>r.querySelector('.tl-name').dataset.full;
  const map=Object.fromEntries(summary.rows.map(r=>[r.asset,r.technical_id]));
  const h=r=>h4.assets[map[id(r)]||id(r)];
  const active=rows().filter(r=>h(r)?.current&&h(r)?.trend);
  report.current_h4_available=active.length;
  report.missing_h4_joins=active.filter(r=>!r.cells[6].querySelector('.tl-up,.tl-dn')).map(id).sort();
  report.trend_missing_close=active.filter(r=>!r.cells[6].textContent.includes(stamp(h(r).last_bar_end_utc))).length;
  report.trend_labels_with_date=rows().filter(r=>r.querySelector('.dr-clock')?.textContent.match(/\d{4}-\d\d-\d\d/)).length;
  report.trend_change_scope=[];
  for (const n of [1,2,3]) {
    await ui.click('[data-w="'+n+'"]');
    const stated=Number(ui.one('#tlBox .card').textContent.match(/(\d+) current markets changed/)?.[1]);
    const scored=rows().filter(r=>!r.classList.contains('tl-stale') && r.querySelector('.tl-chg').textContent.trim()).length;
    report.trend_change_scope.push({n,stated,scored});
  }
  ui.later();
  await ui.click('[data-k=att]');
  report.trend_aged_h4_cells=rows().filter(r=>r.cells[6]?.querySelector('.tl-up,.tl-dn')).length;
  await ui.click('#trRefresh');
  report.h4_requests_after_refresh=ui.hits();
  report.trend_expired_h4_cells=rows().filter(r=>r.cells[6]?.querySelector('.tl-up,.tl-dn')).length;
  ui.close();
}
(async()=>{await technicals();await trend();console.log(JSON.stringify(report,null,2));})();
