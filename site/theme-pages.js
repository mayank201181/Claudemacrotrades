// New-format Themes pages (22 Dec 2026, owner's ask; in the Fable and Opus buttons on Themes since 23 Dec 2026): one page,
// every item of the day, newest first, each with its own Sources button. Owner sign-in only, never on a share link. Every word
// comes from the database through dash_theme_page() (migrations 055 and 056); nothing from it is ever committed to this public repo.
// Payload: { date, title, basis, evening: { asof, levels: [[name, level, change]] }, next48: [{ day, rows: [[time, text]] }],
//   check: { note, groups: [{ h, rows: [[market, move, times normal, note]] }] }, groups: [{ id, label, sub, items }], key,
//   cov: [{ s: source, given, full, skim, finds, items, note }], left: [{ t, who, why, topic, u }] }
// Item: { n, was, g: first line, b: body, day, age, why, mv: [text], att: [{ go: tab, t, row: the Attention row behind it }], late, src: [{ k, who, t, u }], more, fresh, priced }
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
  // Which end of its own history a Technicals reading sits at, with the date of the bar. A reading can be at its high while
  // the market is near its low (a bounce in a long fall), so the 52-week place is printed when the two disagree.
  const dayMon = (d) => new Date(`${d}T00:00:00Z`).toLocaleDateString('en-GB', { day: 'numeric', month: 'short', timeZone: 'UTC' });
  function side(row) {
    const s = row?.tab === 'technicals' ? window.MacroDeskAttention?.side?.(row) : 0;
    if (!s || !/^\d{4}-\d\d-\d\d$/.test(row.obs_date)) return '';
    const pct = row.place?.pct, odd = Number.isFinite(pct) && (s > 0 ? pct <= 20 : pct >= 80);
    return ` <b class="${s > 0 ? 'att-high' : 'att-low'}">${s > 0 ? '▲ HIGH' : '▼ LOW'} side</b> <span class="muted">${row.x?.frame === 'W' ? 'week to ' : ''}${esc(dayMon(row.obs_date))}${
      odd ? `, price at ${Math.round(pct)}% of its 52-week range` : ''}</span>`;
  }
  const plain = (s) => (window.MacroDeskThemes ? window.MacroDeskThemes.plain(s) : s);
  function item(it) {
    const tags = arr(it.mv).map((t) => `<span class="pill tt-mv">${esc(t)}</span>`)
      .concat(arr(it.att).map((a, i) => (GO.includes(a.go) ? `<button type="button" class="pill tt-att" data-go="${esc(a.go)}"${a.row ? ` data-at="${esc(it.n)}/${i}"` : ''} title="Open ${a.row ? `${esc(a.row.id)} in ` : ''}the ${esc(a.go)} tab">Attention: ${esc(a.t)}${side(a.row)}</button>` : `<span class="pill tt-att">Attention: ${esc(a.t)}${side(a.row)}</span>`)));
    return `<article class="tt-item" id="tt-${esc(it.n)}">
      <p class="tt-text"><span class="tt-n">${esc(it.n)}</span> <b>${esc(it.g)}</b> ${text(it.b)}</p>
      <p class="tt-meta small"><span class="pill tt-day${it.day === 'New' ? ' tt-new' : ''}">${esc(it.day)}</span> <span>${esc(plain(it.why))}</span>${it.age ? ` <span class="muted">${plain(it.why) ? '· ' : ''}${esc(it.age)}</span>` : ''}</p>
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
  // The whole page for one day. Pure: the tests call it with made-up rows.
  let rows = new Map();
  function html(p) {
    const groups = arr(p?.groups).filter((g) => arr(g.items).length);
    if (!groups.length) return '<div class="card empty">This page has no items.</div>';
    rows = new Map(groups.flatMap((g) => g.items.flatMap((it) => arr(it.att).map((a, i) => [`${it.n}/${i}`, a.row]))));
    const V = window.MacroDeskThemes, count = (gs) => gs.reduce((a, g) => a + g.items.length, 0);
    const jump = (gs) => `<nav class="tt-jump" aria-label="Jump to a group">${gs.map((g) => `<a href="#tt-g-${esc(g.id)}" class="pill">${esc(V ? V.name(g.short || g.label) : g.short || g.label)} <b>${g.items.length}</b></a>`).join('')}<span class="muted small">${count(gs)} items</span></nav>`;
    const cards = (gs, tab) => gs.map((g, i) => `<section class="card tt-group" id="tt-g-${esc(g.id)}">${V?.bare(tab, i) ? '' : `<h3>${esc(V ? V.name(g.label) : g.label)} <span class="muted small">${g.items.length}</span></h3>`}${g.sub ? `<p class="muted small">${esc(g.sub)}</p>` : ''}${g.items.map(item).join('')}</section>`).join('');
    const top = `${evening(p.evening)}${next48(p.next48)}${check(p.check)}${coverage(p.cov)}`, key = p.key ? `<section class="card tt-group"><h3>Key data</h3><p class="small">${text(p.key)}</p></section>` : '';
    const tabs = V?.ages(groups), head = `<h2 class="sec">${esc(p.title)} <button type="button" id="ttAll" class="ghost linkbtn">Open all sources</button></h2>
      <p class="muted small">${text(p.basis)}</p>`;
    if (!tabs) return `<div class="tt-head">${head}${jump(groups)}</div>${top}${cards(groups)}${key}${leftOut(p.left)}`;
    // What is not a theme opens with "Notes & data".
    return `<div class="tt-head" data-about>${head}${top}${key}</div>
      ${V.parts(`${p.model || ''}/${p.d || p.date || ''}/${p.effort || ''}`, tabs.map((t) => ({ id: t.id, name: t.name, n: count(t.groups), html: `${t.id === 'misc' && t.groups.length > 1 ? jump(t.groups) : ''}${cards(t.groups, t)}${t.id === 'misc' ? leftOut(p.left) : ''}` })))}`;
  }

  // The page's own buttons. go(tab, row) opens another tab of the app, at the market of that Attention row.
  function bind(host, go) {
    const all = host.querySelector('#ttAll');
    if (all) all.onclick = () => {
      const open = all.textContent.startsWith('Open');
      host.querySelectorAll('.tt-src').forEach((x) => { x.open = open; });
      all.textContent = open ? 'Close all sources' : 'Open all sources';
    };
    // The app keeps its own address, so a jump scrolls instead of changing the page's hash.
    host.querySelectorAll('.tt-jump a').forEach((a) => { a.onclick = (e) => { e.preventDefault(); host.querySelector(a.getAttribute('href'))?.scrollIntoView({ behavior: 'smooth', block: 'start' }); }; });
    host.querySelectorAll('[data-go]').forEach((b) => { b.onclick = () => go?.(b.dataset.go, rows.get(b.dataset.at)); });
  }
  // The same page for search, without touching the Attention rows of the page on screen.
  const peek = (p) => { const was = rows; try { return html(p); } finally { rows = was; } };
  window.MacroDeskThemePages = { html, bind, text, peek };
})();
