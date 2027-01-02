/* Macro Desk Hybrid. Reads only precomputed aggregates from the data branch. */
(() => {
  'use strict';
  const BASE = 'https://raw.githubusercontent.com/mayank201181/Claudemacrotrades/hybrid-data/';
  const TENOR = {21:'1M',42:'2M',63:'3M',126:'6M',252:'1Y'};
  const SECTIONS = {evolving:'Evolving',co:'Co-Movers', cond:'Cond Prob', directional:'Directional', implied:'Implied gaps', method:'Method'};
  const stateOrder = ['down','flat','up'];
  const fmt = (n, places=1) => Number.isFinite(n) ? n.toLocaleString('en-GB',{minimumFractionDigits:places,maximumFractionDigits:places}) : '—';
  const pct = n => Number.isFinite(n) ? fmt(n)+'%' : '—';
  const ratio = (x,n) => Number.isFinite(x) && n > 0 ? x/n : null;
  const rate = (x,n) => pct(Number.isFinite(ratio(x,n)) ? 100*x/n : null);
  const points = n => Number.isFinite(n) ? (n>0?'+':'')+fmt(n)+' pp' : '—';
  const side = n => n===1 ? 'up' : n===-1 ? 'down' : '—';
  const day = n => Number.isInteger(n) ? new Date(n*86400000).toISOString().slice(0,10) : '—';
  const cache = new Map();
  let visit = 0;
  class SnapshotChanged extends Error {}

  function wilson(x,n) {
    if (!Number.isFinite(x) || !n) return [null,null];
    const z=1.959963984540054, p=x/n, k=z*z/n;
    const mid=(p+k/2)/(1+k), half=z*Math.sqrt(p*(1-p)/n+k/(4*n))/(1+k);
    return [Math.max(0,mid-half),Math.min(1,mid+half)];
  }
  async function request(file,version,nonce) {
    // Only known aggregate paths. Symbols must match a catalog key before use.
    const query=new URLSearchParams();
    if(version) query.set('v',version);
    if(nonce) query.set('r',String(nonce));
    const url=BASE+file+(query.size?'?'+query.toString():'');
    if (version && cache.has(url)) return cache.get(url);
    const task=(window.MacroDeskRead || fetch)(url,{cache:'no-cache',credentials:'omit'}).then(async r=>{
      if (!r.ok) throw Error('HTTP '+r.status);
      const data=await r.json();
      if (data.codec === 'gzip+base64+json') {
        if (typeof DecompressionStream==='undefined') throw Error('This browser needs gzip decompression support. Update Safari or Chrome.');
        const bytes=Uint8Array.from(atob(data.data),c=>c.charCodeAt(0));
        const stream=new Response(bytes).body.pipeThrough(new DecompressionStream('gzip'));
        const rows=await new Response(stream).json();
        data.rows=rows.map(row=>Object.fromEntries(data.columns.map((col,i)=>[col,row[i]])));
        delete data.data;
      }
      return data;
    });
    if (version) { if (cache.size>=10) cache.delete(cache.keys().next().value); cache.set(url,task); }
    try {return await task;} catch(err) {cache.delete(url); throw err;}
  }
  async function render(el,{esc,store,active,rpc}) {
    const odds=window.MacroDeskOdds?.load(rpc);
    const token=++visit;
    const alive=()=>token===visit && active();
    const text=x=>esc(String(x ?? ''));
    const initial={view:'evolving',evExcludeShared:'hide',rank:'lift',related:'hide',evScope:'global',evTenor:'21',evSpan:'1Y',evMetric:'excess',evAnchor:'AUDUSD',evDir:'down',evMode:'rank',evSide:'strengthening',evC1:'xvol',evC2:'xvol',evSort:'delta',evDesc:'1',atTenor:'all',atSpan:'1Y',atSignal:'all',atList:'b20',imTenor:'all',imPeriod:'full',imBasis:'spot',imShow:'ranked',imAnchor:'AUDUSD',imDir:'down',imOrder:'high',anchor:'AUDUSD',direction:'down',tenor:'63',strike:'',target:'match',method:'app',
      group:'USDCNH|up',pa:'AUDUSD',pb:'USDCNH',sa:'down',sb:'flat',period:'1'};
    let saved={};
    try {saved=JSON.parse(store('hybrid.filters.v2') || '{}') || {};} catch {}
    const state=Object.assign({},initial,...Object.keys(initial).filter(k=>typeof saved[k]==='string').map(k=>({[k]:saved[k]})));
    if (!Object.hasOwn(SECTIONS,state.view)) state.view='evolving';
    if (!['up','down'].includes(state.direction)) state.direction='down';
    if (!['app','fix'].includes(state.method)) state.method='app';
    let seq=0, nonce=0, index, assets, shard, shardKey='', visible=15, expanded='', pattern, impliedSummary, evVisible=50;
    const scenarioRows=new Map();
    const save=()=>store('hybrid.filters.v2', JSON.stringify(state));
    const options=(xs,current)=>xs.map(([value,label])=>'<option value="'+text(value)+'"'+(String(value)===String(current)?' selected':'')+'>'+text(label)+'</option>').join('');
    const select=(key,label,items)=>'<label>'+text(label)+'<select data-key="'+key+'">'+options(items,state[key])+'</select></label>';
    const search=(key,label,list)=>'<label>'+label+'<input type="search" data-key="'+key+'" list="'+list+'" value="'+text(state[key])+'" spellcheck="false" autocapitalize="characters" autocomplete="off"></label>';
    const meta=s=>'<span class="hy-meta">'+s+'</span>';
    const warn=s=>'<span class="hy-warn">'+s+'</span>';
    const metrics=pairs=>'<dl class="hy-metrics">'+pairs.map(([k,v])=>'<div><dt>'+k+'</dt><dd>'+v+'</dd></div>').join('')+'</dl>';
    const table=(caption,heads,rows)=>'<div class="hy-wrap"><table><caption>'+text(caption)+'</caption><thead><tr>'+heads.map(x=>'<th scope="col">'+x+'</th>').join('')+'</tr></thead><tbody>'+rows.map(r=>'<tr>'+r.map(x=>'<td>'+x+'</td>').join('')+'</tr>').join('')+'</tbody></table></div>';
    const symbol=s=>assets.get(s)?.name || s;
    const unit=s=>assets.get(s)?.unit || '%';
    function pairLag(date,a,b) {
      const label=window.MacroDeskLagLabel?.(date,a,b);
      return label?' · '+label:'';
    }
    const fixingLabel=(date,...symbols)=>window.MacroDeskFxCloseLabel?.(date,...symbols.map(s=>assets.get(s))) || '';
    function findAsset(input,allow) {
      const norm=x=>String(x).trim().toUpperCase().replace(/[\s/]/g,'');
      return allow.find(s=>[s,symbol(s),...(assets.get(s)?.aliases||[])].some(v=>norm(v)===norm(input)));
    }
    function inputList(id,items) {
      return '<datalist id="'+id+'">'+items.map(s=>'<option value="'+text(s)+'">'+text(symbol(s))+'</option>').join('')+'</datalist>';
    }
    function errorBox(message) {
      return '<div class="hy-error" role="status"><p>'+text(message)+'</p><button type="button" data-action="retry">Retry</button></div>';
    }
    const fraction=n=>Number.isFinite(n)?pct(n*100):'—';
    const times=n=>Number.isFinite(n)?fmt(n,2)+'×':'—';
    const pairKey=(a,b)=>[a,b].sort().join('__');
    const reasons=(a,b)=>index.related?.pairs?.[pairKey(a,b)]||[];
    const reasonText=(a,b)=>reasons(a,b).map(code=>text(index.related?.reasons?.[code]||code)+' <code>'+text(code)+'</code>').join(' · ');
    const keep=(a,b)=>state.related==='show'||!reasons(a,b).length;
    const reasonNote=(a,b)=>reasons(a,b).length ? '<span class="hy-rel-note">'+reasonText(a,b)+'</span>':'';
    function bases(r) {
      const a=ratio(r.a,r.n),b=ratio(r.c,r.n),joint=ratio(r.j,r.n);
      const independent=a===null||b===null?null:a*b;
      return {a,b,joint,independent,lift:independent>0?joint/independent:null,conditional:ratio(r.j,r.a),excess:joint===null||independent===null?null:joint-independent};
    }
    function relatedControl() {
      return meta(fmt(Object.keys(index.related?.pairs||{}).length,0)+' related pairs in universe')+'<label class="hy-switch"><input type="checkbox" data-key="related"'+(state.related==='show'?' checked':'')+'>Show related</label>';
    }
    function pages() {
      return '<nav aria-label="Hybrid views">'+Object.entries(SECTIONS).map(([key,label])=>'<button type="button" data-view="'+key+'" aria-pressed="'+(state.view===key)+'">'+label+'</button>').join('')+'</nav>';
    }
    function shell() {
      el.innerHTML='<article class="hy" aria-label="Hybrid pair analysis"><header><h1>Hybrid</h1>'+meta('Data as of '+text(index.as_of))+'</header>'+pages()+(state.view==='method'?'':'<div class="hy-filterbar">'+relatedControl()+'</div>')+'<section class="hy-body" aria-label="'+SECTIONS[state.view]+'"></section></article>';
      return el.querySelector('.hy-body');
    }
    function rating(row) {
      return bases(row)[state.rank];
    }
    function selection(s,k,key,def){
      const values=s[k].map(String);
      if(!values.includes(state[key])) state[key]=values.includes(String(def))?String(def):values[0];
      return values.indexOf(state[key]);
    }
    function criteria(s) {
      return {ti:selection(s,'tenors','tenor',63),ki:selection(s,'thresholds','strike',s.unit==='bp'?25:5),
        hi:state.view==='cond'?selection(s,'targets','target','match'):s.targets.indexOf('match')};
    }
    const directions=[['up','Up'],['down','Down']];
    function scannerControls(s) {
      return '<div class="hy-controls">'+search('anchor','Anchor','hy-assets')+
        select('direction','Anchor direction',directions)+select('tenor','Tenor',s.tenors.map(x=>[x,TENOR[x]||x+' sessions']))+
        select('strike','Anchor move',s.thresholds.map(x=>[x,fmt(x,Number.isInteger(x)?0:1)+' '+s.unit]))+
        (state.view==='cond'?select('target','Candidate target HR',s.targets.map(x=>[x,x==='match'?'Match anchor':pct(100*x)])):'')+
        select('rank','Rank by',[['lift','Lift'],['conditional','Conditional HR'],['joint','Joint HR']])+select('method','Inference',[['app','App method · Wilson'],['fix','With fixes · block CI']])+'</div>'+inputList('hy-assets',[...assets.keys()]);
    }
    function interval(r,conditional) {
      const bounds=state.method==='app' ? wilson(r.j,conditional?r.a:r.n) : conditional?[r.clo,r.chi]:[r.jlo,r.jhi];
      return bounds.every(Number.isFinite)?fmt(100*bounds[0])+'–'+fmt(100*bounds[1])+'%':'—';
    }
    function subsetRate(r,kind) {
      const [count,n,minimum]=kind==='regime'?[r.jr,r.nr,10]:[r.j1,r.n1,20];
      if(n>minimum) return rate(count,n);
      return state.method==='app' ? rate(r.j,r.n)+' '+meta('(full HR fallback)') : '—';
    }
    // Tested odds beside the conditional hit rate (odds.js). The test used 10-session windows; the tenors here are longer.
    const tested=(shown,hits)=>{
      const o=window.MacroDeskOdds?.conditional(shown,hits);
      return o?[['Came true in test'+(o.recheck?' (being rechecked)':''),'<strong title="'+text(o.title)+'">≈ '+fmt(o.rate,0)+'%</strong>']]:[];
    };
    function summary(r,cand,rank,conditional) {
      const b=bases(r);
      const status=shard.candidate_status?.[r.ci], faded=assets.get(cand)?.stale || status?.stale;
      const extra=conditional ? [['1Y conditional',rate(r.j1,r.a1)],['Fitted move',fmt(r.move,2)+' '+text(unit(cand))]] :
        [['Past 1Y',subsetRate(r,'recent')],['Regime',subsetRate(r,'regime')]];
      return '<div class="hy-head"><span class="hy-rank">'+rank+'</span><span class="hy-name">'+text(cand)+' '+side(r.side)+'</span></div>'+
        metrics([['P(anchor)',fraction(b.a)],['P(partner)',fraction(b.b)],['Joint',fraction(b.joint)],['Independent',fraction(b.independent)],
                 ['Lift','<strong>'+times(b.lift)+'</strong>'],['Conditional',fraction(b.conditional)],...(conditional?tested(b.conditional,r.a):[]),...extra,
                 [conditional?'Anchor hits / n_eff':'Windows / n_eff',fmt(conditional?r.a:r.n,0)+' / '+fmt(conditional?r.neffC:r.neffJ)],['95% CI',interval(r,conditional)]])+
        '<div class="hy-meta">Pair through '+day(r.last)+fixingLabel(day(r.last),state.anchor,cand)+(window.MacroDeskLagLabel?.(day(r.last),state.anchor,cand)?' · '+window.MacroDeskLagLabel(day(r.last),state.anchor,cand):'')+(faded?' · '+warn(status?.status==='carried_prior'?'carried statistics through '+text(status.statistics_as_of||'unavailable')+' · regime date '+text(status.regime_date||'unavailable'):'stale input'):'')+
        (conditional?' · '+fmt(r.n,0)+' matched windows · target '+fraction(r.target):' · gain '+points(100*(b.joint-b.independent)))+
        (state.method==='fix'?' · HAC effective n':'')+' '+reasonNote(state.anchor,cand)+'</div>';
    }
    function details(r,s,conditional) {
      const c=s.candidates[r.ci], other=s.rows.filter(v=>v.ci===r.ci&&v.ki===r.ki&&v.hi===r.hi&&v.n>=50&&(!conditional||v.a>=10)).sort((a,b)=>a.ti-b.ti);
      const bits=[['Tenor','Partner side','Fitted move','P(anchor)','P(partner)','Joint','Independent','Lift','Conditional','n','n_eff','95% CI'],
        other.map(v=>{const b=bases(v);return [text(TENOR[s.tenors[v.ti]]),side(v.side),fmt(v.move,2)+' '+text(unit(c)),fraction(b.a),fraction(b.b),fraction(b.joint),fraction(b.independent),times(b.lift),fraction(b.conditional),fmt(v.n,0),fmt(conditional?v.neffC:v.neffJ),interval(v,conditional)];})];
      let out=table('All tenors at the selected anchor move · partner refitted by tenor',...bits);
      if(conditional) {
        out+=table('Candidate move on anchor-hit windows ('+unit(c)+')',['25th percentile','Median','75th percentile'],[[fmt(r.q25,2),fmt(r.q50,2),fmt(r.q75,2)]]);
        out+= r.move1!=null ? '<p class="hy-meta">Past-1Y fit: '+side(r.side1)+' '+fmt(r.move1,2)+' '+text(unit(c))+' · target '+pct(100*r.target1)+' · conditional HR '+rate(r.jR1,r.a1)+' in 1Y and '+rate(r.jF1,r.a)+' across full history.</p>' :
          '<p class="hy-meta">Past-1Y calibration unavailable for this sample.</p>';
      } else {
        out+='<p class="hy-meta">Calibrated partner move '+fmt(r.move,2)+' '+text(unit(c))+
          ' · anchor hit '+rate(r.a,r.n)+' · partner hit '+rate(r.c,r.n)+
          ' · regime '+fmt(r.jr,0)+' hits / '+fmt(r.nr,0)+' windows · past 1Y '+fmt(r.j1,0)+' / '+fmt(r.n1,0)+'.</p>';
      }
      return out;
    }
    function scanBody(body) {
      const s=shard, cond=state.view==='cond', f=criteria(s);
      const rows=s.rows.filter(r=>r.ti===f.ti&&r.ki===f.ki&&r.hi===f.hi&&r.n>=50&&(!cond||r.a>=10)&&keep(state.anchor,s.candidates[r.ci])&&rating(r)!=null&&
        (state.rank!=='lift'||((cond?r.neffC:r.neffJ)>=8&&r.j/r.n>=0.03)))
        .sort((a,b)=>rating(b)-rating(a)||s.candidates[a.ci].localeCompare(s.candidates[b.ci]));
      const st=assets.get(state.anchor);
      body.innerHTML=scannerControls(s)+'<div class="hy-section-head"><h2>'+ (cond?'Conditional hit rates':'Joint hit rates')+'</h2>'+
        meta(fmt(rows.length,0)+' candidates · history from '+text(s.history_start||'unavailable'))+'</div>'+
        '<p class="hy-meta">'+(state.rank==='lift'?'Lift ranking requires n_eff ≥ 8 and joint HR ≥ 3%. ':'')+'Anchor '+text(symbol(state.anchor))+' through '+text(s.observation_date || st?.last_date || 'unavailable')+fixingLabel(s.observation_date || st?.last_date,state.anchor)+(window.MacroDeskLagLabel?.(s.observation_date || st?.last_date,state.anchor)?' · '+window.MacroDeskLagLabel(s.observation_date || st?.last_date,state.anchor):'')+
        (st?.stale||s.anchor_status?.stale?' · '+warn('stale'):'')+' · regime snapshot '+text(s.regime_date||'unavailable')+
        ((Date.parse(index.as_of)-Date.parse(s.regime_date))/86400000>7?' · '+warn('stale regime snapshot'):'')+'</p>'+
        (cond&&rows.some(r=>tested(ratio(r.j,r.a),r.a).length)?'<p class="hy-meta"><b>Came true in test</b>: how often figures of this size and history really held in later windows. We tested moves over 10 sessions, so read it as a guide for 1M to 1Y. It applies only if the anchor makes its move in the same window.</p>':'')+
        (rows.length ? '<div class="hy-list">'+rows.slice(0,visible).map((r,i)=>{
          const cand=s.candidates[r.ci];
          return '<details class="hy-row" data-candidate="'+text(cand)+'"'+(expanded===cand?' open':'')+'><summary>'+summary(r,cand,i+1,cond)+'</summary><div class="hy-detail">'+(expanded===cand?details(r,s,cond):'')+'</div></details>';
        }).join('')+'</div>'+(rows.length>visible?'<button type="button" class="hy-next" data-action="more">Show next '+Math.min(15,rows.length-visible)+'</button>':'') :
        '<p class="hy-note" role="status">No candidates with sufficient matched history at this setting.</p>');
      body.querySelectorAll('details[data-candidate]').forEach(d=>{
        d.ontoggle=()=>{
          if (!alive() || !d.isConnected) return;
          if (d.open) {
            const c=d.dataset.candidate, row=rows.find(v=>s.candidates[v.ci]===c);
            if (row) {expanded=c;d.querySelector('.hy-detail').innerHTML=details(row,s,cond);}
          } else if(expanded===d.dataset.candidate) expanded='';
        };
      });
    }
    const fileSymbol=s=>encodeURIComponent(s);
    const cohortOrder=['full','2Y','1Y','6M','3M'];
    const evTenorLabel=t=>({21:'1M',63:'3M',126:'6M'}[t]||String(t));
    const deltaFmt=(v,m)=>Number.isFinite(v)?(m!=='lift'?points(v*100):(v>0?'+':'')+fmt(v,2)+'×'):'—';
    const metricFmt=(v,m)=>m==='conditional'||m==='joint'?fraction(v):m==='excess'?points(v*100):times(v);
    const band=(lo,hi,m)=>Number.isFinite(lo)&&Number.isFinite(hi)?deltaFmt(lo,m)+' to '+deltaFmt(hi,m):'Unavailable';
    const CLASS_LABEL={xvol:'Any ex vol',any:'Any incl. vol',fx:'FX',rates:'Rates',equities:'Equities',commodities:'Commodities',vol:'Vol'};
    const classOptions=()=>Object.entries(CLASS_LABEL);
    function evModeBar() {
      return '<div class="hy-seg" role="group" aria-label="Evolving view">'+[['rank','Rankings'],['attention','Attention Scanner'],['shifts','Daily ρ shifts']].map(([k,l])=>
        '<button type="button" data-action="ev-mode" data-mode="'+k+'" aria-pressed="'+(state.evMode===k)+'">'+l+'</button>').join('')+'</div>';
    }
    const shared=r=>index.related?.shared?.[pairKey(r.a,r.b)]||[];
    const badge=r=>shared(r).length?'<div><span class="hy-pill">Shared '+text(shared(r).join(' · '))+'</span></div>':'';
    const keepSpread=r=>state.evExcludeShared!=='show'||!shared(r).length;
    function sharedControl(rows) {
      if(!index.related?.shared)return meta('Shared spread components unavailable in this edition.');
      const n=rows.filter(r=>!shared(r).length).length;
      return '<label class="hy-switch"><input data-key="evExcludeShared" type="checkbox"'+(state.evExcludeShared==='show'?' checked':'')+
        '>Exclude shared spread legs</label> '+meta('Retained rows after other filters · '+fmt(rows.length,0)+' → '+fmt(n,0)+' without shared legs.');
    }
    function evControls() {
      if(state.evMode==='shifts')return evModeBar();
      const attention=state.evMode==='attention';
      const short=attention?(state.atTenor==='21'||state.atTenor==='all'):state.evTenor==='21';
      const span=attention?'atSpan':'evSpan';
      if(!short&&['6M','3M'].includes(state[span]))state[span]='1Y';
      const spans=(short?cohortOrder.slice(1):['2Y','1Y']).map(x=>[x,x+' vs full history']);
      const tenor=attention?select('atTenor','Tenor',[['all','All eligible tenors'],[21,'1M'],[63,'3M'],[126,'6M']]):select('evTenor','Tenor',[[21,'1M'],[63,'3M'],[126,'6M']]);
      return evModeBar()+'<div class="hy-controls">'+select('evScope','Anchors',[['global','All anchors'],['anchor','One anchor']])+
        (state.evScope==='anchor'?search('evAnchor','Anchor','hy-ev-assets')+(attention?'':select('evDir','Anchor direction',directions)):'')+
        tenor+select(span,'Comparison',spans)+
        (attention?'':select('evMetric','Rank by',[['excess','Δ excess (correl)'],['joint','Δ joint HR'],['conditional','Δ conditional'],['lift','Δ lift']]))+
        select('evC1','Leg 1 class',classOptions())+select('evC2','Leg 2 class',classOptions())+'</div>'+
        (state.evScope==='anchor'?inputList('hy-ev-assets',[...assets.keys()]):'')+
        '<p class="hy-meta">'+(attention?'Joint change = <b>legs</b> (change in the product of marginal hit rates) + <b>correl</b> (change in excess joint). Pctl compares the latest rolling year with monthly history. It uses excess joint for correl and ρ headlines, joint HR otherwise. Extreme requires joint HR at or beyond the 2nd or 98th percentile and an estimated |z| ≥ 1.96 on either change.':
          'Excess joint = joint hit rate minus the product of the two individual hit rates (what independence would give): the correlation component, in points. Cohorts use entry dates and matured expiries at fixed full-history strikes. Short 3M and 6M cohorts use the 1M tenor to retain enough distinct expiry windows. Click a row for cohorts and rolling charts.')+'</p>';
    }
    function checked(doc) {
      if((doc.build_id&&doc.build_id!==index.build_id)||(doc.as_of&&doc.as_of!==index.as_of))
        throw new SnapshotChanged('Data publication is in progress. Retry in a moment.');
      return doc;
    }
    async function aggregate(file,version) {return checked(await request(file,version,nonce));}
    function evTable(sh,r) {
      const all=sh.rows.filter(x=>sh.candidates[x.ci]===r.b && sh.tenors[x.ti]===+r.tenor).sort((a,b)=>a.si-b.si);
      const headers=['Entry cohort','Joint','Independent','Excess joint','Conditional','Lift','Daily ρ','Windows / n_eff','Anchor hits / n_eff','Return days','Δ lift · 95% CI','Δ conditional · 95% CI','Δ excess · 95% CI','Δ joint · 95% CI'];
      return table('Matched samples · fixed strikes',headers,all.map(x=>{
        const b=bases(x);
        return [text(sh.cohorts[x.si]),fraction(b.joint),fraction(b.independent),points(Number.isFinite(b.excess)?b.excess*100:NaN),fraction(b.conditional),times(b.lift),fmt(x.rho,2),
          fmt(x.n,0)+' / '+fmt(x.effJ),fmt(x.a,0)+' / '+fmt(x.effC),fmt(x.nr,0),
          x.si===0?'—':deltaFmt(x.dlift,'lift')+' · '+band(x.liftlo,x.lifthi,'lift'),
          x.si===0?'—':deltaFmt(x.dcond,'conditional')+' · '+band(x.condlo,x.condhi,'conditional'),
          x.si===0?'—':deltaFmt(x.dexc,'excess')+' · '+band(x.exclo,x.exchi,'excess'),
          x.si===0?'—':deltaFmt(x.djoint,'joint')+' · '+band(x.jointlo,x.jointhi,'joint')];
      }));
    }
    function lineFigure(label,values,min,max,format,months,color) {
      const serial=m=>Math.floor(m/100)*12+m%100;
      const span=Math.max(serial(months.at(-1))-serial(months[0]),1);
      const W=310,H=78,L=38,R=8,T=9,B=20, px=i=>L+(W-L-R)*(serial(months[i])-serial(months[0]))/span,py=v=>T+(H-T-B)*(max-v)/(max-min);
      const segments=[];let stroke='';
      for(let i=0;i<values.length;i++) {
        const value=values[i], prev=months[i-1],cur=months[i];
        if(i&&serial(cur)-serial(prev)>1){if(stroke)segments.push(stroke);stroke='';}
        if(Number.isFinite(value)) stroke+=(stroke?' L':'M')+px(i).toFixed(2)+' '+py(value).toFixed(2);
        else if(stroke){segments.push(stroke);stroke='';}
      }
      if(stroke)segments.push(stroke);
      const dots=segments.filter(s=>!s.includes('L')).map(s=>{const [x,y]=s.slice(1).split(' ');return '<circle cx="'+x+'" cy="'+y+'" r="2" fill="currentColor"/>';}).join('');
      const xm=m=>String(m).slice(0,4)+'-'+String(m).slice(4);
      return '<figure class="hy-plot"><figcaption>'+text(label)+'</figcaption><svg viewBox="0 0 '+W+' '+H+'" role="img" aria-label="'+text(label)+' from '+xm(months[0])+' to '+xm(months.at(-1))+'" style="--hy-trace:var('+color+')">'+
        [max,(min+max)/2,min].map(v=>'<line class="hy-gridline" x1="'+L+'" x2="'+(W-R)+'" y1="'+py(v)+'" y2="'+py(v)+'"/><text x="'+(L-4)+'" y="'+(py(v)+3)+'" text-anchor="end">'+text(format(v))+'</text>').join('')+
        segments.map(s=>'<path d="'+s+'" fill="none" stroke="currentColor" stroke-width="1.8"/>').join('')+dots+
        '<text x="'+L+'" y="'+(H-3)+'">'+xm(months[0])+'</text><text x="'+(W-R)+'" y="'+(H-3)+'" text-anchor="end">'+xm(months.at(-1))+'</text></svg></figure>';
    }
    function charts(doc,r) {
      const order=doc.a===r.a?0:1, sideVal=r.adir==='up'?1:-1;
      const rows=doc.rows.filter(x=>x.ord===order&&x.side===sideVal&&doc.tenors[x.ti]===+r.tenor).sort((a,b)=>a.month-b.month);
      if(!rows.length)return '<p class="hy-meta">Monthly history unavailable for this tenor.</p>';
      const months=rows.map(x=>x.month), joint=rows.map(x=>ratio(x.j,x.n)), conditional=rows.map(x=>ratio(x.j,x.a)),rho=rows.map(x=>x.rho);
      const axis=v=>Math.round(v*100)+'%';
      const figs=lineFigure('Joint hit rate',joint,0,1,axis,months,'--accent')+lineFigure('Conditional hit rate',conditional,0,1,axis,months,'--pos')+
        lineFigure('Daily return correlation',rho,-1,1,v=>fmt(v,1),months,'--warn');
      return '<p class="hy-meta">Rolling 1Y · monthly steps. Full-sample strikes held fixed across history.</p><div class="hy-plots">'+figs+'</div>'+
        '<details class="hy-history"><summary>Monthly chart values</summary>'+table('Rolling one-year windows',['Month','Joint HR','Conditional HR','Daily ρ','Windows','Anchor hits'],
          rows.map((x,i)=>[String(x.month).slice(0,4)+'-'+String(x.month).slice(4),fraction(joint[i]),fraction(conditional[i]),fmt(rho[i],2),fmt(x.n,0),fmt(x.a,0)]))+'</details>';
    }
    async function evDetail(target,r,current,version) {
      target.innerHTML='<p role="status">Loading cohorts and chart…</p>';
      const key=pairKey(r.a,r.b), paths=['evolving/'+fileSymbol(r.a)+'_'+r.adir+'.json','evolving/charts/'+fileSymbol(key)+'.json'];
      const result=await Promise.allSettled(paths.map(p=>aggregate(p,version)));
      if(!current()||!target.isConnected)return;
      const mismatch=result.find(x=>x.status==='rejected'&&x.reason instanceof SnapshotChanged);
      if(mismatch){await recover(mismatch.reason,!nonce,e=>{target.innerHTML=errorBox(e.message);});return;}
      target.innerHTML=(result[0].status==='fulfilled'?'<p class="hy-meta">Fixed strikes · '+text(r.a)+' '+fmt(result[0].value.anchor_move,2)+' '+text(unit(r.a))+' '+text(r.adir)+' · '+text(r.b)+' '+fmt(r.bmove,2)+' '+text(unit(r.b))+' '+text(r.bdir)+'</p>'+evTable(result[0].value,r):errorBox('Cohort history unavailable. '+result[0].reason.message))+
        (result[1].status==='fulfilled'?charts(result[1].value,r):errorBox('Chart unavailable. '+result[1].reason.message));
    }
    const arrow=d=>d==='up'?'↑':d==='down'?'↓':'';
    const leg=(s,d)=>'<span class="hy-leg" title="'+text(symbol(s))+'">'+arrow(d)+' '+text(s)+'</span>';
    const pp=v=>Number.isFinite(v)?(v>0?'+':'')+fmt(v*100,1):'—';
    const rho=v=>Number.isFinite(v)?(v>0?'+':'')+fmt(v,2):'—';
    const classMatch=r=>{
      // Vol indices (VIX, MOVE, OVX...) against their own underlying dominate the raw lists, so the default hides them.
      const c1=state.evC1,c2=state.evC2,fit=(c,x)=>c==='any'||(c==='xvol'?x!=='vol':x===c),ok=(x,y)=>fit(c1,x)&&fit(c2,y);
      return ok(r.ac,r.bc)||ok(r.bc,r.ac);
    };
    function enrich(r) {
      // Derived columns; files published before 15 Dec 2026 lack jf..bc and show dashes.
      const num=v=>typeof v==='number'&&Number.isFinite(v)?v:null;
      const jf=num(r.jf),jr=num(r.jr),exf=num(r.exf),exr=num(r.exr),rf=num(r.rf),rr=num(r.rr);
      const dcorr=num(r.dex)??(exf!==null&&exr!==null?exr-exf:null);
      const dj=num(r.dj)??(jf!==null&&jr!==null?jr-jf:null);
      const dlegs=num(r.dleg)??(dj!==null&&dcorr!==null?dj-dcorr:null);
      return Object.assign({},r,{ac:r.ac||assets.get(r.a)?.asset_class,bc:r.bc||assets.get(r.b)?.asset_class,
        dcorr,dj,dlegs,drho:num(r.drho)??(rf!==null&&rr!==null?rr-rf:null),key:r.a+'|'+r.adir+'|'+r.b+'|'+r.tenor});
    }
    function sortRows(rows,col,desc,signed) {
      const v=r=>{const x=r[col];return typeof x==='number'&&Number.isFinite(x)?(signed?x:Math.abs(x)):null;};
      return rows.slice().sort((a,b)=>{const x=v(a),y=v(b);if(x===null&&y===null)return 0;if(x===null)return 1;if(y===null)return -1;return desc?y-x:x-y;});
    }
    function sortHead(col,label,title) {
      const on=state.evSort===col;
      return '<button type="button" class="hy-sort" data-action="ev-sort" data-col="'+col+'"'+(title?' title="'+text(title)+'"':'')+' aria-pressed="'+on+'">'+label+(on?(state.evDesc==='1'?' ▾':' ▴'):'')+'</button>';
    }
    const through=r=>'<span class="hy-date">'+text(r.end||'—')+'</span><span class="hy-meta">'+fixingLabel(r.end,r.a,r.b)+pairLag(r.end,r.a,r.b)+'</span>';
    const firstLeg=r=>leg(r.a,r.adir)+badge(r)+(r.stale?' '+warn('stale'):'')+'<div class="hy-near-date hy-meta">'+through(r)+'</div>';
    function evTableView(rows,cols,total,kept) {
      const shown=rows.slice(0,evVisible);
      const head='<thead><tr><th>#</th>'+cols.map(c=>'<th scope="col"'+(c.num?' class="num"':'')+'>'+(c.sort?sortHead(c.sort,c.label,c.title):c.label)+'</th>').join('')+'</tr></thead>';
      const body='<tbody>'+shown.map((r,i)=>'<tr class="hy-click" data-evrow="'+text(r.key)+'" tabindex="0"><td class="hy-rank">'+(i+1)+'</td>'+cols.map(c=>'<td'+(c.num?' class="num"':'')+'>'+c.cell(r)+'</td>').join('')+'</tr>').join('')+'</tbody>';
      return '<p class="hy-meta">Showing '+fmt(shown.length,0)+' of '+fmt(rows.length,0)+(Number.isFinite(total)&&total>kept?' · '+fmt(total,0)+' qualify, top '+fmt(kept,0)+' by size kept':'')+'</p>'+
        (rows.length?'<div class="hy-wrap hy-evtable"><table>'+head+body+'</table></div>'+(rows.length>evVisible?'<button type="button" class="hy-next" data-action="ev-more">Show next '+Math.min(50,rows.length-evVisible)+'</button>':''):
        '<p class="hy-note" role="status">No pairs match these filters.</p>');
    }
    function attachRows(body,rows,current,version,width) {
      const byKey=new Map(rows.map(r=>[r.key,r]));
      body.querySelectorAll('tr[data-evrow]').forEach(tr=>{
        const open=()=>{
          const next=tr.nextElementSibling;
          if(next?.classList.contains('hy-detailrow')){next.remove();tr.classList.remove('open');return;}
          tr.classList.add('open');
          const row=document.createElement('tr');row.className='hy-detailrow';
          row.innerHTML='<td colspan="'+width+'"><div data-evdetail></div></td>';tr.after(row);
          evDetail(row.querySelector('[data-evdetail]'),byKey.get(tr.dataset.evrow),current,version);
        };
        tr.onclick=e=>{if(!e.target.closest('a,button'))open();};
        tr.onkeydown=e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();open();}};
      });
    }
    function perAnchor(sh) {
      const t=sh.tenors.indexOf(+state.evTenor), s=sh.cohorts.indexOf(state.evSpan), m=state.evMetric;
      const full=new Map(sh.rows.filter(x=>x.ti===t&&x.si===0).map(x=>[x.ci,x]));
      const rows=[];
      for(const c of sh.rows) {
        if(c.ti!==t||c.si!==s)continue;
        const a=sh.anchor,b=sh.candidates[c.ci],f=full.get(c.ci);
        if(!f||!keep(a,b))continue;
        const fb=bases(f),rb=bases(c),pick={lift:['dlift','liftlo','lifthi'],conditional:['dcond','condlo','condhi'],excess:['dexc','exclo','exchi'],joint:['djoint','jointlo','jointhi']}[m],dl=c[pick[0]],lo=c[pick[1]],hi=c[pick[2]];
        if(!Number.isFinite(dl))continue;
        rows.push({a,adir:sh.direction,b,bdir:side(c.side),bmove:c.move,cohort:state.evSpan,tenor:+state.evTenor,full:fb[m],recent:rb[m],delta:dl,
          lo,hi,sig:Number.isFinite(lo)&&Number.isFinite(hi)&&(lo>0||hi<0),n:m==='conditional'?c.a:c.n,neff:m==='conditional'?c.effC:c.effJ,end:day(c.end),
          jf:fb.joint,jr:rb.joint,exf:fb.excess,exr:rb.excess,rf:f.rho,rr:c.rho,stale:!!c.stale});
      }
      return {strengthening:rows.filter(r=>r.delta>0),breaking_down:rows.filter(r=>r.delta<0),thin:true};
    }
    async function rankings(body,current,version) {
      const {evScope:scope,evTenor:t,evSpan:s,evMetric:m}=state;
      let result,counts;
      if(scope==='anchor') {
        const sh=await aggregate('evolving/'+fileSymbol(state.evAnchor)+'_'+state.evDir+'.json',version);
        if(!current())return;
        result=perAnchor(sh);
      } else {
        const ranks=await aggregate('evolving/ranks/'+t+'_'+s+'_'+m+'.json',version);
        result=state.related==='show'?ranks.all:ranks.unrelated;
        counts=ranks.counts?.[state.related==='show'?'all':'unrelated'];
        // The index embeds the default list (top 50); use it if the ranks file is unreadable.
        if(!result&&t==='21'&&s==='1Y'&&m===(index.evolving?.defaults?.metric||'excess')&&state.related==='hide'&&Array.isArray(index.evolving?.strengthening))result=index.evolving;
        if(!result)throw Error('Ranking unavailable for this setting.');
      }
      if(!current())return;
      const sideKey=state.evSide==='breaking_down'?'breaking_down':'strengthening';
      const before={strengthening:(result.strengthening||[]).map(enrich).filter(classMatch),breaking_down:(result.breaking_down||[]).map(enrich).filter(classMatch)};
      const pool={strengthening:before.strengthening.filter(keepSpread),breaking_down:before.breaking_down.filter(keepSpread)};
      const valid=['delta','recent','full','jr','dcorr','dlegs','drho','neff'];
      if(!valid.includes(state.evSort))state.evSort='delta';
      const rows=sortRows(pool[sideKey],state.evSort,state.evDesc==='1',!['delta','dcorr','dlegs','drho'].includes(state.evSort)||state.evSort==='neff');
      const name={lift:'lift',conditional:'conditional HR',excess:'excess joint',joint:'joint HR'}[m];
      const total=counts?.[sideKey];
      const cols=[
        {label:'Leg 1',cell:firstLeg},
        {label:'Leg 2',cell:r=>leg(r.b,r.bdir)+'<div class="hy-meta">'+fmt(r.bmove,2)+' '+text(unit(r.b))+'</div>'+reasonNote(r.a,r.b)},
        {label:'Δ '+name,sort:'delta',num:true,title:'Recent cohort minus full history',cell:r=>'<strong>'+deltaFmt(r.delta,m)+'</strong>'+(r.sig?'':'<div class="hy-meta">not sig.</div>')},
        {label:'Recent',sort:'recent',num:true,cell:r=>metricFmt(r.recent,m)},
        {label:'Full',sort:'full',num:true,cell:r=>metricFmt(r.full,m)},
        ...(m==='joint'?[]:[{label:'Joint recent · full',sort:'jr',num:true,cell:r=>fraction(r.jr)+'<div class="hy-meta">'+fraction(r.jf)+'</div>'}]),
        ...(m==='excess'?[]:[{label:'Correl Δ (pp)',sort:'dcorr',num:true,title:'Change in excess joint',cell:r=>pp(r.dcorr)}]),
        {label:'Legs Δ (pp)',sort:'dlegs',num:true,title:'Change in the independence product: both legs trending',cell:r=>pp(r.dlegs)},
        {label:'Daily ρ full → recent',sort:'drho',num:true,cell:r=>rho(r.rf)+' → '+rho(r.rr)},
        {label:'95% CI',num:true,cell:r=>band(r.lo,r.hi,m)},
        {label:'n_eff',sort:'neff',num:true,cell:r=>fmt(r.neff)},
        {label:'Through',cell:through}];
      const tabs='<div class="hy-seg" role="group" aria-label="Direction of change">'+[['strengthening','Strengthening'],['breaking_down','Weakening']].map(([k,l])=>
        '<button type="button" data-action="ev-side" data-side="'+k+'" aria-pressed="'+(sideKey===k)+'">'+l+' ('+fmt(pool[k].length,0)+(counts&&state.evC1==='any'&&state.evC2==='any'&&counts[k]>pool[k].length?' of '+fmt(counts[k],0):'')+')</button>').join('')+'</div>';
      body.innerHTML=evControls()+'<div class="hy-section-head"><h2>Rankings · change in '+name+'</h2>'+meta(evTenorLabel(+t)+' tenor · '+s+' vs full history · through '+text(index.as_of))+'</div>'+
        '<p class="hy-meta">'+(scope==='anchor'?'All candidates for one anchor, including thin samples.':'Both cohorts need joint HR ≥ 3%, n_eff ≥ 8 and a block interval.')+'</p>'+tabs+
        sharedControl(before[sideKey])+evTableView(rows,cols,scope==='anchor'?null:total,150);
      attachRows(body,rows,current,version,cols.length+1);
    }
    function balanced(rows,n,perAsset=2) {
      // Mirrors hybrid/attention.py balanced(): by score, at most perAsset rows per symbol, fair share per signal.
      const present=new Set(rows.map(r=>r.signal)),share=Math.max(3,Math.ceil(n/Math.max(present.size,1))+1);
      const picked=[],seen=new Map(),sig=new Map(),count=(m,k)=>m.get(k)||0,bump=(m,k)=>m.set(k,count(m,k)+1);
      for(const r of rows){if(picked.length>=n)break;if(count(seen,r.a)>=perAsset||count(seen,r.b)>=perAsset||count(sig,r.signal)>=share)continue;picked.push(r);bump(seen,r.a);bump(seen,r.b);bump(sig,r.signal);}
      for(const r of rows){if(picked.length>=n)break;if(picked.includes(r)||count(seen,r.a)>=perAsset||count(seen,r.b)>=perAsset)continue;picked.push(r);bump(seen,r.a);bump(seen,r.b);}
      return picked;
    }
    async function attentionView(body,current,version) {
      const doc=await aggregate('evolving/attention/'+state.atSpan+'.json',version).catch(e=>{
        if(e instanceof SnapshotChanged)throw e;
        throw Error('The Attention Scanner publishes with the next Hybrid run.');
      });
      if(!current())return;
      const labels=doc.labels||{};
      let rows=[...(doc.rows||[]),...(state.related==='show'?doc.related_rows||[]:[])].map(enrich)
        .sort((a,b)=>b.score-a.score);
      if(state.evScope==='anchor')rows=rows.filter(r=>r.a===state.evAnchor||r.b===state.evAnchor);
      if(state.atTenor!=='all')rows=rows.filter(r=>r.tenor===+state.atTenor);
      rows=rows.filter(classMatch);
      const matches=(row,signal)=>(row.signals||[row.signal]).includes(signal);
      const correl=r=>Number.isFinite(r.dcorr)&&Number.isFinite(r.dlegs)&&Math.abs(r.dcorr)>Math.abs(r.dlegs);
      const before=rows;
      rows=rows.filter(keepSpread);
      const correlDriven=rows.filter(correl);
      const signalItems=[['all','All signals ('+fmt(rows.length,0)+')'],['correl','Correl-driven ('+fmt(correlDriven.length,0)+')'],
        ...(doc.signals||[]).map(k=>[k,(labels[k]||k)+' ('+fmt(rows.filter(r=>matches(r,k)).length,0)+')'])];
      if(!signalItems.some(([k])=>k===state.atSignal))state.atSignal='all';
      const selected=r=>state.atSignal==='all'||(state.atSignal==='correl'?correl(r):matches(r,state.atSignal));
      rows=rows.filter(selected);
      const list=state.atList==='b50'?balanced(rows,50):state.atList==='all'?rows:balanced(rows,20);
      const pill=r=>'<span class="hy-pill hy-pill-'+text(r.signal)+'">'+text(labels[r.signal]||r.signal)+'</span>'+((r.signals||[]).length>1?'<div class="hy-meta">+ '+r.signals.slice(1).map(k=>text(labels[k]||k)).join(', ')+'</div>':'');
      const cols=[
        {label:'Leg 1',cell:firstLeg},
        {label:'Leg 2',cell:r=>leg(r.b,r.bdir)+'<div class="hy-meta">'+fmt(r.bmove,2)+' '+text(unit(r.b))+'</div>'+reasonNote(r.a,r.b)},
        {label:'Tenor',cell:r=>text(evTenorLabel(r.tenor))},
        {label:'Signal',cell:pill},
        {label:'Why it stands out',cell:r=>text(r.why||'')},
        {label:'Score',num:true,cell:r=>'<strong>'+fmt(r.score,1)+'</strong>'},
        {label:'Joint Δ (pp)',num:true,cell:r=>pp(r.dj)},
        {label:'Correl Δ (pp)',num:true,cell:r=>pp(r.dcorr)},
        {label:'Pctl',num:true,title:'Latest rolling 1Y joint HR (excess joint for correl and ρ signals) as a percentile of its own monthly history',cell:r=>{const v=['correl_rise','correl_fall','rho_flip'].includes(r.signal)?r.px:r.pj;return Number.isFinite(v)?fmt(v,0):'—';}},
        {label:'Hits / windows',num:true,cell:r=>fmt(r.hits,0)+' / '+fmt(r.win,0)},
        {label:'Through',cell:through}];
      const after=state.atSpan==='1Y'&&list.some(r=>r.fwd)&&window.MacroDeskAttention?.forward?.();
      if(after)cols.splice(6,0,{label:'After similar',cell:()=>''});
      const total=(doc.totals?.unrelated||0)+(state.related==='show'?doc.totals?.related||0:0);
      const kept=(doc.rows?.length||0)+(state.related==='show'?doc.related_rows?.length||0:0);
      const tenor=state.atTenor!=='all'?evTenorLabel(+state.atTenor):['3M','6M'].includes(state.atSpan)?'1M':'1M / 3M / 6M';
      body.innerHTML=evControls()+'<div class="hy-section-head"><h2>Attention shortlist</h2>'+meta(tenor+' · '+text(state.atSpan)+' vs full history · through '+text(doc.as_of||index.as_of))+'</div>'+
        '<div class="hy-controls">'+select('atSignal','Signal',signalItems)+select('atList','Shortlist',[['b20','Balanced 20'],['b50','Balanced 50'],['all','All by score']])+'</div>'+
        '<p class="hy-meta">'+fmt(total,0)+' qualifying pair-tenor combinations before filters, '+fmt(kept,0)+' kept by score. Signal counts include secondary flags before balancing. Balanced lists cap each asset at two rows. Score = 35% size of change, 30% significance, 20% rarity versus its own history, 15% sample depth.</p>'+
        sharedControl(before.filter(selected))+evTableView(list,cols,null,0);
      attachRows(body,list,current,version,cols.length+1);
      // The native shortlist has its own table and row detail. Reuse only
      // the disclosure so the pair chart and its keyboard action stay intact.
      if(after){
        body.querySelector('.hy-evtable').before(after.controls);
        body.querySelectorAll('tr[data-evrow]').forEach((tr,i)=>{
          const r=list[i], detail=document.createElement('tr'), panel=document.createElement('div');
          detail.className='af-detail';
          detail.hidden=true;
          panel.className='af-panel';
          panel.hidden=true;
          const td=detail.insertCell();
          td.colSpan=cols.length+1;
          td.append(panel);
          tr.after(detail);
          after.tableCell(tr.cells[7],{label:r.a+' / '+r.b,score:r.score,x:r,fwd:r.fwd},panel,r.stale,doc.as_of);
        });
      }
    }
    async function shiftView(body,current,version) {
      const d=await aggregate('evolving/corr_shift.json',version);
      if(!current())return;
      const family=d.adjustment, before=state.related==='show'?d.all:d.unrelated;
      const signed=v=>Number.isFinite(v)?(v>0?'+':'')+fmt(v,4):'—';
      const prob=(v,sig=v<.05)=>!Number.isFinite(v)?'—':v<.000001?'&lt;0.000001':sig&&+v.toPrecision(4)>=.05?'&lt;0.05':v.toPrecision(4);
      const detail=r=>{
        const dates=(r.intervals||[]).map(i=>d.calendar?.[i]);
        if(dates.length!==270||dates.some(x=>x?.length!==2)||!r.lag250||!r.lag20)
          return meta('Exact dates and lag sensitivity unavailable in this edition.');
        const sections=[['Prior 250',dates.slice(0,250),r.lag250],['Last 20',dates.slice(250),r.lag20]];
        const targetAt=(ds,x,i)=>i && ds[i-1][1]===ds[i][0] && !x.gaps?.includes(i) && !x.gaps?.includes(i-1);
        return table('Adjacent paired intervals in each window',
          ['Window','n','Same date',text(r.a)+' earlier',text(r.b)+' earlier'],
          sections.map(([label,ds,x])=>{
            const target=ds.filter((_,i)=>targetAt(ds,x,i));
            return [label+(target.length?'<br>'+meta('Through '+text(target.at(-1)[1])):''),fmt(x.n,0),signed(x.same),signed(x.a_leads),signed(x.b_leads)];
          }))+
          '<p class="hy-meta">Earlier means t−1 against the other leg at t. All three columns use the same t dates. Skipped intervals and window boundaries break adjacency. At least eight pairs and variation required.</p>'+
          sections.map(([label,ds,x])=>'<details class="hy-history"><summary>'+label+' · '+text(ds[0][0])+' to '+text(ds.at(-1)[1])+'</summary>'+
            table('Paired intervals',['Start','End','Lag target'],
              ds.map(([a,b],i)=>[text(a),text(b),targetAt(ds,x,i)?'Yes':x.gaps?.includes(i)?'Gap':'—']))+'</details>').join('');
      };
      const selected=before.filter(keepSpread);
      const row=(r,i)=>'<details class="hy-row" data-shift="'+i+'"><summary><span class="hy-name">'+text(r.a)+' / '+text(r.b)+'</span> '+through(r)+
        '<div>ρ '+signed(r.r250)+' → '+signed(r.r20)+' · Δ '+signed(r.delta)+(r.flip?' · sign flip':'')+'</div>'+
        '<div class="hy-meta">p '+prob(r.p,r.sig)+' · BH '+prob(r.bh)+' · BY '+prob(r.by)+'</div>'+badge(r)+'</summary>'+
        reasonNote(r.a,r.b)+'<div data-lag></div></details>';
      body.innerHTML=evModeBar()+'<h2>Daily return correlation · prior 250 → last 20</h2>'+
        '<p class="hy-meta">Same dated intervals on both native calendars. Local closes can differ in time. Ordered by absolute change. Tap a pair for dates and a one-session timing check.</p>'+
        (family&&d.pairs?'<p>'+fmt(d.pairs,0)+' eligible pairs · ends '+text(family.first_end)+' to '+text(family.last_end)+
          '. Below 5% · nominal '+fmt(family.nominal,0)+' · BH '+fmt(family.bh,0)+' · BY '+fmt(family.by,0)+
          '. Sign flips · '+fmt(family.flips_by,0)+' of '+fmt(family.flips,0)+' below 5% BY.</p>'+
          '<p class="hy-meta">Two-sided Fisher p. Benjamini–Hochberg (BH) and dependence-conservative Benjamini–Yekutieli (BY) adjust across all eligible pairs, including related pairs, before the top 50. Serial dependence can still distort p.</p>':
          meta(d.pairs?'Family adjustment unavailable in this edition.':'No eligible pairs.'))+
        sharedControl(before)+'<div class="hy-list">'+selected.map(row).join('')+'</div>';
      body.querySelectorAll('details[data-shift]').forEach(node=>{
        node.ontoggle=()=>{
          const target=node.querySelector('[data-lag]');
          if(node.open&&!target.firstChild)target.innerHTML=detail(selected[+node.dataset.shift]);
        };
      });
    }
    async function evolving(body,current,version) {
      body.innerHTML=evControls()+'<p role="status">Loading…</p>';
      if(state.evMode==='shifts')await shiftView(body,current,version);
      else if(state.evMode==='attention')await attentionView(body,current,version);
      else await rankings(body,current,version);
    }
    function patternControls() {
      const opts=stateOrder.map(x=>[x,x[0].toUpperCase()+x.slice(1)]);
      return '<div class="hy-controls">'+search('pa','First asset','hy-monitor')+select('sa','First move',opts)+
        search('pb','Second asset','hy-monitor')+select('sb','Second move',opts)+
        select('period','Window',(index.settings.pattern_months||[1,3]).map(m=>[m,m+'M']))+
        '</div>'+inputList('hy-monitor',index.monitor_universe);
    }
    function showPattern(data) {
      if (state.pa===state.pb) return '<p class="hy-note">Choose two different assets.</p>';
      const w=data?.windows?.[state.period];
      if (!w || !w.n) return '<p class="hy-note">No matched history for this pair and window.</p>';
      const reverse=data.a!==state.pa, states=index.settings.state_order||stateOrder;
      const ai=states.indexOf(state.sa),bi=states.indexOf(state.sb),slot=(reverse?bi:ai)*3+(reverse?ai:bi);
      const a=reverse?'b':'a',b=reverse?'a':'b', zA=w['z_'+a],zB=w['z_'+b];
      const flat=index.settings.flat_z, classify=z=> !Number.isFinite(z)?'unavailable':Math.abs(z)<=flat?'flat':z>0?'up':'down';
      const aNow=classify(zA),bNow=classify(zB), count=w.counts?.[slot],count3=w.counts_3y?.[slot];
      const denominator=w.counts?.reduce((n,x,i)=>n+((reverse?i%3:Math.floor(i/3))===ai?x:0),0);
      return '<div class="hy-note">'+metrics([['Full joint frequency',rate(count,w.n)],['Conditional on first leg',rate(count,denominator)],
        ['Past 3Y joint',rate(count3,w.n_3y)],['Current rarity percentile',fmt(w.rarity_pct)]])+
        '<p>'+text(state.pa)+' '+aNow+' ('+fmt(w['move_'+a],2)+' '+text(unit(state.pa))+') and '+text(state.pb)+' '+bNow+
        ' ('+fmt(w['move_'+b],2)+' '+text(unit(state.pb))+') through '+text(w.end)+fixingLabel(w.end,state.pa,state.pb)+pairLag(w.end,state.pa,state.pb)+'. '+
        (aNow===state.sa&&bNow===state.sb?'The latest window matches.':'The latest window differs from the selected pattern.')+
        (w.stale?' '+warn('Stale observation.'):'')+'</p><p class="hy-meta">'+fmt(count,0)+' of '+fmt(w.n,0)+' matched windows. Flat means |move| ≤ '+fmt(flat,2)+' window σ. Rarity ranks the latest observed moves. '+reasonNote(state.pa,state.pb)+'</p></div>';
    }
    function directional(body) {
      const best=state.related==='show'?(index.best_partners_related||index.best_partners||[]):(index.best_partners||[]);
      const groups=[...new Set([...(index.patterns||[]),...best].map(r=>r.anchor+'|'+r.anchor_direction))];
      if(!groups.includes(state.group)) state.group=groups[0]||'';
      const partners=best.filter(r=>r.anchor+'|'+r.anchor_direction===state.group).sort((a,b)=>a.rank-b.rank);
      const unusual=state.related==='show'?(index.unusual_now_related||index.unusual_now||[]):(index.unusual_now||[]);
      const today=index.today;
      body.innerHTML=(today?.headline?'<div class="hy-section"><h2>'+text(today.headline)+'</h2><p>'+text(today.reading||'')+'</p>'+(today.coverage?'<div class="hy-meta">'+text(today.coverage)+'</div>':'')+'</div>':'')+
        '<section class="hy-section"><h2>Pattern lookup</h2>'+patternControls()+'<div data-pattern-result aria-live="polite">'+
        (state.pa===state.pb?showPattern(null):pattern?showPattern(pattern):'<p class="hy-meta">Loading pair history…</p>')+'</div></section>'+
        '<section class="hy-section"><div class="hy-section-head"><h2>Best partners</h2>'+meta('3M · 1σ on each leg')+'</div>'+
        '<div class="hy-controls">'+select('group','Anchor & direction',groups.map(k=>[k,k.split('|').join(' ')]))+'</div>'+
        (partners.length?'<div class="hy-list">'+partners.map(r=>
          '<details class="hy-row"><summary><div class="hy-head"><span class="hy-rank">'+fmt(r.rank,0)+'</span><span class="hy-name">'+text(r.partner)+' '+text(r.partner_direction)+'</span></div>'+reasonNote(r.anchor,r.partner)+
          metrics([['Full joint','<strong>'+pct(r.joint_full_pct)+'</strong>'],['Independent',pct(r.independent_full_pct)],['Gain',points(r.gain_full_pp)],['3Y joint',pct(r.joint_3y_pct)],['n / n_eff',fmt(r.n_full,0)+' / '+fmt(r.n_eff)]])+
          '<span class="hy-meta">Pair through '+text(r.pair_end||'unavailable')+fixingLabel(r.pair_end,r.anchor,r.partner)+pairLag(r.pair_end,r.anchor,r.partner)+(r.stale?' · '+warn('stale'):'')+'</span></summary>'+
          table('Same direction in both samples',['Sample','Joint','Independent','Gain','Windows'],[
            ['Full',pct(r.joint_full_pct),pct(r.independent_full_pct),points(r.gain_full_pp),fmt(r.n_full,0)],
            ['3Y',pct(r.joint_3y_pct),pct(r.independent_3y_pct),points(r.gain_3y_pp),fmt(r.n_3y,0)]])+
          '</details>').join('')+'</div>' :'<p class="hy-meta">No eligible anchor rankings.</p>')+'</section>'+
        '<section class="hy-section"><h2>Unusual now</h2>'+(unusual.length?'<ol class="hy-brief">'+unusual.map(r=>'<li><b>'+text(r.a)+' / '+text(r.b)+'</b> · '+text(r.reading)+' '+meta('Rarity '+fmt(r.rarity_pct)+' percentile · '+text(r.end))+fixingLabel(r.end,r.a,r.b)+pairLag(r.end,r.a,r.b)+' '+reasonNote(r.a,r.b)+'</li>').join('')+'</ol>':'<p class="hy-meta">No current pair met the rarity cutoff.</p>')+'</section>';
    }
    // Plackett's bivariate-normal identity, integrated in angular coordinates.
    function scenarioJoint(row,fa,fb) {
      const cdf=z=>{
        const t=1/(1+.2316419*Math.abs(z));
        const tail=Math.exp(-z*z/2)/Math.sqrt(2*Math.PI)*t*(.319381530+t*(-.356563782+t*(1.781477937+t*(-1.821255978+t*1.330274429))));
        return z>=0?1-tail:tail;
      };
      function bound(direction,move,vol,forward){
        const sign=direction==='up'?1:-1, scale=vol*Math.sqrt(row.t_years);
        return -sign*(Math.log1p(sign*move/100)-Math.log(forward)+scale*scale/2)/scale;
      }
      const x=bound(row.adir,row.amove,row.iv_a,fa),y=bound(row.bdir,row.bmove,row.iv_b,fb);
      const rho=row.adir===row.bdir?row.rho:-row.rho;
      if(rho>=1-1e-12)return cdf(Math.min(x,y));
      if(rho<=-1+1e-12)return Math.max(0,cdf(x)-cdf(-y));
      const steps=192,step=Math.asin(rho)/steps;
      let sum=0;
      for(let i=0;i<=steps;i++){
        const theta=i*step,z=(x-y*Math.sin(theta))/Math.cos(theta);
        sum+=(i===0||i===steps?1:i%2?4:2)*Math.exp(-.5*(z*z+y*y));
      }
      return Math.max(0,Math.min(cdf(x),cdf(y),cdf(x)*cdf(y)+step*sum/(6*Math.PI)));
    }
    function scenarioInputs(r){
      const input=(key,s)=>'<label>'+text(s)+' F/S<input type="number" data-forward="'+key+'" step="any" min="0" placeholder="1.00000" inputmode="decimal" required></label>';
      return '<div class="hy-controls">'+input('a',r.a)+input('b',r.b)+'</div><button type="button" data-action="scenario">Calculate scenario</button><output class="hy-scenario" aria-live="polite"></output>';
    }
    function impliedControls(doc) {
      return '<div class="hy-controls">'+select('imShow','Universe',[['ranked','Ranked FX pairs'],['anchor','One USD leg · coverage']])+
        (state.imShow==='anchor'?select('imAnchor','USD pair',doc.usd_symbols.map(s=>[s,s]))+select('imDir','Anchor direction',directions):'')+
        select('imBasis','Model basis',[['spot','Spot · zero drift'],['forward','Forward · observed F/S'],['manual','Scenario · manual F/S']])+
        select('imPeriod','Realised comparison',[['full','Full history'],['2y','Last 2Y'],['1y','Last 1Y']])+
        (state.imBasis==='manual'?'':select('imOrder','Rank by',[['high','Largest implied premium'],['low','Largest implied discount']]))+
        select('imTenor','Tenor',[['all','All tenors'],[21,'1M'],[63,'3M'],[126,'6M']])+'</div>';
    }
    async function implied(body,current,version) {
      const doc=await aggregate('implied.json',version);
      if(!current())return;
      impliedSummary=doc;
      if(!doc.usd_symbols.includes(state.imAnchor))state.imAnchor=doc.usd_symbols[0]||'';
      const controls=impliedControls(doc), one=state.imShow==='anchor';
      let source=doc.eligible||doc.top||[];
      if(one&&state.imAnchor)source=(await aggregate('implied/'+fileSymbol(state.imAnchor)+'_'+state.imDir+'.json',version)).rows;
      else if((doc.eligible_pages||[]).length){
        const paths=doc.eligible_pages;
        if(paths.some(p=>!/^implied\/rank_[1-9]\d*\.json$/.test(p)))throw Error('Invalid implied rank path.');
        const parts=await Promise.all(paths.map(p=>aggregate(p,version)));
        source=source.concat(...parts.map(p=>p.rows));
      }
      if(!current())return;
      const quoted=(source||[]).filter(r=>state.imTenor==='all'||r.tenor===+state.imTenor);
      const manual=state.imBasis==='manual';
      const model=r=>state.imBasis==='spot'?r.implied_joint:manual?null:r.forward_joint;
      const hist=r=>r['realised_'+state.imPeriod];
      const gap=r=>Number.isFinite(model(r))&&Number.isFinite(hist(r))?model(r)-hist(r):null;
      const priceable=r=>r.status==='ok'&&Number.isFinite(gap(r));
      const candidates=quoted.filter(r=>keep(r.a,r.b));
      const rows=candidates.filter(r=>one||(manual?r.status==='ok':priceable(r))).sort((a,b)=>{
        if(priceable(a)!==priceable(b))return priceable(a)?-1:1;
        if(priceable(a)&&gap(a)!==gap(b))return (state.imOrder==='high'?-1:1)*(gap(a)-gap(b));
        return (a.a+a.b+a.adir+a.bdir).localeCompare(b.a+b.b+b.adir+b.bdir)||a.tenor-b.tenor;
      });
      const count=rows.filter(r=>manual?r.status==='ok':priceable(r)).length;
      scenarioRows.clear();
      const id=r=>[r.a,r.adir,r.b,r.tenor].join('|');
      if(manual)for(const r of rows)if(r.status==='ok')scenarioRows.set(id(r),r);
      const c=doc.coverage||{};
      const notes=Object.entries(c).filter(([key,v])=>['number','string'].includes(typeof v)&&!['reason','note'].includes(key))
        .map(([key,v])=>'<span>'+text(key.replace(/_/g,' '))+' '+text(v)+'</span>').join(' · ');
      body.innerHTML=controls+'<div class="hy-section-head"><h2>Implied minus realised joint HR</h2>'+meta(fmt(count,0)+(manual?' cells available for scenarios':' priced directional cells')+' · '+text(index.as_of))+'</div>'+
        '<p class="hy-meta">DTCC ATM proxy from three option medians with the same trade date and expiry. The model assumes flat smiles. Negative gaps mean the model assigns a lower joint probability than the historical frequency.</p>'+
        (notes?'<details class="hy-history"><summary>Quote coverage</summary><p class="hy-meta">'+notes+'</p></details>':'')+
        (manual?'<p class="hy-note">Hypothetical F/S scenario. Open a priced pair and enter both forward-to-spot ratios. Results stay in this row and are excluded from market rankings.</p>':'')+
        (state.imBasis==='forward'?'<p class="hy-note">Forward basis requires matched F/S ratios for both legs. Missing forwards leave this model unavailable.</p>':'')+
        (rows.length?'<div class="hy-list">'+rows.slice(0,visible).map((r,i)=>{
          const h=hist(r),im=model(r),activeQuote=r.status==='ok';
          const bad=!activeQuote?text(r.status==='stale'?(r.reason||'Stale comparison'):'No implied'):(manual?'Enter scenario ratios':im==null?'No forward basis':'');
          const latest=r.realised_end||r.end||null;
          return '<details class="hy-row" data-imrow="'+text(id(r))+'"><summary><span class="hy-head"><span class="hy-rank">'+(i+1)+'</span><span class="hy-name">'+text(r.a)+' '+text(r.adir)+' / '+text(r.b)+' '+text(r.bdir||'—')+' · '+evTenorLabel(r.tenor)+'</span></span>'+
            metrics([['Implied',activeQuote?fraction(im):'—'],['Realised',fraction(h)],['Gap',priceable(r)?deltaFmt(gap(r),'conditional'):'—'],['Implied ρ',activeQuote?fmt(r.rho,2):'—']])+
            '<span class="hy-meta">'+(bad?warn(bad)+' · ':'')+'Option date '+text(r.quote_date||'—')+' · expiry '+text(r.expiry||'—')+' · realised through '+text(latest||'unavailable')+fixingLabel(latest,r.a,r.b)+pairLag(latest,r.a,r.b)+
            ' '+reasonNote(r.a,r.b)+'</span></summary>'+
            (r.reason?'<p class="hy-meta">'+text(r.reason)+'</p>':'')+
            table('Realised comparison',['Full','2Y','1Y'],[[fraction(r.realised_full),fraction(r.realised_2y),fraction(r.realised_1y)]])+
            table('Matched ATM volatility marks',['Leg','Annual IV','Prints'],[[text(r.a),fraction(r.iv_a),fmt(r.n_a,0)],[text(r.b),fraction(r.iv_b),fmt(r.n_b,0)],[text(r.cross||'—'),fraction(r.iv_cross),fmt(r.n_cross,0)]])+
            '<p class="hy-meta">Thresholds '+text(r.a)+' '+fmt(r.amove,2)+'%, '+text(r.b)+' '+fmt(r.bmove,2)+'%. Spot convention '+text(r.spot_timing||'unavailable')+' · value date '+text(r.value_date||'—')+'. '+(state.imBasis==='forward'?'F/S ratios '+fmt(r.forward_ratio_a,5)+' and '+fmt(r.forward_ratio_b,5)+'.':manual?'Model uses forward ratios you enter.':'Spot basis sets each expected terminal spot ratio to 1.')+'</p>'+(manual&&activeQuote?scenarioInputs(r):'')+'</details>';
        }).join('')+'</div>'+(rows.length>visible?'<button class="hy-next" type="button" data-action="more">Show next '+Math.min(15,rows.length-visible)+'</button>':''):
        '<p class="hy-note" role="status">No current priced gaps for these filters. Choose “One USD leg · coverage” to inspect missing or stale inputs.</p>');
    }
    function method(body) {
      const sources=[...assets.values()], stale=sources.filter(x=>x.stale).length;
      const catalog=index.related?.reasons||{}, related=index.related?.pairs||{};
      const universePairs=sources.length*(sources.length-1)/2;
      const about=[
        ['Lift','Joint HR divided by the product of the two marginal hit rates on the same windows. A lift of 1 matches independence. Default scanner ranks require joint HR ≥ 3% and n_eff ≥ 8.'],
        ['Evolving','Changes in lift or conditional HR compare recent entry cohorts to full history at fixed full-sample thresholds. The circular moving-block intervals resample paired observations in tenor-length blocks. A change is significant when its interval excludes zero.'],
        ['Implied gaps','ATM traded FX volatilities in original quote directions and a matched cross determine correlation, subject to the triangle inequalities. The model is bivariate lognormal at the displayed strikes. Spot uses expected S(T)/S(0) = 1. Forward uses observed F/S for each leg when available. Manual F/S explicitly labels a local hypothetical result. Dates and print counts appear on expansion.'],
        ['Joint HR','Both strikes hit at expiry, divided by matched windows. Independence multiplies the two matched marginal hit rates. Gain is their difference in percentage points.'],
        ['Conditional HR','Joint hits divided by anchor hits. The candidate side follows its more frequent marginal direction; a binary search calibrates its strike to a target hit rate in the same lookback. Expand a row for signed candidate outcomes and the separate past-year fit.'],
        ['Samples','n counts overlapping windows (anchor-hit windows for conditional HR). n_eff estimates independent information with serial correlation through tenor minus one.'],
        ['App','Spot-referenced strike, same-lookback calibration and Wilson interval. Thin co-mover regime or past-year samples use the full HR where labelled.'],
        ['Fixes','Displays the paired circular block-bootstrap interval on the same fitted rows. Thin subset rates are unavailable. Walk-forward calibration, forward strikes and clock-matched pricing are outside this grid.'],
        ['Regime','DXY versus its 50-session average, VIX band, US 10Y minus 2Y slope band, and S&P 500 versus its 50-session average. The regime HR uses historical matching starts.'],
        ['Directional','Uses each leg’s start-date realised volatility and calendar-month windows. Highest joint HR and largest gain can select different partners.'],
        ['Rarity','The percentile of the latest point’s distance to its nearest historical neighbours. A high reading means that combination was sparsely observed.']
      ];
      body.innerHTML='<h2>Method & coverage</h2>'+table('Reading the results',['Measure','Definition'],about)+
        '<section class="hy-section"><h2>Related pairs</h2><p>'+fmt(universePairs-Object.keys(related).length,0)+' of '+fmt(universePairs,0)+' distinct pairs remain in the default universe after the following screens. Shared USD on opposite sides and spreads sharing a declared leg can remain eligible. The Evolving spread filter is separate and leaves the original rankings intact.</p>'+
        table('Excluded pairs by reason · a pair can have several reasons',['Reason','Distinct pairs'],Object.entries(catalog).map(([code,name])=>[text(name)+' <code>'+text(code)+'</code>',fmt(Object.values(related).filter(x=>x.includes(code)).length,0)]))+'</section>'+
        '<div class="hy-section-head"><h2>Source dates</h2>'+meta(fmt(sources.length,0)+' instruments · '+(stale?warn(fmt(stale,0)+' stale'):'0 stale'))+'</div>'+
        '<div class="hy-sources">'+table('Latest observation for each instrument',['Asset','Source / fixing','Observation dates','Status'],sources.map(r=>[
          text(r.symbol),text(r.provider||'Unavailable')+(r.fixing?'<div class="hy-meta">'+text(r.fixing)+'</div>':'')+
          (r.fx_coverage?.rows?'<div class="hy-meta">'+text(window.MacroDeskFxCoverage?.(r) || '')+'</div>':''),
          text(r.last_date||'—')+fixingLabel(r.last_date,r.symbol)+(window.MacroDeskLagLabel?.(r.last_date,r.symbol)?' · '+window.MacroDeskLagLabel(r.last_date,r.symbol):'')+(r.first_date?'<div class="hy-meta">From '+text(r.first_date)+'</div>':''),
          (r.stale?warn('Stale'+(r.status&&r.status!=='stale'?' · '+text(r.status):'')):text(r.status||'current'))+
          (r.error?'<div class="hy-meta">'+(r.stale?'Source note':'History check')+' · '+text(r.error)+'</div>':'')]))+'</div>';
    }
    function scannerFallback(body,err) {
      body.innerHTML='<div class="hy-controls">'+search('anchor','Anchor','hy-assets')+select('direction','Anchor direction',directions)+'</div>'+
        inputList('hy-assets',[...assets.keys()])+errorBox('Anchor data unavailable. '+err.message);
    }
    async function recover(err,refreshAllowed,onError) {
      if(err instanceof SnapshotChanged) {
        cache.clear();shard=null;shardKey='';impliedSummary=null;nonce=Date.now();
        if(refreshAllowed){await start(false);return;}
      }
      onError(err);
    }
    async function paint(refreshAllowed=true) {
      if(!alive()) return;
      const revision=++seq, current=()=>alive()&&revision===seq, body=shell();
      if (state.view==='method') {method(body);return;}
      const version=index.build_id||index.as_of;
      if(state.view==='evolving'||state.view==='implied') {
        try {
          if(state.view==='evolving') await evolving(body,current,version);
          else await implied(body,current,version);
        } catch(err) {
          if(current())await recover(err,refreshAllowed,e=>{
            body.innerHTML=(state.view==='evolving'?evControls():impliedSummary?impliedControls(impliedSummary):'')+errorBox('Analysis unavailable. '+e.message);
          });
        }
        return;
      }
      if(state.view==='directional') {
        if(!index.monitor_universe.includes(state.pa)) state.pa=index.monitor_universe[0]||'';
        if(!index.monitor_universe.includes(state.pb)) state.pb=index.monitor_universe.find(s=>s!==state.pa)||'';
        pattern=null;directional(body);
        if(!state.pa||!state.pb||state.pa===state.pb)return;
        const [a,b]=[state.pa,state.pb].sort();
        try {
          const pair=await request('pairs/'+encodeURIComponent(a)+'__'+encodeURIComponent(b)+'.json',version,nonce);
          if(!current())return;
          if(pair.a!==a||pair.b!==b||(pair.build_id&&pair.build_id!==index.build_id))throw new SnapshotChanged('Data publication is in progress. Retry in a moment.');
          pattern=pair;
          body.querySelector('[data-pattern-result]').innerHTML=showPattern(pattern);
        } catch(err) {if(current())await recover(err,refreshAllowed,e=>{body.querySelector('[data-pattern-result]').innerHTML=errorBox('Pair history unavailable. '+e.message);});}
        return;
      }
      const id=state.anchor+'_'+state.direction;
      if (shard && shardKey===id) {scanBody(body);return;}
      body.innerHTML='<p role="status">Loading '+text(state.anchor)+' '+text(state.direction)+'…</p>';
      try {
        const result=await request('anchors/'+encodeURIComponent(id)+'.json',version,nonce);
        if(!current())return;
        if(result.anchor!==state.anchor||result.direction!==state.direction||(result.build_id&&result.build_id!==index.build_id))
          throw new SnapshotChanged('Data publication is in progress. Retry in a moment.');
        if(result.as_of!==index.as_of) throw new SnapshotChanged('Data publication is in progress. Retry in a moment.');
        if(!Array.isArray(result.rows))throw Error('Unsupported anchor format.');
        await odds;
        if(!current())return;
        shard=result;shardKey=id;scanBody(body);
      } catch(err){if(current())await recover(err,refreshAllowed,e=>scannerFallback(body,e));}
    }
    function change(event) {
      const control=event.target, key=control.dataset.key;
      if(!key || !Object.hasOwn(initial,key)) return;
      let value=control.type==='checkbox'?(control.checked?'show':'hide'):control.value;
      if(['anchor','evAnchor','pa','pb'].includes(key)) {
        value=findAsset(value,['anchor','evAnchor'].includes(key)?[...assets.keys()]:index.monitor_universe);
        if(!value) {
          control.setCustomValidity('Choose an asset from the listed symbols.');control.reportValidity();return;
        }
        control.setCustomValidity('');
      }
      if (key==='anchor') state.strike='';
      state[key]=String(value);visible=15;evVisible=50;expanded='';save();paint();
    }
    function click(event) {
      const button=event.target.closest('button');
      if(!button||!el.contains(button))return;
      if(button.dataset.view && Object.hasOwn(SECTIONS,button.dataset.view)){
        state.view=button.dataset.view;visible=15;expanded='';save();paint();
      } else if(button.dataset.action==='scenario') {
        const d=button.closest('[data-imrow]'),r=scenarioRows.get(d?.dataset.imrow),out=d?.querySelector('output');
        if(!r||!out)return;
        const fx=[...d.querySelectorAll('[data-forward]')].map(x=>x.valueAsNumber);
        if(fx.length!==2||fx.some(x=>!Number.isFinite(x)||x<=0)){out.textContent='Enter a positive finite F/S ratio for each leg.';return;}
        const prob=scenarioJoint(r,...fx),real=r['realised_'+state.imPeriod];
        out.textContent='Hypothetical joint HR '+fraction(prob)+' · gap versus realised '+deltaFmt(Number.isFinite(real)?prob-real:null,'conditional');
      } else if(button.dataset.action==='retry') {
        if(index) paint();else start();
      } else if(button.dataset.action==='more'){visible+=15;paint();}
      else if(button.dataset.action==='ev-mode'&&['rank','attention','shifts'].includes(button.dataset.mode)){state.evMode=button.dataset.mode;evVisible=50;save();paint();}
      else if(button.dataset.action==='ev-side'&&['strengthening','breaking_down'].includes(button.dataset.side)){state.evSide=button.dataset.side;evVisible=50;save();paint();}
      else if(button.dataset.action==='ev-sort'&&button.dataset.col){
        if(state.evSort===button.dataset.col)state.evDesc=state.evDesc==='1'?'0':'1';else{state.evSort=button.dataset.col;state.evDesc='1';}
        save();paint();
      } else if(button.dataset.action==='ev-more'){evVisible+=50;paint();}
    }
    async function start(refreshAllowed=true) {
      const revision=++seq;
      el.innerHTML='<article class="hy"><h1>Hybrid</h1><p role="status">Loading market snapshot…</p></article>';
      try {
        const result=await request('hybrid.json',null,nonce);
        if(!alive()||revision!==seq)return;
        if(!Array.isArray(result.universe)||!result.as_of)throw Error('Invalid market snapshot.');
        index=result;assets=new Map(index.universe.map(r=>[r.symbol,r]));
        if(!assets.has(state.anchor))state.anchor=assets.has('AUDUSD')?'AUDUSD':assets.keys().next().value;
        // A link from another tab opens its pair in Directional.
        const x=window.MacroDeskAttention?.take?.('hybrid')?.x, sides={'1':'up','-1':'down','0':'flat'};
        const known=s=>index.monitor_universe?.includes(s);
        if(x&&known(x.a)&&known(x.b)) {
          Object.assign(state,{view:'directional',pa:x.a,pb:x.b,sa:sides[x.adir]||'flat',sb:sides[x.bdir]||'flat'});
          save();
        }
        await paint(refreshAllowed);
      } catch(err){if(alive())el.innerHTML='<article class="hy"><h1>Hybrid</h1>'+errorBox('Could not load the market snapshot. Check your connection and retry.')+'</article>';}
    }
    // The scores element is shared with Countries and other tabs. Attach to its
    // replaceable child wrapper so a future render never inherits these handlers.
    const host=document.createElement('div');el.replaceChildren(host);el=host;
    host.addEventListener('click',click);host.addEventListener('change',change);
    host.addEventListener('input',e=>{if(e.target.tagName==='INPUT')e.target.setCustomValidity('');});
    return start();
  }
  window.MacroDeskHybrid={render};
})();
