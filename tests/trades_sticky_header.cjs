// Trades tab frozen header (21 Dec 2026): with a long book, scroll the page to the table and then inside it, on a phone
// and a desktop viewport; the header cell must stay just below the sticky top bar. Run: node tests/trades_sticky_header.cjs
// (preinstalled playwright; every trade is made up).
const fs=require('fs'),path=require('path'),{chromium,devices}=require('playwright');
const site=path.join(__dirname,'..','site');
const now=Date.parse('2026-12-09T10:00:00+08:00');
const t=(i)=>({model:'fable',pid:'P'+(10+i),title:'short 10y Treasury note future (stocks and yields up into year-end) via ZNH27 sample '+i,asset_class:'FX',tclass:'tactical',status:'open',opened:'2026-12-01',filled:'2026-12-02',entry:106.2,stop:107,target:105,rr:2,p:55,ev:0.3,thesis:'long made-up reason '.repeat(30),direction:-1,marks:[],log:[],meta:{},live:{price:106.1,r:0.1,as_of:new Date(now-1800e3).toISOString(),daily_close:106,daily_close_d:'2026-12-08',daily_r:0.1}});
const fixture={trades:Array.from({length:25},(_,i)=>t(i)),tested:[],book:null};
(async()=>{const b=await chromium.launch();
for(const [name,opt] of [['phone',devices['iPhone 13']],['desktop',{viewport:{width:1400,height:900}}]]){
const ctx=await b.newContext(opt);const page=await ctx.newPage();const errs=[];page.on('pageerror',e=>errs.push(String(e)));
await page.clock.install({time:new Date(now)});
await page.addInitScript(()=>{localStorage.setItem('tab','trades');localStorage.setItem('model','fable');localStorage.setItem('sub','entered');localStorage.setItem('tview','list');});
const stub=`window.supabase={createClient:()=>({auth:{getSession:async()=>({data:{session:{user:{email:'t@example.com'}}}}),onAuthStateChange(){},signOut:async()=>({})},rpc:async(fn)=>{const d=${JSON.stringify({dash_index:{digests:[],book:{}},dash_trades:fixture})};return {data:fn in d?d[fn]:null,error:null};}})};`;
await page.route('**/*',r=>{const u=new URL(r.request().url());if(u.hostname!=='desk.test')return /supabase/.test(u.pathname)?r.fulfill({contentType:'text/javascript',body:stub}):r.abort();const n=u.pathname==='/'?'index.html':u.pathname.slice(1);const f=path.join(site,n);if(!fs.existsSync(f)||fs.statSync(f).isDirectory())return r.fulfill({status:404,body:''});return r.fulfill({contentType:/\.html$/.test(n)?'text/html':/\.css$/.test(n)?'text/css':'text/javascript',body:fs.readFileSync(f)});});
await page.goto('https://desk.test/');await page.waitForSelector('#tradesBody table');
// scroll the page until the table reaches the top bar, then scroll inside the table, like a finger would
await page.evaluate(()=>{const w=document.querySelector('#tradesBody .tablewrap');window.scrollBy(0,w.getBoundingClientRect().top-parseFloat(getComputedStyle(document.documentElement).getPropertyValue('--topbar-h'))-4);w.scrollTop=1500;});
await page.waitForTimeout(200);
const r=await page.evaluate(()=>{const th=document.querySelector('#tradesBody thead th').getBoundingClientRect();const bar=document.querySelector('.topbar').getBoundingClientRect();const w=document.querySelector('#tradesBody .tablewrap');const el=document.elementFromPoint(th.left+5,th.top+th.height/2);return {thTop:th.top,barBottom:bar.bottom,topVar:getComputedStyle(document.documentElement).getPropertyValue('--topbar-h'),wrapScroll:w.scrollTop,wrapH:w.clientHeight,vh:innerHeight,hit:el&&el.tagName+':'+el.textContent.slice(0,10)};});
if(errs.length||r.hit!=='TH:P'||r.thTop<r.barBottom-1||r.thTop>r.barBottom+30||r.wrapScroll<500){console.error('FAIL',name,JSON.stringify(r),errs);process.exit(1);}console.log('ok',name,'header stays below the top bar while rows scroll');
await ctx.close();}
await b.close();})();
