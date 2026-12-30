// Dated FX option percentiles. Only the Vol job chooses marks, ranks and exclusions.
(() => {
  'use strict';
  const editions = {'5-day':'5-day median', '1-day':'Latest day'}; // maps5.json and maps.json
  let edition = '5-day', fiveDay = true; // The map opens on this one; the Vols box switches.
  const useEdition = k => { edition=k; fiveDay=k==='5-day'; };
  const base = 'https://raw.githubusercontent.com/mayank201181/Claudemacrotrades/vol-data/';
  const names = {gamma:'Gamma', vega:'Vega', fva:'FVA', correlation:'Correlation', spread:'Implied vs realised'};
  const terms = {gamma:['1W','2W','1M','2M','3M'], vega:['6M','1Y','2Y'], fva:['1M1M','2M1M','3M3M','6M6M'],
    correlation:['3M','6M','1Y'], spread:['3M','6M','1Y']};
  // On the page: only what passed the check of 30 Dec 2026 (docs/status/159.md). The Vol job still builds and checks every map.
  const shown = {gamma:['1M']};
  const current = r => r.age<=7 && r.x.n>=20;
  const notes = () => ({
    gamma:'ATM straddle premium divided by the spot range over the same number of sessions.'+
      (fiveDay?'':' IV is one day\u2019s median of public DTCC trades, '+
      'so dots jump: in the year to 29 Dec 2026 the 1M IV percentile typically moved about 9 points from one quoted day to the next '+
      '(15 in USDJPY, about 20 in USDCAD and USDCHF). A dot near a 50 line can change sides on noise.'),
    vega:fiveDay?'Both ATM vols use the same five sessions.':'Calendar ratio uses the two ATM vols on the same date.',
    fva:'Forward vol from total variance. Time in years = sessions / 252. '+
      (fiveDay?'All vols use the same five sessions.':'All vols on the same date.'),
    correlation:'Buy and sell refer to correlation, not the pair. Positive means both currencies rise or fall together against USD.',
    spread:'daily closes, not fixings; ATM vol, not a swap strike'
  });
  function axes(map,t) {
    return {
      gamma:[t+' ATM IV','Straddle / range','IV','ratio'],
      vega:[t+' ATM IV',t+' IV / 3M IV','IV','ratio'],
      fva:[t+' forward vol','Forward vol / '+t.slice(2)+' ATM IV','fwd vol','ratio'],
      correlation:[t+' implied correlation','Implied − realised correlation','implied','gap'],
      spread:[t+' ATM IV','IV − realised vol','IV','gap']
    }[map];
  }

  const number = Number.isFinite;
  const pair = s => typeof s==='string' && /^[A-Z]{6}$/.test(s);
  const stamp = s => typeof s==='string' && /^\d{4}-\d\d-\d\d$/.test(s) &&
    number(Date.parse(s)) && new Date(s).toISOString().slice(0,10)===s;
  const text = s => typeof s==='string' && s.length>0 && s.length<=250;
  const axis = (a,d) => number(a.value) && number(a.p) && a.p>=0 && a.p<=100 &&
    Number.isInteger(a.n) && a.n>0 && stamp(a.first) && a.first<d;
  const validWindow = (i,d) => Number.isInteger(i.days) && i.days>=3 && i.days<=5 &&
    stamp(i.first) && stamp(i.last) && i.first<i.last && i.last<=d &&
    number(i.last_iv) && i.last_iv>0 && i.last_iv<2000 && i.pool===1 && i.n>=3 &&
    Number.isInteger(i.prints) && i.prints>=i.n+3*(i.days-1);
  function validRow(r,map,asOf) {
    const {x,y,date,extra:e,comparison:c} = r;
    if (!stamp(date) || date>asOf || r.age!==(Date.parse(asOf)-Date.parse(date))/86400000 ||
        !axis(x,date) || !axis(y,date) || x.n!==y.n || x.first!==y.first || !number(r.score) || Math.abs(100-x.p-y.p-r.score)>.0001 ||
        r.watch!==(x.p<50 && y.p<50?'Buy watch':x.p>50 && y.p>50?'Sell watch':'Mixed') ||
        !['mixed','forward'].includes(r.basis) || typeof r.carry!=='boolean' || !r.flags.every(text) ||
        r.inputs[0]?.symbol!==r.pair || !r.inputs.every(i => pair(i.symbol) && /^\d[WMY]$/.test(i.tenor) &&
          number(i.iv) && i.iv>0 && (i.n===null || i.forward<=i.n) && [i.forward,i.n,i.pool].every(n=>n===null || Number.isInteger(n) && n>=0)) ||
        (c && !(axis(c.x,date) && axis(c.y,date) && number(c.score)))) return false;
    if (fiveDay && (!r.inputs.every(i=>validWindow(i,date)) || !r.inputs.some(i=>i.last===date))) return false;
    if (map==='gamma') return number(e.range) && e.range>0 && number(e.premium) &&
      [e.low_date,e.high_date].every(s=>stamp(s) && s<=date) && [e.low_out,e.high_out].every(s=>stamp(s) && s>date) &&
      (e.flat===null || axis(e.flat,'9999-12-31') && e.flat.first<=date);
    if (map==='correlation') return Math.abs(x.value)<=1 && number(e.realised) && Math.abs(e.realised)<=1;
    return map!=='spread' || number(e.rv) && e.rv>=0;
  }
  function check(doc,index) {
    if (doc.v!==1 || typeof doc.preview!=='boolean' || !stamp(doc.as_of) || doc.as_of!==index.as_of ||
        !/^[a-f0-9]{20}$/.test(doc.build_id) || doc.build_id!==index.build_id) throw Error();
    const fx=index.universe?.filter(r=>r.asset_class==='fx').map(r=>r.symbol);
    for (const [map,list] of Object.entries(terms)) for (const t of list) for (const look of ['1Y','2Y']) {
      const {rows,missing} = doc.maps[map][t][look];
      const symbols = [...rows,...missing].map(r=>r.pair);
      const expected=fx?.filter(s=>map!=='correlation' || !s.includes('USD'));
      if (expected && (expected.length!==symbols.length || !expected.every(s=>symbols.includes(s)))) throw Error();
      if (!symbols.every(pair) || new Set(symbols).size!==symbols.length ||
          !rows.every(r=>validRow(r,map,doc.as_of)) || !missing.every(r=>text(r.reason))) throw Error();
    }
  }

  const fmtDate = new Intl.DateTimeFormat('en-GB',{day:'numeric',month:'short',year:'numeric',timeZone:'UTC'});
  const day = s => fmtDate.format(Date.parse(s));
  const signed = (n,k=1) => (n>0?'+':'')+n.toFixed(k);
  const rank = a => '<b>p'+Number(a.p.toFixed(1))+'</b> · '+a.n+' day'+(a.n===1?'':'s')+' since '+day(a.first);
  const value = (v,map,k) => map==='correlation' ? signed(v,3) : k==='x' ? v.toFixed(2)+'%' :
    map==='spread' ? signed(v,2)+' vol' : v.toFixed(2)+'×';
  const tone = r => r.watch==='Mixed'?'neutral':r.watch==='Buy watch'?'buy':'sell';
  const thin = (r,doc) => !!(r.flags.length || r.age || doc.preview);
  const quadrant = r => [r.x.p,r.y.p].map(p=>p===50?'=':p<50?'L':'H').join('');
  const age = r => day(r.date)+' · '+(r.age ? '<span class="warn">stale by '+r.age+' day'+(r.age===1?'':'s')+'</span>' : '0d at edition');
  const leg = i => i.symbol+' '+i.tenor+' '+i.iv.toFixed(2)+'%';
  const legInfo = i => (i.n===null?'Print count unavailable':i.n+' prints · '+(i.forward??'—')+' forward')+
    (i.pool>1?' · '+i.pool+' sessions':'');
  const shortDate = new Intl.DateTimeFormat('en-GB',{day:'numeric',month:'short',timeZone:'UTC'});
  function windowInfo(i) {
    const sameYear=i.first.slice(0,4)===i.last.slice(0,4);
    const format=s=>sameYear?shortDate.format(Date.parse(s)):day(s);
    const first=i.first.slice(0,7)===i.last.slice(0,7)?Number(i.first.slice(8)):format(i.first);
    return 'median of '+i.days+' days, '+first+' to '+format(i.last);
  }
  function input(i,inTable) {
    const label=leg(i)+(inTable?' <span>('+(fiveDay?i.prints:i.n??'—')+')</span>':'');
    if (!fiveDay) return label+(inTable?'':'<small>'+legInfo(i)+'</small>');
    return label+'<small>'+windowInfo(i)+(inTable?'':' · '+i.prints+' prints')+'</small>'+
      '<small>Latest 1-day IV '+i.last_iv.toFixed(2)+'%'+(inTable?'':' · '+legInfo(i))+'</small>';
  }
  const additional = (map,e) => map==='gamma'?'Premium '+e.premium.toFixed(2)+'% · range '+e.range.toFixed(2)+'%' :
    map==='spread'?'Realised '+e.rv.toFixed(2)+'%':map==='correlation'?'Realised '+signed(e.realised,3):'';
  const axisText = (a,map,k) => '<strong>'+value(a.value,map,k)+'</strong><small>'+rank(a)+'</small>';

  // Labels move, never the observations. Reserve space for every marker and keep
  // titles outside the plot. Use free rectangles nearest to each anchor first.
  function labels(points,chosen,left,top,w,h,phone) {
    const lw=phone?58:61, lh=20, used=[], placed=[];
    const targets = phone ? points.filter((pt,i)=>i<3 || pt.r===chosen) : points;
    const slots=[];
    for (let y=top+lh/2; y<=top+h-lh/2; y+=lh) {
      for (let x=left+lw/2; x<=left+w-lw/2; x+=lw) slots.push({x,y});
    }
    const clear = p => p.x>=left+lw/2 && p.x<=left+w-lw/2 && p.y>=top+lh/2 && p.y<=top+h-lh/2 &&
      !used.some(q=>Math.abs(p.x-q.x)<lw && Math.abs(p.y-q.y)<lh) &&
      !points.some(q=>Math.abs(p.x-q.x)<lw/2+9 && Math.abs(p.y-q.y)<lh/2+9);
    for (const point of targets) {
      const {x,y}=point;
      const side = [1,-1].map(sign=>({x:x+sign*(lw/2+10),y}));
      const near = [-21,21].flatMap(dy=>[0,-lw/2,lw/2].map(dx=>({x:x+dx,y:y+dy})));
      const dist = p => (p.x-x)**2+(p.y-y)**2;
      const at = [...side,...near].find(clear) || slots.filter(clear).sort((a,b)=>dist(a)-dist(b))[0];
      if (!at) return null;
      placed.push({...at,point});
      used.push(at);
    }
    return placed;
  }

  function draw(el,rows,chosen,doc,{map,term},select) {
    const width = Math.floor(el.clientWidth);
    if (!width) return;
    const phone=width<560, left=34, top=43, w=width-left-16;
    let h=phone?270:360, points, placed;
    // A very dense slice may need more room to label every pair.
    do {
      points=rows.map(r=>({r,x:left+w*r.x.p/100,y:top+h*(1-r.y.p/100)}));
      placed=labels(points,chosen,left,top,w,h,phone);
      if (!placed) h+=80;
    } while (!placed && h<2400 && w>90);
    const [xTitle,yTitle,xShort,yShort]=axes(map,term);
    const topEnd=top+h, right=left+w;
    const text = (x,y,s,cls='',anchor='middle') => '<text x="'+x+'" y="'+y+'" text-anchor="'+anchor+'" class="'+cls+'">'+s+'</text>';
    const quads = ['LH','HH','LL','HL'].map((q,i)=>{
      const hi=i%2,lo=i>=2;
      return '<rect class="mp-'+q+'" x="'+(left+hi*w/2)+'" y="'+(top-32+(lo?h/2+32:0))+'" width="'+w/2+'" height="'+(h/2+(lo?26:32))+'"/>'+
        text(left+w*(.25+hi/2),lo?topEnd+19:top-16,(hi?'High ':'Low ')+xShort+' / '+(lo?'low ':'high ')+yShort,'mp-q');
    }).join('');
    const grid=[0,25,50,75,100].map(t=>{
      const x=left+w*t/100,y=topEnd-h*t/100;
      return '<path class="mp-grid'+(t===50?' mp-mid':'')+'" d="M'+x+' '+top+' v'+h+' M'+left+' '+y+' h'+w+'"/>'+
        text(x,topEnd+42,t)+text(left-11,y+4,t,'','end');
    }).join('');
    const links=[],tags=[];
    for (const {x,y,point:p} of placed || []) {
      const on=p.r===chosen, id=p.r.pair;
      links.push('<line class="mp-link'+(on?' mp-on':'')+'" x1="'+p.x+'" y1="'+p.y+'" x2="'+x+'" y2="'+y+'"/>');
      tags.push('<g data-id="'+id+'" class="mp-label'+(on?' mp-on':'')+'"><rect x="'+(x-28)+'" y="'+(y-9)+'" width="56" height="18" rx="4"/>'+
        text(x,y+4,id)+'</g>');
    }
    const dots = points.slice().sort((a,b)=>(a.r===chosen)-(b.r===chosen)).map(({x,y,r})=>
      '<g data-id="'+r.pair+'" tabindex="0" role="button" aria-label="'+r.pair+' '+r.watch+'" aria-pressed="'+(r===chosen)+
      '" class="mp-dot mp-'+tone(r)+(thin(r,doc)?' mp-thin':'')+'" transform="translate('+x+','+y+')">'+
      '<title>'+r.pair+' · '+r.watch+'</title><circle r="9" class="mp-ring"/><circle r="5" class="mp-mark"/>'+
      (r.carry?'<path d="M-3 -9 h6" class="mp-carry"/>':'')+'</g>').join('');
    el.innerHTML='<div class="mp-axis">↑ '+yTitle+' percentile</div><svg width="100%" height="'+(topEnd+48)+'" aria-label="'+
      names[map]+' percentiles">'+quads+grid+links.join('')+dots+tags.join('')+'</svg><div class="mp-axis">'+xTitle+' percentile →</div>';
    // For stacked marks, a second tap cycles the pairs at that exact location.
    const svg=el.querySelector('svg');
    svg.onclick=event=>{
      if (event.target.closest('.mp-label')) return;
      const b=svg.getBoundingClientRect(),x=event.clientX-b.left,y=event.clientY-b.top;
      const distance=p=>Math.hypot(p.x-x,p.y-y);
      const nearest=points.slice().sort((a,b)=>distance(a)-distance(b))[0];
      if (!nearest || distance(nearest)>22) return;
      const group=points.filter(p=>p.x===nearest.x && p.y===nearest.y);
      event.stopPropagation();
      const next=group[(group.findIndex(p=>p.r===chosen)+1)%group.length];
      select(next.r.pair);
    };
  }

  function panel(r,doc,{map,term},esc) {
    const titles=axes(map,term), e=r.extra, c=r.comparison;
    const flags = r.flags.filter(f=>!f.startsWith('Stale by '));
    if (r.carry) flags.push('Carry sensitive');
    const metric=(k,i)=>'<div><span>'+titles[i]+'</span>'+axisText(r[k],map,k)+'</div>';
    const gamma=map==='gamma'?'<div class="mp-flat"><b>Next session flat · IV unchanged</b>'+
      (e.flat?axisText(e.flat,map,'y'):'<small>Ratio unavailable</small>')+
      ['high','low'].map(k=>'<div>'+(k==='high'?'High':'Low')+' '+day(e[k+'_date'])+' · out '+day(e[k+'_out'])+'</div>').join('')+'</div>':'';
    return '<header><h2>'+r.pair+'</h2><b class="mp-'+tone(r)+'">'+r.watch+' · '+signed(r.score)+'</b></header>'+
      '<div class="mp-date">'+age(r)+'</div><div class="mp-metrics">'+metric('x',0)+metric('y',1)+'</div>'+
      '<div class="mp-inputs">'+r.inputs.map(i=>'<div>'+input(i,false)+'</div>').join('')+
      additional(map,e)+'</div>'+gamma+
      '<div class="mp-basis">'+(r.basis==='forward'?'Forward only':'Mixed basis')+
      (flags.length?' · '+flags.map(esc).join(' · '):'')+'</div>'+
      (c?'<details><summary>Mixed basis · '+signed(c.score)+'</summary>'+
        '<div>'+titles[0]+' '+axisText(c.x,map,'x')+'</div><div>'+titles[1]+' '+axisText(c.y,map,'y')+'</div></details>':'');
  }

  function table(rows,doc,{map,term}) {
    const [x,y]=axes(map,term);
    return '<table aria-label="FX option rankings"><thead><tr>'+
      ['Pair','Watch','Score',x,y,'Inputs','As of · IV age'].map(s=>'<th scope="col">'+s+'</th>').join('')+'</tr></thead><tbody>'+
      rows.map(r=>'<tr data-id="'+r.pair+'" tabindex="0"><th scope="row">'+r.pair+
        '<small>'+(thin(r,doc)?'○ Thin':'●')+(r.carry?' · <span class="warn">Carry</span>':'')+'</small></th>'+
        '<td class="mp-'+tone(r)+'">'+r.watch+'</td><td><b>'+signed(r.score)+'</b></td>'+
        ['x','y'].map((k,i)=>'<td data-title="'+(i?y:x)+'">'+axisText(r[k],map,k)+'</td>').join('')+
        '<td>'+r.inputs.map(i=>input(i,true)).join(fiveDay?'':'<br>')+
        '<small>'+(additional(map,r.extra) ? additional(map,r.extra)+' · ' : '')+(r.basis==='forward'?'Forward only':'Mixed basis')+'</small></td>'+
        '<td>'+age(r)+'</td></tr>').join('')+'</tbody></table>';
  }

  function missingList(rows,esc) {
    const groups = new Map();
    for (const {pair,reason} of rows) {
      if (!groups.has(reason)) groups.set(reason,[]);
      groups.get(reason).push(pair);
    }
    return '<details class="mp-missing"><summary>No mark ('+rows.length+')</summary>'+
      [...groups].sort((a,b)=>b[1].length-a[1].length).map(([reason,list])=>
        '<div><b>'+esc(reason)+' ('+list.length+')</b><p>'+list.join(' · ')+'</p></div>').join('')+'</details>';
  }
  function display(root,doc,esc,saved,reload) {
    const live=window.MacroDeskMaps.shown, only=Object.keys(live).length===1 && Object.values(live)[0].length===1;
    const state={map:'gamma',term:'1M',look:'1Y',show:'current',quadrant:'all',...saved?.state};
    const currencies=new Set(saved?.currencies);
    const options=(obj,selected)=>Object.entries(obj).map(([k,v])=>'<option value="'+k+'"'+(k===selected?' selected':'')+'>'+v+'</option>').join('');
    const select=(k,label,obj)=>'<label>'+label+'<select data-key="'+k+'">'+options(obj,k==='vols'?edition:state[k])+'</select></label>';
    const slices=()=>doc.maps[state.map][state.term][state.look];
    const matches=r=>!currencies.size || currencies.has(r.pair.slice(0,3)) || currencies.has(r.pair.slice(3));
    const $=s=>root.querySelector(s);
    let chosen,rows;
    const paint=()=>draw($('.mp-chart'),rows,chosen,doc,state,choose);
    const resize=new ResizeObserver(()=>{ if (root.isConnected && rows.length) paint(); else resize.disconnect(); });
    function choose(id) {
      chosen=rows.find(r=>r.pair===id) || rows[0];
      if (!chosen) return;
      const focused=$('.mp-dot:focus');
      $('.mp-panel').innerHTML=panel(chosen,doc,state,esc);
      root.querySelectorAll('tbody tr').forEach(tr=>tr.setAttribute('aria-current',String(tr.dataset.id===chosen.pair)));
      paint();
      if (focused) $('.mp-dot[data-id="'+chosen.pair+'"]').focus({preventScroll:true});
    }
    function update() {
      resize.disconnect();
      const {map,term,quadrant:q}=state;
      const slice=slices(), missing=slice.missing.filter(matches);
      const kept=slice.rows.filter(matches), old=state.show==='all'?0:kept.filter(r=>!current(r)).length;
      rows=kept.filter(r=>(state.show==='all' || current(r)) && (q==='all' || (q==='mid'?quadrant(r).includes('='):quadrant(r)===q)));
      const total=rows.length, hollow=rows.filter(r=>thin(r,doc)).length;
      const distinct=new Set(rows.map(r=>r.x.p+','+r.y.p)).size;
      const summary='<div class="mp-summary"><strong>'+total+' plotted</strong><span>○ '+hollow+' thin or old</span>'+
        '<span><i></i> Carry sensitive</span>'+(old?'<span>'+old+' older or under 20 days: see All pairs</span>':'')+
        '<span>'+missing.length+' without a mark</span>'+
        (distinct<total?'<span class="mp-stack">Tap a shared dot again to cycle pairs</span>':'')+'</div>';
      const empty='<div class="mp-empty"><h2>'+(slice.rows.length?'No matches':'No pairs to plot')+'</h2><p>'+
        (slice.rows.length?(old?'Try All pairs, another currency or quadrant.':'Try another currency or quadrant.'):term==='2Y'?'No 2Y marks in this edition.':
          map==='correlation'?'Each cross needs all three IVs and common daily closes on at least two dates.':
          'Each pair needs a complete observation and earlier history.')+'</p></div>';
      $('.mp-output').innerHTML=summary+(total?'<div class="mp-body"><div class="mp-chart"></div>'+
        '<aside class="mp-panel" aria-live="polite"></aside></div>':empty)+
        '<p class="mp-note">'+(fiveDay?'Dots use a 5-session median of daily DTCC vols and run about two days behind the market. "Latest day" has more pairs, Asia included, but jumps more. ':'')+
        notes()[map]+'</p>'+missingList(missing,esc)+
        (total?'<div class="mp-table-head"><h2>Ranking</h2><span>Score = 100 − X − Y · '+
          (fiveDay?'Window prints':'Prints')+' in brackets</span></div>'+table(rows,doc,state):'');
      if (total) {
        choose(chosen?.pair);
        resize.observe($('.mp-chart'));
      }
    }
    function controls() {
      const {map}=state;
      const [,,x,y]=axes(map,state.term);
      const list=live[map];
      const {rows,missing}=slices();
      const all=[...new Set([...rows,...missing].flatMap(r=>[r.pair.slice(0,3),r.pair.slice(3)]).concat([...currencies]))].sort();
      $('.mp-controls').innerHTML=(only?'':select('map','Map',Object.fromEntries(Object.keys(live).map(k=>[k,names[k]])))+
        select('term',map==='fva'?'Structure':'Tenor',Object.fromEntries(list.map(t=>[t,t]))))+
        select('vols','Vols',editions)+
        select('show','Pairs',{current:'Marked in 7 days, 20+ days of history',all:'All pairs'})+
        select('look','Lookback',{'1Y':'1Y','2Y':'2Y'})+
        select('quadrant','Quadrant',{all:'All quadrants',LL:'Low '+x+' / low '+y,HH:'High '+x+' / high '+y,
          LH:'Low '+x+' / high '+y,HL:'High '+x+' / low '+y,mid:'On the median'})+
        '<details class="mp-currencies"><summary></summary><div><button data-ccy="">All</button>'+
        all.map(s=>'<button data-ccy="'+s+'">'+s+'</button>').join('')+'</div></details>';
      currencyState();
    }
    function currencyState() {
      $('.mp-currencies summary').textContent=currencies.size?[...currencies].join(' · '):'All currencies';
      root.querySelectorAll('[data-ccy]').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.ccy?currencies.has(b.dataset.ccy):!currencies.size)));
    }
    root.innerHTML='<header class="mp-head"><h1>Maps <span>'+(only?'Gamma 1M · ':'')+'FX options'+
      (fiveDay?' · 5-day median vol':'')+'</span></h1>'+
      '<div><b>Vol · '+day(doc.as_of)+'</b> '+(window.MacroDeskLagLabel?.(doc.as_of,'FX') || '')+'</div></header>'+
      (doc.preview?'<p class="mp-preview">Public replay · sparse IV dates · NY closes rebuilt · one prior day can give a score of ±100</p>':'')+
      '<div class="mp-controls"></div><div class="mp-output"></div>';
    root.onchange=e=>{
      const k=e.target.dataset.key;
      if (!k) return;
      if (k==='vols') {
        useEdition(e.target.value);
        resize.disconnect();
        return reload({state,currencies});
      }
      state[k]=e.target.value;
      if (k==='map') {
        state.term=state.map==='gamma'?'1M':live[state.map][0];
        state.quadrant='all';
      }
      controls();
      $('[data-key="'+k+'"]').focus({preventScroll:true});
      update();
    };
    root.onclick=e=>{
      const b=e.target.closest('[data-ccy]');
      if (b) {
        const s=b.dataset.ccy;
        if (!s) currencies.clear();
        else if (currencies.has(s)) currencies.delete(s);
        else currencies.add(s);
        currencyState();
        update();
      } else {
        const target=e.target.closest('[data-id]');
        if (target) {
          choose(target.dataset.id);
          if (target.matches('tr')) $('.mp-panel').scrollIntoView({block:'nearest'});
        }
      }
    };
    root.onkeydown=e=>{
      if ((e.key==='Enter'||e.key===' ') && e.target.matches('[data-id]')) {
        e.preventDefault();
        choose(e.target.dataset.id);
      }
    };
    controls();
    update();
  }

  async function render(el,{esc,active},saved) {
    const root=document.createElement('section');
    root.className='mp';
    root.setAttribute('aria-label','FX option maps');
    root.innerHTML='<p role="status">Loading maps…</p>';
    el.replaceChildren(root);
    const again=keep=>render(el,{esc,active},keep), file=fiveDay?'maps5.json':'maps.json';
    async function read(path) {
      const response=await (window.MacroDeskRead || fetch)(base+path,{credentials:'omit',cache:'no-cache',
        referrerPolicy:'no-referrer',redirect:'error',signal:AbortSignal.timeout(12000)});
      if (!response.ok) throw Error();
      return response.json();
    }
    try {
      const index=await read('vol.json');
      const doc=await read(file+'?v='+encodeURIComponent(index.build_id));
      check(doc,index);
      if (!active() || !root.isConnected) return;
      display(root,doc,esc,saved,again);
      if (saved) root.querySelector('[data-key=vols]').focus({preventScroll:true});
    } catch {
      root.innerHTML='<p role="alert">Maps unavailable. '+file+
        ' is missing, damaged or from a different Vol edition. <button>Retry</button> '+
        '<button data-other>Show '+editions[fiveDay?'1-day':'5-day'].toLowerCase()+'</button></p>';
      root.querySelector('[data-other]').onclick=()=>{ useEdition(fiveDay?'1-day':'5-day'); again(saved); };
      root.querySelector('button').onclick=()=>again(saved);
    }
  }
  window.MacroDeskMaps={render,shown};
})();
