// Walk the real dashboard. Stock routes exercise failures. Attribution mode lets us join the
// visible controls to conditional templates, including buttons created by helpers.
const {open,browse,failures,save,out}=require('./button_lab.cjs');
const {inspect,annotate,init}=require('./button_routes.cjs');
const groups={
  '':['health','themes','movers','attention','asiaflows','debates','grok'],
  sources:['youtube','podcast','substack','voices','review','questions','miltonberg','countries','olderpages','comparison'],
  research:['research','deepdive','altdata'],
  analytics:['positioning','cftc','history','trend','hybrid','vol','analogs','technicals','drivers','seasonality','trades']
};
const panes={
  themes:['.tt-about:visible','[data-mail]','#latestPage','[data-model=carbon]','[data-model=opus]','#ttAll','[data-layout=max]','[data-layout=old]','#themesExpand','#prevDay','#nextDay'],
  movers:['.mv-cell','dialog .mv-show-more','dialog summary','dialog header button','.mv-notes summary','.mv-scan-open','dialog header button'],
  attention:['.nd-link','dialog .nd-size','dialog summary','dialog header button','[data-view=money_due]','.fc-line','[data-view=desk_attention]','.att-about summary','.af-value','.st-line button'],
  asiaflows:['tr.click','.asf-cell','dialog summary','dialog header button'],
  debates:['[data-theme-key]','.db-why summary','[data-more]','.db-back'],
  grok:['#gkMore','[data-report]','[data-g=morning]','[data-g=live]'],
  youtube:['#feedPrev','#feedNext','[data-src=antigravity]','[data-gt-jump]','.sl-more summary'],
  podcast:['[data-src=antigravity]'],substack:['[data-src=antigravity]'],voices:['[data-voice]','#vscopeSeg button:last-child'],
  questions:['tr.click','[data-model=gemini]'],review:['summary'],miltonberg:['summary'],
  countries:['.cty-row','[data-hw]','#ctyView button','#ctyWin button'],olderpages:['[data-model=gemini]','[data-model=fable]'],
  research:['#stBy button','#stTags button:last-child','[data-key] summary'],deepdive:['summary'],altdata:['tr.click','summary'],
  positioning:['tr.click[data-series]'],cftc:['tr.click'],history:['.hist [data-open]','.hist [data-add]','.hist [data-chart]','dialog summary','dialog [data-close]','.hist [data-basket]','.hist [data-close]'],
  trend:['th.tl-th','.tg-row','[data-more]','.tg-row','nav [data-view]'],
  hybrid:['[data-action=ev-mode]','[data-view]','[data-view=evolving]','[data-mode=detail]','summary'],vol:['[data-view]'],
  analogs:['[data-action=find]','[data-set=view]','[data-value=asset]','[data-value=daily]','[data-set=forward][data-value="120"]',
    '[data-value=multi]','[data-ma=find]','[data-ma=method][data-v=comove]','[data-ma=fwd][data-v="120"]','[data-ma=book]','summary'],technicals:['[data-open]','[data-chart]','dialog summary','dialog header button','[data-back]','[data-study]','[data-frame]',
    '[data-study=confluence]','[data-open]','[data-chart]','dialog summary','dialog header button','[data-back]'],
  drivers:['tr.click','summary'],seasonality:['.ss-views button','[data-view=stories]','.ss-id[data-pick]','.ss-id[data-sid]'],
  trades:['[data-p=ytd]','[data-p=itd]','[data-v=list]','#tfilterSeg button','[data-sort]','tr.click','[data-flt]','[data-flt=in]','[data-flt=out]',
    '[data-v=others]','#tradeSeg button','[data-v=list]']
};
if(process.env.HISTORY_FULL)panes.history.push('[data-class=Forwards]','[data-class=All]','[data-more]',
  '[data-table=CRV_ZZ_GOV_10Y]','[data-curve]','dialog summary','dialog [data-close]','.hist-report summary','[data-table=DEMOA]','.hist-checks summary');
