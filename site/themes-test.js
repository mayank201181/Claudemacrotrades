// Themes test (22 Dec 2026, owner's ask): one page, every item of the day, newest first, each with its own Sources button.
// A trial of the new Themes layout for his feedback. Owner sign-in only, never on a share link. Every word on the page comes
// from dash.themes_test through dash_themes_test() (migrations 053, 054); nothing from it is ever committed to this public repo.
// One row per day and model: 'fable' and 'opus' are pages, 'compare' lists the day's stories with what each version had.
// Payload: { date, title, basis, evening: { asof, levels: [[name, level, change]] }, next48: [{ day, rows: [[time, text]] }],
//   check: { note, groups: [{ h, rows: [[market, move, times normal, note]] }] }, groups: [{ id, label, sub, items }], key,
//   cov: [{ s: source, given, full, skim, finds, items, note }], left: [{ t, who, why, topic, u }] }
// Item: { n, was, g: first line, b: body, day, age, why, mv: [text], att: [{ go: tab, t }], late, src: [{ k, who, t, u }], more, fresh, priced }
// Compare payload: { title, basis, note, versions: [{ id, name, note, page: 'fable' | 'opus' }],
//   tables: [{ h, note, head: [text], rows: [[text]] }], groups: [{ h, sub, rows: [{ s: story, big, note,
//   have: { [version id]: its place there, '' missed, 'left out' read but not shown, 'later' not out yet } }] }] }
(function () {
  const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const arr = (x) => (Array.isArray(x) ? x : []);
  // Plain text with [label](https://...) links; any other markup in the text shows as typed.
  const LINK = /\[([^[\]]+)\]\((https?:\/\/[^)\s]+)\)/g;
  function text(s) {
    const t = String(s ?? ''); let out = '', at = 0;
    for (const m of t.matchAll(LINK)) {
      out += esc(t.slice(at, m.index)) + `<a href="${esc(m[2])}" target="_blank" rel="noopener noreferrer">${esc(m[1])}</a>`;
      at = m.index + m[0].length;
    }
    return out + esc(t.slice(at));
  }
  const web = (u) => (/^https?:\/\//i.test(String(u ?? '')) ? String(u) : null);
  // Tabs an Attention tag may open. Anything else shows as plain text.
  const GO = ['attention', 'technicals', 'trend', 'hybrid', 'vol', 'positioning', 'cftc', 'analogs', 'drivers', 'seasonality'];
  const KINDS = ['Podcast', 'YouTube', 'Substack', 'Grok', 'News', 'Papers', 'Research', 'Market data', 'Calendar'];
  const MODELS = [['fable', 'Fable 5.2'], ['opus', 'Opus 5.6'], ['compare', 'What each version had']];

  function countKinds(src) {
    const c = new Map(); for (const s of src) c.set(s.k, (c.get(s.k) || 0) + 1);
    const rank = (k) => (KINDS.includes(k) ? KINDS.indexOf(k) : KINDS.length);
    return [...c].sort((a, b) => rank(a[0]) - rank(b[0]));
  }
  function sources(it) {
    const src = arr(it.src), kinds = countKinds(src);
    if (!src.length && !it.more && !it.fresh && !it.priced) return '';
    const one = (s) => `<li>${web(s.u) ? `<a href="${esc(web(s.u))}" target="_blank" rel="noopener noreferrer"><b>${esc(s.who)}</b></a>` : `<b>${esc(s.who)}</b>`}: ${text(s.t)}</li>`;
    return `<details class="tt-src"><summary><span class="tt-btn">${it.more ? (src.length ? 'More, and sources' : 'More') : 'Sources'}${src.length ? ` (${src.length})` : ''}</span> <span class="muted small">${kinds.map(([k, c]) => `${esc(k)}${c > 1 ? ` ${c}` : ''}`).join(' · ')}</span></summary>
      <div class="rich">${it.more ? `<p>${text(it.more)}</p>` : ''}${kinds.map(([k]) => `<h4>${esc(k)}</h4><ul>${src.filter((s) => s.k === k).map(one).join('')}</ul>`).join('')}
      ${it.fresh ? `<h4>New against repeated</h4><p>${text(it.fresh)}</p>` : ''}
      ${it.priced ? `<h4>Priced and positioned</h4><p>${text(it.priced)}</p>` : ''}
      ${it.was ? `<p class="muted small">Item ${esc(it.was)} in this morning's edition.</p>` : ''}</div></details>`;
  }
  function item(it) {
    const tags = arr(it.mv).map((t) => `<span class="pill tt-mv">${esc(t)}</span>`)
      .concat(arr(it.att).map((a) => (GO.includes(a.go) ? `<button type="button" class="pill tt-att" data-go="${esc(a.go)}" title="Open the ${esc(a.go)} tab">Attention: ${esc(a.t)}</button>` : `<span class="pill tt-att">Attention: ${esc(a.t)}</span>`)));
    return `<article class="tt-item" id="tt-${esc(it.n)}">
      <p class="tt-text"><span class="tt-n">${esc(it.n)}</span> <b>${esc(it.g)}</b> ${text(it.b)}</p>
      <p class="tt-meta small"><span class="pill tt-day${it.day === 'New' ? ' tt-new' : ''}">${esc(it.day)}</span> <span>${esc(it.why)}</span>${it.age ? ` <span class="muted">· ${esc(it.age)}</span>` : ''}</p>
      ${it.late ? `<p class="tt-late"><b>Since the morning:</b> ${text(it.late)}</p>` : ''}
      ${tags.length ? `<div class="tt-tags">${tags.join('')}</div>` : ''}${sources(it)}</article>`;
  }
  const fold = (id, title, sub, body) => `<details class="card tt-fold" id="tt-${id}"><summary><b>${esc(title)}</b> <span class="muted small">${esc(sub || '')}</span></summary>${body}</details>`;
  function evening(e) {
    if (!e) return '';
    return fold('evening', 'Since the morning edition', e.asof, `<div class="tt-levels">${arr(e.levels).map(([nm, px, ch]) =>
      `<span><b>${esc(nm)}</b> ${esc(px)} <span class="${/^[-−]/.test(ch) ? 'neg' : /^\+/.test(ch) ? 'pos' : 'muted'}">${esc(ch)}</span></span>`).join('')}</div>${e.note ? `<p class="muted small">${text(e.note)}</p>` : ''}`);
  }
  function next48(days) {
    if (!arr(days).length) return '';
    return fold('next48', 'Next 48 hours', 'Singapore time', `<div class="tablewrap"><table class="tt-table">${days.map((d) =>
      `<tr><th colspan="2">${esc(d.day)}</th></tr>${arr(d.rows).map(([t, x]) => `<tr><td class="tt-time">${esc(t)}</td><td>${text(x)}</td></tr>`).join('')}`).join('')}</table></div>`);
  }
  function check(c) {
    if (!c) return '';
    return fold('check', 'Market check', c.sub, `${c.note ? `<p class="small">${text(c.note)}</p>` : ''}<div class="tablewrap"><table class="tt-table"><thead><tr><th>Market</th><th>Move</th><th>Against a normal day</th><th>In today's items</th></tr></thead><tbody>${arr(c.groups).map((g) =>
      `<tr><th colspan="4">${esc(g.h)}</th></tr>${arr(g.rows).map((r) => `<tr>${[0, 1, 2, 3].map((i) => `<td>${text(r[i])}</td>`).join('')}</tr>`).join('')}`).join('')}</tbody></table></div>`);
  }
  // What was read: every source the run was given, how much of it was read to the end, and what came out of it.
  function coverage(cov) {
    const rows = arr(cov); if (!rows.length) return '';
    const sum = (k) => rows.reduce((a, r) => a + (Number(r[k]) || 0), 0), num = (x) => Number(x || 0).toLocaleString('en-US');
    const cells = (f) => ['given', 'full', 'skim', 'finds', 'items'].map((k) => `<td class="num">${f(k)}</td>`).join('');
    return fold('cov', 'What was read', `${num(sum('given'))} sources, ${num(sum('full'))} read to the end, ${num(sum('finds'))} finds`, `<div class="tablewrap"><table class="tt-table tt-cov"><thead><tr><th>Source</th><th class="num">Given</th><th class="num">Read in full</th><th class="num">Looked at</th><th class="num">Finds</th><th class="num">In items</th></tr></thead><tbody>${rows.map((r) =>
      `<tr><td>${esc(r.s)}${r.note ? `<div class="muted small">${text(r.note)}</div>` : ''}</td>${cells((k) => num(r[k]))}</tr>`).join('')}</tbody></table></div>`);
  }
  // Everything of weight that did not become an item, with the reason, so a wrong cut can be seen.
  function leftOut(left) {
    const rows = arr(left); if (!rows.length) return '';
    const topics = [...new Set(rows.map((r) => r.topic || 'Other'))];
    return fold('left', 'Seen but left out', `${rows.length}, each with the reason`, `<div class="small">${topics.map((t) => `<h4>${esc(t)}</h4><ul>${rows.filter((r) => (r.topic || 'Other') === t).map((r) =>
      `<li>${text(r.t)} <span class="muted small">${web(r.u) ? `<a href="${esc(web(r.u))}" target="_blank" rel="noopener noreferrer">${esc(r.who)}</a>` : esc(r.who)}. Left out: ${esc(r.why)}</span></li>`).join('')}</ul>`).join('')}</div>`);
  }
  // The day's stories against the four versions. A place in a new-format page is a button that opens that item.
  function compare(p, only) {
    const vs = arr(p.versions), rows = arr(p.groups).flatMap((g) => arr(g.rows));
    if (!vs.length || !rows.length) return '<div class="card empty">No comparison yet.</div>';
    const at = (r, v) => String(r.have?.[v.id] ?? ''), lacks = (r, v) => ['', 'left out'].includes(at(r, v)), missed = (r) => vs.some((v) => lacks(r, v));
    const count = (v, big) => { const due = rows.filter((r) => (!big || r.big) && at(r, v) !== 'later'); return `${due.filter((r) => !lacks(r, v)).length} of ${due.length}`; };
    const cell = (r, v) => { const x = at(r, v); if (!x) return '<td class="tt-had neg">missed</td>'; if (x === 'later' || x === 'left out') return `<td class="tt-had muted">${x}</td>`;
      return `<td class="tt-had">${v.page && /^\d+$/.test(x) ? `<button type="button" class="linkbtn" data-tt-item="${esc(v.page)}:${esc(x)}" title="Open item ${esc(x)}">${esc(x)}</button>` : esc(x)}</td>`; };
    const groups = arr(p.groups).map((g) => ({ ...g, rows: arr(g.rows).filter((r) => !only || missed(r)) })).filter((g) => g.rows.length);
    const grid = (t) => `<section class="card tt-group"><h3>${esc(t.h)}</h3>${t.note ? `<p class="muted small">${text(t.note)}</p>` : ''}<div class="tablewrap"><table class="tt-table tt-cov"><thead><tr>${arr(t.head).map((x, i) => `<th${i ? ' class="num"' : ''}>${esc(x)}</th>`).join('')}</tr></thead><tbody>${arr(t.rows).map((r) =>
      `<tr>${arr(r).map((x, i) => `<td${i ? ' class="num"' : ''}>${text(x)}</td>`).join('')}</tr>`).join('')}</tbody></table></div></section>`;
    return `<div class="tt-head"><h2 class="sec">${esc(p.title)}</h2><p class="muted small">${text(p.basis)}</p></div>
      <section class="card tt-group"><div class="tablewrap"><table class="tt-table tt-sum"><thead><tr><th>Version</th><th class="num">Stories it had</th><th class="num">Big ones</th></tr></thead><tbody>${vs.map((v) =>
        `<tr><td><b>${esc(v.name)}</b>${v.note ? `<div class="muted small">${text(v.note)}</div>` : ''}</td><td class="num">${count(v)}</td><td class="num">${count(v, true)}</td></tr>`).join('')}</tbody></table></div>${p.note ? `<p class="small">${text(p.note)}</p>` : ''}
      <p><button type="button" id="ttOnly" class="ghost small" aria-pressed="${!!only}">${only ? 'Show every story' : 'Show only stories that somebody missed'}</button></p></section>
      ${arr(p.tables).map(grid).join('')}
      ${groups.map((g) => `<section class="card tt-group"><h3>${esc(g.h)} <span class="muted small">${g.rows.length}</span></h3>${g.sub ? `<p class="muted small">${text(g.sub)}</p>` : ''}<div class="tablewrap"><table class="tt-table tt-cmp"><thead><tr><th>Story</th>${vs.map((v) => `<th>${esc(v.name)}</th>`).join('')}</tr></thead><tbody>${g.rows.map((r) =>
        `<tr><td>${r.big ? `<b>${text(r.s)}</b>` : text(r.s)}${r.note ? `<div class="muted small">${text(r.note)}</div>` : ''}</td>${vs.map((v) => cell(r, v)).join('')}</tr>`).join('')}</tbody></table></div></section>`).join('')}`;
  }
  // The whole page for one day. Pure: the tests call it with made-up rows.
  function html(p, only) {
    if (p?.model === 'compare') return compare(p, only);
    const groups = arr(p?.groups).filter((g) => arr(g.items).length);
    if (!groups.length) return '<div class="card empty">No test page yet.</div>';
    const total = groups.reduce((a, g) => a + g.items.length, 0);
    return `<div class="tt-head"><h2 class="sec">${esc(p.title)} <button type="button" id="ttAll" class="ghost linkbtn">Open all sources</button></h2>
      <p class="muted small">${text(p.basis)}</p>
      <nav class="tt-jump" aria-label="Jump to a group">${groups.map((g) => `<a href="#tt-g-${esc(g.id)}" class="pill">${esc(g.short || g.label)} <b>${g.items.length}</b></a>`).join('')}<span class="muted small">${total} items</span></nav></div>
      ${evening(p.evening)}${next48(p.next48)}${check(p.check)}${coverage(p.cov)}
      ${groups.map((g) => `<section class="card tt-group" id="tt-g-${esc(g.id)}"><h3>${esc(g.label)} <span class="muted small">${g.items.length}</span></h3>${g.sub ? `<p class="muted small">${esc(g.sub)}</p>` : ''}${g.items.map(item).join('')}</section>`).join('')}
      ${p.key ? `<section class="card tt-group"><h3>Key data</h3><p class="small">${text(p.key)}</p></section>` : ''}
      ${leftOut(p.left)}`;
  }

  let day = null, model = null, back = 0, only = false, jump = null;
  async function render(host, { rpc, active, go }) {
    const live = () => !active || active();
    if (!host.querySelector('.tt-head')) host.innerHTML = '<div class="card empty">Loading…</div>';
    let days;
    try { days = arr(await rpc('dash_themes_test')); } catch {
      if (live()) host.innerHTML = '<div class="card empty" role="alert">Could not load the test page. Open the tab again to retry.</div>';
      return;
    }
    if (!live()) return;
    const again = () => render(host, { rpc: async () => days, active, go }), of = (x) => x.model || 'opus';
    const dates = [...new Set(days.map((x) => x.d))], d = dates.includes(day) ? day : dates[0];
    const here = MODELS.filter(([m]) => days.some((x) => x.d === d && of(x) === m)), m = here.some(([x]) => x === model) ? model : here[0]?.[0];
    const p = days.find((x) => x.d === d && of(x) === m);
    const bar = (dates.length > 1 ? `<select id="ttDay" aria-label="Day">${dates.map((x) => `<option value="${esc(x)}"${x === d ? ' selected' : ''}>${esc(x)}</option>`).join('')}</select>` : '')
      + (here.length > 1 ? `<div class="seg tt-models" role="group" aria-label="Version">${here.map(([x, nm]) => `<button type="button" data-tt-model="${x}" class="${x === m ? 'active' : ''}" aria-pressed="${x === m}">${esc(nm)}</button>`).join('')}</div>` : '');
    host.innerHTML = (bar ? `<div class="toolbar">${bar}</div>` : '') + html(p, only);
    const sel = host.querySelector('#ttDay');
    if (sel) sel.onchange = () => { day = sel.value; back = 0; again(); };
    host.querySelectorAll('[data-tt-model]').forEach((b) => { b.onclick = () => { model = b.dataset.ttModel; back = 0; again(); }; });
    host.querySelectorAll('[data-tt-item]').forEach((b) => { b.onclick = () => { [model, jump] = b.dataset.ttItem.split(':'); back = 0; again(); }; });
    const miss = host.querySelector('#ttOnly');
    if (miss) miss.onclick = () => { only = !only; back = window.scrollY; again(); };
    const all = host.querySelector('#ttAll');
    if (all) all.onclick = () => {
      const open = all.textContent.startsWith('Open');
      host.querySelectorAll('.tt-src').forEach((x) => { x.open = open; });
      all.textContent = open ? 'Close all sources' : 'Open all sources';
    };
    // The app keeps its own address, so a jump scrolls instead of changing the page's hash.
    host.querySelectorAll('.tt-jump a').forEach((a) => { a.onclick = (e) => { e.preventDefault(); host.querySelector(a.getAttribute('href'))?.scrollIntoView({ behavior: 'smooth', block: 'start' }); }; });
    // An Attention tag opens its tab; coming back returns to the same place on the page.
    host.querySelectorAll('[data-go]').forEach((b) => { b.onclick = () => { back = window.scrollY; go?.(b.dataset.go); }; });
    if (jump) { const x = host.querySelector(`#tt-${jump}`); jump = null; x?.scrollIntoView?.({ block: 'start' }); }
    if (back) { const y = back; back = 0; window.scrollTo?.(0, y); }
  }
  window.MacroDeskThemesTest = { html, render, text };
})();
