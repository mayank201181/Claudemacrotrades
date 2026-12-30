/* Render only inside an already open tab. Never use share keys or follow feed URLs. */
(() => {
  'use strict';
  const BASE = 'https://raw.githubusercontent.com/mayank201181/Claudemacrotrades/';
  // Owner 17 Dec 2026: each tab keeps its top 50; the strip shows 20, "Show all" expands to 50.
  const TOP = 50, SHOWN = 20;
  const day = s => typeof s === 'string' && /^\d{4}-\d\d-\d\d$/.test(s) && Number.isFinite(Date.parse(s)) &&
    new Date(s).toISOString().slice(0,10) === s;
  const instant = s => typeof s === 'string' && day(s.slice(0,10)) &&
    /^T\d\d:\d\d:\d\d(?:\.\d+)?(?:Z|[+-]\d\d:\d\d)$/.test(s.slice(10)) && Number.isFinite(Date.parse(s));
  const stamp = s => instant(s) && Date.parse(s) <= Date.now();
  const today = () => new Date(Date.now() + 8*3600000).toISOString().slice(0,10);
  const scale = n => Number.isFinite(n) && n >= 0 && n <= 100;
  const text = s => typeof s === 'string' && s.trim().length > 0;
  const node = (tag, name, value) => {
    const el = document.createElement(tag);
    el.className = name;
    if (value != null) el.textContent = value;
    if (tag === 'button') el.type = 'button';
    return el;
  };
  const names = {cftc:'Market', trend:'Market', technicals:'Market', countries:'Indicator', analogs:'Market', vol:'Asset · tenor · kind'};

  // The desk and tab strips share one horizon and one disclosure. Keep
  // navigation and disclosure as distinct buttons even on a narrow screen.
  const horizons = [2,5,10], preference = 'macrodesk.attention.horizon';
  let selected = 5, panelId = 0;
  try {
    const saved = Number(localStorage.getItem(preference));
    if (horizons.includes(saved)) selected = saved;
  } catch {} // Private mode can forbid storage.
  const signed = (n, precision=1) => {
    const v = Number(n.toFixed(precision));
    return (v > 0 ? '+' : '') + v.toFixed(precision);
  };
  const outcomeName = (o,r) => ({
    own:'Own market', fx:'FX vs USD', equity:'Equity index', yield:'10y yield', commodity:'Agriculture',
    joint:'Joint move', leg_a:r.x?.a || 'Leg 1', leg_b:r.x?.b || 'Leg 2',
  })[o.role] || 'Own market';
  const count = v => Number.isSafeInteger(v) && v >= 0;
  const measures = ['mean','median','mfe','mae'];
  const band = score => ['<60','60-75','75-90','90-95','95-99','99-100'][
    [60,75,90,95,99,101].findIndex(upper => score < upper)];
  const validOutcome = f => f && day(f.as_of) && f.as_of <= today() && [-1,0,1].includes(f.direction) &&
    ['own','fx','equity','yield','commodity','joint','leg_a','leg_b'].includes(f.role) &&
    ['%','bp','% strike'].includes(f.unit) && (f.role === 'joint') === (f.unit === '% strike') &&
    horizons.every(d => {
      const h = f['h'+d];
      return h && [h.n,h.up,h.down].every(count) && h.up+h.down <= h.n &&
        (!h.n || (h.mfe >= 0 && h.mae <= 0 && h.mfe_raw >= 0 && h.mae_raw <= 0 &&
          measures.every(k => Number.isFinite(h[k]) && Number.isFinite(h[k+'_raw']) &&
            Math.abs(h[k]) < 1e6 && Math.abs(h[k+'_raw']) < 1e9)));
    });
  function regimePanel(box,o) {
    const h = o['h'+selected], split = o.regimes;
    box.replaceChildren();
    if (!h.n) return;
    box.append(node('div','af-note','Regime split unavailable for this edition.'));
    if (!split) return;
    const ny = Object.fromEntries(new Intl.DateTimeFormat('en-CA',{timeZone:'America/New_York',
      year:'numeric',month:'2-digit',day:'2-digit',hour:'2-digit',hourCycle:'h23'})
      .formatToParts(new Date(Date.now())).map(p=>[p.type,p.value]));
    const close = new Date(ny.year+'-'+ny.month+'-'+ny.day+'T00:00:00Z');
    if (+ny.hour < 17) close.setUTCDate(close.getUTCDate()-1);
    while ([0,6].includes(close.getUTCDay())) close.setUTCDate(close.getUTCDate()-1);
    const states = ['VIX','US10Y'], levels = ['Calm','Mid','Stress'];
    const paths = split.paths?.[horizons.indexOf(selected)];
    const obs = split.observed;
    if (!Array.isArray(paths) || paths.length !== 12 || !obs || !day(o.as_of) ||
        Date.parse(o.as_of) > +close || !Object.keys(obs).length ||
        Object.keys(obs).some(s=>!states.includes(s) || !day(obs[s]) || obs[s]>o.as_of)) return;
    const grid = node('div','af-regimes');
    grid.append(node('strong','',selected+'d median'), ...levels.map(k=>node('b','',k)));
    const sources=[];
    for (const [i,s] of states.entries()) {
      const name = i ? 'US 10y RV' : s, label = node('b','',name);
      grid.append(label);
      let used=0;
      for (let j=i*6;j<i*6+6;j+=2) {
        const n=paths[j], med=paths[j+1];
        if (!count(n) || (n ? !Number.isFinite(med) || Math.abs(med)>=1e6 : med!==null)) return;
        used+=n;
        const cell=node('span',n<20?'af-thin':'',n?signed(med,2)+'σ':'—');
        cell.append(node('small','','n '+n));
        grid.append(cell);
      }
      if (used>h.n || (used && !obs[s])) return;
      label.append(node('small','',h.n-used+' unknown'));
      // Remove unfinished sessions from both venue-specific counts. A
      // SIFMA closure can still be a regular VIX trading day.
      let age = '';
      if (obs[s] && window.MacroDeskLag?.calendar) {
        const countSince = day => window.MacroDeskLag(day,s);
        const lag = countSince(obs[s])-countSince(close.toISOString().slice(0,10));
        if (lag>0) age = ' (stale by '+lag+' session'+(lag===1?'':'s')+')';
      } else if (obs[s]) {
        const days = (+close-Date.parse(obs[s]))/86400000;
        if (days>0) age = ' ('+days+'d before NY cutoff)';
      }
      sources.push(name+' '+(obs[s] || 'unavailable')+age);
    }
    box.replaceChildren(grid, node('div','af-note','Each case uses the preceding US close and its own prior 3y terciles. '+
      'Rates use 21 daily changes in the 10y Treasury yield. Separate samples, grey below 20. '+
      'Source histories through '+sources.join(' · ')+'.'));
  }

  function details(panel, r, outcomes) {
    const top = node('div','af-meta');
    let pick;
    if (outcomes.length > 1) {
      pick = node('select','af-pick');
      pick.setAttribute('aria-label','Outcome market');
      outcomes.forEach((o,i) => {
        const option = node('option','',outcomeName(o,r));
        option.value = String(i);
        pick.append(option);
      });
      top.append(pick);
    }
    const label = node('span',''), content = node('div','af-grid');
    top.append(label);
    content.setAttribute('role','table');
    content.setAttribute('aria-label','After similar readings');
    const line = (name, role, value) => {
      const el = node('span',name,value);
      el.setAttribute('role',role);
      return el;
    };
    const note = node('div','af-note');
    const split = node('div','af-split');
    panel.append(top, content, note, split);
    function show(o) {
      label.textContent = ['Score ' + o.band, 'through ' + o.as_of].join(' · ');
      const labels = node('div','af-labels');
      labels.setAttribute('role','row');
      ['','Mean','Median','Up/Down','MFE','MAE','n'].forEach(k => labels.append(line('','columnheader',k)));
      content.replaceChildren(labels);
      for (const d of horizons) {
        const h = o['h'+d], row = node('div','af-period' + (h.n < 20 ? ' af-thin' : ''));
        row.setAttribute('role','row');
        row.dataset.days = String(d);
        row.classList.toggle('af-chosen', d === selected);
        row.append(line('','rowheader',d+'d'));
        for (const k of ['mean','median','counts','mfe','mae','n']) {
          let value = '—', title = '';
          if (k === 'n') value = String(h.n);
          else if (k === 'counts') {
            value = h.up + '↑ ' + h.down + '↓';
            title = (h.n-h.up-h.down) + ' unchanged';
            if (o.role === 'joint' && count(h.hits)) title += ' · ' + h.hits + ' both strikes hit';
          } else if (h.n) {
            value = signed(h[k]) + 'σ';
            title = signed(h[k+'_raw'],2) + (o.unit === 'bp' ? ' bp' : o.unit);
          }
          const cell = line(k === 'median' ? 'af-median' : '', 'cell', value);
          if (title) {
            cell.title = title;
            cell.setAttribute('aria-label',value + ' · ' + title);
          }
          row.append(cell);
        }
        content.append(row);
      }
      const side = o.direction === 0 ? 'Direction-free, up counts as favourable.' :
        (o.direction < 0 ? 'Down' : 'Up') + ' counts as favourable.';
      const joint = o.role === 'joint' ? ' Weaker signed leg in % of strike. Both hit at 100%.' : '';
      const quote = o.role === 'fx' ? ' Local currency vs USD, DXY for US readings.' :
        r.tab === 'cftc' ? ' Long the CFTC currency or underlying price proxy.' : '';
      note.textContent = 'Pooled by row type and band.' + quote + ' ' + side +
        ' Median excursions use daily closes. σ = 60d SD × √h. Grey below 20.' + joint;
    }
    const chosen = () => outcomes[pick?.selectedIndex || 0];
    const update = () => regimePanel(split,chosen());
    if (pick) pick.onchange = () => { show(chosen()); update(); };
    show(outcomes[0]);
    return update;
  }

  function forward() {
    const controls = node('div','af-switch');
    controls.setAttribute('role','group');
    controls.setAttribute('aria-label','After similar horizon');
    const redraw = [];
    const buttons = horizons.map(d => {
      const b = node('button','',d+'d');
      b.setAttribute('aria-pressed',String(d === selected));
      b.onclick = () => {
        selected = d;
        try { localStorage.setItem(preference,String(d)); } catch {}
        buttons.forEach((btn,i) => btn.setAttribute('aria-pressed',String(horizons[i] === d)));
        redraw.forEach(update => update());
      };
      controls.append(b);
      return b;
    });

    function cell(r, panel, stale=false, edition) {
      const f = r.fwd;
      if (!validOutcome(f) || !scale(r.score) || f.band !== band(r.score) || (edition && f.as_of > edition))
        return node('span','af-empty','—');
      const outcomes = [f, ...(Array.isArray(f.others) ? f.others.filter(o => validOutcome(o) && o.as_of === f.as_of && o.band === f.band).slice(0,2) : [])];
      const b = node('button','af-value');
      panel.id = 'af-panel-' + (++panelId);
      b.setAttribute('aria-controls',panel.id);
      b.setAttribute('aria-expanded','false');
      let refreshSplit;
      function update() {
        const h = f['h'+selected];
        const summary = h.n ? signed(h.median) + 'σ med · ' + h.up + '↑ ' + h.down + '↓' : 'No matches';
        b.classList.toggle('af-thin',stale || h.n < 20);
        const initial = [outcomeName(f,r), selected+'d', 'n '+h.n, f.as_of];
        if (h.n && ['continuation','reversal','nothing','thin'].includes(h.read)) initial.push(h.read);
        if (Number.isFinite(h.first_med) && Number.isFinite(h.second_med)) {
          const sizes = count(h.first_n) && h.first_n <= h.n ? ' (n ' + h.first_n + ' / ' + (h.n-h.first_n) + ')' : '';
          initial.push('Halves ' + signed(h.first_med) + 'σ / ' + signed(h.second_med) + 'σ' + sizes);
        }
        b.title = initial.join(' · ');
        b.textContent = summary;
        b.setAttribute('aria-label',r.label + ' · After similar ' + selected+'d · ' + summary + ' · n ' + h.n);
        refreshSplit?.();
        panel.querySelectorAll('.af-period').forEach(el => el.classList.toggle('af-chosen',+el.dataset.days === selected));
      }
      b.onclick = event => {
        event.stopPropagation();
        if (!panel.childNodes.length) refreshSplit = details(panel, r, outcomes);
        panel.hidden = !panel.hidden;
        const detail = panel.closest('tr.af-detail');
        if (detail) detail.hidden = panel.hidden;
        b.setAttribute('aria-expanded',String(!panel.hidden));
        update();
      };
      b.onkeydown = event => event.stopPropagation();
      redraw.push(update);
      update();
      return b;
    }
    function tableCell(td, r, panel, stale=false, edition) {
      td.classList.add('af-cell');
      const value = cell(r,panel,stale,edition);
      td.append(value);
      td.onclick = e => {
        e.stopPropagation();
        if (e.target === td && value.tagName === 'BUTTON') value.click();
      };
    }
    return {controls, cell, tableCell};
  }

  // Ignore propagation races. An older feed can never borrow the tab's new date.
  async function read(tab, source) {
    if (source.read) return source.read(); // Analogs checks a SHA-256 from its index
    const branch = source.h4 ? 'technicals-h4' : tab;
    const url = BASE + branch + '-data/attention.json?v=' + encodeURIComponent(source.built);
    const ctl = new AbortController(), timer = setTimeout(() => ctl.abort(), 6000);
    try {
      const res = await fetch(url, {cache:'no-cache', credentials:'omit', referrerPolicy:'no-referrer',
        redirect:'error', signal:ctl.signal});
      if (res.ok) return await res.json();
    } finally { clearTimeout(timer); }
  }
  function matches(d,s) {
    return d && day(d.as_of) && d.as_of <= today() && (!s.day || d.as_of === s.day) &&
      stamp(d.built_at) && d.built_at === s.built && (!s.build || s.build === d.build_id) &&
      Number.isSafeInteger(d.count) && Array.isArray(d.rows) && d.count >= d.rows.length && d.rows.length <= 50;
  }
  function valid(r,tab,d,source) {
    return r?.tab === tab && [r.id,r.label,r.reason,r.signal].every(text) &&
      day(r.obs_date) && r.obs_date <= d.as_of && scale(r.score) && (r.pctl === null || scale(r.pctl)) &&
      Number.isSafeInteger(r.age) && r.age >= 0 && typeof r.stale === 'boolean' &&
      r.x && typeof r.x === 'object' && !Array.isArray(r.x) &&
      (source.h4 ? stamp(r.x.bar_end_utc) && r.obs_date === r.x.bar_end_utc.slice(0,10) &&
        Date.parse(r.x.bar_end_utc) <= Date.parse(d.built_at) : !r.x.bar_end_utc);
  }

  // Publisher lags and overdue session counts differ by market. A current
  // monthly observation or semiweekly report need not have zero raw age.
  function warning(r, source, doc) {
    const lag = source.lag(r);
    if (typeof lag === 'string' && lag.startsWith('stale by ')) return lag;
    if (!r.stale && !lag && (!r.x.stale_after || instant(r.x.stale_after) && Date.parse(r.x.stale_after) > Date.now())) return '';
    if (source.h4) return 'stale · ' + Math.floor((Date.now()-Date.parse(r.x.bar_end_utc))/36e5) + 'h old';
    if (Number.isInteger(lag) && lag > 0) return 'stale by ' + lag + ' trading day' + (lag === 1 ? '' : 's');
    if (r.age && doc.as_of === today()) return 'stale · ' + r.age + ' session' + (r.age === 1 ? '' : 's') + ' old';
    return 'stale · ' + Math.round((Date.parse(today()) - Date.parse(r.obs_date))/86400000) + 'd old';
  }
  const compare = (a,b) => a < b ? -1 : a > b ? 1 : 0;
  function rank(tab, feeds) {
    const list = [], notes = [];
    for (const {doc, source} of feeds) {
      if (!matches(doc,source)) continue;
      const rows = [];
      for (const r of doc.rows) {
        if (valid(r,tab,doc,source) && source.match(r,doc))
          rows.push({r, note:warning(r,source,doc), edition:doc.as_of, detail:source.detail?.(r)});
      }
      if (doc.count && !rows.length) continue;
      const shown = source.filter ? rows.filter(({r}) => source.filter(r)) : rows;
      list.push(...shown);
      const count = source.name ? source.name + ' ' + doc.count : doc.count + ' flagged';
      if (!notes.includes(doc.as_of)) notes.push(doc.as_of);
      notes.push(count);
      if (source.filter) notes.push(shown.length ? shown.length + ' of ' + doc.rows.length + ' match' : 'No matching alerts');
      if (tab === 'trend' && doc.class_counts) {
        const classes = Object.entries(doc.class_counts).filter(([,v])=>Number.isInteger(v) && v>0);
        notes.push(...classes.map(([k,v])=>k.toUpperCase() + ' ' + v));
      }
    }
    // Same ordering and per-id cutoff as attention.score.report, across both Technicals clocks.
    list.sort((a,b) => Boolean(a.note) - Boolean(b.note) || b.r.score - a.r.score ||
      compare(a.r.id,b.r.id) || compare(a.r.label,b.r.label) || compare(a.r.signal,b.r.signal));
    const seen = new Set();
    const rows = list.filter(({r}) => !seen.has(r.id) && seen.add(r.id)).slice(0,TOP);
    return {rows, notes};
  }

  function draw(box, tab, result, jump, expanded) {
    const {rows, notes} = result;
    box.replaceChildren();
    box.hidden = !notes.length;
    if (box.hidden) return;
    const title = node('h2','', 'Attention Scanner');
    title.title = 'Unusual vs own history · 35% magnitude, 30% significance, 20% rarity, 15% depth';
    const head = node('div','at-head');
    const info = node('span','at-info','Unusual vs own history');
    for (const note of notes) info.append(' · ',node('span','',note));
    head.append(title, info);
    box.append(head);
    if (!rows.length) return;
    const after = tab === 'vol' ? null : forward();
    if (after) head.append(after.controls);
    const labels = node('div','at-grid at-keys');
    labels.setAttribute('aria-hidden','true');
    ['Signal',names[tab],'Score','Pctl','Why it stands out','Observed'].forEach((label,i) =>
      labels.append(node('span',['at-chip','at-label','at-score','at-pctl','at-why','at-date'][i],label)));
    const columns = node('div',after ? 'at-item at-columns' : 'at-columns');
    columns.append(labels);
    if (after) columns.append(node('span','af-heading','After similar'));
    box.append(columns);
    for (const {r,note,edition,detail} of rows) {
      const button = node('button','at-grid at-row' + (note ? ' at-stale' : ''));
      const chip = node('span','at-chip hy-pill',r.signal);
      const score = r.score.toFixed(1), pctl = r.pctl == null ? '—' : tab === 'vol'
        ? r.pctl.toLocaleString('en-GB',{minimumFractionDigits:1,maximumFractionDigits:1}) : r.pctl.toFixed(1);
      const time = r.x.bar_end_utc ? r.x.bar_end_utc.slice(11,16) + ' UTC' : '';
      const observed = time ? r.obs_date + ' ' + time : r.obs_date;
      const reason = time && r.reason.startsWith(time + ' · ') ? r.reason.slice(time.length+3) : r.reason;
      const date = node('time','at-date',observed);
      date.dateTime = r.x.bar_end_utc || r.obs_date;
      if (note) date.append(node('span','',note));
      chip.dataset.signal = r.signal;
      button.setAttribute('aria-label', [r.label,r.signal,'Score ' + score + ' of 100','Percentile ' + pctl,
        reason,detail,observed,note].filter(Boolean).join(' · '));
      const why = node('span','at-why',reason);
      if (detail) why.append(node('small','at-detail',detail));
      button.append(chip, node('strong','at-label',r.label), node('strong','at-score',score),
        node('span','at-pctl',pctl), why, date);
      button.onclick = () => jump(r);
      const item = node('div',after ? 'at-item' : '');
      item.append(button);
      if (after) {
        const panel = node('div','af-panel');
        panel.hidden = true;
        item.append(after.cell(r, panel, Boolean(note), edition), panel);
      }
      box.append(item);
    }
    if (rows.length <= SHOWN) return;
    const more = node('button','at-more');
    const set = () => {
      more.textContent = expanded.on ? 'Top ' + SHOWN + ' ▴' : 'Show all ' + rows.length + ' ▾';
      more.setAttribute('aria-expanded',String(expanded.on));
      box.querySelectorAll('.at-row').forEach((b,i) => { b.parentElement.hidden = b.hidden = !expanded.on && i >= SHOWN; });
    };
    more.onclick = () => { expanded.on = !expanded.on; set(); };
    head.append(more);
    set();
  }

  // Only select a pane inside a tab the app has already opened. A link wins
  // on first render, then user choices survive redraws even without storage.
  const choices = new Map();
  function openAttention(tab) {
    choices.set(tab,'attention');
  }
  function subtabs(host, {tab, mainLabel, slot = node('div',''), mount}) {
    const key = 'macrodesk.attention.pane.' + tab;
    const main = node('div','at-main'), attention = node('div','at-attention');
    const bar = node('div','hy-seg at-tabs');
    bar.setAttribute('role','group');
    bar.setAttribute('aria-label',mainLabel + ' views');
    // Retain the original nodes and listeners. An existing slot can still
    // hide both the selector and scanner (for example a historical edition).
    slot.remove();
    main.append(...host.childNodes);
    slot.replaceChildren(bar,attention);
    host.append(slot,main);
    const showMain = () => show('main',true);
    function show(name, persist) {
      choices.set(tab,name);
      if (persist) {
        try { localStorage.setItem(key,name); } catch {}
      }
      main.hidden = name !== 'main';
      attention.hidden = !main.hidden;
      for (const b of bar.children) b.setAttribute('aria-pressed',String(name === b.dataset.sub));
      if (main.hidden) mount?.(attention,showMain);
    }
    for (const [name,label,pane] of [['main',mainLabel,main],['attention','Attention',attention]]) {
      const b = node('button','',label);
      pane.id = 'at-pane-' + (++panelId);
      b.setAttribute('aria-controls',pane.id);
      b.dataset.sub = name;
      b.onclick = () => show(name,true);
      bar.append(b);
    }
    if (!choices.has(tab)) {
      const query = new URLSearchParams(location.search);
      let saved;
      try { saved = localStorage.getItem(key); } catch {}
      if (saved === 'attention' || query.get('view') === tab && query.get('sub') === 'attention') openAttention(tab);
    }
    show(choices.get(tab) || 'main',false);
    return {main,attention,showMain,slot};
  }

  // The caller owns the tab's lifetime. Preserve expansion, outstanding reads
  // and the rendered DOM through filtering and re-draws within that tab.
  function create(tab, active, mainLabel) {
    const box = node('section','at-strip');
    box.setAttribute('aria-label','Attention Scanner');
    box.hidden = true;
    const expanded = {on:false}, pending = new Map();
    let generation = 0, stop, panes;
    return (slot, sources, jump) => {
      if (!slot?.isConnected || !active()) return;
      stop?.();
      if (mainLabel && panes?.slot !== slot) panes = subtabs(slot.parentElement,{tab,mainLabel,slot});
      const wanted = take(tab);
      if (wanted) Promise.resolve().then(() => {
        if (!active() || !slot.isConnected) return;
        panes?.showMain();
        return jump(wanted);
      }).catch(() => {}); // A market this tab does not carry leaves the tab open as usual.
      const ticket = ++generation;
      const live = () => ticket === generation && active() && box.isConnected;
      const feeds = [];
      let previous, timer;
      const status = node('p','muted','Loading attention readings…');
      status.setAttribute('role','status');
      if (panes || tab === 'vol') (panes?.attention || slot).replaceChildren(status,box);
      else slot.replaceChildren(box);
      status.hidden = !box.hidden;
      function paint() {
        if (!live()) return;
        try {
          const result = rank(tab,feeds);
          const key = JSON.stringify(result);
          if (key === previous) return;
          draw(box,tab,result,r => {
            if (!live()) return;
            panes?.showMain();
            jump(r);
          },expanded);
          previous = key;
        } catch { box.hidden = true; }
        status.hidden = !box.hidden;
      }
      function tick() {
        if (!live()) return cleanup();
        if (!document.hidden) paint();
        timer = window.setTimeout(tick, 60000 - Date.now() % 60000);
      }
      function cleanup() {
        window.clearTimeout(timer);
        document.removeEventListener('visibilitychange',paint);
      }
      stop = cleanup;
      for (const source of sources) {
        if (!source || !stamp(source.built)) continue;
        const name = source.name || tab;
        const key = source.built + '/' + (source.build || source.buildKey || '');
        if (pending.get(name)?.key !== key) {
          const record = {key};
          record.request = read(tab,source).catch(() => null).then(doc => { record.doc = doc; });
          pending.set(name,record);
        }
        const record = pending.get(name);
        feeds.push({source, get doc() { return record.doc; }});
        record.request.then(paint);
      }
      if (feeds.length) {
        document.addEventListener('visibilitychange',paint);
        tick();
      } else box.hidden = true;
      if (status.isConnected) Promise.all([...pending.values()].map(r => r.request)).then(() => {
        if (!live()) return;
        status.textContent = 'Attention unavailable for this edition.';
        status.hidden = !box.hidden;
      });
    };
  }

  // A link from another tab asks for one market. Its tab takes the request once, on its first draw (owner's ask, 25 Dec 2026).
  let target;
  function aim(tab, row) {
    if (typeof row?.id !== 'string') return;
    target = {tab, row:{...row, x:row.x || {}}, at:Date.now()};
    if (names[tab]) choices.set(tab,'main');
  }
  function take(tab) {
    if (!target) return;
    const {tab:to, row, at} = target;
    if (to !== tab) return;
    target = undefined;
    if (Date.now() - at < 60000) return row;
  }

  // The end a Technicals reading is extreme at: 1 high, -1 low, 0 neither.
  // ADX and Range / ATR measure strength, not side: direction 0.
  function side(r) {
    const {n_low:low, n_high:high, direction} = r.x || {};
    if (r.tab !== 'technicals' || !['CONFLUENCE','EXTREME LOW','EXTREME HIGH'].includes(r.signal)) return 0;
    if (r.signal === 'CONFLUENCE' && count(low) && count(high) && low + high)
      return low >= 3 * high ? -1 : high >= 3 * low ? 1 : 0;
    return [1,-1].includes(direction) ? direction : 0;
  }

  // Move to a row even inside a horizontal table or a sticky-header layout.
  function reveal(el) {
    if (!el) return;
    const scroller = el.closest('.tablewrap,.ti-ov-wrap');
    if (scroller) scroller.scrollLeft = 0;
    el.tabIndex = -1;
    el.classList.add('at-target');
    el.addEventListener('blur',() => el.classList.remove('at-target'),{once:true});
    el.focus({preventScroll:true});
    el.scrollIntoView?.({block:'center',inline:'nearest'});
    // The dashboard's sticky controls can wrap taller than half a phone screen.
    const top = document.querySelector('.topbar')?.getBoundingClientRect().bottom || 0;
    const delta = el.getBoundingClientRect().top - top - 6;
    if (top > 0 && delta < 0) window.scrollBy?.({top:delta,behavior:'instant'});
  }
  // The tab opens on its own table, not on its scanner list.
  const main = tab => { if (names[tab]) choices.set(tab,'main'); };
  window.MacroDeskAttention = {main,create,reveal,forward,subtabs,openAttention,aim,take,side};
})();
