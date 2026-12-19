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
  window.MacroDeskThemes = { split };
})();
