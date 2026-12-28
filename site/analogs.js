/* Weekly public overlays. app.js handles access. No credentials enter this renderer. */
(() => {
  'use strict';
  const BASE = 'https://raw.githubusercontent.com/mayank201181/Claudemacrotrades/analogs-data/';
  const METHODS = {vol:'Vol-scaled', shape:'Shape', dtw:'DTW'};
  const W = {20:'20', 60:'60', 120:'120', 250:'250', turn:'Since turn'};
  const H = {20:'+20', 60:'+60', 120:'+120', 250:'+250'};
  const VIEWS = {asset:'Asset', multi:'Multi', basket:'Basket', macro:'Macro', capex:'Capex'};
  const finite = Number.isFinite, fmt = new Intl.DateTimeFormat('en-GB',
    {day:'numeric',month:'short',year:'numeric',timeZone:'UTC'});
  const day = iso => finite(iso) ? fmt.format(iso) : iso ? fmt.format(new Date(iso+'T00:00:00Z')) : '—';
  const isoDay = t => new Date(t).toISOString().slice(0,10);
  const short = iso => day(iso).replace(/ \d{4}$/, '');
  const signed = (v, u='%', d=2) => !finite(v) ? '—'
    : (v >= .5*10**-d ? '+' : '') + (Math.abs(v) < .5*10**-d ? 0 : v).toFixed(d) + u;
  const tick = x => (x>0?'+':'')+x;
  const bytes = text => Uint8Array.from(atob(text), c=>c.charCodeAt(0));
  const median = xs => {
    if (!xs.length) return null;
    const a = [...xs].sort((x,y)=>x-y), k = a.length>>1;
    return a.length%2 ? a[k] : (a[k-1]+a[k])/2;
  };

  // A shared strip may serve several windows. Every view has its OWN
  // continuation ceiling. Never use the entire shared strip as a forecast.
  // The SPX calendar alone spans tens of thousands of closes. Decode it
  // once per book. Eviction of the book also releases its date labels.
  const calendars = new WeakMap();
  function sessionDates(spec) {
    if (calendars.has(spec)) return calendars.get(spec);
    const gaps = bytes(spec.gaps);
    let t = Date.parse(spec.start+'T00:00:00Z'), b=0;
    const labels = new Float64Array(spec.count);
    labels[0]=t;
    for (let k=0; k<spec.count-1; k++) {
      const g = (gaps[k>>1] >> (k%2 ? 0 : 4)) & 15;
      t += (g === 15 ? spec.breaks[b++] : g)*86400000;
      labels[k+1]=t;
    }
    calendars.set(spec,labels);
    return labels;
  }

  // Single-market charts and the worker use the same decoded arrays. Older
  // editions, the six-leg basket and projected credit still use strips.
  const histories = new WeakMap();
  function historyLeg(book,meta) {
    if (histories.has(book)) return histories.get(book);
    const {symbol} = meta, unit = book.units[0], dates = sessionDates(book.dates);
    const h = book.history;
    if (!meta.packed || meta.projected || book.legs.length!==1 || book.legs[0]!==symbol ||
        !h || h.codec!==(unit==='bp'?'bp':'log') || h.step!==(unit==='bp'?1e-6:1e-8) ||
        dates.length!==meta.n || isoDay(dates[0])!==meta.first || isoDay(dates.at(-1))!==meta.last)
      throw Error('Invalid packed history');
    const raw = new DataView(bytes(h.data).buffer);
    if (raw.byteLength!==dates.length*4 || raw.getInt32(raw.byteLength-4,true)!==0)
      throw Error('History length or anchor mismatch');
    const values = new Float64Array(dates.length);
    for (let i=0; i<dates.length; i++) {
      const code=raw.getInt32(i*4,true)*h.step;
      values[i]=h.codec==='bp'?code:Math.exp(code);
      if (i && dates[i]<=dates[i-1]) throw Error('Invalid session order');
    }
    for (const i of h.negative||[]) {
      if (symbol!=='WTI' || !Number.isInteger(i) || !(values[i]>0)) throw Error('Invalid price sign');
      values[i]=-values[i];
    }
    const leg={symbol,unit,dates,values};
    histories.set(book,leg);
    return leg;
  }

  function dailyPage(book, meta, state) {
    const w = state.win === 'turn' ? book.turn : +state.win, h = +state.forward;
    const minimum = state.complete ? Math.max(60,h) : 60;
    const group = book.groups[w]?.[state.method]?.[minimum];
    if (!group?.refs.length) return null;
    const labels = sessionDates(book.dates);
    const levels = meta.packed ? historyLeg(book,meta).values : null;
    const k = Math.max(0,book.legs.indexOf(state.leg)), unit = book.units[k];
    const lead = labels.length-1;
    function line(i, rank, distance, limit) {
      const ref = book.traces[i], strip = ref.legs[k];
      const view = levels ? null : new DataView(bytes(strip.data).buffer);
      const count = Math.min(limit,h);
      const x = Array.from({length:w+1+count}, (_,j)=>j-w);
      const move = count===h ? strip.moves[h] : null;
      const factor=levels && unit!=='bp' ? 100/Math.abs(levels[i]) : 1;
      const raw=x.map(step=>levels ? (levels[i+step]-levels[i])*factor
        : view.getInt16((ref.past+step)*2,true)*strip.step*strip.sigma);
      const y=state.native?raw:raw.map(v=>v/strip.sigma);
      const nativePath=raw.slice(w);
      if (finite(move)) {
        if (state.native) y[y.length-1]=move;
        nativePath[count]=move;
        // The saved endpoint and the packed levels round independently.
        // Give identical quotes the same move so the first extreme wins.
        if (levels) for (let j=1;j<count;j++) {
          if (levels[i+j]===levels[i+count]) nativePath[j]=move;
        }
      }
      return {label:rank?'#'+rank:'Reference', start:isoDay(labels[i-w]), end:isoDay(labels[i]), through:isoDay(labels[i+count]),
        x,y,zero:w,dates:labels.subarray(i-w,i+count+1),move,distance,nativePath,
        sigma:strip.sigma,extrema:strip.extrema?.[h],precision:strip.step*strip.sigma*.501+1e-6,
        note:rank && count<h ? `Stops at +${count}. Full history would cross a gap or the reference window.` : ''};
    }
    const lines = [line(lead,0,null,0), ...group.refs.map(([j,d,l],r)=>line(j,r+1,d,l))];
    const joint = book.legs.length===1 ? null : book.legs.map((name,col)=>({
      name,unit:book.units[col],moves:group.refs.map(([i,,tail])=>tail>=h?book.traces[i].legs[col].moves[h]:null)
    }));
    return {title:meta.projected ? meta.symbol+' → SPX' : book.legs[k],
      unit:state.native ? unit : 'Daily vol units', clock:'Sessions from match', lines,
      daily:true, native:unit, h, w, n:group.n, method:state.method, joint,
      source:meta.source+' · history from '+day(meta.first)};
  }

  // Count appearances without editing the selections. Continuations are
  // (match, last displayed session]. Touching intervals share no return.
  function dailyEpisodes(book, projected, h, minimum) {
    const labels=sessionDates(book.dates), searches=[];
    for (const [key,methods] of Object.entries(book.groups)) {
      const width=+key, win=Object.hasOwn(W,key)?key:'turn';
      for (const [method,choices] of Object.entries(methods)) {
        const choice=choices[minimum];
        if (!choice?.refs.length) continue;
        if (projected && choice.selected_dates?.length!==choice.refs.length) return [];
        const refs=choice.refs.map(([j,,tail],i)=>{
          if (!projected) return [labels[j],labels[j+Math.min(tail,h)]];
          const dates=choice.selected_dates[i];
          return [Date.parse(dates[0]),Date.parse(dates[1+[20,60,120,250].indexOf(h)])];
        });
        searches.push({win,method,width,refs});
      }
    }
    return searches;
  }

  function episodeGroups(searches) {
    const dates=new Map(), methods=new Set();
    let n=0, adjacent=0, overlaps=0;
    for (const {win,width,method,refs} of searches) {
      methods.add(method);
      for (const [i,[end,through]] of refs.entries()) {
        if (!finite(end) || !finite(through) || end>=through) throw Error('Invalid continuation');
        if (!dates.has(end)) dates.set(end,{end,links:[],methods:new Set(),others:new Set()});
        const row=dates.get(end);
        row.methods.add(method);
        row.links.push({win,width,method,rank:i+1,through});
        n++;
      }
    }
    const rows=[...dates.values()].sort((a,b)=>a.end-b.end);
    for (let i=0;i<rows.length;i++) {
      const a=rows[i];
      for (let j=i+1;j<rows.length;j++) {
        const b=rows[j], hit=a.links.filter(l=>l.through>b.end);
        if (!hit.length) break;
        hit.forEach(l=>l.overlap=true);
        b.links.forEach(l=>l.overlap=true);
        a.others.add(b.end);
        b.others.add(a.end);
        if (j===i+1) adjacent++;
        overlaps++;
      }
    }
    rows.sort((a,b)=>b.links.length-a.links.length || a.end-b.end);
    return {rows,adjacent,overlaps,n,methods:methods.size};
  }

  const allMethods={...METHODS,comove:'Path + co-movement'};
  function episodeList(slot,searches,date,h,note,e,inspect,open=false) {
    if (!searches.length) {
      slot.innerHTML='<p>Original match dates unavailable for this selection.</p>';
      return;
    }
    const {rows,adjacent,overlaps,n,methods}=episodeGroups(searches);
    const links=[];
    slot.innerHTML=`<details class="ag-episodes" ${open?'open':''}>
      <summary>${rows.length} dates from ${n} appearances · ${overlaps} overlapping pairs</summary>
      <p>Reference ${e(day(date))} · ${searches.length} searches · up to +${h} sessions. ${e(note)}
        Repeats share one endpoint. ${adjacent} of ${Math.max(0,rows.length-1)} adjacent dates share continuation returns.
        A * marks a continuation overlapping another date. Select a rank to inspect the original chart.</p>
      <div class="ag-episode-list">${rows.map(r=>`<section>
        <b>${e(day(r.end))}</b> · ${r.methods.size}/${methods} methods · ${r.links.length}/${searches.length} searches
        ${r.others.size?`<small>Overlaps · ${[...r.others].map(d=>e(day(d))).join(', ')}</small>`:''}
        <div>${r.links.map(l=>{
          const index=links.push(l)-1;
          return `<button data-episode="${index}">${l.win==='turn'?'Turn ':''}${l.width} · ${allMethods[l.method]} #${l.rank}${l.overlap?' *':''}
            <small>Through ${e(day(l.through))}</small></button>`;
        }).join('')}</div></section>`).join('')}</div></details>`;
    slot.onclick=ev=>{
      const b=ev.target.closest('[data-episode]');
      if (b) inspect(links[+b.dataset.episode]);
    };
  }

  function focusRank(box,rank) {
    const button=box.querySelector(`.ag-entry[data-line="${rank}"]`);
    if (!button) return;
    button.classList.add('ag-selected');
    button.focus({preventScroll:true});
    scrollToSection(box);
  }

  function validSummary(s) {
    const count = n=>Number.isSafeInteger(n) && n>=0;
    return s && count(s.n) && count(s.sessions) && Array.isArray(s.cases) && s.cases.length<=3 &&
      s.cases.every(c=>count(c.n) && Array.isArray(c.pages)) &&
      Array.isArray(s.tells) && s.tells.every(t=>count(t.yes_n) && count(t.no_n));
  }

  function age(index, meta, now) {
    const slots = index.clocks[meta.clock];
    let due = meta.expected;
    for (const [sec, label] of slots) {
      if (sec*1000 > now) break;
      due = label;
    }
    const lag = Math.max(0,Math.round((Date.parse(due)-Date.parse(meta.last))/86400000));
    const expired = now > Date.parse(index.cutoff)+35*86400000;
    if (expired) return 'stale by '+lag+' days or more · schedule expired';
    return lag ? 'stale by '+lag+' days' : '';
  }

  function scrollToSection(node) {
    if (!node) return;
    const bar=document.querySelector('.topbar')?.getBoundingClientRect().height || 0;
    window.scrollBy({top:node.getBoundingClientRect().top-bar-8,behavior:'instant'});
  }

  let stop = null;
  function unmount() { stop?.(); stop = null; }
  function render(host, {esc:e,store,active}) {
    unmount();
    const root = document.createElement('div');
    root.className = 'ag';
    host.replaceChildren(root);
    document.body.classList.add('ag-open');
    const tabs = document.getElementById('analyticsTabs') || document.getElementById('mainTabs');
    const activeButton = tabs?.querySelector('[data-tab="analogs"]');
    if (tabs && activeButton) tabs.scrollLeft = activeButton.offsetLeft-tabs.offsetLeft-tabs.clientWidth/2;
    const $ = selector=>root.querySelector(selector);
    const cache = new Map(), requests = new Set();
    const saved = (key, menu, fallback) => {
      const v=store('analogs.'+key);
      return Object.hasOwn(menu,v) ? v : fallback;
    };
    let live=true, epoch=0, index, assets, chartStop, lastRead=0;
    const state={view:'asset',symbol:store('analogs.symbol')||'SPX',leg:'SPX',
      win:saved('win',W,'120'),method:saved('method',METHODS,'vol'),
      forward:saved('forward',H,'60'),complete:false,native:false,
      macro:'',panel:'broad',capex:'',caseId:'',archive:false};
    const alive = ()=>live && active() && root.isConnected;
    const attention = window.MacroDeskAttention?.create('analogs',alive,'Analogs');
    const updateAges = () => {
      if (!alive() || !index) return;
      for (const tag of root.querySelectorAll('[data-age]')) {
        const m=assets.get(tag.dataset.age);
        const last=tag.dataset.close || m?.last;
        const text=m && last ? age(index,{...m,last},Date.now()) : '';
        tag.textContent=text;
        tag.hidden=!text;
      }
      for (const tag of root.querySelectorAll('[data-state-day]')) {
        const age=Math.floor((Date.now()-Date.parse(tag.dataset.stateDay))/86400000);
        tag.textContent=age>0?` · state ${age}d old`:'';
      }
    };
    const timer=setInterval(updateAges, 60000);
    const resume=()=>{
      if (!document.hidden && alive()) {
        updateAges();
        if (Date.now()-lastRead > 3600000) load();
      }
    };
    document.addEventListener('visibilitychange',resume);
    stop=()=>{
      live=false;
      chartStop?.();
      multi?.stop();
      multi?.clearLink();
      window.removeEventListener('hashchange',navigate);
      requests.forEach(c=>c.abort());
      clearInterval(timer);
      document.removeEventListener('visibilitychange',resume);
      document.body.classList.remove('ag-open');
      root.remove();
    };

    class Mixed extends Error {}
    async function read(part, rev) {
      if (rev && cache.has(rev)) return cache.get(rev);
      const control=new AbortController(), timeout=setTimeout(()=>control.abort(),25000);
      requests.add(control);
      try {
        if (rev && !/^[a-f0-9]{64}$/.test(rev)) throw new Mixed();
        const url=BASE+part+'.json?v='+(rev?rev.slice(0,16):Date.now());
        const res=await fetch(url,{cache:'no-cache',credentials:'omit',referrerPolicy:'no-referrer',
          signal:control.signal,redirect:'error'});
        if (!res.ok) throw Error('Unavailable');
        const data=await res.arrayBuffer();
        if (rev) {
          const digest=await crypto.subtle.digest('SHA-256', data);
          const hex=Array.from(new Uint8Array(digest),v=>v.toString(16).padStart(2,'0')).join('');
          if (hex !== rev) throw new Mixed();
        }
        const doc=JSON.parse(new TextDecoder().decode(data));
        if (part==='attention' && rev) return doc; // hash checked above, common scanner schema
        if (doc.schema!==1) throw Error('Unsupported edition');
        if (!rev) return doc;
        if (doc.id!==part || doc.cutoff!==index.cutoff) throw new Mixed();
        if (part.startsWith('assets/')) {
          const {turn,units,dates}=doc.data;
          if (!(turn===null || (Number.isSafeInteger(turn) && turn>=10 && turn<=504)) ||
              !units.every(v=>v==='%'||v==='bp') || !Number.isSafeInteger(dates.count) ||
              dates.count<1 || dates.count>200000) throw Error('Invalid paths');
        } else if (!Array.isArray(doc.data) || doc.data.some(p=>p.daily || p.h || p.lines.length>8)) {
          throw Error('Invalid comparison');
        }
        if (cache.size>=10) cache.delete(cache.keys().next().value);
        cache.set(rev,doc.data);
        return doc.data;
      } finally { clearTimeout(timeout); requests.delete(control); }
    }

    const ageTag = (symbol,close='') => `<span class="ag-stale" data-age="${e(symbol)}" data-close="${e(close)}" hidden></span>`;
    const options = (pairs,selected)=>pairs.map(([k,label])=>
      `<option value="${e(k)}"${String(k)===String(selected)?' selected':''}>${e(label)}</option>`).join('');
    const seg = (key,menu,selection=state[key],label=key)=>
      `<div class="ag-seg" role="group" aria-label="${e(label)}">${Object.entries(menu).map(([k,text])=>
        `<button data-set="${key}" data-value="${e(k)}" aria-pressed="${k===selection}">${e(text)}</button>`).join('')}</div>`;
    const retry = msg=>`<div class="ag-empty" role="alert">${e(msg)} <button data-action="retry">Retry</button></div>`;
    let pathsOpen=false;
    const plot=(box,page,esc,joint)=>{
      const stop=drawPlot(box,page,esc,joint,index);
      const drawer=box.querySelector('.ag-paths');
      if (drawer) {
        drawer.open=pathsOpen;
        drawer.ontoggle=()=>{ if (drawer.isConnected) pathsOpen=drawer.open; };
      }
      updateAges();
      return stop;
    };
    const multi = window.AnalogsPortfolio && window.AnalogsMulti?.create({e,day,isoDay,signed,ageTag,updateAges,plot,read,
      historyLeg,windows:W,methods:METHODS,horizons:H,scrollToSection,episodeList,focusRank,refresh:()=>show()});
    if (multi?.linked || location.hash.startsWith('#legs=')) state.view='multi';
    // Opening a second copied view may only change the fragment. Supersede
    // the old Worker and rendering ticket, even during a slow first fetch.
    function navigate() {
      if (!alive()) return;
      const next=location.hash.startsWith('#legs=');
      if (next) multi.follow();
      else if (state.view!=='multi' || location.hash) return;
      const view=next?'multi':'asset';
      if ($('.ag-choose')) change('view',view);
      else state.view=view;
    }
    if (multi) window.addEventListener('hashchange',navigate);
    const edition = ()=>state.archive ? index.summary.archive : index.summary;
    const tells = s => {
      const entry=(n,v)=>finite(v)?`<b>${signed(v)}</b><small>${n} cases</small>`:'—';
      return `<details class="ag-tells"><summary>${e(short(s.first_five))} tells · fifth close</summary>
        <p>Median SPX move from the fifth close to session ${s.sessions}. Each comparison uses the episodes with both observations.</p>
        <table><thead><tr><th>At the fifth close</th><th>Yes</th><th>No</th></tr></thead><tbody>
        ${s.tells.map(t=>`<tr><td>${e(t.label)}
          ${t.up_n && t.down_n?`<small>Seen in ${e(t.up_yes)}/${e(t.up_n)} flat or up endings and ${e(t.down_yes)}/${e(t.down_n)} losses</small>`:''}
          ${t.note?`<small>${e(t.note)}</small>`:''}</td>
          <td>${entry(t.yes_n,t.yes)}</td><td>${entry(t.no_n,t.no)}</td></tr>`).join('')}</tbody></table>
        <p>${e(s.note)} The third group lost at least one horizon standard deviation, using each episode’s prior volatility.
        For the reference close that distance was ${signed(-s.threshold)}.</p></details>`;
    };

    function brief() {
      $('[data-attention]').hidden=state.archive;
      const s=edition(), archive=index.summary.archive;
      const cards=s.cases.map((c,i)=>{
        const labels = s.sample === 'BOTH' ? ['Rebound','Keep falling','Much worse'] : ['Flat or up','Down','Large loss'];
        return `<button data-case="${e(c.pages[0]||'')}" aria-pressed="${state.view==='cases'&&c.pages.includes(state.caseId)}"
            ${c.n?'':'disabled'} class="ag-case ag-case${i}" title="${e(c.label)}">
          <span>${labels[i]}</span><strong>${c.n}<small> / ${s.n}</small></strong>
          <span class="ag-terminal">${signed(c.final)}</span>
          <small>+5 · ${signed(c.five,'%',1)}</small><small>Low ${signed(c.low,'%',1)}</small></button>`;
      }).join('');
      const context=s.recent?`<p class="ag-context">Full-sample median <b>${signed(s.median)}</b>.
        Since VIX history began, ${e(s.recent.up)}/${e(s.recent.n)} finished flat or higher.
        Median <b>${signed(s.recent.median)}</b>.</p>`:'';
      const copy=s.n ? `<div class="ag-row ag-syn-date"><b>SPX through ${e(day(s.through))}</b>
          <span>${s.sessions} sessions · ${s.n} episodes</span></div>
        <p>${state.archive?'The December study favoured an attempt to stabilise. Support for a lasting January rebound was weaker.':
          s.sample==='BOTH'?`SPX fell ${signed(-s.prior_5).replace('+','')} over 5 sessions and ${signed(-s.prior_20).replace('+','')} over 20. Both moves matched in percent and volatility units.`:
          'Joint loss sample unavailable. Using the closest 120-session SPX histories.'}
         Select a path for its overlays.</p>
        <div class="ag-tiles">${cards}</div>
        <div class="ag-foot">Counts · median finish, fifth close and low from match</div>
        ${context}
        ${tells(s)}` : `<p>${e(s.note)}</p>`;
      $('.ag-brief').innerHTML=`<div class="ag-row ag-head"><div><h2>Three paths</h2>
        <div class="ag-ref">${state.archive?'Archived':'Weekly'} · ${e(day(s.as_of))} ${state.archive?'':ageTag('SPX')}</div></div>
        ${seg('edition',{weekly:'Weekly',archive:short(archive.as_of)+' brief'},state.archive?'archive':'weekly','SPX edition')}</div>${copy}`;
      updateAges();
    }

    function choices(query='') {
      const filter=query.trim().toUpperCase().replaceAll('/','');
      const groups = new Map();
      for (const m of assets.values()) {
        if (m.symbol==='BASKET' || !(m.symbol+' '+m.name+' '+m.group).toUpperCase().replaceAll('/','').includes(filter)) continue;
        const key=m.rev?m.group:'Unavailable';
        if (!groups.has(key)) groups.set(key,[]);
        groups.get(key).push([m.symbol,m.symbol+' · '+m.name+(m.projected?' → SPX':'')]);
      }
      return ['Equities','FX','Rates','Commodities','Credit','Volatility','Crypto','Unavailable']
        .filter(g=>groups.has(g)).map(g=>`<optgroup label="${g} · ${groups.get(g).length}">${options(groups.get(g),state.symbol)}</optgroup>`).join('');
    }

    function mainMenu() {
      const meta=assets.get(state.view==='basket'?'BASKET':state.symbol);
      const menus = state.view==='cases'?{...VIEWS,cases:'Cases'}:VIEWS;
      const picker=state.view==='asset'?`<div class="ag-picker">
        <select aria-label="Asset" data-input="symbol">${choices()}</select>
        <button data-action="find" aria-label="Find a market">Find</button>
        <div class="ag-find" hidden><input type="search" inputmode="search" aria-label="Find by symbol or name" placeholder="Symbol, country or sector">
          <select size="5" aria-label="Results" data-input="symbol"></select></div></div>`:'';
      $('.ag-choose').innerHTML=`<nav aria-label="Comparison type">${seg('view',menus,state.view,'Chart type')}</nav>
        ${picker}<div class="ag-local"></div>`;
      if (['asset','basket'].includes(state.view)) {
        $('.ag-local').innerHTML=`<div class="ag-ref">${e(meta.name)} · ${e(day(meta.last))} ${ageTag(meta.symbol)}</div>`;
      }
      updateAges();
    }

    function dailyControls(book,m) {
      const basket=state.view==='basket', w=state.win==='turn'?book.turn:state.win;
      const leg=book.legs[Math.max(0,book.legs.indexOf(state.leg))];
      const unit=book.units[book.legs.indexOf(leg)];
      const turn=state.win==='turn' && w?`<p>${w} sessions from the latest confirmed ${e(book.kind||'turn')}${basket?' in SPX':''}.</p>`:'';
      const switches=`<div class="ag-settings">
        <label><input data-flag="native" type="checkbox" ${state.native?'checked':''}> Plot in ${e(unit)}</label>
        ${+state.forward>60?`<label><input data-flag="complete" type="checkbox" ${state.complete?'checked':''}> Require full +${state.forward}</label>`:''}
        </div>`;
      $('.ag-local').innerHTML=`<div class="ag-ref">${e(m.name)} · ${e(day(m.last))} ${ageTag(m.symbol)}</div>
        ${basket?`<div class="ag-legs">${seg('leg',Object.fromEntries(book.legs.map(s=>[s,s])),leg,'Basket leg')}</div>`:''}
        <div class="ag-groups">
        <div><span>Lookback</span>${seg('win',W,state.win,'Lookback in sessions')}</div>
        <div><span>Method</span>${seg('method',METHODS,state.method,'Matching method')}</div>
        <div><span>Forward</span>${seg('forward',H,state.forward,'Subsequent sessions')}</div>
        </div>${switches}${turn}
        ${m.projected?'<p>Credit selects the dates. Lines and moves show SPX at the last US close on or before each match.</p>':''}
        ${+state.forward>60 && state.complete?'<p>Reranked by available history. A shorter episode may be replaced.</p>':''}
        <div class="ag-episode-slot"></div>`;
      const h=+state.forward, minimum=state.complete?Math.max(60,h):60;
      episodeList($('.ag-episode-slot'),dailyEpisodes(book,m.projected,h,minimum),m.last,h,
        m.projected?'Dates use the original credit calendar. The chart shows SPX.':'',e,
        async ({win,method,rank})=>{
          state.win=win;
          state.method=method;
          store('analogs.win',win);
          store('analogs.method',method);
          const current=epoch+1;
          await show();
          if (alive() && epoch===current) focusRank($('.ag-stage'),rank);
        });
      updateAges();
    }

    function stateBlocks(z,p) {
      if (!z || z.anchor!==p.subtitle.slice(0,7)) return '<p>Block detail unavailable in this edition.</p>';
      const names=z.fields.map(a=>e(a.join(' / '))), base=z.matches.length;
      const clocks=Object.entries(z.observed).map(([k,d])=>{
        const asset=({DXY:'DXY',Oil:'WTI','2s10s':'US2Y10Y'})[k]||'US10Y';
        return e(k)+' · '+(d?e(day(d))+(assets.has(asset)?' '+ageTag(asset,d):' · clock unavailable'):'date unavailable');
      });
      const shift=x=>x?`${e(x.month)} · #${e(x.before)} → #${e(x.after)}`:'none retained';
      const matches=z.matches.map((r,i)=>{
        const plotted=p.lines.some(l=>l.label===`#${i+1} · ${r.month}`);
        return `<details><summary>#${i+1} · ${e(r.month)} · d² ${e(r.distance2.toPrecision(4))}
          ${plotted?'':' · no overlay'}</summary>
          ${names.map((name,j)=>`<div><span>${name}</span><b>${e(r.parts[j].toPrecision(3))}
            ${r.distance2?' · '+(100*r.parts[j]/r.distance2).toFixed(1)+'%':''}</b></div>`).join('')}</details>`;
      }).join('');
      const omissions=z.omissions.map((r,j)=>`<details>
        <summary>− ${names[j]} · ${e(r.retained)}/${base} retained</summary>
        <p>Selected · ${e(r.months.join(' · '))}</p>
        <p>Largest pool rank move · ${shift(r.pool_shift)}</p>
        <p>Largest retained rank move · ${shift(r.list_shift)}</p></details>`).join('');
      return `<details class="ag-blocks"><summary>What drove the match · ${names.length} blocks</summary>
        <p>State through ${e(day(z.as_of))}<span data-state-day="${e(z.as_of)}"></span>.
        Revised inputs with assumed publication lags. ${z.absent.length?'Missing blocks · '+e(z.absent.map(g=>g.join(' / ')).join(', '))+'.':''}</p>
        <p>Lag in months where used · IP 2, CPI and unemployment 1, OECD prior edition, CAPE 1, earnings 3,
        Shiller long yield 1, fiscal balance 1 and quarterly GDP 3. Fed target applies from its dated change.</p>
        ${clocks.length?`<p>Daily inputs · ${clocks.join(' · ')}. H.15 uses the previous session at each
          scheduled 16:15 New York release on federal business days. H.15 age uses the latest Treasury close.</p>`:''}
        <h4>Contributions to squared distance</h4>
        <p>Each block has equal weight (${(100/names.length).toFixed(1)}%). Shares show how much of each gap it explains.</p>
        ${matches}<h4>Omit one block</h4>
        <p>The same ${e(z.pool)} complete months (${e(z.first)} to ${e(z.last)}) enter each search.
          Pool rank is before spacing. Retained rank is the position after spacing, among the selected dates.
          Original chart dates stay fixed.</p>${omissions}</details>`;
    }

    function otherPage(pages) {
      const v=state.view;
      let html='';
      if (v==='macro') {
        const keys={broad:'Broad',percentiles:'Percentiles',long:'Long history'};
        const menu=Object.fromEntries(Object.entries(keys).filter(([k])=>pages.some(p=>p.id.startsWith('macro-'+k+'-'))));
        if (!Object.hasOwn(menu,state.panel)) state.panel=Object.keys(menu)[0];
        const prefix='macro-'+state.panel+'-';
        pages=pages.filter(p=>p.id.startsWith(prefix));
        html=seg('panel',menu,state.panel,'Macro similarity')+' ';
      }
      const key=v==='cases'?'caseId':v;
      if (v==='cases') {
        const ids = edition().cases.flatMap(c=>c.pages);
        pages = pages.filter(p=>ids.includes(p.id));
      }
      if (!pages.length) return null;
      const p=pages.find(q=>q.id===state[key]) || pages[0];
      state[key]=p.id;
      const label={capex:'Investment cycle',macro:'Macro overlay',cases:'SPX episodes'}[v];
      const sel=options(pages.map(z=>[z.id,z.title]),p.id);
      const isFixed=p.fixed || (v==='cases'&&state.archive);
      const symbol=v==='macro'?p.id.slice(('macro-'+state.panel+'-').length):'SPX';
      const ref=p.lines[0], input=symbol.startsWith('input-');
      const field={'input-DXY':'DXY','input-Oil':'WTI','input-2s10s':'US2Y10Y'}[symbol];
      const h15=['input-TIPS','input-CP'].includes(symbol);
      const blocks=v==='macro' && pages.find(q=>q.state_blocks)?.state_blocks;
      // Older editions lack the input clock. The matching book is usable only
      // when its final observation falls in the same month by the state date.
      const last=field && assets.get(field)?.last;
      const observed=ref.observation || (input && blocks?.as_of===ref.end && blocks.observed[symbol.slice(6)]) ||
        (!blocks && last && last<=ref.end && last.slice(0,7)===ref.end.slice(0,7) ? last : null);
      const ageKey=field || (h15?'US10Y':symbol);
      const close=input?observed:ref.end;
      const age=!isFixed && close && assets.has(ageKey)?ageTag(ageKey,close):'';
      const clock=field||h15 ? (observed?` · ${field||'H.15'} through ${e(day(observed))}`:' · daily input date unavailable') : '';
      const older=v==='macro' && !input && ref.end.slice(0,7)<p.subtitle.slice(0,7);
      // Earlier editions embedded an unqualified, static age in the subtitle.
      const subtitle=v==='macro'?p.subtitle.replace(/(State stale by \d+ days?)\./,'$1 at build.'):p.subtitle;
      $('.ag-local').innerHTML=html+`<select aria-label="${label}" data-input="${key}">${sel}</select>
        <div class="ag-ref">${isFixed?'Fixed comparison':input?'State':'Reference'} · ${e(day(ref.end))}${clock} ${age}</div>
        <p>${e(subtitle)}${older?' The reference ends a month before the state. Historical lines end their lead-in in the matched month.':''}${h15 && observed?' Lag uses the US Treasury close. H.15 publication can follow it.':''}</p>`;
      if (v==='macro') $('.ag-local').insertAdjacentHTML('beforeend',stateBlocks(blocks,p));
      updateAges();
      return p;
    }

    async function show(mayReload=true) {
      const ticket=++epoch, v=state.view;
      const keepTable=$('.ag-joint')?.dataset.type===v && $('.ag-joint').open;
      chartStop?.();
      multi?.stop();
      mainMenu();
      const box=$('.ag-stage');
      box.innerHTML='<div class="ag-empty" role="status">Loading paths…</div>';
      try {
        let page;
        if (v==='multi') {
          if (!multi) {
            box.innerHTML='<div class="ag-empty" role="alert">Reload the app to load Multi. Other comparisons remain available.</div>';
            return;
          }
          await multi.open(assets,$('.ag-local'),box,()=>alive() && ticket===epoch);
          return;
        } else if (v==='asset'||v==='basket') {
          const m=assets.get(v==='asset'?state.symbol:'BASKET');
          if (!m?.rev) {
            box.innerHTML=`<div class="ag-empty">${e(m?.issue||'No public history')}.<br>${e(m?.source)}</div>`;
            return;
          }
          const book=await read('assets/'+m.symbol,m.rev);
          if (!alive() || ticket!==epoch) return;
          dailyControls(book,m);
          page=dailyPage(book,m,state);
        } else {
          const pages=await read(v,index.sections[v].rev);
          if (!alive() || ticket!==epoch) return;
          page=otherPage(pages);
        }
        if (page) {
          chartStop=plot(box,page,e);
          if (keepTable && $('.ag-joint')) $('.ag-joint').open=true;
        } else box.innerHTML='<div class="ag-empty">No eligible comparisons for this selection. Try a shorter window or allow partial histories.</div>';
      } catch(err) {
        if (!alive() || ticket!==epoch) return;
        if (err instanceof Mixed && mayReload) return load(false);
        box.innerHTML=retry(err instanceof Mixed?'Editions differ. The new publication is still propagating.':'This chart could not be loaded.');
      }
    }

    function change(key,value) {
      if (state.view==='multi' && key==='view' && value!=='multi') multi?.clearLink();
      if (key==='edition') {
        state.archive=value==='archive';
        if (state.view==='cases') state.view='asset';
      } else {
        state[key]=value;
        if (['symbol','method','win','forward'].includes(key)) store('analogs.'+key,value);
        if (key==='panel') {
          const [, ,...name]=state.macro.split('-');
          state.macro='macro-'+value+'-'+name.join('-');
        }
      }
      if (key==='edition') brief();
      if (key==='view' || key==='caseId') {
        root.querySelectorAll('.ag-case').forEach((b,i)=>{
          const chosen=state.view==='cases' && edition().cases[i].pages.includes(state.caseId);
          b.setAttribute('aria-pressed',String(chosen));
        });
      }
      show();
    }

    function scrollToChart() {
      scrollToSection($('.ag-explore'));
    }

    async function load(mayReload=true) {
      const ticket=++epoch;
      chartStop?.();
      multi?.stop();
      root.innerHTML='<div class="ag-empty" role="status">Loading historical comparisons…</div>';
      try {
        const next=await read('index');
        if (!alive() || ticket!==epoch) return;
        if (!validSummary(next.summary) || !validSummary(next.summary.archive) || !next.sections || !next.build_id ||
            !next.universe.every(a=>/^[A-Z0-9_]{1,32}$/.test(a.symbol))) throw Error('Incomplete');
        index=next;
        lastRead=Date.now();
        assets=new Map(index.universe.map(a=>[a.symbol,a]));
        if (!assets.has(state.symbol) || state.symbol==='BASKET') state.symbol='SPX';
        const count=index.universe.filter(x=>x.rev).length;
        const stamp=new Date(index.cutoff).toLocaleString('en-GB',
          {timeZone:'Asia/Singapore',day:'numeric',month:'short',year:'numeric',hour:'2-digit',minute:'2-digit'});
        root.innerHTML=`<div class="ag-bar ag-row"><div><h1>Analogs</h1>
          <span>${e(stamp)} SGT · ${count} charts</span></div>
          <div class="ag-tools"><button data-action="chart">Chart ↓</button><button data-action="retry">Refresh</button></div></div>
          <div data-attention></div>
          <section class="ag-brief" aria-label="SPX summary"></section>
          <section class="ag-explore" aria-label="Overlay explorer">
            <div class="ag-choose"></div><div class="ag-stage"></div></section>
          <details class="ag-guide"><summary>Reading the comparisons</summary>
            <p>Dates are local session labels. The edition stamp is Singapore time. The weekly file uses completed closes, including 17:00 New York for spot FX. Stale days are calendar days behind each expected close. The exchange clock retains its regular cutoff on early-close days.</p>
            <p>Every eligible date can match. Each line meets its own reference at zero. Scaling uses the last 60 daily changes at each endpoint. The vol-scaled score measures the RMS gap. Shape uses one minus correlation. DTW permits local timing shifts of up to five sessions. Displayed paths keep their original timing.</p>
            <p>The turn is the latest high or low with a three-volatility-unit move on each side within ten sessions. For the basket, SPX sets the turn on common dates. Each of the six legs has equal weight.</p>
            <p>Up to five matches sit at least 60 observations apart in the matching market. Each needs 60 later closes before the reference window and volatility sample. Longer continuations and projected SPX paths can overlap. They stop before a data break or the reference period. “Require full” ranks only dates with enough history.</p>
            <p>Macro panels use revised public releases with timing allowances. Fixed reports keep their original dates. Outcomes describe historical episodes. No forecast accuracy has been measured.</p>
          </details>`;
        brief();
        if (next.attention) attention?.($('[data-attention]'), [{
          built:next.cutoff, day:next.as_of, buildKey:next.attention,
          read:()=>read('attention',next.attention),
          match:r=>assets.get(r.id)?.rev && assets.get(r.id).last===r.obs_date && r.id!=='BASKET' &&
            Object.hasOwn(W,r.x.win) && Object.hasOwn(METHODS,r.x.method) && Object.hasOwn(H,r.x.forward),
          lag:r=>age(next,assets.get(r.id),Date.now()),
        }], ({id,x})=>{
          if (!assets.has(id)) return;
          Object.assign(state,{symbol:id,complete:false,native:false});
          // A desk row names the market only; the tab's own rows carry the settings too.
          if (Object.hasOwn(W,x.win) && Object.hasOwn(METHODS,x.method) && Object.hasOwn(H,x.forward))
            Object.assign(state,{win:String(x.win),method:x.method,forward:String(x.forward)});
          change('view','asset');
          $('.ag-picker > select')?.focus({preventScroll:true});
          scrollToChart();
        });
        await show(mayReload);
      } catch {
        if (alive() && ticket===epoch) root.innerHTML=retry('The weekly Analogs file is unavailable. The first publication may still be pending.');
      }
    }

    root.addEventListener('click',ev=>{
      const b=ev.target.closest('button');
      if (!b || !root.contains(b) || b.disabled) return;
      if (b.dataset.action==='retry') return load();
      if (b.dataset.action==='chart') return scrollToChart();
      if (b.dataset.set) return change(b.dataset.set,b.dataset.value);
      if (b.dataset.action==='find') {
        const panel=$('.ag-find');
        panel.hidden=!panel.hidden;
        if (!panel.hidden) {
          panel.querySelector('input').value='';
          panel.querySelector('select').innerHTML=choices();
          panel.querySelector('input').focus();
        }
      }
      if (b.dataset.case) {
        state.caseId=b.dataset.case;
        change('view','cases');
        scrollToChart();
      }
    });
    root.addEventListener('change',ev=>{
      const u=ev.target;
      if (u.dataset.input) change(u.dataset.input,u.value);
      if (u.dataset.flag) change(u.dataset.flag,u.checked);
    });
    root.addEventListener('input',ev=>{
      if (ev.target.closest('.ag-multi')) return;
      if (ev.target.type==='search') {
        const results=$('.ag-find select');
        results.innerHTML=choices(ev.target.value);
        results.selectedIndex=-1;
      }
    });
    root.addEventListener('keydown',ev=>{
      if (ev.target.closest('.ag-multi')) return;
      if (ev.target.type!=='search') return;
      if (ev.key==='Escape') $('.ag-find').hidden=true;
      if (ev.key==='Enter') {
        const option=$('.ag-find select option');
        if (option) change('symbol',option.value);
      }
    });
    load();
  }

  function outcomes(p,e) {
    const monthly=p.clock.startsWith('Months'), levels=p.clock==='Months from period end';
    if (!p.joint && !monthly) return '';
    const heading=p.lines.slice(1).map((l,i)=>`<th class="ag-line${i+1}"><i></i>
      ${levels?e(l.label)+'<br>':''}${e(short(l.end))}<br>${e(l.end.slice(0,4))}</th>`).join('');
    if (monthly) {
      const macro=p.id.startsWith('macro-');
      const steps=(macro?[1,3,6]:[12,24,36,48]).filter(x=>p.lines.some(l=>l.x.includes(x)));
      const rows=steps.map(x=>`<tr><th>+${x}m</th>${p.lines.slice(1).map(l=>{
        const v=l.y[l.x.indexOf(x)];
        if (!finite(v)) return '<td>—</td>';
        if (!levels) return '<td>'+signed(v,'')+'</td>';
        const diff=signed(v-l.y[l.zero],p.unit==='%'?' pp':' pts');
        return `<td>${v.toFixed(2)}<small>${diff}</small></td>`;
      }).join('')}</tr>`).join('');
      return `<details class="ag-joint" data-type="${macro?'macro':'capex'}"><summary>${levels?'Reported levels':'Changes from match'} · ${e(p.unit)}</summary>
        ${levels?'<p>Change from each issuer’s matched period appears below its reported value.</p>':''}
        <div><table><thead><tr><th>Match</th>${heading}</tr></thead><tbody>${rows}</tbody></table></div></details>`;
    }
    const body=p.joint.map(({name,unit,moves})=>{
      const cells=moves.map(v=>`<td>${signed(v,'',unit==='bp'?1:2)}</td>`).join('');
      return `<tr class="${name===p.title?'ag-current':''}"><th>${e(name)}<small>${e(unit)}</small></th>${cells}</tr>`;
    }).join('');
    return `<details class="ag-joint" data-type="basket"><summary>All six legs at +${p.h}</summary>
      <p>Each column follows one joint match. Yield changes are in basis points.</p>
      <div><table><thead><tr><th>Match</th>${heading}</tr></thead><tbody>${body}</tbody></table></div></details>`;
  }

  const isoDate = d=>typeof d==='string' && /^\d{4}-\d{2}-\d{2}$/.test(d) &&
    finite(Date.parse(d)) && isoDay(Date.parse(d))===d;
  const stateName = ['Calm','Mid','Stress'];
  const validCut = index=>isoDate(index?.as_of) && Date.parse(index.cutoff)<=Date.now() &&
    index.as_of===isoDay(Date.parse(index.cutoff)+8*3600000);

  // One byte for each possible match day. A missing state is never calm.
  // A bad extension must not affect the chart or its measured excursions.
  function pastStates(index) {
    const s=index?.regimes, missing=()=>[null,null];
    if (!s || !isoDate(s.first) || !isoDate(s.through) || s.through!==index.as_of ||
        !validCut(index) || typeof s.codes!=='string' || s.codes.length>60000)
      return missing;
    let codes;
    try { codes=bytes(s.codes); } catch { return missing; }
    const start=Date.parse(s.first);
    if (codes.length!==(Date.parse(s.through)-start)/86400000+1) return missing;
    const observed={};
    for (const key of ['VIX','US10Y']) {
      const d=s.observed?.[key], meta=index.universe?.find(r=>r.symbol===key);
      if (isoDate(d) && d<=s.through && (!index.universe ||
          (meta?.packed && d<=meta.last && meta.last<=meta.expected))) observed[key]=d;
    }
    const lookup = match=>{
      const t=Date.parse(match), code=codes[(t-start)/86400000];
      return ['VIX','US10Y'].map((axis,i)=>{
        const n=(code>>(4*i))&15;
        if (!n || n>12 || !observed[axis]) return null;
        const stamp=isoDay(t-((n-1)%4+1)*86400000);
        return stamp<s.first || stamp>observed[axis] ? null : {state:Math.floor((n-1)/4),stamp};
      });
    };
    lookup.observed=observed;
    return lookup;
  }

  // Use all and only the closes in this view, starting at the match.
  // Preserve signs on yields, short legs and the local portfolio overlay.
  function pathResult(l,h) {
    const y=l.nativePath || l.y.slice(l.zero), last=l.zero+h;
    if (l.x[last]!==h || y.length!==h+1 || y[0]!==0 || !y.every(finite) ||
        !isoDate(l.end) || !isoDate(l.through) || l.through<=l.end) return null;
    let prev;
    for (let j=0;j<=h;j++) {
      if (l.x[l.zero+j]!==j) return null;
      if (!l.dates) continue; // Fixed SPX archive has offsets only.
      const v=l.dates[l.zero+j], d=finite(v)?isoDay(v):v;
      if (!isoDate(d) || (j ? d<=prev : d!==l.end) || (j===h && d!==l.through)) return null;
      prev=d;
    }
    let mae=Math.min(...y), mfe=Math.max(...y);
    let low=y.indexOf(mae), high=y.indexOf(mfe);
    if (l.extrema) {
      // Int16 plots store independently measured native extremes. The strip
      // can round two different observations to the same displayed point.
      const ok=Array.isArray(l.extrema) && l.extrema.length===2 &&
        l.extrema.every(pair=>Array.isArray(pair) && pair.length===2 &&
          Number.isInteger(pair[0]) && pair[0]>=0 && pair[0]<=h && finite(pair[1]) &&
          Math.abs(pair[1]-y[pair[0]])<=l.precision);
      if (!ok || l.extrema[0][1]>Math.min(0,y[h]) || l.extrema[1][1]<Math.max(0,y[h]) ||
          Math.abs(mae-l.extrema[0][1])>l.precision || Math.abs(mfe-l.extrema[1][1])>l.precision) return null;
      [[low,mae],[high,mfe]]=l.extrema;
    }
    const scale=l.sigma*Math.sqrt(h);
    return {mae,mfe,low,high,move:y[h],scale:finite(scale)&&scale>0?scale:null};
  }

  function pathDrawer(p,e,index) {
    if (p.clock==='Months from period end' || !p.lines?.[1]) return '';
    const monthly=p.clock.startsWith('Months'), h=p.h || p.lines[1].x.at(-1);
    if (!Number.isInteger(h) || h<1 || h>250 || !validCut(index) ||
        !isoDate(p.lines[0].end) || p.lines[0].end>index.as_of) return '';
    const units=p.daily?p.native:p.unit, isDailyVol=units.toLowerCase().includes('daily volatility');
    const value=x=>signed(x,units==='%'?'%':units==='bp'?' bp':isDailyVol?' daily σ':
      units==='Monthly SD'?' monthly σ':' '+e(units),units==='bp'?1:2);
    const states=pastStates(index), axis=['VIX','US 10y RV'];
    const rows=p.lines.slice(1).map((line,i)=>{
      const r=pathResult(line,h);
      if (!r || (p.daily && (!finite(line.move) || line.move!==r.move)) ||
          line.through>=p.lines[0].end) return null;
      if (!p.daily && (isDailyVol || units==='Monthly SD')) r.scale=Math.sqrt(h);
      else if (monthly && line.zero>1 && line.y.slice(0,line.zero+1).every(finite)) {
        // For an unscaled macro panel, dispersion of monthly differences in
        // the chart's own units. Keep the anchor fixed even for a price path.
        const deltas=line.y.slice(1,line.zero+1).map((v,j)=>v-line.y[j]);
        const mean=deltas.reduce((a,b)=>a+b)/deltas.length;
        const sd=Math.sqrt(deltas.reduce((a,b)=>a+(b-mean)**2,0)/(deltas.length-1));
        if (sd>1e-10 && finite(sd)) r.scale=sd*Math.sqrt(h);
      }
      return {...r,i:i+1,line,labels:states(line.end)};
    }).filter(Boolean);
    const period='+'+h+(monthly?' months':' sessions');
    const heading='MAE / MFE and regimes · '+period+' · n '+rows.length;
    if (!rows.length) return '<p>'+heading+' · no complete paths</p>';
    const label=(d,offset)=>{
      if (finite(d)) return e(isoDay(d));
      return isoDate(d)?e(d):offset?'+'+offset:'Match';
    };
    const info=rows.map(r=>{
      const l=r.line;
      const amount=(v,k)=>'<td>'+value(v)+(r.scale?'<small>'+signed(v/r.scale,'σ')+'</small>':'')+
        '<small>'+label(l.dates?.[l.zero+k],k)+'</small></td>';
      const labels=r.labels.map((s,i)=>axis[i]+' '+(s?stateName[s.state]+' '+s.stamp:'unknown'));
      const rank=(/^#\d+/.exec(l.label)||[])[0] || '#'+r.i;
      return '<tr class="ag-line'+r.i+'"><th scope="row">'+rank+'<small>'+e(l.end)+'</small></th>'+
        amount(r.move,h)+amount(r.mae,r.low)+amount(r.mfe,r.high)+'</tr>'+
        '<tr><td colspan="4">'+labels.join(' · ')+'</td></tr>';
    });
    const finish=group=>value(median(group.map(r=>r.move)));
    const normalized=group=>group.length && group.every(r=>r.scale) ?
      signed(median(group.map(r=>r.move/r.scale)),'σ'):'';
    const summary=group=>{
      const scale=normalized(group);
      return '<td>'+finish(group)+(scale?'<small>'+scale+'</small>':'')+'<small>n '+group.length+'</small></td>';
    };
    const split=axis.map((name,i)=>{
      const unknown=rows.filter(r=>!r.labels[i]).length;
      return '<tr><th scope="row">'+name+'<small>'+unknown+' unknown</small></th>'+
        stateName.map((_,j)=>summary(rows.filter(r=>r.labels[i]?.state===j))).join('')+'</tr>';
    });
    const signedPath=p.clock.startsWith('Common')?'Positive signed returns count as favourable.':
      'An increase in the plotted quote counts as favourable, including a rise in yield.';
    const anchor=p.daily?'60-session risk at each match':monthly && units!=='Monthly SD'?
      'the lead-in SD of monthly chart changes':'the chart’s own risk scale';
    const scaling=rows.some(r=>r.scale)?' σ uses '+anchor+' × √'+h+'.':'';
    const stale=axis.map((name,i)=>{
      const key=i?'US10Y':'VIX', d=states.observed?.[key];
      return isoDate(d)&&d<=index.as_of?name+' '+d+' <span class="ag-stale" data-age="'+key+'" data-close="'+d+'"></span>':'';
    }).filter(Boolean);
    const scenario=!p.daily && !monthly?' This page is grouped by final move.':'';
    const pooled=normalized(rows);
    return '<details class="ag-paths"><summary>'+heading+'</summary>'+
      '<p>Worst and best '+(monthly?'monthly observations':'closes')+' from match, including zero. '+
      signedPath+scaling+' Complete paths only.'+scenario+'</p>'+
      '<table><thead><tr><th>Match</th><th>End</th><th>MAE</th><th>MFE</th></tr></thead>'+
      '<tbody>'+info.join('')+'</tbody></table>'+
      '<p>Median finish (n '+rows.length+') <b>'+finish(rows)+(pooled?' · '+pooled:'')+'</b>. '+
      'Small samples can overlap. Each split uses the preceding US session and its own prior 3y terciles. '+
      '10y RV uses 21 daily Treasury yield changes.</p>'+
      '<table><thead><tr><th>Finish</th><th>Calm</th><th>Mid</th><th>Stress</th></tr></thead>'+
      '<tbody>'+split.join('')+'</tbody></table><p>'+(stale.length?'Histories through '+stale.join(' · '):
        'Regime history unavailable in this edition.')+'</p></details>';
  }

  function drawPlot(box,p,e,joint=null,index) {
    const lines=p.lines, $=s=>box.querySelector(s);
    const fullLeft=Math.min(...lines.map(l=>l.x[0])), fullRight=p.h||Math.max(...lines.map(l=>l.x.at(-1)));
    const total=fullRight-fullLeft, hidden=new Set(), pointers=new Map();
    // Filing panels use annual points on a month axis. Snap only to observations.
    const increment=Math.min(...lines.map(l=>l.x[1]-l.x[0]));
    const minSpan=Math.min(total,Math.max(5,increment*1.5));
    const asOf=lines[0].end, units=p.daily?p.native:'';
    const nativeValue=(x)=>signed(x,units==='bp'?' bp':units,units==='bp'?1:2);
    const finals=lines.slice(1).map(l=>l.move).filter(finite);
    const partial=p.daily && finals.length<lines.length-1;
    const n=finals.length;
    const stats=p.daily ? `<div class="ag-outcome"><b>+${p.h} sessions</b>
       ${n?`<span>${joint?n+' complete':finals.filter(v=>v>0).length+'/'+n+' up'}</span><span>Median <b>${nativeValue(median(finals))}</b></span>
       <span>Range ${nativeValue(Math.min(...finals))} to ${nativeValue(Math.max(...finals))}</span>`:'No full paths'}</div>
       ${partial?`<p class="ag-stale">${lines.length-1-n} of ${lines.length-1} paths end early. Only complete paths enter these figures.</p>`:''}`:'';
    const leadLabel = p.daily && !p.lines[0].note?'Reference':p.lines[0].label;
    const rows=lines.map((l,i)=>{
      const caption=`${day(l.start)} – ${day(l.end)}`;
      const distance=finite(l.distance)?` · ${p.method==='shape'?(joint||p.joint?'mean ρ ':'ρ ')+(1-l.distance).toFixed(3):'gap '+l.distance.toFixed(2)}`:'';
      const detail=`${i?'Through '+day(l.through)+distance:leadLabel}`;
      const move=p.daily?(i?nativeValue(l.move):'—'):'';
      return `<button class="ag-entry ag-line${i}" data-line="${i}" aria-pressed="true" aria-label="Toggle ${e(l.label)} ${e(caption)}">
        <i></i><span><strong>${e(caption)}</strong>
        <small>${i&&!p.daily?e(l.label)+' · ':''}${e(detail)}</small>
        ${l.note?`<small>${e(l.note.replace(/(stale by \d+ days?) vs last completed close/,'$1 at build'))}</small>`:''}</span>
        <b>${e(move)}</b></button>`;
    }).join('');
    const title=p.daily?`${e(p.title)} · ${p.w} sessions`:e(p.title.replace(/ · \d{4}-\d\d-\d\d$/,''));
    box.innerHTML=`<div class="ag-plot-head ag-row"><div><h3>${title}</h3>
         <small>${e(p.unit)}${p.daily?' · '+e(p.n.toLocaleString('en-GB'))+' eligible dates':''}</small></div>
       <div class="ag-zoom" aria-label="Chart zoom">
         <button data-zoom="out" aria-label="Zoom out">−</button>
         <button data-zoom="reset">Reset</button>
         <button data-zoom="in" aria-label="Zoom in">+</button>
       </div></div>
       <div class="ag-frame">
         <svg class="ag-svg" xmlns="http://www.w3.org/2000/svg" tabindex="0" role="img"
           aria-label="${e(p.title)} · ${e(p.clock)}. Arrow keys inspect. Plus and minus zoom. Escape resets."></svg>
         <div class="ag-tip" hidden></div>
       </div>
       <div class="ag-axis">${e(p.clock)}</div>
       ${joint?.band?`<div class="ag-band-key"><i></i>Median and full range · ${joint.band.count[0]} at match, ${joint.band.count[p.h]} at +${p.h}
         <button data-range aria-pressed="true">Hide band</button></div>`:''}
       <div class="ag-row ag-hint"><span>Drag to inspect · pinch to zoom</span><button data-unhide>Show all</button></div>
       ${stats}${joint?`<div class="ag-shortcuts">
         <button data-jump="inputs">Settings ↑</button>
         <button data-jump="pairs">Correlations ↓</button>
         <button data-jump="pnl">${joint.band?'Contributions':'Moves'} ↓</button></div>`:outcomes(p,e)}
       ${pathDrawer(p,e,index)}
       <div class="ag-leghead"><span>Start to match · tap to hide</span>
       <span>${p.daily?'+'+p.h+' move':'Calendar dates'}</span></div>
       <div class="ag-legend">${rows}</div>
       <div class="ag-foot">${e(p.source)}${p.daily?' · reference '+e(day(asOf)):''}</div>
       ${joint?.tables||''}`;
    const svg=$('.ag-svg'), tip=$('.ag-tip');
    let band=joint?.band;
    let left=fullLeft, right=fullRight, xScale,yScale, width, height, cursor=null, pinch=null, drag=null;
    const pad={l:40,r:12,t:26,b:27};
    const clamp=(x,l,h)=>Math.max(l,Math.min(h,x));
    const xFrom=client=>left+(client-svg.getBoundingClientRect().left-pad.l)/(width-pad.l-pad.r)*(right-left);
    const fix=n=>+n.toFixed(2);
    const stencil=(k,x1,y1,x2,y2)=>`<line class="${k}" x1="${x1}" x2="${x2}" y1="${y1}" y2="${y2}"/>`;
    const label=(text,x,y,anchor='middle')=>`<text x="${x}" y="${y}" text-anchor="${anchor}">${e(text)}</text>`;
    const suffix=p.unit==='%'||joint?.band?'%':p.unit==='bp'?' bp':'';
    function inspect(target) {
      const overlay=$('.ag-focus');
      if (!overlay) return;
      if (!finite(target) || target<left-.51 || target>right+.51) {
        cursor=null; tip.hidden=true; overlay.innerHTML=''; return;
      }
      const x=increment*clamp(Math.round(target/increment),Math.ceil(left/increment),Math.floor(right/increment));
      cursor=x;
      const px=xScale(x);
      let dots=stencil('ag-track',px,pad.t,px,height-pad.b);
      let content='';
      lines.forEach((l,i)=>{
        if (hidden.has(i)) return;
        const point=l.x.indexOf(x), y=l.y[point];
        if (!finite(y)) return;
        dots+=`<circle class="ag-line${i}" cx="${px}" cy="${yScale(y)}" r="3.4"/>`;
        const stamp=l.dates?.[point] ?? (x===0?l.end:point===0?l.start:point===l.x.length-1?l.through:null);
        const value=p.clock==='Months from period end'
          ? y.toFixed(2)+suffix+' · '+signed(y-l.y[l.zero],p.unit==='%'?' pp':' pts')
          : signed(y,suffix);
        content+=`<div class="ag-line${i}"><i></i>${e(stamp!=null?day(stamp):l.label)}<b>${value}</b></div>`;
      });
      if (band && finite(band.mid[x])) {
        content+=`<div>Median · ${band.count[x]}<b>${signed(band.mid[x])}</b></div>`;
      }
      overlay.innerHTML=dots;
      tip.hidden=!content;
      tip.innerHTML=`<strong>${e(x===0?'Match':tick(x)+' · '+p.unit)}</strong>${content}`;
      tip.classList.toggle('ag-right',px<width*.57);
    }

    function draw() {
      width=Math.max(210,Math.round(svg.getBoundingClientRect().width));
      height=Math.round(svg.getBoundingClientRect().height)||300;
      const w=width-pad.l-pad.r, h=height-pad.t-pad.b;
      const ys=[];
      if (band) for (let j=0;j<band.count.length;j++) {
        if (j>=left-1 && j<=right+1 && band.count[j]) ys.push(band.low[j],band.high[j]);
      }
      lines.forEach((l,i)=>{
        if (hidden.has(i)) return;
        for (let j=0;j<l.x.length;j++) {
          if (l.x[j]>=left-increment && l.x[j]<=right+increment && finite(l.y[j])) ys.push(l.y[j]);
        }
      });
      if (!ys.length) ys.push(0);
      const min=Math.min(...ys),max=Math.max(...ys), space=(max-min)*.07||1;
      const lo=min-space, hi=max+space;
      xScale=x=>fix(pad.l+(x-left)/(right-left)*w);
      yScale=y=>fix(pad.t+(hi-y)/(hi-lo)*h);
      const X=xScale,Y=yScale, yb=height-pad.b, end=width-pad.r;
      svg.setAttribute('viewBox',`0 0 ${width} ${height}`);
      let d=`<defs><clipPath id="ag-bounds"><rect x="${pad.l}" y="${pad.t}" width="${w}" height="${h}"/></clipPath></defs>`;
      const pivot=clamp(X(0),pad.l,end);
      if (pivot<end) {
        d+=`<rect class="ag-shade" x="${pivot}" y="${pad.t}" width="${end-pivot}" height="${h}"/>`;
        if (end-pivot>60) d+=label('After',(end+pivot)/2,15);
      }
      if (pivot-pad.l>74) d+=label('Lead-in',(pad.l+pivot)/2,15);
      const raw=(hi-lo)/5, power=10**Math.floor(Math.log10(raw));
      const step=power*[1,2,2.5,5,10].find(n=>power*n>=raw);
      for (let i=Math.ceil(lo/step);i<=Math.floor(hi/step);i++) {
        const y=Y(step*i);
        d+=stencil(i?'ag-grid':'ag-base',pad.l,y,end,y)+label(+((step*i).toPrecision(4)),pad.l-6,y+4,'end');
      }
      const placed=[];
      const put=(x,major=false)=>{
        if (x<left||x>right) return;
        const px=X(x), align=px>end-17?'end':px<pad.l+12?'start':'middle';
        const size=String(tick(x)).length*7.5;
        const a=px-(align==='end'?size:align==='start'?0:size/2), b=a+size;
        if (placed.some(([l,r])=>b+10>l && r+10>a)) return;
        placed.push([a,b]);
        d+=stencil(major?'ag-pivot':'ag-grid',px,pad.t,px,yb)+label(tick(x),px,yb+17,align);
      };
      put(0,true); put(Math.ceil(left/increment)*increment); put(Math.floor(right/increment)*increment);
      const gap=Math.max(increment,(right-left)*65/w);
      const every=[1,2,3,5,6,10,12,20,25,30,50,60,100,125,200,250,500].find(a=>a>=gap)||500;
      for (let k=Math.ceil(left/every)*every;k<right;k+=every) put(k);
      d+='<g clip-path="url(#ag-bounds)">';
      // The band always uses all available episodes at each offset. Hiding
      // a line changes visibility only. Never extend a truncated trace.
      if (band) {
        const points=band.count.flatMap((n,x)=>n?[x]:[]);
        const path=(which,xs)=>xs.map(j=>X(j)+','+Y(band[which][j])).join('L');
        d+=`<path class="ag-envelope" d="M${path('low',points)}L${path('high',[...points].reverse())}Z"/>`;
        d+=`<path class="ag-median" d="M${path('mid',points)}"/>`;
      }
      for (let i=lines.length-1;i>=0;i--) {
        if (hidden.has(i)) continue;
        const l=lines[i];
        let path='',pts='',start=true;
        for (let j=0;j<l.x.length;j++) {
          const x=X(l.x[j]),v=l.y[j];
          if (!finite(v)) { start=true; continue; }
          const y=Y(v);
          path+=(start?'M':'L')+x+','+y; start=false;
          if (j===l.y.length-1 || l.x.length<10) pts+=`<circle cx="${x}" cy="${y}" r="${i?2.5:3.7}"/>`;
        }
        d+=`<g class="ag-line${i}"><path d="${path}"/>${pts}</g>`;
      }
      svg.innerHTML=d+'</g><g class="ag-focus"></g>';
      $('[data-zoom="out"]').disabled=right-left>=total-.01;
      $('[data-zoom="in"]').disabled=right-left<=minSpan+.01;
      $('.ag-hint span').textContent=right-left<total-.01?'Drag to pan · tap for values':'Drag to inspect · pinch to zoom';
      $('[data-unhide]').disabled=!hidden.size;
      inspect(cursor);
    }

    function setRange(span,anchor,position) {
      span=clamp(span,minSpan,total);
      left=clamp(anchor-span*position,fullLeft,fullRight-span);
      right=left+span;
      cursor=null;
      draw();
    }
    function zoom(factor,anchor=clamp(0,left,right)) {
      setRange((right-left)*factor,anchor,clamp((anchor-left)/(right-left),0,1));
    }
    function reset() { hidden.clear(); setRange(total,0,-fullLeft/total); sync(); }
    function sync() {
      box.querySelectorAll('[data-line]').forEach(b=>b.setAttribute('aria-pressed',String(!hidden.has(+b.dataset.line))));
    }
    function click(ev) {
      const b=ev.target.closest('button');
      if (!b) return;
      if (b.dataset.zoom==='reset') reset();
      if (b.dataset.zoom==='in') zoom(.66);
      if (b.dataset.jump) {
        if (b.dataset.jump==='inputs') return scrollToSection(box.parentElement.querySelector('.ag-multi'));
        const key=b.dataset.jump==='pairs'?'pairs':joint?.band?'pnl'+p.h:'moves';
        const panel=$(`[data-table="${key}"]`);
        if (panel) {
          panel.open=true;
          scrollToSection(panel);
        }
      }
      if (b.hasAttribute('data-range')) {
        band=band?null:joint.band;
        b.setAttribute('aria-pressed', String(!!band));
        b.textContent=band?'Hide band':'Show band';
        draw();
      }
      if (b.dataset.zoom==='out') zoom(1/.66);
      if (b.hasAttribute('data-line')) {
        const i=+b.dataset.line;
        if (hidden.has(i)) hidden.delete(i);
        else if (hidden.size<lines.length-1) hidden.add(i);
        else hidden.clear();
        sync(); draw();
      }
      if (b.hasAttribute('data-unhide')) { hidden.clear(); sync(); draw(); }
    }
    svg.onkeydown=ev=>{
      if (ev.key==='+' || ev.key==='=') zoom(.66);
      else if (ev.key==='-') zoom(1/.66);
      else if (ev.key==='Escape') reset();
      else if (['ArrowLeft','ArrowRight'].includes(ev.key)) {
        const jump=ev.key==='ArrowRight'?increment:-increment;
        inspect(clamp((cursor??clamp(0,left,right))+jump,Math.ceil(left),Math.floor(right)));
      } else return;
      ev.preventDefault();
    };
    svg.onpointerdown=ev=>{
      if (ev.button!==0) return;
      pointers.set(ev.pointerId,ev.clientX);
      svg.setPointerCapture?.(ev.pointerId);
      if (pointers.size===2) {
        const [a,b]=pointers.values();
        pinch={distance:Math.max(10,Math.abs(a-b)),span:right-left,anchor:xFrom((a+b)/2)};
        drag=null;
      } else {
        drag={px:ev.clientX,from:left,span:right-left};
        inspect(xFrom(ev.clientX));
      }
    };
    svg.onpointermove=ev=>{
      if (pointers.has(ev.pointerId)) pointers.set(ev.pointerId,ev.clientX);
      if (pinch && pointers.size===2) {
        const [a,b]=pointers.values();
        setRange(pinch.span*pinch.distance/Math.max(10,Math.abs(a-b)),pinch.anchor,
          clamp((xFrom((a+b)/2)-left)/(right-left),0,1));
      } else if (drag && drag.span<total-.01 && Math.abs(ev.clientX-drag.px)>3) {
        setRange(drag.span,drag.from+(drag.px-ev.clientX)*drag.span/(width-pad.l-pad.r),0);
      } else if (drag || ev.pointerType==='mouse') inspect(xFrom(ev.clientX));
    };
    svg.onpointercancel=svg.onpointerup=ev=>{
      pointers.delete(ev.pointerId); pinch=drag=null;
      if (ev.type==='pointercancel') inspect(null);
    };
    svg.onpointerleave=ev=>{ if (ev.pointerType==='mouse' && !pointers.size) inspect(null); };
    svg.onblur=()=>inspect(null);
    svg.ondblclick=reset;
    svg.addEventListener('wheel',ev=>{
      if (!ev.ctrlKey && !ev.metaKey) return;
      ev.preventDefault(); zoom(ev.deltaY<0 ? .82 : 1/.82,xFrom(ev.clientX));
    },{passive:false});
    box.addEventListener('click',click);
    draw();
    const watch=new ResizeObserver(()=>{ if (svg.isConnected) draw(); });
    watch.observe(svg);
    return ()=>{ watch.disconnect(); box.removeEventListener('click',click); };
  }
  if (typeof module !== 'undefined' && module.exports) module.exports={dailyEpisodes,episodeGroups,pastStates,pathResult,pathDrawer,dailyPage};
  else window.MacroDeskAnalogs={render,unmount,age};
})();
