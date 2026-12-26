// Visible timer, resume and new render at the first Monday CFTC publication.
// Run from the audit checkout with the combined code tree as the argument.
const { readFileSync, existsSync }=require('node:fs');
const { execFileSync }=require('node:child_process');
const assert=require('node:assert/strict');
const path=require('node:path');
const { chromium }=require(require.resolve('playwright',{paths:[path.resolve('tests')]}));
const combined=path.resolve(process.argv[2]), cache=process.env.C06_CACHE;
const day=JSON.parse(readFileSync(path.join(__dirname,'../g7/actual.json'))).results[0];
const stamp=Date.parse(day.released);
const js=async (page,file,tree)=>{
  const code=tree==='pin'?execFileSync('git',['show','6ca027b:site/'+file],{encoding:'utf8'}):
    readFileSync(path.join(combined,'site',file),'utf8');
  if(file.endsWith('.css'))await page.addStyleTag({content:code});
  else await page.addScriptTag({content:code});
};
function input(edition) {
  const files={};
  for(const file of ['drivers/drivers','drivers/laggards','trend/ta_summary','trend/labels','technicals-h4/h4']){
    const latest=path.join(cache,'audit-follow',file+'.json');
    const src=edition==='second'&&existsSync(latest)?latest:path.join(cache,file+'.json');
    files[path.basename(src)]=JSON.parse(readFileSync(src));
  }
  return files;
}
async function examine(browser,tree,edition,mode){
  const page=await browser.newPage({viewport:{width:390,height:844},isMobile:true,hasTouch:true,
    colorScheme:edition==='second'?'dark':'light'});
  const errors=[];
  page.on('pageerror',e=>errors.push(e.name));
  await page.route('**/*',r=>r.abort());
  await page.setContent('<meta name="viewport" content="width=device-width,initial-scale=1"><main id="tr"></main><main id="dv"></main>');
  for (const file of ['style.css','lag.js','trend.js','drivers.js','cftc.js']) await js(page,file,tree);
  const initial=mode==='new'?stamp:stamp-1;
  const stats=await page.evaluate(async({files,initial,mode,stamp,expected})=>{
    const timers=new Map();
    let clock=initial, id=0;
    Date.now=()=>clock;
    window.setTimeout=(fn,ms)=>{timers.set(++id,[fn,clock+ms]);return id;};
    window.clearTimeout=k=>timers.delete(k);
    window.fetch=async u=>{
      const f=files[new URL(u).pathname.split('/').pop()];
      return {ok:!!f,json:async()=>structuredClone(f)};
    };
    const esc=s=>String(s??'').replace(/[<>&"]/g,'');
    const deps={esc,active:()=>true,store:()=>'',rpc:async()=>({})};
    const frame=()=>new Promise(done=>requestAnimationFrame(()=>requestAnimationFrame(done)));
    const tr=document.querySelector('#tr'),dv=document.querySelector('#dv');
    window.MacroDeskTrend.render(tr,deps);
    window.MacroDeskDrivers.render(dv,deps);
    await frame();
    const joined=files['ta_summary.json'].rows.filter(x=>x.cftc);
    const headline=()=>dv.querySelector('.dv-tag').textContent;
    const bits=files['drivers.json'].dollar.regime.bits;
    const controls=bits.filter(x=>!x.startsWith('CFTC '));
    const chosen=bits.find(x=>x.startsWith('CFTC '));
    const open=()=>{for (const x of joined) {
      const row=tr.querySelector('[data-desk-asset="'+x.asset+'"]');
      if (!row) throw Error('missing detail '+x.asset);
      row.open=true;
      row.dispatchEvent(new Event('toggle'));
    }};
    open();
    await frame();
    const status=()=>{
      const ps=[...tr.querySelectorAll('.dr-expand p')].filter(x=>x.textContent.trim().startsWith('CFTC '));
      return {details:ps.length,delayed:ps.filter(p=>p.textContent.includes('delayed')&&p.textContent.includes(expected)).length,
        expiredBit:!!chosen&&headline().includes(chosen),otherBits:controls.every(b=>headline().includes(b)),
        flagged:[...dv.querySelectorAll('.dv-lines li')].filter(x=>x.textContent.startsWith('CFTC ')&&x.textContent.includes(expected)).length,
        width:document.documentElement.scrollWidth};
    };
    const earlier=status();
    if(mode!=='new'){
      clock=stamp;
      if(mode==='resume')document.dispatchEvent(new Event('visibilitychange'));
      else for(const [key,[fn,at]] of [...timers])if(at<=clock){
        timers.delete(key);fn();
      }
      await frame();
    }
    return {imports:joined.length,hasBit:!!chosen,earlier,current:status()};
  },{files:input(edition),initial,mode,stamp,expected:day.report});
  await page.close();
  assert.deepEqual(errors,[]);
  const {imports,hasBit,earlier,current}=stats;
  assert.ok(imports>0&&hasBit&&current.otherBits);
  assert.equal(imports,current.details);
  assert.ok(current.width<=390);
  if(mode!=='new'){
    assert.equal(earlier.delayed,0);assert.equal(earlier.flagged,0);assert.ok(earlier.expiredBit);
  }
  assert.equal(current.delayed,tree==='pin'?0:imports);
  assert.equal(current.expiredBit,tree==='pin');
  if(tree!=='pin')assert.equal(current.flagged,2);
  return {tree,edition,mode,...current};
}
(async()=>{
  const browser=await chromium.launch({headless:true});
  try{
    const results=[];
    for(const tree of ['pin','combined']) for(const edition of ['primary','second'])
      for(const mode of ['timer','resume','new'])results.push(await examine(browser,tree,edition,mode));
    console.log(JSON.stringify({release:day.released,report:day.report,results},null,2));
  } finally {await browser.close();}
})();
