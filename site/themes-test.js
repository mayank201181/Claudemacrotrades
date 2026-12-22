// Themes test (22 Dec 2026, owner's ask): one page, every item of the day, newest first, each with its own Sources button.
// A trial of the new Themes layout for his feedback. Owner sign-in only, never on a share link. Every word on the page comes
// from dash.themes_test through dash_themes_test() (migration 053); nothing from it is ever committed to this public repo.
// Payload: { date, title, basis, evening: { asof, levels: [[name, level, change]] }, next48: [{ day, rows: [[time, text]] }],
//   check: { note, groups: [{ h, rows: [[market, move, times normal, note]] }] }, groups: [{ id, label, sub, items }], key }
// Item: { n, was, g: first line, b: body, day, age, why, mv: [text], att: [{ go: tab, t }], late, src: [{ k, who, t, u }], fresh, priced }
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
  const KINDS = ['Podcast', 'YouTube', 'Substack', 'Grok', 'News', 'Papers', 'Market data', 'Calendar'];

  function countKinds(src) {
    const c = new Map(); for (const s of src) c.set(s.k, (c.get(s.k) || 0) + 1);
    const rank = (k) => (KINDS.includes(k) ? KINDS.indexOf(k) : KINDS.length);
    return [...c].sort((a, b) => rank(a[0]) - rank(b[0]));
  }
  function sources(it) {
    const src = arr(it.src), kinds = countKinds(src);
    if (!src.length && !it.fresh && !it.priced) return '';
    const one = (s) => `<li>${web(s.u) ? `<a href="${esc(web(s.u))}" target="_blank" rel="noopener noreferrer"><b>${esc(s.who)}</b></a>` : `<b>${esc(s.who)}</b>`}: ${text(s.t)}</li>`;
    return `<details class="tt-src"><summary><span class="tt-btn">Sources${src.length ? ` (${src.length})` : ''}</span> <span class="muted small">${kinds.map(([k, c]) => `${esc(k)}${c > 1 ? ` ${c}` : ''}`).join(' · ')}</span></summary>
      <div class="rich">${kinds.map(([k]) => `<h4>${esc(k)}</h4><ul>${src.filter((s) => s.k === k).map(one).join('')}</ul>`).join('')}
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
  // The whole page for one day. Pure: the tests call it with made-up rows.
  function html(p) {
    const groups = arr(p?.groups).filter((g) => arr(g.items).length);
    if (!groups.length) return '<div class="card empty">No test page yet.</div>';
    const total = groups.reduce((a, g) => a + g.items.length, 0);
    return `<div class="tt-head"><h2 class="sec">${esc(p.title)} <button type="button" id="ttAll" class="ghost linkbtn">Open all sources</button></h2>
      <p class="muted small">${text(p.basis)}</p>
      <nav class="tt-jump" aria-label="Jump to a group">${groups.map((g) => `<a href="#tt-g-${esc(g.id)}" class="pill">${esc(g.short || g.label)} <b>${g.items.length}</b></a>`).join('')}<span class="muted small">${total} items</span></nav></div>
      ${evening(p.evening)}${next48(p.next48)}${check(p.check)}
      ${groups.map((g) => `<section class="card tt-group" id="tt-g-${esc(g.id)}"><h3>${esc(g.label)} <span class="muted small">${g.items.length}</span></h3>${g.sub ? `<p class="muted small">${esc(g.sub)}</p>` : ''}${g.items.map(item).join('')}</section>`).join('')}
      ${p.key ? `<section class="card tt-group"><h3>Key data</h3><p class="small">${text(p.key)}</p></section>` : ''}`;
  }

  let day = null, back = 0;
  async function render(host, { rpc, active, go }) {
    const live = () => !active || active();
    if (!host.querySelector('.tt-head')) host.innerHTML = '<div class="card empty">Loading…</div>';
    let days;
    try { days = arr(await rpc('dash_themes_test')); } catch {
      if (live()) host.innerHTML = '<div class="card empty" role="alert">Could not load the test page. Open the tab again to retry.</div>';
      return;
    }
    if (!live()) return;
    const p = days.find((x) => x.d === day) || days[0];
    host.innerHTML = (days.length > 1 ? `<div class="toolbar"><select id="ttDay" aria-label="Day">${days.map((x) => `<option value="${esc(x.d)}"${x === p ? ' selected' : ''}>${esc(x.d)}</option>`).join('')}</select></div>` : '') + html(p);
    const sel = host.querySelector('#ttDay');
    if (sel) sel.onchange = () => { day = sel.value; back = 0; render(host, { rpc, active, go }); };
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
    if (back) { const y = back; back = 0; window.scrollTo?.(0, y); }
  }
  window.MacroDeskThemesTest = { html, render, text };
})();
