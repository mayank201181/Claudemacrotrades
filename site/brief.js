// Brief (owner's ask, 1 Jan 2027, 18:07 SGT, a trial): the top tab News is called Brief, and the one page of Opus 5.6 shows in four sub-tabs,
// News, Shows (YouTube, podcasts), Ahead (the days ahead, his ask of 18:39 SGT; the word is his, 18:40) and Signals (highs and lows, positioning, seasonality, trend, levels).
// Signals stands last since his ask of 2 Jan 2027, 12:09 SGT: "for other people who are not really looking to trade, they can look at the first 4 tabs". A later Unique goes before it.
// Comments (his ask of 2 Jan 2027, 18:08 SGT, a trial) is no part of the page: comments.js reads and draws it in #view-comments, also when no page is up.
// Only the display is split: the page stays one text, this file marks its items after it is drawn, and style.css hides the other parts.
// Way back: take the #briefSeg row out of index.html and this file out with it; the page then stands whole again.
(() => {
  const PARTS = [['news', 'News'], ['shows', 'Shows'], ['ahead', 'Ahead'], ['comments', 'Comments'], ['signals', 'Signals']];
  const SIGNALS = /^(?:highs(?:,| and| &) lows\b[^:.]{0,40}|positioning|seasonality|trends?(?:(?:,| and| &) [^:.]{0,40})?|momentum[^:.]{0,40}|technicals?)\s*:/i;
  const SHOWS = /^(?:worth (?:watching|hearing|listening)\b[^:.]{0,40}|youtube\b[^:.]{0,40}|podcasts?\b[^:.]{0,40})\s*:/i;
  const AHEAD = /^(?:the )?days ahead\b[^:.]{0,40}:/i;
  const flat = (el) => (el?.textContent || '').replace(/\s+/g, ' ').trim();
  const number = (a) => flat(a.querySelector('.tt-n'));
  function partOf(article) {
    const line = flat(article.querySelector('.tt-text')).slice(number(article).length).trim();
    return AHEAD.test(line) ? 'ahead' : article.querySelector('.nt') || SIGNALS.test(line) ? 'signals' : SHOWS.test(line) ? 'shows' : 'news';
  }
  let pick = null, part = 'news';
  const name = (p) => PARTS.find(([k]) => k === p)[1];
  const step = (here, to, words) => {
    const p = document.createElement('p'), b = document.createElement('button');
    p.className = 'brief-next'; p.dataset.briefPart = here; if (words) p.append(words, ' ');
    b.type = 'button'; b.className = 'pill'; b.dataset.goPart = to; b.textContent = words ? name(to) : `Next: ${name(to)} ›`; p.append(b); return p;
  };
  // "item 18" in a text opens that item, in whichever sub-tab it stands.
  function refs(body, items) {
    const known = new Set(items.map(number)), w = document.createTreeWalker(body, 4), texts = [];
    for (let t = w.nextNode(); t; t = w.nextNode()) if (/\bitems? \d/.test(t.nodeValue) && !t.parentElement.closest('a,button,script,style')) texts.push(t);
    for (const t of texts) {
      const out = document.createDocumentFragment(), s = t.nodeValue, own = t.parentElement.closest('.gt-item'); let i = 0;
      for (const m of s.matchAll(/\bitems? \d{1,2}(?:(?:, | and |, and )\d{1,2}(?!\d|[.,]\d|%))*/g)) for (const n of m[0].matchAll(/(?:\bitem )?\b(\d{1,2})\b/g)) {
        if (!known.has(n[1]) || (own && number(own) === n[1])) continue;
        const a = document.createElement('a'), at = m.index + n.index;
        a.className = 'item-ref'; a.dataset.item = n[1]; a.tabIndex = 0; a.setAttribute('role', 'button'); a.textContent = n[0];
        out.append(s.slice(i, at), a); i = at + n[0].length;
      }
      if (i) { out.append(s.slice(i)); t.replaceWith(out); }
    }
  }
  function dress(body) {
    const items = [...body.querySelectorAll('article.gt-item')]; if (!items.length) return;
    const met = new Set();
    for (const a of items) { const p = a.dataset.briefPart = partOf(a); if (p !== 'news' && !met.has(p)) a.classList.add('brief-first'); met.add(p); }
    const has = new Set([...items.map((a) => a.dataset.briefPart), 'comments']);
    for (const g of body.querySelectorAll('.tt-days > *')) {
      const own = new Set([...g.querySelectorAll('article.gt-item')].map((a) => a.dataset.briefPart));
      g.dataset.briefHas = own.size ? [...own].join(' ') : 'news';
    }
    refs(body, items);
    const after = (i) => PARTS.slice(i + 1).find(([p]) => has.has(p))?.[0]; // the next part that the page has
    body.append(...PARTS.flatMap(([p], i) => [
      ...(has.has(p) ? [] : [step(p, 'news', `This page has no ${name(p)} part of its own. What it says stands under`)]),
      ...(p !== 'comments' && has.has(p) && after(i) ? [step(p, after(i))] : [])]));
  }
  const top = () => (document.querySelector('.topbar')?.offsetHeight || 0) + 10;
  function toItem(n) {
    const a = [...document.querySelectorAll('#feedBody article.gt-item')].find((x) => number(x) === n); if (!a) return;
    show(a);
    window.scrollTo({ top: a.getBoundingClientRect().top + window.scrollY - top(), behavior: 'instant' });
  }
  // The sub-tab that holds an element opens, for a link or a search hit.
  function show(el) {
    const body = el?.closest?.('#feedBody[data-brief]'), p = el?.closest?.('[data-brief-part]')?.dataset.briefPart;
    if (body && p && p !== part) pick(p, null);
  }
  document.addEventListener('click', (e) => {
    const go = e.target.closest?.('[data-go-part]'), ref = e.target.closest?.('.item-ref');
    if (go && pick) pick(go.dataset.goPart, 0); else if (ref) toItem(ref.dataset.item);
  });
  document.addEventListener('keydown', (e) => { if ((e.key === 'Enter' || e.key === ' ') && e.target.matches?.('.item-ref')) { e.preventDefault(); toItem(e.target.dataset.item); } });

  // ---------- which sub-tab is open ----------
  // A new visit opens News; a reload on the same day stays. A tap on a sub-tab goes back to where he was in it, a tap on the open one to its top.
  const today = () => new Date(Date.now() + 288e5).toISOString().slice(0, 10), places = {};
  function start({ changed, asked }) {
    let kept = []; try { kept = (sessionStorage.getItem('part') || '').split(' '); } catch { /* News */ }
    const known = (p) => PARTS.some(([k]) => k === p);
    part = known(asked) ? asked : known(kept[0]) && kept[1] === today() ? kept[0] : 'news';
    // at: where to stand, 0 the top, null the caller decides
    pick = (p, at) => {
      places[part] = window.scrollY; part = p;
      try { sessionStorage.setItem('part', `${p} ${today()}`); } catch { /* not kept */ }
      changed();
      if (at !== null) window.scrollTo({ top: at, behavior: 'instant' });
    };
    document.querySelectorAll('#briefSeg button').forEach((b) => (b.onclick = () => pick(b.dataset.part, b.dataset.part === part ? 0 : places[b.dataset.part] || 0)));
  }
  // on: the Brief is on screen. Everywhere else the page stands whole.
  function sync(on) {
    const seg = document.querySelector('#briefSeg'), body = document.querySelector('#feedBody');
    if (!seg) return;
    const own = on && part === 'comments'; // stands in the place of the page
    if (own) for (const v of ['#view-themes', '#view-feed', '#modelSeg']) { const x = document.querySelector(v); if (x) x.hidden = true; }
    window.MacroDeskComments?.show(own);
    seg.hidden = !on; if (on) body.dataset.brief = part; else delete body.dataset.brief;
    seg.querySelectorAll('button').forEach((b) => { b.classList.toggle('active', b.dataset.part === part); b.setAttribute('aria-pressed', String(b.dataset.part === part)); });
  }
  const forget = () => { for (const k of Object.keys(places)) delete places[k]; };
  window.MacroDeskBrief = { start, sync, dress, show, forget, part: () => part, open: (p) => pick?.(p, 0) };
})();
