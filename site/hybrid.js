/* Macro Desk Hybrid. Reads only precomputed aggregates from the data branch. */
(() => {
  'use strict';
  const BASE = 'https://raw.githubusercontent.com/mayank201181/Claudemacrotrades/hybrid-data/';
  const TENOR = {21:'1M',42:'2M',63:'3M',126:'6M',252:'1Y'};
  const SECTIONS = {co:'Co-Movers', cond:'Cond Prob', directional:'Directional', method:'Method'};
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
    const task=fetch(url,{cache:'no-cache',credentials:'omit'}).then(async r=>{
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
  async function render(el,{esc,store,active}) {
    const token=++visit;
    const alive=()=>token===visit && active();
    const text=x=>esc(String(x ?? ''));
    const initial={view:'co',anchor:'AUDUSD',direction:'down',tenor:'63',strike:'',target:'match',method:'app',
      group:'USDCNH|up',pa:'AUDUSD',pb:'USDCNH',sa:'down',sb:'flat',period:'1'};
    let saved={};
    try {saved=JSON.parse(store('hybrid.filters.v1') || '{}') || {};} catch {}
    const state=Object.assign({},initial,...Object.keys(initial).filter(k=>typeof saved[k]==='string').map(k=>({[k]:saved[k]})));
    if (!Object.hasOwn(SECTIONS,state.view)) state.view='co';
    if (!['up','down'].includes(state.direction)) state.direction='down';
    if (!['app','fix'].includes(state.method)) state.method='app';
    let seq=0, nonce=0, index, assets, shard, shardKey='', visible=15, expanded='', pattern;
    const save=()=>store('hybrid.filters.v1', JSON.stringify(state));
    const options=(xs,current)=>xs.map(([value,label])=>'<option value="'+text(value)+'"'+(String(value)===String(current)?' selected':'')+'>'+text(label)+'</option>').join('');
    const select=(key,label,items)=>'<label>'+text(label)+'<select data-key="'+key+'">'+options(items,state[key])+'</select></label>';
    const search=(key,label,list)=>'<label>'+label+'<input type="search" data-key="'+key+'" list="'+list+'" value="'+text(state[key])+'" spellcheck="false" autocapitalize="characters" autocomplete="off"></label>';
    const meta=s=>'<span class="hy-meta">'+s+'</span>';
    const warn=s=>'<span class="hy-warn">'+s+'</span>';
    const metrics=pairs=>'<dl class="hy-metrics">'+pairs.map(([k,v])=>'<div><dt>'+k+'</dt><dd>'+v+'</dd></div>').join('')+'</dl>';
    const table=(caption,heads,rows)=>'<div class="hy-wrap"><table><caption>'+text(caption)+'</caption><thead><tr>'+heads.map(x=>'<th scope="col">'+x+'</th>').join('')+'</tr></thead><tbody>'+rows.map(r=>'<tr>'+r.map(x=>'<td>'+x+'</td>').join('')+'</tr>').join('')+'</tbody></table></div>';
    const symbol=s=>assets.get(s)?.name || s;
    const unit=s=>assets.get(s)?.unit || '%';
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
    function pages() {
      return '<nav aria-label="Hybrid views">'+Object.entries(SECTIONS).map(([key,label])=>'<button type="button" data-view="'+key+'" aria-pressed="'+(state.view===key)+'">'+label+'</button>').join('')+'</nav>';
    }
    function shell() {
      el.innerHTML='<article class="hy" aria-label="Hybrid pair analysis"><header><h1>Hybrid</h1>'+meta('Data as of '+text(index.as_of))+'</header>'+pages()+'<section class="hy-body" aria-label="'+SECTIONS[state.view]+'"></section></article>';
      return el.querySelector('.hy-body');
    }
    function rating(r,conditional) {
      const d=conditional?r.a:r.n;
      return d>=1 ? r.j/d : null;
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
        select('method','Inference',[['app','App method · Wilson'],['fix','With fixes · block CI']])+'</div>'+inputList('hy-assets',[...assets.keys()]);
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
    function sampleLabel(conditional) {
      const name=conditional?'Anchor hits / n_eff':'n / n_eff';
      return state.method==='fix' ? '<span title="Bartlett HAC effective sample size with autocorrelation through tenor minus one">'+name+' (HAC)</span>' : name;
    }
    function summary(r,cand,rank,conditional) {
      const pA=ratio(r.a,r.n),pB=ratio(r.c,r.n),independence=100*pA*pB;
      const status=shard.candidate_status?.[r.ci], faded=assets.get(cand)?.stale || status?.stale;
      const extra=conditional ? [['1Y conditional',rate(r.j1,r.a1)],['Fitted move',fmt(r.move,2)+' '+text(unit(cand))]] :
        [['Past 1Y',subsetRate(r,'recent')],['Regime',subsetRate(r,'regime')]];
      return '<div class="hy-head"><span class="hy-rank">'+rank+'</span><span class="hy-name">'+text(cand)+' '+side(r.side)+'</span></div>'+
        metrics([[conditional?'Conditional HR':'Joint HR','<strong>'+rate(r.j,conditional?r.a:r.n)+'</strong>'],...extra,
                 [sampleLabel(conditional),fmt(conditional?r.a:r.n,0)+' / '+fmt(conditional?r.neffC:r.neffJ)],
                 ['95% CI',interval(r,conditional)]])+
        '<div class="hy-meta">Pair through '+day(r.last)+(faded?' · '+warn(status?.status==='carried_prior'?'carried statistics through '+text(status.statistics_as_of||'unavailable')+' · regime date '+text(status.regime_date||'unavailable'):'stale input'):'')+
          (conditional?' · target '+pct(100*r.target)+' · '+fmt(r.n,0)+' matched windows':
            ' · independent '+pct(independence)+' · gain '+points(100*rating(r,false)-independence))+'</div>';
    }
    function details(r,s,conditional) {
      const c=s.candidates[r.ci], other=s.rows.filter(v=>v.ci===r.ci&&v.ki===r.ki&&v.hi===r.hi&&v.n>=50&&(!conditional||v.a>=10)).sort((a,b)=>a.ti-b.ti);
      const bits=[['Tenor','Partner side','Fitted move',conditional?'Conditional':'Joint','n','n_eff','95% CI'],
        other.map(v=>[text(TENOR[s.tenors[v.ti]]),side(v.side),fmt(v.move,2)+' '+text(unit(c)),rate(v.j,conditional?v.a:v.n),fmt(conditional?v.a:v.n,0),fmt(conditional?v.neffC:v.neffJ),interval(v,conditional)])];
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
      const rows=s.rows.filter(r=>r.ti===f.ti&&r.ki===f.ki&&r.hi===f.hi&&r.n>=50&&(!cond||r.a>=10)&&rating(r,cond)!=null)
        .sort((a,b)=>rating(b,cond)-rating(a,cond)||s.candidates[a.ci].localeCompare(s.candidates[b.ci]));
      const st=assets.get(state.anchor);
      body.innerHTML=scannerControls(s)+'<div class="hy-section-head"><h2>'+ (cond?'Conditional hit rates':'Joint hit rates')+'</h2>'+
        meta(fmt(rows.length,0)+' candidates · history from '+text(s.history_start||'unavailable'))+'</div>'+
        '<p class="hy-meta">Anchor '+text(symbol(state.anchor))+' through '+text(s.observation_date || st?.last_date || 'unavailable')+
        (st?.stale||s.anchor_status?.stale?' · '+warn('stale'):'')+' · regime snapshot '+text(s.regime_date||'unavailable')+
        ((Date.parse(index.as_of)-Date.parse(s.regime_date))/86400000>7?' · '+warn('stale regime snapshot'):'')+'</p>'+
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
        ' ('+fmt(w['move_'+b],2)+' '+text(unit(state.pb))+') through '+text(w.end)+'. '+
        (aNow===state.sa&&bNow===state.sb?'The latest window matches.':'The latest window differs from the selected pattern.')+
        (w.stale?' '+warn('Stale observation.'):'')+'</p><p class="hy-meta">'+fmt(count,0)+' of '+fmt(w.n,0)+' matched windows. Flat means |move| ≤ '+fmt(flat,2)+' window σ. Rarity ranks the latest observed moves.</p></div>';
    }
    function directional(body) {
      const best=index.best_partners||[];
      const groups=[...new Set([...(index.patterns||[]),...best].map(r=>r.anchor+'|'+r.anchor_direction))];
      if(!groups.includes(state.group)) state.group=groups[0]||'';
      const partners=best.filter(r=>r.anchor+'|'+r.anchor_direction===state.group).sort((a,b)=>a.rank-b.rank);
      const unusual=index.unusual_now||[];
      const today=index.today;
      body.innerHTML=(today?.headline?'<div class="hy-section"><h2>'+text(today.headline)+'</h2><p>'+text(today.reading||'')+'</p>'+(today.coverage?'<div class="hy-meta">'+text(today.coverage)+'</div>':'')+'</div>':'')+
        '<section class="hy-section"><h2>Pattern lookup</h2>'+patternControls()+'<div data-pattern-result aria-live="polite">'+
        (state.pa===state.pb?showPattern(null):pattern?showPattern(pattern):'<p class="hy-meta">Loading pair history…</p>')+'</div></section>'+
        '<section class="hy-section"><div class="hy-section-head"><h2>Best partners</h2>'+meta('3M · 1σ on each leg')+'</div>'+
        '<div class="hy-controls">'+select('group','Anchor & direction',groups.map(k=>[k,k.split('|').join(' ')]))+'</div>'+
        (partners.length?'<div class="hy-list">'+partners.map(r=>
          '<details class="hy-row"><summary><div class="hy-head"><span class="hy-rank">'+fmt(r.rank,0)+'</span><span class="hy-name">'+text(r.partner)+' '+text(r.partner_direction)+'</span></div>'+
          metrics([['Full joint','<strong>'+pct(r.joint_full_pct)+'</strong>'],['Independent',pct(r.independent_full_pct)],['Gain',points(r.gain_full_pp)],['3Y joint',pct(r.joint_3y_pct)],['n / n_eff',fmt(r.n_full,0)+' / '+fmt(r.n_eff)]])+'</summary>'+
          table('Same direction in both samples',['Sample','Joint','Independent','Gain','Windows'],[
            ['Full',pct(r.joint_full_pct),pct(r.independent_full_pct),points(r.gain_full_pp),fmt(r.n_full,0)],
            ['3Y',pct(r.joint_3y_pct),pct(r.independent_3y_pct),points(r.gain_3y_pp),fmt(r.n_3y,0)]])+
          '<p class="hy-meta">Pair through '+text(r.pair_end||'unavailable')+(r.stale?' · '+warn('stale'):'')+'</p></details>').join('')+'</div>' :'<p class="hy-meta">No eligible anchor rankings.</p>')+'</section>'+
        '<section class="hy-section"><h2>Unusual now</h2>'+(unusual.length?'<ol class="hy-brief">'+unusual.map(r=>'<li><b>'+text(r.a)+' / '+text(r.b)+'</b> · '+text(r.reading)+' '+meta('Rarity '+fmt(r.rarity_pct)+' percentile · '+text(r.end))+'</li>').join('')+'</ol>':'<p class="hy-meta">No current pair met the rarity cutoff.</p>')+'</section>';
    }
    function method(body) {
      const sources=[...assets.values()], stale=sources.filter(x=>x.stale).length;
      const about=[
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
        '<div class="hy-section-head"><h2>Source dates</h2>'+meta(fmt(sources.length,0)+' instruments · '+(stale?warn(fmt(stale,0)+' stale'):'0 stale'))+'</div>'+
        '<div class="hy-sources">'+table('Latest observation for each instrument',['Asset','Source / fixing','Observation dates','Status'],sources.map(r=>[
          text(r.symbol),text(r.provider||'Unavailable')+(r.fixing?'<div class="hy-meta">'+text(r.fixing)+'</div>':''),
          text(r.last_date||'—')+(r.first_date?'<div class="hy-meta">From '+text(r.first_date)+'</div>':''),
          (r.stale?warn('Stale'+(r.status&&r.status!=='stale'?' · '+text(r.status):'')):text(r.status||'current'))+
          (r.error?'<div class="hy-meta">'+(r.stale?'Source note':'History check')+' · '+text(r.error)+'</div>':'')]))+'</div>';
    }
    function scannerFallback(body,err) {
      body.innerHTML='<div class="hy-controls">'+search('anchor','Anchor','hy-assets')+select('direction','Anchor direction',directions)+'</div>'+
        inputList('hy-assets',[...assets.keys()])+errorBox('Anchor data unavailable. '+err.message);
    }
    async function recover(err,refreshAllowed,onError) {
      if(err instanceof SnapshotChanged) {
        cache.clear();shard=null;shardKey='';nonce=Date.now();
        if(refreshAllowed){await start(false);return;}
      }
      onError(err);
    }
    async function paint(refreshAllowed=true) {
      if(!alive()) return;
      const revision=++seq, current=()=>alive()&&revision===seq, body=shell();
      if (state.view==='method') {method(body);return;}
      const version=index.build_id||index.as_of;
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
        shard=result;shardKey=id;scanBody(body);
      } catch(err){if(current())await recover(err,refreshAllowed,e=>scannerFallback(body,e));}
    }
    function change(event) {
      const control=event.target, key=control.dataset.key;
      if(!key || !Object.hasOwn(initial,key)) return;
      let value=control.value;
      if(['anchor','pa','pb'].includes(key)) {
        value=findAsset(value,key==='anchor'?[...assets.keys()]:index.monitor_universe);
        if(!value) {
          control.setCustomValidity('Choose an asset from the listed symbols.');control.reportValidity();return;
        }
        control.setCustomValidity('');
      }
      if (key==='anchor') state.strike='';
      state[key]=String(value);visible=15;expanded='';save();paint();
    }
    function click(event) {
      const button=event.target.closest('button');
      if(!button||!el.contains(button))return;
      if(button.dataset.view && Object.hasOwn(SECTIONS,button.dataset.view)){
        state.view=button.dataset.view;visible=15;expanded='';save();paint();
      } else if(button.dataset.action==='retry') {
        if(index) paint();else start();
      } else if(button.dataset.action==='more'){visible+=15;paint();}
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
        await paint(refreshAllowed);
      } catch(err){if(alive())el.innerHTML='<article class="hy"><h1>Hybrid</h1>'+errorBox('Market snapshot unavailable. '+err.message)+'</article>';}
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
