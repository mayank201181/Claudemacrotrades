/* Macro Desk — Attention tab (17 Dec 2026, owner's ask). The combined desk list: the most unusual readings vs their
   own history across CFTC, Trend, Technicals (D/W/4H), Countries, Analogs, Hybrid, the extremes scanner and the
   angle-sweep moves. The GitHub job attention.yml writes attention-data/desk_attention.json (top 50; the first 20
   respect a per-tab cap of 8). This file only reads and draws it: 20 rows shown, "Show all" expands to 50, chips
   filter by source tab, a row click opens that tab. Potential trades reads the separately ranked potential_trades.json
   on demand, under the same access gate. app.js calls MacroDeskAttentionTab.render(el, deps). */
(() => {
  'use strict';
  const BASE = 'https://raw.githubusercontent.com/mayank201181/Claudemacrotrades/attention-data/';
  const VIEWS = {desk_attention:'Attention', potential_trades:'Potential trades'};
  const SHOWN = 20, MAX_HOURS = 20;
  const NAMES = {cftc:'CFTC', trend:'Trend', technicals:'Technicals', countries:'Countries', analogs:'Analogs',
    hybrid:'Hybrid', scanner:'Extremes scanner', moves:'Angle sweep moves'};
  const KINDS = {meeting:'Meeting or speech',data:'Data release',seasonality:'Seasonal shift',momentum:'Momentum turn',
    leader:'Peer turned first',change:'Reading change',runup:'Run-up'};
  const SOURCE = {...NAMES, 'technicals-h4':'Technicals 4H'};
  const ui = {view:'desk_attention', tab:'', all:false};
  const filter = {tab:'', kind:'', desk:false, all:false};
  const cache = new Map();
  let gen = 0, expiryTimer;

  const fin = v => typeof v === 'number' && Number.isFinite(v);
  const node = (tag, cls, txt) => {
    const el = document.createElement(tag);
    if (cls) el.className = cls;
    if (txt != null) el.textContent = String(txt);
    return el;
  };
  const sgt = iso => {
    const t = Date.parse(iso);
    if (!Number.isFinite(t)) return '';
    return new Date(t + 8 * 3600e3).toISOString().slice(0, 16).replace('T', ' ') + ' SGT';
  };
  const ageH = iso => (Date.now() - Date.parse(iso)) / 3600e3;
  const sd = v => !fin(v) ? '—' : Math.abs(v) < .05 ? '0.0' : (v > 0 ? '+' : '') + v.toFixed(1);

  const day = s => typeof s === 'string' && /^\d{4}-\d\d-\d\d$/.test(s) && fin(Date.parse(s)) &&
    new Date(s).toISOString().slice(0,10) === s;
  const instant = s => typeof s === 'string' && day(s.slice(0,10)) &&
    /^T\d\d:\d\d:\d\d(?:\.\d+)?(?:Z|[+-]\d\d:\d\d)$/.test(s.slice(10)) && fin(Date.parse(s));
  const stamp = s => instant(s) && ageH(s) >= 0;
  const count = v => Number.isSafeInteger(v) && v >= 0;
  // A published daily or 4H reading can expire before the next morning edition.
  const expired = r => r.stale || (r.x?.stale_after && !(Date.parse(r.x.stale_after) > Date.now()));

  async function load(view, my) {
    const prev = cache.get(view);
    if (prev && Date.now() - prev.at < 5 * 60e3) return prev.data;
    const ctl = new AbortController(), timer = setTimeout(() => ctl.abort(), 8000);
    try {
      const res = await fetch(BASE + view + '.json?t=' + Math.floor(Date.now() / 300e3), {cache: 'no-cache', credentials: 'omit',
        referrerPolicy: 'no-referrer', redirect: 'error', signal: ctl.signal});
      if (!res.ok) throw new Error('HTTP ' + res.status);
      const d = await res.json();
      if (!Array.isArray(d?.rows) || !stamp(d.built_at)) throw new Error('Unexpected file');
      if (view === 'potential_trades' && (d.count !== d.rows.length || !day(d.as_of) ||
          d.as_of !== sgt(d.built_at).slice(0,10) || !d.rows.every(r => validReading(r,d.as_of))))
        throw new Error('Invalid catalyst edition');
      if (my === gen) cache.set(view, {data:d, at:Date.now()});
      return d;
    } finally { clearTimeout(timer); }
  }

  function open(row) {
    const m = /^\?view=([a-z]+)$/.exec(row.link || '');
    const b = m && document.querySelector(`#mainTabs button[data-tab="${m[1]}"]`);
    if (b && !b.hidden) { b.click(); window.scrollTo?.({top: 0}); }
  }

  function missing(sources) {
    const down = Object.entries(sources || {}).filter(([, v]) => v?.state !== 'ok')
      .map(([k, v]) => `${SOURCE[k] || k} ${v?.state || 'missing'}`);
    return down.length ? ' Not in this edition: ' + down.join(', ') + '.' : '';
  }

  // The optional C15 sample is always five sessions, independent of the C13 selector.
  function regimeNote(cell, r, d) {
    const h = r.regime, label = s => text(s) && s.length <= 128 && !/[\x00-\x1f\x7f]/.test(s);
    if (!h || r.stale !== false || !Object.hasOwn(NAMES,r.tab) ||
        (r.x?.stale_after !== undefined && !instant(r.x.stale_after)) ||
        !day(d.as_of) || d.as_of !== sgt(d.built_at).slice(0,10) || ageH(d.built_at) > MAX_HOURS ||
        !day(h.as_of) || h.as_of > d.as_of || !day(r.obs_date) || !day(h.known_date) ||
        !day(h.last_entry) || h.last_entry > h.as_of || h.as_of > h.known_date ||
        h.known_date < r.obs_date || h.known_date > d.as_of ||
        !label(h.regime) || !label(h.outcome) || !(h.condition === '' || label(h.condition)) ||
        !['continuation','reversal'].includes(h.read) || !fin(h.median) || !h.median || Math.abs(h.median) >= 1e6 ||
        !count(h.n) || !count(h.dates) || h.dates < 20 || h.dates > h.n) return;
    const note = node('div','att-regime');
    note.title = 'Regime known on ' + h.known_date;
    if (r.x?.stale_after) note.dataset.expires = r.x.stale_after;
    const med = Math.abs(h.median) < .005 ? h.median.toPrecision(1) : h.median.toFixed(2);
    const result = node('strong','',h.outcome + ' · ');
    result.append(node('span','','5d median ' + (h.median > 0 ? '+' : '') + med + 'σ'));
    note.append(node('div','','In this regime · ' + h.regime + (h.condition ? ' + ' + h.condition : '')),
      result,node('div','',h.read + ' · n ' + h.n + ' on ' + h.dates + ' dates'),
      node('div','muted','Pooled before desk filters · last entry ' + h.last_entry + ' · study through ' + h.as_of));
    cell.append(note);
  }

  function draw(box, d) {
    box.replaceChildren();
    const line = node('p', 'muted small', 'Score 0-100: 35% magnitude, 30% significance, 20% rarity, 15% depth. ' +
      'Top 20: the best 2 from each tab are always in (marked "tab seat" when the score alone would not have made it), the rest by score, at most 8 from one tab; ranks 21-50 follow by score.' +
      missing(d.sources));
    box.append(line);

    const counts = {};
    for (const r of d.rows) counts[r.tab] = (counts[r.tab] || 0) + 1;
    const chips = node('div', 'seg');
    for (const k of ['', ...Object.keys(counts).sort((a, b) => counts[b] - counts[a])]) {
      const b = node('button', ui.tab === k ? 'active' : '', k ? `${NAMES[k] || k} ${counts[k]}` : `All ${d.rows.length}`);
      b.type = 'button';
      b.onclick = () => { ui.tab = k; draw(box, d); };
      chips.append(b);
    }
    // A cached pre-C13 strip must not take down the desk during rollout.
    const after = window.MacroDeskAttention?.forward?.();
    const filters = node('div','att-filters');
    filters.append(chips);
    if (after) filters.append(after.controls);
    box.append(filters);

    const rows = d.rows.map((r, i) => ({r, rank: i + 1})).filter(({r}) => !ui.tab || r.tab === ui.tab);
    const wrap = node('div', 'tablewrap');
    const table = node('table', 'att-table');
    const hr = node('tr');
    for (const h of ['#', 'Tab', 'Signal', 'Item', 'Score', 'Pctl', '1w σ', '1m σ', 'After similar', 'Why it stands out', 'Observed', 'Also flagged by'])
      hr.append(node('th', /Score|Pctl|σ|#/.test(h) ? 'num' : '', h));
    const thead = node('thead'); thead.append(hr); table.append(thead);
    const tbody = node('tbody');
    rows.forEach(({r, rank}, i) => {
      const stale = expired(r);
      const tr = node('tr', stale ? 'muted' : '');
      if (!ui.all && i >= SHOWN) tr.hidden = true;
      if (rank === SHOWN && !ui.tab) tr.style.borderBottom = '2px solid var(--line)';
      const frame = r.x?.frame && r.tab === 'technicals' ? ` ${r.x.frame}` : '';
      const pill = node('span', 'pill', r.signal);
      const sig = node('td'); sig.append(pill);
      if (r.floor === true) { const f = node('span', 'pill', 'tab seat'); f.title = 'Held for this tab: ranks below 20th on score alone'; f.style.marginLeft = '.25rem'; f.style.color = 'var(--muted)'; sig.append(f); }
      const time = r.x?.bar_end_utc ? ' ' + r.x.bar_end_utc.slice(11, 16) + ' UTC' : '';
      const detail = node('tr','af-detail'), panel = node('td','af-panel');
      panel.colSpan = hr.children.length;
      panel.hidden = true;
      detail.append(panel);
      detail.hidden = true;
      const similar = node('td');
      if (after) after.tableCell(similar, r, panel, stale, d.as_of);
      else similar.textContent = '—';
      const why = node('td', 'small', r.reason);
      if (!stale) regimeNote(why, r, d);
      tr.append(node('td', 'num', rank), node('td', '', (NAMES[r.tab] || r.tab) + frame), sig,
        node('td', '', r.label), node('td', 'num', fin(r.score) ? r.score.toFixed(1) : '—'),
        node('td', 'num', fin(r.pctl) ? r.pctl.toFixed(0) : '—'), node('td', 'num', sd(r.chg_1w_sd)),
        node('td', 'num', sd(r.chg_1m_sd)), similar, why,
        node('td', 'small', r.obs_date + time + (stale ? ' (expired, check the tab)' : '')),
        node('td', 'small', (r.also_flagged_by || []).map(k => NAMES[k] || k).join(', ')));
      tr.children[3].style.fontWeight = '600';
      if (/^\?view=/.test(r.link || '')) {
        tr.style.cursor = 'pointer';
        tr.title = 'Open ' + (NAMES[r.tab] || r.tab);
        tr.onclick = () => open(r);
        tr.tabIndex = 0;
        tr.onkeydown = event => {
          if (event.target === tr && (event.key === 'Enter' || event.key === ' ')) {
            event.preventDefault();
            open(r);
          }
        };
      }
      Array.from(tr.children).forEach((td,j) => { td.dataset.column = hr.children[j].textContent; });
      tbody.append(tr, detail);
    });
    table.append(tbody); wrap.append(table); box.append(wrap);
    if (!rows.length) box.append(node('p', 'muted', 'No rows in this edition.'));
    if (rows.length > SHOWN) {
      const more = node('button', 'ghost', ui.all ? `Top ${SHOWN} ▴` : `Show all ${rows.length} ▾`);
      more.type = 'button';
      more.setAttribute('aria-expanded', String(ui.all));
      more.onclick = () => { ui.all = !ui.all; draw(box, d); };
      box.append(more);
    }
  }

  const text = s => typeof s === 'string' && s.trim();
  const validReading = (r, asOf) => r && Object.hasOwn(NAMES,r.tab) &&
    [r.label,r.signal,r.watch].every(text) && day(r.obs_date) &&
    r.obs_date <= asOf && fin(r.score) && r.score >= 0 && r.score <= 100 &&
    Array.isArray(r.catalysts) && r.catalysts.length && r.catalysts.every(c =>
      text(c?.kind) && text(c.what) && (c.when == null || day(c.when)));
  const dateLabel = new Intl.DateTimeFormat('en-GB', {weekday:'short', day:'numeric', month:'short', timeZone:'UTC'});

  function historyCell(h, asOf) {
    const cell = node('td','att-history');
    const thin = h?.n < 20 || h?.read === 'thin';
    const counts = count(h?.up) && count(h?.down) && h.up + h.down <= h.n;
    if (!h || !count(h.n) || (h.as_of && (!day(h.as_of) || h.as_of > asOf)) ||
        (!thin && (!fin(h.median_sd) || !counts))) {
      cell.append(node('span','muted','History unavailable'));
      return cell;
    }
    if (h.as_of) cell.title = 'History through ' + h.as_of;
    if (thin) cell.append(node('span','muted',`thin · n ${h.n}` + (h.n && counts ? ` · ${h.up}↑ ${h.down}↓` : '')));
    else cell.append(node('strong','','5d median ' + sd(h.median_sd) + 'σ'),
      node('span','',` · ${h.up}↑ ${h.down}↓ · n ${h.n}`));
    const reference = (label, n, med) => {
      if (!count(n) || (n >= 20 && !fin(med))) return label + ' unavailable';
      return `${label} ${n < 20 ? 'thin' : sd(med) + 'σ'} (n ${n})`;
    };
    cell.append(node('div','small muted',reference('Without',h.without_n,h.without_median_sd) +
      ' · ' + reference('Baseline',h.base_n,h.base_median_sd)));
    return cell;
  }

  // Historical CFTC outcomes follow C13's price targets, including fund proxies.
  const cftcTarget = new Map(Object.entries({
    SPX:'SPY ETF proxy', NDX:'QQQ ETF proxy', DJIA:'DIA ETF proxy', RTY:'IWM ETF proxy',
    MSEM:'EEM ETF proxy', MSEAFE:'EFA ETF proxy', VIX:'VIXY short-term VIX futures ETF',
    NKY:'Nikkei futures (USD)', NKY_JPY:'Nikkei futures (JPY)', SOFR3:'Fed funds futures proxy',
  }));

  function quote(r) {
    const h = r.catalysts.find(c => c.hist?.role)?.hist;
    if (!h) return '';
    if (h.role === 'joint') return 'Weaker signed leg vs strike';
    if (h.role === 'fx') return r.x?.country === 'United States' ? 'DXY' : 'Local currency vs USD';
    if (h.role === 'commodity') return 'DBA agriculture ETF';
    if (['analogs','scanner','moves','cftc'].includes(r.tab) && ['WTI','HenryHub','NATGAS'].includes(r.id))
      return 'Expiry-linked futures';
    if (r.tab === 'cftc') return cftcTarget.get(r.id) ||
      ([r.id+'USD','USD'+r.id].includes(r.x?.instrument) ? r.id+' vs USD' : 'Underlying price');
    if (r.tab === 'scanner' && r.x?.study === 'PAIR_DIV') return 'First named leg';
    return h.unit === 'bp' ? 'Yield or spread' : '';
  }

  function refine(box, wrap, table, rows) {
    const bar = node('div','att-refine'), status = node('span','small muted'), more = node('button','ghost small');
    status.setAttribute('role','status');
    // Preserve each item's rank, including when filtering for a change outside the desk's 50 seats.
    function apply() {
      let n = 0;
      rows.forEach((r,i) => {
        const match = (!filter.desk || r.desk_rank) && (!filter.tab || filter.tab === r.tab) &&
          (!filter.kind || r.catalysts.some(c => c.kind === filter.kind));
        if (match) n++;
        table.tBodies[i].hidden = !match || (!filter.all && n > SHOWN);
      });
      wrap.hidden = !n;
      status.textContent = n ? `${filter.all ? n : Math.min(n,SHOWN)} of ${n} items` : 'No matching items.';
      more.hidden = n <= SHOWN;
      more.textContent = filter.all ? `Top ${SHOWN}` : `Show all ${n}`;
      more.setAttribute('aria-expanded',String(filter.all));
    }
    function pick(key, label, labels, present) {
      const s = node('select');
      s.setAttribute('aria-label', label);
      for (const [value,name] of Object.entries({'':label,...labels})) {
        if (value && !present.has(value)) continue;
        const option = node('option','',name);
        option.value = value;
        s.append(option);
      }
      if (!present.has(filter[key])) filter[key] = '';
      s.value = filter[key];
      s.onchange = () => { filter[key] = s.value; filter.all = false; apply(); };
      bar.append(s);
    }
    pick('tab','All sources',NAMES,new Set(rows.map(r => r.tab)));
    pick('kind','All catalysts',KINDS,new Set(rows.flatMap(r => r.catalysts.map(c => c.kind))));
    if (rows.some(r => r.desk_rank) && rows.some(r => !r.desk_rank)) {
      const label = node('label','small'), desk = node('input');
      desk.type = 'checkbox';
      desk.checked = filter.desk;
      desk.onchange = () => { filter.desk = desk.checked; filter.all = false; apply(); };
      label.append(desk,node('span','','Desk list only'));
      bar.append(label);
    } else filter.desk = false;
    more.type = 'button';
    more.onclick = () => { filter.all = !filter.all; apply(); };
    bar.append(status,more);
    box.append(bar,wrap);
    apply();
  }

  function drawPotential(box, d) {
    const gaps = Object.keys(d.inputs || {}).filter(key => d.inputs[key] !== 'ok');
    const dates = new Set(d.rows.flatMap(r => r.catalysts.map(c => c.hist?.as_of)).filter(x => day(x) && x <= d.as_of));
    const through = dates.size === 1 ? ' through ' + [...dates][0] : '';
    const note = node('p','muted small','Ranked by catalyst count, nearest date and score. Recheck today’s events (SGT). ' +
      'Five-day medians' + through + ' compare similar readings with and without each catalyst type. ' +
      'Baseline covers all eligible starts. ↑/↓ count market moves. Samples can overlap. Thin means n below 20.' +
      missing(d.sources) + (gaps.length ? ' Missing catalyst inputs include ' + gaps.join(', ') + '.' : ''));
    box.replaceChildren(note);
    if (!d.rows.length) {
      box.append(node('p','muted','No readings with a catalyst in this edition.'));
      return;
    }
    const wrap = node('div','tablewrap'), table = node('table','att-potential');
    table.setAttribute('aria-label','Potential trades');
    const head = table.createTHead().insertRow();
    for (const label of ['Item and reading','Catalyst','With this catalyst','Watch for'])
      head.append(node('th','',label));
    // A row group keeps each chip aligned with its own history, including on phones.
    d.rows.forEach((r,i) => {
      const group = table.createTBody(), stale = ageH(d.built_at) > MAX_HOURS || expired(r);
      if (stale) group.className = 'muted';
      // Several scheduled releases can share a type. Show each date, but the pooled history only once.
      const types = new Map();
      for (const c of r.catalysts) {
        if (!types.has(c.kind)) types.set(c.kind,[]);
        types.get(c.kind).push(c);
      }
      const item = node('th','att-reading'), watch = node('td','att-watch');
      item.scope = 'rowgroup';
      const groups = r.catalysts.some(c => c.hist) ? [...types.values()] : [r.catalysts];
      item.rowSpan = watch.rowSpan = groups.length;
      const frame = r.tab === 'technicals' && r.x?.frame ? ' ' + r.x.frame : '';
      if (stale) item.append(node('span','warn small','Expired'));
      item.append(node('div','small muted',`#${i+1} · ${NAMES[r.tab] || r.tab}${frame} · ${r.obs_date}`),
        node('strong','',r.label), node('span','pill',r.signal), node('span','small',' Score ' + r.score.toFixed(1)));
      const outcome = quote(r);
      if (outcome) item.append(node('div','small muted','History · ' + outcome));
      if (stale) watch.append(node('span','warn','Check the source tab.'));
      else watch.append(node('span','att-prompt','Watch for '),node('span','',r.watch));
      groups.forEach((events,j) => {
        const tr = group.insertRow();
        if (!j) tr.append(item);
        const tag = node('td','att-tag');
        for (const c of events) {
          const when = c.when ? ' ' + dateLabel.format(new Date(c.when)).replace(',','') : '';
          const chip = node('span','pill',c.what + when);
          chip.title = [c.lead, c.when].filter(Boolean).join(' · ');
          tag.append(chip);
        }
        tr.append(tag,historyCell(events[0].hist,d.as_of));
        if (!j) tr.append(watch);
      });
    });
    wrap.append(table);
    refine(box,wrap,table,d.rows);
  }

  function render(el, deps) {
    const toolbar = node('div','toolbar'), views = node('div','seg att-views'), meta = node('span','small muted');
    const box = node('section','att-tab');
    views.setAttribute('role','group');
    views.setAttribute('aria-label','Attention views');
    meta.setAttribute('role','status');
    const show = async view => {
      if (!deps.active()) return;
      clearTimeout(expiryTimer);
      const my = ++gen, live = () => my === gen && deps.active();
      ui.view = view;
      box.setAttribute('aria-label',VIEWS[view]);
      for (const b of views.children) {
        b.classList.toggle('active',b.dataset.view === view);
        b.setAttribute('aria-pressed',String(b.dataset.view === view));
      }
      meta.textContent = 'Loading…';
      meta.className = 'small muted';
      box.replaceChildren();
      try {
        const d = await load(view, my);
        function paint() {
          if (!live()) return;
          const now = Date.now(), old = ageH(d.built_at);
          const scope = count(d.desk_checked) && count(d.additional_changes) ?
            `Checked ${d.desk_checked} desk rows and ${d.additional_changes} other changes` : 'Extremes and reading changes';
          meta.textContent = (view === 'desk_attention' ? 'Unusual vs own history' : scope) +
            ' · built ' + sgt(d.built_at) + (old > MAX_HOURS ? ` · STALE (${Math.floor(old)}h old)` : '');
          if (old > MAX_HOURS) meta.className = 'small warn';
          if (view === 'desk_attention') {
            if (!box.firstChild) draw(box, d);
            if (!d.rows.some(r => r.regime)) return;
            // Expire notes in place so a reader's C13 disclosure stays open.
            for (const note of box.querySelectorAll('.att-regime')) {
              if (old > MAX_HOURS || Date.parse(note.dataset.expires) <= now) note.remove();
            }
          } else drawPotential(box, d);
          // Retire prompts and regime notes even on a phone left open between editions.
          const cutoff = Date.parse(d.built_at) + MAX_HOURS * 3600e3 + 1;
          if (cutoff > now) {
            const ends = d.rows.map(r => Date.parse(r.x?.stale_after)).filter(t => t > now);
            expiryTimer = setTimeout(paint, Math.max(1, Math.min(cutoff,...ends) - Date.now()));
          }
        }
        paint();
      } catch {
        if (!live()) return;
        box.replaceChildren();
        meta.textContent = VIEWS[view] + ' unavailable right now. Select again to retry.';
      }
    };
    for (const [key,label] of Object.entries(VIEWS)) {
      const b = node('button','',label);
      b.type = 'button';
      b.dataset.view = key;
      b.onclick = () => show(key);
      views.append(b);
    }
    toolbar.append(views,meta);
    el.replaceChildren(toolbar,box);
    return show(ui.view);
  }
  window.MacroDeskAttentionTab = {render};
})();
