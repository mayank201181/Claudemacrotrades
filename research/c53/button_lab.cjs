// Shared, offline Playwright lab. Every request terminates here, including popups and workers.
// Supply a local copy of the script from index.html + the public-branch cache from the speed audit.
const fs = require('node:fs'), path = require('node:path'), assert = require('node:assert/strict');
const {chromium} = require('playwright');
const site = path.resolve(process.env.C53_SITE || 'site');
const cache = path.resolve(process.env.C53_CACHE || 'cache');
const out = path.resolve(process.env.C53_OUT || 'button-run');
fs.mkdirSync(out,{recursive:true});
const save = (file,data) => fs.writeFileSync(path.join(out,file),JSON.stringify(data,null,2)+'\n');
const sdk = fs.readFileSync(path.join(cache,'supabase.min.js'));
assert.equal(require('node:crypto').createHash('sha256').update(sdk).digest('hex'),
  '96277ec00e19df476d7396a8a2586b41ed1033dcf680f5aa79b0c556059792b8');
const browse = () => chromium.launch({executablePath:process.env.CHROME || undefined});
const host = 'https://desk.invalid', url = 'https://example.invalid/demo';
const day = '2026-12-24', days = [day, '2026-12-23'], stamp = day+'T00:01:00Z';
const models = ['fable','opus','gemini'], source = ['antigravity_opus_writer','carbon','gemini','neon'];
const demo = 'Demo only', html = '<p>Demo only</p>';
const section = {title:demo,html,key:'radar'};
const variants=!!process.env.MORE;
function alternate(row,source){
  const sections=row.family==='deepdive'?[{title:'Call log',html},section]:
    row.family!=='takeaways'?row.sections:source==='carbon'?[{title:'Themes',html:'<h3>NEW</h3>'+
      '<p>THEME 1. Demo only</p><p>Also in Attention: Demo</p><p>Sources: Demo</p>'},section]:
    [{title:'Overview',html:'<p>THEMES OF THE DAY</p><h3>Demo only</h3>'+
      '<p><b>1. Demo only</b> Demo<br>Attention: Demo · Sources: Demo only</p>'},section];
  return {...row,source,sections};
}
const session = () => ({access_token:demo,refresh_token:demo,token_type:'bearer',user:{id:'demo',email:'mock@example.invalid'},
  expires_in:7200,expires_at:Math.floor(Date.now()/1000)+7200});
