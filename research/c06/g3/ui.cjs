// Replay the public edition in a local phone viewport. All requests map to local files or abort.
const {chromium}=require('playwright');
const fs=require('node:fs');
const path=require('node:path');
const assert=require('node:assert/strict');
const base=path.resolve(process.env.C06_CACHE||path.join(__dirname,'../../../../data'),'analogs');
const cache={};
const load=name=>cache[name]||=JSON.parse(fs.readFileSync(path.join(base,name+'.json'),'utf8'));
const fresh=JSON.parse(fs.readFileSync(path.join(__dirname,'fresh.json'),'utf8'));
const now=Date.parse(fresh.checked_utc);
const day=x=>new Intl.DateTimeFormat('en-GB',{timeZone:'UTC',day:'numeric',month:'short',year:'numeric'}).format(new Date(x+'T00:00:00Z'));
const out={checked_utc:fresh.checked_utc,width:Number(process.env.TEST_WIDTH||390),body_overflow:0,legend_overflow:0,legends:0,wrong_spans:0,wrong_tails:0};
const prefix='/mayank201181/Claudemacrotrades/analogs-data/';
async function check(){
 const browser=await chromium.launch(process.env.CHROMIUM?{executablePath:process.env.CHROMIUM}:{});
 try{
 const p=await browser.newPage({viewport:{width:out.width,height:844},hasTouch:true,isMobile:true});
 p.setDefaultTimeout(12000);
 const errors=[];
 p.on('pageerror',err=>errors.push(err.name));
 await p.route('**/*',r=>{
   const {hostname,pathname}=new URL(r.request().url());
   if(hostname==='desk.test'){
     if(pathname==='/')return r.fulfill({contentType:'text/html',body:'<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><link rel="stylesheet" href="style.css"><link rel="stylesheet" href="analogs.css"><main></main><script src="analogs-portfolio.js"></script><script src="analogs-multi.js"></script><script src="analogs.js"></script>'});
     if(/^\/[\w.-]+\.(css|js)$/.test(pathname))return r.fulfill({path:path.resolve('site',pathname.slice(1))});
   }
   if(hostname==='raw.githubusercontent.com' && pathname.startsWith(prefix))return r.fulfill({path:path.join(base,pathname.slice(prefix.length)),headers:{'Access-Control-Allow-Origin':'*'}});
   return r.abort();
 });
 await p.goto('https://desk.test/?view=analogs');
 await p.evaluate(clock=>{
   Date.now=()=>clock;
   window.MacroDeskAnalogs.render(document.querySelector('main'),{esc:s=>String(s??'').replace(/[<>&"]/g,''),store:()=>'',active:()=>true});
 },now);
 const shown=async()=>p.locator('.ag-entry').first().waitFor();
 async function measure(){
   await shown();
   const m=await p.evaluate(()=>({
     page:Math.max(0,document.body.scrollWidth-innerWidth),
     legend:Math.max(0,...[...document.querySelectorAll('.ag-entry')].map(el=>el.scrollWidth-el.clientWidth)),
   }));
   out.body_overflow=Math.max(out.body_overflow,m.page);
   out.legend_overflow=Math.max(out.legend_overflow,m.legend);
 }
 async function select(key,value){
   await p.selectOption('[data-input="'+key+'"]',value);
   await measure();
 }
 async function choose(k,v){
   await p.click('[data-set="'+k+'"][data-value="'+v+'"]');
   await measure();
 }
 const q=s=>p.locator(s);
 const visibleAges=()=>q('.ag-local [data-age]:not([hidden])').count();
 await measure();
 out.daily_age=await visibleAges();
 await choose('view','basket');
 await choose('method','shape');
 out.mean_shape_label=(await q('.ag-legend').innerText()).includes('mean ρ');
 await choose('view','macro');
 const chartSets=['macro','capex','cases'];
 const pages=new Map(chartSets.flatMap(k=>load(k).data.map(p=>[p.id,p])));
 const seen=new Set();
 const checkLegend=async id=>{
   if(seen.has(id))return;
   seen.add(id);
   const lines=pages.get(id).lines;
   const legends=await q('.ag-entry').allTextContents();
   assert.equal(lines.length,legends.length);
   for(let i=0;i<lines.length;i++){
     const l=lines[i];out.legends++;
     out.wrong_spans+=Number(!legends[i].includes(day(l.start)+' – '+day(l.end)));
     out.wrong_tails+=Number(i>0&&!legends[i].includes(day(l.through)));
   }
 };
 out.macro_inputs=[];
 for(const [name,m] of Object.entries(fresh.macro_daily_inputs)){
   const id='macro-broad-input-'+name;
   await select('macro',id);
   await checkLegend(id);
   const text=await q('.ag-local').innerText();
   out.macro_inputs.push({name,displays_observation:text.includes(day(m.latest_published_input)),stale:!!await visibleAges()});
 }
 await select('macro','macro-broad-JP10Y');
 const stale=await q('.ag-explore').innerText();
 out.unqualified_stale_counts=(stale.match(/stale by \d+ days?\b(?! at build)/gi)||[]).length;
 await select('macro','macro-broad-CAPE');
 out.reference_month_difference_explained=/month before|month behind|prior month|earlier than the state/i.test(await q('.ag-explore').innerText());
 for(const panel of ['broad','percentiles','long']){
   if(panel!=='broad')await choose('panel',panel);
   for(const page of load('macro').data.filter(z=>z.id.startsWith('macro-'+panel+'-'))){
     await select('macro',page.id);
     await checkLegend(page.id);
   }
 }
 await choose('view','capex');
 out.accounts=[];
 for(const pg of load('capex').data){
   await select('capex',pg.id);
   await checkLegend(pg.id);
   if(pg.clock!=='Months from period end')continue;
   const headers=await q('.ag-joint thead th').allTextContents();
   const cells=await q('.ag-joint tbody td').count();
   out.accounts.push({id:pg.id,duplicate_headers:headers.length-new Set(headers.map(s=>s.trim())).size,
     names_in_header:pg.lines.slice(1).every(l=>headers.some(t=>t.includes(l.label))),cells,
     numeric_cells:await q('.ag-joint tbody td').evaluateAll(els=>els.filter(el=>el.textContent!=='—').length),
     contextual_cells:await q('.ag-joint tbody td small').count()});
 }
 for(const edition of ['weekly','archive']){
   if(edition==='archive')await choose('edition','archive');
   await p.click('.ag-case0');
   await measure();
   for(const page of load('cases').data.filter(z=>z.id.startsWith(edition==='archive'?'archive-':'case-'))){
     await select('caseId',page.id);
     await checkLegend(page.id);
   }
 }
 assert.equal(seen.size,pages.size);
 await choose('view','multi');
 out.inverse_vol_name=!(await q('.ag-presets').innerText()).includes('Risk-parity');
 await p.click('[data-ma=book]');
 await p.click('[data-ma=scale][data-v=rescaled]');
 await measure();
 out.calls_reference_today=/today/i.test(await q('.ag-plot-head').innerText());
 out.scale_control_overflow=await q('[data-ma=scale]').evaluateAll(els=>Math.max(0,...els.map(e=>e.scrollWidth-e.clientWidth)));
 out.visible_common_age=await visibleAges();
 await p.click('[data-ma=preset][data-v="5"]');
 await q('.ag-empty[role=alert]').waitFor();
 out.korea_blocked=/USDKRW/.test(await q('.ag-stage').innerText()) && !(await q('.ag-entry').count());
 out.page_errors=errors;
 console.log(JSON.stringify(out,null,2));
 }finally{await browser.close();}
}
check().catch(err=>{console.error(err);process.exitCode=1;});
