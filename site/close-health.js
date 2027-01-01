// Health tab. Only dates, status codes and within-date equality groups reach this view.
(() => {
  const names = {technicals:'Technicals', hybrid:'Hybrid', vol:'Vol', history:'History', drivers:'Drivers'};
  const states = {ok:'', stale:'Stale', other_cut:'Other cut', invalid:'Invalid', local:'Holiday',
    missing:'No close', unverified:'Unchecked', rolling:'Updating'};
  const flags = {wide:'Close split', dates:'Date split', stale:'Stale close', partial:'Incomplete',
    rolling:'Updating', near:'Within 5 bp', holiday:'Local holiday', match:'Match'};
  const priority = Object.keys(flags);
  const show = (node, tag, text, cls = '') => {
    const el = document.createElement(tag);
    if (cls) el.className = cls;
    if (text != null) el.textContent = text;
    node.append(el);
    return el;
  };
  const day = s => typeof s === 'string' && /^\d{4}-\d{2}-\d{2}$/.test(s) && Number.isFinite(Date.parse(s))
    && new Date(s).toISOString().slice(0,10) === s;
  const alertRow = r => ['wide','dates','stale'].includes(r.status);
  let last, current, timer;
  function summary() {
    const { data, session } = last || {};
    const checked = Date.parse(data?.checked_utc), age = Date.now() - checked;
    const c = data?.ny17;
    const when = Number.isFinite(checked)
      ? new Date(checked + 8 * 3600000).toISOString().slice(0,16).replace('T', ' ') + ' SGT' : '';
    let issue = '';
    if (!Number.isFinite(age) || age < -300000) issue = 'Health check unavailable.';
    else if (age > 2 * 3600000) issue = 'Stale watchdog. The last check is over two hours old.';
    else if (!c || !day(c.session) || !['ok','warn','partial'].includes(c.status)
             || !Array.isArray(c.pairs) || !c.pairs.length || !Array.isArray(c.verified)
             || c.pairs.some(r => !r || !/^[A-Z]{6}$/.test(r.id) || !Object.hasOwn(flags, r.status) || !r.members))
      issue = 'NY close comparison unavailable for this edition.';
    else if (c.session !== session(Date.now())) issue = 'Awaiting a check for the latest completed New York session.';
    return { when, issue, c };
  }
  function draw() {
    const { when, issue, c } = summary();
    const button = document.querySelector('#mainTabs button[data-tab="health"], .subtabs button[data-tab="health"]');
    if (button) {
      const warn = issue || c.status !== 'ok';
      button.textContent = warn ? 'Health ⚠' : 'Health';
      button.title = issue || (c.status === 'warn' ? 'NY close disagreement or stale data' :
        c.status === 'partial' ? 'NY close check incomplete' : 'NY close checks current');
      button.style.color = warn ? 'var(--warn)' : '';
    }
    if (!current?.active()) return;
    const { el } = current;
    el.replaceChildren();
    const root = show(el, 'section', null, 'close-health');
    const line = show(root, 'div', null, 'ch-top');
    show(line, 'h2', 'New York close check');
    show(line, 'span', when ? 'Checked ' + when : 'No valid check', 'muted small');
    const refresh = show(line, 'button', 'Refresh');
    refresh.onclick = async () => {
      refresh.disabled = true;
      try { await window.MacroDeskHealth.load(); } finally { refresh.disabled = false; }
    };
    if (issue) {
      show(root, 'p', issue, 'warn').setAttribute('role', 'status');
      return;
    }
    const rows = [...c.pairs].sort((a,b) => priority.indexOf(a.status)-priority.indexOf(b.status) || a.id.localeCompare(b.id));
    const alerts = rows.filter(alertRow).length;
    const title = show(root, 'div', null, 'ch-summary');
    show(title, 'strong', c.session + ' · 17:00 ET');
    show(title, 'strong', alerts + (alerts === 1 ? ' flag' : ' flags') + ' across ' + rows.length + ' pairs',
      alerts ? 'neg' : c.status === 'ok' ? 'pos' : '');
    const change = c.change_1w;
    show(title, 'span', Number.isSafeInteger(change) ? (change > 0 ? '+' : '') + change + ' flags vs 1w'
      : 'No matched 1w check', 'muted');
    const absent = Object.entries(names).filter(([k]) => !c.verified.includes(k)).map(([,v]) => v);
    if (absent.length || c.status === 'partial') {
      show(root, 'p', c.key_change ? 'Receipts use different key versions. Only dates are comparable.'
        : absent.length ? 'Missing or unmatched receipts · ' + absent.join(', ') + '. Unchecked closes have no price comparison.'
        : 'Some closes are still updating or unavailable. Coverage is incomplete.', 'warn');
    }
    show(root, 'p', 'Letters group equal closes for the same pair and date. A close split means two prints differ by more than 5 log bp on a 0.1 bp grid. Shared feeds can agree by construction.', 'muted small');
    const box = show(root, 'div', null, 'ch-tools');
    const controls = {};
    const search = show(box, 'input');
    search.type = 'search'; search.placeholder = 'Find a pair'; search.setAttribute('aria-label', 'Find a pair');
    search.value = current.query;
    const body = show(root, 'div', null, 'ch-body');
    const filters = { all:['All', () => true], alerts:['Flags', alertRow],
      near:['Small differences', r => r.prices === 'near'], missing:['Incomplete', r =>
        Object.values(r.members).some(v => ['missing','unverified','other_cut','rolling'].includes(v?.state))] };
    function list() {
      body.replaceChildren();
      for (const [k, b] of Object.entries(controls)) b.setAttribute('aria-pressed', String(k === current.filter));
      const query = current.query.toUpperCase().replace(/[^A-Z]/g, '');
      const shown = rows.filter(filters[current.filter][1]).filter(r => r.id.includes(query));
      if (!shown.length) { show(body, 'p', 'No pairs match this filter.', 'muted'); return; }
      const header = show(body, 'div', null, 'ch-row ch-header');
      for (const col of ['FX pair','Result', ...Object.values(names)]) show(header, 'strong', col);
      for (const r of shown) {
        const tr = show(body, 'div', null, 'ch-row');
        show(tr, 'strong', r.id.slice(0,3) + '/' + r.id.slice(3), 'ch-pair');
        const info = show(tr, 'div', null, 'ch-result');
        show(info, 'strong', flags[r.status], alertRow(r) ? 'neg' : r.status === 'match' ? 'pos' : 'warn');
        if (r.different_dates && r.status !== 'dates') show(info, 'small', 'Dates differ', 'muted');
        if (r.prices === 'near' && r.status !== 'near') show(info, 'small', 'Within 5 bp', 'muted');
        for (const [k, label] of Object.entries(names)) {
          const m = r.members[k];
          const cell = show(tr, 'div', null, 'ch-cell');
          show(cell, 'small', k === 'technicals' ? 'Tech' : label, 'ch-mobile muted');
          if (!m) { show(cell, 'span', '—', 'muted'); continue; }
          const valid = day(m.d);
          const value = show(cell, 'time', valid ? '' : '—');
          if (valid) {
            value.dateTime = value.title = m.d;
            show(value, 'span', m.d, 'ch-long');
            const compact = new Date(m.d).toLocaleDateString('en-GB', {timeZone:'UTC', day:'numeric', month:'short'});
            show(value, 'span', compact + (m.d.slice(0,4) === c.session.slice(0,4) ? '' : ' ' + m.d.slice(0,4)), 'ch-short');
          }
          const group = /^[A-E]$/.test(m.group || '') ? m.group : '';
          const state = Object.hasOwn(states,m.state) ? states[m.state] : 'Unknown';
          const wide = Array.isArray(r.wide) && r.wide.some(a => Array.isArray(a) && a.includes(k));
          show(cell, 'span', [group, state].filter(Boolean).join(' '),
            wide || ['invalid','stale'].includes(m.state) ? 'neg' : state ? 'warn' : 'ch-letter');
        }
      }
    }
    for (const [key, [label, accept]] of Object.entries(filters)) {
      const b = controls[key] = show(box, 'button', label + ' ' + rows.filter(accept).length);
      b.onclick = () => { current.filter = key; list(); };
    }
    search.oninput = () => { current.query = search.value; list(); };
    list();
    show(root, 'p', 'The check uses completed NY FX sessions and excludes noon fixes and provisional marks. A dash means the pair is outside that tab’s comparison set. The check never changes a price or starts a repair.', 'muted small');
  }
  function update(data, session) {
    last = { data, session };
    draw();
  }
  function render(el, deps) {
    current = {el, active:deps.active, query:'', filter:'all'};
    draw();
    if (timer) clearInterval(timer);
    timer = setInterval(() => {
      if (!current.active()) { clearInterval(timer); current = null; return; }
      if (summary().issue) draw();
    }, 30000);
    window.MacroDeskHealth.load();
  }
  window.MacroDeskCloseHealth = { update, render };
})();
