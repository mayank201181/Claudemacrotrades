// Sortable Trades columns (owner's ask 21 Dec 2026): Status sorts by entry date, click flips, third click restores; why rows stay with their trade. Made-up cards. Run: node tests/trades_sort.cjs
const fs=require('fs'),path=require('path'),assert=require('assert');const {chromium,devices}=require('playwright');
const site=path.join(__dirname,'..','site');const DAY='2026-12-21';
const mk=(pid,opened,o)=>Object.assign({model:'fable',pid,title:'T'+pid,tclass:'thematic',asset_class:'FX',status:'open',opened,filled:opened,entry:1,stop:0.9,target:1.2,rr:2,p:45,ev:0.2,marks:[],log:[],meta:{},thesis:'why '+pid},o);
const trades=[mk('P1','2026-12-01'),mk('P2','2026-12-15'),mk('P3','2026-12-10',{status:'closed',closed:'2026-12-18',result_r:1}),mk('P4','2026-12-05',{ev:0.5}),
  mk('P5','2026-11-20',{status:'pending',filled:null,proxy:'CHF=X',entry:'0.87385',stop:'0.885',target:'0.85',prev_close:{c:0.8692799806594849,d:'2026-12-18'}}),
  mk('P7','2026-11-15',{status:'pending',filled:null,proxy:'EURGBP=X',entry:'0.838',prev_close:{c:0.83,d:'2026-11-30'}}),
  mk('P6','2026-11-25',{proxy:'^HSCE',asset_class:'equities',entry:'7583.97998',stop:'7698.7',target:'7300'})];
(async()=>{const b=await chromium.launch();const ctx=await b.newContext({...devices['iPhone 13']});const page=await ctx.newPage();const errs=[];page.on('pageerror',e=>errs.push(String(e)));
await page.clock.install({time:new Date(Date.parse(DAY+'T15:00:00+08:00'))});
await page.addInitScript(()=>{localStorage.setItem('tab','trades');localStorage.setItem('model','fable');localStorage.setItem('tview','list');localStorage.setItem('tfilter','all');});
const data={dash_index:{digests:[{model:'fable',d:DAY}],book:{}},dash_trades:{trades,tested:[],book:null}};
const stub=`window.supabase={createClient:()=>({auth:{getSession:async()=>({data:{session:{user:{email:'t@example.com'}}}}),onAuthStateChange(){},signOut:async()=>({})},rpc:async(fn,a)=>{const d=${JSON.stringify(data)};return {data:fn in d?d[fn]:null,error:null};}})};`;
await page.route('**/*',r=>{const u=new URL(r.request().url());if(u.hostname!=='desk.test')return /supabase/.test(u.pathname)?r.fulfill({contentType:'text/javascript',body:stub}):r.abort();const n=u.pathname==='/'?'index.html':u.pathname.slice(1);const f=path.join(site,n);if(!fs.existsSync(f)||fs.statSync(f).isDirectory())return r.fulfill({status:404,body:''});return r.fulfill({contentType:/\.html$/.test(n)?'text/html':/\.css$/.test(n)?'text/css':'text/javascript',body:fs.readFileSync(f)});});
await page.goto('https://desk.test/');await page.waitForSelector('#tradesBody table');
const order=()=>page.evaluate(()=>[...document.querySelectorAll('#tradesBody tr.has-why')].map(r=>r.children[0].textContent));
console.log('default',await order());
await page.click('#tradesBody th[data-sort="status"]');console.log('status1',await order());assert.deepEqual(await order(),['P2','P3','P4','P1','P6','P5','P7']);
await page.click('#tradesBody th[data-sort="status"]');console.log('status2',await order());assert.deepEqual(await order(),['P7','P5','P6','P1','P4','P3','P2']);

await page.click('#tradesBody th[data-sort="status"]');console.log('status3',await order());
await page.click('#tradesBody th[data-sort="p"]').catch(()=>{});
await page.click('#tradesBody th[data-sort="r"]');console.log('r',await order());
// why rows follow their trade
const pairs=await page.evaluate(()=>[...document.querySelectorAll('#tradesBody tr.has-why')].every(r=>r.nextElementSibling.classList.contains('why-row')&&r.nextElementSibling.dataset.id===r.dataset.id));assert.ok(pairs);
// Four chips (21 Dec 2026): Open (filled only), Today (pending, and carded, filled or closed on the day), Closed, All.
const chips=await page.evaluate(()=>[...document.querySelectorAll('#tfilterSeg button')].map(b=>b.textContent.replace(/\s+/g,' ').trim()));
assert.deepEqual(chips,['Open 4','Today 2','Closed 1','All 7']);
// Instrument precision and the pending order's previous close (21 Dec 2026).
const cell=(pid,i)=>page.evaluate(([pid,i])=>[...document.querySelectorAll('#tradesBody tr.has-why')].find(r=>r.children[0].textContent===pid).children[i].textContent.replace(/\s+/g,' ').trim(),[pid,i]);
assert.equal(await cell('P6',5),'7583.98');assert.equal(await cell('P6',6),'7698.70');
// Separate In and Out columns, each sortable (22 Dec 2026).
assert.equal(await cell('P3',3),'10 Dec');assert.equal(await cell('P3',4),'18 Dec');assert.equal(await cell('P1',4),'—');
await page.click('#tradesBody th[data-sort="closed"]');assert.equal((await order())[0],'P3');
await page.click('#tradesBody th[data-sort="closed"]');await page.click('#tradesBody th[data-sort="closed"]');
// Market filter on the Trade header: equities shows only P6.
await page.click('#tradesBody th[data-sort="title"] .thf');await page.click('#thMenu button[data-v="equity"]');
assert.deepEqual(await order(),['P6']);
assert.ok((await page.textContent('.colfilters')).includes('Market: Equities'));
const fchips=await page.evaluate(()=>[...document.querySelectorAll('#tfilterSeg button')].map(b=>b.textContent.replace(/\s+/g,' ').trim()));
assert.deepEqual(fchips,['Open 1','Today 0','Closed 0','All 1']);
await page.click('#colClear');assert.equal((await order()).length,7);
// Out date range: last 5 business days from Mon 21 Dec keeps the 18 Dec close only; a custom range too.
await page.click('#tradesBody th[data-sort="closed"] .thf');await page.click('#thMenu button[data-v="b5"]');
assert.deepEqual(await order(),['P3']);
await page.click('#tradesBody th[data-sort="closed"] .thf');await page.click('#thMenu button[data-v="today"]');
assert.deepEqual(await order(),[]);
await page.click('#colClear');
await page.click('#tradesBody th[data-sort="opened"] .thf');await page.fill('#thMenu [data-r="from"]','2026-12-05');await page.fill('#thMenu [data-r="to"]','2026-12-15');await page.click('#thMenu button[data-v="custom"]');
assert.deepEqual((await order()).sort(),['P2','P3','P4']);
await page.click('#colClear');
await page.click('#tfilterSeg button[data-f="today"]');
assert.deepEqual((await order()).sort(),['P5','P7']);assert.equal(await cell('P5',5),'0.87385(prev 0.86928)18 Dec · entry +0.53%');
// A close the feed stopped refreshing is flagged stale, with its date and no distance (Codex P1 on #835).
assert.equal(await cell('P7',5),'0.83800(close 0.83000 is stale: 30 Nov)');
assert.deepEqual(errs,[]);console.log('sort OK');await b.close();})().catch(e=>{console.error(e);process.exit(1)});
