// Usage: node research/c06/g2/view.cjs CHECKOUT CACHE/seasonality. Run check.py first.
const {resolve} = require('node:path');
const {readFileSync} = require('node:fs');
const {JSDOM} = require('node:module').createRequire(resolve('tests/package.json'))('jsdom');
const [src, dir] = process.argv.slice(2);
const dom = new JSDOM('<main></main>', {runScripts:'outside-only'});
const w = dom.window, el = w.document.querySelector('main');
const get = f => JSON.parse(readFileSync(resolve(dir, f), 'utf8'));
const meta = get('meta.json'), calls = [], out = {};
w.fetch = async url => {
  const name = new URL(url).pathname.split('/seasonality-data/')[1];
  calls.push(name);
  return {ok:true, json:async () => get(name)};
};
w.eval(readFileSync(resolve(src,'site/seasonality.js'), 'utf8'));
const tick = () => new Promise(resolve => setImmediate(resolve));
const draw = async () => {
  w.MacroDeskSeasonality.render(el,{esc:String,active:()=>true});
  await tick();
};
const click = async css => { el.querySelector(css).click(); await tick(); };
const select = async (k,v) => {
  const x = el.querySelector('[data-sel="'+k+'"]');
  x.value = String(v); x.dispatchEvent(new w.Event('change')); await tick();
};
async function run() {
  await draw();
  await draw();
  out.meta_reads_on_two_visits = calls.filter(n => n==='meta.json').length;
  out.luck_reported_if_all_flat_20 = w.MacroDeskSeasonality._test.luck(0,20);
  await click('[data-view=upcoming]');
  await click('[data-view=multi]');
  out.fx_mismatch_symbols = meta.series.filter(x=>x.group==='FX' && x.status==='mismatch').length;
  out.badges_on_two_fx_tables = (el.textContent.match(/source mismatch/g)||[]).length;
  await click('[data-view=align]');
  // Choose a month for which the shortest-history name passes, then a week absent for it.
  const id = getFromCheck().short_example.id;
  const g = meta.series.find(s=>s.id===id).group;
  const cal = get(meta.groups.find(x=>x.name===g).file)[id];
  const week = Array.from({length:53},(_,i)=>i).find(i=>Object.values(cal.w).every(r=>r[i]==null));
  const month = Array.from({length:12},(_,i)=>i).find(i=>{
    const vals = Object.values(cal.m).reverse().map(r=>r[i]).filter(Number.isFinite).slice(0,3);
    return vals.length===3 && vals.every(v=>v*vals[0]>0);
  });
  await select('month',month); await select('week',week);
  await click('[data-k=period] [data-v=m]');
  out.month_only = {id, month:month+1, unselected_week:week+1, row:!!el.querySelector('[data-sid="'+id+'"]'),
    error:el.querySelector('.empty')?.textContent || null};
  await click('[data-view=analogs]');
  await click('[data-k=group] [data-v=All]');
  const payload = get('analogs.json');
  const short = Object.keys(payload).find(k=>payload[k]['42']?.length < 5);
  const tr = el.querySelector('[data-pick="'+short+'"]').closest('tr');
  out.analogs = {id: short, total_available:payload[short]['42'].length,
    denominator:Number(tr.cells[2].textContent.split('/')[1])};
  await click('[data-view=deep]');
  await select('sid',id);
  out.chart_years = [...el.textContent.matchAll(/[0-9–]+Y average/g)].map(m=>m[0]);
  console.log(JSON.stringify(out,null,2));
}
function getFromCheck(){return require('./checks.json');}
run().finally(()=>w.close());
