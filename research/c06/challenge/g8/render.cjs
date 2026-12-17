// Offline challenge. Compare each actual SVG path with its displayed guide. No live requests or layout assumptions.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { JSDOM } = require(require.resolve('jsdom', { paths: [path.resolve('tests')] }));
const read = f => fs.readFileSync(f, 'utf8');

async function render(checkout, name, tab) {
  const doc = JSON.parse(read(path.join(process.env.C06_CACHE, name === 'altdata' ? 'alt/alt.json' : 'asiaflows/asiaflows.json')));
  const {window:w} = new JSDOM('<main></main>', {runScripts:'outside-only'});
  w.Date = class extends Date {
    constructor(...args) { super(...(args.length ? args : [doc.built_at])); }
    static now() { return Date.parse(doc.built_at); }
  };
  w.fetch=async () => ({ ok:true, json:async () => doc });
  w.eval(read(path.join(checkout, 'site', name + '.js')));
  const root = w.document.querySelector('main');
  w[tab].render(root, {esc:String, active:()=>true});
  await new Promise(resolve=>setImmediate(resolve));
  const rows = () => [...root.querySelectorAll('tr[data-id]')];
  assert.equal(rows().length, doc.series.length);
  const open = id => {
    const find = () => root.querySelector('tr[data-id="'+id+'"]');
    if (!find().nextElementSibling.nextElementSibling?.matches('.detail')) find().click();
    return find().nextElementSibling.nextElementSibling;
  };
  return {doc,root,rows,open,close:()=>w.close()};
}

async function flows(checkout) {
  const {doc,root,rows,open,close}=await render(checkout,'asiaflows','MacroDeskAsiaFlows');
  const result = {
    same_window_legacy_claims:(root.textContent.match(/over the same \d+ (days|weeks)/g)||[]).length,
    prior_ytd_missing_but_claimed:0, raw_short_without_comparison:0, missing_count_visible:0,
    ph_backlog_labelled_weeks:root.textContent.includes(doc.backlog.ph+' weeks to go'),
    nonzero_points:0, opposite_side:0, on_guide:0, latest_opposite:0
  };
  for(const row of rows()) {
    const p=doc.series.find(p=>p.id===row.dataset.id);
    const sub=row.nextElementSibling.textContent;
    if(p.ytd!=null && p.ytd_prev==null && /YTD [+-]\d/.test(sub)) ++result.prior_ytd_missing_but_claimed;
    if(p.sum_short!=null && !/pct \d|prev [+-]?\d/.test(row.cells[3].textContent)) ++result.raw_short_without_comparison;
    const detail=open(p.id);
    if(p.missing && detail.textContent.includes(p.missing+' missing')) ++result.missing_count_visible;
    const zero=Number(detail.querySelector('svg line').getAttribute('y1'));
    const points=[...detail.querySelector('svg path').getAttribute('d').matchAll(/,([\d.]+)/g)].map(m=>Number(m[1]));
    const mids=p.hist.mid.filter(Number.isFinite);
    assert.equal(points.length,mids.length);
    mids.forEach((v,i)=>{
      if(!v) return;
      ++result.nonzero_points;
      if(zero===points[i]) ++result.on_guide;
      else if (Math.sign(zero-points[i])!==Math.sign(v)) {
        ++result.opposite_side;
        if(i===mids.length-1) ++result.latest_opposite;
      }
    });
  }
  close();
  return result;
}

async function alt(checkout) {
  const {doc,root,rows,open,close}=await render(checkout,'altdata','MacroDeskAlt');
  const result={level_headers_and_units:0, excluded_seasons_plotted:0, visible_dates:0, alert_count_matches:false};
  for(const row of rows()){
    const p=doc.series.find(p=>p.id===row.dataset.id);
    if(row.cells[1].textContent.includes(p.as_of)) ++result.visible_dates;
    if(p.kind==='level' && row.closest('table').tHead.textContent.includes('Level pct') &&
       row.cells[4].textContent.includes(p.id==='wei' ? 'pp' : 'pts')) ++result.level_headers_and_units;
    if(p.kind==='daily') {
      const detail=open(p.id);
      result.excluded_seasons_plotted += [...detail.querySelectorAll('svg text')].some(t=>/^202[012]$/.test(t.textContent));
    }
  }
  result.alert_count_matches=root.querySelectorAll('.card li').length===doc.alerts.length;
  close();
  return result;
}

(async()=>{
  const out={};
  for(const [i,checkout] of process.argv.slice(2).entries()){
    out[i?'draft':'pinned']={flows:await flows(checkout),alt:await alt(checkout)};
  }
  console.log(JSON.stringify(out,null,2));
})().catch(e=>{console.error(e);process.exitCode=1;});
