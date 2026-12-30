/* Macro Desk Vol. Every request is for a published aggregate on vol-data. */
(() => {
  'use strict';
  const BASE='https://raw.githubusercontent.com/mayank201181/Claudemacrotrades/vol-data/';
  const TENORS={5:'1W',10:'2W',21:'1M',42:'2M',63:'3M',126:'6M',252:'1Y'};
  const VIEWS={snapshot:'Snapshot',options:'FX smile & events',cross:'Cross-Asset',signals:'Vol-Swap Signals',short:'1W / 2W',gamma:'Gamma',vega:'Vega',outcomes:'Outcomes & hits',evolving:'Evolving'};
  const METRICS={ratio:'Ratio',range:'Range',iv:'IV',rv:'RV',ivrv:'IV/RV'};
  const GROUPS=[['usd','USD pairs'],['cross','Crosses'],['g10','G10'],['em','EM'],['asia','Asia'],['eur','EUR crosses'],['jpy','JPY crosses'],['audnzd','AUD/NZD block'],['metals','Metals']];
  const ORDER=Object.keys(METRICS).flatMap(k=>[k,k+'_p']);
  const valid=Number.isFinite, str=x=>String(x??'');
  const num=(v,p=1)=>valid(v)?v.toLocaleString('en-GB',{minimumFractionDigits:p,maximumFractionDigits:p}):'—';
  const percent=(v,p=1)=>valid(v)?num(v,p)+'%':'—';
  const signed=v=>valid(v)?(v>0?'+':'')+num(v,2):'—';
  const rate=(v,p=1)=>valid(v)?percent(v*100,p):'—';
  let generation=0;
  function render(el,{esc,store,active}) {
    const mine=++generation,alive=()=>generation===mine&&active(),e=x=>esc(str(x));
    const initial={view:'snapshot',tenor:'21',look:'full',mark:'completed',colour:'cells',shade:'ratio',column:ORDER,groups:[],scope:'all',asset:'EURUSD',evSpan:'1Y',evMetric:'range',evUniverse:'all',sorts:{}};
    let saved={};try{saved=JSON.parse(store('vol.filters.v1')||'{}')||{};}catch{}
    const state={...initial,...saved};
    if(!Object.hasOwn(VIEWS,state.view))state.view='snapshot';
    if(!Object.hasOwn(TENORS,state.tenor))state.tenor='21';
    if(!Array.isArray(state.groups))state.groups=[];
    state.groups=state.groups.filter(x=>GROUPS.some(([k])=>k===x));
    if(!Array.isArray(state.column)||new Set(state.column).size!==ORDER.length||state.column.some(x=>!ORDER.includes(x)))state.column=ORDER.slice();
    if(!state.sorts||typeof state.sorts!=='object')state.sorts={};
    const save=()=>store('vol.filters.v1',JSON.stringify(state));
    let root=document.createElement('section');root.className='vd';root.setAttribute('aria-label','Volatility monitor');el.replaceChildren(root);
    let idx,assets=new Map(),serial=0,nonce=0;const cache=new Map();
    const html=x=>{if(alive())root.innerHTML=x;};
    const item=(v,t,z)=>'<option value="'+e(v)+'"'+(str(v)===str(z)?' selected':'')+'>'+e(t)+'</option>';
    const select=(key,title,options,filters=state)=>'<label>'+e(title)+'<select data-field="'+key+'">'+options.map(([v,t])=>item(v,t,filters[key])).join('')+'</select></label>';
    const note=x=>'<p class="vd-note">'+x+'</p>';
    const empty=x=>'<p class="vd-empty" role="status">'+e(x)+'</p>';
    const error=x=>'<div class="vd-error" role="status">'+e(x)+' <button type="button" data-act="retry">Retry</button></div>';
    const button=(name,label,attr='')=>'<button type="button" data-act="'+name+'" '+attr+'>'+label+'</button>';
    const tenors=()=>Object.entries(TENORS);
    const tenorControl=()=>select('tenor','Tenor',tenors());
    const lookControl=filters=>select('look','Percentile history',[['full','Full'],['10Y','10Y'],['5Y','5Y'],['2Y','2Y'],['1Y','1Y']],filters);
    const markControl=()=>select('mark','Window',[['completed','Latest completed'],['provisional','In progress']]);
    const controls=(...xs)=>'<div class="vd-controls">'+xs.join('')+'</div>';
    const assetName=s=>assets.get(s)?.name||s;
    const fixingLabel=(date,symbol)=>window.MacroDeskFxCloseLabel?.(date,assets.get(symbol)) || '';
    const descriptor=(key,label,format=x=>valid(x)?num(x):e(x||'—'),value=r=>r[key],extra={})=>({key,label,format,value,...extra});
    const assetCol=()=>descriptor('symbol','Asset',(x,r)=>{
      const a=assets.get(x)||{},cut=r.observed_at||r.end||a.last_date;
      return button('asset',e(x),'data-symbol="'+e(x)+'" title="'+e(assetName(x)+(a.range_source?' · '+a.range_source:''))+'"')+'<small>'+e(a.stale?'Stale · ':r.mark==='provisional'?'Provisional · ':'')+e(cut||'—')+(r.mark==='provisional'?'':fixingLabel(cut,x))+(window.MacroDeskLagLabel?.(String(cut||'').slice(0,10),x)?' · '+window.MacroDeskLagLabel(String(cut).slice(0,10),x):'')+'</small>';
    });
    function sorted(rows,columns,id){
      const s=state.sorts[id],col=columns.find(c=>c.key===s?.key);if(!col)return rows;
      return rows.slice().sort((a,b)=>{let x=(col.sort||col.value)(a),y=(col.sort||col.value)(b);if(x==null)return y==null?0:1;if(y==null)return -1;
        const c=typeof x==='number'&&typeof y==='number'?x-y:str(x).localeCompare(str(y),undefined,{numeric:true});return (s.dir==='asc'?1:-1)*c;});
    }
    function tint(p){
      if(!valid(p)||state.colour==='off')return '';
      const intensity=Math.round(34*Math.abs(Math.max(0,Math.min(100,p))-50)/50);
      return ' style="--vd-tint:color-mix(in srgb,var('+(p<50?'--vd-low':'--vd-high')+') '+intensity+'%,var(--panel))"';
    }
    function table(id,caption,cols,rows,shade){
      if(!rows.length)return empty('No eligible rows for these filters.');
      const sort=state.sorts[id];
      return '<div class="vd-wrap" tabindex="0" role="region" aria-label="'+e(caption)+'"><table data-table="'+e(id)+'"><caption>'+e(caption)+'</caption><thead><tr>'+cols.map(c=>{
        const sel=c.key===sort?.key;return '<th scope="col" aria-sort="'+(sel?(sort.dir==='asc'?'ascending':'descending'):'none')+'"><button type="button" data-sort="'+e(c.key)+'" data-table-id="'+e(id)+'">'+e(c.label)+(sel?' <span aria-hidden="true">'+(sort.dir==='asc'?'↑':'↓')+'</span>':'')+'</button></th>';}).join('')+'</tr></thead><tbody>'+sorted(rows,cols,id).map(r=>{
        const rowTone=state.colour==='row'&&shade?shade(r,state.shade):null;
        return '<tr'+(r.symbol?' data-symbol="'+e(r.symbol)+'"':'')+(id==='dist'?' data-metric="'+e(r.k)+'"':'')+'>'+cols.map(c=>{
          const v=c.value(r),p=state.colour==='cells'&&c.percentile?c.percentile(r):rowTone,tip=c.tip?.(r);
          return '<td'+tint(p)+(tip?' title="'+e(tip)+'"':'')+(c.weak?.(r)?' class="vd-weak"':'')+'>'+c.format(v,r)+'</td>';}).join('')+'</tr>';}).join('')+'</tbody></table></div>';
    }
    function groups(selected=state.groups){return '<div class="vd-chips" aria-label="Asset filters">'+[['all','All'],...GROUPS].map(([k,l])=>'<button type="button" data-chip="'+k+'" aria-pressed="'+(k==='all'?!selected.length:selected.includes(k))+'">'+l+'</button>').join('')+'</div>';}
    const toggleGroup=(selected,c)=>c==='all'?[]:selected.includes(c)?selected.filter(x=>x!==c):[...selected,c];
    function groupMatch(s,selected=state.groups){
      const tags=assets.get(s)?.groups||assets.get(s)?.chips||[];
      const families=[['usd','cross'],['g10','em','asia','metals'],['eur','jpy','audnzd']];
      return families.every(f=>!selected.some(i=>f.includes(i))||selected.some(i=>f.includes(i)&&tags.includes(i)&&(!['eur','jpy'].includes(i)||tags.includes('cross'))));
    }
    function assetSelect(){return '<label>Instrument<input type="search" data-field="asset" list="vd-assets" value="'+e(state.asset)+'" autocomplete="off" spellcheck="false"></label><datalist id="vd-assets">'+[...assets].map(([s,m])=>'<option value="'+e(s)+'">'+e(m.name)+'</option>').join('')+'</datalist>';}
    function header(){return '<header class="vd-head"><div><h1>Vol</h1><p>Terminal moves, trading ranges and implied volatility</p></div><span class="vd-asof">NY desk date '+e(idx.as_of)+'</span></header><nav class="vd-nav" aria-label="Vol views">'+Object.entries(VIEWS).map(([v,n])=>'<button type="button" data-view="'+v+'" aria-pressed="'+(state.view===v)+'">'+n+'</button>').join('')+'</nav>';}
    class Mixed extends Error{}
    async function read(path,version){
      const url=BASE+path+(version?'?v='+encodeURIComponent(version):'?index=1')+(nonce?'&fresh='+nonce:'');
      if(version&&cache.has(url))return cache.get(url);
      const options={credentials:'omit',cache:'no-cache',referrerPolicy:'no-referrer',redirect:'error'};
      if(path==='attention.json'&&AbortSignal.timeout)options.signal=AbortSignal.timeout(8000);
      const task=(window.MacroDeskRead || fetch)(url,options).then(async r=>{
        if(!r.ok)throw Error('HTTP '+r.status+' for '+path);const d=await r.json();
        if(version&&(d.build_id!==version||d.as_of!==idx.as_of))throw new Mixed('Publication updated. Please retry.');
        if(d.codec==='gzip+base64+json'){d.rows=await unpackChart(d);delete d.data;}return d;
      });
      if(version){if(cache.size>=18)cache.delete(cache.keys().next().value);cache.set(url,task);}
      try{return await task;}catch(ex){cache.delete(url);throw ex;}
    }
    const FIELDS={ratio:'ratio',range:'range',iv:'iv',rv:'rv',ivrv:'iv_rv'};
    const otherFields={terminal_abs:'Absolute terminal move',range:'Range',rv:'Outcome RV (annual)',parkinson:'Parkinson RV (annual)',classic_rv:'Close-to-close RV (annual)',iv:'IV (annual)',iv_rv:'IV / close-to-close RV',entry_iv_rv:'Entry IV / close-to-close RV',ratio:'Straddle cost / range (Ratio)',ratio_now:'Range / entry-implied range'};
    const eraLabel={full:'Full','10Y':'10Y','5Y':'5Y', '2Y':'2Y','1Y':'1Y','6M':'6M','3M':'3M'};
    const evNames={range:'Median range',terminal_abs:'Median terminal move',terminal_hit:'Terminal hit',touch_up:'Up touch · 1×',touch_down:'Down touch · 1×',touch_either:'Either touch · 1×',no_touch:'Inside · 1×',touch_up_1_5:'Up touch · 1.5×',touch_down_1_5:'Down touch · 1.5×',touch_either_1_5:'Either touch · 1.5×',no_touch_1_5:'Inside · 1.5×'};
    const hitNames={terminal:'Straddle breakeven',up_1:'Up touch · 1×',down_1:'Down touch · 1×',either_1:'Either touch · 1×',inside_1:'Inside · 1×',up_1_5:'Up touch · 1.5×',down_1_5:'Down touch · 1.5×',either_1_5:'Either touch · 1.5×',inside_1_5:'Inside · 1.5×'};
    const sizeFmt=(v,unit)=>!valid(v)?'—':unit==='bp'?num(v,1)+' bp':percent(v,2);
    const valueFmt=(v,field,unit)=>['ratio','ratio_now','iv_rv','entry_iv_rv'].includes(field)?(valid(v)?num(v,2)+'×':'—'):sizeFmt(v,unit);
    const tag=(t,weak=false)=>'<span class="vd-tag'+(weak?' vd-weak':'')+'">'+e(t)+'</span>';
    const sub=x=>'<small>'+x+'</small>';
    const stats=(x)=>'<dl class="vd-stats">'+x.map(([k,v])=>'<div><dt>'+e(k)+'</dt><dd>'+v+'</dd></div>').join('')+'</dl>';
    const uv=(s,x)=>{const a=assets.get(s);return x?.unit||a?.unit||'%';};
    const dtccPrint=(symbol,tenor)=>assets.get(symbol)?.dtcc_last_print?.[tenor];
    const printLabel=date=>'last DTCC print '+date;
    const proxyNote='FX IV is a DTCC trade median within the tenor bucket (35–65 absolute forward delta, unadjusted). Expiries can differ. It measures near-ATM vol only. No skew or risk reversal is inferred from this ATM bucket. See FX smile & events for matched wings.';
    let stopClock=()=>{};
    function watchEvents(events,now){
      // Recheck on foregrounding too. Mobile browsers suspend timers in hidden tabs.
      const next=Math.min(...events.map(x=>Date.parse(x.cutoff_utc)).filter(t=>t>now));
      if(!valid(next)||next-now>8*86400000)return;
      const check=()=>{
        if(!alive()||!root.isConnected||state.view!=='options')stopClock();
        else if(Date.now()>=next)paint();
      };
      const timer=window.setTimeout(check,next-now+25);
      document.addEventListener('visibilitychange',check);
      stopClock=()=>{
        window.clearTimeout(timer);document.removeEventListener('visibilitychange',check);stopClock=()=>{};
      };
    }
    function options(){
      const d=idx.fx_options,c=idx.brief?.dtcc_compare,stamp=d?.report_date,now=Date.now(),day=86400000;
      const validDay=s=>/^\d{4}-\d\d-\d\d$/.test(s)&&valid(Date.parse(s))&&new Date(s).toISOString().slice(0,10)===s;
      const head='<h2>FX smile &amp; events</h2>';
      if(!d||!c||!validDay(stamp)||stamp!==c.report_date||d.due_date!==c.due_date||
        !validDay(d.due_date)||stamp>d.due_date||d.due_date>idx.as_of||Date.parse(d.due_date)+day>now||
        ![d.events,d.smile,d.moves].every(Array.isArray))
        return head+empty('No verified DTCC option report available for this edition.');
      const lag=window.MacroDeskLagLabel?.(stamp,'FX');
      let body=head+note('DTCC · UTC report '+e(stamp)+(lag?' · '+lag:'')+
        (stamp<d.due_date?' · '+tag('Report lag · due '+d.due_date,true):'')+
        ' · '+num(d.week_days,0)+'/5 reports this window · '+num(d.history_days,0)+' checked in two years. US-reported premiums only.');
      if(stamp<d.due_date)return body+empty('Awaiting the due report. Estimates withheld.');
      if(!d.week_days)return body+empty('Wing history pending or incomplete. No estimate from legacy ATM-only samples.');
      const count=x=>Number.isSafeInteger(x)&&x>=0;
      const checked=(r,move)=>{
        if(!assets.has(r?.symbol)||assets.get(r.symbol).stale||r.date!==stamp||!groupMatch(r.symbol)||
           !['forward','spot'].includes(r.basis)||typeof r.ndo!=='boolean')return [];
        const detail={...r};
        if(move){
          const events=d.events.filter(x=>r.events?.includes(x.name));
          if(!events.length||events.length!==r.events.length||d.calendar!=='verified'||
             events.some(x=>!validDay(x.date)||x.date<=stamp||Date.parse(x.date)>Date.parse(stamp)+7*day||
             !valid(Date.parse(x.cutoff_utc))||Date.parse(x.cutoff_utc)<=now))detail.state='elapsed';
          if(detail.state==='ok'&&(![r.week_n,r.month_n].every(n=>count(n)&&n>=3)||
            !(r.week_min>=3&&r.week_min<=r.week_max&&r.week_max<=10&&r.month_min>=20&&
              r.month_min<=r.month_max&&r.month_max<=40&&r.value>=0)||
            events.some(x=>Date.parse(stamp)+r.week_min*day<=Date.parse(x.date))))return [];
        }else{
          if(!Object.hasOwn(TENORS,r.tenor)||!['rr','bf'].includes(r.metric)||!validDay(r.start)||r.start>stamp||
             Date.parse(stamp)-Date.parse(r.start)>6*day||!count(r.n)||![r.n_call,r.n_put].every(n=>count(n)&&n>=r.n)||
             (r.metric==='bf'&&(!count(r.n_atm)||r.n_atm<r.n)))return [];
          if(r.n<3)detail.state='thin';
        }
        if(detail.state==='ok'&&(!valid(r.value)||!count(r.prior_n)||r.prior_n<1||
           !(r.prior_n>=20?valid(r.p)&&r.p>=0&&r.p<=100:r.p===null&&valid(r.change))))return [];
        if(detail.state!=='ok')Object.assign(detail,{value:null,p:null,change:null});
        return [detail];
      };
      const rows=(list,move)=>list.flatMap(r=>checked(r,move)).sort((a,b)=>
        Number(b.state==='ok')-Number(a.state==='ok')||a.symbol.localeCompare(b.symbol)||(a.tenor||0)-(b.tenor||0));
      const states={elapsed:'Event window closed',thin:'Too few prints',history:'No comparison',
        negative:'No positive excess',inverted:'Negative forward variance'};
      const asset=descriptor('symbol','Pair',(v,r)=>button('asset',e(v),'data-symbol="'+e(v)+'" data-fx-tenor="'+(r.tenor||5)+'"')+
        sub((r.ndo?'NDO':'Vanilla')+' · '+(r.basis==='forward'?'Fwd':'F = spot')));
      const estimate=move=>descriptor('value',move?'Excess 1σ':'Vol pts',(v,r)=>{
        const support=move?num(r.week_n,0)+'/'+num(r.month_n,0)+' W/M':num(r.n,0);
        const value=move?v>0&&v<.005?'&lt;0.01%':percent(v,2):signed(v);
        return (valid(v)?value:sub(e(states[r.state]||'Unavailable')))+sub('n '+support);
      },undefined,{percentile:r=>r.p});
      const ranks=[descriptor('p','Rank',(v,r)=>(valid(v)?'p'+num(v,1):'—')+sub('Prior n '+num(r.prior_n,0))),
        descriptor('change','Δ 1W',v=>signed(v))];
      body+=groups()+'<h3>Event window · 1W vs 1M</h3>';
      if(d.calendar!=='verified')body+=empty('Event calendar unavailable for this window.');
      else if(!d.events.length)body+=note('No scheduled FOMC, US CPI, BoJ or ECB event in the next seven days from this report.');
      else{
        watchEvents(d.events,now);
        const expiry=(r,l)=>r[l+'_n']?num(r[l+'_n'],0)+sub(r[l+'_min']===r[l+'_max']?
          num(r[l+'_min'],0)+'d':num(r[l+'_min'],0)+'–'+num(r[l+'_max'],0)+'d'):'—';
        const events=d.events.map(x=>e(x.name)+' '+e(x.date)+(x.timing==='date_only'?' · date only':'')+
          (Date.parse(x.cutoff_utc)<=now?' · window closed':'')).join(' &nbsp; / &nbsp; ');
        body+=note(events)+note('Combined excess volatility for the named events on each pair, in % of spot. This is a one-standard-deviation move. The 1W change is in percentage points.')+
          table('event_move','Event moves · '+stamp,[asset,estimate(true),descriptor('events','Catalysts',e,r=>r.events.join(' + ')),
            ...ranks,...['week','month'].map((l,i)=>descriptor(l+'_n',(i?'1M':'1W')+' n · DTE',(_,r)=>expiry(r,l)))],rows(d.moves,true));
      }
      body+='<h3>25Δ smile · five weekdays</h3>'+note('RR is base-call minus base-put IV. Smile BF is their average less near-ATM IV. Both are in annual vol points. F = spot rows assume zero forward points.')+
        table('smile','Matched 25Δ proxies · '+stamp,[asset,descriptor('tenor','Term',v=>TENORS[v]),
          descriptor('metric','Metric',v=>v==='rr'?'RR25':'BF25'),estimate(false),...ranks,
          descriptor('n','Matched n',(v,r)=>num(v,0)+sub(num(r.n_call,0)+' C / '+num(r.n_put,0)+' P'+(r.metric==='bf'?' / '+num(r.n_atm,0)+' ATM':''))),
          descriptor('start','Sample',(_,r)=>e(r.start)+(r.start===stamp?'':sub('to '+e(stamp))))],rows(d.smile,false));
      return body+'<details class="vd-method"><summary>Sample, comparison and expiry rules</summary>'+
        note('Black-76 · ACT/365 · unit discount factor · unadjusted forward delta. Prior same-day forward points or hourly spot, kept separate. Asynchronous prints, rounded amounts and the spot fallback can distort skew. Estimates from trades only.')+
        note('Use 20–30 absolute delta wings and a 40–60 centre. Match daily medians by expiry, instrument type and forward treatment. Each group has the weight of its thinnest leg. Require at least three matched sets and a match on the report date. BF uses the arithmetic smile convention.')+
        note('Event moves use at least three 35–65 delta prints on each tenor in one report. For each expiry pair, solve σ²T = bT + J². Median J² and b are weighted by the product of print counts. Report √J² only for nonnegative excess and baseline. Expiry must follow all named events. Date-only decisions drop at local midnight. Later catalysts can raise the baseline.')+
        note('Ranks need 20 earlier matched observations within two years. Smile ranks use non-overlapping weeks. Event ranks compare signed excess variance on all eligible earlier days, including non-event days. With fewer observations, only an exact one-week change permits a reading. Missing values stay blank.')+'</details>';
    }
    function sampleGuide(){
      const c=idx.brief?.dtcc_compare;
      if(!c)return '';
      const late=c.due_date!==c.report_date, deskLag=window.MacroDeskLagLabel?.(idx.as_of,'FX');
      return note('DTCC · '+(c.report_date?'UTC report '+e(c.report_date)+' vs '+e(c.prior_date):'No verified recent report')+
        (late?' · '+tag('Report lag · due '+c.due_date,true):'')+(deskLag?' · Desk date '+deskLag:'')+'. '+
        (c.report_date?num(c.matched,0)+' FX pair-tenors with a comparable week. ':'')+
        'The status describes this report. An older mark may still be visible.')+
        '<details class="vd-method"><summary>Print mix and weekly comparison</summary>'+
        note('DTE is the median calendar life at execution. MAD is median absolute deviation in annual vol points. Fwd is the share with prior forward observations. Three prints are required for a mark. Thin Asian NDO samples can pool across reports.')+
        note('The weekly move compares single-day samples exactly seven days apart. Match calendar DTE, NDO status, forward or spot basis, side and five-point absolute unadjusted forward-delta band. Take the median of within-group IV median changes, weighted by the smaller print count. The sum of weights is comparable n. Below three, on stale marks or without verified inputs there is no move.')+'</details>';
    }
    function printMix(symbol,tenor,expand=false){
      const x=assets.get(symbol)?.dtcc_samples?.[tenor],c=idx.brief?.dtcc_compare;
      if(!x||!c)return '';
      if(x.state==='unsupported')return sub(tag('Unsupported spot route',true));
      const state={unverified:'Report or spot unverified',none:'No eligible trade',thin:'Insufficient prints · '+num(x.n,0)+'/3',
        pooled:'NDO pool · '+num(x.n,0)+' on report',observed:'Single report'};
      const last=dtccPrint(symbol,tenor);
      const share=x.sample?.forward_share;
      let out=(valid(share)&&share<=.5?sub(tag('Priced off spot, check a quote',true)):'')+(x.stale?sub(tag('Stale IV',true)):last&&last<c.report_date?sub(tag('Earlier mark',true)):'')+
        '<small class="vd-activity">'+e(state[x.state]||'Unknown')+(c.report_date?' · '+e(c.report_date):'')+'</small>';
      const a=x.sample,b=x.reference;
      const statsLine=q=>num(q.dte,Number.isInteger(q.dte)?0:1)+'d DTE · '+rate(q.forward_share,0)+' fwd · MAD '+num(q.mad,2);
      const detail=q=>sub(e(q.date)+' · '+num(q.n,0)+' prints · '+statsLine(q))+
        sub('Expiry '+e(q.expiry_min)+(q.expiry_min===q.expiry_max?'':' to '+e(q.expiry_max)))+
        sub('Pool '+e(q.dates.join(', ')));
      const validWeek=x.state==='observed'&&!x.stale&&!assets.get(symbol).stale&&a&&b&&x.matched>=3&&
        a.dates.length===1&&b.dates.length===1&&x.matched<=Math.min(a.n,b.n)&&valid(x.move)&&
        a.date===c.report_date&&b.date===c.prior_date&&Date.parse(a.date)-Date.parse(b.date)===604800000;
      if(validWeek)out+=sub('1W '+signed(x.move)+' vol pts · n '+num(x.matched,0))+sub(e(c.report_date)+' vs '+e(c.prior_date));
      else if(a)out+=sub('1W unavailable'+(valid(x.matched)?' · comparable n '+num(x.matched,0):''));
      if(!a&&!valid(x.n)&&!valid(x.prior_n))return out;
      const counts=c.report_date?sub('Daily prints · '+e(c.report_date)+' '+num(x.n,0)+' vs '+e(c.prior_date)+' '+num(x.prior_n,0)):'';
      return out+'<details class="vd-mix"'+(expand?' open':'')+'><summary>'+(a?statsLine(a):'Report counts')+'</summary>'+
        counts+(a?detail(a)+(b?detail(b):sub('Prior-week mix unavailable')):'')+'</details>';
    }
    // Only daily Cboe series use the XNYS clock. DTCC is last-print data.
    function ivLag(symbol,tenor,date,status) {
      const spec=(idx.cboe||[]).find(x=>x.symbol===symbol&&Number(x.session_tenor)===Number(tenor));
      if(!spec)return '';
      const stamp=date||spec.last_date;
      if(!stamp)return '';
      const lag=window.MacroDeskLagLabel?.(stamp,'XNYS');
      if(lag)return sub('IV '+lag);
      return (status||spec.status)==='stale'?sub(tag('Stale IV',true)):'';
    }
    const measuredDate=x=>Number.isInteger(x)?new Date(x*86400000).toISOString().slice(0,10):typeof x==='string'?x:null;
    function outcomeControls(){return controls(assetSelect(),tenorControl(),markControl(),lookControl());}
    function outcomes(a){
      const t=a.tenors?.[state.tenor],unit=uv(a.symbol,a);
      if(!t)return outcomeControls()+empty('This asset has no published observations for this tenor.');
      const historyCoverage = window.MacroDeskFxCoverage?.(assets.get(a.symbol));
      const provisional=state.mark==='provisional',rec=provisional?t.provisional:t.current,dist=(provisional?t.provisional_percentiles:t.percentiles)||{},iv=t.iv_info||{},hits=t.hits||{};
      const rows=Object.entries(otherFields).map(([k,label])=>({k,label,value:rec?.[k]??null,p:dist[k]?.[state.look]?.p??null,n:dist[k]?.[state.look]?.n??null,first:dist[k]?.[state.look]?.first,last:dist[k]?.[state.look]?.last}));
      let result=outcomeControls()+'<h2>'+e(a.symbol)+' · '+e(TENORS[state.tenor])+'</h2>'+note(e(a.source||'Source unavailable')+' · '+e(a.fixing||'Fixing unavailable')+(assets.get(a.symbol)?.reason?' · '+e(assets.get(a.symbol).reason):'')+' · latest observation '+e(a.date||'—')+fixingLabel(a.date,a.symbol)+(window.MacroDeskLagLabel?.(a.date,a.symbol)?' · '+window.MacroDeskLagLabel(a.date,a.symbol):'')+(a.stale?' · '+tag('Stale',true):''));
      if(historyCoverage) result+=note(e(historyCoverage));
      result+=rec?stats([['Window',e(rec.start||'—')+' to '+e(rec.end||'—')],['Status',tag(provisional?'Provisional':'Completed',provisional)],['Range data',e(assets.get(a.symbol)?.range_source||'High/low unavailable')],['IV mark',e(rec.iv_date||'—')+ivLag(a.symbol,state.tenor,rec.iv_date,iv.status)]]) :empty('No in-progress observation is available for this tenor.');
      if(rec&&provisional)result+=note('Provisional as of '+e(rec.observed_at||rec.end||'—')+' · '+e(rec.source||'source unavailable')+'. Ranks use completed historical windows.');
      if(rec)result+=table('dist','Outcome distribution · '+eraLabel[state.look], [descriptor('label','Measure',e),descriptor('value','Latest',(x,r)=>valueFmt(x,r.k,unit)),descriptor('p','Percentile',x=>num(x,1)),descriptor('n','History n',x=>num(x,0)),descriptor('first','History from',x=>e(x||'—')),descriptor('last','History through',x=>e(x||'—'))],rows);
      const tradeDate=iv.provider==='DTCC CFTC FX cumulative'?(iv.history_end||iv.date):null;
      result+='<h3>Implied coverage</h3>'+stats([['Source',e(iv.provider||'—')],['Mark date',e(iv.date||'—')+ivLag(a.symbol,state.tenor,iv.date,iv.status)],['Available date',e(iv.available_date||'—')],['Prints in mark',num(iv.n,0)],['History n',num(iv.history_n,0)],['History from',e(iv.history_start||'—')],['History through',e(iv.history_end||'—')]])+note(e(tradeDate?printLabel(tradeDate):iv.status||'No implied history')+(assets.get(a.symbol)?.asset_class==='fx'?' · FX reference window: 2Y history.':''));
      if(assets.get(a.symbol)?.asset_class==='fx')result+=sampleGuide()+printMix(a.symbol,state.tenor,true);
      if(tradeDate){
        const f=iv.n_forward,n=iv.n;
        result+=note(proxyNote+' Black-76 uses the latest completed hourly spot, up to two hours old. '+(valid(f)&&valid(n)?num(f,0)+' of '+num(n,0)+' prints used same-day forward points from nearby maturities at or before execution. '+num(Math.max(0,n-f),0)+' used the hourly spot as forward.':'Forward provenance count unavailable.')+' Unit discount factor.'+(valid(iv.pool_sessions)?' Pool of '+num(iv.pool_sessions,0)+' report sessions.':'')+(valid(iv.n_ndo)?' '+num(iv.n_ndo,0)+' NDO prints.':''));
      }
      const fixed=hits.basis==='FIXED';
      const hitRows=Object.entries(hitNames).map(([key,label])=>({key,label:fixed&&key==='terminal'?'Absolute move > fixed threshold':label,...Object.fromEntries(['full','2Y','1Y'].map(k=>[k,hits.cohorts?.[k]?.[key]||null]))}));
      const hitCols=[descriptor('label','Outcome',e),...['full','2Y','1Y'].map(k=>descriptor(k,eraLabel[k],h=>!h?'—':rate(h.p)+sub(num(h.hits,0)+' hits · n '+num(h.n,0)+' / n_eff '+num(h.neff,1)),r=>r[k],{sort:r=>r[k]?.p,weak:r=>!valid(r[k]?.neff)||r[k].neff<8}))];
      const touchEnd=t.evolving?.full?.touch_either?.end||(!valid(t.current?.range)?t.percentiles?.range?.full?.last:t.current?.end);
      const touchLag=window.MacroDeskLagLabel?.(touchEnd,a.symbol);
      result+='<h3>Historical hits '+tag(hits.basis||'Unavailable')+'</h3>'+note((fixed?'No eligible IV. Fixed terminal threshold ':'Breakeven ')+sizeFmt(hits.breakeven,unit)+' · 1× barrier '+sizeFmt(hits.sigma_move,unit)+(hits.iv_date?' · IV date '+e(hits.iv_date)+ivLag(a.symbol,state.tenor,hits.iv_date,iv.status):'')+'. '+(touchEnd?'Touches use observed extremes through '+e(touchEnd)+(touchLag?' · '+touchLag:'')+'.':'No completed touch windows.')+' Muted cells have n_eff below 8 or unavailable.')+table('hits','Completed observations at today’s thresholds',hitCols,hitRows);
      return result;
    }
    async function unpackChart(doc){
      if(!doc?.data)return [];
      if(doc.codec!=='gzip+base64+json'||typeof DecompressionStream==='undefined')throw Error('Chart decompression is unavailable.');
      const bytes=Uint8Array.from(atob(doc.data),c=>c.charCodeAt(0));
      const stream=new Response(bytes).body.pipeThrough(new DecompressionStream('gzip'));
      const rows=await new Response(stream).json();return rows.map(r=>Object.fromEntries(doc.columns.map((k,i)=>[k,r[i]])));
    }
    function plot(title,months,series,unit){
      const values=series.flatMap(t=>t.values.filter(valid).concat(valid(t.baseline)?[t.baseline]:[]));
      if(!values.length)return '';
      const serial=m=>Math.floor(m/100)*12+m%100,month=m=>String(m).slice(0,4)+'-'+String(m).slice(4),max=Math.max(...values)*1.05||1;
      const W=390,H=132,L=48,R=8,T=8,B=23,x=i=>L+(W-L-R)*(serial(months[i])-serial(months[0]))/Math.max(1,serial(months.at(-1))-serial(months[0])),y=v=>T+(H-T-B)*(1-v/max);
      const lines=series.map((s,j)=>{
        let segments=[],line='';s.values.forEach((v,i)=>{if((i&&serial(months[i])-serial(months[i-1])>1)||!valid(v)){if(line)segments.push(line);line='';}if(valid(v))line+=(line?' L':'M')+x(i).toFixed(2)+' '+y(v).toFixed(2);});if(line)segments.push(line);
        return '<g class="vd-line vd-line-'+j+'">'+(valid(s.baseline)?'<path class="vd-baseline" d="M'+L+' '+y(s.baseline)+' H'+(W-R)+'"/>':'')+segments.map(p=>p.includes('L')?'<path d="'+p+'"/>':'<circle cx="'+p.slice(1).split(' ')[0]+'" cy="'+p.split(' ')[1]+'" r="2"/>').join('')+'</g>';}).join('');
      return '<figure class="vd-plot"><figcaption>'+e(title)+'</figcaption><svg viewBox="0 0 '+W+' '+H+'" role="img" aria-label="'+e(title)+' '+e(month(months[0]))+' to '+e(month(months.at(-1)))+'">'+[0,.5,1].map(q=>'<line x1="'+L+'" x2="'+(W-R)+'" y1="'+y(max*q)+'" y2="'+y(max*q)+'"/><text x="'+(L-3)+'" y="'+(y(max*q)+3)+'" text-anchor="end">'+e(sizeFmt(max*q,unit))+'</text>').join('')+lines+'<text x="'+L+'" y="'+(H-3)+'">'+month(months[0])+'</text><text x="'+(W-R)+'" y="'+(H-3)+'" text-anchor="end">'+month(months.at(-1))+'</text></svg><div class="vd-legend">'+series.map((s,j)=>'<span class="vd-line-'+j+'">'+e(s.label)+(valid(s.baseline)?' · full '+sizeFmt(s.baseline,unit):'')+'</span>').join('')+'</div></figure>';
    }
    async function chartPanel(a,t){
      const all=await unpackChart(a.chart),rows=all.filter(x=>+x.tenor===+t),m=rows.map(x=>x.month),f=a.tenors[t]?.evolving?.full||{};
      if(!m.length)return empty('Monthly chart history unavailable.');
      const series=['range','terminal_abs'].map(k=>({label:evNames[k],values:rows.map(x=>x[k]),baseline:f[k]?.value}));
      const charts=plot('Trailing 12M entry medians',m,series,a.unit)+plot('Annual implied volatility',m,[{label:'IV at the monthly valuation',values:rows.map(x=>x.iv)}],a.unit);
      return '<div class="vd-plots">'+charts+'</div>'+note('Dashed lines are full-history medians. The IV chart uses its own annualised scale.')+'<details data-disclosure="chart-values"><summary>Monthly values</summary>'+table('chart','Monthly trailing 12M', [descriptor('month','Month',x=>e(String(x).slice(0,4)+'-'+String(x).slice(4))),descriptor('range','Median range',x=>sizeFmt(x,a.unit)),descriptor('terminal_abs','Median move',x=>sizeFmt(x,a.unit)),descriptor('nr','Range n',x=>num(x,0)),descriptor('nt','Move n',x=>num(x,0)),descriptor('iv','Annual IV',x=>sizeFmt(x,a.unit)),descriptor('iv_date','IV date',x=>e(measuredDate(x)||'—'))],rows)+'</details>';
    }
    function preferences(){
      const labels=Object.fromEntries(ORDER.map(k=>[k,METRICS[k.replace('_p','')]+(k.endsWith('_p')?' %ile':k==='range'?' % / bp':'')]));
      return '<div class="vd-options"><fieldset><legend>Shading</legend>'+[['cells','Each cell'],['row','Whole row'],['off','Off']].map(([k,l])=>'<label><input type="radio" data-field="colour" name="vd-colour" value="'+k+'"'+(state.colour===k?' checked':'')+'>'+l+'</label>').join('')+'</fieldset>'+(state.colour==='row'?select('shade','Row colour by',Object.entries(METRICS)):'')+
        '<details data-disclosure="columns"><summary>Column order</summary><div class="vd-order">'+state.column.map((k,i)=>'<div><span>'+e(labels[k])+'</span>'+button('left','←','data-col="'+k+'" aria-label="Move '+e(labels[k])+' left"'+(!i?' disabled':''))+button('right','→','data-col="'+k+'" aria-label="Move '+e(labels[k])+' right"'+(i===state.column.length-1?' disabled':''))+'</div>').join('')+'</div>'+button('resetcols','Restore default')+'</details></div>';
    }
    function snapshot(d){
      const scope=state.view==='cross',hist=d.histories.indexOf(state.look),ix=k=>d.fields.indexOf(FIELDS[k]);
      const rows=d.rows.filter(r=>r.mark===state.mark).filter(r=>{const cls=assets.get(r.symbol)?.asset_class;return scope?cls!=='fx':(['fx','metals'].includes(cls)&&groupMatch(r.symbol));});
      const p=(r,k)=>r.ranks?.[hist]?.[ix(k)];
      const columns=[assetCol(),...state.column.map(col=>{
        const ranked=col.endsWith('_p'),k=col.replace('_p',''),label=METRICS[k]+(ranked?' %ile':k==='range'?' % / bp':'');
        return descriptor(col,label,(x,r)=>{const z=ranked?num(x,1):valueFmt(x,FIELDS[k],uv(r.symbol));
          const lag=['ratio','iv','ivrv'].includes(k)?ivLag(r.symbol,state.tenor,r.iv_date,r.iv_status):'';
          if(ranked&&!valid(x)&&valid(r.values?.[ix(k)])&&r.counts?.[hist]?.[ix(k)]===0)
            return z+sub('No eligible history')+lag;
          if(!ranked&&k==='iv'){
            const last=dtccPrint(r.symbol,state.tenor);
            const sample=printMix(r.symbol,state.tenor);
            if(last){
              const used=valid(x)&&r.iv_date&&r.iv_date!==last?' · mark used '+r.iv_date:'';
              return z+sub((valid(x)&&valid(r.iv_n)?num(r.iv_n,0)+' prints · '+(r.iv_n<5?'thin, check a quote · ':''):'')+e(printLabel(last)+used))+sample;
            }
            if(sample)return z+sample;
            if(valid(x))return z+sub((valid(r.iv_n)?num(r.iv_n,0)+' prints · '+(r.iv_n<5?'thin, check a quote · ':''):'')+e(r.iv_date||'—'))+lag;
          }
          if(ranked&&k==='iv'&&valid(x))return z+sub('n '+num(r.counts?.[hist]?.[ix('iv')],0)+' · from '+e(r.firsts?.[hist]?.[ix('iv')]||'—'))+lag;
          return z+(valid(x)||k==='iv'&&!ranked?lag:'');},
        r=>ranked?p(r,k):r.values?.[ix(k)],{percentile:r=>p(r,k),tip:r=>{
          const rank='Percentile '+num(p(r,k),1)+' · n '+num(r.counts?.[hist]?.[ix(k)],0)+' · from '+(r.firsts?.[hist]?.[ix(k)]||'—');
          if(k==='ratio'){const iv=r.values?.[ix('iv')],st=valid(iv)?iv*Math.sqrt(Number(state.tenor)/252)*Math.sqrt(2/Math.PI):null;return 'ATM straddle at current IV ≈ '+sizeFmt(st,uv(r.symbol))+' ÷ range over the last '+e(state.tenor)+' sessions · about 0.5 is fair (the expected range of a driftless path is twice the straddle cost); lower = gamma cheap vs delivered travel · range ÷ entry-implied range '+valueFmt(r.ratio_now,'ratio',uv(r.symbol))+' · '+rank;}
          return (k==='iv'?'IV mark '+(r.iv_date||'—')+' · history begins '+(r.iv_first||'—')+' · ':'')+rank;}});
      })];
      const s=scope?'Cross-asset snapshot':'FX & metals snapshot';
      return controls(tenorControl(),lookControl(),markControl())+(scope?'':groups())+preferences()+'<div class="vd-title"><h2>'+s+'</h2><span>'+num(rows.length,0)+' instruments</span></div>'+note('Ratio = estimated ATM straddle cost at current IV (IV·√(T/252)·0.8) ÷ high-low range over the same tenor just past. The driftless ratio of expected cost to expected range is about 0.5. RV is annualised close-to-close RMS. IV/RV uses current IV. '+(scope?'IV uses Cboe option-strip indices. ':proxyNote+' ')+(state.mark==='provisional'?'Provisional marks use the latest observed partial session. ':'')+'Green marks lower historical percentiles and red marks higher ones. Tap an instrument for dates, both ratio bases and hit rates.')+(scope?'':sampleGuide())+table(scope?'cross':'snap',s,columns,rows,p);
    }
    const scopeControl=filters=>select('scope','Universe',[['all','All assets'],['fx','FX & metals'],['cross','Cross-asset']],filters);
    function inScope(symbol,filters){
      const c=assets.get(symbol)?.asset_class;
      return filters.scope==='all'||(filters.scope==='cross'?c!=='fx':
        ['fx','metals'].includes(c)&&groupMatch(symbol,filters.groups));
    }
    const scoped=r=>inScope(r.symbol,state);
    function term(d){
      const hi=d.histories.indexOf(state.look),rs=d.rows.filter(scoped),names={short:'Short-dated',gamma:'Gamma',vega:'Vega'};
      const cols=[assetCol()];d.tenors.forEach((t,i)=>{['IV','RV','IV/RV'].forEach((name,j)=>{
        const val=r=>r.levels?.[i]?.[j],p=r=>r.levels?.[i]?.[5]?.[hi]?.[j];
        cols.push(descriptor(t+'_'+j,TENORS[t]+' '+name,(v,r)=>{
          const last=j===0&&dtccPrint(r.symbol,t);
          return valueFmt(v,j===2?'iv_rv':'rv',uv(r.symbol))+sub('p '+num(p(r),1))+(last?sub(e(printLabel(last))):'')+
            (j===1?'':ivLag(r.symbol,t,r.levels?.[i]?.[3]))+(j===0?printMix(r.symbol,t):'');
        },val,{percentile:p,tip:r=>'IV date '+(r.levels[i][3]||'—')+' · RV through '+(r.levels[i][4]||'—')}));
      });});
      const hasCloseSlopes=d.rv_basis==='classic_rv',slopes=[];
      for(const r of rs)for(const [short,long,metric,value,date,ps] of r.slopes){
        if(metric==='rv'&&!hasCloseSlopes)continue;
        slopes.push({symbol:r.symbol,short,structure:TENORS[short]+' − '+TENORS[long],metric:metric.toUpperCase(),value,date,p:ps[hi]});
      }
      let content=controls(scopeControl(),lookControl())+(state.scope==='fx'?groups():'')+'<h2>'+names[d.group]+' term structure</h2>'+note((state.scope==='cross'?'':proxyNote+' ')+'Levels use each tenor’s latest eligible mark. Slopes use the latest common observation date, which can be earlier.')+(state.scope==='cross'?'':sampleGuide())+table('term_'+d.group,'Annual IV, close-to-close RV and IV/RV · own historical percentile',cols,rs)+'<h3>Short minus long slopes</h3>'+(hasCloseSlopes?'':note('Awaiting close-to-close RV slopes in the next publication.'))+table('slope_'+d.group,'Matched-date annual volatility slopes',[assetCol(),descriptor('structure','Tenors',e),descriptor('metric','Measure',e),descriptor('value','Slope',(x,r)=>valid(x)?num(x,2)+(uv(r.symbol)==='bp'?' bp':' vol pts'):'—',undefined,{percentile:r=>r.p}),descriptor('p','Slope %ile',x=>num(x,1),undefined,{percentile:r=>r.p}),descriptor('date','Through',(x,r)=>e(x||'—')+(r.metric==='IV'?ivLag(r.symbol,r.short,x):''))],slopes);
      if(d.group==='short'){
        const nine=(idx.cboe||[]).find(x=>x.index==='VIX9D');if(nine)content+='<h3>Native short-date IV</h3>'+stats([['Index','VIX9D'],['Underlying',e(nine.symbol||'SPX')],['Calendar tenor',e(nine.calendar_days)+' days'],['Annual IV',percent(nine.last_iv,2)],['Mark date',e(nine.last_date||'—')+ivLag(nine.symbol,null,nine.last_date,nine.status)],['Full percentile',num(nine.last_percentile,1)]])+note('SPX 9-calendar-day option index. Its native tenor is shown separately from the 5- and 10-session buckets.');
      }
      return content;
    }
    function swaps(d){
      const rows=d.rows.filter(scoped),cols=[assetCol(),descriptor('mean_variance_pnl','Mean sold variance',(x,r)=>valid(x)?num(x,2)+(uv(r.symbol)==='bp'?' bp²':' vol-pt²'):'—'),descriptor('positive_rate','Positive',x=>rate(x),undefined,{weak:r=>!valid(r.positive_neff)||r.positive_neff<8}),descriptor('n','Expiries',x=>num(x,0)),descriptor('positive_hits','Positive n',x=>num(x,0)),descriptor('positive_neff','Positive n_eff',x=>num(x,1)),...['first_entry','last_entry','last_expiry','iv_first','iv_last'].map((k,i)=>descriptor(k,['First entry','Last entry','Last expiry','First IV','Last IV'][i],x=>e(x||'—')))];
      return controls(tenorControl(),scopeControl())+(state.scope==='fx'?groups():'')+'<h2>Vol-swap signals</h2>'+note('Historical mean of sold entry IV² less subsequent terminal outcome RV². FX uses the available 2Y IV history. The squared terminal-move estimator scales the squared return by π/2. Under zero-drift Gaussian returns at fair IV, the seller can win more than half the time and still have negative mean proxy P&L. A conventional variance swap settles on accrued daily variance. Each row gives the vintage dates and matured sample.')+table('swaps','Sold variance outcomes',cols,rows);
    }
    function evControls(){const spans=+state.tenor<=21?['2Y','1Y','6M','3M']:['2Y','1Y'];if(!spans.includes(state.evSpan))state.evSpan='1Y';return controls(select('evUniverse','Scope',[['all','Global'],['asset','One instrument']]),...(state.evUniverse==='asset'?[assetSelect()]:[]),tenorControl(),select('evSpan','Recent entry cohort',spans.map(x=>[x,x])),select('evMetric','Measure',Object.entries(evNames)));}
    function evDisplay(v,metric,u){return ['range','terminal_abs'].includes(metric)?sizeFmt(v,u):rate(v);}
    function evDelta(v,metric,u){return ['range','terminal_abs'].includes(metric)?sizeFmt(v,u):valid(v)?signed(v*100)+' pp':'—';}
    function ranks(d){
      const m=state.evMetric,isSize=['range','terminal_abs'].includes(m),rows=d.rows.filter(r=>r.metric===m);
      const cols=[assetCol(),descriptor('full','Full',(v,r)=>evDisplay(v,m,uv(r.symbol))),descriptor('recent',state.evSpan,(v,r)=>evDisplay(v,m,uv(r.symbol))),descriptor('delta','Change',(v,r)=>evDelta(v,m,uv(r.symbol))),...(isSize?[descriptor('change_pct','Relative Δ',x=>percent(x,1))]:[]),descriptor('lo','95% low',(v,r)=>evDelta(v,m,uv(r.symbol))),descriptor('hi','95% high',(v,r)=>evDelta(v,m,uv(r.symbol))),descriptor('sig','Significant',x=>x==null?'—':x?'Yes':'No'),descriptor('n','n',x=>num(x,0)),descriptor('neff','n_eff',x=>num(x,1)),descriptor('end','Through',x=>e(x||'—')),descriptor('reading','Reading',e)];
      const section=(k,label,r)=>'<h3>'+label+'</h3>'+table('ev_'+k,label+' · '+evNames[m],cols,r);
      return evControls()+'<h2>Changing travel</h2>'+note('Recent matured entry cohorts versus full history. Top 30 per direction with usable block intervals and n_eff ≥ 8 in both samples. Short 6M and 3M cohorts use tenors of 1M or less. Tap a symbol for monthly history.')+section('more',isSize?'Travelling more':'Higher hit rates',rows.filter(x=>x.delta>0))+section('less',isSize?'Travelling less':'Lower hit rates',rows.filter(x=>x.delta<0));
    }
    async function assetEvolution(a){
      const c=a.tenors?.[state.tenor],m=state.evMetric,rows=Object.entries(c?.evolving||{}).map(([cohort,metrics])=>({cohort,...metrics[m]}));
      const cols=[descriptor('cohort','Entry cohort',e),descriptor('value','Value',x=>evDisplay(x,m,a.unit)),descriptor('delta','Change',x=>evDelta(x,m,a.unit)),descriptor('lo','95% low',x=>evDelta(x,m,a.unit)),descriptor('hi','95% high',x=>evDelta(x,m,a.unit)),descriptor('significant','Significant',x=>x==null?'—':x?'Yes':'No'),descriptor('n','n',x=>num(x,0)),descriptor('neff','n_eff',x=>num(x,1),undefined,{weak:r=>!valid(r.neff)||r.neff<8})];
      const full=c?.evolving?.full?.[m],usesRange=!['terminal_abs','terminal_hit'].includes(m);
      const priorRange=c?.percentiles?.range?.full?.last;
      const through=full?.n?(full.end||(usesRange&&!valid(c.current?.range)?priorRange:a.date)):null;
      const lag=window.MacroDeskLagLabel?.(through,a.symbol);
      return evControls()+'<h2>'+e(a.symbol)+' · '+evNames[m]+'</h2>'+note('Fixed threshold '+sizeFmt(c?.fixed,a.unit)+' · '+TENORS[state.tenor]+' · through '+e(through||'—')+fixingLabel(through,a.symbol)+(lag?' · '+lag:'')+(a.stale?' · '+tag('Stale',true):'')+'. Change intervals use paired circular blocks of tenor length.')+table('ev_asset',evNames[m]+' · matured windows',cols,rows)+(c?await chartPanel(a,state.tenor):'');
    }
    function panel(){return root.querySelector('.vd-content');}
    const notices=new Set();
    async function route(v){
      const version=idx.build_id;
      if(!['full','10Y','5Y','2Y','1Y'].includes(state.look))state.look='full';
      const detail=()=>read('assets/'+encodeURIComponent(state.asset)+'.json',version);
      if(v==='options')return options();
      if(v==='snapshot'||v==='cross')return snapshot(await read('snap/'+state.tenor+'.json',version));
      if(v==='signals')return swaps(await read('swap/'+state.tenor+'.json',version));
      if(['short','gamma','vega'].includes(v))return term(await read('term/'+v+'.json',version));
      if(v==='outcomes')return outcomes(await detail());
      evControls();
      if(state.evUniverse==='asset')return assetEvolution(await detail());
      return ranks(await read('ranks/'+state.tenor+'_'+state.evSpan+'.json',version));
    }
    async function paint(retry=true){
      stopClock();
      const ticket=++serial;if(!alive())return;
      for(const d of root.querySelectorAll('details[data-disclosure]')){if(d.open)notices.add(d.dataset.disclosure);else notices.delete(d.dataset.disclosure);}
      html(header()+'<div class="vd-content" aria-busy="true"><p role="status">Loading '+e(VIEWS[state.view])+'…</p></div>');
      try{const body=await route(state.view);if(!alive()||ticket!==serial)return;
        panel().innerHTML=body;panel().setAttribute('aria-busy','false');for(const d of panel().querySelectorAll('[data-disclosure]'))if(notices.has(d.dataset.disclosure))d.open=true;
      }catch(ex){if(!alive()||ticket!==serial)return;if(ex instanceof Mixed&&retry){nonce=Date.now();cache.clear();await start(false);return;}panel().setAttribute('aria-busy','false');panel().innerHTML=error(ex.message);}
    }
    // The scanner has its own filters. Only a jump changes the monitor, and
    // it always opens the completed distribution behind the selected rank.
    const scanner={kind:'all',tenor:'all',scope:'all',look:'full',groups:[]};
    const attention=window.MacroDeskAttention;
    const list=attention?.create?.('vol',alive);
    let panes,scanSerial=0;
    async function showScanner(pane,showMain){
      const version=idx.build_id,ticket=++scanSerial;
      const live=()=>alive()&&pane.isConnected&&ticket===scanSerial&&idx.build_id===version;
      pane.innerHTML=empty('Loading Vol attention…');
      try{
        const doc=await read('attention.json',version);
        if(!live())return;
        if(doc.v!==1||!doc.lookbacks)throw Error('Missing rankings');
        pane.innerHTML='<div class="vd vd-scan">'+controls(
          select('kind','Kind',[['all','All'],['Vega','Vega'],['Gamma','Gamma']],scanner),
          select('tenor','Tenor',[['all','All'],...tenors()],scanner),scopeControl(scanner),lookControl(scanner))+
          groups(scanner.groups)+note('Completed windows · Vega uses IV. Gamma compares ATM straddle cost with delivered range. A driftless path implies about 0.5. Filters apply to the top 50 in each history.')+
          '</div><div data-vol-list></div>';
        const slot=pane.querySelector('[data-vol-list]');
        async function jump({x}){
          if(!live()||pane.hidden)return;
          showMain();
          Object.assign(state,{view:'outcomes',asset:x.instrument,tenor:String(x.tenor),look:scanner.look,mark:'completed'});
          save();
          const request=paint(),expected=serial;
          await request;
          if(live()&&serial===expected&&pane.hidden)
            attention.reveal(root.querySelector('[data-table="dist"] [data-metric="'+x.metric+'"]'));
        }
        function refresh(){
          pane.querySelector('.vd-chips').hidden=scanner.scope!=='fx';
          const look=scanner.look,part=look==='full'?doc:doc.lookbacks[look];
          const source={
            built:doc.built_at,day:idx.as_of,buildKey:version+'/'+look,
            read:()=>part&&({...part,built_at:doc.built_at}),
            match:({x,pctl})=>assets.has(x.instrument)&&Object.hasOwn(TENORS,x.tenor)&&
              x.lookback===look&&valid(pctl)&&valid(x.value)&&x.value>0&&
              ['current','stale','carried'].includes(x.iv_status)&&x.iv_date<=idx.as_of&&
              Number.isFinite(Date.parse(x.stale_after))&&
              (x.kind==='Vega'&&x.metric==='iv'||x.kind==='Gamma'&&x.metric==='ratio'&&
               [5,21].includes(x.tenor)&&valid(x.straddle)&&x.straddle>0&&valid(x.range)&&x.range>0),
            filter:({x})=>(scanner.kind==='all'||scanner.kind===x.kind)&&
              (scanner.tenor==='all'||scanner.tenor===String(x.tenor))&&inScope(x.instrument,scanner),
            lag:({x,obs_date,age})=>{
              const first=x.iv_date<obs_date?x.iv_date:obs_date;
              const label=window.MacroDeskLagLabel?.(first,x.instrument);
              return label?.match(/stale by \d+ trading days?/)?.[0]||age||x.iv_status!=='current';
            },
            detail:({x})=>x.kind==='Gamma'?sizeFmt(x.straddle,x.unit)+' ATM ÷ '+sizeFmt(x.range,x.unit)+
              ' delivered · from '+x.range_start:''
          };
          list(slot,[source],jump);
        }
        pane.onchange=event=>{
          const key=event.target.dataset.field;
          if(!live()||!['kind','tenor','scope','look'].includes(key))return;
          scanner[key]=event.target.value;
          refresh();
        };
        pane.onclick=event=>{
          const b=event.target.closest('button[data-chip]');
          if(!live()||!b)return;
          scanner.groups=toggleGroup(scanner.groups,b.dataset.chip);
          for(const chip of pane.querySelectorAll('[data-chip]')){
            const key=chip.dataset.chip;
            chip.setAttribute('aria-pressed',String(key==='all'?!scanner.groups.length:scanner.groups.includes(key)));
          }
          refresh();
        };
        refresh();
      }catch{
        if(!live())return;
        pane.innerHTML=error('Vol attention is unavailable for this edition.');
        pane.querySelector('button').onclick=()=>{nonce=Date.now();cache.clear();start();};
      }
    }
    async function start(retry=true){
      const ticket=++serial;html('<h1>Vol</h1>'+empty('Loading market snapshot…'));
      try{const data=await read('vol.json',null);if(!alive()||ticket!==serial)return;
        if(!data.as_of||!data.build_id||!Array.isArray(data.universe))throw Error('Unsupported Vol snapshot.');idx=data;assets=new Map(data.universe.map(s=>[s.symbol,s]));if(!assets.has(state.asset))state.asset=assets.keys().next().value||'';
        const aimed=attention?.take?.('vol');
        // A News link asks for the market's own row in the snapshot.
        const row=aimed?.x.snapshot?.find(s=>assets.has(s));
        if(row)Object.assign(state,{view:['fx','metals'].includes(assets.get(row).asset_class)?'snapshot':'cross',groups:[]});
        if(aimed&&assets.has(aimed.x.instrument)&&Object.hasOwn(TENORS,aimed.x.tenor)){
          Object.assign(state,{view:'outcomes',asset:aimed.x.instrument,tenor:String(aimed.x.tenor),mark:'completed'});save();
        }
        if(!panes&&list)panes=attention.subtabs?.(el,{tab:'vol',mainLabel:'Vol monitor',mount:showScanner});
        else if(panes&&!panes.attention.hidden)showScanner(panes.attention,panes.showMain);
        await paint(retry);
      }catch(ex){if(alive()&&ticket===serial)html('<h1>Vol</h1>'+error('Could not load the market snapshot. Check your connection and retry.'));}
    }
    root.addEventListener('click',ev=>{
      const b=ev.target.closest('button');if(!b||!root.contains(b))return;
      if(b.dataset.view){state.view=b.dataset.view;}
      else if(b.dataset.chip){state.groups=toggleGroup(state.groups,b.dataset.chip);}
      else if(b.dataset.sort){const k=b.dataset.sort,id=b.dataset.tableId,old=state.sorts[id];state.sorts[id]={key:k,dir:old?.key===k?(old.dir==='asc'?'desc':'asc'):['symbol','label','cohort','metric','structure','reading'].includes(k)?'asc':'desc'};}
      else if(b.dataset.act==='asset'){
        if(!assets.has(b.dataset.symbol))return;state.asset=b.dataset.symbol;
        if(state.view==='options'&&Object.hasOwn(TENORS,b.dataset.fxTenor)){
          state.tenor=b.dataset.fxTenor;state.mark='completed';
        }
        if(state.view==='evolving')state.evUniverse='asset';else state.view='outcomes';
      }else if(b.dataset.act==='retry'){nonce=Date.now();cache.clear();start();return;}
      else if(b.dataset.act==='resetcols')state.column=ORDER.slice();
      else if(['left','right'].includes(b.dataset.act)){const i=state.column.indexOf(b.dataset.col),j=i+(b.dataset.act==='left'?-1:1);if(i<0||j<0||j>=state.column.length)return;[state.column[i],state.column[j]]=[state.column[j],state.column[i]];}
      else return;
      save();paint();
    });
    root.addEventListener('change',ev=>{const c=ev.target,k=c.dataset.field;if(!k||!Object.hasOwn(initial,k))return;
      let v=c.value;if(k==='asset'){const norm=s=>str(s).toUpperCase().replace(/[\s/]/g,'');v=[...assets.keys()].find(s=>[s,assetName(s),...(assets.get(s).aliases||[])].some(n=>norm(n)===norm(v)));if(!v){c.setCustomValidity('Choose an instrument from the list.');c.reportValidity();return;}c.setCustomValidity('');}
      state[k]=v;save();paint();});
    root.addEventListener('input',ev=>{if(ev.target.matches('input[type="search"]'))ev.target.setCustomValidity('');});
    return start();
  }
  window.MacroDeskVol={render};
})();
