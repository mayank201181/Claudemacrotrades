// Search (owner's ask, 25 Dec 2026): one button in the top bar, on every tab. Hits on the open tab come first, then the other
// tabs, newest first, each with its date; a tap opens the tab at that line. Everything is read through the same calls the tabs
// use, so a share link finds only what it can already open: a one-tab link searches the page on screen, and the owner-only
// pages are asked for in the signed-in view alone. Nothing loads before the box is opened.
// The switch in the box picks "This tab" or "Everything" (his ask, 25 Dec 2026, 22:11 SGT) and is remembered. "This tab" also
// finds the tab's own market lists and buttons; a one-tab link has no switch.
// app.js calls MacroDeskSearch.start(d). A source is { tab, name, load() -> [entry] }; to search something new, add one.
// Entry: { d: day, at: time, from: which edition, head: title or heading, text, key: finds the line on its page, go() }
(() => {
  const DAYS = 3, FRESH = 10 * 60000, FEW = 4, MANY = 40, GROK = 100;
  const flat = (s) => String(s ?? '').replace(/\s+/g, ' ').trim();
  const keyOf = (s) => flat(s).toLowerCase().replace(/[^\p{L}\p{N}]+/gu, '').slice(0, 160);

  // ---------- text of a page, line by line; the same reading of a stored page and of the screen, so a hit is found again ----------
  const BLOCK = 'p,div,h1,h2,h3,h4,h5,h6,li,ul,ol,table,thead,tbody,tr,td,th,section,article,blockquote,details,summary,dl,dt,dd,header,footer,pre,form';
  const LINE = 'article.tt-item,.sl-item,.cty-row,.cal-ev,tr'; // read as one line, whatever is inside
  const SKIP = 'script,style,svg,canvas,select,button,input,textarea,nav,.seg,.px-box,[hidden]';
  const textOf = (el) => {
    let s = '';
    for (const n of el.childNodes) s += n.nodeType === 3 ? n.nodeValue : n.nodeType !== 1 || n.matches(SKIP) ? '' : n.matches(BLOCK) || n.nodeName === 'BR' ? ` ${textOf(n)} ` : textOf(n);
    return s;
  };
  function lines(root) {
    const out = []; let head = '';
    const push = (el, text) => {
      text = flat(text);
      if (text.length < 2) return;
      const title = el.matches('h1,h2,h3,h4,h5,h6,summary');
      out.push({ el, text, head: title ? '' : head });
      if (title) head = text.slice(0, 90);
    };
    (function walk(el) {
      if (el !== root && el.matches(SKIP)) return;
      if (el !== root && el.matches(LINE) && !(el.nodeName === 'TR' && (el.querySelector('table,ul,ol') || el.textContent.length > 900))) return push(el, textOf(el));
      if (!el.querySelector(BLOCK)) return push(el, textOf(el));
      let own = '';
      for (const n of el.childNodes) {
        if (n.nodeType === 3) own += n.nodeValue;
        else if (n.nodeType === 1 && !n.matches(SKIP) && !n.matches(BLOCK) && !n.querySelector(BLOCK)) own += textOf(n);
      }
      if (flat(own).length > 2) push(el, own);
      for (const n of el.children) if (n.matches(BLOCK) || n.querySelector(BLOCK)) walk(n);
    })(root);
    return out;
  }
  const parse = (html) => lines(new DOMParser().parseFromString(html || '', 'text/html').body);

  // ---------- matching: every word of the search must be in the line, from the start of a word; USD/JPY and USDJPY are the same ----------
  // A market's common name also finds its ticker: yen finds USD/JPY and JPY, bund finds DE10Y and Germany 10Y.
  const CCY = 'usd|eur|gbp|aud|nzd|cad|chf|jpy|cnh|cny|hkd|sgd|krw|twd|inr|idr|thb|myr|php|nok|sek|dkk|pln|huf|czk|ils|zar|mxn|brl|clp|cop|pen|xau|xag';
  const pair = (c) => `(?:(?:${CCY})[/-]?)?(?:${c})(?:[/-]?(?:${CCY}))?(?![\\p{L}\\p{N}])`, bond = (c) => `(?:${c})[ _]?\\d{1,2}y`;
  const TICKER = new Map(Object.entries({
    'yen': pair('jpy'), 'sterling pound cable': pair('gbp'), 'euro': pair('eur'), 'aussie': pair('aud'), 'kiwi': pair('nzd'), 'loonie': pair('cad'), 'swissie franc': pair('chf'),
    'yuan renminbi rmb': pair('cnh|cny'), 'won': pair('krw'), 'rupee': pair('inr'), 'rupiah': pair('idr'), 'ringgit': pair('myr'), 'baht': pair('thb'), 'krona': pair('sek'), 'krone': pair('nok'),
    'rand': pair('zar'), 'gold': `${pair('xau')}|gld(?![\\p{L}\\p{N}])`, 'silver': pair('xag'), 'bund bunds': bond('germany|bund|de'), 'gilt gilts': bond('uk|gb'), 'jgb jgbs': bond('japan|jgb|jp'),
    'treasury treasuries': bond('ust|us'), 'nikkei': 'n225|nky', 'nasdaq': 'ndx', 's&p': 'spx', 'dow': 'dji', 'dollar': 'dxy',
  }).flatMap(([names, re]) => names.split(' ').map((n) => [n, re])));
  function matcher(q) {
    const words = flat(q).split(' ').map((w) => w.replace(/[^\p{L}\p{N}%&$.+-]/gu, '').replace(/^[.+-]+(?=\p{L})|[.-]+$/gu, '')).filter((w) => /[\p{L}\p{N}]/u.test(w));
    if (words.join('').length < 2) return null;
    const res = words.map((w) => new RegExp(`(^|[^\\p{L}\\p{N}])(${[...w].map((c) => c.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')).join('[/-]?')}${w.length < 3 ? '(?![\\p{L}\\p{N}])' : ''}${
      TICKER.has(w.toLowerCase()) ? `|${TICKER.get(w.toLowerCase())}` : /^\d{1,2}y$/i.test(w) ? `|[a-z]{2,4}${w}` : ''})`, 'iu'));
    return { res, test: (s) => res.every((r) => r.test(s)) };
  }
  // The part of the line around the first word found, with the words marked. Escapes everything.
  function snippet(text, m, esc) {
    const at = Math.min(...m.res.map((r) => { const x = r.exec(text); return x ? x.index + x[1].length : Infinity; }));
    let from = Number.isFinite(at) && at > 90 ? text.lastIndexOf(' ', at - 60) + 1 : 0;
    const part = text.slice(from, from + 230), marks = [];
    for (const r of m.res) for (const x of part.matchAll(new RegExp(r.source, 'giu'))) marks.push([x.index + x[1].length, x.index + x[0].length]);
    let out = '', i = 0;
    for (const [a, b] of marks.sort((x, y) => x[0] - y[0])) if (a >= i) { out += `${esc(part.slice(i, a))}<mark>${esc(part.slice(a, b))}</mark>`; i = b; }
    return `${from ? '… ' : ''}${out}${esc(part.slice(i))}${from + 230 < text.length ? ' …' : ''}`;
  }

  // ---------- what is searched ----------
  function sources(d) {
    const recent = (ds) => [...new Set(ds)].filter((x) => x <= d.today()).sort().reverse().slice(0, DAYS);
    const fromHtml = (html, x) => parse(html).map((l) => ({ ...x, head: l.head, text: l.text, key: keyOf(l.text) }));
    const all = async (list, one) => (await Promise.all(list.map(one))).flat();
    const list = async (fn, args) => { const x = await d.rpc(fn, args); if (!Array.isArray(x)) throw new Error('no list'); return x; };
    const feedHtml = (r) => `${r.intro || ''}${(r.sections || []).map((s) => `<h4>${d.esc(s.title || '')}</h4>${s.html || ''}`).join('')}`;
    // Podcast and YouTube show Opus 5.6, Codex, Grok and Neon (source 'gemini') only (his words, 31 Dec 2026); a hidden page gives no hits.
    const shows = (family) => ['youtube', 'podcast'].includes(family);
    const feed = (family, name, more) => ({ tab: family, name, says: `the last ${DAYS} editions of ${name}`, load: async () => {
      const days = recent((await list('dash_feed_index', { p_family: family })).filter((x) => !shows(family) || !Array.isArray(x.sources) || x.sources.some((s) => ['opus', 'gemini'].includes(s))).map((x) => x.d));
      const got = await all(days, async (day) => (await list('dash_feed', { p_family: family, p_d: day })).filter((r) => !shows(family) || ['opus', 'gemini'].includes(r.source)).flatMap((r) =>
        fromHtml(feedHtml(r), { d: day, at: r.sent_at, from: d.sourceName(r.source, family), go: () => d.goFeed(family, day, r.source) })));
      return more ? [...got, ...await more()] : got;
    } });
    // The readers' lists on YouTube, Podcast and Substack (owner only).
    const listed = (family) => (d.share ? null : async () => (await Promise.all((shows(family) ? ['codex', 'grok'] : ['grok', 'codex', 'neon']).map((r) => [r, `${family}_${r}`]).map(async ([reader, key]) => {
      const days = recent((await list('dash_source_lists')).filter((x) => x.family === key).map((x) => x.d));
      return all(days, async (day) => fromHtml(window.MacroDeskSourceLists.html(await d.rpc('dash_source_list', { p_family: key, p_d: day })),
        { d: day, from: d.sourceName(reader), go: () => d.goFeed(family, day, reader) }));
    }))).flat());
    const out = [];
    if (!d.share) out.push({ tab: 'themes', name: 'Brief', says: `the last ${DAYS} days of the Brief and Neon news`, load: async () => {
      const pages = d.pages(), days = recent(pages.map((p) => p.d));
      return all(pages.filter((p) => days.includes(p.d)), async (p) => {
        const x = await d.pageHtml(p);
        return fromHtml(x.html, { d: p.d, at: x.at, from: x.name, go: () => d.goPage(p) });
      });
    } });
    if (!d.share) out.push({ tab: 'debates', name: 'Themes', whole: true, load: async () => (await window.MacroDeskDebates.entries(d.rpc)).map((e) => ({
      d: e.d, from: e.theme, head: `${e.n}${e.a ? `, ${e.a}` : ''}: ${e.side}`, text: flat(e.t), words: [e.theme, e.side, e.n, e.a, e.t, ...e.why].join(' '), key: keyOf(e.t),
      go: () => { window.MacroDeskDebates.aim(e.k); d.goTab('debates'); } })) });
    if (!d.share) out.push({ tab: 'themes', id: 'comments', name: 'Comments', whole: true, load: async () => (await window.MacroDeskComments.entries()).map((e) => ({
      d: e.d, from: e.who, head: e.name, text: flat(e.text), words: [e.name, e.who, e.text].join(' '), key: keyOf(e.name + e.k), go: () => { window.MacroDeskComments.aim(e.k); d.goTab('themes'); window.MacroDeskBrief.open('comments'); } })) });
    if (!d.share) out.push({ tab: 'themes', id: 'unique', name: 'Unique', whole: true, load: async () => (await window.MacroDeskUnique.entries()).map((e) => ({
      d: e.d, from: e.who, head: e.name, text: flat(e.text), words: [e.name, e.who, e.text].join(' '), key: keyOf(e.name + e.k), go: () => { window.MacroDeskUnique.aim(e.k); d.goTab('themes'); window.MacroDeskBrief.open('unique'); } })) });
    if (!d.share) out.push({ tab: 'tradeideas', name: 'Trades', whole: true, load: async () => (await window.MacroDeskIdeas.entries(d.rpc)).map((e) => ({
      d: e.d, from: e.who, head: e.name, text: flat(e.text), words: [e.name, e.who, e.text].join(' '), key: keyOf(e.name + e.k), go: () => { window.MacroDeskIdeas.aim(e.k); d.goTab('tradeideas'); } })) });
    out.push({ tab: 'movers', name: 'Movers', whole: true, load: async () => (await window.MacroDeskMoves.list()).map((x) => ({ ...x, go: () => { window.MacroDeskMoves.aim(x.name); d.goTab('movers'); } })) });
    // Signed in: the live emails and the morning report. On the whole-dashboard link: the report alone.
    const reports = feed('grok', 'Grok');
    out.push(d.share ? reports : { tab: 'grok', name: 'Grok', says: `the last ${GROK} Grok emails and ${DAYS} morning reports`, load: async () => {
      const rows = await list('dash_grok_live', { p_before: null, p_limit: GROK });
      return [...rows.filter((r) => r.family === 'groklive').flatMap((r) => fromHtml((r.sections || []).map((s) => s.html).join(''),
        { d: d.sgtTime(r.sent_at).slice(0, 10), at: r.sent_at, clock: true, from: flat(r.subject).replace(/^DESK INPUT\s*[—–-]+\s*/i, '').split(' · ')[0], go: () => d.goTab('grok') })), ...await reports.load()];
    } });
    out.push(feed('youtube', 'YouTube', listed('youtube')), feed('podcast', 'Podcast', listed('podcast')), feed('substack', 'Substack', listed('substack')));
    out.push({ tab: 'trades', name: 'Old trades', load: async () => all(['fable', 'opus', 'gemini'], async (model) => ((await d.rpc('dash_trades', { p_model: model }))?.trades || []).map((t) => ({
      d: String(t.closed || t.opened || t.first_seen || '').slice(0, 10), from: `${d.sourceName(model)} book`, head: `${t.pid} · ${t.status}`, text: flat(t.title), words: `${t.pid} ${t.title} ${t.status}`,
      sel: `#tradesBody tr[data-id="${CSS.escape(`${t.model || model}-${t.pid}`)}"]`, go: () => d.goTrade(model) }))) });
    out.push({ tab: 'attention', name: 'Upcoming', whole: true, load: () => window.MacroDeskAttentionTab.events(() => d.goTab('attention')) });
    out.push({ tab: 'attention', name: 'Attention', whole: true, load: () => window.MacroDeskAttentionTab.list() });
    if (!d.share) out.push({ tab: 'research', name: 'Studies', load: async () => {
      const x = await d.rpc('dash_research', {});
      return window.MacroDeskStudies.entries(x || {}).flatMap((e) => {
        const go = () => { window.MacroDeskStudies.aim(e.by); d.goTab('research'); };
        const row = (text, head = e.title) => ({ d: e.d, from: e.id, head, text: flat(text), key: keyOf(text), go });
        return [row(e.title, ''), ...(e.what ? [row(`Studied: ${e.what}`)] : []), ...(e.take ? [row(`Takeaway: ${e.take}`)] : []), ...(e.more || []).map((t) => row(t)),
          ...e.r.flatMap((r) => (r.items || []).map((t) => row(t))), ...e.c.map((s) => ({ ...row(`${s.topic || ''}: ${s.headline} ${(s.assets || []).join(' ')}`), key: keyOf(`${s.topic || ''}: ${s.headline}`) }))];
      });
    } });
    out.push(feed('deepdive', 'Deep dives'));
    out.push({ tab: 'countries', name: 'Countries', whole: true, load: async () => (await window.MacroDeskCountries.list(d.esc)).map((x) => ({ ...x, go: () => { window.MacroDeskCountries.aim(x.id); d.goTab('countries'); } })) });
    // A tab this view does not show is not searched. A one-tab link has no sources: it searches its page as it stands.
    return d.oneTab ? [] : out.filter((s) => d.tabs().some((t) => t.id === s.tab));
  }

  // ---------- going to a hit ----------
  let trip = 0;
  const screen = () => [...document.querySelectorAll('main > section:not([hidden])')];
  // The open tab's own lists and buttons. A tap picks from a list; a button is only shown, never pressed.
  function controls() {
    const seen = new Set(), out = [];
    const add = (el, text, from, value) => {
      text = flat(text); const id = `${from}|${text}`;
      if (text.length > 1 && !seen.has(id)) { seen.add(id); out.push({ id, el, value, from, text, go: () => press(id) }); }
    };
    for (const el of screen().flatMap((s) => [...s.querySelectorAll('select,input[list],button')])) {
      if (!el.getClientRects().length || el.disabled) continue;
      if (el.nodeName === 'BUTTON') add(el, textOf(el), 'Button on this tab');
      else for (const o of el.options || el.list?.options || []) if (o.value && !o.disabled) add(el, el.list && o.text !== o.value ? `${o.value} · ${o.text}` : o.text || o.value, 'Pick from the list', o.value);
    }
    return out;
  }
  function press(id) {
    const c = controls().find((x) => x.id === id);
    if (!c) return;
    show(c.el);
    if (c.value !== undefined) fillIn(c.el, c.value);
  }
  function fillIn(el, value) { el.value = value; for (const type of ['input', 'change']) el.dispatchEvent(new Event(type, { bubbles: true })); }
  const finder = () => screen().flatMap((s) => [...s.querySelectorAll('input[aria-label="Search history"]')]).find((x) => x.getClientRects().length); // History draws only the first rows of its list
  function show(el) {
    window.MacroDeskBrief?.show(el); // a hit in another sub-tab of the Brief opens it
    for (let x = el; x && x !== document.body; x = x.parentElement) {
      if (x.nodeName === 'DETAILS') x.open = true;
      if (x.hasAttribute('data-about') && document.querySelector('#app.notes-shut')) [...document.querySelectorAll('.tt-about')].find((b) => b.offsetParent)?.click();
    }
    if (el.nodeName === 'SUMMARY') el.parentElement.open = true;
    window.MacroDeskAttention.reveal(el);
  }
  // Where the searched words stand inside a line, as ranges of the page itself, in reading order.
  function spots(el, m) {
    const parts = []; let s = '';
    (function walk(x) {
      for (const n of x.childNodes) {
        if (n.nodeType === 3) { parts.push([s.length, n]); s += n.nodeValue.replace(/\s/g, ' '); }
        else if (n.nodeName === 'BR') s += ' ';
        else if (n.nodeType === 1 && !n.matches(SKIP)) { const gap = n.matches(BLOCK) ? ' ' : ''; s += gap; walk(n); s += gap; }
      }
    })(el);
    const at = (i, end) => { const [from, n] = parts.findLast((x) => (end ? x[0] < i : x[0] <= i)); return [n, Math.min(i - from, n.length)]; };
    return m.res.flatMap((r) => [...s.matchAll(new RegExp(r.source, 'giu'))].map((x) => [x.index + x[1].length, x.index + x[0].length])).filter(([a, b]) => b > a)
      .sort((x, y) => x[0] - y[0]).map(([a, b]) => { const g = document.createRange(); g.setStart(...at(a)); g.setEnd(...at(b, true)); return g; });
  }
  const HL = 'search-hit', paint = (ranges) => { if (window.Highlight && CSS.highlights) { CSS.highlights.delete(HL); if (ranges.length) CSS.highlights.set(HL, new Highlight(...ranges)); } };
  // The line of a hit on the page as it stands: the same text under the same heading first. A short line can begin like another.
  function lineOf(e) {
    if (e.sel) return document.querySelector(e.sel);
    let best = null, top = 0;
    for (const l of screen().flatMap(lines)) {
      const k = keyOf(l.text);
      if (!k.startsWith(e.key)) continue;
      const n = 1 + (k === e.key ? 2 : 0) + (l.head === e.head ? 1 : 0);
      if (n > top) { top = n; best = l.el; }
    }
    return best;
  }
  // Goes to the line, and in a long one to the first of the words, and stays there: posts and charts above it load late and
  // would push it off the screen (29 Dec 2026). The first touch, key or turn of the wheel lets go.
  const HOLD = 20000, GO = ['touchstart', 'mousedown', 'wheel', 'keydown'];
  let letGo = () => {};
  function settle(e, m, el) {
    let marks = [];
    const aim = () => {
      marks = spots(el, m); paint(marks);
      for (let x = marks[0]?.startContainer.parentElement; x && x !== el; x = x.parentElement) if (x.nodeName === 'DETAILS') x.open = true; // folded sources
      show(el);
    };
    const align = () => {
      if (!el.isConnected) { const again = lineOf(e); if (!again) return; el = again; aim(); }
      const top = Math.max(0, document.querySelector('.topbar')?.getBoundingClientRect().bottom || 0), room = innerHeight - top, r = el.getBoundingClientRect();
      const word = marks[0]?.getBoundingClientRect(), long = r.height > room * .7 && word?.height;
      const by = long ? word.top - top - Math.min(room * .25, Math.max(12, word.top - r.top + 12)) : r.top - top - Math.max(12, Math.min(room * .25, (room - r.height) / 2));
      if (Math.abs(by) > 1) window.scrollBy({ top: by, behavior: 'instant' });
    };
    const watch = window.ResizeObserver ? new ResizeObserver(align) : null, tick = setInterval(align, 250), end = setTimeout(() => letGo(), HOLD);
    const off = () => { letGo = () => {}; watch?.disconnect(); clearInterval(tick); clearTimeout(end); for (const t of GO) document.removeEventListener(t, off, true); };
    letGo = off;
    for (const t of GO) document.addEventListener(t, off, { capture: true, passive: true });
    aim(); align(); watch?.observe(document.querySelector('main'));
  }
  // The tab may still be loading, so look for the line until it is there.
  async function land(e, d, m) {
    const my = ++trip, tab = d.tab();
    if (!e.key && !e.sel) return;
    for (let i = 0, older = 0; i < 200 && my === trip && d.tab() === tab; i++) {
      const el = lineOf(e);
      if (el) return settle(e, m, el);
      const more = document.querySelector('#gkMore');
      if (more && !more.hidden && !more.disabled && older < 8) { older++; more.click(); }
      await new Promise((r) => setTimeout(r, 150));
    }
  }

  // ---------- the box ----------
  function start(d) {
    const btn = document.querySelector('#searchBtn'), box = document.querySelector('#searchBox');
    if (!btn || !box) return;
    const input = box.querySelector('input'), out = box.querySelector('#searchOut'), foot = box.querySelector('#searchFoot'), pick = box.querySelector('#searchIn');
    const store = new Map(); // source -> { rows, at, busy, failed }
    const key = (s) => s.id || s.tab; // Comments and Unique stand on the Brief's tab but are lists of their own
    let list = [], here = [], picks = [], hits = [], wide = new Set(), timer = 0;

    let only = false;
    try { only = localStorage.getItem('searchIn') === 'tab'; } catch { /* no storage: Everything */ }
    function sync() {
      const name = d.tabName(d.tab());
      pick.hidden = d.oneTab;
      pick.innerHTML = [['tab', `This tab: ${d.esc(name)}`], ['all', 'Everything']].map(([k, t]) => `<button type="button" data-in="${k}" aria-pressed="${(k === 'tab') === only}">${t}</button>`).join('');
      input.placeholder = d.oneTab ? 'Search this page' : only ? `Search ${name}` : 'Search the dashboard';
    }
    async function fill() {
      list = sources(d);
      await Promise.all(list.filter((s) => !only || s.tab === d.tab()).map(async (s) => {
        const was = store.get(key(s)) || {};
        if (was.busy || (was.rows && Date.now() - was.at < FRESH)) return;
        store.set(key(s), { ...was, busy: true, failed: false });
        try { store.set(key(s), { rows: await s.load(), at: Date.now() }); } catch { store.set(key(s), { ...was, busy: false, failed: true }); }
        if (!box.hidden) draw();
      }));
    }
    const when = (e) => {
      if (!/^\d{4}-\d\d-\d\d/.test(e.d || '')) return '';
      const day = e.d.slice(0, 10), year = day.slice(0, 4) === d.today().slice(0, 4) ? '' : ` ${day.slice(0, 4)}`;
      return `<b>${day === d.today() ? 'Today' : d.esc(d.dayLabel(day)) + year}</b>${e.clock ? ` ${d.sgtTime(e.at).slice(11, 16)}` : ''}`;
    };
    function draw() {
      const m = matcher(input.value), now = d.tab();
      hits = [];
      if (!m) { out.innerHTML = ''; return note(); }
      const row = (e) => { hits.push(e); const text = typeof e.text === 'function' ? e.text() : e.text;
        return `<button type="button" class="sr-hit" data-hit="${hits.length - 1}"><span class="sr-meta">${[when(e), d.esc(e.from || ''), d.esc(e.head || '')].filter(Boolean).join(' · ')}</span><span>${snippet(text, m, d.esc)}</span></button>`; };
      const groups = list.map((s) => {
        const mine = s.tab === now, rows = store.get(key(s))?.rows || [];
        let found = rows.filter((e) => m.test(e.words || e.text));
        const place = (e) => (e.head && m.test(e.head) ? 0 : 1);
        // Newest first; lists of one date (Movers, Attention, Countries) keep their own order.
        if (!s.whole) found.sort((a, b) => String(b.d).localeCompare(String(a.d)) || String(b.at || '').localeCompare(String(a.at || '')) || place(a) - place(b));
        if (mine && !s.id) { const seen = new Set(rows.map((e) => e.key)); if (!s.whole || !rows.length) found = [...here.filter((e) => m.test(e.text) && !seen.has(e.key)), ...found]; }
        return { id: key(s), name: s.name, mine, found };
      });
      if (!list.some((s) => s.tab === now)) groups.unshift({ id: now, name: d.tabName(now), mine: true, found: here.filter((e) => m.test(e.text)) });
      groups.sort((a, b) => Number(b.mine) - Number(a.mine));
      if (only && !d.oneTab) {
        groups.splice(0, groups.length, ...groups.filter((g) => g.mine));
        groups[list.some((s) => s.tab === now) ? 'push' : 'unshift']({ id: 'picks', name: 'Lists and buttons', found: picks.filter((e) => m.test(e.text)) });
      }
      const own = only && finder(), tabs = d.oneTab || only ? [] : d.tabs().filter((t) => m.test(t.name));
      out.innerHTML = (own ? `<div class="sr-tabs"><button type="button" class="pill" data-own>Find “${d.esc(flat(input.value))}” in the full History list</button></div>` : '') + (tabs.length ? `<div class="sr-tabs">${tabs.map((t) => `<button type="button" class="pill" data-tab-go="${d.esc(t.id)}">Open ${d.esc(t.name)}</button>`).join('')}</div>` : '')
        + groups.filter((g) => g.found.length).map((g) => {
          const n = wide.has(g.id) || (only && g.mine) ? MANY : FEW, left = g.found.length - n;
          return `<section><h3>${d.esc(g.name)}${g.mine ? ' <span class="muted small">this tab</span>' : ''} <span class="muted small">${g.found.length}</span></h3>${g.found.slice(0, n).map(row).join('')}${
            left > 0 ? (n === MANY ? `<p class="muted small">${left} more. Add a word to narrow it.</p>` : `<button type="button" class="linkbtn" data-wide="${d.esc(g.id)}">Show more (${left})</button>`) : ''}</section>`;
        }).join('');
      if (!hits.length && !tabs.length) out.insertAdjacentHTML('beforeend', `<p class="muted">${list.some((s) => (!only || s.tab === now) && store.get(key(s))?.busy) ? 'Looking…'
        : only && !d.oneTab ? `Nothing found on ${d.esc(d.tabName(now))}. <button type="button" class="linkbtn" data-in="all">Search everything</button>` : 'Nothing found.'}</p>`);
      note();
    }
    function note() {
      const mine = list.find((s) => s.tab === d.tab());
      const names = (f) => list.filter((s) => (!only || s === mine) && f(store.get(key(s)) || {})).map((s) => s.name).join(', ');
      const busy = names((x) => x.busy), failed = names((x) => x.failed);
      foot.textContent = (busy ? `Still loading: ${busy}. ` : '') + (failed ? `Could not load: ${failed}. ` : '')
        + (d.oneTab ? 'Searches this page.' : only ? (mine ? `Searches ${mine.says ? `${mine.says}, and the page as it is open now` : `all of ${mine.name}`}.${mine.says ? ' For an older day, open it first.' : ''}`
          : `Searches ${d.tabName(d.tab())} as it is open now: its text, tables, lists and buttons, not the drawings. For another view or market, open it first.`) : `Searches the open tab, and the last ${DAYS} editions of ${d.share ? '' : 'the Brief, '}Grok, YouTube, Podcast, Substack and Deep dives. Movers, Attention, Countries${d.share ? '' : ', Themes, Research'} and Trades are searched whole. For an older day, or any other tab, open it first.`);
    }
    function open() {
      here = screen().flatMap(lines).map((l) => ({ from: 'On screen', head: l.head, text: l.text, key: keyOf(l.text), go: () => {} }));
      picks = controls();
      wide = new Set(); sync(); letGo(); trip++;
      box.hidden = false; btn.setAttribute('aria-expanded', 'true');
      input.focus(); input.select(); // in the same tap, or a phone keeps its keyboard shut
      draw(); fill(); note();
    }
    function close(back = true) { box.hidden = true; btn.setAttribute('aria-expanded', 'false'); if (back) btn.focus({ preventScroll: true }); }

    btn.onclick = () => (box.hidden ? open() : close());
    box.querySelector('form').onsubmit = (e) => { e.preventDefault(); clearTimeout(timer); draw(); input.blur(); };
    input.oninput = () => { clearTimeout(timer); wide = new Set(); timer = setTimeout(draw, 150); };
    box.onclick = (e) => {
      const hit = e.target.closest('[data-hit]'), more = e.target.closest('[data-wide]'), tab = e.target.closest('[data-tab-go]'), side = e.target.closest('[data-in]');
      if (hit) { const x = hits[hit.dataset.hit], m = matcher(input.value); close(false); letGo(); paint([]); x.go(); land(x, d, m); }
      else if (side) {
        only = side.dataset.in === 'tab'; wide = new Set();
        try { localStorage.setItem('searchIn', side.dataset.in); } catch { /* not kept */ }
        sync(); input.focus(); fill(); draw();
      }
      else if (e.target.closest('[data-own]')) { const f = finder(); close(false); if (f) { show(f); fillIn(f, flat(input.value)); } }
      else if (more) { wide.add(more.dataset.wide); draw(); }
      else if (tab) { close(false); window.scrollTo(0, 0); d.goTab(tab.dataset.tabGo); }
      else if (e.target === box || e.target.closest('[data-close]')) close();
    };
    document.addEventListener('keydown', (e) => {
      if (e.key === 'Escape' && !box.hidden) return close();
      const typing = e.target.closest?.('input,textarea,select,[contenteditable]');
      if (box.hidden && btn.offsetParent && ((e.key === '/' && !typing && !e.metaKey && !e.ctrlKey && !e.altKey) || (e.key.toLowerCase() === 'k' && (e.metaKey || e.ctrlKey)))) { e.preventDefault(); open(); }
    });
  }
  window.MacroDeskSearch = { start, _test: { lines, matcher, snippet, keyOf } };
})();
