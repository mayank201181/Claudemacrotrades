// Exercise both table orientations, country detail and the public chart renderer offline.
import fs from 'node:fs';
import path from 'node:path';
import vm from 'node:vm';
import {execFileSync} from 'node:child_process';
import assert from 'node:assert/strict';
const [tree, ref] = process.argv.slice(2);
const root = path.join(process.env.C06_CACHE, 'countries');
const read = name => JSON.parse(fs.readFileSync(path.join(root,name),'utf8'));
const doc = read('countries.json');
const hist = Object.fromEntries(fs.readdirSync(path.join(root,'hist')).map(n=>[n,read('hist/'+n)]));
async function evaluate(rev) {
  const source = execFileSync('git',['-C',tree,'show',rev+':site/countries.js'],{encoding:'utf8'});
  const env={document:{getElementById:()=>true},window:{},now:doc.fetch_utc,
    fetch:async url=>{
      const file = String(url).split('/').pop();
      if(file==='countries.json') return {ok:true,json:async()=>structuredClone(doc)};
      if(Object.hasOwn(hist,file)) return {ok:true,json:async()=>hist[file]};
      throw Error('offline');
    }};
  vm.createContext(env);
  vm.runInContext('Date.now=()=>Date.parse(now)',env);
  vm.runInContext(source.replace('{ render };','{ render, rowHtml, glanceHtml, moreHtml, histPanel, HIDE };'),env);
  const api=env.window.MacroDeskCountries;
  await api.render({querySelectorAll:()=>[],querySelector:()=>null},{esc:String,active:()=>true});
  const africa=doc.rows.filter(r=>r.c==='South Africa');
  const za=africa.find(r=>r.i==='current_account'), ratio=africa.find(r=>r.i==='current_account_gdp');
  const detail = api.moreHtml(za,String);
  const rule = (r)=>[api.rowHtml(r,String,false),api.rowHtml(r,String,true)].every(s=>/SARB API/.test(s));
  const output = {apiBasisBothViews:rule(ratio),apiBasisGlance:/SARB API/.test(api.glanceHtml(africa,String)),
    unclearBrokenLink:detail.includes(za.src) && !detail.includes('404'),
    failedWorkbookDisclosed:!detail.includes(za.src) && detail.includes('404'),
    healthyLinkSurvives:api.moreHtml({...za,st:'ok',e:null},String).includes(za.src),
    otherCountryMisattributed:rule({...ratio,c:'New Zealand'}),
    changedProviderMisattributed:rule({...ratio,ag:'new source',src:''}),
    panels:0,originalAvailable:0,changedSameDateAvailable:0,changedDateAvailable:0,
    smallScale:0,largeScale:0,indiaExcluded:0};
  async function attempt(r) {
    const box = {querySelectorAll:()=>[], querySelector:()=>({})};
    await api.histPanel(box,r,String);
    return box.innerHTML.includes('Download CSV');
  }
  for (const r of doc.rows) {
    if(api.HIDE.has(r.i)) continue;
    const file=r.c.toLowerCase().replace(/[^a-z]+/g,'_').replace(/^_|_$/g,'')+'.json';
    const h=hist[file]?.[r.i]?.p;
    if(!h || h.length<2 || !Number.isFinite(r.v)) continue;
    if (r.c==='India') {output.indiaExcluded++;continue;}
    const [d,v] = h.at(-1);
    assert.equal(d,r.d);
    output.panels++;
    output.originalAvailable+=Number(await attempt(r));
    const small = Math.abs(v)<10;
    output[small?'smallScale':'largeScale']++;
    // Vary the compact figure, leaving both the chart and its date unchanged.
    output.changedSameDateAvailable+=Number(await attempt({...r,v:r.v+(small ? .0002 : .02)}));
    output.changedDateAvailable+=Number(await attempt({...r,d:h.at(-2)[0]}));
  }
  return output;
}
const record = {};
for (const sha of ['9a73870','4f7f2a8',ref])record[sha]=await evaluate(sha);
console.log(JSON.stringify(record,null,2));
