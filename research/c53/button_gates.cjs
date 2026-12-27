// Error injections apply at the network boundary, after the pinned SDK has made its request.
const {open,browse,save,failures}=require('./button_lab.cjs');
const views=['trades','all','scan','th','analogs'];
const modes=['ok',...failures];
const routes=['countries','hybrid','vol','technicals','cftc','themes','grok',...views];
const gates={login:'token',create:'signup',index:'dash_index',session:'token',logout:'logout',access:'dash_trades_access',
  name:'dash_trades_access',code:'dash_trades_unlock',allow:'dash_trade_access_set',revoke:'dash_trade_access_set'};
const cases=['code','access','login','index','name','create','session','allow','revoke','logout'];
const contents=[...routes,'history-bare','analogs-bare'].map(s=>'content-'+s);
const reselect=what=>process.env.CONTENT==='reselect'&&what.startsWith('content-')&&
  !['content-th','content-themes','content-all','content-analogs'].includes(what);
async function probe(browser,width,what,mode) {
  const content=what.startsWith('content-'),bare=what.endsWith('-bare');
  const fn=gates[what],share=['access','name','code'].includes(what),specific=what==='share'||content&&!bare;
  const view=content?what.split('-')[1]:specific||what==='missing'?mode:share?'trades':'';
  const signed=bare||!view&&!['login','create'].includes(what);
  const suffix=view?'?view='+view+(bare||['countries','hybrid','vol','technicals','cftc'].includes(view)||what==='missing'?'':'&k=demo'):'';
  let target=0,current=mode;
  const fault=(f,a)=>{
    if(content){
      // Separately test the first page of data after valid name / code / signed-in gates.
      if(f==='dash_country_visit'||/_(access|unlock)$/.test(f))return;
      if(bare&&['dash_index','dash_theme_pages','dash_edition_compare','dash_source_lists'].includes(f))return;
      target++;
      return current;
    }
    if(['allow','revoke'].includes(what)&&f==='countries-data/countries.json')
      return {as_of:'2026-12-24',fetch_utc:'2026-12-24T00:01:00Z',rows:[],cal:[],ok:0,total:0};
    if(f!==fn||what==='name'&&!a.p_name)return;
    target++;
    return mode==='double'?'hold':what==='session'&&mode==='expired'?'wrong':mode;
  };
  const start=['allow','revoke'].includes(what)?'countries':'';
  const app=await open(browser,width,{signed,start,bundle:!process.env.C53_STOCK,view:suffix,fault,expired:what==='session',clock:mode==='hold'||reselect(what)});
  const {p,calls,capture,errors}=app;
  const see=async sel=>p.locator(sel).first().waitFor({state:'visible',timeout:60000});
  const press=async sel=>{
    await see(sel);
    if(mode==='double')await p.evaluate(s=>{const el=document.querySelector(s);el.click();el.click()},sel);
    else await p.locator(sel).first().press('Enter');
  };
  const fill=async(sel,v)=>{await see(sel);await p.fill(sel,v)};
  try{
    if(what==='login'||what==='create'){
      await fill('#email','mock@example.invalid');await fill('#password','demo-only');
      await press(what==='login'?'#loginForm button[type=submit]':'#signupBtn');
    }
    if(['name','code'].includes(what)||specific){
      await fill('#visitorName','Demo Only');await press('#nameForm button');
      if(what==='code'||specific&&views.includes(view)){
        await fill('#visitorCode',mode==='short'?'BB':'ABCDEFGH');await press('#codeForm button');
      }
    }
    if(start)await press('[data-to="'+(what==='allow'?'approved':'revoked')+'"]');
    if(what==='logout'){await see('#feedBody .card');await press('#signout')}
    if(mode!=='short'&&(fn||content)){
      for(let i=0;i<100&&target===0;i++)await p.waitForTimeout(75);
      if(!target)throw Error('scenario made no request');
    }
    if(mode==='hold'){await p.waitForTimeout(150);await p.clock.fastForward(31000)}
    await p.waitForTimeout(400);
    if(what==='share'||what==='login'&&mode==='ok'||what==='code'&&mode==='ok'){
      await p.waitForFunction(()=>!document.querySelector('#app').hidden&&
        (document.body.classList.contains('share')||document.querySelector('#feedBody .card')));
    }
    await app.settle(140);
    if(what==='share')await p.waitForFunction(()=>document.querySelector('[data-tab=debates]').hidden);
    if(what==='session'&&['expired','401','403'].includes(mode))await see('#login');
    if(what==='logout'&&!['hold','double'].includes(mode))await p.waitForFunction(()=>
      document.querySelector('#loginMsg button')||Number(sessionStorage.c53Visits)>1&&
      (document.querySelector('#login')?.offsetHeight||document.querySelector('#feedBody .card')?.offsetHeight),null,{timeout:45000});
    let pendingRestore=false;
    if(what==='session'&&mode!=='hold')await p.waitForFunction(()=>
      document.querySelector('#login')?.offsetHeight||document.querySelector('#feedBody .card')?.offsetHeight,null,{timeout:45000})
      .catch(e=>{if(e.name!=='TimeoutError')throw e;pendingRestore=true});
    const panel=()=>p.evaluate(()=>{
      const on=s=>!!document.querySelector(s)?.getClientRects().length;
      const get=s=>on(s)?document.querySelector(s)?.innerText.trim().replace(/\s+/g,' ').slice(0,230):'';
      const main=get('main');
      return {screen:['#app','#login','#nameGate','#codeGate','#shareStatus','#sessionStatus'].filter(on).join(' '),text:get('#loginMsg')||get('#codeMsg')||get('#codeGate p:last-child')||
        get('#shareStatus')||get('#sessionStatus')||get('#nameMsg')||get('#visitorsBox [role=alert]')||get('#tradeAccessBox [role=status]')||get('#app [role=alert]')||main||
        get('#codeForm'),target:document.querySelector('[data-tab].active')?.dataset.tab,
        busy:[...document.querySelectorAll('button:disabled')].filter(x=>on('#'+x.closest('form, #tradeAccessBox')?.id)).length,
        ownerAction:document.querySelector('[data-acc="0"]')?.innerText,otherAction:document.querySelector('[data-acc="1"]')?.innerText, loading:/Loading|Signing in|Checking/.test(document.body.innerText),
        focus:document.activeElement.id,buttons:[...document.querySelectorAll('button:enabled')].filter(x=>x.getClientRects().length).length,
        visibleTabs:[...document.querySelectorAll('[data-tab]')].filter(x=>x.getClientRects().length).map(x=>x.dataset.tab),
        retry:[...document.querySelectorAll('main button')].some(x=>x.getClientRects().length&&/retry|try again/i.test(x.innerText)),
        main};
    });
    const snapshot=async(n=0,e=0)=>({what,mode:current,width,pendingRestore,requests:target,calls:calls.slice(n).map(x=>x.fn),
      injected:calls.slice(n).filter(x=>x.effect===current).map(x=>x.fn),errors:errors.slice(e),...await panel()});
    const result=await snapshot();
    if(reselect(what)){
      // Start offline. Reselect a visible shared tab under each subsequent failure.
      // Index-gated and non-reselectable URLs instead get a clean navigation per fault.
      const rows=[result],tab=view==='scan'?'technicals':view;
      for(const fault of failures.slice(1)){
        const n=calls.length,e=errors.length;
        current=fault;target=0;
        const clicked=await p.evaluate(tab=>{
          const el=document.querySelector('[data-tab="'+tab+'"]');
          if(!el||!el.getClientRects().length)return false;
          el.click();return true;
        },tab);
        if(!clicked)break;
        await app.settle(210);
        if(fault==='hold'&&target){await p.clock.fastForward(31000);await app.settle(145)}
        if(target)rows.push({...await snapshot(n,e),reselected:true});
      }
      return rows;
    }
    if((['login','access','code','index','revoke','logout','session','name','create'].includes(what)&&
      ['double','offline','expired','hold','empty','403'].includes(mode))&&width===390) {
      if(start)await p.locator('#tradeAccessBox').scrollIntoViewIfNeeded().catch(()=>{});
      await capture(what+'-'+mode+'-'+width);
    }
    return result;
  }finally{await app.close()}
}
async function run(){
  const b=await browse(),data=[];
  const output=process.env.RUN||'gates',filter=new RegExp(process.env.ONLY||'.');
  try{
    for (const what of process.env.CONTENT?contents:[...cases,'share','missing']){
      const list=reselect(what)?failures.slice(0,1):what.startsWith('content-')?failures:what==='share'?routes:what==='missing'?[...views.filter(x=>x!=='analogs'),'themes','grok']:
        [...modes,...(what==='code'?['short','pending','locked','busy','revoked']:what==='login'?['wrong']:['index','session'].includes(what)?['expired']:[]),
        ...(['access','index','session'].includes(what)?[]:['double'])];
      for (const width of [390,1280])for(const mode of list){
        const id=what+'-'+mode+'-'+width;if(!filter.test(id))continue;if(!b.isConnected())throw Error('Browser closed');
        let result;
        try{result=await probe(b,width,what,mode)}catch(e){result={what,mode,width,failure:e.message.slice(0,200)}}
        data.push(...(Array.isArray(result)?result:[result]));save(output+'.json',data);
        console.log(id,Array.isArray(result)?result.length:result.requests,result.screen,result.failure||'',result.errors);
      }
    }
  }finally{await b.close()}
}
if(require.main===module)run().catch(e=>{console.error(e);process.exitCode=1});
