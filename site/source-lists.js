// The Antigravity button on YouTube, Podcast and Substack (owner's ask, 25 Dec 2026): one or two sentences for each show or
// newsletter that Antigravity's readers read, grouped by theme, the most useful for markets first. Code only builds the list.
// Grok's and Codex's lists (28 Dec 2026) carry a third part per line: the facts and views they noted on that show.
// Payload: { read, note, groups: [{ t, items: [[takeaway, [[show, title, when, url], ...], [note, ...]?], ...] }], other: [...same items], none: [[show, title, when, url], ...] }
(function () {
  const TOP = 6; // lines a theme shows before "more"
  const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
  const arr = (x) => (Array.isArray(x) ? x : []);
  const web = (u) => (/^https?:\/\/[^\s"'<>]+$/i.test(u || '') ? u : '');
  const show = ([who, title, when, url]) => {
    const name = `<b>${esc(who)}</b>${title && title !== who ? `: ${esc(title)}` : ''}`;
    return `${web(url) ? `<a href="${esc(web(url))}" target="_blank" rel="noopener noreferrer">${name}</a>` : name}${when ? ` · ${esc(when)}` : ''}`;
  };
  const SHOWS = 3; // shows named under a line before "more shows"
  const line = ([text, shows, notes]) => {
    const all = arr(shows).map(show), rest = all.slice(SHOWS);
    return `<div class="sl-item"><p>${esc(text)}</p><p class="muted small">${all.slice(0, SHOWS).join('<br>')}</p>${
      rest.length ? `<details class="muted small"><summary>${rest.length} more on this</summary>${rest.join('<br>')}</details>` : ''}${
      arr(notes).length ? `<details class="small"><summary>${arr(notes).length} noted</summary><ul>${arr(notes).map((n) => `<li>${esc(n)}</li>`).join('')}</ul></details>` : ''}</div>`;
  };
  const short = (t) => String(t || '').split(/, | and /)[0];
  const count = (items) => arr(items).reduce((a, x) => a + arr(x[1]).length, 0);
  const fold = (title, n, body) => `<details class="card tt-fold"><summary><b>${esc(title)}</b> <span class="muted small">${n}</span></summary><div class="tt-text">${body}</div></details>`;
  function html(p, uid = 'sl') {
    const groups = arr(p?.groups).filter((g) => arr(g.items).length), other = arr(p?.other), none = arr(p?.none);
    if (!groups.length && !other.length && !none.length) return '<div class="card empty">This list is empty.</div>';
    const card = (g, i) => `<section class="card tt-group" id="${esc(uid)}-${i}"><h3>${esc(g.t)} <span class="muted small">${count(g.items)}</span></h3><div class="tt-text">${
      g.items.slice(0, TOP).map(line).join('')}${g.items.length > TOP ? `<details class="sl-more"><summary>${g.items.length - TOP} more</summary>${g.items.slice(TOP).map(line).join('')}</details>` : ''}</div></section>`;
    return `<div class="sl"><p class="muted small" data-about>${esc(p.note || '')}</p>
      ${groups.length > 1 ? `<nav class="tt-jump" aria-label="Jump to a theme">${groups.map((g, i) => `<button type="button" class="pill" data-gt-jump="${esc(uid)}-${i}">${esc(short(g.t))} <b>${count(g.items)}</b></button>`).join('')}</nav>` : ''}
      ${groups.map(card).join('')}
      ${other.length ? fold('Not about markets', count(other), other.map(line).join('')) : ''}
      ${none.length ? fold('Read, no summary: title only', none.length, none.map((x) => `<p class="small">${show(x)}</p>`).join('')) : ''}</div>`;
  }
  window.MacroDeskSourceLists = { html };
})();
