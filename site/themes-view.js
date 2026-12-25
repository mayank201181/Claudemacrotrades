// Themes tab helpers (owner's ask 19 Dec 2026): each theme shows its source links (X, YouTube, podcasts, Substack,
// official/press, Slack) without opening it, and the full theme opens in place. The links come from the theme's own
// "Sources — Theme N" paragraph; the rest of the theme html is shown with the R38 light-grey text made readable.
(function () {
  const isGrey = (c) => /^#(777|888|999|aaa|777777|888888|999999|aaaaaa)$/i.test(c.trim());
  function kindOf(label) {
    const l = label.toLowerCase();
    if (/youtube/.test(l)) return 'yt';
    if (/podcast/.test(l)) return 'pod';
    if (/tweet|x\b|twitter|substack/.test(l)) return 'x';
    if (/slack/.test(l)) return 'slack';
    return 'press';
  }
  function linkKind(href, groupKind) {
    if (/^https:\/\/(www\.)?(x|twitter)\.com\//i.test(href)) return 'x';
    if (/substack\.com|newsletter\./i.test(href)) return 'sub';
    if (/youtube\.com|youtu\.be/i.test(href)) return groupKind === 'pod' ? 'pod' : 'yt';
    if (/spotify|podcasts\.apple|podcast/i.test(href)) return 'pod';
    return groupKind;
  }
  function split(html) {
    const tpl = document.createElement('template');
    tpl.innerHTML = html || '';
    const root = tpl.content;
    const groups = [];
    for (const p of [...root.querySelectorAll('p')]) {
      const txt = (p.textContent || '').trim();
      if (!/^Sources\s*[—–-]/i.test(txt)) continue;
      // walk the paragraph: "Label: <a> · <a> | Label: ..."
      let cur = null;
      const flushLabel = (text) => {
        for (const part of text.split('|')) {
          const m = part.match(/([A-Za-z][A-Za-z /&]+):\s*([^:]*)$/);
          if (m) { cur = { label: m[1].trim(), kind: kindOf(m[1]), links: [], none: /^\s*none\b/i.test(m[2]) }; groups.push(cur); }
        }
      };
      for (const node of p.childNodes) {
        if (node.nodeType === 3) flushLabel(node.textContent);
        else if (node.tagName === 'A') {
          const href = node.getAttribute('href') || '';
          if (cur && /^https:\/\//i.test(href)) cur.links.push({ href, text: (node.textContent || '').trim() || 'link', kind: linkKind(href, cur.kind) });
        } else if (node.tagName === 'B' || node.tagName === 'STRONG') continue;
        else if (node.textContent) flushLabel(node.textContent);
      }
      p.remove();
    }
    for (const el of root.querySelectorAll('[style]')) {
      const st = el.getAttribute('style');
      const kept = st.split(';').filter((d) => { const [k, v] = d.split(':'); return !(k && v && k.trim().toLowerCase() === 'color' && isGrey(v)); }).join(';');
      el.setAttribute('style', kept);
    }
    const div = document.createElement('div');
    div.appendChild(root.cloneNode(true));
    return { groups: groups.filter((g) => g.links.length), body: div.innerHTML };
  }
  // Main and Misc inside a Themes page (his ask, 25 Dec 2026). The marker is the page's own heading "Misc" (the first pages
  // said "Can miss"): that group, the records under "Other records" and the list "Miscellaneous" go to Misc, all else to Main.
  // A page without the marker is not split.
  const MARK = /^(?:misc|can miss)\b/i, MISC = /^(?:misc|can miss|other records|miscellaneous)\b/i;
  const marked = (labels) => labels.some((l) => MARK.test(l || ''));
  const misc = (label) => MISC.test(label || '');
  const name = (label) => (MARK.test(label || '') ? 'One line each' : label);
  // The page's order says it: the words Must read, Good to know and Can miss are never printed (his words, 25 Dec 2026, 15:21).
  // Only a label is taken out, never the same words inside a sentence.
  const LABEL = /(^|·)\s*(?:must[- ]read|good to know|can miss)\s*(?:[·:|]\s*|$)/gi;
  const plain = (s) => String(s ?? '').replace(LABEL, (m, dot) => (dot ? '· ' : '')).replace(/^\s*·\s*|\s*·\s*$/g, '');
  function unlabel(el) {
    const w = document.createTreeWalker(el, 4), hits = [];
    for (let x = w.nextNode(); x; x = w.nextNode()) if (x.nodeValue.search(LABEL) >= 0) hits.push(x);
    for (const x of hits) {
      const alone = !x.nodeValue.replace(LABEL, '').trim(), next = x.nextSibling || x.parentNode.nextSibling;
      x.nodeValue = plain(x.nodeValue);
      // <b>Must read</b> · the reason: the dot belongs to the label.
      if (alone && next?.nodeType === 3) next.nodeValue = next.nodeValue.replace(/^\s*[·:|]\s*/, '');
    }
    return el;
  }
  // A page opens on Main; while it stays on screen, a refresh keeps the part he is reading.
  let kept = { key: '', part: 'main' };
  const esc = (s) => String(s).replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
  function parts(key, main, other) {
    if (kept.key !== key) kept = { key, part: 'main' };
    const all = [['main', 'Main', main], ['misc', 'Misc', other]];
    return `<div data-parts="${esc(key)}"><div class="seg tt-parts" role="group" aria-label="Part of the page">${all.map(([id, name, x]) =>
      `<button type="button" data-part="${id}" class="${kept.part === id ? 'active' : ''}" aria-pressed="${kept.part === id}">${name} <small>${x.n}</small></button>`).join('')}</div>${
      all.map(([id, , x]) => `<div data-part-body="${id}"${kept.part === id ? '' : ' hidden'}>${x.html}</div>`).join('')}</div>`;
  }
  document.addEventListener('click', (e) => {
    const b = e.target.closest?.('[data-part]'), box = b?.closest('[data-parts]');
    if (!box) return;
    kept = { key: box.dataset.parts, part: b.dataset.part };
    box.querySelectorAll('[data-part]').forEach((x) => { const on = x === b; x.classList.toggle('active', on); x.setAttribute('aria-pressed', String(on)); });
    box.querySelectorAll('[data-part-body]').forEach((x) => { x.hidden = x.dataset.partBody !== b.dataset.part; });
  });
  window.MacroDeskThemes = { split, marked, misc, name, plain, unlabel, parts };
})();
