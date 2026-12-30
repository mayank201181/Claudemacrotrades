// Focus and real keyboard events on the original markup, including the chart dialogs.
const {browse,open,save}=require('./button_lab.cjs');
async function verify(browser,width,rows){
  const app=await open(browser,width,{start:'health'});
  const {p}=app,visible=s=>p.locator(s+':visible').first();
  const pause=async()=>{await app.settle(160);await p.waitForTimeout(120)};
  async function click(s){
    const x=visible(s);
    await x.waitFor({state:'visible',timeout:45000});
    await x.evaluate(el=>el.click());await pause();
  }
  async function tab(id,group='analytics'){
    for(let i=0;i<4&&await p.locator('dialog[open]').count();i++)await p.keyboard.press('Escape');
    const selector='[data-tab="'+id+'"]';
    if(!await visible(selector).isVisible())await click('[data-group='+group+']');
    await click(selector);
  }
  async function key(ref,s,k,fill=''){
    let x=visible(s);
    await x.waitFor({state:'visible',timeout:45000});
    if(ref.startsWith('focus/')){
      const all=p.locator(s+':visible');
      const index=await all.evaluateAll(items=>items.findIndex(el=>el.onclick!==null));
      if(index>=0)x=all.nth(index);
    }
    if(fill)await x.fill(fill);
    const focused=await x.evaluate(el=>{
      el.focus({preventScroll:true});
      const hit=window.c53key={changed:false,consumed:false,clicked:false};
      window.c53watcher=new MutationObserver(()=>{hit.changed=true});
      window.c53watcher.observe(document.body,{childList:true,subtree:true,characterData:true,attributes:true});
      el.addEventListener('click',()=>{hit.clicked=true},{once:true});
      addEventListener('keydown',e=>{hit.consumed=e.defaultPrevented},{once:true});
      return document.activeElement===el;
    });
    if(focused&&k.endsWith('+Wheel')){
      const modifier=k.split('+')[0];await x.hover();
      await p.evaluate(()=>addEventListener('wheel',e=>{window.c53key.consumed=e.defaultPrevented},{once:true}));
      await p.keyboard.down(modifier);
      try{await p.mouse.wheel(0,-120)}finally{await p.keyboard.up(modifier)}
    }else if(focused)await p.keyboard.press(({'+':'Shift+Equal','=':'Equal','-':'Minus'})[k]||k);
    else await x.evaluate(el=>el.click());
    await pause();
    const effect=await p.evaluate(()=>{window.c53watcher.disconnect();return {...window.c53key,
      active:document.querySelector('[data-tab].active')?.dataset.tab}});
    const row={width,key:ref+'~'+k,selector:s,focused,...effect};
    rows.push(row);console.log(width,row.key,focused,row.changed,row.consumed);
  }
  const run=async(label,fn)=>{
    if(process.env.ONLY&&!new RegExp(process.env.ONLY).test(label+'-'+width))return;
    try{await fn()}catch(e){rows.push({width,label,failure:e.message.slice(0,140)});console.log(label,width,e.message.slice(0,120))}
    save((process.env.RUN||'keys')+'.json',rows);
  };
  try{
    await visible('.close-health').waitFor({state:'visible'});
    const navigation=await p.locator('button[data-group],button[data-tab]').evaluateAll(items=>items.map(el=>({
      kind:el.dataset.group?'group':'tab',id:el.dataset.group||el.dataset.tab,group:el.closest('.subtabs')?.id
    })));
    for(const {kind,id,group} of navigation)await run('nav-'+id,async()=>{
      const target='[data-'+kind+'="'+id+'"]';
      if(group&&!await visible(target).isVisible())await click('[data-group="'+(group==='sourceTabs'?'sources':group.replace('Tabs',''))+'"]');
      await key(kind+'/'+id,target,'Enter');
    });
    await run('health',async()=>{
      await tab('history');await p.keyboard.press('Tab');await key('health.js:131','[data-tab=history]','Escape');
    });
    for(const [id,button,modal,ref] of [['movers','.mv-cell','.mv-sheet','moves-history.js:144'],
      ['attention','.nd-link','.nd-sheet','nextdays-history.js:199'],['asiaflows','.asf-cell','.asf-sheet','asiaflows-history.js:125']])
      await run(id,async()=>{
        await tab(id);
        if(id==='attention'){
          await click('[data-view=next_days]');
          if(!await visible(button).isVisible())await click('.nd-fold summary');
        }
        await click(button);await key(ref,modal+' header button','Escape');
      });
    for(const k of ['Enter','Space'])await run('attention-row',async()=>{
      await tab('attention');await click('[data-view=desk_attention]');await key('attention.js:272','.att-table tr[tabindex]',k)});
    await run('history',async()=>{
      await tab('history');await key('history.js:1307','.hist input[type=search]','Enter','DEMOA');
      await key('history-chart.js:286','.history-chart [data-close]','Escape');
      await visible('.hist input[type=search]').focus();
      await click('[data-table=DEMOA]');await key('history.js:1315','.hist input[type=search]','Escape');
      await key('history.js:1307','.hist input[type=search]','Enter','CRV_ZZ_GOV_10Y');
      await click('.history-chart [data-close]');await visible('.hist input[type=search]').focus();
      await click('[data-table=CRV_ZZ_GOV_10Y]');await click('[data-curve]');
      await key('focus/history','.history-curves tbody tr','Enter');
      await key('history-curves.js:292','.history-curves [data-close]','Escape');
    });
    for(const [id,ref,sel] of [['trend','trend.js:739','.tg-row'],['hybrid','hybrid.js:340','.hy-click']])
      for(const k of ['Enter','Space'])await run(id,async()=>{await tab(id);await key(ref,sel,k)});
    await run('analogs',async()=>{
      await tab('analogs');
      for(const k of ['+','=','-','ArrowLeft','ArrowRight','Escape'])
        await key('analogs.js:'+({'+':1109,'=':1109,'-':1110,Escape:1111}[k]||1112),'.ag-svg',k);
      for(const k of ['Control+Wheel','Meta+Wheel'])await key('analogs.js:1149','.ag-svg',k);
      await click('[data-action=find]');await key('analogs.js:709','.ag-find input','Escape');
      await click('[data-action=find]');await key('analogs.js:710','.ag-find input','Enter','SPX');
      await click('[data-set=view][data-value=multi]');
      for(const k of ['Escape','Enter']){
        await click('[data-ma=find]');await key('analogs-multi.js:'+(k==='Enter'?222:219),'.ag-picker-results input',k,'EURUSD');
      }
    });
    await run('technicals',async()=>{
      await tab('technicals');await click('[data-chart]');await click('.tc-study-picker summary');
      await key('technical-charts.js:772','.tc-study-picker summary','Escape');
      await key('technical-charts.js:824','dialog header button','Escape');
    });
    await run('drivers',async()=>{await tab('drivers');for(const k of ['Home','End','ArrowLeft','ArrowRight'])await key('flows.js:305','.eqf-plot',k)});
    for(const [id,sel,prep] of [['trades','th[data-sort]','[data-v=list]'],['trades','tr.click','[data-v=list]'],
      ['trades','[data-flt]','[data-v=list]'],['trend','th.tl-th'],['trend','b.tl-name'],['countries','.cty-row'],
      ['seasonality','.ss-id','[data-view=stories]'],['asiaflows','tr.click'],['drivers','tr.click'],['positioning','tr.click'],
      ['questions','tr.click'],['voices','tr.click'],['altdata','tr.click'],['cftc','tr.click']]){
      await run('row-'+id,async()=>{
        await tab(id,['questions','voices','countries'].includes(id)?'sources':id==='altdata'?'research':'analytics');
        if(prep)await click(prep);
        await key('focus/'+id,sel,'Enter');
      });
    }
  }finally{await app.close()}
}
(async()=>{
  const b=await browse(),rows=[];
  try{for(const w of [390,1280])await verify(b,w,rows)}finally{await b.close()}
})()
