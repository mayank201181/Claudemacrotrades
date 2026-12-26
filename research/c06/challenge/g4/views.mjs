// Offline Countries rendering. No live charts, app credentials or private routes.
import fs from 'node:fs';
import vm from 'node:vm';
import path from 'node:path';
import {execFileSync} from 'node:child_process';
const [root, target] = process.argv.slice(2);
const dir = path.join(process.env.C06_CACHE, 'countries');
const read = name => JSON.parse(fs.readFileSync(path.join(dir,name),'utf8'));
const data = read('countries.json');
const hist = Object.fromEntries(fs.readdirSync(path.join(dir,'hist')).map(n=>[n, read('hist/'+n)]));
async function inspect(rev) {
  const source = execFileSync('git',['-C',root,'show',rev+':site/countries.js'],{encoding:'utf8'});
  const anchor = {click(){},remove(){}};
  let blob;
  const env = {now:data.fetch_utc, Blob, window:{URL:{createObjectURL:b=>{blob=b;}}},
    document:{getElementById:()=>true,createElement:()=>anchor,body:{appendChild(){}}},
    fetch:async url=>{
      const file = String(url).split('/').pop();
      if (file==='countries.json') return {ok:true,json:async()=>data};
      if (Object.hasOwn(hist,file)) return {ok:true,json:async()=>hist[file]};
      throw new Error('Unexpected route');
    }};
  vm.createContext(env);
  vm.runInContext('Date.now=()=>Date.parse(now)',env);
  vm.runInContext(source.replace('{ render };','{ render, rowHtml, glanceHtml, histPanel, HIDE };'),env);
  const api=env.window.MacroDeskCountries;
  await api.render({querySelectorAll:()=>[],querySelector:()=>null},{esc:String,active:()=>true});
  const visible=data.rows.filter(r=>!api.HIDE.has(r.i));
  const report={rows:visible.length,missingRetained:0,falseKept:0,gdpShareLabels:0,
    quarterlyAsMonthly:0,pricedPath:0,indexLabelsChecked:0,chartErrors:0,csvErrors:0,
    clippingRule:source.includes('text-overflow: ellipsis; }')&&/\.cty-row \.u[^}]*text-overflow: ellipsis/.test(source),
    phoneHorizon:/\.chg\.three::before.*3m /.test(source)};
  for(const c of new Set(visible.map(r=>r.c))){
    const glance=api.glanceHtml(visible.filter(r=>r.c===c),String);
    if(/<b>Growth<\/b>[^]*?class="u">% GDP/.test(glance.split('<b>Inflation')[0]))report.gdpShareLabels++;
    if(glance.includes('<b>Priced path</b>'))report.pricedPath++;
  }
  for(const r of visible){
    const display=api.rowHtml(r,String,false).replace(/<[^>]*>/g,' ');
    if(r.st==='retained'&&r.i!=='auction_calendar'&&!/\bkept\b/.test(display))report.missingRetained++;
    if(r.st==='unavailable'&&/\bkept\b/.test(display))report.falseKept++;
    if(r.i==='core_cpi_mom'&&r.f.startsWith('quarter')&&display.includes('Core CPI m/m'))report.quarterlyAsMonthly++;
    const h=hist[r.c.toLowerCase().replace(/ +/g,'_')+'.json']?.[r.i];
    if(h?.u!=='percentage balance'||!r.u.includes('index')||r.u.includes('or an index'))continue;
    report.indexLabelsChecked++;
    const button={},box={querySelectorAll:()=>[],querySelector:()=>button};
    await api.histPanel(box,r,String);
    if(!box.innerHTML.includes(r.u))report.chartErrors++;
    button.onclick({stopPropagation(){}});
    if(!(await blob.text()).split('\n')[0].includes(r.u.replace(/[,"\n\r]/g,' ')))report.csvErrors++;
  }
  return report;
}
console.log(JSON.stringify({'9a73870':await inspect('9a73870'),[target]:await inspect(target)},null,2));
