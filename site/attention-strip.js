/* Render only inside an already open tab. Never read share parameters or follow feed URLs. */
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
  const names = {cftc:'Market', trend:'Market', technicals:'Market', countries:'Indicator', analogs:'Market'};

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
        if (valid(r,tab,doc,source) && source.match(r,doc)) rows.push({r, note:warning(r,source,doc)});
      }
      if (doc.count && !rows.length) continue;
      list.push(...rows);
      const count = source.name ? source.name + ' ' + doc.count : doc.count + ' flagged';
      if (!notes.includes(doc.as_of)) notes.push(doc.as_of);
      notes.push(count);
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
    const labels = node('div','at-grid at-keys');
    labels.setAttribute('aria-hidden','true');
    ['Signal',names[tab],'Score','Pctl','Why it stands out','Observed'].forEach((label,i) =>
      labels.append(node('span',['at-chip','at-label','at-score','at-pctl','at-why','at-date'][i],label)));
    box.append(labels);
    for (const {r,note} of rows) {
      const button = node('button','at-grid at-row' + (note ? ' at-stale' : ''));
      const chip = node('span','at-chip hy-pill',r.signal);
      const score = r.score.toFixed(1), pctl = r.pctl == null ? '—' : r.pctl.toFixed(1);
      const time = r.x.bar_end_utc ? r.x.bar_end_utc.slice(11,16) + ' UTC' : '';
      const observed = time ? r.obs_date + ' ' + time : r.obs_date;
      const reason = time && r.reason.startsWith(time + ' · ') ? r.reason.slice(time.length+3) : r.reason;
      const date = node('time','at-date',observed);
      date.dateTime = r.x.bar_end_utc || r.obs_date;
      if (note) date.append(node('span','',note));
      chip.dataset.signal = r.signal;
      button.setAttribute('aria-label', [r.label,r.signal,'Score ' + score + ' of 100','Percentile ' + pctl,
        reason,observed,note].filter(Boolean).join(' · '));
      button.append(chip, node('strong','at-label',r.label), node('strong','at-score',score),
        node('span','at-pctl',pctl), node('span','at-why',reason), date);
      button.onclick = () => jump(r);
      box.append(button);
    }
    if (rows.length <= SHOWN) return;
    const more = node('button','at-more');
    const set = () => {
      more.textContent = expanded.on ? 'Top ' + SHOWN + ' ▴' : 'Show all ' + rows.length + ' ▾';
      more.setAttribute('aria-expanded',String(expanded.on));
      box.querySelectorAll('.at-row').forEach((b,i) => { b.hidden = !expanded.on && i >= SHOWN; });
    };
    more.onclick = () => { expanded.on = !expanded.on; set(); };
    head.append(more);
    set();
  }

  // The caller owns the tab's lifetime. Preserve expansion, outstanding reads
  // and the rendered DOM through filtering and re-draws within that tab.
  function create(tab, active) {
    const box = node('section','at-strip');
    box.setAttribute('aria-label','Attention Scanner');
    box.hidden = true;
    const expanded = {on:false}, pending = new Map();
    let generation = 0, stop;
    return (slot, sources, jump) => {
      if (!slot?.isConnected || !active()) return;
      stop?.();
      const ticket = ++generation;
      const live = () => ticket === generation && active() && box.isConnected;
      const feeds = [];
      let previous, timer;
      slot.replaceChildren(box);
      function paint() {
        if (!live()) return;
        try {
          const result = rank(tab,feeds);
          const key = JSON.stringify(result);
          if (key === previous) return;
          draw(box,tab,result,r => { if (live()) jump(r); },expanded);
          previous = key;
        } catch { box.hidden = true; }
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
    };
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
  window.MacroDeskAttention = {create,reveal};
})();