if(process.env.MORE){
  panes.attention.unshift('.nd-fold summary');
  panes.history=['[data-class=Forwards]','[data-class=All]','[data-more]','[data-table=DEMOA]','.hist-checks summary',
    '.hist-checks details summary','.hist-report summary'];
  panes.comparison=['summary','#prevDay','summary','#nextDay'];
  panes.themes.push('[data-model=carbon]','[data-gt-jump]','.tt-src summary','[data-model=antigravity_opus_writer]','[data-gt-jump]','.tt-src summary');
  panes.questions.push('tr.click');
  panes.technicals=['tr[data-row]','[data-back]','[data-ovtf=H4]','tr[data-row]','[data-back]','[data-ovtf=D]',
    'select[data-sort]=new','[data-newwin]','[data-neworder]','[data-more=sorted]','tr[data-row]','[data-back]',
    'select[data-sort]=high','select[data-sort]=low','select[data-sort]=','button[data-group]'];
}
if(process.env.FOCUSED==='local'){
  panes.technicals=['[data-study=rsi]','[data-study=outside]'];
  panes.analogs=['[data-value=multi]','[data-ma=find]','[data-ma=book]'];
  panes.asiaflows=[];
  panes.seasonality=[];
}else if(process.env.FOCUSED)panes.technicals=[];
const matrix=['[data-view]','#ctyView button','[data-set=view]','[data-study]','[data-frame]','.ss-views button','#tradeSeg button',
  '#tfilterSeg button','#stBy button','nav [data-view]','[data-action=ev-mode]','[data-newwin]','[data-neworder]','button[data-group]'];
