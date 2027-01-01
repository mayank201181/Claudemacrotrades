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
  // Every show Codex read for the day (owner's yes, 1 Jan 2027, 14:01 SGT): each once, with its own summary and link.
  // Payload: { shows: [[name, title, when, url, [summary of each part, ...], 1 if about markets, topics], ...], groups: [] }
  const FIRST = 40, PARTS = 2; // shows before "more shows", parts of a long show before "more of this show"
  const NOTE = "Codex's own summaries, one for every show it read. Opus has not checked them against the transcripts.";
  const entry = ([who, title, when, url, text, , topics]) => `<div class="sl-item" data-t="${esc(topics)}"><p class="small">${show([who, title, when, url])}</p>${arr(text).slice(0, PARTS).map((t) => `<p>${esc(t)}</p>`).join('')
    || '<p class="muted small">No summary.</p>'}${arr(text).length > PARTS ? `<details class="small"><summary>More of this show</summary>${arr(text).slice(PARTS).map((t) => `<p>${esc(t)}</p>`).join('')}</details>` : ''}</div>`;
  function shows(p) {
    const part = (name, list) => (list.length ? `<section data-part><h3>${name} <span class="muted small">${list.length}</span></h3>${list.slice(0, FIRST).map(entry).join('')}${
      list.length > FIRST ? `<details class="sl-more"><summary>${list.length - FIRST} more shows</summary>${list.slice(FIRST).map(entry).join('')}</details>` : ''}</section>` : '');
    return `<div class="sl sl-shows tt-text"><p class="note">${esc(NOTE)}</p><p class="sl-find"><input type="search" aria-label="Search all shows" placeholder="Search ${p.shows.length} shows: guest, channel, topic" autocomplete="off" spellcheck="false"><span class="muted small" role="status"></span></p>
      ${part('About markets', p.shows.filter((x) => x[5]))}${part('Not about markets', p.shows.filter((x) => !x[5]))}</div>`;
  }
  // The search box: every word must start a word of the show's name, title, summary or topics.
  function wire(root) {
    const box = root?.querySelector('.sl-shows'), input = box?.querySelector('input'); if (!input) return;
    const plain = (s) => s.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase().replace(/(?<=[a-z])[/’'](?=[a-z])/g, '').replace(/[^\p{L}\p{N}%&$.]+/gu, ' ');
    const rows = [...box.querySelectorAll('.sl-item')].map((el) => [el, ` ${plain(`${el.textContent} ${el.dataset.t}`)}`]), more = [...box.querySelectorAll('.sl-more')];
    input.oninput = () => {
      const words = plain(input.value).trim().split(' ').filter(Boolean); let n = 0;
      for (const [el, t] of rows) { const hit = words.every((w) => t.includes(` ${w}`)); el.hidden = !hit; if (hit) n++; }
      for (const d of more) { d.open = !!words.length; d.querySelector(':scope > summary').hidden = !!words.length; }
      for (const d of box.querySelectorAll('.sl-item details')) d.open = !!words.length; // the words may stand in a later part
      for (const s of box.querySelectorAll('[data-part]')) { const k = s.querySelectorAll('.sl-item:not([hidden])').length; s.hidden = !k; s.querySelector('h3 span').textContent = k; }
      box.querySelector('[role=status]').textContent = words.length ? n ? `${n} show${n > 1 ? 's' : ''}` : 'No show found' : '';
    };
  }
  function html(p, uid = 'sl') {
    if (arr(p?.shows).length) return shows(p);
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
  window.MacroDeskSourceLists = { html, wire };
})();
