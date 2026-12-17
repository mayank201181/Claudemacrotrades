// Execute the pinned renderer for all country pages with the public payload.
// A row inside a collapsed detail is counted once. No private chart is opened.
import fs from 'node:fs';
import path from 'node:path';
import vm from 'node:vm';
import {fileURLToPath} from 'node:url';
const here = path.dirname(fileURLToPath(import.meta.url));
const root = process.env.C06_BASE_ROOT || path.resolve(here,'../../..');
const payload = path.join(process.env.C06_CACHE||path.join(root,'../data'),'countries/countries.json');
const data = JSON.parse(fs.readFileSync(payload,'utf8'));
const src = fs.readFileSync(path.join(root,'site/countries.js'),'utf8');
const report = {pages:0, rendered:0, duplicateKeys:0, missingRetention:[], falseKept:[],
                growthAsShare:[], quarterlyAsMonthly:[], keptOverview:[], mislabeledPath:[],
                pastAuction:[], calendarOnly:[], hidden:0};
for(const c of new Set(data.rows.map(r=>r.c))) {
  const ctx = {window:{},document:{getElementById:()=>true},now:data.fetch_utc,
    localStorage:{getItem:key=>key==='md.cty.sel'?c:null},
    fetch:async()=>({ok:true,json:async()=>data})};
  vm.createContext(ctx);
  vm.runInContext('Date.now=()=>Date.parse(now)',ctx);
  vm.runInContext(src,ctx);
  const el={querySelectorAll:()=>[],querySelector:()=>null};
  await ctx.window.MacroDeskCountries.render(el,{esc:String,active:()=>true});
  const html = el.innerHTML, names = [...html.matchAll(/data-k="([^"]+)"/g)].map(m=>m[1]);
  const head = html.split('cty-glance')[1]?.split('cty-block')[0] || '';
  report.pages++;
  report.rendered+=names.length;
  report.duplicateKeys+=names.length-new Set(names).size;
  if (/<b>Growth<\/b>[^]*?class="u">% GDP<\/span>/.test(head.split('<b>Inflation')[0])) report.growthAsShare.push(c);
  if (head.includes('<b>Priced path</b>')) report.mislabeledPath.push(c);
  for (const r of data.rows.filter(x=>x.c===c)) {
    const id=c+'|'+r.i;
    if (!names.includes(id)) {report.hidden++;continue;}
    const section=html.split('data-k="'+id+'"')[1].split(/<div class="cty-row|<\/details>|<p class="note"/)[0];
    const printed=section.replace(/<[^>]+>/g,' ');
    if(r.st==='retained' && !/\bkept\b/.test(printed)) report.missingRetention.push(id);
    if(r.st==='unavailable' && /\bkept\b/.test(printed)) report.falseKept.push(id);
    if(/^quarter/i.test(r.f) && /Core CPI m\/m/.test(printed)) report.quarterlyAsMonthly.push(id);
    if(r.i==='auction_calendar' && r.v && r.v<data.as_of && printed.includes(r.v))
      report.pastAuction.push(id+' '+r.v);
    if(r.st==='calendar' && r.d===data.as_of && !r.scheduled_time) report.calendarOnly.push(id);
    if(r.st==='retained' && (r.i==='cpi_yoy'||r.i==='real_policy_rate') && !/\bkept\b/.test(head))
      report.keptOverview.push(id);
  }
}
console.log(JSON.stringify(report));
fs.writeFileSync(path.join(here,'ui.json'),JSON.stringify(report,null,2)+'\n');
