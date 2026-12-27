// Enumerate templates, direct constructors and helper calls. The attribution pass adds an
// inert c53-origin attribute to in-memory HTML only. Network tests use the original files.
const fs=require('node:fs'),path=require('node:path');
const site=path.resolve(process.env.C53_SITE||'site'), defs={},copies={};
const shortcut={
 'search.js:281':['/','Control+K','Meta+K'],'search.js:279':['Escape'],
 'history.js:1307':['Enter'],'history.js:1315':['Escape'],'technical-charts.js:772':['Escape'],
 'analogs.js:709':['Escape'],'analogs.js:710':['Enter'],'analogs.js:1109':['+','='],
 'analogs.js:1110':['-'],'analogs.js:1111':['Escape'],'analogs.js:1112':['ArrowLeft','ArrowRight'],
 'analogs.js:1149':['Control+Wheel','Meta+Wheel'],
 'analogs-multi.js:219':['Escape'],'analogs-multi.js:222':['Enter'],'health.js:131':['Escape'],
 'attention.js:272':['Enter','Space'],'trend.js:739':['Enter','Space'],'hybrid.js:340':['Enter','Space'],
 'flows.js:305':['ArrowLeft','ArrowRight','Home','End'],'search.js:263':['Enter'],
 'history-chart.js:286':['Escape'],'history-curves.js:292':['Escape'],'nextdays-history.js:199':['Escape'],
 'moves-history.js:144':['Escape'],'asiaflows-history.js:125':['Escape'],'technical-charts.js:824':['Escape']
};
const views=['countries','hybrid','vol','technicals','cftc','themes','grok','trades','all','scan','th','analogs','analogs (signed in)','history (signed in)'];
for(const [ref,keys] of Object.entries(shortcut))for(const key of keys)defs[ref+'~'+key]={ref,tag:'key',name:key};
for(const name of views){
  const ref='app.js:'+(name.includes('signed in')?51:name==='th'?40:name==='analogs'?41:42);
  defs[ref+'~'+name]={ref,name,tag:'view'};
}
defs['app.js:210~index']={ref:'app.js:210',name:'index',tag:'gate'};
defs['app.js:258~access']={ref:'app.js:258',name:'access',tag:'gate'};
defs['app.js:206~session']={ref:'app.js:206',name:'session',tag:'gate'};
const vendor='vendor/lightweight-charts-5.3.0/lightweight-charts.standalone.production.js:7';
defs[vendor+':1']={ref:vendor,tag:'a',name:'Charting by TradingView'};
const pattern=/<(a|button|input|textarea|select|form|summary)\b(?=\s|>|\$)|<(th|tr|div|b|span|svg)\b(?=\s[^>]*?(?:class="(?:[^"]*?\bclick\b|cty-row|ss-id|tl-name|tl-th|sortable|tg-row|ag-svg|eqf-plot|vd-wrap)|data-(?:desk-asset|gk|row)=))|\b(?:node|el|document\.createElement|show\(\w+,\s*)\(?['"](button|summary|input|select|a|form|textarea)['"](?=[,)])/g;
for(const file of fs.readdirSync(site).filter(x=>x==='index.html'||x!=='config.js'&&/\.js$/.test(x))){
  const lines=fs.readFileSync(path.join(site,file),'utf8').split('\n');
  copies[file]=lines.map((line,i)=>{
    if(/^\s*(?:\/\/|\*)/.test(line))return line;
    let n=0;
    return line.replace(pattern,(match,native,other,helper,pos)=>{
      if(helper&&!/\(/.test(match))return match;
      const ref=file+':'+(i+1), id=ref+':'+(++n), tag=native||other||helper;
      defs[id]={ref,tag,fragment:line.slice(pos,pos+160).split(/<\/(?:button|a|summary|th)>/)[0],helper:!!helper};
      return helper?match:match+' c53-origin="'+id+'"';
    });
  }).join('\n');
}
// Non-button controls created via delegated row handlers, instead of inline templates.
for(const [ref,tag,name] of [
  ['attention.js:236','tr','Open qualifying row'],['attention.js:279','tr','Open explanation row'],
  ['history-curves.js:400','tr','Read point'],['attention-strip.js:241','td','Open outcome using cell'],
  ['moves-history.js:271','tr','Open comparison interval'],['nextdays.js:136','div','Open release via row'],
])defs[ref+':1']={ref,tag,name,helper:true};
function annotate(file,bytes){return copies[file]||bytes}
function init(){
  const raw=document.createElement.bind(document),map=new WeakMap();
  window.c53keys=new WeakMap();
  window.c53source=x=>{
    if(x.matches('#tv-attr-logo'))return 'vendor/lightweight-charts-5.3.0/lightweight-charts.standalone.production.js:7:1';
    // Gemini serializes these two elements and reparses them, losing the constructor's identity.
    if(x.matches('[data-gt-go]'))return x.closest('.gt-item')?'gemini-themes.js:225:1':'gemini-themes.js:158:1';
    if(x.matches('td.af-cell'))return 'attention-strip.js:241:1';
    if(x.matches('tr')&&x.closest('.mv-sheet'))return 'moves-history.js:271:1';
    if(x.matches('tr')&&x.closest('.history-curves'))return 'history-curves.js:400:1';
    if(x.matches('.nd-market'))return 'nextdays.js:136:1';
    return map.get(x)||'';
  };
  document.createElement=function(tag,...rest){
    const node=raw(tag,...rest);
    if(/^(button|input|summary|a|select|form|textarea|tr|td)$/i.test(tag)){
      const where=[...new Error().stack.matchAll(/desk\.invalid\/([\w-]+\.js:\d+):/g)].map(x=>x[1]);
      map.set(node,where.slice(0,4).join(','));
    }
    return node;
  };
}
function inspect({ref='',action='',scope='body'}={}){
  const root=scope==='body'?(document.querySelector('dialog[open]:last-of-type')||document.body):document.querySelector(scope);
  const active=document.querySelector('[data-tab].active')?.dataset.tab||'gate';
  if(!root)return [];
  if(!ref)window.c53targets=new Map();
  const cached=ref&&window.c53targets?.get(ref);
  const originHint=cached?.getAttribute?.('c53-origin');
  const controls=cached?.isConnected?[cached]:originHint?root.querySelectorAll('[c53-origin="'+originHint+'"]'):
    root.querySelectorAll(cached?.localName||'a[href],button,form,select,input,textarea,summary,[tabindex="0"],[role=button],tr,th.tl-th,th.sortable,td.af-cell,.ss-id,.cty-row,.tl-name,.nd-market');
  const out=[],seen=new Map();
  for(const el of controls) {
    const tag=el.localName;
    if(!/^(a|button|input|summary|form|select|textarea)$/.test(tag)&&!(el.onclick||el.tabIndex===0||el.matches('[role=button],tr[data-row]')))continue;
    if(!el.getClientRects().length||getComputedStyle(el).visibility==='hidden'||el.closest('[inert]'))continue;
    const via=(el.getAttribute('aria-labelledby')||'').split(' ').map(id=>id&&document.getElementById(id)?.textContent).filter(Boolean).join(' ');
    const label=via||el.getAttribute('aria-label')||el.labels?.[0]?.innerText||el.getAttribute('title')||
      (tag!=='select'&&tag!=='input'&&tag!=='form'?el.textContent:el.getAttribute('placeholder')||'');
    const origin=el.getAttribute('c53-origin')||window.c53source?.(el)||'';
    const data=Object.entries(el.dataset).map(([k,v])=>[k,(el.matches('.cty-row,.dv-table tr')||tag==='tr'&&k==='k'||k==='v'&&el.dataset.ma==='pick'||/^(?:id|label|acc|title|name|url|desc|symbol|open|themeKey|key|day|asof|mail|ref|hit|at|report|index|time|rank|line|row|code|episode|sid|pick|pair|voice|market|modelId|series|compare|heat|case|name|tm|deskAsset|full|short|asset|token|sec|tt|groupId|date|entry|vkey|obs|evrow|more|sourceName|chart|add|table)$/.test(k))?'*':v.slice(0,70)]);
    if(el.matches('[data-key]')&&origin.startsWith('hybrid.js:'))
      data.find(pair=>pair[0]==='key')[1]=el.dataset.key;
    if(el.matches('[data-line]')&&origin.startsWith('asiaflows.js:'))
      data.find(pair=>pair[0]==='line')[1]=el.dataset.line;
    const group=el.closest('nav,[role=group],[role=tablist],.seg,.tl-seg,.hy-controls,.mv-seg,.att-tabs,#tradeAccessBox');
    const id=el.id||'',cls=typeof el.className==='string'?el.className.split(' ').filter(x=>!/^(active|on|warn|selected|sorted|is-on)$/.test(x))[0]||'':'';
    const hint=group?(group.id||group.getAttribute('aria-label')||group.dataset.k||''):'';
    const title=(label||'').trim().replace(/\s+/g,' ').slice(0,100);
    const text=el.innerText?.trim().replace(/\s+/g,' ').slice(0,80)||'';
    const reuse=/^(?:attention-strip|app|source-lists|gemini-themes|theme-pages)\./.test(origin)||
      /^(prevDay|nextDay|dateSel|feedPrev|feedNext|feedDate)$/.test(id)||el.matches('.tt-about')||el.hasAttribute('data-model');
    const branch=(reuse?active+'/':'')+origin.split(',').slice(0,2).join(',')+'/'+tag+'#'+id+'/'+hint+'/'+JSON.stringify(data)+
      (['button','input','select'].includes(tag)&&!id&&!data.length&&!el.matches('.mv-cell,.mv-scan-open,.asf-cell,.af-value,.at-row,.nd-link,.nd-past,.af-pick,.nd-size')&&!/^moves-history.*:217/.test(origin)?'/'+text.slice(0,32):'');
    window.c53keys?.set(el,branch);
    if(seen.has(branch)){
      const earlier=seen.get(branch);
      if(tag==='a'&&el.href&&!earlier.addresses.includes(el.href))earlier.addresses.push(el.href);
      earlier.instances++;
      continue;
    }
    const href=tag==='a'?el.getAttribute('href'):null, anchor=href?.startsWith('#')?href.slice(1):el.dataset.gtJump||el.getAttribute('aria-controls');
    const tab=el.dataset.go||el.dataset.gtGo||el.dataset.tabGo;
    const dest=anchor?(document.getElementById(anchor)?'OK':'missing'):tab?(document.querySelector('[data-tab="'+tab+'"]')?'OK':'missing'):'';
    const row={branch,origin,tag,id,cls,data,hint,text,title,href,dest,
      keyboard:tag==='form'?'via inputs':el.matches(':disabled')?'disabled':el.tabIndex>=0?'yes':'no',
      named:!!title,disabled:el.matches(':disabled'),type:el.type,expanded:el.getAttribute('aria-expanded'),pressed:el.getAttribute('aria-pressed')};
    row.addresses=tag==='a'?[el.href]:[];row.instances=1;
    seen.set(branch,row);
    if(!ref){out.push(row);window.c53targets.set(branch,el)}
    else if(ref===branch){
      if(action==='focus'){el.focus({preventScroll:true});return document.activeElement===el}
      if(action==='arm'){
        if(el.matches(':disabled'))return false;
        el.focus({preventScroll:true});
        if(document.activeElement!==el)return false;
        const s=window.c53stroke={el,events:0,changed:false,selected:el.matches('.active,.on,[aria-pressed=true],[aria-selected=true]')};
        s.action=()=>s.events++;
        for(const type of ['click','change'])el.addEventListener(type,s.action);
        s.watch=new MutationObserver(()=>{s.changed=true});
        s.watch.observe(document.body,{childList:true,subtree:true,attributes:true,characterData:true});
        return true;
      }
      if(['run','double'].includes(action)){
        if(el.matches(':disabled'))return 'disabled';
        const click=()=>{
          if(tag==='form')el.requestSubmit();
          else if(tag==='select'&&el.options.length>1){el.selectedIndex=(el.selectedIndex+1)%el.options.length;el.dispatchEvent(new Event('change',{bubbles:true}))}
          else if(tag==='input'&&!['checkbox','radio'].includes(el.type)){
            el.value=el.type==='date'?'2026-12-23':el.type==='number'?'2':'demo';
            for(const key of ['input','change'])el.dispatchEvent(new Event(key,{bubbles:true}));
          }else if(tag!=='a')el.click();
        };
        el.focus({preventScroll:true});
        const focused=document.activeElement===el;
        const selected=el.matches('.active,.on,[aria-pressed=true],[aria-selected=true]');
        const watch=new MutationObserver(()=>{});
        watch.observe(document.body,{childList:true,subtree:true,attributes:true,characterData:true});
        click();
        const changed=!!watch.takeRecords().length;
        const repeat=!el.isConnected?'redrawn':el.matches(':disabled')?'disabled':el.getClientRects().length?'enabled':'hidden';
        if(action==='double'&&repeat==='enabled')click();
        const changed2=!!watch.takeRecords().length;
        watch.disconnect();
        return {focused,changed,repeat,changed2,selected};
      }
      return row;
    }
  }
  return action==='cache'?out.length:action==='scan'?JSON.stringify(out):out;
}
module.exports={defs,annotate,init,inspect};
if(require.main===module)console.log(JSON.stringify(defs,null,2));
