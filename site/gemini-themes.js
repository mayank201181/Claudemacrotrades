// Gemini's Takeaways on Themes from 23 Dec 2026 (owner's ask, 22 Dec): one straight page, every theme once, grouped by the
// age of the news, text open. The edition's section 3 carries the group headings NEW / SECOND DAY / THIRD TO FIFTH DAY /
// RUNNING LONGER and a headline "THEME <n>: ..." per theme. An edition without them (every one before 23 Dec) returns null,
// and app.js draws it the way it always has. The text comes from dash.feeds, cleaned at ingest.
// From 25 Dec 2026 the email itself starts with that page, in the same order for every edition ("Themes of the day", <h3>
// groups with a count, items numbered through as <p><b>12. headline</b> text<br>small line</p>), and carries the trade book,
// the closes and the questions under it: pageOf() reads that one.
(function () {
  const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const flat = (n) => (n?.textContent || '').replace(/\s+/g, ' ').trim();
  const BLOCK = /^(P|DIV|H[1-6]|LI|UL|OL|TABLE|TBODY|TR|TD|TH|SECTION|ARTICLE|BLOCKQUOTE|HR|PRE)$/;
  const GROUPS = [
    { id: 'new', label: 'New (last 24 hours)', short: 'New', re: /^NEW\b/i },
    { id: 'second', label: 'Second day', short: 'Second day', re: /^SECOND DAY\b/i },
    { id: 'third', label: 'Third to fifth day', short: 'Third to fifth day', re: /^THIRD\b.{1,4}\bFIFTH DAYS?\b/i },
    { id: 'running', label: 'Running longer', short: 'Running longer', re: /^RUNNING LONGER\b/i },
  ];
  // What may follow a group's name on its heading line: a bracket, a count, punctuation. Anything else is a sentence.
  const AFTER = /^\s*(?:\([^)]*\))?[\s:·|,—–-]*(?:\(?\d{1,3}\)?)?\s*(?:themes?|items?|stories)?[\s.:)]*$/i;
  const THEME = /^THEME\s*(\d{1,3})(?!\d)\s*[:.)—–-]*\s*/i;
  const TAIL = /^(?:MOVED WITHOUT A CLEAR REASON|ASIA RADAR|ALSO NOTED|WHAT WAS READ)\b/i;
  const TITLE_MAX = 400;

  const blank = (n) => n.nodeType === 8 || (n.nodeType === 3 && !n.nodeValue.trim());
  // Nothing before (side 'previousSibling') or after ('nextSibling') the element on its own line.
  function lineEdge(e, box, side) {
    for (let n = e; n && n !== box; n = n.parentElement) {
      if (BLOCK.test(n.nodeName)) return true;
      let s = n[side];
      while (s && blank(s)) s = s[side];
      if (s) return s.nodeName === 'BR' || BLOCK.test(s.nodeName);
    }
    return true;
  }
  // The headings of the section in reading order. Innermost element wins, so a wrapper never counts twice.
  function marks(box) {
    const out = [], all = [...box.querySelectorAll('*')];
    const kind = (e) => {
      const t = flat(e);
      if (!t) return null;
      const g = t.length < 80 && !e.closest('table') && !e.querySelector('table') && GROUPS.find((x) => x.re.test(t) && AFTER.test(t.replace(x.re, '')));
      if (g) return { type: 'group', g };
      if (THEME.test(t)) return { type: 'theme', n: t.match(THEME)[1], long: t.length >= TITLE_MAX };
      return TAIL.test(t) ? { type: 'tail' } : null;
    };
    const kinds = new Map(all.map((e) => [e, kind(e)]));
    for (const e of all) {
      const k = kinds.get(e);
      if (!k || !lineEdge(e, box, 'previousSibling')) continue;
      if ([...e.querySelectorAll('*')].some((c) => kinds.get(c)?.type === k.type)) continue;
      if (k.type === 'group') { if (lineEdge(e, box, 'nextSibling')) out.push({ ...k, node: e }); continue; }
      if (k.type === 'tail') { out.push({ ...k, node: e, keep: true }); continue; }
      // A paragraph that opens with "THEME n:" and has no bold headline: number it and keep its text whole.
      if (k.long) { out.push({ ...k, node: e, title: '', strip: true }); continue; }
      let node = e, title = flat(e).replace(THEME, '');
      if (!title) { // a bare "THEME n:" badge: the headline is the next bold run, or the rest of a short line
        let s = e.nextSibling;
        while (s && blank(s)) s = s.nextSibling;
        const line = e.parentElement;
        if (s && /^(B|STRONG)$/.test(s.nodeName)) { node = s; title = flat(s); }
        else if (line && line !== box && flat(line).length < TITLE_MAX) { node = line; title = flat(line).replace(THEME, ''); }
      }
      out.push({ ...k, node, title });
    }
    return out;
  }
  // Drop the empty shells a cut leaves at its edges, and the email's own colours, so the text reads in light and dark.
  function tidy(div) {
    for (const e of [...div.querySelectorAll('*')].reverse()) {
      if (!flat(e) && !/^(BR|HR|IMG|TD|TH|TR)$/.test(e.nodeName) && !e.querySelector('img,hr')) e.remove();
    }
    for (const side of ['firstChild', 'lastChild']) {
      for (let n = div; n;) {
        const c = n[side];
        if (c && (blank(c) || c.nodeName === 'BR')) { c.remove(); continue; }
        n = c && c.nodeType === 1 ? c : null;
      }
    }
    for (const e of div.querySelectorAll('[style]')) {
      const w = e.style.fontWeight;
      e.removeAttribute('style');
      if (w) e.style.fontWeight = w;
    }
    return div;
  }
  function firstText(node) {
    const w = node.ownerDocument.createTreeWalker(node, 4);
    for (let t = w.nextNode(); t; t = w.nextNode()) if (t.nodeValue.trim()) return t;
    return null;
  }
  function parse(html) {
    const box = document.createElement('div'); box.innerHTML = html || '';
    const ms = marks(box);
    if (!ms.some((m) => m.type === 'group') || !ms.some((m) => m.type === 'theme')) return null;
    const cut = (from, to) => {
      const r = document.createRange();
      if (!from) r.setStart(box, 0); else if (from.keep || from.strip) r.setStartBefore(from.node); else r.setStartAfter(from.node);
      if (to) r.setEndBefore(to.node); else r.setEnd(box, box.childNodes.length);
      const d = document.createElement('div'); d.appendChild(r.cloneContents());
      if (from?.strip) { const t = firstText(d); if (t) t.nodeValue = t.nodeValue.replace(/^\s+/, '').replace(THEME, ''); }
      return tidy(d);
    };
    const groups = [], tail = [];
    let cur = null;
    ms.forEach((m, i) => {
      const body = cut(m, ms[i + 1]);
      if (m.type === 'group') groups.push(cur = { ...m.g, sub: body, items: [] });
      else if (m.type === 'tail') tail.push(body);
      else {
        if (!cur) groups.push(cur = { id: 'other', label: 'Themes', short: 'Themes', sub: null, items: [] });
        cur.items.push({ n: m.n, title: m.title, body });
      }
    });
    const lead = cut(null, ms[0]);
    const head = [...lead.querySelectorAll('*')].find((e) => /^THEMES OF THE DAY\W*$/i.test(flat(e)));
    if (head) { head.remove(); tidy(lead); } else if (/^(?:\d\.\s*)?THEMES(?: OF THE DAY)?\W*$/i.test(flat(lead))) lead.textContent = '';
    return { lead, groups: groups.filter((g) => g.items.length || (g.sub && flat(g.sub))), tail };
  }

  const META = /^(?:why here|next|sources?|also in attention|what is new|priced)\s*:/i;
  // From 24 Dec the sources say who and what each one said, so they sit behind a button, as on the Claude pages.
  function foldSources(body) {
    const w = document.createTreeWalker(body, 4);
    let at = null, i = -1;
    for (let t = w.nextNode(); t; t = w.nextNode()) {
      const m = t.nodeValue.match(/(^|[\s·|])Sources?\s*:\s*/);
      if (m) { at = t; i = m.index; }
    }
    if (!at) return;
    let line = at.parentElement;
    while (line !== body && !BLOCK.test(line.nodeName)) line = line.parentElement;
    if (/^(TD|TH|TR|TABLE|TBODY|LI)$/.test(line.nodeName)) return;
    const r = document.createRange(); r.setStart(at, i); r.setEnd(line, line.childNodes.length);
    const rich = document.createElement('div'); rich.className = 'rich'; rich.appendChild(r.extractContents());
    const t = firstText(rich); if (t) t.nodeValue = t.nodeValue.replace(/^[\s·|]*Sources?\s*:\s*/, '');
    if (!flat(rich)) return;
    const n = rich.querySelectorAll('a[href]').length;
    const box = document.createElement('details'); box.className = 'tt-src';
    box.innerHTML = `<summary><span class="tt-btn">Sources${n ? ` (${n})` : ''}</span></summary>`;
    box.appendChild(rich);
    const left = document.createTreeWalker(line, 4);
    let end = null; for (let x = left.nextNode(); x; x = left.nextNode()) if (x.nodeValue.trim()) end = x;
    if (end) end.nodeValue = end.nodeValue.replace(/[\s·|]+$/, '');
    if (line === body) body.appendChild(box); else line.after(box);
    if (line !== body && !flat(line)) line.remove();
  }
  // The small line under a theme (why it is here, next date, sources), and a button on its Attention tag.
  function dress(body, canGo) {
    for (const e of body.querySelectorAll('p,div,span,small')) {
      if (META.test(flat(e)) && !e.querySelector('p,div')) e.classList.add('gt-meta');
    }
    foldSources(body);
    if (canGo) {
      const w = document.createTreeWalker(body, 4), hits = [];
      for (let t = w.nextNode(); t; t = w.nextNode()) if (/also in attention\b/i.test(t.nodeValue)) hits.push(t);
      for (const t of hits) {
        const m = t.nodeValue.match(/also in attention\s*:?\s*/i);
        const b = document.createElement('button');
        b.type = 'button'; b.className = 'pill tt-att'; b.dataset.gtGo = 'attention'; b.title = 'Open Attention, in the Watch tab'; b.textContent = 'Also in Attention';
        const rest = t.splitText(m.index); rest.nodeValue = ` ${rest.nodeValue.slice(m[0].length)}`;
        rest.parentNode.insertBefore(b, rest);
      }
    }
    return body.innerHTML;
  }
  function topLine(intro) {
    const box = document.createElement('div'); box.innerHTML = intro || '';
    const hit = [...box.querySelectorAll('*')].filter((e) => /^TOP LINE\b/i.test(flat(e))).pop();
    if (!hit) return tidy(box).innerHTML;
    const r = document.createRange(); r.setStartBefore(hit); r.setEnd(box, box.childNodes.length);
    const d = document.createElement('div'); d.appendChild(r.cloneContents());
    return tidy(d).innerHTML;
  }

  // --- the page layout since 25 Dec 2026 ---
  const NUM = /^\s*(\d{1,3})\.\s+/;
  const FOLDS = /^(?:NEXT 48 HOURS|MOVED AT LEAST|WHAT WAS READ)\b/i;
  // Every show, podcast and newsletter that no item used (Mayank, 25 Dec 2026): hundreds of lines, so last and closed until opened.
  const MISC = /^MISCELLANEOUS\b/i;
  const SHORT = [[/^New\b/i, 'New'], [/^Forecasts\b/i, 'Changed forecasts'], [/^Second day/i, 'Second day'], [/^Third to fifth/i, 'Third to fifth day'],
    [/^Running longer/i, 'Running longer'], [/^Other records/i, 'Records, highs and lows'], [/^Also seen/i, 'Also seen'], [/^Shown before/i, 'Shown before']];
  // One numbered paragraph: number, headline, text, and the small line, which starts at the last line break.
  function numbered(p) {
    if (!/^(P|DIV|LI)$/.test(p.nodeName) || !NUM.test(flat(p))) return null;
    const n = flat(p).match(NUM)[1], d = document.createElement('div');
    d.appendChild(p.cloneNode(true)); const t = firstText(d); t.nodeValue = t.nodeValue.replace(NUM, '');
    const line = d.firstChild, head = line.querySelector('b,strong');
    const title = head && firstText(line) && head.contains(firstText(line)) ? flat(head) : '';
    if (title) head.remove();
    const small = lastLine(line);
    return { n, title, text: tidy(line), small: tidy(small) };
  }
  function lastLine(line) {
    const brs = [...line.querySelectorAll('br')], br = brs[brs.length - 1], small = document.createElement('p');
    if (br) { const r = document.createRange(); r.setStartAfter(br); r.setEnd(line, line.childNodes.length); small.appendChild(r.extractContents()); br.remove(); }
    return small;
  }
  // Highs and lows, positioning, seasonality and trend as tables (owner's ask, 1 Jan 2027, 16:16 SGT): a tap on a market opens its card.
  // The page sends a plain table after the item: a row of headings, then for each market its row and a row of one cell, the card,
  // written like an item (text, links to charts and research, the small line with the sources last). Another table is left as it is.
  function tableOf(t) {
    if (t.nodeName !== 'TABLE') return null;
    const all = [...t.rows], head = all[0], rows = [];
    if (!head?.querySelector('th')) return null;
    for (const r of all.slice(1)) {
      if (r.cells.length > 1) rows.push({ cells: [...r.cells] });
      else if (r.cells.length && rows.length && !rows[rows.length - 1].card) rows[rows.length - 1].card = r.cells[0];
      else return null;
    }
    return rows.some((r) => r.card) ? { head: [...head.cells], rows } : null;
  }
  // Everything in a card stands open (owner's ask, 1 Jan 2027, 16:43 SGT: "The card should not contain another sources card beneath it"):
  // first what happened after the earlier cases, then the line with the sources. A first cell that is one <em> gets a blue box: odds of
  // 60% or more one way, clearly above ordinary days; the writer decides, and the card opens with the odds.
  // His ask, 1 Jan 2027, 17:54 SGT: "a tiny arrow just outside the blue box", up or down for what more often followed. It is read from the card's
  // own first words (Odds: higher / Odds: lower), so it cannot disagree with them; any other opening gives no arrow.
  const followed = (card) => (flat(card).match(/^Odds:\s*(higher|lower)\b/i) || [])[1]?.toLowerCase();
  // His ask, 1 Jan 2027, 21:18 SGT: "a small box on the bottom right corner, which can show for the recent 5 year ... with that arrow". Read the same way
  // from a bold "Last 5 years: higher" or "lower" in the card; the big box stays on the long history, and either may stand without the other.
  // His ask, 21:43 SGT: a box "on the bottom left" for a history of 30 to 35 years. "Last 33 years: lower" gives "33y" there; anything over 20 years is long.
  const spans = (card) => [...card.querySelectorAll('b,strong')].map((b) => flat(b).match(/^Last (\d\d?) years:\s*(higher|lower)\b/i)).filter((m) => m && (+m[1] === 5 || +m[1] > 20)).map((m) => [+m[1], m[2].toLowerCase()]);
  const arrow = (cls, way, title) => { const a = document.createElement('span'); a.className = `${cls} ${way === 'higher' ? 'pos' : 'neg'}`; a.textContent = way === 'higher' ? '▲' : '▼'; a.title = title; a.setAttribute('role', 'img'); a.setAttribute('aria-label', title); return a; };
  function openFoot(small) {
    const src = document.createElement('p'), after = document.createElement('div'); let to = src;
    src.className = 'nt-src'; after.className = 'nt-after';
    for (const c of [...small.childNodes]) {
      if (/^(B|STRONG)$/.test(c.nodeName)) {
        const first = /^What happened afterwards/i.test(flat(c));
        if (first || to !== src) { to = document.createElement('p'); if (first) to.className = 'nt-h'; after.appendChild(to); }
      }
      to.appendChild(c);
    }
    return `${after.firstChild ? after.outerHTML : ''}${flat(src) ? src.outerHTML : ''}`;
  }
  const inner = (cell) => { const d = document.createElement('div'); d.innerHTML = cell.innerHTML; return tidy(d); };
  function tableHtml(t, canGo) {
    const market = (cell, opens, next, small) => {
      const d = inner(cell), only = d.children.length === 1 && flat(d.firstChild) === flat(d) ? d.firstElementChild : null;
      if (only?.nodeName === 'EM') { const s = document.createElement('span'); s.className = 'nt-box'; s.append(...only.childNodes); only.replaceWith(s);
        if (next) { const w = document.createElement('span'); w.className = 'nt-odds'; s.replaceWith(w); w.append(s, arrow('nt-next', next, `More often ${next} afterwards`)); } }
      const at = d.querySelector('.nt-box') || d;
      for (const long of [true, false]) { const m = small.find(([n]) => (n > 20) === long); if (m) { const q = arrow(long ? 'nt-long' : 'nt-five', m[1], `In the last ${m[0]} years more often ${m[1]} afterwards`); q.prepend(`${m[0]}y\u00a0`); at.append(q); } }
      const b = d.querySelector('b,strong'), way = flat(b).match(/[▲▼]/)?.[0];
      if (b) { b.className = `nt-m${way ? (way === '▲' ? ' pos' : ' neg') : ''}`; if (opens) { b.setAttribute('role', 'button'); b.tabIndex = 0; b.setAttribute('aria-expanded', 'false'); } }
      return d.innerHTML;
    };
    const card = (cell) => { const text = inner(cell), small = lastLine(text); return `<div class="tt-item nt-card"><div class="tt-text">${tidy(text).innerHTML}</div>${openFoot(tidy(small))}</div>`; };
    return `<table class="nt"><thead><tr>${t.head.map((c) => `<th scope="col">${inner(c).innerHTML}</th>`).join('')}</tr></thead><tbody>${t.rows.map((r) =>
      `<tr${r.card ? ' class="nt-row"' : ''}>${r.cells.map((c, i) => `<td>${i ? inner(c).innerHTML : market(c, !!r.card, r.card && followed(r.card), r.card ? spans(r.card) : [])}</td>`).join('')}</tr>${
        r.card ? `<tr class="nt-more"><td colspan="${t.head.length}">${card(r.card)}</td></tr>` : ''}`).join('')}</tbody></table>`;
  }
  function openRow(row) {
    const on = row.classList.toggle('on');
    row.querySelector('.nt-m')?.setAttribute('aria-expanded', String(on));
  }
  // Groups of numbered items, and the parts without numbers (calendar, data, moves, what was read); null for another layout.
  function pageOf(html) {
    if (!/THEMES OF THE DAY/i.test(html || '')) return null;
    const box = document.createElement('div'); box.innerHTML = html; window.MacroDeskThemes?.unlabel(box);
    const h3 = box.querySelectorAll('h3'); if (!h3.length) return null;
    const lead = document.createElement('div'), groups = [], parts = [];
    let cur = null;
    const walk = (el) => {
      for (const c of [...el.childNodes]) {
        if (blank(c)) continue;
        if (c.nodeName === 'H3') { cur = { label: MISC.test(flat(c)) ? flat(c) : flat(c).replace(/\s*\(\d+\)$/, ''), items: [], rest: document.createElement('div') }; groups.push(cur); continue; }
        if (c.nodeType === 1 && c.querySelector('h3')) { walk(c); continue; }
        const it = cur && c.nodeType === 1 ? numbered(c) : null, last = cur?.items[cur.items.length - 1];
        const table = last && !last.table && c.nodeType === 1 ? tableOf(c) : null;
        if (it) cur.items.push(it);
        else if (table) last.table = table;
        else if (cur) cur.rest.appendChild(c.cloneNode(true));
        else if (!/^THEMES OF THE DAY\W*$/i.test(flat(c))) lead.appendChild(c.cloneNode(true));
      }
    };
    walk(box);
    if (!groups.some((g) => g.items.length)) return null;
    for (const g of groups.filter((x) => !x.items.length)) if (flat(g.rest)) parts.push({ label: g.label, body: tidy(g.rest) });
    return { lead: tidy(lead), groups: groups.filter((g) => g.items.length).map((g) => ({ ...g, rest: tidy(g.rest) })), parts };
  }
  // Every link in an entry also stands in its Sources box (Mayank, 28 Dec 2026, 14:12 SGT), whoever wrote the page.
  function linkSources(body, text) {
    let box = body.querySelector('details.tt-src');
    const has = new Set([...(box?.querySelectorAll('a[href]') || [])].map((a) => a.href));
    const more = [];
    for (const a of text.querySelectorAll('a[href]')) {
      if (has.has(a.href) || /^\s*(?:(?:Price )?Chart|Research card)\s*:/i.test(a.textContent) || !/^https?:$/.test(a.protocol)) continue;
      has.add(a.href);
      const c = a.cloneNode(false), own = a.textContent.trim(), host = a.hostname.replace(/^www\./, '');
      // The name used in the text, or the address where the text only says "chart" or "a survey".
      c.textContent = /^[^a-z]/.test(own) && own.length <= 60 && !/^chart$/i.test(own) ? own : /^(?:x|twitter)\.com$/.test(host) ? `@${a.pathname.split('/')[1]} on X` : host;
      more.push(c);
    }
    if (!more.length) return;
    if (!box) {
      box = document.createElement('details'); box.className = 'tt-src';
      box.innerHTML = '<summary><span class="tt-btn"></span></summary><div class="rich"></div>';
      body.appendChild(box);
    }
    const rich = box.querySelector('.rich'), end = rich.lastElementChild && /^(P|DIV)$/.test(rich.lastElementChild.nodeName) ? rich.lastElementChild : rich;
    for (const c of more) {
      // A name that already stands in the box without a link takes the link.
      const w = document.createTreeWalker(rich, 4), name = c.textContent; let put = false;
      for (let t = w.nextNode(); t && !put; t = w.nextNode()) {
        const i = t.parentElement.closest('a') ? -1 : `, ${t.nodeValue},`.search(new RegExp(`[,·] *${name.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')} *(?:\\(no public link(?: found)?\\) *)?[,·]`));
        if (i < 0) continue;
        const at = t.nodeValue.indexOf(name, Math.max(0, i - 2)), rest = t.splitText(at);
        rest.nodeValue = rest.nodeValue.slice(name.length).replace(/^ *\(no public link(?: found)?\)/, '');
        rest.before(c); put = true;
      }
      if (!put) { if (flat(end)) end.append(', '); end.append(c); }
    }
    box.querySelector('.tt-btn').textContent = `Sources (${rich.querySelectorAll('a[href]').length})`;
  }
  // What stands under a text: its small line and the Sources button.
  function foot(small, text, canGo) {
    const body = document.createElement('div');
    if (flat(small)) { small.className = 'gt-meta'; body.appendChild(small); }
    foldSources(body);
    linkSources(body, text);
    const line = body.querySelector('.gt-meta'), w = line && document.createTreeWalker(line, 4);
    for (let x = w?.nextNode(); x; x = w.nextNode()) {
      const m = x.nodeValue.match(/(^|·\s*)Attention\s*:\s*/);
      if (!m || !canGo) continue;
      const b = document.createElement('button'), rest = x.splitText(m.index + m[1].length);
      b.type = 'button'; b.className = 'pill tt-att'; b.dataset.gtGo = 'attention'; b.title = 'Open Attention, in the Watch tab'; b.textContent = 'Attention';
      rest.nodeValue = ` ${rest.nodeValue.slice(m[0].length - m[1].length)}`; rest.parentNode.insertBefore(b, rest); break;
    }
    return body.childNodes.length ? `<div class="tt-text gt-body">${body.innerHTML}</div>` : '';
  }
  function pageItem(t, canGo) {
    return `<article class="tt-item gt-item"><p class="tt-text"><span class="tt-n">${esc(t.n)}</span> ${t.title ? `<b>${esc(t.title)}</b> ` : ''}${t.text.innerHTML}</p>${
      t.table ? tableHtml(t.table, canGo) : ''}${foot(t.small, t.text, canGo)}</article>`;
  }
  function pageHtml(p, r, rest, { many, uid, canGo }) {
    const key = `${String(r.source || 'g').replace(/[^a-z0-9_-]/gi, '')}-${uid}`, count = (gs) => gs.reduce((a, g) => a + g.items.length, 0);
    const V = window.MacroDeskThemes, name = (l) => (V ? V.name(l) : l), short = (l) => SHORT.find(([re]) => re.test(l))?.[1] || name(l);
    const fold = (title, body) => `<details class="card tt-fold"><summary><b>${esc(title)}</b></summary><div class="rich small">${body}</div></details>`;
    const jump = (gs) => `<nav class="tt-jump" aria-label="Jump to a group">${gs.map((g) => `<button type="button" class="pill" data-gt-jump="gt-${key}-${p.groups.indexOf(g)}">${esc(short(g.label))} <b>${g.items.length}</b></button>`).join('')}<span class="muted small">${count(gs)} items</span></nav>`;
    const cards = (gs) => gs.map((g) => `<section class="card tt-group" id="gt-${key}-${p.groups.indexOf(g)}"><h3>${esc(name(g.label))}</h3>${
      flat(g.rest) ? `<div class="muted small">${g.rest.innerHTML}</div>` : ''}${g.items.map((t) => pageItem(t, canGo)).join('')}</section>`).join('');
    const top = p.parts.filter((x) => FOLDS.test(x.label)).map((x) => fold(x.label, x.body.innerHTML)).join('');
    const tail = p.parts.filter((x) => !FOLDS.test(x.label) && !MISC.test(x.label)).map((x) => `<section class="card tt-group"><h3>${esc(x.label)}</h3><div class="tt-text small">${x.body.innerHTML}</div></section>`).join('');
    const unused = p.parts.filter((x) => MISC.test(x.label)).map((x) => fold(x.label, x.body.innerHTML)).join('');
    const more = `<div class="section-grid">${rest.map((s) => fold(s.title || 'Digest', s.html)).join('')}</div>`;
    const days = V?.ordered(p.groups), title = many ? `<h2 class="sec">${esc(r.subject)}</h2>` : '';
    if (!days) return `${title}<div class="tt-head"><h2 class="sec">Themes of the day</h2>${flat(p.lead) ? `<div class="muted small">${p.lead.innerHTML}</div>` : ''}${jump(p.groups)}</div>${top}${cards(p.groups)}${tail}${unused}${more}`;
    // What is not a theme (the closes it rests on, next 48 hours, key data, what was read) opens with "Notes & data".
    return `${title}<div data-about>${flat(p.lead) ? `<div class="muted small">${p.lead.innerHTML}</div>` : ''}${top}${tail}</div>
      <div class="tt-days">${cards(days)}${unused}${more}</div>`;
  }

  // The whole edition, or null when it is not in the new layout. r: a dash.feeds row; many: print its subject above it;
  // uid: its place when a day holds more than one; canGo: the Attention tab is on this page.
  function html(r, { many = false, uid = 0, canGo = false } = {}) {
    const secs = Array.isArray(r?.sections) ? r.sections : [];
    // The part before the first numbered heading is stored as "Overview" when it is long, else as the intro.
    // A page without the numbered headings after it (the hybrids) is stored as one section, untitled or under its own title.
    const alone = secs.length === 1 && (!secs[0]?.title || /^themes of the day$/i.test(secs[0].title));
    const over = alone ? 0 : secs.findIndex((s) => s?.title === 'Overview');
    const day = pageOf(over < 0 ? r?.intro : `${secs[over].title === 'Overview' ? '' : `<p>${secs[over].title}</p>`}${secs[over].html}`);
    if (day) return pageHtml(day, r, secs.filter((s, i) => s && i !== over), { many, uid, canGo });
    const at = secs.findIndex((s) => /\bTHEMES\b/i.test(s?.title || '') && !/CROSS-THEME/i.test(s.title));
    const p = at < 0 ? null : parse(secs[at].html);
    if (!p) return null;
    const key = `${String(r.source || 'g').replace(/[^a-z0-9_-]/gi, '')}-${uid}`;
    const total = p.groups.reduce((a, g) => a + g.items.length, 0);
    const item = (t) => `<article class="tt-item gt-item">
        <p class="tt-text"><span class="tt-n">${esc(t.n)}</span> <b>${esc(t.title)}</b></p>
        <div class="tt-text gt-body">${dress(t.body, canGo)}</div></article>`;
    const group = (g, i) => `<section class="card tt-group" id="gt-${key}-${i}"><h3>${esc(g.label)}</h3>${
      g.sub && flat(g.sub) ? `<div class="muted small">${g.sub.innerHTML}</div>` : ''}${g.items.map(item).join('')}</section>`;
    // The 60-second section is now one counting sentence, which the group counts already say. A longer one is kept, closed.
    const spent = (s) => /60\s*SECONDS/i.test(s.title || '') && String(s.html || '').replace(/<[^>]*>/g, '').trim().length < TITLE_MAX;
    const rest = secs.filter((s, i) => i !== at && s && !spent(s));
    const last = (s) => /TRADE BOOK|POSITIONS|PORTFOLIO/i.test(s.title || '');
    const card = (s) => `<div class="card"><details><summary><b>${esc(s.title || 'Digest')}</b></summary><div class="rich">${s.html}</div></details></div>`;
    const top = topLine(r.intro);
    return `${many ? `<h2 class="sec">${esc(r.subject)}</h2>` : ''}
      ${top ? `<div class="card tt-text gt-top">${top}</div>` : ''}
      <div class="tt-head"><h2 class="sec">Themes of the day</h2>
        <nav class="tt-jump" aria-label="Jump to a group">${p.groups.map((g, i) => `<button type="button" class="pill" data-gt-jump="gt-${key}-${i}">${esc(g.short)} <b>${g.items.length}</b></button>`).join('')}<span class="muted small">${total} themes</span></nav></div>
      ${flat(p.lead) ? `<div class="card tt-text gt-top">${p.lead.innerHTML}</div>` : ''}
      ${p.groups.map(group).join('')}
      ${p.tail.length ? `<section class="card tt-group gt-tail"><h3>Also today</h3>${p.tail.map((d) => `<div class="tt-text gt-body">${d.innerHTML}</div>`).join('')}</section>` : ''}
      <div class="section-grid">${rest.filter((s) => !last(s)).concat(rest.filter(last)).map(card).join('')}</div>`;
  }

  document.addEventListener('keydown', (e) => {
    if ((e.key === 'Enter' || e.key === ' ') && e.target.matches?.('.nt-m[role="button"]')) { e.preventDefault(); openRow(e.target.closest('.nt-row')); }
  });
  document.addEventListener('click', (e) => {
    const row = e.target.closest?.('.nt-row');
    if (row && !e.target.closest('a,button')) openRow(row);
    const jump = e.target.closest?.('[data-gt-jump]'), go = e.target.closest?.('[data-gt-go]');
    // The app keeps its own address, so a jump scrolls instead of changing the page's hash; it stops below the top bar,
    // which stays on screen and is tall on a phone.
    const to = jump && document.getElementById(jump.dataset.gtJump);
    if (to) window.scrollTo({ top: to.getBoundingClientRect().top + window.scrollY - (document.querySelector('.topbar')?.offsetHeight || 0) - 10, behavior: 'smooth' });
    if (go && window.MacroDeskLinks) window.MacroDeskLinks.go(go.dataset.gtGo, go.dataset.at);
    else if (go) document.querySelector(`#mainTabs [data-tab="${go.dataset.gtGo}"]:not([hidden]), .subtabs [data-tab="${go.dataset.gtGo}"]:not([hidden])`)?.click();
  });
  window.MacroDeskGeminiThemes = { html, parse, pageOf };
})();
