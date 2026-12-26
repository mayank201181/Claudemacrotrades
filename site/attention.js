/* Macro Desk — Attention tab (17 Dec 2026, owner's ask). The combined desk list: the most unusual readings vs their
   own history across CFTC, Trend, Technicals (D/W/4H), Countries, Analogs, Hybrid, Vol, the extremes scanner and the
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
    hybrid:'Hybrid', vol:'Vol', scanner:'Extremes scanner', moves:'Angle sweep moves'};
  const KINDS = {meeting:'Meeting or speech',data:'Data release',seasonality:'Seasonal shift',momentum:'Momentum turn',
    leader:'Peer turned first',change:'Reading change',runup:'Run-up'};
  const SOURCE = {...NAMES, 'technicals-h4':'Technicals 4H'};
  const ui = {view:'desk_attention', tab:'', all:false, about:false};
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
  const stamp = s => typeof s === 'string' && day(s.slice(0,10)) &&
    /^T\d\d:\d\d:\d\d(?:\.\d+)?(?:Z|[+-]\d\d:\d\d)$/.test(s.slice(10)) && ageH(s) >= 0;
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
    const vol = row.tab === 'vol' && row.link === '?view=vol&sub=attention';
    const m = /^\?view=([a-z]+)$/.exec(vol ? '?view=vol' : row.link || '');
    const b = m && document.querySelector(`#mainTabs button[data-tab="${m[1]}"], #sourceTabs button[data-tab="${m[1]}"], .subtabs button[data-tab="${m[1]}"]`);
    if (b && !b.hidden) {
      // The tab opens at the market of the row (owner's ask, 25 Dec 2026). Vol keeps its own scanner list.
      if (vol) window.MacroDeskAttention?.openAttention?.('vol');
      else window.MacroDeskAttention?.aim?.(m[1], row);
      window.scrollTo?.({top: 0}); b.click();
    }
  }

  const downed = sources => Object.entries(sources || {}).filter(([, v]) => v?.state !== 'ok')
    .map(([k, v]) => `${SOURCE[k] || k} ${v?.state || 'missing'}`);
  function missing(sources) {
    const down = downed(sources);
    return down.length ? ' Not in this edition: ' + down.join(', ') + '.' : '';
  }

  const models = new Map(Object.entries({ma20:'MA20', ma50:'MA50', ma100:'MA100', ma200:'MA200',
    ma5_35:'MA5/35', donchian20:'Donchian 20', donchian55:'Donchian 55'}));
  const arrow = side => side === 1 ? '↑' : '↓';
  const utcClock = t => typeof t === 'string' && day(t.slice(0,10)) && fin(Date.parse(t)) &&
    /^T(?:[01]\d|2[0-3]):[0-5]\d:[0-5]\d(?:\.\d+)?(?:Z|\+00:00)$/.test(t.slice(10));

  const uncrowded = sources => ['cftc','trend','technicals-h4'].filter(k => sources?.[k] !== true);
  function crowdNote(box, sources) {
    const omitted = uncrowded(sources);
    const gaps = omitted.length ? ' Stale or unavailable at publication · ' + omitted.map(k => SOURCE[k]).join(', ') + '.' : '';
    box.append(node('p','small muted',
      'Crowding · CFTC futures net vs 3y (|z| ≥ 1.8, p ≥ 90 or p ≤ 10) with an opposing TL1 momentum turn or CTA proxy flip after release. ' +
      'Matched markets only. A relative tail differs from the net side.' + gaps));
  }

  function markCrowd(sig, why, r, d) {
    if (!Array.isArray(r.squeezes) || d.squeeze_sources?.cftc !== true) return;
    const built = Date.parse(d.built_at);
    for (const f of r.squeezes.slice(0, 2)) {
      if (!f || ![f.asset,f.contract].every(k => typeof k === 'string' && /^[A-Z][A-Z0-9_]{1,11}$/.test(k)) ||
          !['lev','mm'].includes(f.group) || ![-1,0,1].includes(f.net_side) || ![1,-1].includes(f.tail) ||
          !day(f.obs_date) || !utcClock(f.release_utc) || f.obs_date >= f.release_utc.slice(0,10) ||
          !fin(f.z) || Math.abs(f.z) > 13 || !fin(f.pctl) || f.pctl < 0 || f.pctl > 100 ||
          f.tail !== Number(f.z >= 1.8 || f.pctl >= 90) - Number(f.z <= -1.8 || f.pctl <= 10) ||
          f.quote_side !== f.tail * (/^(USD[A-Z]{3}|UST\d+Y)$/.test(f.asset) ? -1 : 1) ||
          !Array.isArray(f.confirmations)) continue;
      const live = [], ended = [];
      for (const c of f.confirmations.slice(0, 2)) {
        if (!['D','H4'].includes(c?.frame) || d.squeeze_sources[c.frame === 'D' ? 'trend' : 'technicals-h4'] !== true ||
            !utcClock(c.bar_end_utc) || Date.parse(c.bar_end_utc) <= Date.parse(f.release_utc) ||
            Date.parse(c.bar_end_utc) > built || !utcClock(c.stale_after) || Date.parse(c.stale_after) <= built ||
            typeof c.momentum !== 'boolean' || !Array.isArray(c.cta) || c.cta.length > models.size ||
            c.cta.some(m => !models.has(m)) || (!c.momentum && !c.cta.length) || (c.frame === 'H4' && c.cta.length)) continue;
        const day = c.bar_end_utc.slice(0,10);
        const timed = c.frame === 'H4' || day === f.release_utc.slice(0,10);
        const label = (c.frame === 'D' ? 'Daily ' : '4H ') +
          (timed ? c.bar_end_utc.slice(0,16).replace('T',' ') + ' UTC' : day);
        if (expired(r) || ageH(d.built_at) >= MAX_HOURS || Date.now() >= Date.parse(c.stale_after)) {
          ended.push(label);
          continue;
        }
        const terms = [];
        if (c.momentum) terms.push('TL1 momentum turned ' + arrow(-f.quote_side));
        if (c.cta.length) terms.push('CTA proxy flipped ' + arrow(f.quote_side) + ' → ' + arrow(-f.quote_side) + ' · ' + c.cta.map(m => models.get(m)).join(', '));
        live.push(label + ' · ' + terms.join(' · '));
      }
      if (live.length) {
        const panel = node('div','att-crowd');
        const relative = f.net_side !== f.tail;
        const group = f.group === 'lev' ? 'leveraged funds' : 'managed money';
        const balance = f.net_side === 0 ? 'flat' : f.net_side > 0 ? 'long' : 'short';
        const tag = node('span','pill att-squeeze',relative ? 'Relative tail' : 'Crowded squeeze');
        sig.append(tag);
        const quote = f.asset + (/^UST\d+Y$/.test(f.asset) ? ' yield' : '');
        const released = f.release_utc.slice(0,16).replace('T',' ') + ' UTC';
        panel.append(node('strong','',f.contract + (f.tail > 0 ? ' upper' : ' lower') + ' tail → ' + quote + ' ' + arrow(f.quote_side)),
          node('div','',`CFTC ${f.obs_date} · ${group} net ${balance}`),
          node('div','',`3y p${f.pctl.toFixed(1)} · z ${f.z >= 0 ? '+' : ''}${f.z.toFixed(2)}`),
          node('div','muted','Released ' + released));
        for (const text of live) panel.append(node('div','',text));
        why.append(panel);
      }
      if (ended.length) why.append(node('div','muted',f.asset + ' crowd check expired · ' + ended.join(', ')));
    }
  }

  // The end a Technicals reading is extreme at (attention-strip.js). An extreme count ranks near p100 on either side, so it
  // needs the word.
  function signalPill(r) {
    const side = window.MacroDeskAttention?.side?.(r) || 0;
    const word = r.signal !== 'CONFLUENCE' ? '' : side < 0 ? ' LOW' : side > 0 ? ' HIGH' : '';
    return node('span', 'pill' + (side < 0 ? ' att-low' : side > 0 ? ' att-high' : ''),
      (side < 0 ? '▼ ' : side > 0 ? '▲ ' : '') + r.signal + word);
  }

  // Where each market of the row last closed between its lowest and highest close of 52 weeks (attention/place.py).
  function markPlaces(cell, r) {
    const marks = (Array.isArray(r.places) ? r.places.slice(0, 2) : [])
      .filter(p => fin(p?.pct) && p.pct >= 0 && p.pct <= 100 && day(p.date));
    if (!marks.length) return;
    const named = marks.some(p => text(p.name)), grid = node('div', 'att-places' + (named ? ' att-named' : ''));
    for (const p of marks) {
      const pct = Math.round(p.pct), side = p.pct <= 20 ? 'low' : p.pct >= 80 ? 'high' : 'mid';
      const value = node('b', 'att-' + side, {low:'▼ LOW ', high:'▲ HIGH ', mid:''}[side] + pct + '%');
      const track = node('span', 'att-track att-' + side), dot = node('i');
      dot.style.left = `calc(${p.pct / 100} * (100% - 9px))`;
      track.append(dot);
      value.title = track.title = `Close of ${p.date}: ${pct}% of the way from the 52-week low to the 52-week high`;
      if (named) grid.append(node('span', '', text(p.name) ? p.name : ''));
      const reading = node('span'); reading.append(value);
      if (p.late === true) reading.append(' ', node('span', 'att-late',
        new Date(p.date).toLocaleDateString('en-GB', {day:'numeric', month:'short', timeZone:'UTC'})));
      grid.append(reading, track);
    }
    cell.append(grid);
  }

  function placeNote(box, rows) {
    const line = node('p', 'small muted',
      'Bar under each item · the market\'s last close between its 52-week low (0%) and high (100%). ');
    line.append(node('b', 'att-low', '▼ LOW'), ' is the bottom fifth, ', node('b', 'att-high', '▲ HIGH'),
      ' the top fifth. A coloured Technicals signal says which end its studies are extreme at. ' +
      'ADX and Range / ATR measure strength, not side, so they stay grey.' +
      (rows.some(r => Array.isArray(r.places) && r.places.some(p => p?.late === true)) ? ' A date marks an older close.' : ''));
    box.append(line);
  }

  // Owner, 26 Dec 2026: the notes stay folded until he opens them, so the first card sits near the top. The line itself
  // keeps what a reader must not miss: the time of the list, its age once stale, and any source it lacks.
  function about(d) {
    const fold = node('details', 'att-about'), line = node('summary', '', 'How to read'), old = ageH(d.built_at);
    const gaps = downed(d.sources);
    if (d.squeeze_sources && uncrowded(d.squeeze_sources).length) gaps.push('crowding check incomplete');
    // No year, so the line fits a phone.
    const when = new Date(d.built_at).toLocaleString('en-GB',
      {day:'numeric', month:'short', hour:'2-digit', minute:'2-digit', hourCycle:'h23', timeZone:'Asia/Singapore'}).replace(',', '');
    line.append(node('span', 'muted', ` · built ${when} SGT`));
    if (old > MAX_HOURS) line.append(node('span', 'warn', ` · STALE (${Math.floor(old)}h old)`));
    if (gaps.length) line.append(node('span', 'warn', ' · ' + gaps.join(', ')));
    fold.open = ui.about;
    fold.ontoggle = () => { ui.about = fold.open; };
    fold.append(line, node('p', 'small muted', 'Unusual vs own history.'));
    return fold;
  }

  function draw(desk, d) {
    const box = about(d);
    desk.replaceChildren(box);
    // Owner, 26 Dec 2026: score 100 beside percentile 0 read as a contradiction, so the percentile sits in the row's details.
    box.append(node('p', 'small', 'Score 100 = most unusual, at either end. It does not say which way the market goes next.'));
    const line = node('p', 'muted small', 'Score 0-100: 35% magnitude, 30% significance, 20% rarity, 15% depth. ' +
      'Top 20: the best 2 from each tab are always in (marked "tab seat" when the score alone would not have made it), the rest by score, at most 8 from one tab; ranks 21-50 follow by score.' +
      missing(d.sources));
    box.append(line);
    if (d.rows.some(r => Array.isArray(r.places))) placeNote(box, d.rows);
    if (d.squeeze_sources) crowdNote(box, d.squeeze_sources);

    const counts = {};
    for (const r of d.rows) counts[r.tab] = (counts[r.tab] || 0) + 1;
    const chips = node('div', 'seg');
    for (const k of ['', ...Object.keys(counts).sort((a, b) => counts[b] - counts[a])]) {
      const b = node('button', ui.tab === k ? 'active' : '', k ? `${NAMES[k] || k} ${counts[k]}` : `All ${d.rows.length}`);
      b.type = 'button';
      b.onclick = () => { ui.tab = k; draw(desk, d); };
      chips.append(b);
    }
    // A cached pre-C13 strip must not take down the desk during rollout.
    const after = window.MacroDeskAttention?.forward?.();
    const filters = node('div','att-filters');
    filters.append(chips);
    if (after) filters.append(after.controls);
    desk.append(filters);

    const rows = d.rows.map((r, i) => ({r, rank: i + 1})).filter(({r}) => !ui.tab || r.tab === ui.tab);
    const wrap = node('div', 'tablewrap');
    const table = node('table', 'att-table');
    const hr = node('tr');
    for (const h of ['#', 'Tab', 'Signal', 'Item', 'Score', '1w σ', '1m σ', 'After similar', 'Why it stands out', 'Observed', 'Also flagged by'])
      hr.append(node('th', /Score|σ|#/.test(h) ? 'num' : '', h));
    const thead = node('thead'); thead.append(hr); table.append(thead);
    const tbody = node('tbody');
    rows.forEach(({r, rank}, i) => {
      const stale = expired(r);
      const tr = node('tr', stale ? 'muted' : '');
      tr.dataset.id = r.tab + '/' + r.id;
      if (!ui.all && i >= SHOWN) tr.hidden = true;
      if (rank === SHOWN && !ui.tab) tr.style.borderBottom = '2px solid var(--line)';
      const frame = r.x?.frame && r.tab === 'technicals' ? ` ${r.x.frame}` : '';
      const sig = node('td'); sig.append(signalPill(r));
      if (r.floor === true) { const f = node('span', 'pill', 'tab seat'); f.title = 'Held for this tab: ranks below 20th on score alone'; f.style.marginLeft = '.25rem'; f.style.color = 'var(--muted)'; sig.append(f); }
      const time = r.x?.bar_end_utc ? ' ' + r.x.bar_end_utc.slice(11, 16) + ' UTC' : '';
      const detail = node('tr','af-detail'), panel = node('td','af-panel');
      panel.colSpan = hr.children.length;
      panel.hidden = true;
      detail.append(panel);
      detail.hidden = true;
      const similar = node('td');
      if (after) {
        after.tableCell(similar, r, panel, stale, d.as_of);
        // The panel fills itself on the button's first click, before this listener runs.
        if (fin(r.pctl)) similar.querySelector('button')?.addEventListener('click', () => {
          if (panel.childNodes.length && !panel.querySelector('.att-pctl')) panel.append(node('p', 'small muted att-pctl',
            `Percentile of the reading against its own past: ${r.pctl.toFixed(1)} (0 = its lowest, 100 = its highest).`));
        });
      } else similar.textContent = '—';
      tr.append(node('td', 'num', rank), node('td', '', (NAMES[r.tab] || r.tab) + frame), sig,
        node('td', '', r.label), node('td', 'num', fin(r.score) ? r.score.toFixed(1) : '—'),
        node('td', 'num', sd(r.chg_1w_sd)), node('td', 'num', sd(r.chg_1m_sd)), similar, node('td', 'small', r.reason),
        node('td', 'small', r.obs_date + time + (stale ? ' (expired, check the tab)' : '')),
        node('td', 'small', (r.also_flagged_by || []).map(k => NAMES[k] || k).join(', ')));
      markCrowd(sig, tr.children[8], r, d);
      tr.children[3].style.fontWeight = '600';
      markPlaces(tr.children[3], r);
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
      const say = node('tr', 'att-say' + (stale ? ' muted' : '')), words = node('td', '', window.MacroDeskAttentionWords?.(r));
      words.colSpan = hr.children.length;
      say.hidden = tr.hidden;
      if (tr.onclick) { say.style.cursor = 'pointer'; say.title = tr.title; say.onclick = tr.onclick; }
      // A rare stay leads (attention-stays.js). A row about positions, vol or past paths keeps its own sentence above it.
      const own = words.textContent, price = ['technicals','trend'].includes(r.tab);
      const stay = window.MacroDeskStays?.(r, price ? own : '');
      if (stay) {
        if (price) words.textContent = '';
        words.append(stay);
      }
      say.append(words);
      if (words.textContent) tbody.append(say);
      tbody.append(tr, detail);
    });
    table.append(tbody); wrap.append(table); desk.append(wrap);
    if (!rows.length) desk.append(node('p', 'muted', 'No rows in this edition.'));
    if (rows.length > SHOWN) {
      const more = node('button', 'ghost', ui.all ? `Top ${SHOWN} ▴` : `Show all ${rows.length} ▾`);
      more.type = 'button';
      more.setAttribute('aria-expanded', String(ui.all));
      more.onclick = () => { ui.all = !ui.all; draw(desk, d); };
      desk.append(more);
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
      (d.rows.some(r => Array.isArray(r.places)) ? ' Bar shows the last close between its 52-week low (0%) and high (100%).' : '') +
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
        node('strong','',r.label), signalPill(r), node('span','small',' Score ' + r.score.toFixed(1)));
      markPlaces(item, r);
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
          // The desk list carries its own time, on the line that opens its notes.
          meta.textContent = view === 'desk_attention' ? '' :
            scope + ' · built ' + sgt(d.built_at) + (old > MAX_HOURS ? ` · STALE (${Math.floor(old)}h old)` : '');
          if (old > MAX_HOURS) meta.className = 'small warn';
          // Retire a 4H comparison or watch prompt even on a phone left on the page.
          const ends = [];
          if (view === 'desk_attention') {
            draw(box, d);
            const row = wanted && [...box.querySelectorAll('tr[data-id]')].find(tr => tr.dataset.id === wanted.tab + '/' + wanted.id);
            wanted = null;
            window.MacroDeskAttention?.reveal?.(row);
            for (const r of d.rows) if (Array.isArray(r.squeezes)) {
              ends.push(Date.parse(r.x?.stale_after));
              for (const f of r.squeezes.slice(0,2)) if (Array.isArray(f?.confirmations))
                for (const c of f.confirmations.slice(0,2)) if (typeof c?.stale_after === 'string') ends.push(Date.parse(c.stale_after));
            }
            if (!ends.length) return;
          } else {
            drawPotential(box, d);
            for (const r of d.rows) ends.push(Date.parse(r.x?.stale_after));
          }
          const cutoff = Date.parse(d.built_at) + MAX_HOURS * 3600e3 + 1;
          if (cutoff > now)
            expiryTimer = setTimeout(paint, Math.max(1, Math.min(cutoff,...ends.filter(t => t > now)) - Date.now()));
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
    ui.about = false;
    toolbar.append(views,meta);
    el.replaceChildren(toolbar,box);
    // A tag on the Themes page can ask for one row of the list.
    let wanted = window.MacroDeskAttention?.take?.('attention');
    if (wanted) Object.assign(ui,{view:'desk_attention',tab:'',all:true});
    return show(ui.view);
  }
  // Search: the desk list, each reading with its date; a tap does what a tap on its row does.
  async function list() {
    const d = await load('desk_attention', gen), old = ageH(d.built_at) > MAX_HOURS ? ` · STALE, list built ${sgt(d.built_at)}` : '';
    return d.rows.map(r => ({d:r.obs_date, from:NAMES[r.tab] || r.tab, words:`${r.label} ${r.id} ${r.signal}`,
      text:`${r.label} · ${r.signal}${expired(r) ? ' · expired' : ''}: ${r.reason || ''}${old}`, go:() => open(r)}));
  }
  window.MacroDeskAttentionTab = {render, list};
})();
