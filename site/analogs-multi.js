/* User-selected joint comparisons. Only the public books for the chosen
   markets go over the network. Directions and sizing stay on the device. */
(() => {
  'use strict';
  const DURATIONS = {2:1.9, 5:4.5, 10:8.5, 30:17};
  const penalties = [0.25, 0.5, 1, 2];
  const finite = Number.isFinite;
  const presets = [
    ['Equal-vol trio','SPX','US10Y','DXY'],
    ['60/40','SPX','US10Y'],
    ['Stagflation','SPX','US10Y','BRENT'],
    ['Dollar smile','SPX','DXY','GOLD'],
    ['Japan','NKY','USDJPY','JP10Y'],
    ['Korea','KOSPI','USDKRW','US10Y'],
    ['AI capex','SOX','US10Y','DXY']
  ];
  function makeLeg(symbol,direction=1) {
    const tenor = /^[A-Z]{2}(2|5|10|30)Y(?:_ZC)?$/.exec(symbol)?.[1];
    return {symbol,direction,duration:DURATIONS[tenor]};
  }
  function preset(i,assets) {
    const legs=presets[i].slice(1).map(s=>makeLeg(s==='SOX' && !assets.get(s)?.packed?'NDX':s));
    if (i===1) legs.forEach((l,j)=>l.weight=[60,40][j]);
    return {legs,mode:i===1?'custom':'eqvol',target:10,active:0};
  }
  const issue = m=>m?.projected?'Only the SPX projection is public for this spread.'
    : !m?.rev ? m?.issue||'No usable daily history.' : !m.packed?'This edition has no joint history.':'';
  const type = (l,meta)=>l.duration!=null?'bond':
    ['Volatility','Rates'].includes(meta?.group)?'level':'price';
  const number = raw=>typeof raw==='string' && /^[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:e[+-]?\d+)?$/i.test(raw.trim())
    && finite(+raw) ? +raw : NaN;
  const asPct = value=>finite(value)?value.toFixed(2)+'%':'—';

  // Accept the simple query form too. Copy only the allowlisted display
  // settings into a fresh signed-in URL. The fragment stays out of HTTP logs.
  const fields=['legs','w','weights','target','dur','win','method','penalty','fwd','full','plot','scale','native'];
  function fromLink(s,params,menus) {
    const ids=params.get('legs').split(',');
    if (![2,3].includes(ids.length) || !ids.every(v=>/^[A-Z0-9_]{1,32}:[LS]$/.test(v))) return false;
    const legs=ids.map(v=>makeLeg(v.slice(0,-2),v.endsWith(':S')?-1:1));
    const names=legs.map(l=>l.symbol);
    if (new Set(names).size!==legs.length || names.includes('BASKET')) return false;
    const get=(k,fallback)=>params.has(k)?params.get(k):fallback;
    const target=number(get('target','10')), mode=get('w','eqvol'), plot=get('plot',names[0]);
    const penalty=number(get('penalty','0.5'));
    if (!(target>0) || !penalties.includes(penalty) || !['eqvol','custom'].includes(mode) ||
        !(plot==='portfolio'||names.includes(plot))) return false;
    const durations=params.get('dur')?.split(','), weights=params.get('weights')?.split(',');
    if (durations && durations.length!==legs.length) return false;
    if (mode==='custom' && weights?.length!==legs.length) return false;
    for (const [i,l] of legs.entries()) {
      if (l.duration!=null && durations) {
        l.duration=number(durations[i]);
        if (!(l.duration>0)) return false;
      }
      if (mode==='custom') {
        l.weight=number(weights[i]);
        if (!finite(l.weight) || l.weight*l.direction<0) return false;
      }
    }
    for (const [key,menu] of Object.entries(menus)) {
      if (params.has(key) && !Object.hasOwn(menu,params.get(key))) return false;
    }
    Object.assign(s,{legs,mode,target,penalty,book:plot==='portfolio',active:Math.max(0,names.indexOf(plot)),
      win:get('win',s.win),method:get('method',s.method),fwd:get('fwd',s.fwd),full:get('full')==='1',
      rescale:get('scale')==='rescaled',native:get('native')==='1'});
    return true;
  }
  function address(s) {
    const url=new URL(location.pathname,location.origin);
    url.searchParams.set('view','analogs');
    const q=new URLSearchParams();
    q.set('legs',s.legs.map(l=>l.symbol+':'+(l.direction<0?'S':'L')).join(','));
    q.set('w',s.mode);
    if (s.mode==='custom') q.set('weights',s.legs.map(l=>l.weight).join(','));
    else q.set('target',s.target);
    if (s.legs.some(l=>l.duration!=null)) q.set('dur',s.legs.map(l=>l.duration??'').join(','));
    q.set('win',s.win); q.set('method',s.method); q.set('fwd',s.fwd);
    // Compare uses this weight even when a different method is selected.
    if (s.method==='comove' || s.penalty!==0.5) q.set('penalty',s.penalty);
    if (s.full) q.set('full','1');
    q.set('plot',s.book?'portfolio':s.legs[s.active].symbol);
    if (s.rescale) q.set('scale','rescaled');
    if (s.native) q.set('native','1');
    url.hash=q.toString().replaceAll('%3A',':').replaceAll('%2C',',');
    return url;
  }

  function create({e,day,isoDay,signed,ageTag,updateAges,plot,read,historyLeg,windows,methods,horizons,
                   scrollToSection,episodeList,focusRank,refresh}) {
    const math=window.AnalogsPortfolio;
    const menus={win:windows,method:{...methods,comove:'Path + co-movement'},fwd:horizons};
    const defaults=()=>({...preset(0),win:'120',method:'vol',penalty:0.5,fwd:'60',native:false,book:false,rescale:false,full:false});
    const s=defaults();
    const start=new URL(location.href);
    const params=start.hash.startsWith('#legs=')?new URLSearchParams(start.hash.slice(1)):start.searchParams;
    const linked=start.searchParams.get('view')==='analogs' && params.has('legs');
    let badLink=linked && !fromLink(s,params,menus);
    const base=new URL(start);
    if (linked) {
      fields.forEach(k=>base.searchParams.delete(k));
      if (base.hash.startsWith('#legs=')) base.hash='';
    }
    const canSet=!base.hash && (!base.search || base.searchParams.get('view')==='analogs');
    const setURL=to=>{
      // The gate keeps a shared link's key in the address (app.js, keepKey). A copied link never carries it.
      const url=new URL(to), k=new URLSearchParams(location.search).get('k');
      if (k) url.searchParams.set('k',k);
      if (canSet && (!location.hash || location.hash.startsWith('#legs=')) && url.href!==location.href) {
        try { history.replaceState(history.state,'',url.href); } catch { /* Explicit copy still works. */ }
      }
    };
    const clearLink=()=>setURL(base);
    let cancel,chartStop,draft;
    function follow() {
      draft=null;
      Object.assign(s,defaults());
      badLink=!fromLink(s,new URLSearchParams(location.hash.slice(1)),menus);
    }
    const results=new Map(), scans=new Map();
    let jump;
    function stop() {
      cancel?.();
      chartStop?.();
      chartStop=null;
    }
    function search(query,status) {
      return new Promise((resolve,reject)=>{
        const worker=new Worker('analogs-worker.js');
        function finish(value) {
          cancel=null;
          worker.terminate();
          resolve(value);
        }
        cancel=()=>finish(null);
        worker.onerror=()=>{
          cancel=null;
          worker.terminate();
          reject(Error('Worker unavailable'));
        };
        worker.onmessage=({data})=>{
          if (finite(data.progress)) {
            status.textContent='Matching common sessions · '+data.progress+'%';
          } else finish(data);
        };
        worker.postMessage(query);
      });
    }

    const button=(action,label,v,selected,disabled=false)=>
      `<button data-ma="${action}" data-v="${e(v)}"${selected==null?'':` aria-pressed="${!!selected}"`}${disabled?' disabled':''}>${e(label)}</button>`;
    const select=(key,values,current,label)=>`<div class="ag-seg" role="group" aria-label="${label}">${
      Object.entries(values).map(([k,text])=>button(key,text,k,k===String(current))).join('')}</div>`;

    function isPreset(i,assets) {
      const {legs,mode}=preset(i,assets);
      return legs.length===s.legs.length && mode===s.mode &&
        legs.every((l,k)=>l.symbol===s.legs[k].symbol && s.legs[k].direction===1 &&
          (mode!=='custom'||l.weight===s.legs[k].weight));
    }
    function inputs(assets) {
      const rows=s.legs.map((l,i)=>{
        const m=assets.get(l.symbol), problem=issue(m);
        const tag=problem?'Unavailable':l.type==='bond'?'Bond':l.type==='level'?'Match only':'';
        return `<div class="ag-pick-row">
          <button class="ag-leg-id" data-ma="find" data-v="${i}" aria-label="Find leg ${i+1} · ${e(l.symbol)}">
            <b>${e(l.symbol)}</b>${tag?`<small class="${problem?'ag-stale':''}">${tag}</small>`:''}</button>
          <div class="ag-seg" role="group" aria-label="${e(l.symbol)} direction">
            ${button('long','Long',i,l.direction>0)}${button('short','Short',i,l.direction<0)}</div>
          ${s.legs.length>2?`<button data-ma="remove" data-v="${i}" aria-label="Remove ${e(l.symbol)}">×</button>`:''}
        </div>`;
      }).join('');
      const presetButtons=presets.map(([label],i)=>button('preset',label,i,isPreset(i,assets))).join('');
      return `<div class="ag-presets" role="group" aria-label="Multi-asset presets">${presetButtons}</div>
        <div class="ag-leg-list">${rows}</div>
        <div class="ag-row ag-ma-actions">
          ${s.legs.length<3?button('find','+ Add leg',s.legs.length):s.legs.some(l=>l.type==='bond')?
            '<span>Long bond = yield ↓</span>':'<span>Equal weight in match</span>'}
          <button data-ma="results">Results ↓</button>
          <button data-ma="copy">Copy view</button>
        </div>
        <div class="ag-picker-results" hidden></div>
        <div class="ag-share-note" role="status"></div>
        <div class="ag-groups ag-ma-groups">${Object.entries(menus).map(([key,menu],i)=>{
          const label=['Lookback','Method','Forward'][i];
          return `<div><span>${label}</span>${select(key,menu,s[key],label)}</div>`;
        }).join('')}</div>
        ${s.method==='comove'?`<label class="ag-penalty">Path gap + <select data-ma="penalty" aria-label="Co-movement weight">
          ${penalties.map(v=>`<option ${s.penalty===v?'selected':''}>${v}</option>`).join('')}</select>
          × 60d correlation gap</label>`:''}
        ${+s.fwd>60?`<label class="ag-ma-check"><input type="checkbox" data-ma="full" ${s.full?'checked':''}> Require full +${s.fwd} · rerank by availability</label>`:''}
        <div class="ag-match-info"></div><div class="ag-ma-panel"></div>`;
    }

    function findLeg(panel,position,assets) {
      const picked=new Set(s.legs.map(l=>l.symbol));
      panel.hidden=false;
      panel.innerHTML=`<div class="ag-row"><input type="search" aria-label="Find a leg"
        placeholder="Symbol, market or country" autocomplete="off">${button('close','Close','')}</div>
        <div class="ag-leg-menu"></div>`;
      const input=panel.querySelector('input'), menu=panel.querySelector('.ag-leg-menu');
      function filter() {
        const clean=v=>v.toUpperCase().replace(/[\s/]/g,'');
        const q=clean(input.value);
        const rows=[...assets.values()].filter(m=>m.symbol!=='BASKET' &&
          clean(m.symbol+' '+m.name+' '+m.group).includes(q));
        const priority=m=>m.symbol===q?-1:(issue(m)?8:0)+(picked.has(m.symbol)?4:0)+
          (m.symbol.startsWith(q)?1:2);
        rows.sort((a,b)=>priority(a)-priority(b));
        menu.innerHTML=rows.map(m=>{
          const leg=makeLeg(m.symbol), role=type(leg,m), missing=issue(m);
          const label=m.projected?'SPX only':missing?'Unavailable':picked.has(m.symbol)?'Selected':
            role==='level'?'Match only':role==='bond'?'Bond':m.group;
          return `<button data-ma="pick" data-position="${position}" data-v="${e(m.symbol)}"
            ${missing||picked.has(m.symbol)?'disabled':''}><span><b>${e(m.symbol)}</b> ${e(m.name)}</span>
            <small>${e(label)}</small></button>`;
        }).join('')||'<p>No markets found</p>';
        menu.scrollTop=0;
      }
      input.oninput=filter;
      input.onkeydown=ev=>{
        if (ev.key==='Escape') panel.hidden=true;
        // An exact match that is already selected or unavailable must not
        // fall through to a similarly named leg (e.g. US2Y vs US2Y10Y).
        if (ev.key==='Enter') menu.querySelector('button')?.click();
      };
      filter();
      input.focus();
    }

    function info(result,assets) {
      const close=isoDay(result.lines[0].dates.at(-1)), first=s.legs[0];
      const notes=s.legs.map(l=>{
        const m=assets.get(l.symbol);
        return `<p><b>${e(l.symbol)}</b> · ${e(day(m.last))} · ${e(m.source)}</p>`;
      }).join('');
      const turn=result.kind?`${result.width} sessions since the ${e(first.symbol)} ${first.type==='bond'?'yield ':''}${result.kind}. `:'';
      const penalty=s.method==='comove'?' The correlation gap is the RMS difference across the pairs.':'';
      return `<details class="ag-common"><summary>Common close · ${day(close)}</summary>
        <p>Joint history starts ${day(result.first)}. Each leg gets equal weight in the match. The first leg sets the turn. Switching sides or resizing the book preserves the dates. Replacing a leg resets sizing to equal-vol.</p>
        ${notes}</details><div class="ag-leg-ages">${s.legs.map(l=>`<span>${e(l.symbol)} ${ageTag(l.symbol,close)}</span>`).join('')}</div>
        <p>${turn}Common sessions only, no holiday fills.${penalty}</p>`;
    }

    const blocked=()=>s.legs.filter(l=>l.type==='level').map(l=>l.symbol);
    const nickname=l=>l.symbol+(l.type==='bond'?' bond':'');
    const pairCell=(leg,pair)=>`<th>${e(nickname(leg))}<br>${e(nickname(pair))}</th>`;
    function table(title,headers,rows,copy,key,open=true) {
      return `<details class="ag-joint ag-ma-table" data-table="${key}" ${open?'open':''}>
        <summary>${e(title)}</summary><div><table><thead><tr><th>Match</th>${headers}</tr></thead>
        <tbody>${rows.join('')}</tbody></table></div><p>${e(copy)}</p></details>`;
    }
    const dateCell=(l,i)=>`<th class="ag-line${i}"><i></i>${i?e(day(l.end)):'Reference'}</th>`;
    function pairs(result,lines) {
      const legs=s.legs;
      const header=legs.map((l,i)=>legs.slice(i+1).map(b=>pairCell(l,b)).join('')).join('');
      const values=result.lines.map(l=>{
        try { return math.correlations(l,legs); }
        catch { return Array(legs.length*(legs.length-1)/2).fill(null); }
      });
      const rows=values.map((row,i)=>`<tr class="${i?'':'ag-current'}">${dateCell(lines[i],i)}${
        row.map((v,j)=>`<td class="${v*values[0][j]<0?'ag-flip':''}">${signed(v,'',2)}</td>`).join('')}</tr>`);
      return table('60-session correlations',header,rows,
        'Long against long, before position signs. Bonds use price returns, so falling yields are positive. Shading marks a sign change from the reference.','pairs');
    }
    function jointMoves(result,lines,h) {
      const head=s.legs.map(l=>`<th>${e(l.symbol)}<br>${l.unit}</th>`).join('');
      const rows=result.lines.slice(1).map((line,i)=>`<tr>${dateCell(lines[i+1],i+1)}${
        line.moves.map((series,j)=>`<td>${signed(series[result.width+h],'',s.legs[j].unit==='bp'?1:2)}</td>`).join('')}</tr>`);
      return table('Market moves at +'+h,head,rows,
        'Quoted market moves before position signs. Rates are changes in yields or curve levels in bp.','moves',false);
    }
    function contributions(book,lines,h) {
      const head=s.legs.map(l=>`<th>${e(l.symbol)}</th>`).join('')+'<th>Book</th>';
      const order=[h,...Object.keys(horizons).map(Number).filter(n=>n!==h)];
      const panes=order.map(n=>{
        const rows=book.paths.slice(1).map((p,i)=>{
          const values=p.contributions[n];
          const row=values?[...values,values.reduce((a,b)=>a+b,0)]:Array(s.legs.length+1).fill(null);
          return `<tr>${dateCell(lines[i+1],i+1)}${row.map(v=>`<td>${signed(v,'')}</td>`).join('')}</tr>`;
        });
        return table('Leg contributions · +'+n,head,rows,
          '% of starting NAV. A dash means the episode ended before this horizon.','pnl'+n,h===n);
      });
      return panes.join('');
    }

    function covarianceRisk(book,lines) {
      if (!book.comparisons) return '';
      const rows = book.comparisons.map((v,i)=>{
        const title = `<b class="ag-line${i+1}">${e(day(lines[i+1].end))}</b>`;
        if (!v) return `<div>${title} · withheld, incomplete, singular or zero risk</div>`;
        const {i:a,j:b,pp} = v.largest;
        const pair = pp===0 ? 'No pair contribution' :
          `${e(s.legs[a].symbol)} × ${e(s.legs[b].symbol)} ${signed(pp,' pp',3)}`;
        return `<div>${title} · gap ${signed(v.rescaled-v.reference,' pp',3)}
          <div class="ag-risk-levels">${[v.historical,v.rescaled,v.reference].map((x,j)=>
            `<span>${['Historical','Leg-rescaled','Reference'][j]}<b>${asPct(x)}</b></span>`).join('')}</div>
          <span>Largest pair · ${pair}</span></div>`;
      });
      return `<details data-table="covariance" class="ag-ma-table" open>
        <summary>Ex-ante volatility · vs ${e(day(lines[0].end))}</summary>
        <p>Same reference notionals and durations. Annualised over 252 sessions using 60 common returns ending on each date.
        The gap is leg-rescaled less reference. The largest pair shows its signed contribution in volatility points.</p>
        <div class="ag-risk-cards">${rows.join('')}</div></details>`;
    }

    function page(result,book) {
      const w=result.width, h=+s.fwd, k=s.active, l=s.legs[k], bond=l.type==='bond';
      const factor=l.direction*(bond?-l.duration/100:1);
      const unit=book||bond?'%':l.unit;
      const lines=result.lines.map((line,i)=>{
        const n=Math.min(h,line.dates.length-w-1);
        const path=book?.paths[i], dates=line.dates.subarray(0,w+n+1);
        const x=Array.from({length:dates.length},(_,j)=>j-w);
        const scale=s.native?factor:Math.sign(factor)/line.sigma[k];
        const y=book?path.y:x.map((_,j)=>line.moves[k][j]*scale);
        const move=n===h?(book?y.at(-1):line.moves[k][w+h]*factor):null;
        const nativePath=book?y.slice(w):x.slice(w).map(j=>line.moves[k][w+j]*factor);
        const annual=book?.comparisons?.[i-1]?.[s.rescale?'rescaled':'historical'];
        const sigma=book?annual/Math.sqrt(252):Math.abs(factor)*line.sigma[k];
        const partial=i && n<h?`Stops at +${n}. `:'';
        const dd=path && i?`Max drawdown ${signed(path.drawdown)} through +${n}.`:'';
        return {label:i?'#'+i:'Reference',start:isoDay(dates[0]),end:isoDay(dates[w]),through:isoDay(dates.at(-1)),
          x,y,zero:w,dates,move,nativePath,sigma,distance:line.distance,note:partial+dd};
      });
      const title=book?'Portfolio':(l.direction<0?'Short ':'Long ')+nickname(l);
      const mode=book?(s.rescale?'Rescaled to reference vol':'Historical %')+' · % NAV':
        (s.native?unit:'Daily vol units')+(bond?` · duration ${l.duration}y`:'');
      const source=book?'Fixed notionals · no carry, fees or rebalancing':'Signed move · '+(unit==='bp'?'bp':'%');
      return {daily:true,method:s.method,title,unit:mode,native:unit,
        clock:'Common sessions from match',w,h,n:result.n,lines,source,band:book?.band,
        extra:(book?covarianceRisk(book,lines):'')+pairs(result,lines)+(book?contributions(book,lines,h):jointMoves(result,lines,h))};
    }

    const field=(name,value,label,index='')=>`<input data-field="${name}" data-num="${index}"
       type="text" maxlength="24" inputmode="decimal" autocomplete="off" spellcheck="false"
       value="${e(value??'')}" aria-label="${e(label)}">`;

    function allocation() {
      const equal=s.mode==='eqvol', bonds=s.legs.some(l=>l.type==='bond');
      const rows=s.legs.map((l,i)=>`<tr>
        <th>${e(l.symbol)}<small data-vol>—</small></th>
        ${bonds?`<td>${l.type==='bond'?field('duration',l.duration,l.symbol+' duration in years',i):'—'}</td>`:''}
        <td>${equal?'<span data-weight>—</span>':field('weight',l.weight,l.symbol+' signed % NAV',i)}</td>
        <td data-share>—</td></tr>`).join('');
      return `<section class="ag-alloc" aria-label="Portfolio weights">
        ${select('mode',{eqvol:'Equal-vol',custom:'Custom'},s.mode,'Sizing')}
        <div class="ag-row ag-target">
          ${equal?`<label>Target ${field('target',s.target,'Annual volatility target %')} %</label>`:'<span>Signed % NAV</span>'}
          <strong data-risk>Ex-ante vol —</strong></div>
        <table><thead><tr><th>Leg · vol</th>${bonds?'<th>Dur. y</th>':''}<th>% NAV</th><th>Risk</th></tr></thead>
          <tbody>${rows}</tbody></table>
        <div class="ag-row ag-exposure"><span data-gross></span><span>60 common returns · annualised</span></div>
        <details><summary>How the book is measured</summary>
          <p>${equal?'Inverse daily vol sets relative weights. We scale the book to the target using the reference covariance.':'A negative weight is short. Signing a weight also changes its leg direction.'}
          Risk shows each leg’s share of variance. A hedge can have a negative share. Annual vol uses 252 sessions.</p>
          ${bonds?'<p>Long bond return in % ≈ −duration × yield change in bp ÷ 100. Edit the duration in years above.</p>':''}
          <p>Historical % applies these notionals to the observed moves. Rescaling multiplies each leg’s moves by its reference vol divided by its own vol at that match. Drawdown uses the running NAV high from the match close. Linear losses can exceed NAV.</p>
          <p>The median and range include every available path at each step, including hidden lines. Longer paths may overlap one another. Weights and durations travel in copied links.</p>
        </details>
        ${select('scale',{raw:'Historical %',rescaled:'Rescaled to reference vol'},s.rescale?'rescaled':'raw','Portfolio comparison')}
        </section>`;
    }

    async function open(assets,slot,box,active) {
      const selected=jump;
      jump=null;
      const $=q=>slot.querySelector(q);
      const bind=l=>{ l.type=type(l,assets.get(l.symbol)); };
      s.legs.forEach(bind);
      const excluded=blocked();
      if (excluded.length) s.book=false;
      if (![...assets.values()].some(m=>m.packed)) {
        box.innerHTML='<div class="ag-empty">Multi needs the next weekly history edition. Asset and Basket are available now.</div>';
        return;
      }
      slot.classList.add('ag-multi');
      slot.innerHTML=inputs(assets);
      const panel=$('.ag-ma-panel'), status=box.querySelector('[role=status]'), note=$('.ag-share-note');
      const copy=$('[data-ma=copy]');
      let result,book;
      const report=message=>{
        chartStop?.();
        chartStop=null;
        box.innerHTML=`<p class="ag-empty" role="alert">${e(message)}</p>`;
      };
      function syncLink() {
        note.textContent='';
        copy.disabled=badLink || !result || !!draft || (s.book && !book);
        if (draft || badLink) clearLink();
        else setURL(address(s));
        for (const b of slot.querySelectorAll('[data-ma=preset]'))
          b.setAttribute('aria-pressed',String(!draft && !badLink && isPreset(+b.dataset.v,assets)));
      }
      function metrics(b) {
        panel.querySelectorAll('[data-weight]').forEach((el,i)=>el.textContent=signed(b?.weights[i],''));
        panel.querySelectorAll('[data-share]').forEach((el,i)=>el.textContent=asPct(b?.shares[i]));
        panel.querySelectorAll('[data-vol]').forEach((el,i)=>el.textContent=asPct(b?.vols[i]));
        $('[data-risk]').textContent='Ex-ante vol '+asPct(b?.vol);
        $('[data-gross]').textContent=b?'Gross '+asPct(b.weights.reduce((n,w)=>n+Math.abs(w),0)):'';
      }
      function draw() {
        const opened=new Map([...box.querySelectorAll('[data-table]')].map(t=>[t.dataset.table,t.open]));
        chartStop?.();
        book=null;
        if (s.book) {
          try {
            book=math.calculate(result,s.legs,{mode:s.mode,target:s.target,rescale:s.rescale,horizon:+s.fwd});
          } catch (err) { metrics(null); report(err.message); return; }
          metrics(book);
        }
        const view=page(result,book);
        chartStop=plot(box,view,e,{tables:view.extra,band:view.band});
        for (const table of box.querySelectorAll('[data-table]')) {
          if (opened.has(table.dataset.table)) table.open=opened.get(table.dataset.table);
        }
      }
      function display() {
        const legend=s.legs.map((l,i)=>button('leg',l.symbol,i,!s.book && s.active===i)).join('');
        const l=s.legs[s.active];
        const text=excluded.length?`<p>${e(excluded.join(', '))} can match dates only. Replace non-investable levels to enable Portfolio.</p>`:'';
        panel.innerHTML=`<div class="ag-seg ag-ma-tabs" role="group" aria-label="Joint results">${legend}
          ${button('book','Portfolio','',s.book,!!excluded.length)}</div>${text}
          ${s.book?allocation():`<label class="ag-ma-check"><input type="checkbox" data-ma="native" ${s.native?'checked':''}>
            Plot signed move in ${l.type==='bond'?'% bond return':l.unit}</label>`}`;
        if (draft) {
          panel.querySelectorAll('[data-field]').forEach((el,i)=>el.value=draft[i]);
          edit();
          return;
        }
        draw();
        syncLink();
      }

      // Keep focus and the typed text in place. An incomplete number clears
      // all dependent figures and disables sharing until it is valid.
      function edit() {
        panel.querySelector('[data-ma=discard]')?.remove();
        const edits=[...panel.querySelectorAll('[data-field]')].map(input=>{
          const {field,num}=input.dataset, value=number(input.value);
          const valid=finite(value) && (field==='weight' || value>0);
          input.setAttribute('aria-invalid',String(!valid));
          return {field,num,value,valid};
        });
        if (edits.some(v=>!v.valid)) {
          draft=[...panel.querySelectorAll('[data-field]')].map(el=>el.value);
          syncLink();
          metrics(null);
          report('Enter signed weights, a positive volatility target and positive durations.');
          panel.insertAdjacentHTML('beforeend',button('discard','Discard incomplete edits',''));
          return;
        }
        draft=null;
        for (const {field,num,value} of edits) {
          if (field==='target') s.target=value;
          else {
            const l=s.legs[num];
            l[field]=value;
            if (field==='weight' && value) l.direction=Math.sign(value);
          }
        }
        for (const b of slot.querySelectorAll('[data-ma=long],[data-ma=short]')) {
          const long=s.legs[b.dataset.v].direction===1;
          b.setAttribute('aria-pressed',String(b.dataset.ma==='long'?long:!long));
        }
        draw();
        syncLink();
      }
      slot.oninput=ev=>{ if (ev.target.dataset.field) edit(); };
      slot.onchange=ev=>{
        const key=ev.target.dataset.ma;
        if (key==='penalty') { s.penalty=+ev.target.value; refresh(); }
        if (key==='native') { s.native=ev.target.checked; display(); }
        if (key==='full') { s.full=ev.target.checked; refresh(); }
      };
      slot.onclick=async ev=>{
        const b=ev.target.closest('button[data-ma]');
        if (!b || b.disabled) return;
        const {ma,v,position}=b.dataset;
        if (ma==='results') return scrollToSection($('.ag-match-info'));
        if (ma==='discard') { draft=null; display(); return; }
        if (draft && ['leg','book','long','short','mode','scale'].includes(ma)) {
          panel.querySelector('[aria-invalid=true]')?.focus();
          return;
        }
        const finder=$('.ag-picker-results');
        if (ma==='find') return findLeg(finder,+v,assets);
        if (ma==='close') { finder.hidden=true; return; }
        if (ma==='copy') {
          const link=address(s).href;
          try {
            await navigator.clipboard.writeText(link);
            note.textContent='Copied for signed-in readers. The link includes the legs and sizing.';
          } catch {
            note.innerHTML=`<p>Signed-in link with legs and sizing</p><input readonly aria-label="View link" value="${e(link)}">`;
            note.querySelector('input').select();
          }
          return;
        }
        if (ma==='leg' || ma==='book') {
          s.book=ma==='book';
          if (!s.book) s.active=+v;
          display();
          return;
        }
        if (ma==='scale') { s.rescale=v==='rescaled'; display(); return; }
        if (ma==='mode') {
          if (v==='custom' && s.mode!=='custom') {
            s.legs.forEach((l,i)=>{
              if (!finite(l.weight)) l.weight=book?+book.weights[i].toFixed(2):0;
            });
          }
          s.mode=v;
          display();
          return;
        }
        if (ma==='preset') {
          Object.assign(s,preset(+v,assets));
          draft=null;
          badLink=false;
        } else if (ma==='pick' || ma==='remove') {
          if (ma==='pick') {
            if (issue(assets.get(v)) || s.legs.some(l=>l.symbol===v)) return;
            s.legs[+position]=makeLeg(v);
            s.active=+position;
          } else {
            s.legs.splice(+v,1);
            s.active=0;
          }
          // Old notionals must never silently transfer to a different book.
          s.mode='eqvol';
          draft=null;
          s.legs.forEach(l=>delete l.weight);
          badLink=false;
        } else if (ma==='long'||ma==='short') {
          const l=s.legs[+v];
          l.direction=ma==='long'?1:-1;
          if (finite(l.weight)) l.weight=l.direction*Math.abs(l.weight);
        } else if (Object.hasOwn(menus,ma)) s[ma]=v;
        else return;
        refresh();
      };

      syncLink();
      if (badLink) return report('Invalid multi-asset link. Choose a preset or replace a leg to start again.');
      const missing=s.legs.filter(l=>issue(assets.get(l.symbol)));
      if (missing.length) {
        const why=missing.map(l=>l.symbol+' · '+issue(assets.get(l.symbol))).join(' · ');
        return report('Missing history · '+why.replace(/\.$/,'')+'. Replace the unavailable leg to compare.');
      }
      const minimum=s.full?Math.max(60,+s.fwd):60;
      const metas=s.legs.map(l=>assets.get(l.symbol));
      const penalty=s.method==='comove'?s.penalty:0;
      const key=[...metas.map(m=>m.rev),s.win,s.method,penalty,minimum].join('/');
      let data=results.get(key);
      if (!data) {
        status.textContent='Loading '+metas.map(m=>m.symbol).join(' · ')+'…';
        const legs=await Promise.all(metas.map(async m=>historyLeg(await read('assets/'+m.symbol,m.rev),m)));
        if (!active()) return;
        data=await search({legs,method:s.method,penalty,minimum,win:s.win==='turn'?'turn':+s.win},status);
        if (!active() || !data) return;
        if (data.error) return report(data.error);
        data.units=legs.map(l=>l.unit);
        if (results.size>=6) results.delete(results.keys().next().value);
        results.set(key,data);
      }
      result=data.result;
      s.legs.forEach((l,i)=>l.unit=data.units[i]);
      $('.ag-match-info').innerHTML=info(result,assets);
      updateAges();
      display();
      if (selected) focusRank(box,selected);
      if (!episodeList) return;
      const holder=document.createElement('div');
      holder.className='ag-episode-slot';
      panel.before(holder);
      const signature=[...metas.map(m=>m.rev),minimum,s.fwd,s.penalty].join('/');
      const renderScan=(groups,expanded)=>episodeList(holder,groups,result.lines[0].dates.at(-1),+s.fwd,
        `Common sessions. Co-movement weight ${s.penalty}.${s.penalty!==.5 && s.method!=='comove'?' Includes the last weight used.':''}`,e,
        ({win,method,rank})=>{
          if (draft) return panel.querySelector('[aria-invalid=true]')?.focus();
          s.win=win;
          s.method=method;
          jump=rank;
          refresh();
        },expanded);
      if (scans.has(signature)) return renderScan(scans.get(signature),false);
      holder.innerHTML='<button type="button">Compare dates across searches</button>';
      const scan=holder.firstElementChild;
      scan.onclick=async ()=>{
        scan.disabled=true;
        try {
          const legs=await Promise.all(metas.map(async m=>historyLeg(await read('assets/'+m.symbol,m.rev),m)));
          if (!active()) return;
          const found=await search({legs,minimum,episodes:true,horizon:+s.fwd,penalty:s.penalty},scan);
          if (!active() || !found) return;
          if (!Array.isArray(found.result)) throw Error('No comparison');
          if (scans.size>=4) scans.delete(scans.keys().next().value);
          scans.set(signature,found.result);
          renderScan(found.result,true);
        } catch {
          scan.textContent='Date comparison unavailable · retry';
          scan.disabled=false;
        }
      };
    }
    return {linked,open,stop,clearLink,follow};
  }
  window.AnalogsMulti={create};
})();