function history(id) {
  const dates = Array.from({length:40},(_,i)=>new Date(Date.parse(day)-(39-i)*86400000).toISOString().slice(0,10));
  const c = dates.map((_,i)=>i+100);
  if (id) return {id,d:dates,o:c,h:c,l:c,c,rolls:[]};
  const series=['DEMOA','DEMOB','DEMOC'].map(id=>({id,name:demo+' '+id,symbol:id,aliases:id,asset_class:'FX',unit:'price',region:demo,
    calendar:'FX',licence:demo,source:demo,source_url:url,source_note:demo,second:demo,second_source_url:url+'2',second_source_note:demo,
    first:dates[0],last:day,expected:day,rows:c.length,bytes:512,sha256:'a'.repeat(64),status:'ok',next:[],bar_type:'ohlc',stale:0}));
  let accuracy_report;
  if(process.env.HISTORY_FULL){
    const add=(id,extra={})=>series.push({...series[0],id,name:demo+' '+id,symbol:id,aliases:id,...extra});
    for(const t of [1,2,5,10,20,30])add('CRV_ZZ_GOV_'+t+'Y',{asset_class:'Rates',sub_class:'Government curve',unit:'%',bar_type:'close'});
    for(const t of [2,5,10])add('CRV_ZZ_SWAP_'+t+'Y',{asset_class:'Rates',sub_class:'Swap',unit:'%',bar_type:'close'});
    add('FWD_AAABBB_1M');
    for(let i=0;i<41;i++)add('DEMO'+i);
    const no={n:0,carry:0,median:null,p90:null,max:null,before:0,flagged:0,confirmed:0,extension:0,cause:'no_overlap'};
    accuracy_report={window:'append',counts:{},recent:{},fx:[],recent_fx:[],
      fx_review:[{pair:'AAABBB',left:'AAAUSD',right:'USDBBB',base:5,basis:'bid',open:no,close:no}]};
    series[0].accuracy={checks:{},gaps:0,scope:'full',from:dates[0],through:day,
      verdicts:{since:dates[0],groups:[{check:'secondary',verdict:'FIXED',reason:'demo',dates:[dates[2]]}]}};
  }
  return {version:1,asof:day,series,accuracy_report,run:'20261224-1',generated:stamp,stale_count:0,failed_count:0,total_bytes:1536};
}
function mock(fn,a={},ctx={}) {
  if(fn==='dash_share_all')return mock(a.p_fn,a.p_args,ctx);
  fn=fn.replace('dash_share_','dash_');
  const d=a.p_d || day, model=a.p_model || 'fable', family=a.p_family || 'takeaways';
  const sources = family==='takeaways'?source:family==='grok'?['chatgpt','grokbot','crowding']:['opus','gemini'];
  const row={d,model,family,subject:demo,sent_at:stamp,parsed_at:stamp,gmail_id:'demo',
    sections:[section,{title:'Open questions',html},{title:'Top line',html}]};
  const showed=[demo,demo,d,url],one=[demo,Array(5).fill(showed)];
  if (fn.endsWith('_access')) return a.p_name?'pending':'name';
  if (fn.endsWith('_unlock')) return 'approved';
  switch(fn) {
    case 'token': case 'signup': return session();
    case 'dash_index': return {digests:days.flatMap(d=>models.map(model=>({d,model}))),book:{}};
    case 'dash_country_visitors': return [];
    case 'dash_trade_access_list': return ['approved','revoked','pending'].map((state,i)=>({id:String(i),name:demo+' '+i,state:ctx[i]||state,requested:stamp,visits:0}));
    case 'dash_trade_access_set': ctx[a.p_id]=a.p_state; return null;
    case 'dash_digest':return {...row,themes:[{n:1,title:demo,html}],sixty:[demo],
      sections:variants?[...row.sections,{title:'Conditional setups',html:'<p>CFTC demo only</p><p>Seasonal demo only</p>'}]:row.sections};
    case 'dash_theme_pages':return days.flatMap(d=>['high','max'].map(effort=>({d,model:'opus',effort,built_at:stamp})));
    case 'dash_theme_page':return {model,d,effort:a.p_effort,built_at:stamp,title:demo,
      groups:[{id:'demo',label:demo,items:[{n:1,g:demo,b:demo,day:'New',why:demo,att:[{go:'attention',t:demo}],src:[{k:'News',u:url,who:demo,t:demo}]}]}],
      evening:{note:demo},left:[{why:demo,u:url,t:demo,who:demo}]};
    case 'dash_edition_compare':return days.map((d,i)=>({d,built_at:stamp,...(!variants?{}:i?
      {sections:[{title:demo,fold:true,items:[{title:demo}]}]}:{fable_only:[{title:demo,late:true}]})}));
    case 'dash_source_lists':return ['youtube','podcast','substack'].map(family=>({family,d,built_at:stamp}));
    case 'dash_source_list':return {groups:[{t:'Demo A',items:Array(7).fill(one)},{t:'Demo B',items:[one]}],other:[one],none:[showed]};
    case 'dash_feed_index':return days.map(d=>({d,sources}));
    case 'dash_feed':return [...sources.map(source=>variants?alternate(row,source):({...row,source})),
      ...(family==='takeaways'?[{...row,source:sources[0],sent_at:d+'T00:00:00Z',gmail_id:'earlier'}]:[])];
    case 'dash_grok_live':return a.p_before?[]:Array.from({length:25},(_,i)=>({...row,family:i?'groklive':'grok',source:i?'finds':'grokbot',gmail_id:'demo'+i}));
    case 'dash_research':return {generated_utc:stamp,runs:[],studies:['codex','codex','gemini','opus'].map((by,i)=>({by,d,id:'demo'+i,title:demo,tag:'Demo '+i,
      more:[demo],take:demo,links:[{u:url,t:'Demo link'}],pr:[1180]}))};
    case 'dash_debates':return {d,themes:[{name:demo,k:'demo',q:demo,sides:['a','b'].map(t=>({t,why:[[t,demo]]})),
      voices:Array.from({length:8},(_,i)=>({d,n:'Demo '+i,t:demo,u:url,s:'a',r:['a'],since:'2026-09-01'}))}]};
    case 'dash_questions':return {questions:models.map(model=>({model,status:'open',question:demo,qid:'demo',resolves:d,
      days:variants?[{d,evidence:[{text:demo,links:[url]}]}]:[]}))};
    case 'dash_voices':return {scope:a.p_scope,leaders:[{name:demo,voice:'demo',clusters10:10,n10:10,hit10:5,calls:10}]};
    case 'dash_voice':return [];
    case 'dash_review':return {rules:[{status:'in_force',title:demo}]};
    case 'dash_trades':return {book:{updated:day,ingested_at:stamp},trades:['open','closed','pending'].map((status,i)=>({
      id:'DEMO'+i,tid:'DEMO'+i,title:demo+' '+i,status,asset_class:'demo',proxy:'DEMO',d,opened:d,carded:d,model})),tested:[{d,idea:demo,verdict:'demo'}]};
    case 'dash_positioning':return {asof:variants?new Date().toISOString():stamp,
      rows:[{id:'demo',market:demo,label:demo,asset:demo,grp:'FX',d,kind:'demo',ext:variants?1:0}]};
    case 'dash_positioning_series':return [];
    case 'dash_trend':return {run:{run_date:d,run_utc:stamp,status:'ok',data_path:demo},states:[],barriers:[],events:[]};
    default:return null;
  }
}
const files = new Map();
const getFile = file => {
  if(!files.has(file)&&fs.existsSync(file)&&fs.statSync(file).isFile())files.set(file,fs.readFileSync(file));
  return files.get(file);
};
const renderers=new Map(),reset=host+'/__reset';
let bundled;
async function renderer(browser,width,clock,reuse){
  const key=width+'-'+clock;
  if(reuse&&renderers.has(key))return renderers.get(key);
  const ctx=await browser.newContext({viewport:{width,height:width===390?844:900},timezoneId:'Asia/Singapore',serviceWorkers:'block'});
  const p=await ctx.newPage(),slot={ctx,p};
  p.setDefaultTimeout(60000);
  if(clock)await p.clock.install();
  await p.addInitScript(()=>{if(location.pathname==='/')sessionStorage.c53Visits=String(1+Number(sessionStorage.c53Visits||0))});
  await ctx.route('**/*',r=>r.request().url()===reset?r.fulfill({contentType:'text/html',body:'<!doctype html><title>Empty lab</title>'})
    :slot.respond?slot.respond(r):r.abort());
  if(reuse)renderers.set(key,slot);
  return slot;
}
async function open(browser,width,{signed=true,searchTab=false,view='',start='',clock=false,bundle=false,fault=()=>'',annotate=(n,b)=>b,init,expired=false}={}) {
  const reuse=!!process.env.REUSE&&bundle&&!init;
  const slot=await renderer(browser,width,clock,reuse);
  const {p,ctx}=slot,calls=[],errors=[],miss=[],state={},held=[],ctxState={};
  const seed=({signed,start,searchTab,expired,s})=>{
    if(searchTab)localStorage.setItem("searchIn","tab");
    if(signed && !sessionStorage['started']){
      if(expired)s.expires_at=1;
      localStorage.setItem('sb-desk-auth-token',JSON.stringify(s));sessionStorage['started']=1;
    }
    if(start)localStorage.setItem('tab',start);
  };
  const seeded={signed,start,searchTab,expired,s:session()};
  if(reuse){
    // A real navigation disposes the previous page, its listeners, timers and module caches.
    // Routing disables the browser HTTP cache. The lab never loads an external page.
    await p.goto(reset);
    await ctx.clearCookies();
    await p.evaluate(async()=>{
      window.name='';localStorage.clear();sessionStorage.clear();
      if((await caches.keys()).length)throw Error('Unexpected persistent cache');
      if((await indexedDB.databases()).length)throw Error('Unexpected persistent database');
    });
    if(clock)await p.clock.setSystemTime(Date.now());
    await p.evaluate(seed,seeded);
  }else await p.addInitScript(seed,seeded);
  if(init)await p.addInitScript(init);
  const pageError=e=>errors.push(e.message.slice(0,100));
  p.on('pageerror',pageError);
  // The gate-only sweep inlines each unchanged classic script, in order, to cut network interceptions.
  // Browser walks use the stock index and individual script requests.
  const inline = (file,body) => file!=='index.html'||!bundle ? body : bundled??=body.toString().replace(
    /<script src="([^"]+)"><\/script>/g, (_,src)=>{
      if(src.startsWith('https://'))return _;
      const code=src==='config.js'?'window.DASH_CONFIG={supabaseUrl:location.origin,supabaseKey:"demo"};':
        getFile(path.join(site,src));
      assert(!code.includes('</script>'));
      return '<script>'+code+'\n</script>';
    });
  const js='text/javascript',json='application/json',cors={'access-control-allow-origin':'*'};
  let pending=0,changed=0;
  async function respond(r) {
    const q=r.request(),u=new URL(q.url()),file=u.pathname.slice(1)||'index.html';
    if(u.hostname==='cdn.jsdelivr.net'&&file.endsWith('/supabase.min.js'))return r.fulfill({body:sdk,contentType:js});
    const pub=u.hostname==='raw.githubusercontent.com'&&file.startsWith('mayank201181/Claudemacrotrades/');
    if(!pub&&u.origin!==host)return r.abort();
    if(!pub&&!/^(auth|rest|api)\//.test(file)){
      if(file==='config.js')return r.fulfill({body:'window.DASH_CONFIG={supabaseUrl:location.origin,supabaseKey:"demo"};',contentType:js});
      const body=!file.includes('..')&&getFile(path.join(site,file));
      if(!body)return r.fulfill({status:404});
      return r.fulfill({body:annotate(file,inline(file,body)),contentType:file.endsWith('.html')?'text/html':file.endsWith('.css')?'text/css':file.endsWith('.svg')?'image/svg+xml':js});
    }
    const fn=pub?decodeURIComponent(file.split('/').slice(2).join('/')):file.startsWith('api/')?file:file.split('/').at(-1);
    const args=file.startsWith('rest/')?q.postDataJSON()||{}:{};
    const effect=fault(fn,args,calls,state)||'ok';
    calls.push({fn,effect});
    if(effect==='hold'){held.push(r);return}
    if(effect==='offline')return r.abort('internetdisconnected');
    if(effect==='timeout')return r.abort('timedout');
    const send=(body,status=200)=>r.fulfill({body,status,contentType:json,headers:cors});
    if(effect==='empty')return send('');
    if(effect==='bad')return send('{');
    if(effect==='wrong')return send(JSON.stringify({error_description:'Invalid login credentials',error:'invalid_grant'}),400);
    if(effect==='denied')return send(JSON.stringify({message:'not authorised'}),400);
    if(effect==='expired')return send(JSON.stringify({message:'JWT expired',code:'PGRST301'}),401);
    if(+effect>=400)return send(JSON.stringify({message:'Request refused '+effect}),+effect);
    if(effect!=='ok')return send(JSON.stringify(effect));
    if(pub){
      const bytes=!fn.includes('..')&&getFile(path.join(cache,'data',fn));
      if(!bytes){miss.push(fn);return send('{}',404)}
      return send(bytes);
    }
    return send(JSON.stringify(fn==='api/history/read'?history(u.searchParams.get('id')):mock(fn,args,ctxState)));
  }
  slot.respond=async r=>{pending++;changed++;
    try{await respond(r)}catch(e){if(!p.isClosed())errors.push('route '+e.message.slice(0,100))}
    finally{pending--;changed++}
  };
  const settle=async(ms=45)=>{
    for(let i=0;i<30;i++){const n=changed;await p.waitForTimeout(ms);if(!pending&&changed===n)break}
  };
  const capture=async name=>p.screenshot({path:path.join(out,name+'.png'),animations:'disabled'});
  await p.goto(host+'/'+view,{waitUntil:'domcontentloaded',timeout:60000});
  await settle();
  return {p,ctx,calls,errors,state,held,miss,capture,settle,close:async()=>{
    if(!reuse)return ctx.close();
    p.off('pageerror',pageError);slot.respond=undefined;
    await p.goto(reset);
  }};
}
const failures=['offline','timeout','401','403','503','empty','bad','hold'];
module.exports={out,cache,site,open,browse,save,failures};
