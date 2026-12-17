// Compare the country view and the indicator view against the frozen compact file.
import fs from 'node:fs';
import path from 'node:path';
import vm from 'node:vm';
import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
const [repo,rev] = process.argv.slice(2);
const doc = JSON.parse(fs.readFileSync(path.join(process.env.C06_CACHE,'countries/countries.json'),'utf8'));
async function renderer(ref) {
  const source = execFileSync('git',['-C',repo,'show',ref+':site/countries.js'],{encoding:'utf8'});
  const ctx={window:{},document:{getElementById:()=>true}, now:doc.fetch_utc,
    fetch:async()=>({ok:true,json:async()=>structuredClone(doc)})};
  vm.createContext(ctx);
  vm.runInContext('Date.now=()=>Date.parse(now)',ctx);
  vm.runInContext(source.replace('{ render };','{ render, rowHtml };'),ctx);
  const api = ctx.window.MacroDeskCountries;
  await api.render({querySelectorAll:()=>[],querySelector:()=>null},{esc:String,active:()=>true});
  return (r,group)=>api.rowHtml(r,String,group);
}

function check(row,group,base) {
  const counts = {total:0,checked:0,india:0,annualOld:0,monthlyOld:0,oldWithWarning:0,falseOld:0,
    bnAndSourceScale:0,billions:0,shares:0,unitNeedsClarification:0,mainRanks:0,
    listed:0,missingImport:0,missingImportAsZero:0,validZero:0,importOnlySurvives:0};
  for(const r of doc.rows) {
    if (typeof r.v!=='string' || !/^[\[{]/.test(r.v)) continue;
    const html = row(r,group);
    counts.total++;
    if(r.c==='India') {
      if (base) assert.equal(html,base(r,group));
      counts.india++;
      continue;
    }
    counts.checked++;
    const unit = html.split('<span class="u">')[1].split(' · ')[0];
    const display = html.split('<div class="v txt">')[1].split('<span')[0];
    const past = r.age > (r.f==='monthly' ? 75 : 500);
    if(past) counts[r.f+'Old']++;
    if (html.includes('observation') && html.includes(r.age+'d old')) counts[past?'oldWithWarning':'falseOld']++;
    if (/ bn\b/.test(display) && /USD (thousands|millions)/i.test(unit)) counts.bnAndSourceScale++;
    if (r.i.includes('top5_partners')) {
      counts.shares++;
      if(!display.includes('%') || !/share of (imports|exports)/i.test(unit) || /USD/.test(unit)) counts.unitNeedsClarification++;
    } else {
      counts.billions++;
      if(!/USD bn/.test(unit) || !/ bn\b/.test(display)) counts.unitNeedsClarification++;
    }
    if (r.i==='main_commodity_export') {
      const top=JSON.parse(doc.rows.find(t=>t.c===r.c && t.d===r.d && t.i==='exports_top5_products').v);
      const amount=JSON.parse(r.v).usd_thousands;
      const rank=1+top.filter(o=>o.usd_thousands>amount).length;
      if (html.includes('#'+rank+' of 5 HS6 exports')) counts.mainRanks++;
    }
    if(r.i==='china_customs_by_partner_preliminary') {
      const listed=Object.values(JSON.parse(r.v));
      counts.listed=listed.length;
      counts.missingImport=listed.filter(x=>!Number.isFinite(x.imports_usd_million)).length;
      const only = {...r,v:JSON.stringify({A:{exports_usd_million:1000},B:{imports_usd_million:0,exports_usd_million:2000},
                                        C:{imports_usd_million:3000}})};
      const text = row(only,group);
      counts.missingImportAsZero = +/A exp 1\.0 \/ imp 0\.0/.test(text);
      counts.validZero = +/B exp 2\.0 \/ imp 0\.0/.test(text);
      counts.importOnlySurvives = +/C exp — \/ imp 3\.0/.test(text);
    }
  }
  return counts;
}
const base = await renderer('9a73870');
const next = await renderer(rev);
const report = {};
for(const [label,fn] of [['9a73870',base],[rev,next]]) {
  const country=check(fn,false,base), indicator=check(fn,true,base);
  assert.deepEqual(country,indicator);
  report[label]=country;
}
console.log(JSON.stringify(report,null,2));
