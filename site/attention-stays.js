/* A market that has sat near its 52-week low or high for an unusually long time (owner's ask, 26 Dec 2026). The job
   attention/stays.py writes the sentence (row.plain) and the numbers (row.stay). This file only lays them out under the
   card: past stays split at today's day count, what else the market shows, today's regime and the past dates. */
(() => {
  'use strict';
  const fin = v => typeof v === 'number' && Number.isFinite(v);
  const text = s => typeof s === 'string' && s.trim();
  const node = (tag, cls, txt) => {
    const el = document.createElement(tag);
    if (cls) el.className = cls;
    if (txt != null) el.textContent = String(txt);
    return el;
  };
  const date = (d, year) => new Date(d).toLocaleDateString('en-GB',
    {day:'numeric', month:'short', ...(year && {year:'numeric'}), timeZone:'UTC'}).replace('Sept', 'Sep');
  const pairs = rows => (Array.isArray(rows) ? rows : []).filter(r => Array.isArray(r) && r.slice(0, 2).every(text));

  // A signed move takes the colour of its sign: +3.1% or −5 bp.
  function rich(el, s) {
    for (const part of s.split(/([+−]\d[\d.]*(?:%| bp))/))
      el.append(/^[+−]\d/.test(part) ? node('b', part[0] === '+' ? 'att-high' : 'att-low', part) : part);
    return el;
  }

  function facts(rows) {
    const list = node('dl', 'st-facts');
    for (const [label, words] of rows) list.append(node('dt', '', label), rich(node('dd'), words));
    return list;
  }

  function group(g) {
    const box = node('div');
    box.append(node('div', 'st-big', g.n), node('div', 'muted small', g.label));
    for (const line of g.text) box.append(rich(node('p'), line));
    return box;
  }

  function table(s) {
    const rows = s.table.filter(r => Array.isArray(r) && r.length === 8 && /^\d{4}-\d\d-\d\d$/.test(r[0]) && fin(r[1]));
    const unit = s.unit === 'bp' ? ' bp' : ' %', far = s.side === 'low' ? 'Later fall' : 'Later rise';
    const heads = s.reached ? ['Day ' + s.day, 'Days', '5d' + unit, '10d' + unit, far + unit, 'VIX', 'Dollar', '2s10s'] : ['Started', 'Days'];
    // Divs with table roles: the card itself is a row of the list's table, whose phone layout would restyle a nested one.
    const el = node('div', 'st-dates');
    el.setAttribute('role', 'table');
    el.style.gridTemplateColumns = s.reached ? 'auto repeat(7,auto)' : 'max-content max-content';
    const line = (cells, role) => {
      const tr = node('div', 'st-row');
      tr.setAttribute('role', 'row');
      for (const [cls, shown] of cells) {
        const cell = node('span', cls, shown);
        cell.setAttribute('role', role);
        tr.append(cell);
      }
      el.append(tr);
    };
    line(heads.map((h, i) => ['st-head' + (i > 4 ? ' st-text' : ''), h]), 'columnheader');
    for (const r of rows) line(r.slice(0, heads.length).map((v, i) => {
      const move = i > 1 && i < 5, digits = s.unit === 'bp' ? 0 : 1;
      const same = i > 4 && s.now?.[i-5] === v && v !== 'none' && v !== 'cross';
      return [(move && fin(v) && v ? (v > 0 ? 'att-high' : 'att-low') : '') + (i > 4 ? 'st-text' : '') + (same ? ' st-same' : ''),
        !i ? date(v, true) : !move ? v : !fin(v) ? '—' : (v > 0 ? '+' : v < 0 ? '−' : '') + Math.abs(v).toFixed(digits)];
    }), 'cell');
    const wrap = node('div', 'st-scroll');
    wrap.append(el);
    return wrap;
  }

  function panel(s, words) {
    const box = node('div', 'st-body');
    if (text(words)) box.append(node('p', 'muted small', 'Why it is on the list: ' + words));
    box.append(node('h4', '', `How the past stays split at day ${s.day}`));
    const two = node('div', 'st-two');
    two.append(group(s.left), group(s.right));
    box.append(two);
    if (text(s.note)) box.append(node('p', 'muted small', s.note));
    const other = pairs(s.other), regime = pairs(s.regime);
    if (other.length) box.append(node('h4', '', 'What else it shows'), facts(other));
    if (Array.isArray(s.combo) && s.combo.every(text)) {
      const combo = node('p', 'st-combo');
      combo.append(node('b', '', s.combo[0] + ': '));
      box.append(rich(combo, s.combo[1]));
    }
    if (regime.length) box.append(node('h4', '', 'Regime now'), facts(regime));
    if (s.table.length) box.append(node('h4', '', s.reached ? `The past stays that reached day ${s.day}` : 'The longest past stays'), table(s));
    box.append(node('p', 'muted small', s.foot));
    return box;
  }

  const good = s => s && [s.left, s.right].every(g => fin(g?.n) && text(g.label) && Array.isArray(g.text) && g.text.every(text)) &&
    fin(s.day) && Array.isArray(s.table) && text(s.foot) && /^\d{4}-\d\d-\d\d$/.test(s.asof);

  // The sentence, and the button that opens the rest. Nothing for a row without a complete record.
  window.MacroDeskStays = (r, words) => {
    if (!text(r?.plain) || !good(r.stay)) return null;
    const lead = node('div', '', r.plain), line = node('div', 'st-line'), button = node('button', 'ghost small', 'Past stays and what else it shows');
    const body = node('div', 'st-panel');
    body.hidden = true;
    button.type = 'button';
    button.setAttribute('aria-expanded', 'false');
    button.onclick = event => {
      event.stopPropagation();
      if (!body.childNodes.length) body.append(panel(r.stay, words));
      body.hidden = !body.hidden;
      button.setAttribute('aria-expanded', String(!body.hidden));
    };
    button.onkeydown = event => event.stopPropagation();
    body.onclick = event => event.stopPropagation();
    const late = Number(r.stay.late) || 0;
    line.append(button, node('span', (late ? 'warn' : 'muted') + ' small', 'Closes to ' + date(r.stay.asof, true) +
      (late ? ', stale by ' + late + ' session' + (late > 1 ? 's' : '') : '')));
    const box = node('div', 'st-card');
    box.append(lead, line, body);
    return box;
  };
})();