const faultPanes={
  attention:['[data-view=money_due]','[data-view=desk_attention]'],trades:['[data-v=list]'],
  themes:['[data-model=carbon]','[data-model=opus]'],grok:['[data-g=morning]'],
};
function status(){
  const main=document.querySelector('main'),visible=x=>x.getClientRects().length>0;
  const messages=[...main.querySelectorAll('[role=alert],[role=status],.empty,.warn,.error,.muted,.vd-error,.hy-error')].filter(visible);
  const text=main.innerText.replace(/\s+/g,' ').trim(),prompt=/unavailable|unable|fail|not (?:available|loaded|active|found)|error|retry|could not|no .{0,24}yet|blank|missing|again|nothing|HTTP [45]|loading|sign in|access|check|expired/i;
  const message=messages.map(x=>x.innerText.replace(/\s+/g,' ').trim()).find(x=>x&&prompt.test(x))||'';
  return {active:document.querySelector('button[data-tab].active')?.dataset.tab,main:text.slice(0,270),message:message.slice(0,200),
    retry:[...main.querySelectorAll('button')].filter(x=>visible(x)&&/retry|try again/i.test(x.innerText)).length,
    concealed:[...main.querySelectorAll('[role=alert]')].filter(x=>!visible(x)).map(x=>x.textContent.slice(0,60)),
    loading:/\bLoading(?: [^…]{1,55})?…/i.test(text),overflow:document.documentElement.scrollWidth>innerWidth};
}
async function walk(browser,width,mode){
  const probe=mode==='ok',stamp=(process.env.RUN||'walk')+'-'+width+'-'+mode;
  let inject=false;
  const app=await open(browser,width,{start:'health',annotate:probe?annotate:undefined,init:probe?init:undefined,
    clock:mode==='hold',bundle:!probe&&!!process.env.BUNDLE,fault:(fn)=>inject?mode:''});
  const {p,calls,errors,held,miss}=app;
  const seen=new Set(),controls=[],results=[],presses=[];
  const exercise=probe&&process.env.PRESS?require('./button_press.cjs')(width,app,presses):null;
  let tab='boot',step='',prior=0,priorErrors=0;
  async function record(label,action={}){
    step=label;
    const start=prior;
    let check=await p.evaluate(status);
    if(mode!=='hold')for(let i=0;i<14&&check.loading;i++){
      await app.settle(150);check=await p.evaluate(status);
    }
    const events=errors.slice(priorErrors);priorErrors=errors.length;
    const rows=probe||check.retry?JSON.parse(await p.evaluate(inspect,{action:'scan'})):[];
    for(const row of rows){
      const key=row.branch;
      if(!seen.has(key)){seen.add(key);controls.push({...row,tab,step})}
      else if(row.tag==='a'){
        const prior=controls.find(r=>r.branch===key);
        prior.addresses=Array.from(new Set([...prior.addresses,...row.addresses]));
      }
    }
    prior=calls.length;
    const record={tab,step,...action,...check,calls:calls.slice(start).map(x=>x.fn),errors:events,shown:rows.length};
    results.push(record);
    console.log(stamp,tab,label,rows.length,calls.length-start,events.length,check.loading?'busy':'');
    if(!process.env.RETRY&&width===390&&['offline','hold','empty','bad','401'].includes(mode)&&label==='open'&&['trades','movers','grok','youtube','history','debates','health'].includes(tab))
      await app.capture(tab+'-'+mode+'-'+width);
    if(!exercise&&width===390&&probe&&(['trades','trend','countries','seasonality','history'].includes(tab)&&['open','[data-v=list]','th.tl-th','.ss-views button budget'].includes(label)||
      (tab==='themes'&&label==='[data-model=opus]')))await app.capture(tab+'-'+label.replace(/[^a-zA-Z0-9]+/g,'_')+'-'+width);
    if(exercise)await exercise(rows,tab,label);
    if(process.env.RETRY&&check.retry&&!probe&&!label.startsWith('group ')){
      const click=await p.evaluate(()=>{
        const x=[...document.querySelectorAll('main button')].find(b=>b.getClientRects().length&&/retry|try again/i.test(b.innerText));
        if(!x)return null;
        x.focus({preventScroll:true});
        const focused=document.activeElement===x;
        x.click();
        const repeat=!x.isConnected?'redrawn':x.disabled?'disabled':x.getClientRects().length?'enabled':'hidden';
        if(repeat==='enabled')x.click();
        return {focused,repeat};
      });
      await pause();
      record.replay={...click,calls:calls.slice(prior).map(x=>x.fn),errors:errors.slice(priorErrors),...await p.evaluate(status)};
    }
    // A subsequent navigation should never inherit a request from the activation pass.
    prior=calls.length;priorErrors=errors.length;
  }
  async function pause(){
    await app.settle(tab==='trades'?260:process.env.SLOW?200:85);
    if(inject&&mode==='hold'){
      await p.waitForTimeout(250);
      await p.clock.fastForward(31000);
      await app.settle(110);
    }
  }
  const select=(css,index=0)=>p.evaluate(({css,index,twice})=>{
    const list=[...document.querySelectorAll(css.replace(':visible',''))].filter(x=>x.getClientRects().length&&!x.disabled);
    const x=list[index]; if(!x)return null;
    const val=x.getAttribute('c53-origin')||window.c53source?.(x)||'';
    const before=x.innerText;
    const data={...x.dataset};
    x.focus({preventScroll:true});
    const focused=document.activeElement===x;
    const selected=x.matches('.active,.on,[aria-pressed=true],[aria-selected=true]');
    const watch=new MutationObserver(()=>{});
    watch.observe(document.body,{childList:true,subtree:true,attributes:true,characterData:true});
    x.click();
    const changed=!!watch.takeRecords().length;
    const repeat=!x.isConnected?'redrawn':x.disabled?'disabled':x.getClientRects().length?'enabled':'hidden';
    const again=twice&&repeat==='enabled'&&x.matches('[data-group],[data-tab],[data-model],[data-v],[data-p],[data-sub],[data-view],[data-sort],[data-study],[data-frame]');
    if(again)x.click();
    watch.disconnect();
    return {again,key:window.c53keys?.get(x),source:val,trigger:before.slice(0,48),data,focused,redrawn:!x.isConnected,
      repeat:again||repeat!=='enabled'?repeat:'available',changed,selected};
  },{css,index,twice:!!exercise});
  async function pane(css,index=0){
    if(css.startsWith('select[data-sort]=')){
      const control=p.locator('main select[data-sort]:visible').first();
      if(!await control.count())return;
      const key=await control.evaluate(el=>window.c53keys.get(el));
      await control.selectOption(css.split('=')[1]);await pause();
      await record(css,{key,changed:true});
      return;
    }
    const what=css.startsWith('dialog ')||css.startsWith('#')||css.startsWith('[data-model=')||css.startsWith('[data-v=')||css.startsWith('[data-p=')||css.startsWith('.tt-about')?'':'main ';
    const click=await select(what+css,index);
    if(!click)return;
    await pause();
    if(/^(\.mv-cell|\.mv-scan-open|\.nd-link|\.asf-cell|\[data-chart|\[data-value=multi|^\[data-action=ev)/.test(css))await app.settle(450);
    await record(css+(index?' '+index:''),click);
  }
  const write=()=>save(stamp+'.json',{width,mode,controls,results,errors,miss,presses});
  try{
    await p.waitForSelector('.close-health',{timeout:60000});await pause();
    await record('start');inject=!probe;
    for(const [group,tabs] of Object.entries(groups)){
      for(const t of tabs){
        tab=t;
        if(process.env.TABS&&!new RegExp('^('+process.env.TABS+')$').test(t))continue;
        if(group&&!await p.locator('[data-tab="'+tab+'"]').isVisible()){
          const groupBtn=await select('[data-group="'+group+'"]');
          await pause();await record('group '+group,groupBtn||{});
        }
        const click=await select('[data-tab="'+tab+'"]');
        await pause();await record('open',click||{absent:true});
        if(tab==='health')await pane('.close-health button');
        if(probe&&tab==='history'){
          await p.locator('[data-tab=history]').focus();
          await p.keyboard.press('/');
          if(!await p.locator('#searchBox').isVisible())await select('#searchBtn');
          await p.fill('#searchBox input','demo');
          await p.keyboard.press('Enter');await pause();await record('history search');
          if(process.env.MORE)await pane('#searchBox [data-own]');
          await p.keyboard.press('Escape');
          if(process.env.MORE){
            const query=p.locator('.hist input[type=search]').first();
            await query.fill('CRV_ZZ_GOV_10Y');
            await pause();await record('find curve');
            await pane('[data-table=CRV_ZZ_GOV_10Y]');
            await pane('[data-curve]');
            await app.settle(450);
            await record('curve loaded');
            for(const s of ['summary','tbody tr','[data-reset]','[data-close]'])await pane('dialog '+s);
            if(await p.locator('dialog[open]').count())await p.keyboard.press('Escape');
            await query.fill('');await pause();await record('clear curve search');
          }
        }
        if(probe&&tab==='themes'){
          await pane('#themeToggle');await pane('#themeToggle');
          for(const key of ['/','Control+k','Meta+k']){
            await p.keyboard.press(key);await pause();await record('shortcut '+key);
            if(await p.locator('#searchBox').isVisible()){
              if(key==='/'){
                await p.fill('#searchBox input','demo');await p.keyboard.press('Enter');await pause();await record('search demo');
                await pane('#searchBox [data-in=all]');await pane('#searchBox [data-wide]');
                await p.fill('#searchBox input','news');await p.keyboard.press('Enter');await pause();await record('search tabs');
                await pane('#searchBox [data-in=tab]');
                await p.fill('#searchBox input','none_xyz');await p.keyboard.press('Enter');await pause();await record('search miss');
              }
              await p.keyboard.press('Escape');await record('shortcut Escape');
            }
          }
          if(process.env.MORE){
            for(const [query,target] of [['demo','hit'],['news','tab-go'],['none_xyz','close']]){
              await pane('#searchBtn');
              await p.fill('#searchBox input',query);await p.keyboard.press('Enter');await pause();
              await record('search '+target);
              await pane('#searchBox [data-'+target+']');
              if(await p.locator('#searchBox').isVisible())await p.keyboard.press('Escape');
            }
            if(!await p.locator('[data-tab=themes].active').count())await select('[data-tab=themes]');
          }
        }
        for(const css of (probe?panes:faultPanes)[tab]||[]){
          const cnt=probe&&matrix.includes(css)?await p.locator('main '+css+':visible:enabled').count():1;
          for(let i=0;i<cnt;i++)await pane(css,i);
        }
        if(probe&&await p.locator('dialog[open]').count()){await p.keyboard.press('Escape');await pause()}
        if(probe&&['technicals','cftc','analogs','vol','countries'].includes(tab)){await pane('button[data-sub=attention]');await pane('button[data-sub=main]')}
        if(held.length){for(const r of held.splice(0))await r.abort('timedout').catch(()=>{});await app.settle(100)}
        write();
      }
    }
  }finally{write();await app.close()}
}
(async()=>{
  const browser=await browse();
  try{for(const mode of ['ok',...failures])for(const width of [390,1280]){
    if(!new RegExp(process.env.ONLY||'.').test(mode+'-'+width))continue;
    try{await walk(browser,width,mode)}catch(e){console.error('STOP',mode,width,e.stack);process.exitCode=1}
  }}finally{await browser.close()}
})()
