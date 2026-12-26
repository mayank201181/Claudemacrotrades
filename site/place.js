// Keeps the reader's place (owner's ask, 26 Dec 2026): unlocking the phone, a timed refresh or a reload of the same visit
// must not throw him back to the top. Every tab redraws itself in its own way, so this watches <main>: when a redraw nobody
// asked for takes away the line he was on, the page keeps its height until that line is back, and then shows it where it
// was. A tap, a new tab or another date is his own move and is left alone. Closing the page forgets the place
// (sessionStorage), and only a short hash of the line is stored, never its text.
(() => {
  const LINES = 'p,tr,li,h2,h3,summary', KEY = 'place', NEAR = 120, WAIT = 20000, SETTLE = 1500;
  const main = document.querySelector('main');
  let view = () => '', more = () => ({}), started = false;
  let place = null;   // { key, y, line: {tag, id, n, off}, el }
  let want = null;    // the place being brought back
  let inner = new Map(), folds = new Map(); // scrolled boxes, and what was opened or closed, on this view
  let foldKey = '', height = 0, acted = 0, timer = 0, giveUp = 0, settle = null;

  const top = () => document.querySelector('.topbar')?.getBoundingClientRect().bottom || 0;
  const hash = (s) => { let h = 5381; for (let i = 0; i < s.length; i++) h = (h * 33 ^ s.charCodeAt(i)) >>> 0; return h.toString(36); };
  // A table row is known by its first cell: its numbers change with every refresh.
  const idOf = (el) => hash(((el.tagName === 'TR' ? el.cells[0] : el)?.textContent || '').replace(/\s+/g, ' ').trim().slice(0, 160));
  const same = (sel, id) => [...main.querySelectorAll(sel)].filter((x) => idOf(x) === id);
  const kind = (el) => el.tagName.toLowerCase() + [...el.classList].map((c) => '.' + CSS.escape(c)).join('');

  function line() {
    const from = top();
    let over = null;
    for (const el of main.querySelectorAll(LINES)) {
      const r = el.getBoundingClientRect();
      if (!r.height || r.bottom <= from + 4) continue;
      if (r.top >= from) { if (r.top < innerHeight || !over) over = el; break; }
      over = el;
    }
    if (!over) return null;
    const tag = over.tagName.toLowerCase(), id = idOf(over);
    return { el: over, line: { tag, id, n: same(tag, id).indexOf(over), off: over.getBoundingClientRect().top - from } };
  }
  function sync() { const key = view(); if (foldKey !== key) { foldKey = key; folds = new Map(); inner = new Map(); } return key; }
  function note() {
    clearTimeout(timer); timer = 0;
    if (!started || want || !main.getClientRects().length) return;
    const key = sync();
    height = main.offsetHeight;
    place = { key, y: window.scrollY, ...(line() || { el: null, line: null }) };
  }
  function save() {
    if (!started) return;
    if (!want) note();
    const p = want || place;
    if (!p) return;
    const { el, reload, ...kept } = p;
    try { sessionStorage.setItem(KEY, JSON.stringify({ ...kept, folds: [...folds], inner: [...inner], more: more() })); } catch { /* the place is lost on a reload only */ }
  }
  const soon = (ms = 100) => { if (!timer) timer = setTimeout(note, ms); };

  function refold() {
    const seen = new Map();
    for (const d of main.querySelectorAll('details')) {
      const s = d.querySelector(':scope > summary'); if (!s) continue;
      const id = idOf(s), n = seen.get(id) || 0; seen.set(id, n + 1);
      const open = folds.get(`${id}/${n}`);
      if (open !== undefined && d.open !== open) d.open = open;
    }
  }
  const found = (p) => (p.line ? same(p.line.tag, p.line.id)[p.line.n] : null);
  function align(p) {
    const el = found(p);
    if (!el || !el.getClientRects().length) return false;
    const by = el.getBoundingClientRect().top - top() - p.line.off;
    if (Math.abs(by) > 1) window.scrollBy({ top: by, behavior: 'instant' });
    return true;
  }
  function done() {
    clearTimeout(giveUp); want = null; main.style.minHeight = '';
    soon();
  }
  function bring() {
    if (want.key !== view()) return done();
    refold();
    for (const [k, at] of inner) {
      const [sel, n] = JSON.parse(k), box = main.querySelectorAll(sel)[n];
      if (box) { box.scrollTop = at[0]; box.scrollLeft = at[1]; }
    }
    if (!found(want)) return;
    // The held height goes first: the browser must be able to reach the line without it.
    main.style.minHeight = '';
    if (!align(want)) return;
    // Fonts, charts and late rows still move the page for a moment; follow them until he touches it.
    const p = want; settle = p;
    setTimeout(() => { if (settle === p) settle = null; }, SETTLE);
    done();
  }
  function changed() {
    if (!started) return;
    if (want) return bring();
    if (!place?.el || place.el.isConnected) return;
    if (place.key !== view() || Date.now() - acted < 1000 || !(place.y > 0 || inner.size)) { place = null; return soon(400); }
    // Before the browser lays the emptied page out, so it never jumps.
    main.style.minHeight = `${height}px`;
    want = place;
    clearTimeout(giveUp); giveUp = setTimeout(done, WAIT);
    bring();
  }
  const act = (e) => { if (e.target.closest?.('.place-note')) return; acted = Date.now(); settle = null; if (want?.reload) done(); soon(400); };
  const touch = () => { settle = null; if (want?.reload) done(); };

  function begin(d) {
    ({ view, more } = d);
    if (started || !main) return null;
    let old = null;
    try { old = JSON.parse(sessionStorage.getItem(KEY)); } catch { /* start at the top */ }
    started = true;
    new MutationObserver(changed).observe(main, { childList: true, subtree: true });
    if (window.ResizeObserver) new ResizeObserver(() => { if (settle && !want) align(settle); if (!want) height = main.offsetHeight; }).observe(main);
    window.addEventListener('scroll', () => soon(), { passive: true });
    document.addEventListener('scroll', (e) => {
      const el = e.target;
      if (want || el === document || !main.contains(el)) return;
      sync();
      const sel = kind(el), k = JSON.stringify([sel, [...main.querySelectorAll(sel)].indexOf(el)]);
      if (el.scrollTop || el.scrollLeft) inner.set(k, [el.scrollTop, el.scrollLeft]); else inner.delete(k);
    }, { passive: true, capture: true });
    document.addEventListener('toggle', (e) => {
      const s = e.target.matches?.('details') && main.contains(e.target) && e.target.querySelector(':scope > summary');
      if (!s || want) return;
      sync();
      const id = idOf(s);
      folds.set(`${id}/${[...main.querySelectorAll('details > summary')].filter((x) => idOf(x) === id).indexOf(s)}`, e.target.open);
    }, true);
    for (const t of ['click', 'change', 'submit']) document.addEventListener(t, act, true);
    document.addEventListener('keydown', act, true);
    for (const t of ['touchstart', 'wheel']) document.addEventListener(t, touch, { passive: true, capture: true });
    document.addEventListener('visibilitychange', () => { if (document.hidden) save(); });
    window.addEventListener('pagehide', save);
    if (!old || old.key !== view()) return null;
    foldKey = old.key; folds = new Map(old.folds); inner = new Map(old.inner);
    if (old.line && (old.y > 0 || inner.size)) {
      try { history.scrollRestoration = 'manual'; } catch { /* the browser's own try is harmless */ }
      want = { key: old.key, y: old.y, line: old.line, reload: true };
      giveUp = setTimeout(done, WAIT);
    }
    return old.more || {};
  }
  // He is part way down a page, or inside a table that scrolls by itself.
  const reading = () => started && !want?.reload && (window.scrollY > NEAR || [...inner.values()].some(([y]) => y > NEAR));
  // Start again at the top: the page he was on is replaced because he asked, or is not the page of today.
  const drop = () => { place = null; settle = null; acted = Date.now(); if (want) done(); };
  window.MacroDeskPlace = { begin, reading, drop };
})();
