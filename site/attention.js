/* Macro Desk — Attention tab (17 Dec 2026, owner's ask). The combined desk list: the most unusual readings vs their
   own history across CFTC, Trend, Technicals (D/W/4H), Countries, Analogs, Hybrid, the extremes scanner and the
   angle-sweep moves. The GitHub job attention.yml writes attention-data/desk_attention.json (top 50; the first 20
   respect a per-tab cap of 8). This file only reads and draws it: 20 rows shown, "Show all" expands to 50, chips
   filter by source tab, a row click opens that tab. app.js calls MacroDeskAttentionTab.render(el, deps). */
(() => {
  'use strict';
  const URL_ = 'https://raw.githubusercontent.com/mayank201181/Claudemacrotrades/attention-data/desk_attention.json';
  const SHOWN = 20;
  const NAMES = {cftc:'CFTC', trend:'Trend', technicals:'Technicals', countries:'Countries', analogs:'Analogs',
    hybrid:'Hybrid', scanner:'Extremes scanner', moves:'Angle sweep moves'};
  const SOURCE = {...NAMES, 'technicals-h4':'Technicals 4H'};
  const ui = {tab:'', all:false};
  let data = null, dataAt = 0, gen = 0;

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
  const sd = v => fin(v) ? (v > 0 ? '+' : '') + v.toFixed(1) : '—';

  async function load() {
    if (data && Date.now() - dataAt < 5 * 60e3) return data;
    const ctl = new AbortController(), timer = setTimeout(() => ctl.abort(), 8000);
    try {
      const res = await fetch(URL_ + '?t=' + Math.floor(Date.now() / 300e3), {cache: 'no-cache', credentials: 'omit',
        referrerPolicy: 'no-referrer', redirect: 'error', signal: ctl.signal});
      if (!res.ok) throw new Error('HTTP ' + res.status);
      const d = await res.json();
      if (!d || !Array.isArray(d.rows) || typeof d.built_at !== 'string') throw new Error('Unexpected file');
      data = d; dataAt = Date.now();
      return d;
    } finally { clearTimeout(timer); }
  }

  function open(row) {
    const m = /^\?view=([a-z]+)$/.exec(row.link || '');
    const b = m && document.querySelector(`#mainTabs button[data-tab="${m[1]}"]`);
    if (b && !b.hidden) { b.click(); window.scrollTo?.({top: 0}); }
  }

  function draw(el, d) {
    el.replaceChildren();
    const box = node('section', 'att-tab');
    const head = node('div', 'toolbar');
    head.append(node('h2', '', 'Attention'));
    const old = ageH(d.built_at);
    const meta = node('span', 'muted small', `Unusual vs own history · built ${sgt(d.built_at)}` +
      (old > 20 ? ` · STALE (${Math.floor(old)}h old)` : ''));
    if (old > 20) meta.style.color = 'var(--warn)';
    head.append(meta);
    box.append(head);
    const src = Object.entries(d.sources || {});
    const down = src.filter(([, v]) => v?.state !== 'ok').map(([k, v]) => `${SOURCE[k] || k} ${v?.state || 'missing'}`);
    const line = node('p', 'muted small', 'Score 0-100: 35% magnitude, 30% significance, 20% rarity, 15% depth. ' +
      'Top 20: the best 2 from each tab are always in (marked "tab seat" when the score alone would not have made it), the rest by score, at most 8 from one tab; ranks 21-50 follow by score.' +
      (down.length ? ' Not in this edition: ' + down.join(', ') + '.' : ''));
    box.append(line);

    const counts = {};
    for (const r of d.rows) counts[r.tab] = (counts[r.tab] || 0) + 1;
    const chips = node('div', 'seg');
    for (const k of ['', ...Object.keys(counts).sort((a, b) => counts[b] - counts[a])]) {
      const b = node('button', ui.tab === k ? 'active' : '', k ? `${NAMES[k] || k} ${counts[k]}` : `All ${d.rows.length}`);
      b.type = 'button';
      b.onclick = () => { ui.tab = k; draw(el, d); };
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
      // Published rows were current at build time; an intraday (4H) or daily row can expire before the next edition.
      const expiry = Date.parse(r.x?.stale_after || '');
      const stale = r.stale || (Number.isFinite(expiry) && expiry <= Date.now());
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
      tr.append(node('td', 'num', rank), node('td', '', (NAMES[r.tab] || r.tab) + frame), sig,
        node('td', '', r.label), node('td', 'num', fin(r.score) ? r.score.toFixed(1) : '—'),
        node('td', 'num', fin(r.pctl) ? r.pctl.toFixed(0) : '—'), node('td', 'num', sd(r.chg_1w_sd)),
        node('td', 'num', sd(r.chg_1m_sd)), similar, node('td', 'small', r.reason),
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
      more.onclick = () => { ui.all = !ui.all; draw(el, d); };
      box.append(more);
    }
    el.append(box);
  }

  async function render(el, deps) {
    const my = ++gen;
    const live = () => my === gen && deps.active();
    el.replaceChildren(node('p', 'muted', 'Loading the attention list…'));
    try {
      const d = await load();
      if (live()) draw(el, d);
    } catch (e) {
      if (live()) el.replaceChildren(node('p', 'muted', 'Attention list unavailable right now (' + (e?.message || 'error') + ').'));
    }
  }
  window.MacroDeskAttentionTab = {render};
})();
