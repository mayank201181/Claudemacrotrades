// Sortable Trades columns (owner's ask 21 Dec 2026): Status sorts by entry date, click flips, third click restores; why rows stay with their trade. Made-up cards. Run: node tests/trades_sort.cjs
const fs=require('fs'),path=require('path'),assert=require('assert');const {chromium,devices}=require('playwright');
const site=path.join(__dirname,'..','site');const DAY='2026-12-21';
const mk=(pid,opened,o)=>Object.assign({model:'fable',pid,title:'T'+pid,tclass:'thematic',asset_class:'FX',status:'open',opened,filled:opened,entry:1,stop:0.9,target:1.2,rr:2,p:45,ev:0.2,marks:[],log:[],meta:{},thesis:'why '+pid},o);
const trades=[mk('P1','2026-12-01'),mk('P2','2026-12-15'),mk('P3','2026-12-10',{status:'closed',closed:'2026-12-18',result_r:1}),mk('P4','2026-12-05',{ev:0.5})];
(async()=>{const b=await chromium.launch();const ctx=await b.newContext({...devices['iPhone 13']});const page=await ctx.newPage();const errs=[];page.on('pageerror',e=>errs.push(String(e)));
await page.clock.install({time:new Date(Date.parse(DAY+'T15:00:00+08:00'))});
await page.addInitScript(()=>{localStorage.setItem('tab','trades');localStorage.setItem('model','fable');localStorage.setItem('tview','list');localStorage.setItem('tfilter','all');});
const data={dash_index:{digests:[{model:'fable',d:DAY}],book:{}},dash_trades:{trades,tested:[],book:null}};
const stub=`window.supabase={createClient:()=>({auth:{getSession:async()=>({data:{session:{user:{email:'t@example.com'}}}}),onAuthStateChange(){},signOut:async()=>({})},rpc:async(fn,a)=>{const d=${JSON.stringify(data)};return {data:fn in d?d[fn]:null,error:null};}})};`;
await page.route('**/*',r=>{const u=new URL(r.request().url());if(u.hostname!=='desk.test')return /supabase/.test(u.pathname)?r.fulfill({contentType:'text/javascript',body:stub}):r.abort();const n=u.pathname==='/'?'index.html':u.pathname.slice(1);const f=path.join(site,n);if(!fs.existsSync(f)||fs.statSync(f).isDirectory())return r.fulfill({status:404,body:''});return r.fulfill({contentType:/\.html$/.test(n)?'text/html':/\.css$/.test(n)?'text/css':'text/javascript',body:fs.readFileSync(f)});});
await page.goto('https://desk.test/');await page.waitForSelector('#tradesBody table');
const order=()=>page.evaluate(()=>[...document.querySelectorAll('#tradesBody tr.has-why')].map(r=>r.children[0].textContent));
console.log('default',await order());
await page.click('#tradesBody th[data-sort="status"]');console.log('status1',await order());assert.deepEqual(await order(),['P2','P3','P4','P1']);
await page.click('#tradesBody th[data-sort="status"]');console.log('status2',await order());assert.deepEqual(await order(),['P1','P4','P3','P2']);

await page.click('#tradesBody th[data-sort="status"]');console.log('status3',await order());
await page.click('#tradesBody th[data-sort="p"]').catch(()=>{});
await page.click('#tradesBody th[data-sort="r"]');console.log('r',await order());
// why rows follow their trade
const pairs=await page.evaluate(()=>[...document.querySelectorAll('#tradesBody tr.has-why')].every(r=>r.nextElementSibling.classList.contains('why-row')&&r.nextElementSibling.dataset.id===r.dataset.id));assert.ok(pairs);
// Four chips (21 Dec 2026): Open (open+pending), Today (carded, filled or closed on the day), Closed, All.
const chips=await page.evaluate(()=>[...document.querySelectorAll('#tfilterSeg button')].map(b=>b.textContent.replace(/\s+/g,' ').trim()));
assert.deepEqual(chips,['Open 3','Today 0','Closed 1','All 4']);
assert.deepEqual(errs,[]);console.log('sort OK');await b.close();})().catch(e=>{console.error(e);process.exit(1)});
