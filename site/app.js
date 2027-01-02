/* Macro Desk — reads only the email-gated dash_* RPCs. Everything shown is what the
   routines wrote at the time; live marks come from the hourly dash-mark job. */
(function start(query) {
  // Run first in the head. Keep the existing RPC argument only in this closure. A link that also asks for a code gets its key
  // back in the address at the gate (keepKey), so a home screen icon, a bookmark or a reload opens it.
  const qs = query || new URLSearchParams(location.search);
  if (!query && qs.has('k')) {
    const clean = new URL(location.href);
    clean.searchParams.delete('k');
    history.replaceState(history.state, '', clean.href);
  }
  if (document.readyState === 'loading' && !document.body) {
    document.addEventListener('DOMContentLoaded', () => start(qs), { once: true });
    return;
  }
  const cfg = window.DASH_CONFIG;
  function readWithLimit(input, options = {}) {
    const stop = new AbortController(), signal = options.signal || input.signal;
    const cancel = () => stop.abort();
    if (signal?.aborted) cancel();
    else signal?.addEventListener('abort', cancel, { once: true });
    // Keep the limit active while the caller consumes the response body.
    setTimeout(() => { signal?.removeEventListener('abort', cancel); cancel(); }, 30000);
    return fetch(input, { ...options, signal: stop.signal });
  }
  window.MacroDeskRead = readWithLimit;
  const sb = window.supabase.createClient(cfg.supabaseUrl, cfg.supabaseKey, {
    auth: { persistSession: true }, global: { fetch: readWithLimit }
  });
  const $ = (s) => document.querySelector(s);
  // --topbar-h: height of the sticky top bar, so frozen table headers (Trades) size their scroll box below it.
  (() => {
    const bar = document.querySelector('.topbar');
    if (!bar || typeof bar.getBoundingClientRect !== 'function' || !document.documentElement?.style) return;
    const set = () => document.documentElement.style.setProperty('--topbar-h', `${Math.ceil(bar.getBoundingClientRect().height)}px`);
    set();
    if (window.ResizeObserver) new ResizeObserver(set).observe(bar); else window.addEventListener('resize', set);
  })();
  const store = (k, v) => { try { if (v === undefined) return localStorage.getItem(k); localStorage.setItem(k, v); } catch { return null; } };

  // Share links: ?view=countries (public data, no sign-in) and ?view=themes&k=<key> (themes only, key-gated RPCs).
  // Both run this same file, so every change to those tabs shows on the share links too.
  // ?view=trades&k=<key> (own key) also needs an 8-character code from the owner once per device (tradesGate).
  // ?view=all&k=<key> (own key, 2 Dec 2026): the dashboard as the owner sees it signed in (his ask, 28 Dec 2026), read only, behind the
  // same name + code gate; each read goes through dash_share_all, which only calls the read functions it names (067). What it does
  // not have: History, Admin (who has access, the codes, Revoke), anything that writes. So a new view needs no line for this link: test ONE for the
  // links that show one tab, and SHARE only for what stays with his sign-in.
  // ?view=cftc (12 Dec 2026): the CFTC tab alone, name-gated like Vol and Hybrid (public CFTC data, no key needed).
  // ?view=scan&k=<key> (own key, 6 Dec 2026): "Technicals scan", the Technicals tab alone behind the same name + code gate.
  // ?view=th&k=<key> (own key, 16 Dec 2026): the Themes tab alone behind the same name + code gate; reads send
  // '<key>.<device>' to the Themes share functions, which accept it only for an approved device (migration 043).
  // The bare Analogs link uses sign-in. A keyed link uses the full-dashboard gate
  // and opens only this tab. The existing credential still grants dashboard access.
  const analogLink = qs.get('view') === 'analogs';
  const TH = qs.get('view') === 'th';
  const SHARE = analogLink && qs.has('k') ? 'analogs' : TH ? 'themes'
    : ['countries', 'hybrid', 'vol', 'technicals', 'cftc', 'themes', 'grok', 'trades', 'all', 'scan'].includes(qs.get('view')) ? qs.get('view') : null;
  const shareKey = qs.get('k') || '';
  qs.delete('k');
  const ALL = SHARE === 'all';
  const ONE = !!SHARE && !ALL; // a link that shows one tab
  const SCAN = SHARE === 'scan';
  const ANALOGS = SHARE === 'analogs';
  let analogApproved = false;
  // History has no sharing mode. Never restore it implicitly, even on the full-dashboard link.
  const lastTab = store('tab');
  // ?tab=<id> opens one tab for the signed-in reader, and &study=<id> one study, whoever made it (owner's ask, 28 Dec 2026: every source of a
  // News entry is a link, so a desk study or a desk figure links to its place here). It has no key and shares nothing.
  const askedTab = (ALL ? !['history', 'admin'].includes(qs.get('tab')) : !SHARE && !qs.has('view')) && /^[a-z0-9]{1,20}$/.test(qs.get('tab') || '') &&
    document.querySelector(`#mainTabs [data-tab="${qs.get('tab')}"], .subtabs [data-tab="${qs.get('tab')}"]`) ? qs.get('tab') : null;
  const askedStudy = askedTab === 'research' ? (qs.get('study') || '').trim().slice(0, 60) : '';
  if (askedStudy) window.MacroDeskStudies.aim(['gemini', 'opus'].includes(qs.get('by')) ? qs.get('by') : 'codex', askedStudy);
  // &at=SILVER names the market a News link speaks of; the tab opens at its row (desk-links.js, owner's ask, 30 Dec 2026).
  let askedRow = askedTab && askedTab !== 'research' ? window.MacroDeskLinks?.open(askedTab, qs.get('at')) : null;
  // ?tab=youtube&show=<id of the video, or Apple's number of the episode>&d=<day>: items 29 and 30 of News open that show's summary (owner's ask, 1 Jan 2027).
  let askedShow = ['youtube', 'podcast'].includes(askedTab) && window.MacroDeskLinks?.isShow(qs.get('show')) ? { tab: askedTab, key: qs.get('show'), d: /^\d{4}-\d\d-\d\d$/.test(qs.get('d') || '') ? qs.get('d') : null } : null;
  if (askedShow) { const { tab, key } = askedShow; askedRow = () => window.MacroDeskLinks.landShow(tab, key); }
  // &chart=US10Y ("Price chart" under a News entry) opens that market's chart in Analogs, not the last one looked at.
  if (analogLink && /^[A-Z0-9_]{1,32}$/.test(qs.get('chart') || '')) window.MacroDeskAttention?.aim('analogs', { id: qs.get('chart'), x: {} });
  const initialTab = askedTab ? askedTab : analogLink ? 'analogs' : qs.get('view') === 'history' ? 'history'
    : (['history', 'admin', 'themestest'].includes(lastTab) ? null : lastTab === 'next48' ? 'attention' : lastTab);
  const state = { tab: (ALL ? null : SCAN ? 'technicals' : SHARE) || initialTab || 'themes', model: store('model') || 'fable', sub: store('sub') || 'entered', tfilter: store('tfilter') || 'open', period: store('period') === 'ytd' ? 'ytd' : 'itd', tview: ['list', 'others'].includes(store('tview')) ? store('tview') : 'stats', tsort: (() => { try { return JSON.parse(store('tsort') || 'null'); } catch { return null; } })(), tcol: (() => { try { return JSON.parse(store('tcol') || 'null') || {}; } catch { return {}; } })(), asof: null, index: null, date: null, trades: {}, open: new Set() };
  // The pages on News, from 28 Dec 2026 (his words that day): writers on one set of notes, each button from its first page.
  // Hidden here and among the readers of Sources, nothing deleted: Carbon since 29 Dec ("the carbon part of the subtabs we can
  // hide") and Antigravity since 30 Dec ("we can even hide the anti-gravity"; it checks the pages now),
  // Grok's page too ("we can discontinue with the Grok page also"; the Grok tab stays), and Codex's ("only Opus and Neon"). To bring one back, take
  // it out of HIDDEN and put its reader into READERS here and into the readers in search.js. Hybrid (Antigravity + Opus, 24 to
  // 28 Dec) left News on 28 Dec, 17:29 SGT; its pages stay under Sources, Older pages, with Opus alone, Fable and the others.
  // Trades and Questions keep Fable, Opus and Gemini, so the signed-in view keeps the choices apart. A link with one tab keeps
  // its one switch.
  const HYBRID = 'antigravity_opus_writer', TRIAL = ['opus_writer', 'neon_writer', 'fable_writer', 'grok_writer', 'codex_writer', 'antigravity_writer'];
  const CARBON = 'carbon', HIDDEN = [CARBON, 'antigravity_writer', 'grok_writer', 'codex_writer'], DAILY = TRIAL.filter((m) => !HIDDEN.includes(m));
  const MAILED = [...DAILY, ...HIDDEN, HYBRID], OLDER = [HYBRID, 'fable', 'opus', 'gemini'], BOOKS = ['fable', 'opus', 'gemini'];
  const NEON = 'neon_writer'; // its page stands under Sources, Neon news, since 1 Jan 2027, 18:07 SGT (his words: "we can hide that neon thing entirely. Maybe we can put it in the sources tab, neon news")
  const PAGE_TABS = ['themes', 'neonnews', 'olderpages', 'comparison'], MAIN = DAILY.filter((m) => m !== NEON);
  const picked = (key, list, other) => list.includes(store(key)) ? store(key) : other;
  // A new visit opens Opus 5.6; a reload on the same day stays on the page he was reading.
  const visit = (v) => { try { const day = new Date(Date.now() + 288e5).toISOString().slice(0, 10), [page, on] = (sessionStorage.getItem('page') || '').split(' '); return v ? sessionStorage.setItem('page', `${v} ${day}`) : on === day ? page : null; } catch { return null; } };
  if (!ONE) { state.page = MAIN.includes(visit()) ? visit() : MAIN[0]; state.old = picked('older', OLDER, 'fable'); state.book = picked('model', BOOKS, 'fable'); }
  else if (PAGE_TABS.includes(state.tab) || ['debates', 'tradeideas'].includes(state.tab)) state.tab = 'themes';
  const onThemes = () => PAGE_TABS.includes(state.tab), ownThemes = () => !ONE && onThemes();
  const onBrief = () => !ONE && state.tab === 'themes';
  const pageModel = () => state.tab === 'neonnews' ? NEON : state.tab === 'olderpages' ? state.old : state.tab === 'comparison' ? 'compare' : state.page;

  // Top-level tab buttons plus the sub-tab rows; every tab keeps its own data-tab and share link. Search stands among them
  // before Sources (his ask, 26 Dec 2026), but it is no tab: search.js opens it over the page.
  const TAB_BUTTONS = '#mainTabs button:not(#searchBtn), .subtabs button';
  // Groups (owner's asks 19 and 21 Dec 2026): each group button opens its own sub-tab row and reopens
  // the tab used last in it. Since 1 Jan 2027 (his asks) everything he looks up rather than reads daily stands in Sources: Deep dives, Studies, Asia flows, Health (last),
  // YouTube, Podcast, and Analytics as a group inside it (`in`), with its own row in his order of 31 Dec 2026: Movers, Watch, Seasonality, Trend,
  // CFTC, Technicals, then the others as they stood. Sources reopens the tab used last in either row. Next 48h left Sources on 26 Dec 2026 (his yes: Watch opens on Next 2 days). Trades sits last
  // under Analytics since 22 Dec 2026 (his ask: no new trades for now, so the page is for looking up open ones).
  const GROUPS = {
    analytics: { in: 'sources', row: 'analyticsTabs', tabs: ['movers', 'attention', 'seasonality', 'trend', 'cftc', 'technicals', 'positioning', 'history', 'hybrid', 'vol', 'maps', 'analogs', 'drivers', 'trades'] },
    sources: { row: 'sourceTabs', tabs: ['deepdive', 'research', 'asiaflows', 'youtube', 'podcast', 'altdata', 'substack', 'voices', 'review', 'questions', 'miltonberg', 'countries', 'neonnews', 'olderpages', 'comparison', 'health'] },
  };
  const groupOf = (tab) => Object.keys(GROUPS).find((g) => GROUPS[g].tabs.includes(tab)) || null;
  // The groups open for a tab: its own and the one that one stands in.
  const groupsOf = (tab) => { const g = groupOf(tab); return g ? [g, GROUPS[g].in].filter(Boolean) : []; };
  const inGroup = (g) => [g, ...Object.keys(GROUPS).filter((x) => GROUPS[x].in === g)].flatMap((x) => GROUPS[x].tabs);
  // The digests he reads after News: what stands before their first words waits behind "Notes & data" (his ask, 30 Dec 2026).
  const DIGESTS = ['podcast', 'youtube'], onDigest = () => !ONE && DIGESTS.includes(state.tab);

  document.addEventListener('keydown', event => {
    const el = event.target;
    if (event.defaultPrevented || event.altKey || event.metaKey || event.ctrlKey ||
        (event.key !== 'Enter' && event.key !== ' ') || el.tabIndex !== 0 ||
        !el.matches('tr.click, th.sortable, th.tl-th, b.tl-name, .cty-row, .ss-id, .history-curves tbody tr')) return;
    event.preventDefault();
    if (event.repeat) return;
    const root = el.closest('section, dialog') || document;
    const key = ['sort','id','gk','k','sid','pick','jump'].find(k => Object.hasOwn(el.dataset,k));
    el.click();
    if (key && !el.isConnected) {
      const peers = root.querySelectorAll(el.localName + '[data-' + key + ']');
      Array.from(peers).find(x => x.dataset[key] === el.dataset[key] && x.tabIndex === 0)?.focus({preventScroll:true});
    }
  });

  // ---------- helpers ----------
  // The trade-block sub-tabs need dash_digest, which the standalone Trades share link does not carry.
  const DESK_OK = () => SHARE !== 'trades' && !!window.MacroDeskTradeDesk;
  const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const n = (v) => (v == null || v === '' ? null : Number(v));
  const fmt = (v, d = 2) => (n(v) == null || Number.isNaN(n(v)) ? '—' : n(v).toFixed(d));
  const fmtR = (v) => (n(v) == null ? '—' : `${n(v) >= 0 ? '+' : ''}${n(v).toFixed(2)}R`);
  const cls = (v) => (n(v) == null ? '' : n(v) > 0 ? 'pos' : n(v) < 0 ? 'neg' : '');
  // Carded levels print exactly as written; only computed prices (live marks) are rounded.
  const lvl = (v) => { const x = n(v); if (x == null) return '—'; return String(+x.toPrecision(10)); };
  // A trade's price at the instrument's own quoting precision (owner's ask 21 Dec 2026: no 7583.97998). US Treasury
  // futures in 32nds (106-06+), FX at pip precision (5 dp, 3 for JPY pairs and other big figures), yields 3 dp,
  // everything else 2 dp. Off-grid bond levels fall back to 3 dp rather than a wrong tick.
  const T32 = /^(ZN|ZB|ZF|ZT|UB|TN)[A-Z]\d{2}(\.CBT)?$|^(ZN|ZB|ZF|ZT|UB|TN)=F$/i;
  const in32 = (x) => {
    const w = Math.floor(x + 1e-9), f = (x - w) * 32, k = Math.floor(f + 1e-9), e = Math.round((f - k) * 8);
    if (Math.abs((f - k) * 8 - e) > 1e-6 || e === 8) return null;
    return `${w}-${String(k).padStart(2, '0')}${['', '1', '2', '3', '+', '5', '6', '7'][e]}`;
  };
  const pxDp = (x, t) => {
    const p = String(t?.proxy || '').trim(), a = Math.abs(x), fx = /=X$/i.test(p) || /^fx/i.test(String(t?.asset_class || ''));
    if (fx) return /JPY/i.test(p) || a >= 20 ? (a >= 1000 ? 2 : 3) : 5;
    if (/rates|yield|10y|2y|bund|jgb/i.test(String(t?.asset_class || '') + ' ' + p) && a < 20) return 3;
    return a < 10 ? 3 : 2;
  };
  const lvlT = (v, t) => {
    const x = n(v); if (x == null) return '—'; if (!Number.isFinite(x)) return esc(String(v));
    if (T32.test(String(t?.proxy || '').trim())) { const q = in32(x); if (q) return q; return x.toFixed(3); }
    return x.toFixed(pxDp(x, t));
  };
  const px = (v) => { const x = n(v); if (x == null) return '—'; const a = Math.abs(x); return a >= 1000 ? x.toFixed(1) : a >= 10 ? x.toFixed(2) : a >= 1 ? x.toFixed(3) : x.toFixed(4); };
  const avg = (arr, f) => (arr.length ? arr.reduce((a, x) => a + f(x), 0) / arr.length : null);
  let seq = 0; // guards against a slow response overwriting a newer view
  const dirTxt = (d) => (d == null ? '—' : Number(d) > 0 ? 'Long' : 'Short');
  const dayLabel = (d) => new Date(d + 'T00:00:00Z').toLocaleDateString('en-GB', { weekday: 'short', day: 'numeric', month: 'short', timeZone: 'UTC' });
  const ago = (ts) => { if (!ts) return ''; const m = Math.round((Date.now() - new Date(ts).getTime()) / 60000); return m < 60 ? `${m}m ago` : m < 2880 ? `${Math.round(m / 60)}h ago` : `${Math.round(m / 1440)}d ago`; };
  const SHARE_RPC = SHARE === 'trades' ? { dash_trades: 'dash_share_trades' }
    : { dash_index: 'dash_share_index', dash_digest: 'dash_share_digest', dash_feed_index: 'dash_share_feed_index', dash_feed: 'dash_share_feed' };
  let tradesDevice = '';
  // An approval of the whole-dashboard link lasts 15 days (migration 068) and can be revoked. On a page still open then, a read that
  // is refused brings back the code page and waits for it. Not on a tab nobody looks at: each request mails the owner a code.
  let opened = false, asking = null;
  const allRpc = async (fn, args) => {
    const read = () => sb.rpc('dash_share_all', { p_k: shareKey, p_device: tradesDevice, p_fn: fn, p_args: args || {} });
    let r = await read();
    if (r.error?.message === 'not authorised' && opened && !document.hidden) {
      asking = asking || tradesGate().catch(() => false).then((ok) => { opened = ok; if (ok) $('#app').hidden = false; asking = null; return ok; });
      if (await asking) r = await read();
    }
    if (r.error) throw r.error;
    return r.data;
  };
  const rpc = async (fn, args) => {
    if (ANALOGS) throw new Error('No dashboard reads on this view');
    if (ALL) return allRpc(fn, args);
    if (SHARE) { if (!SHARE_RPC[fn]) throw new Error('not shared'); fn = SHARE_RPC[fn]; args = { p_k: TH ? `${shareKey}.${tradesDevice}` : shareKey, ...(SHARE === 'trades' ? { p_device: tradesDevice } : {}), ...(args || {}) }; }
    const { data, error } = await sb.rpc(fn, args); if (error) throw error; return data;
  };

  // ---------- theme (light/dark) ----------
  const isDark = () => { const t = document.documentElement.dataset.theme; return t ? t === 'dark' : matchMedia('(prefers-color-scheme: dark)').matches; };
  const applyTheme = (t) => { if (t) document.documentElement.dataset.theme = t; else delete document.documentElement.dataset.theme; adaptAll(); };
  // Light is the default so the page reads exactly like the emails; the toggle remembers a dark choice.
  $('#themeToggle').onclick = () => { const t = isDark() ? 'light' : 'dark'; store('theme2', t); applyTheme(t); };

  // The digests colour highlights and text for a white page. On the dark theme a light inline
  // background becomes a translucent tint of the same hue (text stays light) and a dark inline
  // text colour is lifted; the original style is kept, so the light theme shows the email as sent.
  const ctx = document.createElement('canvas').getContext('2d');
  const rgbOf = (v) => {
    ctx.fillStyle = '#000'; ctx.fillStyle = v.trim(); const s = ctx.fillStyle;
    if (s[0] === '#') return [1, 3, 5].map((i) => parseInt(s.slice(i, i + 2), 16));
    const m = s.match(/[\d.]+/g); return m && !(m[3] === '0') ? m.slice(0, 3).map(Number) : null;
  };
  const hsl = ([r, g, b]) => {
    r /= 255; g /= 255; b /= 255;
    const mx = Math.max(r, g, b), mn = Math.min(r, g, b), l = (mx + mn) / 2, d = mx - mn;
    if (!d) return [0, 0, l];
    const s = d / (1 - Math.abs(2 * l - 1));
    const h = mx === r ? ((g - b) / d) % 6 : mx === g ? (b - r) / d + 2 : (r - g) / d + 4;
    return [(h * 60 + 360) % 360, s, l];
  };
  function adapt(el) {
    if (el.dataset.s0 === undefined) el.dataset.s0 = el.getAttribute('style') || '';
    el.setAttribute('style', el.dataset.s0);
    el.classList.remove('hl');
    if (!isDark()) { lightFix(el); return; }
    const bg = el.style.backgroundColor || el.style.background;
    const c = bg && rgbOf(bg);
    if (c) {
      const [h, s, l] = hsl(c);
      // A light highlight becomes coloured text on a faint tint of the same hue: the meaning
      // (green = stance change, yellow = odds moved, red = new scenario, blue = read) stays, the block goes.
      if (l > 0.5) {
        el.style.background = '';
        if (s < 0.15) { el.style.backgroundColor = 'rgba(255,255,255,0.04)'; } else {
          const hh = h.toFixed(0), ss = Math.round(Math.min(0.8, s) * 100);
          el.style.backgroundColor = `hsla(${hh}, ${ss}%, 55%, 0.09)`;
          if (!el.style.color) el.style.color = `hsl(${hh}, ${ss}%, 80%)`;
          el.classList.add('hl');
        }
      }
    }
    const fg = el.style.color && rgbOf(el.style.color);
    if (fg) {
      const [h, s, l] = hsl(fg);
      if (l < 0.6) el.style.color = s < 0.15 ? (l < 0.35 ? '' : `hsl(0, 0%, ${Math.round((1 - l) * 100)}%)`) : `hsl(${h.toFixed(0)}, ${Math.round(s * 100)}%, 72%)`;
    }
  }
  // The reverse, on the light theme (2 Dec 2026: Gemini Neon printed a dark-theme email, body text #e2e8f0, links
  // #38bdf8, faint on white). Text too light for a white page is darkened: a near-white grey takes the page ink, a
  // light hue keeps its hue at 32% lightness. Mid greys (Fable's #999 quiet lines) and light text on a dark inline
  // background (header bars, badges) are left as sent.
  const bgOf = (e) => { const st = e.dataset?.s0 ?? e.getAttribute?.('style') ?? ''; const m = st.match(/background(?:-color)?\s*:\s*([^;]+)/i); return m && rgbOf(m[1]); };
  function lightFix(el) {
    // A dark panel stays dark; text it would inherit from the page (near-black) is set light.
    const b0 = bgOf(el);
    if (b0 && hsl(b0)[2] < 0.3 && !el.style.color) el.style.color = '#e5e7eb';
    const fg = el.style.color && rgbOf(el.style.color);
    if (!fg) return;
    const [h, s, l] = hsl(fg);
    if (!(s < 0.25 ? l > 0.7 : l > 0.55)) return;
    for (let e = el; e && e.nodeType === 1 && !e.classList.contains('card'); e = e.parentElement) {
      const b = bgOf(e); if (b) { if (hsl(b)[2] < 0.5) return; break; }
    }
    el.style.color = s < 0.25 ? 'inherit' : `hsl(${h.toFixed(0)}, ${Math.round(Math.min(s, 0.85) * 100)}%, 32%)`;
  }
  const SEL = '[style*="background"], [style*="color"]';
  const adaptIn = (root) => { if (root.matches?.(SEL)) adapt(root); root.querySelectorAll?.(SEL).forEach(adapt); };
  function adaptAll() { if (document.body) adaptIn(document.body); }
  new MutationObserver((ms) => ms.forEach((m) => m.addedNodes.forEach((n) => n.nodeType === 1 && adaptIn(n))))
    .observe(document.body, { childList: true, subtree: true });
  matchMedia('(prefers-color-scheme: dark)').addEventListener?.('change', adaptAll);
  applyTheme(store('theme2') || 'light');

  // ---------- auth ----------
  async function boot() {
    if (SHARE) return bootShare();
    const status = $('#sessionStatus');
    $('#login').hidden = true;
    status.hidden = false;
    const showLogin = message => {
      status.hidden = true;
      $('#app').hidden = true;
      $('#login').hidden = false;
      $('#loginMsg').textContent = message;
    };
    let session, timer;
    try {
      const limit = new Promise((_, reject) => { timer = setTimeout(() => reject(new Error()), 20000); });
      const result = await Promise.race([sb.auth.getSession(), limit]);
      if (result.error) throw result.error;
      session = result.data.session;
    } catch { return showLogin('Could not check your session. Please sign in again.'); }
    finally { clearTimeout(timer); }
    if (!session) return showLogin('Sign in to continue. An earlier session may have expired.');
    status.textContent = 'Opening the dashboard…';
    try {
      const [index] = await Promise.all([rpc('dash_index'), loadPages()]);
      if (!Array.isArray(index?.digests)) throw new Error();
      state.index = index;
      indexAt = Date.now();
    } catch (e) {
      if (e?.code === 'PGRST301' || /JWT expired/i.test(e?.message))
        return showLogin('Your session expired. Please sign in again.');
      showLogin(e?.message === 'not authorised'
        ? 'This account does not have access. Sign in with another account or sign out.'
        : 'Could not load your dashboard. Reload the page to try again, or sign out.');
      const exit = document.createElement('button');
      exit.type = 'button';
      exit.textContent = 'Sign out';
      exit.onclick = signOut;
      $('#loginMsg').append(' ', exit);
      return;
    }
    status.hidden = true;
    $('#app').hidden = false;
    syncChrome(); samePlace(); render(); landAsked();
  }
  // Once, and not after a reload of the same visit: his own place counts then (place.js).
  function landAsked() {
    const go = askedRow; askedRow = null;
    if (performance.getEntriesByType?.('navigation')[0]?.type === 'reload') return;
    if (go) go(); else if (askedStudy) window.MacroDeskLinks?.landOn('research', ['LINK']);
  }
  // Countries share link: a visitor types a name once per device (no password); the name shows top left
  // and each open is logged for the owner (dash_country_visit). Not security, just who is looking.
  function nameGate() {
    let dev = store('visitorDevice');
    if (!dev || dev.length < 16) {
      dev = (window.crypto?.randomUUID ? crypto.randomUUID() : `${Math.random()}${Math.random()}`).replace(/[^0-9a-z]/gi, '').slice(0, 32);
      store('visitorDevice', dev);
    }
    // One log for all three share links: Countries rows keep the bare name; Themes and Grok opens are tagged
    // " · Themes" / " · Grok" on their own row (device id prefixed), so no new table is needed.
    const tag = SHARE === 'countries' ? '' : ` · ${{ themes: 'Themes', hybrid: 'Hybrid', vol: 'Vol', technicals: 'Technicals', cftc: 'CFTC' }[SHARE] || 'Grok'}`;
    const log = (name) => sb.rpc('dash_country_visit', { p_name: name.slice(0, Math.min(50, 60 - tag.length)) + tag, p_device: (SHARE === 'technicals' ? 'ta-' : tag ? SHARE[0] : '') + dev }).then(() => {}, () => {});
    const show = (name) => { const t = $('#visitorTag'); t.textContent = name; t.title = `Opened as ${name}`; t.hidden = false; };
    const saved = (store('visitorName') || '').trim();
    if (saved) { show(saved); log(saved); return Promise.resolve(); }
    $('#app').hidden = true; $('#nameGate').hidden = false;
    setTimeout(() => $('#visitorName')?.focus(), 50);
    return new Promise((resolve) => {
      $('#nameForm').onsubmit = (e) => {
        e.preventDefault();
        const name = $('#visitorName').value.replace(/\s+/g, ' ').trim().slice(0, 60);
        if (!name) { $('#nameMsg').textContent = 'Enter your name to continue.'; return; }
        store('visitorName', name);
        $('#nameGate').hidden = true;
        show(name); log(name); resolve();
      };
    });
  }
  // Trades share link: name once, then an 8-character code that only the owner receives (by email and in his
  // visitor list). The server approves this device when the code matches; every later open is checked there.
  // The home screen saves the address as it stands, and a home screen app cannot read what the browser stored. So the key of a
  // link that also asks for a code goes back into the address (owner's ask, 31 Dec 2026). The key opens nothing without an
  // approved device. The Themes and Grok links open with the key alone: theirs stays out.
  function keepKey() {
    const full = new URL(location.href);
    full.searchParams.set('k', shareKey);
    history.replaceState(history.state, '', full.href);
  }
  async function tradesGate() {
    keepKey();
    const ACC = ALL || ANALOGS ? 'dash_all_access' : SCAN ? 'dash_scan_access' : TH ? 'dash_th_access' : 'dash_trades_access', UNL = ALL || ANALOGS ? 'dash_all_unlock' : SCAN ? 'dash_scan_unlock' : TH ? 'dash_th_unlock' : 'dash_trades_unlock';
    tradesDevice = store('tradesDevice') || '';
    if (tradesDevice.length < 24) {
      tradesDevice = (window.crypto?.randomUUID ? crypto.randomUUID() + crypto.randomUUID() : `${Math.random()}${Math.random()}${Math.random()}`).replace(/[^0-9a-z]/gi, '').slice(0, 48);
      store('tradesDevice', tradesDevice);
    }
    const call = async (fn, extra) => {
      const r = await sb.rpc(fn, { p_k: shareKey, p_device: tradesDevice, ...extra });
      if (r.error?.message === 'not authorised') return 'denied';
      if (r.error) throw r.error;
      return r.data;
    };
    const stop = (msg) => { $('#app').hidden = true; $('#nameGate').hidden = true; $('#codeGate').hidden = false; $('#codeForm').innerHTML = `<h1>Macro Desk</h1><p class="muted">${msg}</p>`; return false; };
    const DEAD = { locked: 'Too many wrong codes. Ask Mayank for a new link.', revoked: 'This link is no longer active for you.', busy: 'Too many requests right now. Try again in an hour.' };
    let name = (store('visitorName') || '').trim(), st;
    $('#shareStatus').hidden = false;
    try { st = await call(ACC, { p_name: name }); }
    catch { st = 'unknown'; }
    finally { $('#shareStatus').hidden = true; }
    if (st === 'name') {
      $('#app').hidden = true; $('#nameGate').hidden = false;
      setTimeout(() => $('#visitorName')?.focus(), 50);
      st = await new Promise((resolve) => {
        $('#nameForm').onsubmit = async (e) => {
          e.preventDefault();
          const button = $('#nameForm button');
          if (button.disabled) return;
          name = $('#visitorName').value.replace(/\s+/g, ' ').trim().slice(0, 60);
          if (!name) { $('#nameMsg').textContent = 'Enter your name to continue.'; return; }
          button.disabled = true;
          $('#nameMsg').textContent = 'Checking access…';
          try {
            const r = await call(ACC, { p_name: name });
            if (r === 'pending' || r === 'approved') store('visitorName', name);
            $('#nameGate').hidden = true;
            resolve(r);
          } catch { resolve('unknown'); }
        };
      });
    }
    if (st === 'pending') {
      $('#app').hidden = true; $('#codeGate').hidden = false;
      $('#visitorCode').value = ''; $('#codeMsg').textContent = '';
      if (ALL || ANALOGS) $('#codeLasts').textContent = 'It opens the page on this device for 15 days.';
      setTimeout(() => $('#visitorCode')?.focus(), 50);
      st = await new Promise((resolve) => {
        $('#codeForm').onsubmit = async (e) => {
          e.preventDefault();
          // Codes are 8 characters from A-Z and 2-9 without I, L, O (migration 035), the same on all three links.
          // Spaces and hyphens are dropped; a code that cannot be right is stopped here and does not use up a try.
          const button = $('#codeForm button');
          if (button.disabled) return;
          const code = $('#visitorCode').value.replace(/[^a-z0-9]/gi, '').toUpperCase();
          if (code.length !== 8) { $('#codeMsg').textContent = 'The code is 8 characters.'; return; }
          if (/[01ILO]/.test(code)) { $('#codeMsg').textContent = 'The code has no 0, O, 1, I or L. Check it and try again.'; return; }
          button.disabled = true;
          $('#codeMsg').textContent = 'Checking the code…';
          try {
            const r = await call(UNL, { p_code: code });
            if (r === 'pending') { $('#codeMsg').textContent = 'That code did not match. Check with Mayank and try again.'; $('#visitorCode').value = ''; return; }
            resolve(r);
          } catch { resolve('unknown'); }
          finally { button.disabled = false; }
        };
      });
    }
    if (st === 'denied') return stop('This link is not active. Ask for a new link.');
    if (st !== 'approved') return stop(Object.hasOwn(DEAD, st) ? DEAD[st]
      : 'Could not check access. Check your connection and reopen the original link.');
    $('#codeGate').hidden = true;
    const t = $('#visitorTag'); t.textContent = name || 'Guest'; t.hidden = false;
    return true;
  }
  // The pages link to places on this dashboard (?tab=cftc, ?view=analogs&chart=USDJPY). Those addresses ask for the owner's
  // sign-in, so a visitor of the whole-dashboard link gets the same place in a new tab with this link's key, which start() takes
  // out of the address again.
  function deskLink(e) {
    const a = e.target.closest?.('a[href]');
    if (!a || e.defaultPrevented) return;
    let to;
    try { to = new URL(a.href, location.href); } catch { return; }
    if (![location.origin, 'https://macro-desk-lake.vercel.app'].includes(to.origin) || to.pathname !== '/') return;
    const chart = to.searchParams.get('view') === 'analogs';
    if (to.searchParams.has('k') || !(chart || (to.searchParams.has('tab') && !to.searchParams.has('view')))) return;
    e.preventDefault();
    if (!chart) to.searchParams.set('view', 'all');
    to.searchParams.set('k', shareKey);
    window.open(location.origin + '/' + to.search, '_blank', 'noopener,noreferrer');
  }
  async function bootShare() {
    if (['themes', 'grok', 'trades', 'all', 'scan', 'analogs'].includes(SHARE) && !shareKey) {
      $('#login').hidden = true; $('#app').hidden = true;
      $('#codeForm').textContent = 'This saved page is missing its key. Open the original link again. If you saved this page, delete it and save it again from there.';
      $('#codeGate').hidden = false;
      return;
    }
    $('#login').hidden = true; $('#app').hidden = true;
    if (SCAN) { document.title = 'Technicals scan'; document.querySelectorAll('.login-card h1, .brand').forEach((h) => (h.textContent = 'Technicals scan')); }
    if (SHARE === 'trades' || ALL || SCAN || ANALOGS || TH) {
      if (!(await tradesGate())) return;
      analogApproved = ANALOGS;
    } else await nameGate();
    // The scan link also logs each open in the visitor list on the Admin tab, like the name-gated links.
    if (SCAN) sb.rpc('dash_country_visit', { p_name: (store('visitorName') || 'Guest').slice(0, 42) + ' · Technicals scan', p_device: 'ts-' + tradesDevice.slice(0, 40) }).then(() => {}, () => {});
    if (TH) sb.rpc('dash_country_visit', { p_name: (store('visitorName') || 'Guest').slice(0, 50) + ' · Themes', p_device: 'th-' + tradesDevice.slice(0, 40) }).then(() => {}, () => {});
    document.body.classList.add('share');
    $('#signout').hidden = true;
    if (ALL || SHARE === 'themes') {
      const status = $('#shareStatus');
      status.hidden = false;
      try {
        const [index] = await Promise.all([rpc('dash_index'), loadPages()]);
        if (!Array.isArray(index?.digests)) throw new Error();
        state.index = index;
        indexAt = Date.now();
      } catch (e) {
        status.textContent = e?.message === 'not authorised' ? 'This link is not active. Ask for a new link.'
          : 'Could not load this page. Check your connection and reopen the original link.';
        return;
      }
      status.hidden = true;
    }
    $('#app').hidden = false;
    if (ALL) { opened = true; document.addEventListener('click', deskLink); syncChrome(); samePlace(); render(); landAsked(); return; }
    document.querySelectorAll(TAB_BUTTONS).forEach((b) => { b.hidden = b.dataset.tab !== (SCAN ? 'technicals' : SHARE); });
    // A link with one tab shows its name on the top row, Search after it, and no sub-tab row.
    const only = tabButton(SCAN ? 'technicals' : SHARE);
    if (only) $('#mainTabs').append(only);
    $('#mainTabs').after($('#searchBtn'));
    // The Trades link shows all three books (Gemini added 1 Dec 2026); the other links have no Gemini view.
    // The Themes-only code link (?view=th) shows Gemini too (16 Dec 2026): migration 044 serves its editions stripped.
    if (SHARE !== 'trades' && !TH) document.querySelectorAll('#modelSeg button').forEach((b) => { if (b.dataset.model === 'gemini') b.hidden = true; });
    $('#signout').hidden = true;
    if (state.model === 'gemini' && SHARE !== 'trades' && !TH) state.model = 'fable';
    shareReady = SHARE === 'trades' || SHARE === 'grok';
    indexAt = Date.now();
    syncChrome(); samePlace(); render();
  }
  let authBusy = false;
  const credentials = async create => {
    if (authBusy || !$('#loginForm').reportValidity()) return;
    const account = { email: $('#email').value.trim(), password: $('#password').value };
    const buttons = $('#loginForm').querySelectorAll('button');
    const msg = $('#loginMsg');
    authBusy = true;
    buttons.forEach(b => { b.disabled = true; });
    msg.textContent = create ? 'Creating your account…' : 'Signing in…';
    try {
      const result = create
        ? await sb.auth.signUp({ ...account, options: { emailRedirectTo: location.origin } })
        : await sb.auth.signInWithPassword(account);
      if (result.error) throw result.error;
      if (create) {
        if (!result.data?.user?.id) throw new Error();
        msg.textContent = 'Check your inbox for a confirmation link. Then sign in here.';
      } else {
        if (!result.data?.session?.user) throw new Error();
        await boot();
      }
    } catch (e) {
      msg.textContent = /invalid login credentials/i.test(e?.message) ? 'Email or password did not match. Try again.'
        : /email not confirmed/i.test(e?.message) ? 'Open the confirmation link in your email, then sign in.'
        : create ? 'Could not confirm account creation. Check your inbox before trying again.'
        : 'Could not sign in. Check your connection and try again.';
    } finally {
      authBusy = false;
      buttons.forEach(b => { b.disabled = false; });
    }
  };
  $('#loginForm').onsubmit = e => { e.preventDefault(); credentials(false); };
  $('#signupBtn').onclick = () => credentials(true);
  async function signOut() {
    if (authBusy) return;
    authBusy = true;
    $('#app').hidden = true;
    $('#login').hidden = false;
    const msg = $('#loginMsg');
    $('#loginForm').querySelectorAll('input,button').forEach(x => { x.disabled = true; });
    $('#password').value = '';
    msg.textContent = 'Signing out…';
    try {
      const result = await sb.auth.signOut();
      if (result.error) throw result.error;
      window.MacroDeskAnalogs?.unmount();
      location.reload();
    } catch {
      authBusy = false;
      msg.textContent = 'You may still be signed in. Reconnect and try again before leaving this device.';
      const retry = document.createElement('button');
      retry.type = 'button';
      retry.textContent = 'Try signing out again';
      retry.onclick = signOut;
      msg.append(' ', retry);
      retry.focus();
    }
  }
  $('#signout').onclick = signOut;

  // ---------- missing-digest banner ----------
  // The new-format pages read every source to the end and arrive by 09:30 Singapore time (owner's ask, 23 Dec 2026). If a
  // model has neither page nor edition at 10:00, every tab says which: a scheduled task can die without sending anything
  // (8 to 10 Nov 2026).
  const NOT_DUE = new Set(['fable 2026-12-23']); // a run left out on purpose is no alarm (owner's choice, 23 Dec: Opus only)
  // His words: nothing on Fable any more (24 Dec 2026, 09:12); the page of Opus on its own "we can let go" (28 Dec, 09:55).
  const ENDED = { fable: '2026-12-24', opus: '2026-12-25', [HYBRID]: '2026-12-28', carbon: '2026-12-28', antigravity_writer: '2026-12-29' };
  const notDue = (m, d) => NOT_DUE.has(`${m} ${d}`) || !!(ENDED[m] && d > ENDED[m]);
  function digestAlert(index, nowMs) {
    const sgt = new Date(nowMs + 8 * 3600000);
    const today = sgt.toISOString().slice(0, 10);
    const days = (m) => (index?.digests || []).filter((x) => x.model === m).map((x) => String(x.d).slice(0, 10)).sort();
    const mins = sgt.getUTCHours() * 60 + sgt.getUTCMinutes();
    const missing = [['fable', 'Fable', 10 * 60], ['opus', 'Opus', 10 * 60]].filter(([m, , due]) => mins >= due && !days(m).includes(today) && !notDue(m, today));
    // The two pages he reads daily. A list that could not be read raises no alarm.
    const got = (m) => (index?.feeds || []).filter((x) => x?.sources?.includes(m)).map((x) => x.d).sort(), mains = ['neon_writer', 'opus_writer'];
    for (const m of mains) if (got(m).length && mins >= 10 * 60 + 30 && !got(m).includes(today)) missing.push([m, SOURCE_NAME[m]]);
    if (!missing.length) return '';
    const latest = missing.map(([m, name]) => { const ds = mains.includes(m) ? got(m) : days(m); return `${missing.length > 1 ? name + ' ' : ''}${ds.length ? dayLabel(ds[ds.length - 1]) : 'none'}`; }).join(', ');
    return `No ${missing.map(([, name]) => name).join(' or ')} Macro Takeaways for ${dayLabel(today)} in the dashboard (checked ${sgt.toISOString().slice(11, 16)} SGT). Latest: ${latest}.`;
  }
  const refreshAfter = 10 * 60000;
  let indexAt = 0, refreshing = false, shareReady = false, indexFailed = false;
  // ---------- the reader's place (place.js; owner's ask, 26 Dec 2026) ----------
  // While he is part way down a page, a refresh never replaces it under him: an unchanged page is left alone, a new or
  // changed one is offered at the foot of the screen, and a failed read says so there. At the top it opens by itself.
  const Place = window.MacroDeskPlace;
  const viewKey = () => [state.tab, state.model, onBrief() ? window.MacroDeskBrief?.part() : '', state.tab === 'grok' ? grokView : '', state.tab === 'trades' ? `${state.tview}/${state.sub}` : ''].join('|');
  let calm = null; // the view a background refresh is reading for, until he taps something
  const still = () => !!calm && calm === viewKey();
  document.addEventListener('click', () => { calm = null; }, true);
  document.addEventListener('change', () => { calm = null; }, true);
  let placeNote = null;
  function offer(text, label, go) {
    placeNote?.box.remove();
    const box = document.createElement('div');
    box.className = 'place-note'; box.setAttribute('role', 'status');
    box.innerHTML = `<span>${esc(text)}</span> <button type="button" class="primary">${esc(label)}</button> <button type="button" class="ghost" aria-label="Close">✕</button>`;
    const [yes, no] = box.querySelectorAll('button');
    yes.onclick = () => { clearOffer(); go(); };
    no.onclick = () => clearOffer();
    document.body.appendChild(box);
    placeNote = { box, key: viewKey() };
  }
  function clearOffer() { placeNote?.box.remove(); placeNote = null; }
  const offerPage = (d, changed, open) => offer(`${changed ? 'Updated' : 'New'} page for ${dayLabel(d)} is ready.`, 'Open', () => { Place.drop(); window.scrollTo(0, 0); open(); });
  // After a reload of the same visit: the day and version he had open. A newer day opens at its top.
  function samePlace() {
    const old = Place?.begin({ view: viewKey, more: () => {
      const family = feedTab(), fs = family ? feedState[feedView(family)] : null;
      const d = family ? fs?.date : onThemes() ? state.date : null, first = family ? fs?.index?.[0]?.d : datesFor(state.model)[0];
      return { d, older: !!d && !!first && d < first, source: fs?.source || null, mail: dayPages.shown, notes: notesOpen, layout, effort };
    } });
    if (!old) return;
    const family = feedTab(), newest = ownThemes() ? newestPage(state.model) : null;
    if (old.d && !old.older && newest && newest !== old.d) { Place.drop(); return; }
    notesOpen = !!old.notes; layout = old.layout || null; effort = old.effort || '';
    if (family) feedState[feedView(family)] = { index: null, date: old.older ? old.d : null, source: old.source, rows: {} };
    else if (onThemes() && old.older) state.date = old.d;
    if (old.mail) dayPages = { model: state.model, shown: old.mail };
    syncChrome();
  }
  // The feed on screen, checked without touching it.
  async function quietFeed(family) {
    const view = feedView(family), fs = feedState[view], mine = inView(family), my = seq;
    const active = () => my === seq && feedTab() === family && feedView(family) === view;
    const was = fs?.date || fs?.index?.[0]?.d;
    if (!was || (!fs.rows[was] && !listsOn(family, was).length)) return renderFeed(family, true);
    const print = (rows) => JSON.stringify([...rows.map((x) => JSON.stringify([x.source, x.subject, x.intro, x.sections])), ...listsOn(family, was).map((x) => `${x.reader} ${x.list.d} ${x.list.built_at}`)].sort());
    const newest = (index) => [...index, ...listsFor(family).map((x) => x.list)].map((x) => x.d).sort().pop();
    const before = print(fs.rows[was] || []), first = newest(fs.index);
    try {
      const [next, got] = await Promise.all([rpc('dash_feed_index', { p_family: family }), readFeed(family, was), LISTED.includes(family) ? readLists(true) : null]);
      if (!active()) return;
      if (!Array.isArray(next) || !Array.isArray(got)) throw new Error();
      const index = next.filter((x) => markDay(x?.d) && x.d <= sgtToday() && hasDay(family, x));
      const rows = got.filter((x) => x?.source && (!x.d || x.d === was) && (!x.family || x.family === family) && mine(x.source));
      if (view !== family) { feedIndex = next; syncChrome(); }
      const last = newest(index), later = was === first && last > was;
      if (later || print(rows) !== before) {
        const open = () => { if (later) fs.date = null; dayPages.shown = ''; renderFeed(family, true); };
        if (still()) offerPage(later ? last : was, !later, open); else open();
        return;
      }
      Object.assign(fs, { index, at: Date.now(), rows: { [was]: rows } });
      if (family !== 'deepdive') delivery(family, index, was, rows, active, fs.title || '');
    } catch {
      if (active()) { fs.at = 0; if (still()) keepPage(); else failedRead('feed', () => renderFeed(family, true)); }
    }
  }
  // A read that failed while he is reading leaves the page and says that it could not be checked.
  function keepPage() {
    offer(`Could not check for updates at ${sgtTime(Date.now()).slice(11, 16)} SGT. This is the page as loaded before.`, 'Retry', () => { indexAt = 0; refreshIndex(true); });
    placeNote.failed = true;
  }

  async function refreshIndex(resume = false) {
    // Standalone Trades and Grok shares have no dash_index. Wait for their own gate.
    if (document.hidden || refreshing || (!state.index && !shareReady)) return;
    if (Date.now() - indexAt < (resume ? 60000 : refreshAfter)) return;
    refreshing = true;
    calm = Place?.reading() ? viewKey() : null;
    if (placeNote?.failed) clearOffer();
    try {
      if (state.index) {
        try {
          clearDeskCache();
          const pageKey = () => { const p = state.date && pageOn(state.model, state.date); return p ? `${p.effort}/${p.built_at}` : ''; }, oldPage = pageKey();
          const latest = datesFor(ONE ? state.model : pageModel())[0], [next] = await Promise.all([rpc('dash_index'), loadPages()]);
          if (!Array.isArray(next?.digests)) throw new Error();
          const onLatest = state.date === latest, keep = still() && onThemes() && !feedTab();
          if (onLatest && !keep) state.date = null;
          state.index = next;
          indexFailed = false;
          syncChrome();
          if (keep) {
            const now = datesFor(state.model)[0], later = onLatest && now !== latest;
            if (later || pageKey() !== oldPage) {
              offerPage(later ? now : state.date, !later, () => { if (later) state.date = null; renderThemes(); });
              indexAt = Date.now();
              return;
            }
          }
        } catch {
          indexFailed = true;
          // A failed index must not suppress independent book and feed refreshes.
          if (onThemes() && !feedTab()) {
            delivery('digest', null, null, [], () => false, 'Edition list unavailable · showing previous view');
            if (still()) keepPage();
            return;
          }
        }
      }
      indexAt = Date.now();
      const feed = feedTab();
      if (feed) await (still() ? quietFeed(feed) : renderFeed(feed, true));
      else if (onThemes()) await renderThemes();
      else if (state.tab === 'trades') await renderTrades();
      else if (SCORES[state.tab]) await renderScores(state.tab, true);
      else if (state.tab === 'cftc') await scannerBox('cftc');
      else if (state.tab === 'admin') await renderAdmin();
      else if (state.tab === 'tradeideas' && !ONE) await window.MacroDeskIdeas.render($('#scoresBody'), { esc, rpc, active: () => state.tab === 'tradeideas' });
      else if (grokLive()) await renderGrok();
    } finally {
      refreshing = false; calm = null;
    }
  }
  document.addEventListener('visibilitychange', () => refreshIndex(true));
  window.addEventListener?.('focus', () => refreshIndex(true));
  setInterval(refreshIndex, 5 * 60000);

  function failedRead(tab, retry) {
    if (still()) { keepPage(); return; }
    const body = tab === 'trades' && state.tview === 'stats' ? $('#analytics') : $('#'+tab+'Body');
    body.innerHTML = `<div class="card empty" role="alert">Could not load ${tab} at ${sgtTime(Date.now())}. <button id="retry-${tab}">Retry</button></div>`;
    $('#retry-'+tab).onclick = retry;
  }
  // The books take no new trades since 22 Dec 2026 (owner's decision): an old one reads as paused, not as late.
  const bookHeading = bk => bk ? `book ${bk.updated || ''}${!bk.ingested_at ? '' : Date.now() - Date.parse(bk.ingested_at) > 3 * 864e5 ? ' · paused' : ' · synced ' + ago(bk.ingested_at)}` : '';

  // ---------- chrome ----------
  const canOpenAnalogs = () => ANALOGS ? analogApproved : !ONE && !!state.index;
  // A page made again on the same day (his ask, 25 Dec 2026): its button shows the newest mail; the earlier ones of the
  // day on screen open from "Notes & data".
  let dayPages = { model: '', shown: '' }, shownModel = '', notesOpen = false;
  const mailTime = (r) => sgtTime(r.sent_at).slice(11);
  function syncChrome() {
    if (placeNote && placeNote.key !== viewKey()) clearOffer();
    // A browser may still have a button saved that is gone or that this tab does not have.
    if (!ONE) state.model = ownThemes() ? pageModel() : state.book;
    else if (!BOOKS.includes(state.model)) state.model = 'fable';
    const own = ownThemes(), older = own && state.tab === 'olderpages';
    // Another page starts on its newest day.
    if (own && shownModel !== state.model) { if (shownModel) state.date = null; shownModel = state.model; }
    document.querySelectorAll('#modelSeg button').forEach((b) => {
      const m = b.dataset.model;
      if (ONE) { if (MAILED.includes(m)) b.hidden = true; return; }
      b.hidden = older ? !OLDER.includes(m) : own ? !MAIN.includes(m) || (TRIAL.includes(m) && !newestPage(m)) : MAILED.includes(m);
      const name = b.querySelector('span'), last = own && !older ? lastPage(m) : '';
      if (m === 'opus') name.textContent = own ? 'Opus 5.6 high' : 'Opus 5.6';
      if (m === 'gemini') name.textContent = older ? 'Others' : 'Gemini';
      b.querySelector('small').textContent = older ? { [HYBRID]: '(antigravity + opus) to 28 Dec', fable: 'to 24 Dec', opus: 'to 25 Dec', gemini: 'Neon, Gemini + Opus and more, to 25 Dec' }[m] || '' : last;
    });
    if (dayPages.model !== state.model) dayPages = { model: state.model, shown: '' };
    // What is not a theme waits behind one button (his ask, 25 Dec 2026, 17:45). It carries ⚠ when a page is late.
    const notes = (own && state.tab !== 'comparison') || onDigest();
    $('#app').classList.toggle('notes-shut', notes && !notesOpen);
    document.querySelectorAll('.tt-about').forEach((b) => {
      b.hidden = !notes; b.setAttribute('aria-expanded', String(notesOpen));
      b.title = onDigest() ? 'When each digest came, what it covered, how to read it' : 'Next 48 hours, key data, the closes this page rests on, what was read';
    });
    // Grouped tabs sit under one button each with a sub-tab row (19 and 21 Dec 2026, his asks to shrink the top bar).
    const grps = groupsOf(state.tab);
    for (const [g, x] of Object.entries(GROUPS)) { const row = $('#' + x.row); if (row) row.hidden = !grps.includes(g) || ONE; }
    document.querySelectorAll(TAB_BUTTONS).forEach((b) => {
      if (['history', 'admin'].includes(b.dataset.tab)) b.hidden = !!SHARE || !state.index;
      if (b.dataset.tab === 'analogs') b.hidden = !canOpenAnalogs();
      if (['neonnews', 'olderpages', 'comparison', 'debates', 'tradeideas'].includes(b.dataset.tab)) b.hidden = ONE;
      b.classList.toggle('active', b.dataset.group ? grps.includes(b.dataset.group) : b.dataset.tab === state.tab);
    });
    groupWarnings();
    document.querySelectorAll('#modelSeg button').forEach((b) => b.classList.toggle('active', b.dataset.model === state.model));
    if (!DESK_OK() && !['entered', 'tested'].includes(state.sub)) state.sub = 'entered';
    document.querySelectorAll('#tradeSeg button').forEach((b) => { b.classList.toggle('active', b.dataset.sub === state.sub); if (!['entered', 'tested'].includes(b.dataset.sub)) b.hidden = !DESK_OK(); });
    const ft = feedTab();
    $('#view-themes').hidden = !onThemes() || !!ft;
    $('#view-trades').hidden = state.tab !== 'trades';
    if ($('#scanBox') && state.tab !== 'cftc') { $('#scanBox').hidden = true; $('#scanBox').innerHTML = ''; }
    $('#view-scores').hidden = !!ft || (!SCORES[state.tab] && !['positioning', 'trend', 'drivers', 'countries', 'hybrid', 'vol', 'maps', 'cftc', 'altdata', 'attention', 'movers', 'grok', 'asiaflows', 'debates', 'tradeideas', 'seasonality', 'miltonberg', 'research', 'history', 'health', 'admin', 'technicals'].includes(state.tab));
    $('#view-feed').hidden = !ft;
    $('#grokBar').hidden = ONE || state.tab !== 'grok';
    $('#grokNote').hidden = !grokLive();
    document.querySelectorAll('#grokBar button').forEach((b) => b.classList.toggle('active', b.dataset.g === grokView));
    $('#modelSeg').hidden = !!FEEDS[state.tab] || ['comparison', 'voices', 'review', 'positioning', 'trend', 'drivers', 'countries', 'hybrid', 'vol', 'maps', 'cftc', 'altdata', 'attention', 'movers', 'asiaflows', 'debates', 'tradeideas', 'seasonality', 'miltonberg', 'research', 'history', 'health', 'admin', 'technicals'].includes(state.tab) || state.tab === 'neonnews' || (onBrief() && document.querySelectorAll('#modelSeg button:not([hidden])').length < 2);
    window.MacroDeskBrief?.sync(onBrief());
    if (state.tab !== 'trades') $('#freshness').textContent = !SCORES[state.tab] || own || onDigest() ? '' : bookHeading(state.index?.book?.[state.model]);
    const al = ONE ? '' : digestAlert({ digests: editionList(), feeds: feedIndex }, Date.now());
    $('#alertBar').hidden = !al; $('#alertBar').textContent = al;
    // This view has its own approval and exchange-specific freshness checks.
    if (state.tab === 'analogs') {
      $('#view-scores').hidden = !canOpenAnalogs();
      $('#modelSeg').hidden = true;
      $('#freshness').textContent = '';
    }
  }
  // A group button carries ⚠ when any tab in its row does (Desk health marks the tab buttons themselves). Sources speaks for
  // the Analytics row inside it too. Written only when it changes: the Analytics button stands in a row that is watched.
  // Health's own ⚠ stays on the Health button (1 Jan 2027): he has nothing to do there, and the tabs it finds behind carry their own.
  function groupWarnings() {
    for (const g of Object.keys(GROUPS)) {
      const gb = document.querySelector(`#mainTabs [data-group="${g}"], .subtabs [data-group="${g}"]`);
      if (!gb) continue;
      if (gb.dataset.label == null) gb.dataset.label = gb.textContent;
      const warn = [...document.querySelectorAll('.subtabs [data-tab]')].filter((c) => inGroup(g).includes(c.dataset.tab) && c.dataset.tab !== 'health' && !c.hidden && /⚠/.test(c.textContent));
      const text = gb.dataset.label + (warn.length ? ' ⚠' : '');
      if (gb.textContent !== text) gb.textContent = text;
      gb.classList?.toggle('warn', warn.length > 0);
      gb.title = warn.length ? 'Behind: ' + warn.map((c) => c.textContent.replace(/\s*⚠/, '')).join(', ') : '';
    }
  }
  if (typeof MutationObserver === 'function') {
    const mo = new MutationObserver(() => groupWarnings());
    document.querySelectorAll('.subtabs').forEach((r) => mo.observe(r, { subtree: true, childList: true, characterData: true, attributes: true, attributeFilter: ['hidden'] }));
  }
  document.querySelectorAll(TAB_BUTTONS).forEach((b) => (b.onclick = () => {
    if (ANALOGS || (b.dataset.tab === 'analogs' && !canOpenAnalogs())) return;
    if ((['history', 'admin'].includes(b.dataset.tab) && SHARE) || (['neonnews', 'olderpages', 'comparison', 'debates', 'tradeideas'].includes(b.dataset.tab) && ONE)) return;
    // A group button opens the tab used last in that group (its first visible tab the first time).
    const g = b.dataset.group, from = state.tab;
    if (g) {
      if (groupsOf(state.tab).includes(g)) return;
      const last = store(g === 'sources' ? 'sourceTab' : g + 'Tab');
      const open = (t) => { const x = tabButton(t); return x && !x.hidden; };
      state.tab = inGroup(g).includes(last) && open(last) ? last : GROUPS[g].tabs.find(open) || GROUPS[g].tabs[0];
    } else { state.tab = b.dataset.tab; if (state.tab === 'grok') grokView = 'live'; }
    for (const x of groupsOf(state.tab)) store(x === 'sources' ? 'sourceTab' : x + 'Tab', state.tab);
    if (state.tab !== from) notesOpen = false;
    if (!['history', 'admin'].includes(state.tab)) store('tab', state.tab);
    syncChrome(); render();
  }));
  function pickModel(m) {
    if (ONE) state.model = m;
    else if (state.tab === 'olderpages') { state.old = m; store('older', m); }
    else if (ownThemes()) { state.page = m; visit(m); }
    else { state.book = m; store('model', m); }
    state.date = null; state.open.clear(); syncChrome(); render();
  }
  window.MacroDeskComments?.start({ esc, load: () => window.MacroDeskIdeas.load(rpc), idea: window.MacroDeskIdeas.named, openIdea: (k) => { window.MacroDeskIdeas.aim(k); goTab('tradeideas'); } });
  // Unique: the owner's sign-in only, as Recent and Unique views under Themes (migration 076).
  window.MacroDeskUnique?.start({ esc, usable: !SHARE, load: async () => (await rpc('dash_debates_recent', {}))?.unique || null, openThemes: () => goTab('debates') });
  window.MacroDeskBrief?.start({ changed: syncChrome, asked: askedTab === 'themes' ? qs.get('part') : null });
  document.querySelectorAll('#modelSeg button').forEach((b) => (b.onclick = () => pickModel(b.dataset.model)));
  document.querySelectorAll('.tt-about').forEach((b) => (b.onclick = () => { notesOpen = !notesOpen; syncChrome(); }));
  if (!DESK_OK()) document.querySelectorAll('#tradeSeg button').forEach((b) => { if (!['entered', 'tested'].includes(b.dataset.sub)) b.hidden = true; });
  document.querySelectorAll('#tradeSeg button').forEach((b) => (b.onclick = () => { state.sub = b.dataset.sub; store('sub', state.sub); state.open.clear(); syncChrome(); render(); }));

  // Who has access, with Revoke, lives in admin.js. It stood at the foot of Countries until 28 Dec 2026, and the code mails still say
  // so, hence the line there. His sign-in only.
  const renderAdmin = () => (SHARE || !state.index ? null : window.MacroDeskAdmin.render($('#scoresBody'), { rpc, esc, active: () => state.tab === 'admin' }));
  function adminLine() {
    $('#visitorsBox').innerHTML = SHARE ? '' : '<p class="muted small">Who has access, and Revoke, moved to <button type="button" class="link">Admin</button>, the last tab in the menu.</p>';
    const b = $('#visitorsBox button');
    if (b) b.onclick = () => tabButton('admin').click();
  }
  async function renderHistory() {
    if (SHARE || !state.index) return;
    const my = ++seq, active = () => state.tab === 'history' && my === seq;
    const el = $('#scoresBody');
    el.textContent = 'Loading market history…';
    try {
      if (!window.MacroDeskHistory) await import('./history.js');
      if (active()) await window.MacroDeskHistory.render(el, {
        esc, active, session: async () => (await sb.auth.getSession()).data.session,
      });
    } catch {
      if (!active()) return;
      el.innerHTML = '<div class="card empty" role="alert">Historical data is unavailable. <button>Retry</button></div>';
      el.querySelector('button').onclick = renderHistory;
    }
  }

  function renderGrok() {
    return window.MacroDeskGrok.render($('#scoresBody'), { rpc, esc, sgtTime, dayLabel, ago, note: $('#grokNote'), active: grokLive,
      report: (d, source) => { const fs = (feedState.grok ||= { index: null, date: null, source: null, rows: {} }); fs.date = d; fs.source = source; showGrok('morning'); } });
  }
  // A new mail shows by itself while the list is on screen.
  setInterval(() => { if (grokLive() && !document.hidden && state.index) renderGrok(); }, 2 * 60000);
  function showGrok(v) { grokView = v; syncChrome(); render(); }
  document.querySelectorAll('#grokBar button').forEach((b) => (b.onclick = () => { if (b.dataset.g !== grokView) showGrok(b.dataset.g); }));

  function render() {
    window.MacroDeskHistory?.unmount();
    if (state.tab !== 'movers') window.MacroDeskMoves?.unmount?.();
    window.MacroDeskAnalogs?.unmount();
    if (state.tab !== 'countries') $('#visitorsBox').innerHTML = '';
    const ft = feedTab();
    if (ft) return renderFeed(ft);
    if (SCORES[state.tab]) return renderScores(state.tab);
    if (grokLive()) return renderGrok();
    // Positioning lives in positioning.js and draws into the scores panel.
    if (state.tab === 'positioning') return window.MacroDeskPositioning.render($('#scoresBody'), { rpc, esc, store, active: () => state.tab === 'positioning' });
    // Any of these can be the first tab opened. History always excludes share views.
    if (state.tab === 'trend' || state.tab === 'technicals' || state.tab === 'movers' || state.tab === 'attention') {
      window.MacroDeskChartData?.configure(sb, cfg, {shared:!!SHARE,
        shareKey: ALL || SCAN ? shareKey : '', device: ALL || SCAN ? tradesDevice : ''});
    }
    if (state.tab === 'trend') return window.MacroDeskTrend.render($('#scoresBody'), { rpc, esc, store, active: () => state.tab === 'trend' });
    // Drivers lives in drivers.js and draws into the same panel.
    if (state.tab === 'drivers') return window.MacroDeskDrivers.render($('#scoresBody'), { rpc, esc, store, active: () => state.tab === 'drivers' });
    if (state.tab === 'technicals') {
      return window.MacroDeskTechnicals.render($('#scoresBody'), { esc, store, active: () => state.tab === 'technicals' });
    }
    if (state.tab === 'history') return renderHistory();
    if (state.tab === 'admin') return renderAdmin();
    if (state.tab === 'health') return window.MacroDeskCloseHealth.render($('#scoresBody'), { active: () => state.tab === 'health' });
    // CFTC lives in cftc.js (public CFTC data from the cftc-data branch, no database call).
    if (state.tab === 'cftc') { scannerBox('cftc'); return window.MacroDeskCftc.render($('#scoresBody'), { esc, store, active: () => state.tab === 'cftc' }); }
    // Alternative data lives in altdata.js (public series from the alt-data branch, no database call).
    // Attention (combined desk list) lives in attention.js (attention-data branch, no database call).
    if (state.tab === 'attention') return window.MacroDeskAttentionTab.render($('#scoresBody'), { active: () => state.tab === 'attention' });
    // Movers reads the public seasonality-data branch. Only a chart needs a private History read.
    if (state.tab === 'movers') return window.MacroDeskMoves.tab($('#scoresBody'), { active: () => state.tab === 'movers' });
    if (state.tab === 'altdata') return window.MacroDeskAlt.render($('#scoresBody'), { esc, store, active: () => state.tab === 'altdata' });
    // Asia flows live in asiaflows.js (public flows from the asiaflows-data branch, no database call).
    if (state.tab === 'asiaflows') return window.MacroDeskAsiaFlows.render($('#scoresBody'), { esc, store, active: () => state.tab === 'asiaflows' });
    // Trades (30 Dec 2026, ideas.js, rpc dash_ideas): the fresh page of Fable's and Neon's ideas. The old books stay under Analytics, Old trades.
    if (state.tab === 'tradeideas' && !ONE) return window.MacroDeskIdeas.render($('#scoresBody'), { esc, rpc, active: () => state.tab === 'tradeideas' });
    // Themes, the lasting debates (27 Dec 2026, debates.js, rpc dash_debates). The tab id `themes` is the News page.
    if (state.tab === 'debates' && !ONE) return window.MacroDeskDebates.render($('#scoresBody'), { esc, rpc, recent: !ALL, active: () => state.tab === 'debates' });
    // Seasonality lives in seasonality.js (derived statistics from the seasonality-data branch, no database call).
    if (state.tab === 'seasonality') return window.MacroDeskSeasonality.render($('#scoresBody'), { esc, store, rpc, active: () => state.tab === 'seasonality', commentary: seasonCommentary });
    // Studies (27 Dec 2026, was Research): every study by Codex, Gemini and Opus (studies.js, rpc dash_research). The tab id stays 'research' so a remembered tab still opens.
    if (state.tab === 'research') return window.MacroDeskStudies.render($('#scoresBody'), { esc, rpc, active: () => state.tab === 'research' });
    // Milton Berg is an independent project tab (miltonberg.js, milton-data branch); nothing else reads it.
    if (state.tab === 'miltonberg') return window.MacroDeskMilton.render($('#scoresBody'), { esc, store, active: () => state.tab === 'miltonberg' });
    if (state.tab === 'maps') return window.MacroDeskMaps.render($('#scoresBody'), { esc, active: () => state.tab === 'maps' });
    if (state.tab === 'vol') return window.MacroDeskVol.render($('#scoresBody'), { esc, store, active: () => state.tab === 'vol' });
    if (state.tab === 'analogs' && canOpenAnalogs()) return window.MacroDeskAnalogs.render($('#scoresBody'), { esc, store, active: () => state.tab === 'analogs' && canOpenAnalogs() });
    if (state.tab === 'hybrid') return window.MacroDeskHybrid.render($('#scoresBody'), { esc, store, rpc, active: () => state.tab === 'hybrid' });
    // Countries lives in countries.js (public official data from the countries-data branch, no database call).
    if (state.tab === 'countries') {
      adminLine();
      window.MacroDeskChartData?.configure(sb, cfg, {shareKey: ALL ? shareKey : '', device: ALL ? tradesDevice : ''});
      return window.MacroDeskCountries.render($('#scoresBody'), { esc, store, active: () => state.tab === 'countries' });
    }
    return onThemes() ? renderThemes() : renderTrades();
  }

  // ---------- feed tabs (YouTube / Podcast / Grok / Substack) ----------
  const FEEDS = {
    youtube: { name: 'YouTube Digest', open: /take|overview/i },
    podcast: { name: 'Podcast Digest', open: /take|overview|synthesis/i },
    grok: { name: 'Grok Full Consolidated', open: /network pulse a|markets intel/i },
    substack: { name: 'Newsletters (from the Email Digest)', open: /market/i },
    // Not a tab: the Gemini Takeaways editions, shown on Themes and Questions when the Gemini button is on.
    takeaways: { name: 'Gemini Macro Takeaways', open: /top line|trade book|positions/i },
    // The Mon/Thu deep dives (17 Dec 2026, his ask): every one on one page, newest first.
    deepdive: { name: 'Deep dive', open: /answer|call log/i },
  };
  // The feed a tab shows: its own, or the Gemini editions on Themes and Questions (the Gemini book is on Trades).
  // The Grok tab opens on its live list (grok.js); the morning report is one button away. The Grok link has the report only.
  let grokView = 'live';
  const grokLive = () => !ONE && state.tab === 'grok' && grokView === 'live';
  function feedTab() {
    if (grokLive()) return null;
    if (FEEDS[state.tab] && state.tab !== 'takeaways') return state.tab;
    if (state.model === 'gemini' && (onThemes() || state.tab === 'questions')) return 'takeaways';
    if (ownThemes() && MAILED.includes(state.model)) return 'takeaways';
    return null;
  }
  // On the signed-in News tab every daily page has a button of its own, so each shows its own days only and the
  // older pages (Neon, Gemini + Opus and the rest) show without them. Everywhere else a feed shows all its sources.
  const SAME = { carbon: 'carbon_writer' };
  const onButton = (m, src) => src === m || src === SAME[m];
  const feedView = (family) => family === 'takeaways' && ownThemes() ? `${family}/${state.model}` : family;
  const inView = (family) => {
    if (DIGESTS.includes(family)) return (src) => src === 'opus' || src === 'gemini';
    if (feedView(family) === family) return () => true;
    const m = state.model;
    return MAILED.includes(m) ? (src) => onButton(m, src) : (src) => !MAILED.includes(src) && src !== SAME.carbon;
  };
  const hasDay = (family, x) => (Array.isArray(x.sources) && (DIGESTS.includes(family) || feedView(family) !== family) ? x.sources.some(inView(family)) : feedView(family) === family);
  // A button of News asks for its own pages only: the whole day of all writers was 3.5 MB on 28 Dec 2026.
  const feedOf = (m, d, text = true) => rpc('dash_feed_of', { p_family: 'takeaways', p_d: d, p_sources: [m, SAME[m]].filter(Boolean), p_text: text });
  const readFeed = (family, d, text) => feedView(family) !== family && MAILED.includes(state.model) ? feedOf(state.model, d, text) : rpc('dash_feed', { p_family: family, p_d: d });
  const SOURCE_NAME = { fable: 'Fable 5.2', opus: 'Opus 5.6', chatgpt: 'ChatGPT', gemini: 'Gemini', claude: 'Claude', crowding: 'Crowding check', grokbot: 'Grok Bot',
    carbon: 'Carbon', neon: 'Neon', pipeline_neon: 'Pipeline Neon', antigravity_neon: 'Antigravity Neon', antigravity: 'Antigravity', grok: 'Grok', codex: 'Codex',
    antigravity_neon_writer: 'Antigravity + Neon', antigravity_opus_writer: 'Antigravity + Opus', grok_writer: 'Grok', codex_writer: 'Codex', neon_writer: 'Neon', antigravity_writer: 'Antigravity', opus_writer: 'Opus 5.6', fable_writer: 'Fable 5.2 max', carbon_writer: 'Carbon, same notes as the others', gemini_opus_writer: 'Gemini + Opus' };
  // Podcast and YouTube: the mails signed "[Gemini]" are written by Neon (he looked it up in the scheduled task, 31 Dec 2026). The stored
  // source stays 'gemini'; Neon's own reading lists (source 'neon') are not shown on these two tabs, so one name means one page.
  const nameOn = (family, src) => (DIGESTS.includes(family) && src === 'gemini' ? 'Neon' : SOURCE_NAME[src] || src);
  const feedState = {};

  // Active editions only. STATUS.md schedule, items 32/50/72, docs/input_map.md
  // and docs/history.md (Grok crowding moved to daily on 1 Nov). A start isn't a deadline.
  const editions = {
    digest: { fable: { target: '09:30', limit: '10:00' }, opus: { target: '09:30', limit: '10:00' } },
    youtube: { opus: { start: '05:00' }, gemini: {} },
    podcast: { opus: { start: '06:00' }, gemini: { start: '05:15' } },
    grok: { chatgpt: {}, grokbot: { start: '06:50' }, crowding: { start: '06:20' } },
    substack: { gemini: {}, chatgpt: {} },
    // Carbon alone since 25 Dec 2026 (owner's words, 09:22 SGT): Neon and Pipeline Neon are paused, item 136. It starts at 08:00 since 24 Dec.
    // The six writers start from one package at 09:20; the page of Opus is due about 10:15.
    takeaways: { carbon: { start: '08:00' }, antigravity_opus_writer: {}, grok_writer: {}, codex_writer: {}, neon_writer: {}, antigravity_writer: {}, opus_writer: { target: '10:15', limit: '10:30' }, fable_writer: {}, carbon_writer: {} },
    deepdive: { opus: {} },
  };
  const scheduled = (d, plan) => !plan.weekdays || ![0, 6].includes(new Date(d).getUTCDay());
  const mins = hm => Number(hm.slice(0, 2)) * 60 + Number(hm.slice(3, 5));
  const clockOf = minute => String(Math.floor(minute / 60)).padStart(2, '0') + ':' + String(minute % 60).padStart(2, '0');
  // The last successful parse can be a replay. A share may expose only the send time.
  // Never keep sections, subjects or IDs in the comparison sample.
  function receipts(family, d, rows) {
    const by = new Map();
    for (const x of rows || []) {
      const src = family === 'digest' ? x?.model : x?.source;
      if (!Object.hasOwn(editions[family], src) || x.d !== d || (x.family && x.family !== family)) continue;
      const sent = observed(x.sent_at) ? Date.parse(x.sent_at) : null;
      const parsed = observed(x.parsed_at) ? Date.parse(x.parsed_at) : null;
      const invalid = !!((x.sent_at && sent == null) || (x.parsed_at && parsed == null) || (sent && parsed && sent > parsed));
      const readable = s => typeof s === 'string' && !!s.replace(/<[^>]*>|&nbsp;|&#160;/gi, '').trim();
      const content = !!((Array.isArray(x.sections) && x.sections.some(s => readable(s?.html)))
        || readable(x.intro) || x.themes?.length || x.sixty?.length || x.has_text === true);
      const prior = by.get(src);
      // A replay of an older message can parse after a newer email. Keep
      // one message intact. Ties with conflicting evidence are unreadable.
      const order = prior && ((sent ?? parsed ?? 0) - (prior.sent ?? prior.parsed ?? 0)
        || (parsed ?? 0) - (prior.parsed ?? 0));
      if (!prior || order > 0) by.set(src, { sent, parsed, content, invalid });
      else if (!order && (invalid || content !== prior.content || sent !== prior.sent)) prior.invalid = true;
    }
    for (const [src, item] of by) if (item.invalid) by.delete(src);
    return by;
  }

  function editionStatus(family, src, indexed, history, asAt) {
    const plan = editions[family][src], today = d10(sgtTime(asAt)), now = mins(sgtTime(asAt).slice(11, 16));
    let due = today;
    while (!scheduled(due, plan)) due = shiftDay(due, 1);
    const over = (family === 'digest' || src === HYBRID || HIDDEN.includes(src)) && ENDED[src] && today > ENDED[src];
    let prev = shiftDay(due, -1);
    while (!scheduled(prev, plan)) prev = shiftDay(prev, -1);
    const days = indexed?.filter(d => scheduled(d, plan));
    const latest = days?.[0], last = history.get(latest)?.get(src);
    const received = latest === due;
    const sample = field => (days || []).filter(d => d < due && d >= shiftDay(today, -14))
      .map(d => [d, history.get(d)?.get(src)?.[field]])
      .filter(([d, stamp]) => stamp && d10(sgtTime(stamp)) === d)
      .slice(0, 5).map(([d, stamp]) => ({ d, m: mins(sgtTime(stamp).slice(11, 16)) }));
    // Don't mix last parses and sent times. Three earlier editions are the minimum for a median.
    const parsed = sample('parsed');
    const field = parsed.length >= 3 && (!received || last?.parsed) ? 'parsed' : 'sent';
    const prior = field === 'parsed' ? parsed : sample('sent');
    const times = prior.map(x => x.m).sort((a, b) => a - b), n = prior.length;
    const usual = n < 3 ? null : Math.round((times[Math.floor((n - 1) / 2)] + times[Math.floor(n / 2)]) / 2);
    const clock = plan.target ? `target ${plan.target}${plan.limit ? ' · latest ' + plan.limit : ''}`
      : plan.start ? `starts ${plan.approximate ? '~' : ''}${plan.start}` : 'run time unknown';
    const deadline = plan.target ? mins(plan.target) : usual == null ? null : Math.max(usual, plan.start ? mins(plan.start) : 0);
    const missing = !days || (latest && history.has(latest) && !last);
    let status = 'timing unknown';
    if (!days) status = 'unreadable index';
    else if (received) {
      status = !history.has(latest) ? 'indexed' : missing ? 'unreadable'
        : last.content ? 'accepted' : ['substack', 'takeaways'].includes(family) ? 'filtered' : 'unreadable';
    } else if (over) status = `stopped, last run ${ENDED[src]}`;
    else if (today < due || (deadline != null && now < deadline) || (plan.start && now < mins(plan.start))) status = 'not due';
    else if (deadline != null && now > deadline) status = 'delayed';
    else if (deadline != null) status = 'due';
    const gap = days?.some(d => d < prev) && !days.includes(prev) && !(family === 'digest' && notDue(src, prev)) ? ` · skipped ${prev} in index (cause unknown)` : '';
    const mark = received ? last?.[field] : null;
    const observedMinute = !received ? (due === today && days ? now : null)
      : mark && d10(sgtTime(mark)) === due ? mins(sgtTime(mark).slice(11, 16)) : null;
    const delta = observedMinute == null || usual == null ? null : observedMinute - usual;
    const timing = usual == null ? 'usual time and delay unknown'
      : `usual ${field === 'parsed' ? 'parse' : 'send'} ${clockOf(usual)} · ${delta == null ? 'delay unknown'
        : (received ? '' : 'now ') + (delta > 0 ? '+' : '') + delta + ' min'} · median n=${n} (${prior.at(-1).d} to ${prior[0].d})`;
    return `<span class="edition" data-edition="${src}"><b class="${/delayed|unreadable/.test(status) ? 'ti-lag' : ''}">${esc(nameOn(family, src))} · ${status}</b>
      <br>${over ? 'No further run planned' : `Expected ${due} · ${clock}`}${gap}
      <br>Last accepted (parse) ${last?.parsed ? sgtTime(last.parsed) : 'unknown'}${last?.sent ? ' · sent ' + sgtTime(last.sent) : ''}
      ${latest ? ' · edition ' + latest + (missing && !received ? ' unreadable' : '') : ' · no verified edition'}
      <br>${timing}</span>`;
  }

  // Show today's delivery even when browsing an archive. Limit comparisons to the selected
  // family/model, on its existing gated RPC, after the selected edition is on screen.
  const receiptCache = new WeakMap();
  // Podcast and YouTube: the one line that stays in sight while the notes are closed. It says that today's Opus digest, or
  // the one on screen, is late or unreadable, and what that digest itself says is out of date or missing.
  function digestWarning(family, late) {
    const fs = feedState[family] || {}, el = $('#feedWarn');
    const said = [...late.filter(([src]) => src === 'opus' || src === fs.shown).map(([src, text]) =>
      /unreadable/.test(text) ? `${nameOn(family, src)}'s digest could not be read.` : `Today's digest by ${nameOn(family, src)} is late.`), ...(fs.warn || [])];
    el.textContent = said.length ? '⚠ ' + said.join(' ') : '';
    el.hidden = !said.length;
  }
  // What a digest prints before its first section: run counts, the reading key and flags go behind "Notes & data"; a summary
  // of the day (Gemini's "Desk Synthesis") stays in sight. `warn`: its own words, one sentence each, on what is out of date
  // since the recordings or was not covered.
  function digestIntro(html) {
    const box = new DOMParser().parseFromString(html || '', 'text/html').body;
    const words = (x) => x.textContent.replace(/\s+/g, ' ').trim();
    const nodes = [...box.childNodes], at = nodes.findIndex((x) => /^(desk synthesis|top line|bottom line|the take)\b/i.test(words(x)));
    const out = (list) => { const d = document.createElement('div'); d.append(...list); return words(d) ? d.innerHTML : ''; };
    const warn = [];
    for (const x of box.querySelectorAll('p, li')) {
      const parts = words(x).split(/(?<=[.!?])\s+(?=\S)|\s+·\s+/);
      if (/^🔴/.test(parts[0])) warn.push(parts[0].replace(/^🔴\s*/, ''));
      else for (const t of parts) if (/\bnot covered\b|\bno (?:digest )?hand-off exists\b|\bappears? to have failed\b|\bcould not be read\b/i.test(t)
        || (/\bstale\b/i.test(t) && !/not stale|stale since|omitted|excluded/i.test(t))) warn.push(t);
    }
    const line = (t) => { t = t.charAt(0).toUpperCase() + t.slice(1); return /[.!?]$/.test(t) ? t : t + '.'; };
    return { notes: out(at < 0 ? nodes : nodes.slice(0, at)), lead: out(at < 0 ? [] : nodes.slice(at)), warn: [...new Set(warn.map(line))].slice(0, 2) };
  }
  function delivery(family, index, date, rows, active, title = '') {
    const digest = family === 'digest', model = state.model, at = Date.now(), today = sgtToday();
    if (digest && indexFailed) index = null;
    const checked = index && (digest ? indexAt : feedState[feedView(family)]?.at) || at;
    const box = digest ? $('#digestMeta') : $('#feedMeta');
    const daily = feedView(family) !== family, mine = inView(family);
    // Only the signed-in Themes tab follows Antigravity + Opus; the Gemini switch on Questions and share links follows Carbon.
    const sources = Object.keys(editions[family]).filter(src => digest ? model === src
      : family !== 'takeaways' ? true : daily ? mine(src) : src === 'carbon');
    const history = receiptCache.get(index) || new Map();
    if (index) receiptCache.set(index, history);
    const prefix = digest ? model + '/' : '';
    const entry = d => prefix + d;
    if (date) history.set(entry(date), receipts(family, date, rows));
    const wanted = new Set(), days = {};
    for (const src of sources) {
      const dates = (index || []).filter(x => x && markDay(x.d) && x.d <= today &&
        (digest ? x.model === src : Array.isArray(x.sources) && x.sources.includes(src))).map(x => x.d);
      if (date && date <= today && history.get(entry(date))?.has(src)) dates.push(date);
      const incomplete = !digest && index?.some(x => !Array.isArray(x.sources));
      days[src] = !index || (incomplete && !dates.includes(today)) ? null
        : [...new Set(dates)].filter(d => scheduled(d, editions[family][src])).sort().reverse();
      if (days[src]?.length) wanted.add(days[src][0]);
    }
    for (const src of sources) for (const d of days[src]?.slice(0, 6) || []) if (d >= shiftDay(today, -14)) wanted.add(d);
    const paint = () => {
      const records = new Map([...wanted].filter(d => history.has(entry(d))).map(d => [d, history.get(entry(d))]));
      const told = sources.map((src) => [src, editionStatus(family, src, days[src], records, at)]);
      box.innerHTML = esc(title) + `<span class="deliveries">${told.map((x) => x[1]).join('')}</span>SGT · checked ${sgtTime(checked)} · last parse may include replays.`;
      if (DIGESTS.includes(family)) digestWarning(family, told.flatMap(([src, html]) => { const m = /<b class="ti-lag">([^<]*)/.exec(html); return m ? [[src, m[1]]] : []; }));
    };
    paint();
    if (digest && ONE) return; // stripped digest RPC omits both clocks
    async function load(d) {
      try {
        const page = digest && !editionOn(model, d) && pageOn(model, d);
        const detail = page ? [pageReceipt(page)] : digest ? [await rpc('dash_digest', { p_model: model, p_d: d })]
          : await readFeed(family, d, false);
        if (active()) history.set(entry(d), receipts(family, d, detail));
      } catch { if (active()) history.set(entry(d), null); }
    }
    const work = [...wanted].filter(d => !history.has(entry(d))).slice(0, 8);
    async function gather() {
      while (active() && work.length && !(digest && indexFailed)) {
        await Promise.all(work.splice(0, 2).map(load));
        if (active() && !(digest && indexFailed)) paint();
      }
    }
    if (work.length) gather();
  }

  // What each reader wrote about the shows (his ask, 28 Dec 2026): on Podcast and YouTube the buttons are Opus 5.6, Codex, Grok
  // and Gemini's own digest under the name of its model, Neon (his words, 31 Dec 2026: "put neon there in the tabs"); Substack keeps Grok, Codex and Neon.
  // Hidden pages stay stored. Not on a link with one tab. A failed read leaves the tab as it was, with its digests.
  const LISTED = ['youtube', 'podcast', 'substack'], READERS = ['grok', 'codex', 'neon'];
  const readersOf = (family) => (DIGESTS.includes(family) ? ['codex', 'grok'] : READERS);
  const DIGEST_ORDER = ['opus', 'codex', 'grok', 'gemini'];
  const listKey = (family, reader) => `${family}_${reader}`;
  let sourceLists = null, sourceListsAt = 0;
  async function readLists(force) {
    if (ONE || (!force && sourceLists && Date.now() - sourceListsAt < refreshAfter)) return;
    try {
      const rows = await rpc('dash_source_lists');
      if (Array.isArray(rows)) { sourceLists = rows.filter((x) => LISTED.some((f) => readersOf(f).some((r) => listKey(f, r) === x?.family)) && markDay(x.d) && x.d <= sgtToday()); sourceListsAt = Date.now(); }
    } catch { /* the digests stay */ }
  }
  const listsFor = (family) => (ONE || !LISTED.includes(family) ? [] : readersOf(family).flatMap((r) => (sourceLists || []).filter((x) => x.family === listKey(family, r)).map((x) => ({ reader: r, list: x }))));
  // The lists of one day. On Podcast and YouTube a reader whose notes for that day are not up keeps its button, with its newest notes before it.
  const listsOn = (family, key) => (!DIGESTS.includes(family) ? listsFor(family).filter((x) => x.list.d === key) : readersOf(family).flatMap((r) =>
    listsFor(family).filter((x) => x.reader === r && x.list.d <= key).sort((a, b) => (a.list.d < b.list.d ? 1 : -1)).slice(0, 1)));

  // Under the digest of a day, closed: every show Codex read for it, each with Codex's summary (his yes, 1 Jan 2027). Read when it is
  // opened, or when a link of News names a show that the digests do not have. Lists of earlier days have another form: button only.
  const SHOWS_SINCE = '2027-01-01';
  const allShows = (family, d) => (DIGESTS.includes(family) && d >= SHOWS_SINCE ? listsFor(family).find((x) => x.reader === 'codex' && x.list.d === d)?.list : null);
  const readList = async (list) => list.payload || (list.payload = await rpc('dash_source_list', { p_family: list.family, p_d: list.d }));
  function wireShows(list, family, active) {
    const box = $('#allShows'); if (!box) return;
    const body = box.querySelector('[data-list]');
    const fill = async () => {
      if (body.dataset.list === 'up') return;
      body.dataset.list = 'up'; body.textContent = 'Loading…';
      try { const p = await readList(list); if (!active()) return; body.innerHTML = window.MacroDeskSourceLists.html(p, `all-${family}`); window.MacroDeskSourceLists.wire(body); }
      catch { if (active()) { body.dataset.list = ''; body.textContent = 'This list could not be read. Close it and open it again.'; } }
    };
    box.ontoggle = () => { if (box.open) fill(); };
    $('#toAllShows').onclick = () => { box.open = true; fill(); box.scrollIntoView({ block: 'start' }); window.MacroDeskAttention?.reveal?.(box.querySelector('summary')); };
    if (list.payload) fill();
  }

  async function renderFeed(family, force = false) {
    if (feedTab() !== family) return; // a previous family's date control may still be settling
    clearOffer();
    const my = ++seq;
    const view = feedView(family), mine = inView(family);
    const fs = (feedState[view] ||= { index: null, date: null, source: null, rows: {}, ...(askedShow?.tab === family ? { date: askedShow.d, show: askedShow.key } : {}) });
    if (askedShow?.tab === family) askedShow = null;
    const active = () => my === seq && feedTab() === family && feedView(family) === view;
    fs.warn = []; fs.shown = ''; $('#feedWarn').hidden = true;
    if (family !== 'deepdive') $('#feedPrev').hidden = $('#feedNext').hidden = $('#feedDate').hidden = false;
    if (force || !fs.index?.length || Date.now() - fs.at >= refreshAfter) {
      $('#feedMeta').textContent = '';
      $('#feedDate').innerHTML = '';
      $('#feedDate').onchange = $('#feedPrev').onclick = $('#feedNext').onclick = null;
      $('#sourceSeg').innerHTML = '';
      $('#feedBody').innerHTML = '<div class="muted">Loading…</div>';
      try {
        const [next] = await Promise.all([rpc('dash_feed_index', { p_family: family }), LISTED.includes(family) ? readLists(force) : null]);
        if (!active()) return;
        if (!Array.isArray(next)) throw new Error();
        if (fs.date === fs.index?.[0]?.d) fs.date = null;
        fs.index = next.filter(x => markDay(x?.d) && x.d <= sgtToday() && hasDay(family, x));
        if (view !== family) { feedIndex = next; syncChrome(); }
        fs.at = Date.now();
        fs.rows = {};
      } catch {
        if (active()) {
          fs.at = 0;
          delivery(family, null, null, [], active);
          failedRead('feed', () => renderFeed(family, true));
        }
        return;
      }
    }
    const ds = [...new Set([...fs.index.map((x) => x.d), ...listsFor(family).map((x) => x.list.d)])].sort().reverse();
    if (family === 'deepdive' && ds.length) return renderDeepDives(ds, fs, active);
    if (!ds.length) { delivery(family, fs.index, null, [], active); $('#feedBody').innerHTML = `<div class="card empty">No ${esc(MAILED.includes(state.model) && view !== family ? SOURCE_NAME[state.model] + ' page' : FEEDS[family].name + ' emails')} ingested yet.</div>`; $('#feedDate').innerHTML = ''; $('#sourceSeg').innerHTML = ''; return; }
    if (!fs.date || !ds.includes(fs.date)) fs.date = ds[0];
    $('#feedDate').innerHTML = ds.map((d) => `<option value="${d}" ${d === fs.date ? 'selected' : ''}>${dayLabel(d)}${d === ds[0] ? ' · latest' : ''}</option>`).join('');
    $('#feedDate').onchange = (e) => { fs.date = e.target.value; renderFeed(family); };
    $('#feedPrev').onclick = () => { const i = ds.indexOf(fs.date); if (i + 1 < ds.length) { fs.date = ds[i + 1]; renderFeed(family); } };
    $('#feedNext').onclick = () => { const i = ds.indexOf(fs.date); if (i > 0) { fs.date = ds[i - 1]; renderFeed(family); } };
    $('#feedBody').innerHTML = '<div class="muted">Loading…</div>';
    const key = fs.date;
    $('#feedMeta').textContent = '';
    $('#sourceSeg').innerHTML = '';
    try {
      const next = fs.rows[key] || await readFeed(family, key);
      if (!active()) return;
      if (!Array.isArray(next)) throw new Error();
      fs.rows[key] = next.filter(x => x?.source && (!x.d || x.d === key) && (!x.family || x.family === family) && mine(x.source));
    } catch {
      if (active()) {
        delivery(family, fs.index, key, [], active, 'Selected edition unreadable');
        failedRead('feed', () => renderFeed(family, true));
      }
      return;
    }
    const lists = listsOn(family, key), rows = [...(fs.rows[key] || []), ...lists.map((x) => ({ source: x.reader, d: key, family }))];
    if (!rows.length) {
      delivery(family, fs.index, key, [], active, 'Selected edition unreadable');
      $('#feedBody').innerHTML = '<div class="card empty">Nothing for this date.</div>';
      return;
    }
    const sources = [...new Set(rows.map((r) => r.source))];
    // A link to one show opens the digest that holds it, the Opus one first.
    const every = allShows(family, key); let lost = false;
    if (fs.show) { const key = fs.show; fs.show = null; fs.source = ['opus', 'gemini'].find((s) => rows.some((r) => r.source === s && (r.sections || []).some((x) => window.MacroDeskLinks.showIn(x.html, key)))) || null; lost = !fs.source; }
    if (DIGESTS.includes(family)) sources.sort((a, b) => DIGEST_ORDER.indexOf(a) - DIGEST_ORDER.indexOf(b));
    // Podcast and YouTube open on the Opus digest, the one he likes (30 Dec 2026), whatever book is picked elsewhere.
    const pref = [fs.source, DIGESTS.includes(family) ? 'opus' : state.model, 'carbon', 'opus', 'fable', 'chatgpt', 'grokbot', 'gemini', 'claude'];
    // A reader's list opens only when it is pressed; the tab itself opens on a digest.
    const src = pref.find((s) => s && sources.includes(s) && (s === fs.source || !lists.some((x) => x.reader === s))) || sources.find((s) => !lists.some((x) => x.reader === s && x.list.d !== key)) || sources[0];
    // Only a click pins a source. An automatic choice should advance when a preferred edition arrives.
    $('#sourceSeg').innerHTML = sources.length > 1 ? sources.map((s) => `<button data-src="${esc(s)}" class="${s === src ? 'active' : ''}">${esc(nameOn(family, s))}</button>`).join('') : '';
    $('#sourceSeg').hidden = sources.length < 2;
    document.querySelectorAll('#sourceSeg button').forEach((b) => (b.onclick = () => { fs.source = b.dataset.src; renderFeed(family); }));
    let parts = rows.filter((r) => r.source === src);
    let which = '';
    if (view !== family) {
      parts = [...parts].sort((a, b) => String(b.sent_at).localeCompare(String(a.sent_at)));
      const old = parts.slice(1).find((r) => r.gmail_id === dayPages.shown);
      dayPages = { model: state.model, shown: old ? old.gmail_id : '' };
      if (old) which = `<p class="note rest-note">Earlier page of this day, mailed ${esc(mailTime(old))}. <button type="button" class="linkbtn" id="latestPage">Show the latest</button></p>`;
      else if (parts.length > 1) which = `<p class="note rest-note" data-about>Made again, mailed ${esc(mailTime(parts[0]))}. ${parts.slice(1).map((r) => `<button type="button" class="linkbtn" data-mail="${esc(r.gmail_id)}">Show the page of ${esc(mailTime(r))}</button>`).join(' ')}</p>`;
      parts = [old || parts[0]];
    }
    const list = lists.find((x) => x.reader === src)?.list;
    const listed = list ? ` · on the dashboard since ${sgtTime(list.built_at)}` : Object.hasOwn(editions[family], src) ? '' : ' · outside active list, timing unknown';
    fs.title = `Viewing ${nameOn(family, src)} · ${list?.d || key}${listed}`;
    const intros = DIGESTS.includes(family) && !list ? parts.map((r) => digestIntro(r.intro)) : null;
    fs.shown = src; fs.warn = [...new Set(intros?.flatMap((x) => x.warn) || [])];
    delivery(family, fs.index, key, rows, active, fs.title);
    // Podcast and YouTube: whose words these are, of which day, and since when they stand here.
    const on = list?.d || key, up = list ? list.built_at : parts[0]?.sent_at, past = on < sgtToday();
    const day = DIGESTS.includes(family) ? `<p data-day class="page-day${past ? ' past' : ''}"><b>${esc(nameOn(family, src))}, ${past ? '' : 'today, '}${esc(dayLabel(on))}</b>${
      past ? key === ds[0] ? " · today's notes are not up yet" : on < key ? ` · none for ${esc(dayLabel(key))}` : ' · an earlier day' : up ? ` · up since ${sgtTime(up).slice(11)}` : ''}</p>` : '';
    if (list) {
      try {
        const kept = await readList(list);
        if (!active()) return;
        $('#feedBody').innerHTML = day + window.MacroDeskSourceLists.html(kept, `sl-${family}`);
        window.MacroDeskSourceLists.wire($('#feedBody'));
      } catch { if (active()) failedRead('feed', () => renderFeed(family, true)); }
      return;
    }
    const qOnly = family === 'takeaways' && state.tab === 'questions';
    const openRe = qOnly ? /question|qxx/i : FEEDS[family].open;
    const included = s => !qOnly || /question|qxx|brier|scorecard/i.test(s.title);
    if (!parts.some(r => (!qOnly && r.intro?.trim()) || (r.sections || []).some(included))) {
      $('#feedBody').innerHTML = `<div class="card empty">${qOnly ? 'No questions section' : 'No displayable sections'} in this edition.</div>`;
      return;
    }
    if (family === 'takeaways' && onThemes()) {
      // The day of the page in plain sight, and whether it is an earlier morning's (30 Dec 2026).
      const past = key < sgtToday(), newest = key === fs.index[0]?.d;
      const day = DAILY.includes(state.model) && ownThemes() && state.tab !== 'olderpages' ? `<p data-day class="page-day${past ? ' past' : ''}"><b>${esc(SOURCE_NAME[src])}, ${past ? '' : 'today, '}${esc(dayLabel(key))}</b>${past ? newest ? ` · today's page is not up yet` : ' · an earlier page' : parts[0].sent_at ? ` · up since ${esc(mailTime(parts[0]))}` : ''}</p>` : '';
      $('#feedBody').innerHTML = day + which + (parts.map((r, i) => geminiThemes(r, parts.length > 1, i)).join('') || '<div class="card empty">Nothing for this date.</div>');
      window.MacroDeskPosts?.items($('#feedBody'));
      window.MacroDeskLinks?.dress($('#feedBody'));
      if (onBrief()) { window.MacroDeskBrief?.forget(); window.MacroDeskBrief?.dress($('#feedBody')); }
      const latest = $('#latestPage'); if (latest) latest.onclick = () => { dayPages.shown = ''; renderFeed(family); };
      document.querySelectorAll('#feedBody [data-mail]').forEach((b) => (b.onclick = () => { dayPages.shown = b.dataset.mail; renderFeed(family); }));
      return;
    }
    if (every && lost) { try { await readList(every); } catch { /* the page says that the show is not on it */ } if (!active()) return; }
    const showsBox = every ? `<details class="card tt-fold" id="allShows"><summary><b>All shows read</b> <span class="muted small">by Codex, not checked by Opus</span></summary><div data-list></div></details>` : '';
    $('#feedBody').innerHTML = (every ? day.replace('</p>', ' <button type="button" class="linkbtn" id="toAllShows">All shows read</button></p>') : day) + (qOnly ? '<p class="note">Gemini keeps its own open questions; they are shown as each edition printed them (not scored here).</p>' : '') + parts.map((r, k) => `
      ${parts.length > 1 ? `<h2 class="sec">${esc(r.subject)}</h2>` : ''}
      ${intros ? (intros[k].notes ? `<div class="card rich small" data-about>${intros[k].notes}</div>` : '') + (intros[k].lead ? `<div class="card rich small" style="margin-bottom:12px">${intros[k].lead}</div>` : '')
        : r.intro && !qOnly ? `<div class="card rich small" style="margin-bottom:12px">${r.intro}</div>` : ''}
      ${(r.sections || []).filter(included).map((s, i) => `<div class="card" style="margin-bottom:10px"><details ${openRe.test(s.title) || (i === 0 && !r.sections.some((x) => openRe.test(x.title))) ? 'open' : ''}>
        <summary><b>${esc(s.title || 'Digest')}</b></summary><div class="rich">${s.html}</div></details></div>`).join('')}
    `).join('') || '<div class="card empty">Nothing for this date.</div>';
    if (every) { $('#feedBody').insertAdjacentHTML('beforeend', showsBox); wireShows(every, family, active); }
    if (family === 'grok') window.MacroDeskPosts?.wire($('#feedBody'));
  }

  // Deep dives tab (17 Dec 2026, his ask): no date picker; every edition newest first, the newest open. Since 31 Dec 2026
  // (his ask) each opens with its IN SHORT section (prompt step 6a): the headline names it in the list, its bullets stand in
  // plain sight, and the sections of the note follow closed. The call log waits closed in one line on top:
  // the newest edition's CALL LOG section (every call so far with its score; prompt step 6 from 21 Dec),
  // or, for editions before it, each edition's own scored-past-calls section.
  async function renderDeepDives(ds, fs, active) {
    $('#feedDate').innerHTML = ''; $('#sourceSeg').innerHTML = ''; $('#sourceSeg').hidden = true;
    $('#feedPrev').hidden = $('#feedNext').hidden = $('#feedDate').hidden = true;
    $('#feedMeta').textContent = `${ds.length} deep dive${ds.length > 1 ? 's' : ''} · Mon and Thu 16:37 SGT · newest first · tap a day to open it`;
    const need = ds.slice(0, 60).filter((d) => !fs.rows[d]);
    if (need.length) $('#feedBody').innerHTML = '<div class="muted">Loading…</div>';
    try {
      const got = await Promise.all(need.map((d) => rpc('dash_feed', { p_family: 'deepdive', p_d: d })));
      need.forEach((d, i) => { fs.rows[d] = (Array.isArray(got[i]) ? got[i] : []).filter((x) => x?.d === d && x.family === 'deepdive'); });
    } catch {
      if (active()) failedRead('feed', () => renderFeed('deepdive', true));
      return;
    }
    if (!active()) return;
    const eds = ds.slice(0, 60).flatMap((d) => [...fs.rows[d]].sort((a, b) => String(b.sent_at).localeCompare(String(a.sent_at))));
    const isLog = (t) => /call log/i.test(t || '');
    const isScored = (t) => /scor|past calls/i.test(t || '');
    const day = (r) => new Date(`${r.d}T00:00:00Z`).toUTCString().slice(0, 11);
    const title = (r) => esc(String(r.subject || '').replace(/^DEEP DIVE\s*[—–-]\s*/i, '').replace(/\s*\[[^\]]*\]\s*$/, ''));
    const isShort = (t) => /^\s*in short\b/i.test(t || '');
    const logEd = eds.find((r) => (r.sections || []).some((s) => isLog(s.title)));
    // The line says what the log is and how the calls stand, so it need not be opened to know.
    const logCard = (about, html) => `<div class="card" style="margin-bottom:12px"><details><summary><b>Call log</b> <span class="muted small">${esc(about)}</span></summary><div class="rich">${html}</div></details></div>`;
    let top;
    if (logEd) {
      const s = logEd.sections.find((x) => isLog(x.title)), box = document.createElement('template');
      box.innerHTML = s.html;
      const record = [...box.content.querySelectorAll('td, p, li')].map((x) => x.textContent.replace(/\s+/g, ' ').trim()).find((x) => /^Record:/i.test(x) && x.length < 120);
      top = logCard(`every call made in these notes and how it turned out${record ? ` · ${record.replace(/^Record:\s*/i, '')}` : ''} · as of ${day(logEd)}`, s.html);
    } else {
      const scored = eds.map((r) => ({ r, s: (r.sections || []).find((x) => isScored(x.title)) })).filter((x) => x.s);
      top = logCard('every call made in these notes and how it turned out', scored.length ? scored.map(({ r, s }) => `<p class="muted small">Scored in the ${esc(day(r))} deep dive</p>${s.html}`).join('')
        : '<p class="muted">No call log yet; each deep dive scores the earlier calls inside its own note below.</p>');
    }
    // The first line of IN SHORT is the headline; the rest is the summary.
    const short = (r) => {
      const s = (r.sections || []).find((x) => isShort(x.title)); if (!s) return null;
      const box = document.createElement('template'); box.innerHTML = s.html;
      const head = box.content.querySelector('p'), name = head?.textContent.replace(/\s+/g, ' ').trim();
      if (!name) return { name: '', html: s.html };
      head.remove(); return { name, html: box.innerHTML };
    };
    $('#feedBody').innerHTML = top + eds.map((r, i) => {
      const secs = (r.sections || []).filter((s) => !isLog(s.title) && !isShort(s.title)), brief = short(r);
      const inner = `${brief ? `<div class="rich" style="margin:8px 0 12px">${r.d < sgtToday() ? '<p class="muted small">As written that day. The call log says how it turned out.</p>' : ''}${brief.html}</div>` : ''}${r.intro ? `<div class="rich small" style="margin-bottom:8px">${r.intro}</div>` : ''}${secs.map((s) => s.title || brief
        ? `<details ${!brief && FEEDS.deepdive.open.test(s.title) ? 'open' : ''} style="margin:6px 0"><summary><b>${esc(s.title || 'The full note')}</b></summary><div class="rich">${s.html}</div></details>`
        : `<div class="rich">${s.html}</div>`).join('')}`;
      return `<div class="card" style="margin-bottom:10px"><details ${i === 0 ? 'open' : ''}><summary><b>${esc(day(r))}</b> · ${brief?.name ? esc(brief.name) : title(r)}</summary>${inner}</details></div>`;
    }).join('') || '<div class="card empty">No deep dives ingested yet.</div>';
  }

  // A Gemini edition laid out like the Fable and Opus Themes page (28 Nov 2026, his ask): the 60-second summary
  // first, then one card per theme (split on the edition's own "THEME 1" / "Theme A" headings), then the other
  // sections collapsed, synthesis and open questions open, the trade book last (the book itself is on Trades).
  function splitThemes(html) {
    const box = document.createElement('div'); box.innerHTML = html;
    const re = /^\s*THEME\s*(\d{1,2}(?!\d)|[A-H](?![A-Za-z]))\s*[:.—–-]?\s*/i;
    let heads = [...box.querySelectorAll('*')].filter((e) => re.test(e.textContent) && e.textContent.trim().length < 400);
    heads = heads.filter((e) => !heads.some((o) => o !== e && e.contains(o))); // innermost match only
    // A bare "THEME 1" badge inside its title line: use the line, not the badge.
    heads = heads.map((e) => (e.textContent.trim().replace(re, '') === '' && e.parentElement && e.parentElement !== box ? e.parentElement : e));
    heads = heads.filter((e, i) => heads.indexOf(e) === i);
    if (heads.length < 2) return null;
    const out = [];
    const pre = document.createRange(); pre.setStart(box, 0); pre.setEndBefore(heads[0]);
    const lead = document.createElement('div'); lead.appendChild(pre.cloneContents());
    heads.forEach((h, i) => {
      const r = document.createRange(); r.setStartAfter(h);
      if (i + 1 < heads.length) r.setEndBefore(heads[i + 1]); else r.setEnd(box, box.childNodes.length);
      const d = document.createElement('div'); d.appendChild(r.cloneContents());
      // The line shown open, as Fable's lean: Carbon prints "Lean:", Neon "Transmission:", Pipeline Neon only "What happened:".
      const txt = d.textContent.replace(/\s+/g, ' ');
      let lean = '';
      for (const lab of ['Lean', 'Transmission', 'What happened']) {
        const m = txt.match(new RegExp(`\\b${lab}\\s*:\\s*`));
        if (m) { const body = txt.slice(m.index + m[0].length); const cut = body.search(/\s(?:\d\.\s)?(?:Invalidation[^:]{0,20}|Risk Gate|Qxx Action|The voices|New vs echo|Positioning|EXTREME CHECK):/);
          lean = `<p><b>${esc(lab)}:</b> ${esc((cut > 0 ? body.slice(0, cut) : body).slice(0, 700))}</p>`; break; }
      }
      out.push({ title: h.textContent.trim().replace(/\s+/g, ' ').replace(re, (m, k) => `${k}. `), lean, html: d.innerHTML });
    });
    return { lead: lead.textContent.trim() ? lead.innerHTML : '', themes: out };
  }
  function geminiThemes(r, many, i) {
    // From 23 Dec 2026 an edition groups its themes by the age of the news; older ones return null here (gemini-themes.js).
    // If its layout ever breaks that reader, the older view below still shows every section.
    try {
      const byAge = window.MacroDeskGeminiThemes?.html(r, { many, uid: i, canGo: !ONE });
      if (byAge) return byAge;
    } catch (e) { console.error('Gemini themes by age', e); }
    const secs = r.sections || [];
    const pick = (re) => secs.filter((s) => re.test(s.title || ''));
    const sixty = pick(/24\s*H.*60\s*SECONDS|60\s*SECONDS|TOP LINE/i);
    const themes = pick(/\bTHEMES\b/i).filter((s) => !sixty.includes(s) && !/CROSS-THEME/i.test(s.title || ''));
    const book = pick(/TRADE BOOK|POSITIONS|PORTFOLIO/i).filter((s) => !sixty.includes(s) && !themes.includes(s));
    const rest = secs.filter((s) => !sixty.includes(s) && !themes.includes(s) && !book.includes(s));
    const card = (s, open) => `<div class="card"><details ${open ? 'open' : ''}><summary><b>${esc(s.title || 'Digest')}</b></summary><div class="rich">${s.html}</div></details></div>`;
    const themeHtml = themes.map((s) => {
      const sp = splitThemes(s.html);
      if (!sp) return `<article class="card theme"><h3>${esc(s.title)}</h3><div class="rich">${s.html}</div></article>`;
      return (sp.lead ? `<div class="card rich small" style="margin-bottom:12px">${sp.lead}</div>` : '') + sp.themes.map((t) => `
        <article class="card theme">
          <h3>${esc(t.title)}</h3>
          ${t.lean ? `<div class="lean rich">${t.lean}</div>` : ''}
          <details><summary>Full theme — what happened, voices, positioning, sources</summary><div class="rich">${t.html}</div></details>
        </article>`).join('');
    }).join('');
    return `${many ? `<h2 class="sec">${esc(r.subject)}</h2>` : ''}
      <div class="card sixty"><h2 class="sec">The last 24h in 60 seconds</h2>${sixty.length ? sixty.map((s) => `<div class="rich">${s.html}</div>`).join('') : '<p class="muted small">This edition prints no 60-second summary.</p>'}</div>
      ${themes.length ? '<h2 class="sec">Themes</h2>' : ''}${themeHtml}
      <div class="section-grid">${rest.map((s) => card(s, /SYNTHESIS|OPEN QUESTIONS|QXX/i.test(s.title || ''))).join('')}${book.map((s) => card(s, false)).join('')}</div>`;
  }

  // ---------- themes ----------
  let compareShown = '', compareDays = []; // the Comparison button's rows, newest first (compare.js)
  const datesFor = (m) => m === 'compare' ? compareDays.map((x) => x.d) : (editionList() || []).filter((x) => x?.model === m && markDay(x.d) && x.d <= sgtToday()).map((x) => x.d);
  // New-format pages (theme-pages.js, migration 055; his ask, 23 Dec 2026): from this day the Fable and Opus buttons show the
  // model's page. Older days keep the edition as it was emailed. A day that has both, or pages at more than one effort
  // (migration 056; his ask, 23 Dec: four runs on 24 Dec), gets a small switch.
  const PAGES_FROM = '2026-12-23';
  let feedIndex = null; // the days of the Gemini and Antigravity pages, as last read
  let pageList = [], pagesFailed = false, merged = null, layout = null, effort = '', pageShown = '', pageBack = 0;
  const pageCache = new Map(), EFFORTS = { max: 'Max effort', high: 'High effort' };
  // A link with one tab never asks for the pages.
  async function loadPages() {
    if (ONE) return;
    const feeds = rpc('dash_feed_index', { p_family: 'takeaways' }).then((x) => { if (Array.isArray(x)) feedIndex = x; }).catch(() => {});
    try {
      const rows = await rpc('dash_theme_pages');
      if (!Array.isArray(rows)) throw new Error();
      pageList = rows.filter((x) => ['fable', 'opus'].includes(x?.model) && markDay(x.d) && x.d <= sgtToday());
      pagesFailed = false;
    } catch { pagesFailed = true; }
    await feeds;
  }
  // The newest day a daily button has. When that is not today, the button says so.
  function newestPage(m) {
    if (!MAILED.includes(m)) return datesFor(m)[0];
    return (feedIndex || []).filter((x) => markDay(x?.d) && x.d <= sgtToday() && Array.isArray(x.sources) && x.sources.some((s) => onButton(m, s))).map((x) => x.d).sort().pop();
  }
  const shortDay = (d) => dayLabel(d).replace(',', '');
  function lastPage(m) {
    const d = newestPage(m);
    return d && d < sgtToday() ? `last ${shortDay(d)}` : '';
  }
  // Max first, as the database sends them; the effort he chose last when that day has it.
  const pagesOn = (m, d) => pageList.filter((x) => x.model === m && x.d === d);
  const pageOn = (m, d) => { const all = pagesOn(m, d); return all.find((x) => x.effort === effort) || all[0]; };
  const editionOn = (m, d) => (state.index?.digests || []).some((x) => x?.model === m && x.d === d);
  const pageReceipt = (p) => ({ model: p.model, d: p.d, parsed_at: p.built_at, sections: [{ html: 'page' }] });
  // The emailed editions and the pages in one list, newest first. The same object until either list is read again.
  function editionList() {
    const base = state.index?.digests;
    if (!Array.isArray(base) || !pageList.length) return base;
    if (merged?.base !== base || merged.pages !== pageList) {
      merged = { base, pages: pageList, list: [...base, ...pageList.filter((p) => !editionOn(p.model, p.d) && p === pagesOn(p.model, p.d)[0])].sort((a, b) => (a.d < b.d ? 1 : a.d > b.d ? -1 : 0)) };
    }
    return merged.list;
  }
  $('#dateSel').onchange = (e) => { state.date = e.target.value; renderThemes(); };
  $('#prevDay').onclick = () => step(1);
  $('#nextDay').onclick = () => step(-1);
  function step(k) { const ds = datesFor(state.model); const i = ds.indexOf(state.date); const j = i + k; if (j >= 0 && j < ds.length) { state.date = ds[j]; renderThemes(); } }

  // Theme card body (owner's ask 19 Dec 2026): source links on the card, full theme opens in place.
  const LINK_KIND = { x: 'X', sub: 'Substack', yt: 'YouTube', pod: 'Podcast', slack: 'Slack', press: 'Press' };
  function themeBody(html) {
    const parts = window.MacroDeskThemes?.split ? window.MacroDeskThemes.split(html) : { groups: [], body: html };
    const links = parts.groups.map((g) => `<span class="tl-group"><span class="tl-lab">${esc(g.label)}</span>${g.links.map((l) =>
      `<a class="tl k-${esc(l.kind)}" href="${esc(l.href)}" target="_blank" rel="noopener noreferrer" title="${esc(LINK_KIND[l.kind] || '')}">${esc(l.text)}</a>`).join('')}</span>`).join('');
    return `${links ? `<div class="tlinks">${links}</div>` : ''}
          <details class="tfull"><summary>Open the full theme: what happened, voices, positioning, expressions</summary><div class="rich">${parts.body}</div></details>`;
  }

  async function renderThemes() {
    const my = ++seq;
    if (!still()) clearOffer();
    const active = () => my === seq && onThemes() && !feedTab();
    const status = (g, title) => delivery('digest', editionList(), g || title ? state.date : null, g ? [g] : [], active, title);
    $('#digestMeta').textContent = '';
    if (state.model === 'compare') return renderCompare(active);
    const ds = datesFor(state.model);
    if (!ds.length) { status(); $('#themesBody').innerHTML = '<div class="card empty">No digests ingested for this model yet.</div>'; $('#dateSel').innerHTML = ''; return; }
    if (!state.date || !ds.includes(state.date)) state.date = ds[0];
    $('#dateSel').innerHTML = ds.map((d) => `<option value="${d}" ${d === state.date ? 'selected' : ''}>${dayLabel(d)}${d === ds[0] ? ' · latest' : ''}</option>`).join('');
    const page = pageOn(state.model, state.date), both = page && editionOn(state.model, state.date);
    const showPage = page && (!both || (layout || (state.date < PAGES_FROM ? 'old' : 'new')) === 'new');
    const views = [...pagesOn(state.model, state.date).map((x) => [x.effort || 'new', EFFORTS[x.effort] || 'New layout', showPage && x === page]),
      ...(both ? [['old', 'As emailed', !showPage]] : [])];
    const layouts = (views.length > 1 ? `<div class="seg tt-layout" role="group" aria-label="Version">${views.map(([x, nm, on]) =>
      `<button type="button" data-layout="${x}" class="${on ? 'active' : ''}" aria-pressed="${on}">${nm}</button>`).join('')}</div>` : '');
    const bindLayouts = () => document.querySelectorAll('#themesBody [data-layout]').forEach((b) => { b.onclick = () => {
      const x = b.dataset.layout;
      if (both) layout = x === 'old' ? 'old' : 'new';
      if (EFFORTS[x]) effort = x;
      renderThemes();
    }; });
    if (showPage) return renderPage(page, layouts, bindLayouts, status, active);
    if (!still()) $('#themesBody').innerHTML = '<div class="muted">Loading…</div>';
    let g;
    try {
      g = await rpc('dash_digest', { p_model: state.model, p_d: state.date });
      if ((g?.model && g.model !== state.model) || (g?.d && g.d !== state.date)) throw new Error();
    } catch {
      if (active()) {
        status(null, 'Selected edition unreadable');
        failedRead('themes', renderThemes);
      }
      return;
    }
    if (!active()) return;
    if (!g) { status(null, 'Selected edition unreadable'); $('#themesBody').innerHTML = '<div class="card empty">Not found.</div>'; return; }
    status(g, `${pagesFailed ? 'New-format pages could not be loaded · ' : ''}Viewing ${state.date} · built ${g.built || '—'} SGT`);
    const sub = (g.subject || '').split('|').slice(1).join('|').trim();
    const secs = (g.sections || []).filter((s) => s.key !== 'themes_intro' &&
      (['radar', 'tape', 'ledger', 'synthesis', 'stances', 'odds'].includes(s.key) || /ODDS BOARD/i.test(s.title || '')));
    const nameOf = { radar: 'Radar', tape: 'Tape', ledger: 'Ledger', synthesis: 'Cross-theme synthesis & caveats', stances: 'Stance shifts', odds: 'Open questions · odds board' };
    // An edition whose 60s bullets already carry their own numbers (or group headings and · bullets) prints them as
    // written; auto-numbering on top gave "2. 1." on the phone (21 Dec 2026).
    const sixtyList = (items) => {
      // Read the marker from the text with tags removed, so "1. x", "<b>1.</b> x" and "<b>1. x</b>" all count (22 Dec 2026).
      const plain = (li) => String(li).replace(/<[^>]*>/g, ' ').replace(/&nbsp;|&#160;/gi, ' ').replace(/\s+/g, ' ').trim();
      const own = items.some((li) => /^(?:\(?\d{1,3}[.)]|[·•▪◦‣–—-])(?:\s|$)/.test(plain(li)));
      // In such a list a short unmarked line ("Energy and commodities") is a group heading: print it bold.
      const head = (li) => { const t = plain(li); return t.length <= 45 && !/[.:;]$/.test(t) && !/^(?:\(?\d{1,3}[.)]|[·•▪◦‣–—-])(?:\s|$)/.test(t); };
      return own ? `<ol class="rich ownnum">${items.map((li) => `<li${head(li) ? ' class="sub"' : ''}>${li}</li>`).join('')}</ol>`
        : `<ol class="rich">${items.map((li) => `<li>${li}</li>`).join('')}</ol>`;
    };
    $('#themesBody').innerHTML = `${layouts}
      ${sub ? `<div class="subject">Odds moved: ${esc(sub)}</div>` : ''}
      <div class="card sixty"><h2 class="sec">The last 24h in 60 seconds</h2>${(g.sections || []).filter((s) => s.key === 'sixty_intro').map((s) => `<div class="rich small">${s.html}</div>`).join('')}${sixtyList(g.sixty || [])}</div>
      <h2 class="sec">Themes <button type="button" id="themesExpand" class="linkbtn">Open all</button></h2>
      ${!ONE ? (g.sections || []).filter(s => s.key === 'themes_intro').map(s => `<div class="card rich">${s.html}</div>`).join('') : ''}
      ${(g.themes || []).map((t) => `
        <article class="card theme">
          <h3>${t.n}. ${esc(t.title)}</h3>
          ${t.breadth ? `<div class="breadth">${esc(t.breadth)}</div>` : ''}
          ${t.lean_html ? `<div class="lean rich">${t.lean_html}</div>` : ''}
          ${themeBody(t.html)}
        </article>`).join('')}
      <div class="section-grid">
        ${secs.map((s) => `<div class="card"><details ${s.key === 'synthesis' || /ODDS BOARD/i.test(s.title || '') ? 'open' : ''}><summary><b>${esc(nameOf[s.key] || s.title)}</b></summary><div class="rich">${s.html}</div></details></div>`).join('')}
      </div>`;
    bindLayouts();
    const ex = $('#themesExpand');
    if (ex) ex.onclick = () => {
      const all = [...document.querySelectorAll('#themesBody details.tfull')];
      const open = !all.every((d) => d.open);
      all.forEach((d) => { d.open = open; });
      ex.textContent = open ? 'Close all' : 'Open all';
    };
  }

  // One new-format page. The ten-minute refresh and a visit to another tab leave an unchanged page alone, so the opened
  // sources stay open; coming back from an Attention tag returns to the same place.
  async function renderPage(page, layouts, bindLayouts, status, active) {
    const key = `${page.model}/${page.d}/${page.effort || ''}/${page.built_at}`, body = $('#themesBody');
    const back = () => { if (pageBack) { const y = pageBack; pageBack = 0; window.scrollTo(0, y); } };
    const stamp = () => status(pageReceipt(page), `Viewing ${page.d}${EFFORTS[page.effort] ? ` · ${EFFORTS[page.effort].toLowerCase()}` : ''} · loaded ${sgtTime(page.built_at)}`);
    if (pageShown === key && body.querySelector('.tt-head')) {
      // A second page of the day may have arrived meanwhile: only the switch changes.
      body.querySelector('#ttViews').innerHTML = layouts;
      stamp(); bindLayouts(); back(); return;
    }
    body.innerHTML = '<div class="muted">Loading…</div>';
    try {
      const p = pageCache.get(key) || await rpc('dash_theme_page', { p_model: page.model, p_d: page.d, p_effort: page.effort || '' });
      if (p?.model !== page.model || p.d !== page.d || (p.effort || '') !== (page.effort || '')) throw new Error();
      pageCache.set(key, p);
      if (!active()) return;
      body.innerHTML = `<div id="ttViews">${layouts}</div>${window.MacroDeskThemePages.html(p)}`;
    } catch {
      if (active()) { status(null, 'Selected page unreadable'); failedRead('themes', renderThemes); }
      return;
    }
    pageShown = key;
    stamp(); bindLayouts();
    window.MacroDeskPosts?.items(body);
    window.MacroDeskLinks?.dress(body);
    window.MacroDeskThemePages.bind(body, (t, row) => { pageBack = window.scrollY; if (row) window.MacroDeskAttention?.aim?.(t, row); [...document.querySelectorAll(TAB_BUTTONS)].find((b) => b.dataset.tab === t)?.click(); });
    back();
  }

  // The Comparison button: one small read brings every day's rows.
  async function renderCompare(active) {
    if (!compareDays.length) { $('#dateSel').innerHTML = ''; $('#themesBody').innerHTML = '<div class="muted">Loading…</div>'; }
    try {
      const rows = await rpc('dash_edition_compare');
      if (!Array.isArray(rows)) throw new Error();
      if (!active()) return;
      compareDays = rows.filter((x) => markDay(x?.d) && x.d <= sgtToday()).sort((a, b) => (a.d < b.d ? 1 : -1));
    } catch {
      if (active()) failedRead('themes', renderThemes);
      return;
    }
    const ds = datesFor('compare');
    if (!ds.length) { $('#dateSel').innerHTML = ''; $('#themesBody').innerHTML = '<div class="card empty">No comparison written yet.</div>'; return; }
    if (!ds.includes(state.date)) state.date = ds[0];
    $('#dateSel').innerHTML = ds.map((d) => `<option value="${d}" ${d === state.date ? 'selected' : ''}>${dayLabel(d)}${d === ds[0] ? ' · latest' : ''}</option>`).join('');
    const on = compareDays.find((x) => x.d === state.date);
    $('#digestMeta').textContent = on.built_at ? `compared ${sgtTime(on.built_at)}` : '';
    // The five-minute refresh leaves an unchanged page alone, so an opened list stays open.
    const out = window.MacroDeskCompare.html(compareDays, state.date, { esc, dayLabel });
    if (out === compareShown && $('#themesBody :is(.cmp-cols, .cmp-runs)')) return;
    $('#themesBody').innerHTML = compareShown = out;
  }

  // ---------- trades ----------
  async function renderTrades() {
    const my = ++seq;
    const active = () => my === seq && state.tab === 'trades';
    if (!still()) {
      $('#freshness').textContent = '';
      $('#tradeMeta').textContent = '';
      $('#analytics').innerHTML = '';
      if ($('#scorecard')) $('#scorecard').innerHTML = '';
      if ($('#annualBridge')) $('#annualBridge').textContent = '';
      if ($('#periodNote')) $('#periodNote').textContent = '';
      syncTradeView();
      $('#tradesBody').textContent = '';
      $(state.tview === 'stats' ? '#analytics' : '#tradesBody').innerHTML =
        '<div class="muted" role="status">Loading trades…</div>';
    }
    let full;
    try {
      full = await rpc('dash_trades', { p_model: state.model });
      if (!Array.isArray(full?.trades)) throw new Error();
    } catch {
      if (active()) {
        if (!still()) $('#tradeDate').innerHTML = '';
        failedRead('trades', renderTrades);
      }
      return;
    }
    if (!active()) return;
    $('#freshness').textContent = bookHeading(full.book);
    const days = bookDays(full);
    if (state.asof && !days.includes(state.asof)) state.asof = null;
    $('#tradeDate').innerHTML = days.map((d, i) => `<option value="${i ? d : ''}" ${(i ? d : null) === state.asof ? 'selected' : ''}>${dayLabel(d)}${i ? '' : ' · latest'}</option>`).join('');
    const book = state.asof ? bookAsOf(full, state.asof) : full;
    // YTD (owner's ask, 14 Dec 2026): the year alone, a trade carried over from 31 Dec counting from its year-end mark.
    const data = state.period === 'ytd' ? window.MacroDeskYTD?.ytdView?.(book, state.asof || sgtToday(), null, annualValue, !!UPKEEP_STOPPED) : book;
    if (!data) {
      syncPeriod({});
      $('#analytics').textContent = '';
      $('#periodNote').textContent = 'YTD unavailable';
      $('#tradesBody').textContent = 'Reload the page or choose ITD.';
      return;
    }
    syncPeriod(data);
    renderAnalytics(data);
    if (state.sub === 'entered') renderEntered(data); else if (state.sub === 'tested') renderTested(data); else { deskTrades = data.trades || []; renderDesk(state.sub, my); }
  }

  // ---------- trade sub-tabs read from the edition's trade block (owner's ask 19 Dec 2026) ----------
  // Study leads, Armed, Washout watch and Book check, and the full card under a trade, come from the stored
  // edition (dash_digest) of the chosen day; the email keeps only short lines. The standalone Trades share link
  // has no digest access, so these tabs are hidden there.
  const DESK_SUBS = { leads: 'viewLeads', armed: 'viewArmed', washout: 'viewWashout', book: 'viewBook', odds: 'odds' };
  // A whole section of the edition (already sanitised by dash-ingest, shown the same way the Themes page shows it).
  const sectionHtml = (e, re) => ((e?.g?.sections || []).find((x) => re.test(x?.title || '')) || {}).html || '';
  const deskCache = {};
  const clearDeskCache = () => { for (const k of Object.keys(deskCache)) delete deskCache[k]; };
  async function deskEdition(model, day) {
    const key = `${model}|${day}`;
    // Ten minutes at most, and cleared on every index refresh: a same-day replacement edition must show (Codex, PR #788).
    if (deskCache[key] && Date.now() - deskCache[key].at > 600000) delete deskCache[key];
    if (!(key in deskCache)) deskCache[key] = Object.assign(rpc('dash_digest', { p_model: model, p_d: day })
      .then((g) => (g?.trade_block || g?.sections ? { d: day, g, p: window.MacroDeskTradeDesk.parse(g.trade_block || '') } : null))
      .catch(() => { delete deskCache[key]; return null; }), { at: Date.now() });
    return deskCache[key];
  }
  // The newest edition on or before the day (the book date picker, else today).
  async function deskLatest(model, day) {
    const known = (state.index?.digests || []).filter((x) => x?.model === model).map((x) => d10(x.d)).filter((d) => d <= day).sort();
    const tries = known.length ? known.slice(-3).reverse() : [0, 1, 2, 3].map((k) => new Date(Date.parse(day + 'T00:00:00Z') - k * 86400000).toISOString().slice(0, 10));
    for (const d of tries) { const e = await deskEdition(model, d); if (e) return e; }
    return null;
  }
  // Name each card the first time it appears, so "P64" reads "P64 (long EURUSD 1.0800 digital call)".
  function nameCards(el, trades) {
    const titles = Object.fromEntries((trades || []).filter((t) => t.model === state.model || !t.model).map((t) => [t.pid, t.title]));
    const seen = new Set();
    const walker = document.createTreeWalker(el, NodeFilter.SHOW_TEXT);
    const nodes = []; while (walker.nextNode()) nodes.push(walker.currentNode);
    for (const node of nodes) {
      node.nodeValue = node.nodeValue.replace(/\b([A-Z]\d{1,3})\b(?! \()/g, (m) => {
        if (seen.has(m) || !titles[m]) return m;
        seen.add(m); return `${m} (${titles[m]})`;
      });
    }
  }
  // The Fable edition's CONDITIONAL SETUPS lines (extremes scanner: seasonal windows, CFTC crowding) shown above the
  // Seasonality and CFTC tabs, in full colour (owner's ask 19 Dec 2026: the email's grey CFTC lines were hard to read).
  async function scannerBox(kind) {
    const box = $('#scanBox'); if (!box) return;
    box.innerHTML = ''; box.hidden = true;
    if (!DESK_OK()) return;
    const tab = state.tab, e = await deskLatest('fable', sgtToday());
    if (state.tab !== tab || !e?.g?.sections) return;
    const ls = window.MacroDeskTradeDesk.scannerLines(e.g.sections, kind);
    if (!ls.length) return;
    box.innerHTML = `<div class="card" style="margin-bottom:12px"><details open><summary><b>${kind === 'cftc' ? 'CFTC crowding in today\'s Takeaways' : 'Seasonal windows in today\'s Takeaways'}</b>
      <span class="muted small">· extremes scanner, Fable edition of ${esc(dayLabel(e.d))}</span></summary>
      <ul class="small" style="margin:6px 0 0;padding-left:18px">${ls.map((l) => `<li>${l.html}</li>`).join('')}</ul>
      <p class="note">${kind === 'cftc' ? 'Crowded = the positioning series at a 3-year extreme. The rate is how often price moved against the crowd over the next 20 days after past extremes, against the base rate; THIN means too few cases to act on alone.' : 'A window clears placebo when the hit rate beats the same test on shifted calendars. The tab below holds the full whole-year screen.'}</p></details></div>`;
    box.hidden = false;
  }
  // Seasonality > Commentary (owner's ask 21 Dec 2026): the seasonal lines each Takeaways edition printed, for any day,
  // so a past day's commentary can be read again and compared. It replaces the box that sat above the Seasonality tab.
  const CM_FIRST = '2026-11-23'; // first edition with a CONDITIONAL SETUPS section
  const cm = { model: 'fable', day: null, mode: 'day', whole: false }; let cmSeq = 0;
  async function seasonCommentary(el, alive) {
    const my = ++cmSeq;
    if (!DESK_OK()) { el.innerHTML = '<div class="card empty">Commentary reads the Takeaways editions, so it shows on the signed-in dashboard only.</div>'; return; }
    const models = [...new Set((state.index?.digests || []).map((x) => x?.model).filter(Boolean))].sort();
    if (!models.includes(cm.model) && models.length) cm.model = models.includes('fable') ? 'fable' : models[0];
    const days = [...new Set((state.index?.digests || []).filter((x) => x?.model === cm.model).map((x) => d10(x.d))
      .filter((d) => d >= CM_FIRST && d <= sgtToday()))].sort().reverse();
    if (!cm.day || !days.includes(cm.day)) cm.day = days[0] || null;
    const i = days.indexOf(cm.day);
    const btn = (k, v, l, on) => `<button data-cm="${k}" data-cmv="${esc(v)}" class="${on ? 'active' : ''}">${l}</button>`;
    const cap = (m) => m.charAt(0).toUpperCase() + m.slice(1);
    const bar = `<div class="ss-bar">
      <div class="ss-f"><span>Book</span><div class="seg">${models.map((m) => btn('model', m, esc(cap(m)), m === cm.model)).join('')}</div></div>
      <div class="ss-f"><span>Show</span><div class="seg">${btn('mode', 'day', 'One day', cm.mode === 'day')}${btn('mode', 'hist', 'Last 7 editions', cm.mode === 'hist')}</div></div>
      <div class="ss-f"><span>Lines</span><div class="seg">${btn('whole', '0', 'Seasonal only', !cm.whole)}${btn('whole', '1', 'Whole setups section', cm.whole)}</div></div>
      <div class="ss-f"><span>Day</span><div class="seg">${btn('step', '1', '‹ older', false)}${btn('step', '-1', 'newer ›', false)}</div>
        <select data-cmday aria-label="Commentary date">${days.map((d) => `<option value="${d}" ${d === cm.day ? 'selected' : ''}>${esc(dayLabel(d))} ${d.slice(0, 4)}</option>`).join('')}</select></div></div>
      <p class="note">The seasonal windows each ${esc(cap(cm.model))} Takeaways edition wrote in its CONDITIONAL SETUPS section (extremes scanner, built 06:10 SGT), as sent that morning. A window clears placebo when its hit rate beats the same test on shifted calendars. The Attention and Stories views hold the full whole-year screen.</p>`;
    const wire = () => {
      el.querySelectorAll('[data-cm]').forEach((b) => (b.onclick = (ev) => {
        ev.preventDefault();
        const k = b.dataset.cm, v = b.dataset.cmv;
        if (k === 'model') { cm.model = v; cm.day = null; } else if (k === 'mode') cm.mode = v; else if (k === 'whole') cm.whole = v === '1';
        else if (k === 'step') { const j = i + +v; if (j >= 0 && j < days.length) cm.day = days[j]; }
        seasonCommentary(el, alive);
      }));
      const sel = el.querySelector('[data-cmday]'); if (sel) sel.onchange = () => { cm.day = sel.value; seasonCommentary(el, alive); };
    };
    if (!days.length) { el.innerHTML = bar + '<div class="card empty">No editions with seasonal lines yet.</div>'; wire(); return; }
    el.innerHTML = bar + '<div class="muted">Loading…</div>'; wire();
    const show = cm.mode === 'hist' ? days.slice(i, i + 7) : [cm.day];
    const eds = await Promise.all(show.map((d) => deskEdition(cm.model, d)));
    if (my !== cmSeq || !alive()) return;
    const block = (d, e) => {
      const lines = e?.g?.sections ? window.MacroDeskTradeDesk.scannerLines(e.g.sections, 'seasonal') : [];
      const whole = cm.whole ? sectionHtml(e, /CONDITIONAL SETUPS/i) : '';
      const inner = cm.whole ? (whole ? `<div class="rich small">${whole}</div>` : '<p class="muted small">No CONDITIONAL SETUPS section in this edition.</p>')
        : lines.length ? `<ul class="small" style="margin:6px 0 0;padding-left:18px">${lines.map((l) => `<li>${l.html}</li>`).join('')}</ul>`
        : '<p class="muted small">No seasonal lines in this edition.</p>';
      return `<div class="card" style="margin-bottom:10px"><b>${esc(dayLabel(d))} ${d.slice(0, 4)}</b> <span class="muted small">· ${esc(cap(cm.model))} edition${e ? '' : ' · not found'}</span>${inner}</div>`;
    };
    el.innerHTML = bar + show.map((d, k) => block(d, eds[k])).join('');
    wire();
  }
  async function renderDesk(sub, my) {
    const active = () => my === seq && state.tab === 'trades' && state.sub === sub;
    $('#tradesBody').innerHTML = '<div class="muted">Loading the edition…</div>';
    const e = await deskLatest(state.model, state.asof || sgtToday());
    if (!active()) return;
    if (!e) { $('#tradesBody').innerHTML = '<div class="card empty">No edition with a trade block on or before this day.</div>'; return; }
    const D = window.MacroDeskTradeDesk;
    if (sub === 'odds') {
      const h = sectionHtml(e, /ODDS BOARD/i);
      $('#tradesBody').innerHTML = `<p class="muted small">Open questions and how their odds moved, from the edition of ${esc(dayLabel(e.d))}. Scored history is under Sources, Questions.</p>${h ? `<div class="card rich">${h}</div>` : '<div class="card empty">No odds board in this edition.</div>'}`;
      return;
    }
    $('#tradesBody').innerHTML = `<p class="muted small">From the ${esc(state.model === 'opus' ? 'Opus' : state.model === 'gemini' ? 'Gemini' : 'Fable')} edition of ${esc(dayLabel(e.d))}.</p>${D[DESK_SUBS[sub]](e.p, esc)}`;
    nameCards($('#tradesBody'), deskTrades);
  }
  let deskTrades = [];
  // The detail row under a trade: the card in full from the day it was carded, and the latest daily note.
  async function fillCardExtras() {
    for (const el of document.querySelectorAll('#tradesBody [data-cardextra]')) {
      const pid = el.dataset.cardextra, opened = el.dataset.opened;
      const [first, latest] = await Promise.all([opened ? deskEdition(state.model, opened) : null, deskLatest(state.model, state.asof || sgtToday())]);
      if (!el.isConnected) continue;
      const D = window.MacroDeskTradeDesk;
      const full = first ? D.cardFull(first.p, pid) : '', note = latest ? D.cardNote(latest.p, pid) : '';
      el.innerHTML = (note ? `<h4>Latest note · ${esc(dayLabel(latest.d))}</h4>${note}` : '')
        + (full ? `<h4 style="margin-top:10px">The card in full · carded ${esc(dayLabel(first.d))}</h4>${full}` : '')
        || '<div class="muted small">No fuller card text in the stored editions.</div>';
    }
  }
  function annualValue(t) {
    const sleeve = isConvex(t) ? 'Premium' : isDurable(t) ? 'Durable' : 'Linear';
    if (t.carryMark) return {sleeve, r:curR(t), d:t.carryMark.d, stale:t.carryMark.stale, now:Date.now()};
    const live = t.status === 'open' && !t.asofOpen && hasLiveR(t);
    const d = isClosed(t) ? window.MacroDeskYTD.annualDay(t.closed || t.last_seen)
      : live ? d10(sgtTime(t.live.as_of)) : d10(t.marks?.at(-1)?.d);
    const mark = isClosed(t) ? t.result_r : live ? t.live.r : t.marks?.at(-1)?.r;
    const weeklyLate = weeklyMark(t) && Date.parse(sgtToday())-Date.parse(d) > 7*86400000;
    return {sleeve, r:markedR(mark) ? curR(t) : null, d, stale:!t.asofOpen && !!(staleTxt(t) || weeklyLate),
      now:Date.now(), bar:live ? Date.parse(t.live.as_of) : null};
  }

  function annualBridge(sleeves, day) {
    if (!sleeves?.length) return '';
    const when = b => {
      if (!b.dates.length) return '';
      const ds = [...b.dates].sort();
      return ds[0] === ds.at(-1) ? ds[0] : ds[0] + ' to ' + ds.at(-1);
    };
    const line = (name, value, note='') => `<div><dt>${name}${note ? `<small>${esc(note)}</small>` : ''}</dt>
        <dd>${value}</dd></div>`;
    const bucket = (name, b, incomplete=false) =>
      line(`${name} · ${b.dates.length}`, incomplete || !Number.isFinite(b.r) ? '—' : fmtR(b.r), when(b));
    const cards = sleeves.map(s => {
      const flags = [
        s.missing && `${s.missing} missing opening basis or conflict at ${s.prevEnd}`,
        s.stale && `${s.stale} stale`, s.unpriced && `${s.unpriced} missing or invalid valuation or event time`,
        s.books.dates.length && 'provisional book basis', s.closingBooks.dates.length && 'provisional book close',
        s.duplicate && 'duplicate mark or invalid card ID',
        s.broken && 'residual exceeds rounding'
      ].filter(Boolean);
      const amount = v => s.paired && Number.isFinite(v) ? fmtR(v) : '—';
      const residual = s.residual == null ? '—' : (Math.abs(s.residual) < .0000005 ? 0 : s.residual).toFixed(6) + 'R';
      return `<article class="stat"><b>${s.name} · ${s.paired}/${s.n} paired</b>
        <dl>${line('Inception R', amount(s.inception))}
        ${line('Less opening R', amount(s.opening), s.prevEnd)}
        ${bucket('Realised YTD', s.realised, !s.paired)}
        ${bucket('Marked YTD', s.marked, !s.paired)}
        ${line('Residual', residual)}
        ${line('Reconciled YTD', s.total == null ? 'Withheld' : `<b>${fmtR(s.total)}</b>`)}</dl>
        ${flags.length ? `<div class="ti-lag">${esc(flags.join(' · '))}</div>` : ''}
        <dl>${bucket('Verified freezes', s.freezes)}${bucket('Book marks', s.books)}
        ${s.closingBooks.dates.length ? bucket('Book close (ITD)', s.closingBooks) : ''}</dl></article>`;
    }).join('');
    return `<details class="annual-bridge"><summary>Inception to YTD · ${esc(day)} · ${sleeves.some(s => s.total == null) ? 'incomplete' : 'reconciled'}</summary>
      <p class="note">One R per card, premium for convexity. Each sleeve uses the same paired cards for both periods,
      before table filters. Residual = inception less opening, realised and marked R, before display rounding.
      The basis counts precede valuation checks. A book basis stays provisional. Older marks retain their own dates.</p>
      <div>${cards}</div></details>`;
  }
  function syncPeriod(data) {
    syncTradeView();
    const p = data.period;
    if ($('#annualBridge')) $('#annualBridge').innerHTML = annualBridge(p?.bridge, data.asof || sgtToday());
    if (state.tview !== 'stats') { $('#periodNote').textContent = `R ${p ? 'year to date' : 'inception to date'}`; return; }
    $('#periodNote').innerHTML = !p ? 'inception to date: every trade since the book began'
      : `year to date: ${p.year} only${p.carried ? ` · ${p.carried} trade${p.carried === 1 ? '' : 's'} carried in from ${p.year - 1}` : ''}`
      + (data.asof?.endsWith('-12-31') ? ' · frozen year-end marks where available. Timed fills and exits before 08:00 SGT on 1 Jan count here.' : '')
      + (p.fallback?.length ? ` · <b class="ti-lag">book mark used for ${esc(p.fallback.join(', '))} (see dates below)</b>` : '')
      + (p.unmarked.length ? ` · <b class="ti-lag">no year-end mark: ${esc(p.unmarked.join(', '))} (full R shown)</b>` : '');
  }
  // ITD | YTD | Trades (owner's ask, 21 Dec 2026): the first two show the stats for that period, Trades shows the list,
  // its R on the period picked last.
  // Others (21 Dec 2026): Not entered, Study leads, Armed, Washout watch and Book check; Trades opens the Entered list
  // and its status chips directly.
  function syncTradeView() {
    const list = state.tview !== 'stats';
    if (state.tview === 'list') state.sub = 'entered';
    else if (state.tview === 'others' && (state.sub === 'entered' || !$(`#tradeSeg [data-sub="${state.sub}"]`) || $(`#tradeSeg [data-sub="${state.sub}"]`).hidden)) state.sub = 'tested';
    document.querySelectorAll('#tradeSeg button').forEach((b) => b.classList.toggle('active', b.dataset.sub === state.sub));
    document.querySelectorAll('#periodSeg button').forEach((b) => b.classList.toggle('active', list ? b.dataset.v === state.tview : b.dataset.p === state.period));
    if ($('#tradeStats')) $('#tradeStats').hidden = list;
    if ($('#tradeList')) $('#tradeList').hidden = !list;
    if ($('#tradeSegBar')) $('#tradeSegBar').hidden = state.tview !== 'others';
  }
  document.querySelectorAll('#periodSeg button').forEach((b) => (b.onclick = () => {
    if (b.dataset.v) { state.tview = b.dataset.v; store('tview', b.dataset.v); state.open.clear(); syncTradeView(); renderTrades(); return; }
    state.tview = 'stats'; store('tview', 'stats');
    state.period = b.dataset.p; store('period', state.period); state.open.clear(); renderTrades();
  }));
  syncTradeView();
  $('#tradeDate').onchange = (e) => { state.asof = e.target.value || null; state.open.clear(); renderTrades(); };

  // ---------- the book as it stood on a past day (owner's ask, 1 Dec 2026) ----------
  // Rebuilt from the dates every card carries (opened, filled, closed; Gemini: first and last seen) and the daily
  // marks up to that day. Levels are as carded (they change only by a logged roll); an hourly live mark is today's only.
  const d10 = (x) => String(x || '').slice(0, 10);
  const sgtToday = () => new Date(Date.now() + 8 * 3600000).toISOString().slice(0, 10);
  const startOf = (t) => d10(t.opened) || d10(t.first_seen);
  const isFinal = (t) => !/^(open|pending)$/.test(t.status || '');
  const endOf = (t) => (isFinal(t) ? d10(t.closed) || d10(t.last_seen) : '');
  function bookDays(data) {
    const set = new Set([sgtToday()]);
    for (const t of data.trades || []) {
      [startOf(t), endOf(t), d10(t.filled)].forEach((d) => d && set.add(d));
      if (window.MacroDeskYTD?.annualDay) {
        for (const stamp of [t.filled, t.closed || t.last_seen]) {
          if (stamp) set.add(window.MacroDeskYTD.annualDay(stamp));
        }
        for (const k of Object.keys(t.meta || {})) if (/^ye\d{4}$/.test(k)) set.add(k.slice(2) + '-12-31');
      }
      for (const m of t.marks || []) if (m.d) set.add(d10(m.d));
    }
    for (const x of data.tested || []) if (x.d) set.add(d10(x.d));
    return [...set].filter((d) => d >= '2026-09-01' && d <= sgtToday()).sort().reverse().slice(0, 120);
  }
  function bookAsOf(data, D) {
    const trades = [];
    // The annual view includes the last session's stamped fills and exits.
    // An ITD snapshot continues to use Singapore calendar dates.
    const annual = state.period === 'ytd' && D.endsWith('-12-31') && window.MacroDeskYTD?.annualDay;
    const day = annual || d10;
    for (const t of data.trades || []) {
      const st = day(t.opened || t.first_seen);
      // A same-morning fill can have a date-only opening record. The fill
      // time proves the card already existed by the annual cutoff.
      const early = annual && startOf(t) === d10(t.filled) && day(t.filled) === D;
      if (!st || (st > D && !early)) continue;
      const marks = (t.marks || []).filter((m) => d10(m.d) <= D);
      const end = day(t.closed || t.last_seen);
      const log = (t.log || []).filter((l) => l.d && d10(l.d) <= D);
      // The RPC has one current twin, without a daily version history. Keep the proposal only.
      const meta = { ...t.meta };
      for (const k of Object.keys(meta)) {
        if (k.startsWith('twin_') || (/^ye\d{4}$/.test(k) &&
            (k.slice(2) + '-12-31' > D || d10(meta[k]?.d) > D))) delete meta[k];
      }
      const view = { ...t, marks, log, meta, live: null };
      if (isFinal(t) && end && end <= D) { trades.push(view); continue; }
      const filled = day(t.filled) && day(t.filled) <= D;
      if (t.tclass === 'macro') delete meta.why;
      if (annual && filled) {
        // Resolve once using exactly the next year's opening basis. An
        // out-of-order, future or empty last row must not alter the split.
        const close = window.MacroDeskYTD.carryOf(view, Number(D.slice(0, 4)) + 1, D);
        if (close && close.src !== 'year-end mark' && marks.filter(m => d10(m.d) === close.d).length > 1)
          view.duplicateBookClose = true;
        view.marks = close ? [...marks.filter(m => d10(m.d) < close.d),
          {d:close.d, mark:close.mark, r:close.r, note:close.src + ' · ' + close.basis}] : [];
      }
      trades.push({ ...view, status: filled ? 'open' : 'pending', filled: filled ? t.filled : null,
        entry: !filled && t.filled ? null : t.entry, closed: null, result_r: null, exit_reason: null, asofOpen: true });
    }
    const tested = (data.tested || []).filter((x) => d10(x.d) <= D).map((x) => {
      if (!x.outcome || (x.outcome.last_d && d10(x.outcome.last_d) <= D && (!x.outcome.ref_d || d10(x.outcome.ref_d) <= D))) return x;
      return { ...x, outcome: null, outcomeHidden: true };
    });
    return { ...data, trades, tested, book: null, asof: D };
  }

  const isClosed = (t) => /^closed/.test(t.status || '');
  const markDay = d => typeof d === 'string' && /^\d{4}-\d{2}-\d{2}$/.test(d)
    && Number.isFinite(Date.parse(d)) && new Date(d).toISOString().slice(0, 10) === d;
  // An hourly stamp needs a zone. Check a touch too, before granting the frozen-mark exception.
  const observed = s => markDay(d10(s)) && /[T ](?:[01]\d|2[0-3]):[0-5]\d(?::[0-5]\d(?:\.\d+)?)?(?:Z|[+-]\d\d:\d\d)$/.test(s)
    && Date.parse(s) <= Date.now();
  const liveMark = t => observed(t.live?.as_of) && (t.live.touched_at == null || observed(t.live.touched_at)) ? t.live : null;
  const markedR = r => (typeof r === 'number' || (typeof r === 'string' && r.trim() !== '')) && Number.isFinite(Number(r));
  const hasLiveR = t => markedR(liveMark(t)?.r);
  // A sleeve without an hourly price can use its Sunday book mark. Keep the observation date beside that R.
  const weeklyDate = (t, m) => {
    if (!markDay(m?.d) || m.d > sgtToday()) return false;
    const fill = d10(t.filled);
    // A fill before 08:00 SGT can still be in the prior UTC session.
    const early = /^\d{4}-\d\d-\d\d\s+0?[0-7]:[0-5]\d\s*SGT/.test(t.filled);
    return !markDay(fill) || Date.parse(m.d) >= Date.parse(fill) - (early ? 86400000 : 0);
  };
  const weeklyMark = t => {
    if (t.status !== 'open' || t.asofOpen || t.tclass !== 'macro' || hasLiveR(t)) return null;
    if (t.carryMark) return t.carryMark.frozen ? null : t.carryMark;
    const m = t.marks?.at(-1);
    return weeklyDate(t, m) && markedR(m.r) ? m : null;
  };
  const curR = (t) => {
    if (isClosed(t)) return n(t.result_r);
    if (t.status !== 'open') return null; // pending, missed, void, vetoed carry no R
    if (t.carryMark) return t.carryMark.r;
    if (hasLiveR(t)) return n(t.live.r);
    // Only a historical view or the weekly sleeve can use a book mark.
    if (!t.asofOpen) return n(weeklyMark(t)?.r);
    return t.marks?.length ? n(t.marks[t.marks.length - 1].r) : null;
  };

  // ---------- stale hourly marks (owner's ask, 9 Dec 2026) ----------
  // Market week starts at the Asia open for the generic desk clock. FX uses 17:00 New York
  // on both sides of the weekend. DST changes inside the excluded interval.
  const nyClock = new Intl.DateTimeFormat('en-GB', { timeZone: 'America/New_York',
    year:'numeric', month:'2-digit', day:'2-digit', hour:'2-digit', hourCycle:'h23' });
  function sessionTime(ms, fx) {
    // Shift the session boundary to midnight so Saturday and Sunday can be clamped together.
    if (!fx) return ms + 3 * 3600000;
    const d = Object.fromEntries(nyClock.formatToParts(ms).map(({type, value}) => [type, Number(value)]));
    return Date.UTC(d.year, d.month - 1, d.day, d.hour + 7) + ms % 3600000;
  }
  function marketClock(ms, fx) {
    const day = 86400000, week = 7 * day;
    const stamp = sessionTime(ms, fx) - 4 * day; // Monday after the Unix epoch
    const weeks = Math.floor(stamp / week), within = stamp - weeks * week;
    return { active: weeks * 5 * day + Math.min(within, 5 * day), shut: within >= 5 * day };
  }
  function markAgeLabel(asOfMs, nowMs, trade) {
    if (!Number.isFinite(asOfMs) || !Number.isFinite(nowMs)) return '';
    const fx = /\bFX\b/i.test(trade?.asset_class || '') || /=X$/i.test(trade?.proxy || '');
    const now = marketClock(nowMs, fx);
    // The standalone clock has no instrument context and suppresses closed-market alerts.
    // A book row keeps any lag already accrued at the close, even while the market is shut.
    if (!trade && now.shut) return '';
    const h = (now.active - marketClock(asOfMs, fx).active) / 3600000;
    return h < 2 ? '' : `stale by ${Math.floor(h)} h`;
  }
  // The hourly mark of an open trade in the latest book; a frozen convexity mark (touched or settled) does not age.
  const liveAsOf = (t) => (t.status === 'open' && hasLiveR(t) && t.live.touched_at == null && t.live.settled_px == null ? Date.parse(t.live.as_of) : NaN);
  // Upkeep of every open trade stopped on the owner's decision (27 Dec 2026): dash-mark and dash-ingest leave the trades
  // as they are while dash.config has `trade_upkeep_stopped`. The day here makes the page say so and print the date of
  // the last price in place of its age and the lag alarm. To switch upkeep back on: delete that row and set this to ''.
  // The tests of the running desk set window.MD_UPKEEP_STOPPED to ''.
  const UPKEEP_STOPPED = typeof window.MD_UPKEEP_STOPPED === 'string' ? window.MD_UPKEEP_STOPPED : '2026-12-27';
  const priceDay = (ts) => { const d = d10(sgtTime(ts)); return markDay(d) ? dayLabel(d) : ''; };
  const markWhen = (ts) => (UPKEEP_STOPPED && ts ? `last price ${esc(priceDay(ts))}` : ago(ts));
  function staleTxt(t) {
    if (UPKEEP_STOPPED && !t.carryMark) return '';
    if (!t.carryMark?.stale) return markAgeLabel(liveAsOf(t), Date.now(), t);
    const age = (Date.parse(viewDay()) - Date.parse(t.carryMark.d)) / 86400000;
    return age > 0 ? `stale by ${age} day${age === 1 ? '' : 's'}` : 'stale · no hourly mark';
  }
  function staleTag(t) {
    const label = staleTxt(t);
    if (!label) return '';
    const title = t.carryMark ? (t.carryMark.frozen ? 'Awaiting the first mark of the new year' : 'Book value only')
      : `Hourly mark of ${sgtTime(t.live?.as_of)}; expected within the last 2 market hours`;
    return ` <b class="ti-lag" title="${esc(title)}">${label}</b>`;
  }
  // The note above the list while upkeep is stopped: what no longer happens, and how old the prices are.
  function upkeepNote(data) {
    if (!UPKEEP_STOPPED || data.asof || !(data.trades || []).some((t) => t.status === 'open')) return '';
    const days = data.trades.filter((t) => Number.isFinite(liveAsOf(t))).map((t) => d10(sgtTime(t.live.as_of))).sort();
    const a = days[0], b = days.at(-1);
    const span = !days.length ? '' : a === b ? ` The last prices are from ${esc(dayLabel(a))}.`
      : ` The last prices are from ${esc(dayLabel(a))} to ${esc(dayLabel(b))}; each row shows its own.`;
    return `<div class="card asof-note" role="note"><b>Not live.</b> Pricing and closing of trades stopped on ${esc(dayLabel(UPKEEP_STOPPED))}.${span} No trade closes at its stop, target or time limit any more.</div>`;
  }
  function staleBanner(data) {
    if (data.asof || UPKEEP_STOPPED) return '';
    const rows = (data.trades || []).filter((t) => Number.isFinite(liveAsOf(t)));
    if (!rows.length || !rows.every(staleTxt)) return '';
    const at = rows.map(liveAsOf);
    const s = staleTxt(rows[at.indexOf(Math.max(...at))]);
    return s ? `<div class="ti-lag stale-marks" role="alert" style="grid-column:1/-1">Hourly marks are ${s}: the newest mark on any open trade is ${esc(sgtTime(Math.max(...at)))}. Open R below is not current.</div>` : '';
  }
  // Gemini stores the size in size_r. Retain size precedence when both are supplied.
  function sizeOf(t) {
    const size = t.meta?.size ?? t.meta?.size_r;
    if (typeof size !== 'number' && (typeof size !== 'string' || !size.trim())) return null;
    const s = Number(size);
    return Number.isFinite(s) && s >= 0 && s !== 1 ? s : null;
  }
  const sizedR = (t, r) => (n(r) == null ? null : n(r) * (sizeOf(t) ?? 1));
  const sizedTag = (t, r) => (sizeOf(t) == null || n(r) == null ? '' : ` <span class="muted small">(size ${sizeOf(t)}: ${fmtR(sizedR(t, r))})</span>`);
  // Sized total of a set, only when a trade in it carries a size: "" keeps an unsized book exactly as it was.
  const sizedSum = (set, f) => (set.some((t) => sizeOf(t) != null) ? ` · sized ${fmtR(set.reduce((a, t) => a + (sizedR(t, f(t)) || 0), 0))}` : '');
  // A closed trade with no booked result (some Gemini closes) is "no result": never summed as 0R, never counted.
  const noResult = (t) => isClosed(t) && n(t.result_r) == null;
  const rCell = (t, r) => (noResult(t) ? '<span class="muted">no result</span>' : `<b>${fmtR(r)}</b>${sizedTag(t, r)}`)
    + (t.status === 'open' && t.live && !hasLiveR(t) ? '<div class="ti-lag small">Hourly mark excluded</div>' : '');

  // ---------- convexity cards (rule R01): 1R = the premium, R = the model value; never summed with linear R ----------
  const isConvex = (t) => t.tclass === 'convexity';
  // Durable: the three-month sleeve (Fable Mnn, class macro) and Gemini's Sxx structural book. Kept out of the daily
  // book's figures, with their own score box (the sleeve's rule: never in the daily book's cum R).
  const isDurable = (t) => t.tclass === 'macro' || t.tclass === 'structural';
  // The weekly scorecard's flat band applies to the daily linear books only (docs/weekly_review.md).
  const closeClass = (t) => {
    const r = n(t.result_r);
    if (!isClosed(t) || !Number.isFinite(r)) return null;
    const daily = (t.model || state.model) !== 'gemini' && !isDurable(t) && !isConvex(t);
    if (!r || (daily && Math.abs(r) < 0.1)) return 'flat';
    return r > 0 ? 'won' : 'lost';
  };
  const isActive = (t) => t.status === 'open' || t.status === 'pending';
  const cmeta = (t) => t.meta || {};
  const isSpreadCard = (t) => /^(cs|ps)$/.test(cmeta(t).struct || '');
  const shareOf = (s) => { const x = n(String(s ?? '').replace(/[^\d.+-]/g, '')); return x == null || Number.isNaN(x) ? null : x / 100; };
  const p0fillOf = (t) => shareOf(cmeta(t).p0fill) ?? (n(t.p0) == null ? null : n(t.p0) / 100);
  // The cut's session date ("2026-11-13 23:00 SGT" is NY 10:00 on 13 Nov; a 05:00 SGT cut is the prior NY close).
  const cutDate = (t) => {
    const m = (cmeta(t).cut || '').match(/(\d{4}-\d{2}-\d{2})\s+(\d{1,2}):(\d{2})/);
    if (!m) return null;
    const ms = Date.parse(m[1] + 'T00:00:00Z') - 8 * 3600000 + (Number(m[2]) * 60 + Number(m[3])) * 60000;
    return new Intl.DateTimeFormat('en-CA', { timeZone: 'America/New_York', year: 'numeric', month: '2-digit', day: '2-digit' }).format(new Date(ms)); // A14 DATE-01: New York's own DST
  };
  const dMon = (d) => (d ? new Date(d + 'T00:00:00Z').toLocaleDateString('en-GB', { day: 'numeric', month: 'short', timeZone: 'UTC' }) : '—');
  const sgtTime = (ts) => (ts ? new Date(new Date(ts).getTime() + 8 * 3600000).toISOString().slice(0, 16).replace('T', ' ') + ' SGT' : '');
  // A16 SITE-01: '.875' is 0.875 (not 875) and '1,250' is 1250 (not 1), as dash-mark reads them
  const strikeNear = (t) => { const k = String(cmeta(t).strike ?? '').replace(/[−–]/g, '-').replace(/,/g, '').match(/-?(?:\d+(?:\.\d*)?|\.\d+)/); return k ? Number(k[0]) : null; };
  const YIELD = /^\^(IRX|FVX|TNX|TYX)$/i;
  // An "A-B" difference, split as dash-mark splits a synthetic proxy; null for anything else.
  const diffLegs = (t) => {
    const m = (t.proxy || '').match(/^([^\s\/]+?)([\-\/])([\^A-Z][^\s\/]*)$/);
    return m && m[2] === '-' && (m[1].startsWith('^') || /[.=]/.test(m[1])) ? [m[1], m[3]] : null;
  };
  // Distance to the strike in the card's model units: bp for a yield or a yield difference, proxy units for
  // any other "A-B" difference (both normal-model), per cent otherwise.
  const awayTxt = (t, price) => {
    const k = strikeNear(t), p = n(price);
    if (k == null || p == null || !p) return '';
    const dl = diffLegs(t);
    if (YIELD.test(t.proxy || '') || (dl && dl.every((l) => YIELD.test(l)))) return `${Math.round(Math.abs(k - p) * 100)} bp away`;
    if (dl) return `${+Math.abs(k - p).toPrecision(3)} away`;
    return `${(Math.abs(k / p - 1) * 100).toFixed(1)}% away`;
  };
  // Share of the maximum payout received (R01 item 8): the settlement share dash-mark recorded at the touch or
  // the cut when it has one; else 1 or 0 for a binary closed on a touch or at expiry; else (result + 1) × p0fill
  // (f for a spread, V less cost on a view close), which inherits the 2-dp rounding of the booked result
  // (at most 0.005 × p0fill, about 0.15 point).
  const paidOf = (t) => {
    const r = n(t.itd ? t.itd.result_r : t.result_r), p0f = p0fillOf(t);
    if (liveMark(t)?.paid != null) return n(t.live.paid);
    if (r == null) return null;
    if (!isSpreadCard(t) && /^closed-(touch|expiry)$/.test(t.status || '')) return r > 0 ? 1 : 0;
    return p0f == null ? null : Math.min(1, Math.max(0, (r + 1) * p0f));
  };
  // Leave measured lag out of open totals. An unmarked row still prevents a numeric total.
  function openMarks(rows, asof) {
    const fresh = asof ? rows : rows.filter((t) => !staleTxt(t));
    const stale = rows.length - fresh.length;
    const unmarked = rows.filter((t) => curR(t) == null).length;
    const total = unmarked || !fresh.length ? null : fresh.reduce((a, t) => a + curR(t), 0);
    const weekly = fresh.map(t => d10(weeklyMark(t)?.d)).filter(Boolean).sort();
    const frozen = fresh.filter(t => t.carryMark?.frozen).map(t => t.carryMark.d).sort();
    const note = (stale ? ` <b class="ti-lag">(${stale} stale excluded)</b>` : '')
      + (frozen.length ? ` · ${frozen.length} at year-end freeze (oldest ${esc(frozen[0])})` : '')
      + (weekly.length ? ` · ${weekly.length > 1 ? 'oldest ' : ''}weekly mark ${esc(weekly[0])}` : '');
    return { fresh, unmarked, total, note };
  }

  function cardInstant(value) {
    if (observed(value)) return Date.parse(value);
    const m = /^(\d{4}-\d\d-\d\d)\s+([01]?\d|2[0-3]):([0-5]\d)\s*SGT\b/.exec(value);
    return m && markDay(m[1]) ? Date.parse(m[1]) + ((+m[2] - 8) * 60 + +m[3]) * 60000 : NaN;
  }
  // Break down one sleeve at a time. dash_trades has just one live row per card.
  // Its previous complete daily R uses the same risk (or premium) as the hourly R.
  // A frozen payoff overwrites daily_r too, so it cannot supply a preceding value.
  function openCoverage(sleeve, data) {
    const open = sleeve.filter(t => t.status === 'open');
    if (!open.length) return '';
    const date = data.asof || sgtToday(), start = data.period ? data.period.year + '-01-01' : '';
    const groups = new Map(), priorDates = new Set();
    const totals = (cards, f) => cards.length
      ? fmtR(cards.reduce((sum, t) => sum + f(t), 0)) + sizedSum(cards, f) : '—';
    let included = 0;
    const missing = [], excluded = [], unpriced = [], noCut = [];
    const ids = cards => cards.map(t => esc(t.pid || '?')).join(', ');
    const unmapped = t => !t.proxy && !!t.meta?.proxy_unmapped;
    const badBasis = open.filter(t => (t.model === 'gemini' || t.meta?.source === 'gemini')
      && (t.meta?.gemini_forward || /NDF|Forward|Fwd/i.test([t.title, t.structure].join(' ')))
      && (!markedR(t.meta?.spot_ref) || t.meta.spot_ref <= 0 || !markedR(t.entry)
        || +t.entry !== Math.round(+t.meta.spot_ref * 1e6) / 1e6));
    for (const t of open) {
      const live = !data.asof && hasLiveR(t) && t.live;
      const m = t.carryMark || t.marks?.at(-1);
      const frozen = live && (live.touched_at != null || live.settled_px != null);
      const fx = /^(?:[A-Z]{3}){1,2}=X$/i.test(t.proxy?.trim());
      let ms = live && Date.parse(live.touched_at || live.as_of);
      if (live && live.settled_px != null) {
        // The mark timestamp keeps rolling after settlement. Only a direct FX
        // cut certifies a settlement instant. A daily fallback has no such clock.
        ms = fx ? cardInstant(t.meta?.cut) : NaN;
        if (!Number.isFinite(ms) || ms > Date.now() || ms > Date.parse(live.as_of) + 3600000 || live.touched_at) {
          noCut.push(t); unpriced.push(t); continue;
        }
      }
      const stamp = live && sgtTime(ms);
      const on = live ? d10(stamp) : m?.d;
      if (!data.asof && staleTxt(t)) { excluded.push(t); continue; }
      if (badBasis.includes(t)) continue;
      const fill = d10(t.filled), stampFill = cardInstant(t.filled);
      if (unmapped(t) || !Number.isFinite(curR(t)) || !markDay(on) || on > date || !markDay(fill)
          || (t.filled !== fill && !Number.isFinite(stampFill)) || stampFill > Date.now() ||
          (live ? fill > on || stampFill > ms : (!t.carryMark?.frozen && !weeklyDate(t, m)) || !markedR(m.r))) {
        unpriced.push(t); continue;
      }
      // Keep the original total and its explicit full-R fallback intact. No ITD in YTD components.
      if (t.carry?.missing || (on < start && !t.carryMark?.frozen) || (start && !markDay(fill) && !t.carry)) { missing.push(t); continue; }
      const basis = t.carryMark?.frozen ? 'Year-end freeze' : isConvex(t) ? (live ? 'Modeled' : 'Modeled book') : live ? 'Hourly'
        : t.tclass === 'macro' ? 'Weekly' : 'Book';
      if (!groups.has(basis)) groups.set(basis, []);
      const row = { t, at: stamp || on, frozen };
      groups.get(basis).push(row);
      included++;
      if (t.carryMark?.frozen) continue;
      // Require a unique identity, an earlier session after the fill, and no intervening roll.
      const prev = live ? { d: live.daily_close_d, r: live.daily_r } : t.marks.at(-2);
      if (markDay(prev?.d) && prev.d >= start && prev.d < on) priorDates.add(prev.d);
      if (frozen || !t.pid || open.filter(c => c.pid === t.pid).length !== 1
          || !markDay(fill) || !markDay(prev?.d) || !markedR(prev.r) || prev.d <= fill || prev.d < start
          || prev.d >= on || (!live && /^year-end mark/.test(m.note))
          || (live && fx && sessionTime(ms, true) < Date.parse(prev.d) + 86400000)
          || (t.log || []).some(x => x.d >= prev.d && x.d <= on && /\broll(?:ed|ing)?\b/i.test(x.text))) continue;
      row.prev = prev;
    }
    const lines = [];
    for (const [basis, rows] of groups) {
      const oldest = rows.map(x => x.at).sort()[0];
      const frozen = rows.filter(x => x.frozen).length;
      const lag = (Date.parse(date) - Date.parse(d10(oldest))) / 86400000;
      lines.push(`<b>${basis}</b> · ${rows.length} · ${totals(rows.map(x => x.t), curR)} · oldest ${oldest}`
        + (lag ? ` (${lag}d old)` : '') + (frozen ? ` · ${frozen} frozen` : ''));
      const matched = rows.filter(x => x.prev);
      const windows = new Set(matched.map(x => x.prev.d + ' → ' + d10(x.at)));
      for (const window of windows) {
        const pair = new Map(matched.filter(x => x.prev.d + ' → ' + d10(x.at) === window).map(x => [x.t, Number(x.prev.r)]));
        const change = totals([...pair.keys()], t => curR(t) - pair.get(t));
        lines.push(`${window} vs ${rows[0].at.includes('SGT') ? 'daily close' : 'prior book'} · ${pair.size} matched · Δ ${change}`);
      }
      if (matched.length < rows.length) lines.push(`${rows.length - matched.length} without a comparable prior · ${ids(rows.filter(x => !x.prev).map(x => x.t))}`);
    }
    const noBase = open.filter(t => t.carry?.missing || missing.includes(t));
    const noMap = open.filter(unmapped), noProxy = open.filter(t => !t.proxy && !unmapped(t));
    if (badBasis.length) lines.push(`${badBasis.length} missing or inconsistent forward spot basis · ${ids(badBasis)} · excluded from split and change only, headline may include them`);
    if (open.some(t => t.model === 'gemini')) lines.push('Forward checks use the stored qualifier or instrument label. Older records can lack both.');
    lines.push(`${excluded.length} excluded for lag · ${unpriced.length} unpriced or invalid · ${noBase.length} missing period basis`);
    lines.push(`Flags can overlap · ${noMap.length} unmapped (excluded) · ${noProxy.length} without proxy`);
    for (const [label, cards] of [['Lag', excluded], ['Unpriced or invalid', unpriced], ['Settlement time unavailable', noCut], ['Missing period basis', noBase],
      ['Unmapped', noMap], ['No proxy', noProxy]]) if (cards.length) lines.push(`${label} · ${ids(cards)}`);
    // Membership is a book-date comparison, not an inference about intraday fill or exit order.
    for (const d of [...priorDates].sort()) {
      let entered = 0, left = 0, unknown = 0;
      for (const t of sleeve) {
        const fill = d10(t.filled), end = endOf(t);
        if (t.status === 'open') {
          if (!markDay(fill) || fill > date || cardInstant(t.filled) > Date.now()) unknown++;
          else if (fill > d) entered++;
        } else if (isClosed(t)) {
          if (!markDay(end) || !markDay(fill) || end < fill || end > date) unknown++;
          else if (fill <= d && end > d && end <= date) left++;
        }
      }
      lines.push(`Whole sleeve vs ${d} by book date · ${entered} new · ${left} left · ${unknown} unknown`);
    }
    if (!priorDates.size) lines.push('No matched change · prior membership unknown');
    return `<details class="small open-coverage" style="margin-top:6px;overflow-wrap:anywhere">
      <summary>Valuation · ${included}/${open.length} included · ${esc(date)}</summary>
      ${lines.map(s => `<div style="margin-top:5px">${s}</div>`).join('')}</details>`;
  }
  function convexityStat(trades, asof) {
    const cx = trades.filter(isConvex);
    if (!cx.length) return null;
    const settled = cx.filter(isClosed), open = cx.filter((t) => t.status === 'open'), pending = cx.filter((t) => t.status === 'pending');
    const cum = settled.reduce((a, t) => a + (n(t.result_r) || 0), 0);
    const scored = settled.filter((t) => t.status !== 'closed-reader'); // reader closes leave says, paid and price
    const says = avg(scored.filter((t) => n(t.p) != null), (t) => n(t.p) / 100);
    const paidL = scored.map(paidOf).filter((x) => x != null);
    const paid = paidL.length ? paidL.reduce((a, x) => a + x, 0) / paidL.length : null;
    const price = avg(scored.filter((t) => p0fillOf(t) != null), p0fillOf);
    const atGate = settled.filter((t) => cmeta(t).pgate === 'yes').length;
    // A14 SITE-01: an open card with no mark is not flat; the total is unavailable until every card is marked.
    const marks = openMarks(open, asof);
    const pc = (x) => (x == null ? '—' : `${(x * 100).toFixed(1)}%`);
    return {
      cum, html: `settled ${settled.length} · says ${pc(says)} · paid ${pc(paid)} · price ${pc(price)} · at gate ${atGate}`
        + ` · ${open.length} open${pending.length ? ` +${pending.length}p` : ''}${open.length ? `, model ${fmtR(marks.total)}${marks.note}` : ''}`,
    };
  }

  // ---------- option twins (rule R18): the R01 structure of a cash FX card, scored beside it by dash-mark ----------
  // A twin exists only for a card that was filled; a void, missed or vetoed card has none.
  const twinOf = (t) => { const g = t.meta || {}; return (g.twin || g.twin_terms) && /^(open$|closed-)/.test(t.status || '') ? g : null; };
  const twinDone = (g) => /^(touch|expiry|view)$/.test(g.twin_state || '');
  function twinStat(trades) {
    const tw = trades.filter((t) => twinOf(t) && n(twinOf(t).twin_r) != null);
    if (!tw.length) return null;
    // A pair is finished when the card has closed and its twin has touched, settled or closed with it.
    // The twin is priced from the card's own fill, so it is compared with the card's inception R (also in YTD).
    const itdR = (t) => n(t.itd ? t.itd.result_r : t.result_r);
    const done = tw.filter((t) => isClosed(t) && twinDone(t.meta) && itdR(t) != null);
    return {
      n: done.length, running: tw.length - done.length,
      twin: avg(done, (t) => n(t.meta.twin_r)), card: avg(done, itdR),
    };
  }
  function twinHtml(t) {
    const g = t.meta || {};
    if (!g.twin && !g.twin_terms) return '';
    const st = g.twin_state || '';
    let line;
    if (!twinOf(t)) line = t.status === 'pending' ? '<span class="muted">priced once the card fills</span>' : '<span class="muted">no twin: the card was not filled</span>';
    else if (!st) line = '<span class="muted">not priced yet (the hourly scorer prices it after the fill)</span>';
    else if (/^skipped/.test(st)) line = `<span class="warn">${esc(st)}</span>`;
    else {
      // Twins run from the fill. Compare the same period on the underlying card.
      const r = n(g.twin_r), current = curR(t);
      const cr = t.itd && current != null ? n(isClosed(t) ? t.itd.result_r : t.itd.live_r) : current;
      const what = st === 'open' ? `value ${esc(g.twin_v)}% · ${esc(g.twin_left)} sessions left`
        : st === 'touch' ? `touched at ${esc(g.twin_px)}`
        : st === 'expiry' ? `settled at ${esc(g.twin_px)}, paid ${esc(g.twin_v)}%`
        : `closed with the card at ${esc(g.twin_px)}, value ${esc(g.twin_v)}%`;
      const tv = g.twin_tv ? ` (theoretical value ${esc(g.twin_tv)}%${g.twin_vol ? ` at ${esc(g.twin_vol)} vol` : ''})` : g.twin_vol ? ` at ${esc(g.twin_vol)} vol` : '';
      line = `premium ${esc(g.twin_p0)}% of payout${tv}, bought at ${esc(g.twin_fill)} · ${what} · <b class="${cls(r)}">${fmtR(r)}</b> on the premium against <b class="${cls(cr)}">${fmtR(cr)}</b> on the card${t.itd ? ' · both since inception' : ''} <span class="muted">(${esc(sgtTime(g.twin_asof))})</span>`;
    }
    return `<h4 style="margin-top:10px">Option twin (R18 trial, not in the book)</h4><div class="mono small">${esc(g.twin_terms || g.twin)}</div><div>${line}</div>`;
  }

  function renderAnalytics(data) {
    const all = data.trades || [], tested = data.tested || [];
    // Every linear figure leaves convexity out (R01 item 8); it gets its own stat below.
    const trades = all.filter((t) => !isConvex(t) && !isDurable(t));
    const dur = all.filter(isDurable);
    const closed = trades.filter(isClosed), open = trades.filter((t) => t.status === 'open'), pending = trades.filter((t) => t.status === 'pending');
    const count = status => trades.filter(t => t.status === status).length;
    const missed = count('missed'), voided = count('void'), vetoed = count('vetoed');
    const cx = convexityStat(all, data.asof);
    const tw = twinStat(trades);
    const scored = closed.filter((t) => !noResult(t)), noRes = closed.length - scored.length;
    const wins = scored.filter(t => closeClass(t) === 'won').length;
    const flats = scored.filter(t => closeClass(t) === 'flat').length;
    const cum = scored.reduce((a, t) => a + n(t.result_r), 0);
    const { fresh, unmarked, total: openR, note } = openMarks(open, data.asof);
    const notCarded = tested.filter((x) => x.verdict === 'not carded');
    const priced = notCarded.filter((x) => x.outcome && n(x.outcome.ret5) != null);
    const near = priced.filter((x) => n(x.ev) != null && n(x.ev) >= 0.15), far = priced.filter((x) => n(x.ev) != null && n(x.ev) < 0.15);
    const dayset = new Set(tested.map((x) => x.d));
    const ideaDays = dayset.size;
    const proposed = all.filter((t) => !isDurable(t) && t.opened && dayset.has(String(t.opened).slice(0, 10))).length;
    const passRate = proposed + notCarded.length ? (100 * proposed) / (proposed + notCarded.length) : null;
    const stat = (k, v, s, c = '', detail = '') => `<div class="stat"><div class="k">${k}</div><div class="v ${c}">${v}</div><div class="s">${s}</div>${detail}</div>`;
    $('#analytics').innerHTML = [
      staleBanner(data),
      stat('Closed', `${scored.length}`, `${wins} win${wins === 1 ? '' : 's'}${flats ? ` · ${flats} flat` : ''} · ${missed} missed${voided ? ` · ${voided} void` : ''}${vetoed ? ` · ${vetoed} vetoed` : ''}${noRes ? ` · ${noRes} no result, not counted` : ''}`),
      stat(data.period ? `Realised ${data.period.year}` : 'Realised', fmtR(cum), `sum of closed ${cx ? 'linear ' : ''}trades, 1R each${data.period ? ', carry basis shown per trade' : ''}${sizedSum(scored, (t) => t.result_r)}`, cls(cum)),
      // The count is every open trade, as the Open chip below counts them; durable and convexity ones are named in
      // brackets and kept out of the marked R, which is the daily linear book's (his ask, 3 Dec 2026).
      (() => {
        const dOpen = dur.filter((t) => t.status === 'open').length, cOpen = all.filter((t) => isConvex(t) && t.status === 'open').length;
        const inner = [dOpen ? `${dOpen} durable` : '', cOpen ? `${cOpen} convexity` : ''].filter(Boolean).join(', ');
        const v = `${open.length + dOpen + cOpen}${inner ? ` <span class="small">(${inner})</span>` : ''}${pending.length ? ` +${pending.length}p` : ''}`;
        const what = inner ? `the other ${open.length}` : '';
        return stat('Open', v, !open.length ? (inner ? 'no daily trade open' : 'none open') : unmarked ? `${unmarked} of ${open.length} not marked yet` : `${what ? what + ' ' : ''}marked ${fmtR(openR)} ${data.asof ? 'at that day\'s marks' : UPKEEP_STOPPED ? 'at the last prices' : 'now'}${note}${sizedSum(fresh, curR)}`, cls(openR), openCoverage(trades, data));
      })(),
      cx ? stat('Convexity', fmtR(cx.cum), `${cx.html} · 1R = premium, never summed with linear R`, cls(cx.cum), openCoverage(all.filter(isConvex), data)) : '',
      tw ? stat('FX option twins', tw.n ? `${fmtR(tw.twin)} vs ${fmtR(tw.card)}` : '—', `average R since inception of the option against its card, ${tw.n} finished pair${tw.n === 1 ? '' : 's'} · ${tw.running} running · R18 trial, outside the book`) : '',
      dur.length ? (() => {
        const dc = dur.filter(isClosed), dop = dur.filter((t) => t.status === 'open'), dpe = dur.filter((t) => t.status === 'pending');
        const ds = dc.filter((t) => !noResult(t)), dno = dc.length - ds.length;
        const dcum = ds.reduce((a, t) => a + n(t.result_r), 0);
        const marks = openMarks(dop, data.asof);
        return stat('Durable (3-month)', fmtR(dcum), `${ds.length} closed, ${ds.filter((t) => n(t.result_r) > 0).length} won${dno ? ` · ${dno} no result, not counted` : ''}${sizedSum(ds, (t) => t.result_r) && sizedSum(ds, (t) => t.result_r) + ' realised'} · ${dop.length} open${dpe.length ? ` +${dpe.length}p` : ''}${dop.length ? `, marked ${fmtR(marks.total)}${marks.note}` : ''} · not in the figures beside it`, cls(dcum), openCoverage(dur, data));
      })() : '',
      stat('Gate pass rate', passRate == null ? '—' : `${passRate.toFixed(0)}%`, `${proposed} carded vs ${notCarded.length} rejected (${ideaDays} days)`),
      stat('Rejected ideas, +5d', avg(priced, (x) => n(x.outcome.ret5)) == null ? '—' : `${fmt(avg(priced, (x) => n(x.outcome.ret5)))} ATR`, `n=${priced.length} · ${priced.filter((x) => n(x.outcome.ret5) > 0).length} moved their way`),
      stat('Near-misses (EV ≥ +0.15R)', avg(near, (x) => n(x.outcome.ret5)) == null ? '—' : `${fmt(avg(near, (x) => n(x.outcome.ret5)))} ATR`, `n=${near.length} vs rest ${avg(far, (x) => n(x.outcome.ret5)) == null ? '—' : fmt(avg(far, (x) => n(x.outcome.ret5)))} ATR (n=${far.length})`),
    ].join('');
    const bk = data.book;
    if ($('#scorecard')) $('#scorecard').innerHTML = scorecardHtml(bk?.scorecard);
  }

  // The book's scorecard line, one row per part (owner's ask, 21 Dec 2026: stats cleaner). The line is "a · b · by
  // class: c · d · calibration: e · ..."; a part starts where an item carries a short lower-case label and a colon.
  function scorecardHtml(line) {
    const items = String(line || '').split(/\s+·\s+/).map((x) => x.trim()).filter(Boolean);
    if (!items.length) return '';
    const parts = [{ k: 'Book', v: [] }];
    for (const it of items) {
      const m = it.match(/^([a-z][a-z ]{1,20}):\s*(.+)$/);
      if (m) parts.push({ k: m[1], v: [m[2]] }); else parts[parts.length - 1].v.push(it);
    }
    return `<div class="card scorecard"><h4>Book scorecard</h4><dl>${parts.filter((x) => x.v.length).map((x) =>
      `<div><dt>${esc(x.k.charAt(0).toUpperCase() + x.k.slice(1))}</dt><dd>${x.v.map(esc).join('<span class="sep"> · </span>')}</dd></div>`).join('')}</dl></div>`;
  }

  // Status filter on the Entered list (owner's ask, 1 Dec 2026). Won and lost go by booked R; durable is the 3-month class.
  const viewDay = () => state.asof || sgtToday();
  // Four chips (owner's ask 21 Dec 2026): Open (filled cards), Today (pending orders, and cards carded, filled or closed on the day),
  // Closed (won, lost, flat, missed, void, vetoed) and All. Durable cards say "durable" on their own row.
  const closedOn = (t) => isFinal(t) && (endOf(t) === viewDay() ||
    (state.period === 'ytd' && window.MacroDeskYTD?.annualDay?.(t.closed || t.last_seen) === viewDay()));
  const TFILTERS = {
    open: { label: 'Open', test: (t) => t.status === 'open', tip: 'Filled cards still running' },
    today: { label: 'Today', test: (t) => t.status === 'pending' || startOf(t) === viewDay() || d10(t.filled) === viewDay() || closedOn(t), tip: 'Pending orders (with the previous close beside the entry), and cards carded, filled or closed on the day' },
    closed: { label: 'Closed', test: (t) => isFinal(t), tip: 'Won, lost, flat, missed, void and vetoed' },
    all: { label: 'All', test: () => true, tip: 'Every card in the book' },
  };
  // Sort keys for the Entered table's column headers (owner's ask 21 Dec 2026).
  const numOr = (x) => (n(x) == null ? null : n(x));
  const TSORT = {
    pid: { get: (t) => String(t.pid || ''), first: 'asc', tip: 'Sort by card id' },
    title: { get: (t) => String(t.title || '').toLowerCase(), first: 'asc', tip: 'Sort by trade name; ▾ picks a market (FX, rates, commodities, equities)' },
    status: { get: (t) => (startOf(t) ? startOf(t) + '|' + (endOf(t) || '') : ''), first: 'desc', tip: 'Sort by entry date (the "in" date), newest first; click again for oldest first, a third time for the book order' },
    opened: { get: (t) => startOf(t) || '', first: 'desc', tip: 'Sort by entry date; ▾ picks a date range' },
    closed: { get: (t) => endOf(t) || '', first: 'desc', tip: 'Sort by close date (open trades last); ▾ picks a date range' },
    entry: { get: (t) => numOr(t.entry), first: 'desc', tip: 'Sort by entry level' },
    stop: { get: (t) => numOr(t.stop), first: 'desc', tip: 'Sort by stop level' },
    target: { get: (t) => numOr(t.target), first: 'desc', tip: 'Sort by target level' },
    rr: { get: (t) => numOr(t.rr), first: 'desc', tip: 'Sort by reward to risk' },
    p: { get: (t) => numOr(t.ev), first: 'desc', tip: 'Sort by EV' },
    mark: { get: (t) => { const lv = liveMark(t), w = weeklyMark(t); return w ? d10(w.d) : lv?.as_of ? d10(lv.as_of) : endOf(t) || ''; }, first: 'desc', tip: 'Sort by mark date' },
    r: { get: (t) => numOr(curR(t)), first: 'desc', tip: 'Sort by R' },
  };
  // Pending order: the previous session's close beside the entry and how far the entry sits from it (owner's ask
  // 21 Dec 2026), so a glance says whether it is likely to fill today. Only on the latest book (prev_close is today's).
  const prevTag = (t) => {
    const pc = t.status === 'pending' && !state.asof ? t.prev_close : null, c = n(pc?.c), e = n(t.entry);
    if (c == null) return '';
    // The archive keeps a symbol's last bar even when nothing refreshes it (Codex P1 on #835): a close more than four
    // calendar days before today (a weekend plus a holiday) is shown as stale with its date and no distance.
    const age = Math.round((Date.parse(sgtToday() + 'T00:00:00Z') - Date.parse(String(pc.d).slice(0, 10) + 'T00:00:00Z')) / 86400000);
    if (!(age >= 0) || age > 4) return `<div class="small prev-close warn" title="Last close on file is ${esc(dMon(pc.d))}; the feed has not refreshed it">(close ${lvlT(c, t)} is stale: ${esc(dMon(pc.d))})</div>`;
    const gap = e != null && c ? ` · entry ${e >= c ? '+' : '−'}${fmt(Math.abs(e / c - 1) * 100, 2)}%` : '';
    return `<div class="muted small prev-close" title="Previous session close and how far the entry rests from it">(prev ${lvlT(c, t)})<div>${esc(dMon(pc.d))}${gap}</div></div>`;
  };
  function statusPill(t) { const s = t.status || ''; const c = s === 'open' || s === 'pending' ? 'open' : /missed|void|vetoed/.test(s) ? 'missed' : 'closed'; return `<span class="pill ${c}">${esc(s || '—')}</span>`; }

  // Column filters (owner's ask 22 Dec 2026): a market picker on the Trade header and a date range on the In and Out
  // headers, kept in localStorage 'tcol' as { mkt, in, out }. A date range is a preset that rolls with the viewed day
  // (today, last 2 or 5 business days, last 30 days) or a fixed from/to.
  const MARKETS = { fx: 'FX', rates: 'Rates', commod: 'Commodities', equity: 'Equities', other: 'Other' };
  const marketOf = (t) => {
    const a = String(t.asset_class || '').toLowerCase(), p = String(t.proxy || '').trim().toUpperCase(), ti = String(t.title || '');
    if (/fx|currenc/.test(a)) return 'fx';
    if (/rate|bond|yield|credit/.test(a)) return 'rates';
    if (/energy|commod|metal/.test(a)) return 'commod';
    if (/equit|stock|index/.test(a)) return 'equity';
    if (/=X$/.test(p)) return 'fx';
    if (/^(ZN|ZB|ZF|ZT|UB|TN|FGB|SR3|ZQ|\^TNX|\^TYX|\^FVX|\^IRX)/.test(p) || /\b(UST|treasur|steepener|flattener|yield|bund|JGB|gilt|swap|OIS)\b/i.test(ti)) return 'rates';
    if (/^(BZ|CL|NG|GC|SI|HG|HO|RB|PL|PA|GLD|SLV|USO)/.test(p) || /brent|crude|oil|gold|silver|copper|diesel|crack|gas\b/i.test(ti)) return 'commod';
    if (/^\^|^(ES|NQ|YM|RTY|NK|HSI)/.test(p) || /^[A-Z]{1,5}$/.test(p) || /S&P|equit|stock|INDA|EWY|nikkei|kospi/i.test(ti)) return 'equity';
    return 'other';
  };
  const DATE_PRESETS = { today: 'Today', b2: 'Last 2 business days', b5: 'Last 5 business days', d30: 'Last 30 days' };
  const addDays = (d, k) => new Date(Date.parse(d + 'T00:00:00Z') + k * 86400000).toISOString().slice(0, 10);
  const bizBack = (d, k) => { let x = d, left = k; for (;;) { const wd = new Date(x + 'T00:00:00Z').getUTCDay(); if (wd !== 0 && wd !== 6 && --left <= 0) return x; x = addDays(x, -1); } };
  const rangeOf = (f) => {
    if (!f) return null;
    const day = viewDay();
    if (f.p === 'today') return [day, day];
    if (f.p === 'b2') return [bizBack(day, 2), day];
    if (f.p === 'b5') return [bizBack(day, 5), day];
    if (f.p === 'd30') return [addDays(day, -29), day];
    if (f.p === 'custom' && (f.from || f.to)) return [f.from || '0000-00-00', f.to || '9999-99-99'];
    return null;
  };
  const rangeTxt = (f) => (f?.p === 'custom' ? `${f.from ? dMon(f.from) : '…'} to ${f.to ? dMon(f.to) : '…'}` : DATE_PRESETS[f?.p] || '');
  const inRange = (d, r) => !r || (!!d && d >= r[0] && d <= r[1]);
  const colPass = (t) => {
    const c = state.tcol || {};
    return (!c.mkt || marketOf(t) === c.mkt) && inRange(startOf(t), rangeOf(c.in)) && inRange(endOf(t), rangeOf(c.out));
  };
  const setCol = (k, v, data) => { state.tcol = { ...(state.tcol || {}) }; if (v == null) delete state.tcol[k]; else state.tcol[k] = v; store('tcol', JSON.stringify(state.tcol)); state.open.clear(); renderEntered(data); };
  function colMenu(btn, k, data) {
    document.getElementById('thMenu')?.remove();
    const m = document.createElement('div'); m.id = 'thMenu'; m.className = 'thmenu card';
    const cur = (state.tcol || {})[k];
    const opt = (v, label, on) => `<button data-v="${esc(v)}" class="${on ? 'active' : ''}">${esc(label)}</button>`;
    if (k === 'mkt') {
      const here = new Set((deskTrades || []).map(marketOf));
      m.innerHTML = opt('', 'All markets', !cur) + Object.entries(MARKETS).filter(([v]) => v !== 'other' || here.has('other')).map(([v, l]) => opt(v, l, cur === v)).join('');
    } else {
      m.innerHTML = opt('', k === 'in' ? 'Any entry date' : 'Any close date', !cur) + Object.entries(DATE_PRESETS).map(([v, l]) => opt(v, l, cur?.p === v)).join('')
        + `<div class="thrange"><label>From <input type="date" data-r="from" value="${esc(cur?.p === 'custom' ? cur.from || '' : '')}"></label><label>To <input type="date" data-r="to" value="${esc(cur?.p === 'custom' ? cur.to || '' : '')}"></label><button data-v="custom">Apply</button></div>`;
    }
    document.body.appendChild(m);
    const r = btn.getBoundingClientRect();
    m.style.top = `${r.bottom + window.scrollY + 4}px`;
    m.style.left = `${Math.max(8, Math.min(r.left + window.scrollX, window.scrollX + document.documentElement.clientWidth - m.offsetWidth - 8))}px`;
    m.onclick = (e) => {
      const b = e.target.closest('button'); if (!b) return;
      e.stopPropagation();
      const v = b.dataset.v;
      let val = null;
      if (k === 'mkt') val = v || null;
      else if (v === 'custom') { const from = m.querySelector('[data-r="from"]').value, to = m.querySelector('[data-r="to"]').value; val = from || to ? { p: 'custom', from, to } : null; }
      else val = v ? { p: v } : null;
      m.remove(); setCol(k, val, data);
    };
    setTimeout(() => document.addEventListener('click', function off(e) { if (!m.contains(e.target)) { m.remove(); document.removeEventListener('click', off); } }), 0);
  }
  const dCell = (d) => (d ? esc(dMon(d)) : '<span class="muted">—</span>');

  function renderEntered(data) {
    const all = data.trades || [];
    if (!all.length) { $('#tradesBody').innerHTML = '<div class="card empty">No trades in the book yet.</div>'; return; }
    const f = TFILTERS[state.tfilter] ? state.tfilter : 'open';
    deskTrades = all;
    const cc = state.tcol || {}, base = all.filter(colPass);
    const counts = Object.fromEntries(Object.entries(TFILTERS).map(([k, v]) => [k, base.filter(v.test).length]));
    const chips = `<div class="seg filterseg" id="tfilterSeg">${Object.entries(TFILTERS).map(([k, v]) =>
      `<button data-f="${k}" class="${k === f ? 'active' : ''}" title="${esc(v.tip)}">${state.asof && k === 'today' ? 'On ' + dMon(state.asof) : v.label} <span class="muted small">${counts[k]}</span></button>`).join('')}</div>`;
    const trades = base.filter(TFILTERS[f].test);
    const active = [cc.mkt && `Market: ${MARKETS[cc.mkt] || cc.mkt}`, rangeOf(cc.in) && `In: ${rangeTxt(cc.in)}`, rangeOf(cc.out) && `Out: ${rangeTxt(cc.out)}`].filter(Boolean);
    const colBar = active.length ? `<div class="colfilters small">${active.map(esc).join(' · ')} <button id="colClear" class="linkish">clear</button></div>` : '';
    // Open and pending first (newest first), then closed (latest close first), then missed, void and vetoed.
    const rank = (t) => (isActive(t) ? 0 : isClosed(t) ? 1 : 2);
    const when = (t) => String((isClosed(t) ? t.closed : null) || t.opened || t.first_seen || '').slice(0, 10);
    trades.sort((a, b) => rank(a) - rank(b) || when(b).localeCompare(when(a)) || String(b.pid).localeCompare(String(a.pid)));
    // OPEN AND PENDING (R01 item 7): convexity rows come after the linear rows.
    const anyCx = trades.some(isConvex);
    // A clicked column header sorts the list (owner's ask 21 Dec 2026); Status sorts by date. Click again to flip.
    const srt = TSORT[state.tsort?.k] ? state.tsort : null;
    if (srt) {
      const get = TSORT[srt.k].get, dir = srt.dir === 'asc' ? 1 : -1;
      trades.sort((a, b) => {
        const x = get(a), y = get(b);
        if (x == null || x === '') return y == null || y === '' ? 0 : 1;
        if (y == null || y === '') return -1;
        return dir * (typeof x === 'number' && typeof y === 'number' ? x - y : String(x).localeCompare(String(y)));
      });
    }
    const ordered = !srt && trades.some((t) => isConvex(t) && isActive(t))
      ? [...trades.filter((t) => isActive(t) && !isConvex(t)), ...trades.filter((t) => isActive(t) && isConvex(t)), ...trades.filter((t) => !isActive(t))]
      : trades;
    const rows = ordered.map((t) => {
      if (isConvex(t)) return convexRow(t);
      const r = curR(t); const lv = liveMark(t), weekly = weeklyMark(t);
      const flags = lv && t.status === 'open' ? [lv.stop_closed_h ? '<span class="neg">stop closed (hourly)</span>' : lv.stop_closed ? '<span class="neg">stop closed (daily)</span>' : lv.stop_touched ? '<span class="warn">stop touched intraday</span>' : '', lv.target_touched ? '<span class="pos">target touched</span>' : lv.target_closed ? '<span class="pos">target closed</span>' : ''].filter(Boolean).join(' · ') : '';
      const id = `${t.model}-${t.pid}`; const isOpen = state.open.has(id);
      const sub = `${esc(t.asset_class || '')} · ${isDurable(t) ? '<b>durable</b> (3-month' + (t.meta?.horizon ? ', to ' + esc(t.meta.horizon) : '') + ')' : esc(t.tclass || '')}${flags ? ' · ' + flags : ''}${carryTag(t)}`;
      return `<tr class="click has-why" data-id="${id}">
          <td class="mono">${esc(t.pid)}</td>
          <td class="tt"><b>${esc(t.title)}</b></td>
          <td>${statusPill(t)}</td>
          <td class="num nowrap">${dCell(startOf(t))}</td><td class="num nowrap">${dCell(endOf(t))}</td>
          <td class="num">${lvlT(t.entry, t)}${prevTag(t)}</td><td class="num">${lvlT(t.stop, t)}</td><td class="num">${lvlT(t.target, t)}</td>
          <td class="num hide-sm">${fmt(t.rr)}</td>
          <td class="num hide-sm">${t.p != null ? `${fmt(t.p, 0)}%` : '—'} / ${fmtR(t.ev)}${thinTag(t)}</td>
          <td class="num">${t.carryMark ? carryCell(t) : `
            ${weekly ? lvlT(weekly.mark, t) : t.status === 'open' && lv ? lvlT(lv.price, t) : isClosed(t) ? 'closed' : t.asofOpen && t.marks?.length ? lvlT(t.marks[t.marks.length - 1].mark, t) : '—'}
            <div class="muted small">${weekly ? 'weekly mark ' + esc(d10(weekly.d)) : t.status === 'open' && lv ? markWhen(lv.as_of) + staleTag(t) : t.asofOpen && t.marks?.length ? 'mark ' + esc(d10(t.marks[t.marks.length - 1].d)) : esc((t.closed || '').slice(0, 10))}</div>`}</td>
          <td class="num ${cls(r)}">${rCell(t, r)}</td>
        </tr>${whyRow(t, id, sub)}${isOpen ? `<tr class="detail"><td colspan="12">${tradeDetail(t)}</td></tr>` : ''}`;
    }).join('');
    const asofNote = data.asof ? `<div class="card asof-note"><b>Book as it stood on ${dayLabel(data.asof)}</b> <span class="muted small">· rebuilt from each card's opened, filled and closed dates and the daily marks up to that day; open R is the last daily mark on or before it. Twin valuations are unavailable here. Rolled levels and card text may reflect later edits. Pick "latest" above to return.</span></div>` : '';
    $('#tradesBody').innerHTML = `${asofNote}${upkeepNote(data)}${chips}${colBar}${trades.length ? '' : `<div class="card empty">No trades in this group${active.length ? ' with these column filters' : ''}.</div>`}<div class="tablewrap" ${trades.length ? '' : 'hidden'}><table class="grid"><thead><tr>
      ${[['pid', 'P'], ['title', 'Trade', '', 'mkt'], ['status', 'Status'], ['opened', 'In', '', 'in'], ['closed', 'Out', '', 'out'], ['entry', 'Entry'], ['stop', 'Stop'], ['target', 'Target'], ['rr', 'R:R', 'hide-sm'], ['p', 'p / EV', 'hide-sm'], ['mark', 'Mark'], ['r', 'R']].map(([k, label, c, fk]) =>
        `<th class="sortable${c ? ' ' + c : ''}${srt?.k === k ? ' sorted' : ''}" data-sort="${k}" title="${esc(TSORT[k].tip)}">${label}${srt?.k === k ? (srt.dir === 'asc' ? ' ▲' : ' ▼') : ''}${fk ? `<button class="thf${(fk === 'mkt' ? cc.mkt : rangeOf(cc[fk])) ? ' on' : ''}" data-flt="${fk}" aria-label="Filter ${label}">▾</button>` : ''}</th>`).join('')}
      </tr></thead><tbody>${rows}</tbody></table></div>
      ${state.model === 'gemini' ? '<p class="note">The Gemini book reads Carbon and Pipeline Neon. A pending order waits for the edition reporting its fill. Hourly R uses desk prices. Imported history keeps its original booked R. Forward and NDF levels shift to spot when the card supplies a spot reference. A dropped open card needs a recent mark to record a result. Wins and losses use the sign of the selected period’s R.</p>' : `<p class="note">Daily linear cards use the selected period’s R. A win starts at +0.10R and a loss at −0.10R. Closes inside the band are flat. Durable and convexity filters use the sign of R.</p>`}
      ${all.some((t) => t.tclass === 'macro') ? '<p class="note">Durable (Mnn): the three-month sleeve, carded by the Sunday task from the fundamentals base and loaded each week from its Drive file. Stop and target are judged on daily closes; R is the hourly mark where a Yahoo price exists, else the sleeve\'s own weekly mark. Never in the daily book\'s totals.</p>' : ''}
      ${state.model !== 'gemini' ? '<p class="note">Daily linear exits use a target touch and a stop on an hourly close. If both occur in the same bar the stop takes precedence. The flags show what the marker observed. The book records the exit.</p>' : ''}
      ${anyCx ? '<p class="note">For convexity, 1R is the premium. Open R uses the model mark.</p>' : ''}`;
    bindRows(data);
    deskTrades = all;
    if (DESK_OK()) fillCardExtras();
    document.querySelectorAll('#tradesBody th[data-sort]').forEach((th) => (th.tabIndex = 0, th.onclick = () => {
      const k = th.dataset.sort, cur = state.tsort;
      // First click: dates and R newest/highest first; second flips; third returns to the book's own order.
      state.tsort = cur?.k !== k ? { k, dir: TSORT[k].first } : cur.dir === TSORT[k].first ? { k, dir: TSORT[k].first === 'asc' ? 'desc' : 'asc' } : null;
      store('tsort', state.tsort ? JSON.stringify(state.tsort) : '');
      renderEntered(data);
    }));
    document.querySelectorAll('#tradesBody th .thf').forEach((b) => (b.onclick = (e) => { e.stopPropagation(); colMenu(b, b.dataset.flt, data); }));
    if ($('#colClear')) $('#colClear').onclick = () => { state.tcol = {}; store('tcol', ''); state.open.clear(); renderEntered(data); };
    document.querySelectorAll('#tfilterSeg button').forEach((b) => (b.onclick = () => { state.tfilter = b.dataset.f; store('tfilter', state.tfilter); state.open.clear(); renderEntered(data); }));
  }

  // A convexity row: Stop —, Target = strike or barrier and its distance, R = the model mark, next = cut · left n.
  function convexRow(t) {
    const r = curR(t); const lv = liveMark(t); const g = cmeta(t);
    const live = lv && t.status === 'open';
    const mark = live ? n(lv.price) : null;
    const st = g.struct || '';
    const beyond = live && lv.settled_px == null && lv.touched_at == null && strikeNear(t) != null && mark != null
      && (/^(dig-up|cs)$/.test(st) ? mark > strikeNear(t) : /^(dig-dn|ps)$/.test(st) ? mark < strikeNear(t) : false);
    const flags = live ? [
      lv.touched_at ? `<span class="${lv.target_touched ? 'pos' : 'neg'}">touched ${esc(sgtTime(lv.touched_at))} at ${px(lv.touched_px)}</span>` : '',
      lv.settled_px != null ? `<span class="${n(lv.paid) > 0 ? 'pos' : 'neg'}">settled ${px(lv.settled_px)}</span>` : '',
      beyond ? '<span class="pos">beyond strike</span>' : '',
    ].filter(Boolean).join(' · ') : '';
    const left = live && lv.left_n != null && lv.settled_px == null && lv.touched_at == null ? ` · left ${Math.floor(n(lv.left_n))}` : '';
    const pTxt = t.p == null ? '—' : `${fmt(t.p, isSpreadCard(t) ? 1 : 0)}%`;
    const id = `${t.model}-${t.pid}`; const isOpen = state.open.has(id);
    const sub = `C · ${esc(g.factor || '—')}${flags ? ' · ' + flags : ''}${carryTag(t)}`;
    return `<tr class="click has-why" data-id="${id}">
        <td class="mono">${esc(t.pid)}</td>
        <td class="tt"><b>${esc(t.title)}</b></td>
        <td>${statusPill(t)}<div class="muted small">cut ${esc(dMon(cutDate(t)))}${left}</div></td>
        <td class="num nowrap">${dCell(startOf(t))}</td><td class="num nowrap">${dCell(endOf(t))}</td>
        <td class="num">${lvlT(t.entry, t)}</td><td class="num">—</td>
        <td class="num">${esc(g.strike || '—')}${mark != null ? `<div class="muted small">(${esc(awayTxt(t, mark))})</div>` : ''}</td>
        <td class="num hide-sm">${fmt(t.rr)}</td>
        <td class="num hide-sm">${pTxt} / ${fmtR(t.ev)}${thinTag(t)}</td>
        <td class="num">${t.carryMark ? carryCell(t) : `
          ${live ? px(lv.price) : isClosed(t) ? 'closed' : '—'}
          <div class="muted small">${live ? `${markWhen(lv.as_of)}${staleTag(t)}${lv.v != null ? ` · V ${(n(lv.v) * 100).toFixed(1)}%` : ''}` : esc((t.closed || '').slice(0, 10))}</div>`}</td>
        <td class="num ${cls(r)}">${rCell(t, r)}</td>
      </tr>${whyRow(t, id, sub)}${isOpen ? `<tr class="detail"><td colspan="12">${tradeDetail(t)}</td></tr>` : ''}`;
  }

  // A trade carried into the year (YTD view): the mark it counts from.
  function carryCell(t) {
    const m = t.carryMark;
    return `${lvlT(m.mark, t)}<div class="small muted">${m.frozen ? 'frozen' : 'book'} ${esc(m.d)}${m.stale ? ' ·' + staleTag(t) : ''}</div>`;
  }
  function carryTag(t) {
    const c = t.carry;
    if (!c) return '';
    if (c.missing) return ' · <b class="ti-lag">carried, no year-end mark: full R</b>';
    return ` · <span class="warn" title="${esc(c.src)}: ${esc(c.basis)}">carried from ${esc(dMon(c.d))} at ${lvlT(c.mark, t)} (${fmtR(c.r)} booked in ${esc(c.d.slice(0, 4))})</span>`;
  }

  // R66 (7 Dec 2026, owner's ask): the one-line reason for the trade shows on the row itself; a live card without one
  // is flagged, since it cannot be evaluated later.
  function whyLine(t) {
    const why = String(t.thesis || '').trim();
    if (why) return `<span class="why" title="${esc(why)}"><b>Why:</b> ${esc(why)}</span>`;
    return isClosed(t) ? '' : '<b class="neg">No rationale recorded</b>';
  }
  // The class line and the rationale sit on their own row under the trade, across every column (owner's ask,
  // 21 Dec 2026), so a long reason no longer stretches the trade's row to eight lines. Clamped to three lines;
  // the full thesis is in the card that opens with the row.
  function whyRow(t, id, sub) {
    const why = whyLine(t);
    return `<tr class="click why-row" data-id="${id}"><td colspan="12"><div class="why-line small"><span class="muted">${sub}</span>${why ? ' · ' + why : ''}</div></td></tr>`;
  }

  function tradeDetail(t) {
    const visibleMarks = t.tclass === 'macro' && !t.asofOpen ? (t.marks || []).filter(m => weeklyDate(t, m)) : t.marks;
    const marks = (visibleMarks || []).slice().reverse().map((m) => `<tr><td class="mono">${esc(m.d)}</td><td class="num">${lvlT(m.mark, t)}</td><td class="num ${cls(m.r)}">${fmtR(m.r)}</td><td>${esc(m.note || '')}</td></tr>`).join('');
    const log = (t.log || []).slice().reverse().map((l) => `<li><span class="mono">${esc(l.d)}</span> — ${esc(l.text)}</li>`).join('');
    const meta = t.meta || {};
    const lv = liveMark(t);
    return `<div class="dgrid">
      <div><h4>Why — thesis</h4><div>${esc(t.thesis || '—')}</div>
        <h4 style="margin-top:10px">Invalidation</h4><div>${esc(t.invalidation || '—')}</div>
        ${t.tclass === 'macro' && meta.catalyst ? `<h4 style="margin-top:10px">Catalysts</h4><div>${esc(meta.catalyst)}</div>` : ''}
        ${t.tclass === 'macro' && meta.why ? `<h4 style="margin-top:10px">How it closed</h4><div>${esc(meta.why)}</div>` : ''}
        ${t.tclass === 'macro' && meta.against_daily ? `<h4 style="margin-top:10px">Against the daily book</h4><div>${esc(meta.against_daily)}</div>` : ''}
        ${t.structure ? `<h4 style="margin-top:10px">Real structure (unscored)</h4><div>${esc(t.structure)}</div>` : ''}
        ${twinHtml(t)}</div>
      <div><h4>Card</h4><div class="kv">
        <div>Direction</div><div>${dirTxt(t.direction)}</div><div>Proxy</div><div class="mono">${esc(t.proxy || '—')}</div>
        <div>Opened</div><div>${esc(startOf(t) || '—')}${endOf(t) ? ' · closed ' + esc(endOf(t)) : ''}</div>
        <div>Ref / entry</div><div class="mono">${lvlT(t.ref, t)} / ${lvlT(t.entry, t)}</div><div>Filled</div><div>${esc(t.filled || '—')}</div>
        <div>p vs p0</div><div>${t.p != null ? fmt(t.p, isConvex(t) && isSpreadCard(t) ? 1 : 0) + '%' : '—'} vs ${t.p0 != null ? fmt(t.p0, isConvex(t) ? 1 : 0) + '%' : '—'}</div>
        ${isConvex(t) ? convexDetail(t) : ''}
        <div>Factor</div><div>${esc(meta.factor || '—')}</div><div>Crowd / priced</div><div>${esc(meta.crowd || '—')} / ${esc(meta.priced || '—')}</div>
        <div>Review</div><div>${esc(t.review || '—')}</div><div>Linked</div><div>${esc(meta.linked || '—')}</div>
        ${isClosed(t) ? `<div>Exit</div><div>${esc(t.exit_reason || '—')} · ${noResult(t) ? 'no result' : fmtR(t.result_r) + sizedTag(t, t.result_r)}${t.carry && !t.carry.missing && n(t.itd?.result_r) != null ? ` this year · ${fmtR(t.itd.result_r)} since inception` : ''}</div>` : ''}
        ${Object.keys(meta).filter((k) => /^ye\d{4}$/.test(k) && meta[k] && typeof meta[k] === 'object').sort().map((k) => `<div>Year-end ${esc(k.slice(2))}</div><div class="mono">${lvl(meta[k].mark)} on ${esc(d10(meta[k].d))} = ${fmtR(meta[k].r)} <span class="muted">(${esc(meta[k].basis || '')})</span></div>`).join('')}
        ${lv && isConvex(t) ? `<div>${t.status !== 'open' ? 'Final mark' : UPKEEP_STOPPED ? 'Last price' : 'Live'}</div><div class="mono">${px(lv.price)} (${t.status === 'open' ? markWhen(lv.as_of) : ago(lv.as_of)}) · V ${lv.v != null ? (n(lv.v) * 100).toFixed(1) + '%' : '—'} = ${fmtR(lv.r)} · daily ${px(lv.daily_close)} on ${esc(lv.daily_close_d || '')} · V ${lv.daily_v != null ? (n(lv.daily_v) * 100).toFixed(1) + '%' : '—'} = ${fmtR(lv.daily_r)}</div>
        ${lv.touched_at ? `<div>Touched</div><div class="mono">${esc(sgtTime(lv.touched_at))} at ${px(lv.touched_px)} · frozen at ${fmtR(lv.r)}</div>` : ''}
        ${lv.settled_px != null ? `<div>Settled</div><div class="mono">${px(lv.settled_px)} · paid ${(n(lv.paid) * 100).toFixed(1)}% = ${fmtR(lv.r)}</div>` : ''}
        <div>Since fill</div><div class="mono">hi ${px(lv.hi_since_fill)} · lo ${px(lv.lo_since_fill)} (live bars)</div>` : ''}
        ${lv && !isConvex(t) ? `<div>${UPKEEP_STOPPED ? 'Last price' : 'Live'}</div><div class="mono">${px(lv.price)} (${markWhen(lv.as_of)}) · daily ${px(lv.daily_close)} on ${esc(lv.daily_close_d || '')} = ${fmtR(lv.daily_r)}</div>
        <div>Since fill</div><div class="mono">hi ${px(lv.hi_since_fill)} · lo ${px(lv.lo_since_fill)}</div>` : ''}
      </div></div>
      <div><h4>Marks (book)</h4>${marks ? `<table class="grid"><tbody>${marks}</tbody></table>` : '<div class="muted">—</div>'}
        ${log ? `<h4 style="margin-top:10px">Log</h4><ul class="small" style="margin:0;padding-left:16px">${log}</ul>` : ''}</div>
    </div>${t.model !== 'gemini' && DESK_OK() ? `<div class="cardextra" data-cardextra="${esc(t.pid)}" data-opened="${esc(d10(t.opened || t.first_seen))}"><div class="muted small">Loading the full card…</div></div>` : ''}`;
  }

  // The card's fixed terms (R01 item 1 and META): never edited after proposal.
  function convexDetail(t) {
    const g = cmeta(t), p0f = p0fillOf(t);
    return `<div>Convexity</div><div class="mono">${esc(g.struct || '—')} ${esc(g.strike || '')} · cut ${esc(g.cut || '—')} · pay ${esc(g.pay || '—')}</div>
      <div>Vol / carry</div><div class="mono">${esc(g.vol || '—')}/session · ${esc(g.carry || '0')} (terms − base)</div>
      <div>Premium</div><div class="mono">p0 ${t.p0 != null ? fmt(t.p0, 1) + '%' : '—'} · paid ${p0f != null ? (p0f * 100).toFixed(1) + '%' : '—'} · pays ${p0f ? fmt(1 / p0f - 1, 2) : '—'}R net</div>`;
  }

  // Cards opened since 9 Oct 2026 pass at EV > 0; those under +0.3R are THIN EDGE and scored apart.
  const thinTag = (t) => (t.opened || '') >= '2026-10-09' && n(t.ev) != null && n(t.ev) > 0 && n(t.ev) < 0.3 && t.tclass !== 'hedge'
    ? '<div class="muted small">thin edge</div>' : '';

  // THE TRADE TEST (trade_book_spec): an idea that is not carded names the first letter it failed.
  const GATES = {
    a: 'no priceable proxy',
    b: 'stop and target not at levels with meaning',
    c: 'expectancy at or below zero (EV ≤ 0; the gate was +0.30R until 9 Oct)',
    d: 'no dated catalyst or mechanism in motion',
    e: 'already priced by the model\u2019s own judgement (for a washout: crowding shown only by price)',
    f: 'book caps full (retired 8 Oct)',
    g: 'vetoed by you in the last 60 days (retired 8 Oct)',
  };
  const gateKey = (x) => {
    if (x.verdict === 'covered') return 'covered';
    if (x.verdict !== 'not carded') return null;
    const c = x.fail_code || '?';
    if (c !== 'c') return c;
    // r/r < 1.0 with EV at or above the gate was rejected only by the old floor (dropped 8 Oct 2026).
    if (n(x.rr) != null && n(x.rr) < 1 && n(x.ev) != null && n(x.ev) >= 0.3) return 'c-rr';
    return n(x.ev) != null && n(x.ev) >= 0.15 ? 'c-near' : 'c-far';
  };
  const GATE_ROWS = [
    ['c-near', '(c) near miss: EV +0.15 to +0.30R (old gate; cards as thin edge since 9 Oct)'], ['c-far', '(c) EV below +0.15R'], ['c-rr', '(c) r/r below 1.0 (old floor, dropped 8 Oct)'],
    ['a', '(a) ' + GATES.a], ['b', '(b) ' + GATES.b], ['d', '(d) ' + GATES.d], ['e', '(e) ' + GATES.e],
    ['f', '(f) ' + GATES.f], ['g', '(g) ' + GATES.g], ['covered', 'covered by an open trade'], ['?', 'no letter given'],
  ];

  // Did each gate reject ideas that then worked? Shadow outcomes per gate, in ATR(20) units in the
  // idea's own direction. Ideas overlap across days and models, so the effective sample is smaller than n.
  function gateAudit(tested) {
    const rows = GATE_ROWS.map(([k, label]) => {
      const xs = tested.filter((x) => gateKey(x) === k);
      if (!xs.length) return '';
      const p5 = xs.filter((x) => x.outcome && n(x.outcome.ret5) != null), pl = xs.filter((x) => x.outcome && n(x.outcome.ret_last) != null);
      const a5 = avg(p5, (x) => n(x.outcome.ret5)), al = avg(pl, (x) => n(x.outcome.ret_last));
      const hit = p5.length ? p5.filter((x) => n(x.outcome.ret5) > 0).length / p5.length : null;
      const read = p5.length < 20 ? '<span class="muted">too few to judge</span>'
        : a5 > 0.25 && hit >= 0.6 ? '<span class="warn">worth a look: rejected ideas went on to work</span>'
        : a5 < 0 ? '<span class="pos">rejections look right</span>' : '<span class="muted">no clear signal</span>';
      return `<tr><td>${esc(label)}</td><td class="num">${xs.length}</td><td class="num">${p5.length}</td>
        <td class="num ${cls(a5)}">${a5 == null ? '—' : fmt(a5)}</td><td class="num">${hit == null ? '—' : Math.round(hit * 100) + '%'}</td>
        <td class="num ${cls(al)}">${al == null ? '—' : fmt(al)}</td><td class="small">${read}</td></tr>`;
    }).join('');
    return `<div class="card" style="margin-bottom:14px"><h2 class="sec">Gate audit — what each rejection rule turned away</h2>
      <div class="tablewrap"><table class="grid"><thead><tr><th>Gate failed</th><th>Ideas</th><th title="Ideas with 5 sessions of outcome">Priced +5d</th>
      <th title="Average move in the idea's direction 5 sessions later, ATR(20) units">Avg +5d ATR</th><th title="Share that moved the idea's way by +5d">Moved their way</th>
      <th title="Average move in the idea's direction to the latest close">Avg to date</th><th>Read</th></tr></thead><tbody>${rows}</tbody></table></div>
      <p class="note">A gate that keeps turning away ideas that then work is a candidate to loosen in the weekly rule review; one whose rejections drift against the idea is doing its job. Read needs 20+ priced ideas, and ideas repeat across days and models, so treat early numbers as anecdote.</p></div>`;
  }

  function renderTested(data) {
    const tested = (data.tested || []);
    if (!tested.length) { $('#tradesBody').innerHTML = '<div class="card empty">No tested ideas recorded yet.</div>'; return; }
    let lastD = null; const out = [];
    for (const x of tested) {
      if (x.d !== lastD) { lastD = x.d; const cnt = tested.filter((y) => y.d === x.d).length; out.push(`<tr class="daygroup"><td colspan="9">${dayLabel(x.d)} · ${cnt} tested${x.source === 'email' ? ' · from the email (top lines only)' : ''}</td></tr>`); }
      const o = x.outcome; const id = `${x.d}|${x.idea}`; const isOpen = state.open.has(id);
      const verdict = x.verdict === 'covered' ? `covered by ${esc(x.covered_by)}` : x.verdict === 'not carded' ? `not carded (${esc(x.fail_code || '?')})` : esc(x.verdict);
      out.push(`<tr class="click" data-id="${esc(id)}">
        <td><b>${esc(x.idea)}</b><div class="muted small">${esc(x.reason || '')}</div></td>
        <td class="mono hide-sm">${esc(x.proxy || '—')}</td>
        <td class="hide-sm">${dirTxt(x.direction)}</td>
        <td class="num">${fmt(x.rr)}</td>
        <td class="num hide-sm">${x.p != null ? `${fmt(x.p, 0)}% vs ${fmt(x.p0, 0)}%` : '—'}</td>
        <td class="num ${cls(x.ev)}">${fmtR(x.ev)}</td>
        <td class="small">${verdict}</td>
        <td class="num ${cls(o?.ret5)}">${o?.ret5 != null ? fmt(o.ret5) : '—'}</td>
        <td class="num ${cls(o?.ret_last)}">${o?.ret_last != null ? fmt(o.ret_last) : '—'}</td>
      </tr>${isOpen ? `<tr class="detail"><td colspan="9">${ideaDetail(x)}</td></tr>` : ''}`);
    }
    const note = data.asof ? '<p class="note">Historical view. Results with no snapshot for this date are omitted.</p>' : '';
    $('#tradesBody').innerHTML = note + gateAudit(tested) + `<div class="tablewrap"><table class="grid"><thead><tr>
      <th>Idea & reason not carded</th><th class="hide-sm">Proxy</th><th class="hide-sm">Dir</th><th>R:R</th><th class="hide-sm">p vs p0</th><th>EV</th><th>Verdict</th><th title="Move in the idea's direction 5 sessions later, in ATR(20) units">+5d ATR</th><th title="Move in the idea's direction to the latest daily close, in ATR(20) units">To date</th>
      </tr></thead><tbody>${out.join('')}</tbody></table></div>
      <p class="note">Gate: EV > 0 since 9 Oct 2026. The unadjusted formula is p·r/r − (1−p). The recorded EV includes any payoff adjustments. The earlier gate was +0.3R. Cards between 0 and +0.3R are tagged thin edge and scored apart. No r/r floor since 8 Oct. Fail codes (trade_book_spec, the first letter failed): (a) no priceable proxy · (b) stop/target without meaning · (c) expectancy · (d) no catalyst · (e) already priced, or a washout whose crowding is price only · (f) caps and (g) vetoed, both retired 8 Oct 2026. Outcome columns are shadow-tracked by the hourly job from the first price a reader could deal at after the digest (the last live hourly close before 08:00 SGT, or the next open if the market was shut); they are not trades.</p>`;
    bindRows(data);
  }

  // Tested rows contain the recorded EV, but no versioned payoff multipliers or threshold.
  // Inverting the unadjusted formula can contradict the desk's actual decision (R09).
  function gateLine(x) {
    const facts = [`recorded EV ${fmtR(x.ev)}`];
    if (x.p != null) facts.push(`p ${fmt(x.p, 0)}%`);
    if (x.rr != null) facts.push(`r/r ${fmt(x.rr)}`);
    if (x.p0 != null) facts.push(`random walk ${fmt(x.p0, 0)}%`);
    return facts.join(' · ');
  }

  function ideaDetail(x) {
    const o = x.outcome;
    const g = x.verdict === 'covered' ? `already covered by ${x.covered_by || 'an open trade'}`
      : x.verdict !== 'not carded' ? '' : x.fail_code === 'c' ? `(c) ${gateLine(x)}`
      : x.fail_code && GATES[x.fail_code] ? `(${x.fail_code}) ${GATES[x.fail_code]}` : 'no gate letter recorded';
    const ref = !o ? '' : o.ref == null
      ? `<div>Graded from</div><div class="muted">pending: the market was shut when the digest landed, so grading starts at its first print after that</div>`
      : `<div>Graded from</div><div class="mono">${px(o.ref)} on ${esc(o.ref_d)} · ATR20 ${px(o.atr20)}</div>
      <div>Forward (ATR)</div><div class="mono">+1d ${fmt(o.ret1)} · +5d ${fmt(o.ret5)} · +10d ${fmt(o.ret10)} · +20d ${fmt(o.ret20)} · to ${esc(o.last_d || '—')} ${fmt(o.ret_last)}</div>`;
    return `<div class="kv">
      <div>Reason</div><div>${esc(x.reason || '—')}</div>
      ${g ? `<div>Why not entered</div><div>${esc(g)}</div>` : ''}
      <div>Source</div><div>${x.source === 'ledger' ? 'trade_book_current ledger (complete list)' : 'digest email (printed lines)'}</div>
      ${o ? ref : x.outcomeHidden ? '<div>Outcome</div><div class="muted">no snapshot for this date</div>' : '<div>Outcome</div><div class="muted">not priced (no proxy or direction)</div>'}
    </div>`;
  }

  function bindRows(data) {
    document.querySelectorAll('#tradesBody tr.click').forEach((tr) => (tr.tabIndex = 0, tr.onclick = (e) => {
      if (e.target.closest('a')) return;
      const id = tr.dataset.id; state.open.has(id) ? state.open.delete(id) : state.open.add(id);
      state.sub === 'entered' ? renderEntered(data) : renderTested(data);
    }));
  }


  // ---------- learning loop: Questions / Voices / Review ----------
  const SCORES = { questions: 'dash_questions', voices: 'dash_voices', review: 'dash_review' };
  const vscope = () => (store('vscope') === 'live' ? 'live' : 'all');
  const scoreCache = {};
  const pct = (a, b) => (b ? `${Math.round((100 * a) / b)}%` : '—');
  const zf = (v) => (n(v) == null ? '—' : `${n(v) >= 0 ? '+' : ''}${n(v).toFixed(2)}`);
  const sgt = (ts) => (ts ? new Date(ts).toLocaleString('en-GB', { weekday: 'short', day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit', timeZone: 'Asia/Singapore' }) + ' SGT' : '—');
  const ARROW = { UU: '↑↑', U: '↑', N: '↔', D: '↓', DD: '↓↓' };
  const arrowOf = (v) => ({ 2: '↑↑', 1: '↑', 0: '↔', '-1': '↓', '-2': '↓↓' }[String(v)] ?? '');
  const verdictPill = (v) => (v ? `<span class="pill ${v === 'HIT' ? 'open' : v === 'MISS' ? 'missed' : 'closed'}">${esc(v)}</span>` : '<span class="muted">—</span>');
  const statBox = (k, v, s, c = '') => `<div class="stat"><div class="k">${k}</div><div class="v ${c}">${v}</div><div class="s">${s}</div></div>`;
  const points = (difference, count) => Number.isFinite(difference) && count > 0
    ? `${difference > 0 ? '+' : ''}${(100 * difference / count).toFixed(1)} pp` : '—';
  const dateSpan = days => {
    const valid = days.filter(markDay).sort();
    return !valid.length ? 'dates unknown' : valid[0] === valid.at(-1) ? valid[0] : `${valid[0]} – ${valid.at(-1)}`;
  };
  const shiftDay = (day, n) => new Date(Date.parse(day) + n * 86400000).toISOString().slice(0, 10);

  // Voices and Questions were filled by the old Takeaways, which stopped on 22 Dec 2026 (his card, 31 Dec: keep both, marked as
  // paused). The day comes from the data, so the note goes by itself if entries return.
  const pausedSince = (day) => (voiceAge(day) > 3 ? day : null);
  const longDay = (day) => new Date(day + 'T00:00:00Z').toLocaleDateString('en-GB', { day: 'numeric', month: 'long', timeZone: 'UTC' });
  const pausedNote = (day, what) => `<div class="card" role="status" style="margin-bottom:10px"><span class="pill missed">Paused</span> <b>Nothing new since ${longDay(day)}.</b> The old Takeaways process that filled this page stopped that day. ${what}</div>`;

  async function renderScores(tab, force = false) {
    const body = $('#scoresBody');
    if (!still()) body.innerHTML = '<div class="muted">Loading…</div>';
    const my = ++seq, active = () => my === seq && state.tab === tab;
    const key = tab === 'voices' ? `voices:${vscope()}` : tab;
    if (force || !scoreCache[key] || Date.now() - scoreCache[key].at >= refreshAfter) {
      try {
        const data = await rpc(SCORES[tab], tab === 'voices' ? { p_scope: vscope() } : undefined);
        if (!active()) return; // guard the cache as well as the visible panel
        if (!data || typeof data !== 'object' || Array.isArray(data)) throw new Error();
        if (tab === 'voices' && (data.scope || 'all') !== vscope()) throw new Error();
        scoreCache[key] = { at: Date.now(), data };
      } catch {
        if (active()) {
          delete scoreCache[key];
          failedRead('scores', () => renderScores(tab, true));
        }
        return;
      }
    }
    const d = scoreCache[key].data;
    if (tab === 'questions') renderQuestions(d); else if (tab === 'voices') renderVoices(d); else renderReview(d);
  }

  // The RPC grades opening +2 and scheduled resolution −2 independently. Do not
  // call an opening grade early when its window includes the actual resolution.
  function questionPairs(qs, field, today) {
    const eligible = qs.filter(q => ['open', 'awaiting', 'resolved'].includes(q.status));
    const resolved = eligible.filter(q => q.status === 'resolved');
    let hits = 0, no = 0, flat = 0, absent = 0, withheld = 0;
    const dates = [];
    for (const q of resolved) {
      const verdict = q[field];
      if (!markDay(q.closed) || q.closed > today || !['YES', 'NO'].includes(q.outcome)
          || (q.opened && (!markDay(q.opened) || q.opened > q.closed))
          || (q.first_arrow && (!markDay(q.first_arrow) || q.first_arrow > q.closed || (q.opened && q.first_arrow < q.opened)))
          || (field === 'verdict' && !q.printed_verdict && (
            (q.last_move != null && (!markDay(q.last_move) || q.last_move > q.closed))
            || [q.days, q.state_days].some(rows => rows != null && (!Array.isArray(rows)
              || rows.some(x => !markDay(x?.d) || x.d > q.closed || (q.opened && x.d < q.opened))))))) { withheld++; continue; }
      if (field !== 'verdict') {
        const early = field === 'verdict_early', day = early ? q.opened : q.resolves;
        if (!markDay(day) || (q.resolves && !markDay(q.resolves))) { withheld++; continue; }
        const cutoff = shiftDay(day, early ? 2 : -2);
        if (cutoff >= q.closed || (early && q.resolves && cutoff >= q.resolves)
            || (!early && cutoff > shiftDay(q.closed, -2))) { withheld++; continue; }
        if (verdict != null && (!markDay(q.first_arrow) || q.first_arrow > cutoff)) { withheld++; continue; }
      }
      if (verdict == null) { absent++; continue; }
      if (verdict === 'FLAT') { flat++; continue; }
      if (verdict !== 'HIT' && verdict !== 'MISS') { withheld++; continue; }
      dates.push(q.closed);
      if (verdict === 'HIT') hits++;
      if (q.outcome === 'NO') no++;
    }
    return { eligible: eligible.length, resolved: resolved.length, hits, no, flat, absent, withheld, scored: dates.length, dates: dateSpan(dates) };
  }

  function matchedQuestions(qs, model) {
    const readAt = scoreCache.questions?.at || Date.now();
    return `<h2 class="sec" style="margin-top:16px">${esc(SOURCE_NAME[model] || model)} · matched directions</h2>
      <div class="dgrid">${[['Opening +2d', 'verdict_early'], ['≥2d out', 'verdict_lead2'], ['Final', 'verdict']].map(([label, field]) => {
        const x = questionPairs(qs, field, sgtTime(readAt).slice(0, 10));
        return `<div class="card small"><b>${label} · ${points(x.hits - x.no, x.scored)}</b>${x.scored < 10 ? ' · sparse' : ''}
          <div>Calls ${x.hits}/${x.scored} (${pct(x.hits, x.scored)}) · always-NO ${x.no}/${x.scored} (${pct(x.no, x.scored)})</div>
          <div>${x.eligible} eligible · ${x.resolved} resolved · ${x.scored} scored (${pct(x.scored, x.resolved)} of resolved)</div>
          <div>${x.flat} flat · ${x.absent} no lean · ${x.withheld} withheld</div>
          <div class="muted">Paired closes ${x.dates}</div></div>`;
      }).join('')}</div>
      <p class="note">Read ${sgtTime(readAt)}. Eligible excludes retired questions. Only dated YES/NO outcomes with a directional verdict enter both rates. Unverified outcomes, dates and early windows reaching the close are withheld. Sparse below 10 pairs.</p>`;
  }

  // Questions: the odds engine's yes/no questions, scored three ways — as printed (sign of all arrows),
  // on arrows written at least two days before the resolve date (late arrows often just watch the
  // outcome arrive), and against an "always NO" baseline (most level questions resolve NO).
  function renderQuestions(d) {
    const qs = (d.questions || []).filter((q) => q.model === state.model);
    const res = qs.filter((q) => q.status === 'resolved' && q.outcome);
    const cnt = (arr, v, f = 'verdict') => arr.filter((q) => q[f] === v).length;
    const hit = cnt(res, 'HIT'), miss = cnt(res, 'MISS'), flat = cnt(res, 'FLAT');
    const noBase = res.filter((q) => q.outcome === 'NO').length;
    const lead = res.filter((q) => q.verdict_lead2);
    const early = questionPairs(qs, 'verdict_lead2', sgtTime(scoreCache.questions?.at || Date.now()).slice(0, 10));
    const lh = cnt(lead, 'HIT', 'verdict_lead2'), lm = cnt(lead, 'MISS', 'verdict_lead2');
    const arrowsAll = res.reduce((a, q) => a + (q.arrows_all || 0), 0), arrowsLate = res.reduce((a, q) => a + (q.arrows_late || 0), 0);
    const am = res.filter((q) => q.against_market), amh = am.filter((q) => q.verdict === 'HIT').length;
    const sc = d.scorecards?.[state.model];
    const read = res.length < 10 ? 'Too few resolved questions to read yet.'
      : `The arrows called ${hit} of ${res.length}; always saying NO would have called ${noBase}. On arrows written at least two days before resolution: ${lh} hit, ${lm} miss of ${lead.length} with an early lean.`;
    const open = qs.filter((q) => q.status === 'open' || q.status === 'awaiting').sort((a, b) => String(a.resolves).localeCompare(String(b.resolves)));
    const done = qs.filter((q) => q.status !== 'open' && q.status !== 'awaiting').sort((a, b) => String(b.closed || '').localeCompare(String(a.closed || '')));
    const paused = pausedSince(qs.flatMap((q) => [q.last_move, q.opened, q.closed]).filter(markDay).sort().at(-1));
    const today = sgtToday(), over = (q) => paused && markDay(q.resolves) && q.resolves < today;
    const past = open.filter(over).length;
    const qrow = (q, resolved) => {
      const id = `q-${q.model}-${q.qid}`; const isOpen = state.open.has(id);
      return `<tr class="click" data-id="${id}">
        <td class="mono">${esc(q.qid)}</td>
        <td>${esc(q.question || '')}<div class="muted small">${esc(q.bucket || '')}${q.rule ? ' · rule: ' + esc(q.rule).slice(0, 160) : ''}</div></td>
        <td class="num">${esc(q.resolves || '—')}${!resolved && over(q) ? '<div class="muted small">date passed, outcome not entered</div>' : ''}</td>
        <td class="num ${cls(q.net_total)}">${q.net_total == null ? '—' : (q.net_total > 0 ? '+' : '') + q.net_total}</td>
        ${resolved ? `<td>${q.status === 'resolved' ? `<b>${esc(q.outcome || '')}</b>` : `<span class="muted">${esc(q.status)}</span>`}</td><td>${verdictPill(q.verdict)}</td><td>${verdictPill(q.verdict_lead2)}</td>`
                   : `<td class="small">${esc(q.last_implied || 'n/a')}</td><td class="num">${esc(q.last_move || q.first_arrow || '—')}</td>`}
      </tr>${isOpen ? `<tr class="detail"><td colspan="7">${questionDetail(q)}</td></tr>` : ''}`;
    };
    const ev = (d.evidence || []).filter((e) => e.n >= 2);
    $('#scoresBody').innerHTML = `
      ${paused ? pausedNote(paused, `Odds and arrows below are as of then${past ? `, and ${past} of the ${open.length} open questions have passed their date without an outcome entered` : ''}.`) : ''}
      <div class="analytics">
        ${statBox('Resolved', res.length, `${hit} hit · ${miss} miss · ${flat} flat`)}
        ${statBox('Hit rate · all outcomes', pct(hit, res.length), `always-NO baseline ${pct(noBase, res.length)}`)}
        ${statBox('Early lean (≥2 days out)', lead.length ? pct(lh, lead.length) : '—', `${lh} hit · ${lm} miss of ${lead.length} incl flats · matched vs always-NO ${points(early.hits - early.no, early.scored)} (n=${early.scored})`)}
        ${statBox('Arrows in the last 2 days', pct(arrowsLate, arrowsAll), 'share of all arrows on resolved questions')}
        ${statBox('Against the market', am.length ? `${amh}/${am.length}` : '0', 'calls leaning away from the implied odds')}
        ${statBox('Open', open.length, sc ? `routine scorecard: ${sc.hit}/${sc.resolved} hit` : '')}
      </div>
      <p class="note">${esc(read)} Every arrow is the routine's own, lifted from the digests and the brief-state file; nothing is re-judged here.</p>
      ${matchedQuestions(qs, state.model)}
      <h2 class="sec" style="margin-top:16px">${paused ? `Open when the page stopped, ${longDay(paused)}` : 'Open questions'}</h2>
      <div class="tablewrap"><table class="grid"><thead><tr><th>Q</th><th>Question</th><th>Resolves</th><th>Net</th><th>Last implied</th><th>Last arrow</th></tr></thead>
        <tbody>${open.map((q) => qrow(q, false)).join('') || '<tr><td colspan="6" class="muted">none</td></tr>'}</tbody></table></div>
      <h2 class="sec" style="margin-top:18px">Resolved and retired</h2>
      <div class="tablewrap"><table class="grid"><thead><tr><th>Q</th><th>Question</th><th>Resolves</th><th>Net</th><th>Outcome</th><th title="sign of all arrows vs the outcome">Verdict</th><th title="sign of arrows written at least two days before the resolve date">Early</th></tr></thead>
        <tbody>${done.map((q) => qrow(q, true)).join('') || '<tr><td colspan="7" class="muted">none</td></tr>'}</tbody></table></div>
      <h2 class="sec" style="margin-top:18px">Which evidence was right (both models, resolved questions)</h2>
      <div class="tablewrap"><table class="grid"><thead><tr><th>Type</th><th>Access</th><th>Arrows</th><th>Right</th><th title="excluding arrows written in the last two days before resolution">Right, ≥2 days out</th></tr></thead>
        <tbody>${ev.map((e) => `<tr><td>${esc(e.type)}</td><td>${esc(e.access)}</td><td class="num">${e.n}</td><td class="num">${pct(e.correct, e.n)}</td><td class="num">${e.n_early ? `${pct(e.correct_early, e.n_early)} <span class="muted">(${e.n_early})</span>` : '—'}</td></tr>`).join('') || '<tr><td colspan="5" class="muted">no resolved arrows yet</td></tr>'}</tbody></table></div>
      <h2 class="sec" style="margin-top:18px">New-scenario themes printed (red blocks)</h2>
      <div class="tablewrap"><table class="grid"><thead><tr><th>T</th><th>Theme</th><th>First</th><th>Last</th><th>Printed</th><th>Indep. sources</th></tr></thead>
        <tbody>${(d.themes || []).filter((t) => t.model === state.model).map((t) => `<tr><td class="mono">${esc(t.tid)}</td><td>${esc(t.label || '')}${t.becomes_if ? `<div class="muted small">becomes a question if: ${esc(t.becomes_if)}</div>` : ''}</td><td class="num">${esc(t.first)}</td><td class="num">${esc(t.last)}</td><td class="num">${t.printed}</td><td class="num">${t.indep ?? '—'}</td></tr>`).join('') || '<tr><td colspan="6" class="muted">none</td></tr>'}</tbody></table></div>`;
    bindScoreRows(d);
  }

  function questionDetail(q) {
    const days = (q.days || []).slice().reverse().map((x) => `<tr><td class="mono">${esc(x.d)}</td><td class="num"><b>${ARROW[x.net] || esc(x.net || '')}</b></td>
      <td class="small">${esc(x.implied || '')}</td>
      <td class="small">${(x.evidence || []).map((e) => `<div>${e.echo ? '<span class="muted">echo</span>' : `<b>${arrowOf(e.val)}</b>`} ${esc(e.text)} ${e.type ? `<span class="muted">(${esc(e.type)}${e.access ? ' · ' + esc(e.access) : ''})</span>` : ''} ${(e.links || []).slice(0, 2).map((l, i) => `<a href="${esc(l)}" target="_blank" rel="noopener">link${i ? i + 1 : ''}</a>`).join(' ')}</div>`).join('')}${x.priced ? `<div class="muted">priced: ${esc(x.priced)}</div>` : ''}</td></tr>`).join('');
    const early = (q.state_days || []).map((x) => `${esc(x.d)} ${arrowOf(x.net_val)}`).join(' · ');
    return `<div class="kv" style="margin-bottom:8px">
        <div>Opened</div><div>${esc(q.opened || '—')}</div>
        <div>Rule</div><div>${esc(q.rule || '—')}</div>
        <div>Implied</div><div>${esc(q.open_implied || 'n/a')} at open → ${esc(q.last_implied || 'n/a')} last</div>
        ${q.outcome ? `<div>Outcome</div><div>${esc(q.outcome)} — ${esc(q.outcome_source || '')}</div>` : ''}
        ${q.retired_why ? `<div>Retired</div><div>${esc(q.retired_why)}</div>` : ''}
        <div>Arrows</div><div>net ${q.net_total ?? '—'} · ${q.arrows_late || 0} of ${q.arrows_all || 0} in the last 2 days${early ? ` · from the brief-state file: ${early}` : ''}</div>
      </div>
      ${days ? `<table class="grid"><thead><tr><th>Day</th><th>Net</th><th>Implied</th><th>Evidence</th></tr></thead><tbody>${days}</tbody></table>` : '<div class="muted small">No tagged days in the ingested digests.</div>'}`;
  }

  // Same independent clusters as the scorer (007, series_meta). Directions
  // stay in the quoted market's convention, including VIX and yields.
  const marketGroups = new Map(Object.entries({
    OIL: 'CM_BRENT.CLOSE CM_DUBAI.CLOSE CM_WTI.CLOSE', PM: 'CM_GOLD.CLOSE CM_SILVER.CLOSE',
    CNEQ: 'EQ_CSI300.CLOSE EQ_HSI.CLOSE', JPEQ: 'EQ_N225.CLOSE EQ_TOPIX.CLOSE',
    USEQ: 'EQ_NDX.CLOSE EQ_SPX.CLOSE EQ_SPX.SOX EQ_SPX.VIX', CNH: 'FX_USDCNH.CLOSE FX_USDCNH.USDCNY',
    ACGB: 'RT_ACGB10.CLOSE RT_ACGB3.CLOSE', BUND: 'RT_BUND10.CLOSE RT_BUND2.CLOSE',
    CAN: 'RT_CAN10.CLOSE RT_CAN2.CLOSE', GILT: 'RT_GILT10.CLOSE RT_GILT2.CLOSE',
    JGB: 'RT_JGB10.CLOSE RT_JGB2.CLOSE RT_JGB30.CLOSE', KTB: 'RT_KTB10.CLOSE RT_KTB3.CLOSE',
    SWED: 'RT_SWED10.CLOSE RT_SWED2.CLOSE',
    UST: 'RT_UST10.CLOSE RT_UST10.REAL10 RT_UST2.CLOSE RT_UST2.FF_STRIP RT_UST30.CLOSE RT_UST5.CLOSE',
  }).flatMap(([group, list]) => list.split(' ').map(id => [id, group])));
  const marketWeek = x => [marketGroups.get(x.series) || x.series,
    shiftDay(x.ref_d, -((new Date(x.ref_d).getUTCDay() + 6) % 7))].join('|');
  const rankFloor = 30;
  const voiceAge = date => markDay(date) ? (Date.parse(sgtToday()) - Date.parse(date)) / 86400000 : NaN;
  function latestWeekday() {
    // FX roll at 17:00 New York. No holiday assumptions for this mixed universe.
    let d = new Date(sessionTime(Date.now(), true) - 86400000);
    while ([0, 6].includes(d.getUTCDay())) d = new Date(+d - 86400000);
    return d.toISOString().slice(0, 10);
  }
  const completeTrend = v => Number.isInteger(v.n10) && v.n10 > 0 && v.n10 === v.trend_n10
    && [v.hit10, v.trend_hit10, v.clusters10].every(n => Number.isInteger(n) && n >= 0 && n <= v.n10);
  // A flat trend and an agreeing trend both have contrarian=false. Even if
  // some identities are lost, all aligned pairs contribute zero advantage.
  // The opposing calls therefore recover the exact aggregate 10-day difference
  // when none rounds to zero. Bound the cluster count if membership is ambiguous.
  function aggregatePairs(ten, v) {
    const opposed = ten.filter(x => x.contrarian === true);
    const candidates = ten.filter(x => typeof x.contrarian === 'boolean');
    const matched = v.trend_n10, trend = v.trend_hit10;
    const aligned = matched - opposed.length;
    if (!matched || candidates.length === matched || opposed.some(x => x.z10 === 0)) return null;
    const won = opposed.filter(x => x.z10 > 0).length;
    const agreeingHits = trend - (opposed.length - won), hits = won + agreeingHits;
    if (aligned < 0 || agreeingHits < 0 || agreeingHits > aligned || hits > v.hit10 || v.hit10 - hits > ten.length - matched
        || (v.contra_hit != null && won !== v.contra_hit)) return null;
    const weeks = new Set(candidates.map(marketWeek)).size, fixed = new Set(opposed.map(marketWeek)).size;
    const min = Math.max(1, fixed, weeks - (candidates.length - matched)), max = Math.min(weeks, fixed + aligned);
    return { hits, trend, count: ten.length, matched, clusters: min, max,
      dates: dateSpan(candidates.map(x => x.ref_d)), stale: candidates.filter(x => x.stale).length };
  }
  // A non-flat trend is common to a series and stance date. In a mixed
  // aligned/flat cohort, the hit count may exhaust one sign of the aligned
  // set. Count rounded zeros on both sides as possibilities, never as proof.
  function alignedCalls(ten, all, v) {
    const key = x => JSON.stringify([x.series, x.d, x.ref_d]);
    const opposite = new Map(), known = new Set();
    for (const x of new Set([...ten, ...all])) if (x.contrarian === true) {
      if (opposite.has(key(x)) && opposite.get(key(x)) !== x.dir) return null;
      opposite.set(key(x), x.dir);
    }
    for (const x of new Set([...ten, ...all])) if (x.contrarian !== true && opposite.has(key(x))) {
      if (x.contrarian !== false || x.dir !== -opposite.get(key(x))) return null;
      known.add(x);
    }
    const against = ten.filter(x => x.contrarian === true), maybe = ten.filter(x => x.contrarian === false);
    const aligned = v.trend_n10 - against.length;
    const won = against.filter(x => x.z10 > 0).length, lost = against.filter(x => x.z10 < 0).length;
    if (v.contra_hit != null && (!Number.isInteger(v.contra_hit) || v.contra_hit < won
        || v.contra_hit > against.length - lost)) return null;
    const minWins = Math.max(0, v.trend_hit10 - (against.length - (v.contra_hit ?? won)));
    const maxWins = Math.min(aligned, v.trend_hit10 - lost);
    if (minWins > maxWins) return null;
    for (const [sign, required] of [[1, minWins], [-1, aligned - maxWins]]) {
      const pool = maybe.filter(x => sign * x.z10 >= 0);
      if (pool.length < required) return null;
      if (pool.length === required) for (const x of pool) known.add(x);
    }
    if (maybe.length === aligned) for (const x of maybe) known.add(x);
    const fixed = maybe.filter(x => known.has(x));
    if (fixed.length > aligned || fixed.filter(x => x.z10 > 0).length > maxWins
        || fixed.filter(x => x.z10 < 0).length > aligned - minWins) return null;
    return known;
  }
  function voicePairs(calls, leader, scope, lastBar, h) {
    const graded = horizon => calls.filter(x => x.tier === 'market' && x['counted' + horizon] === true
      && !x.cond && !x.conflicted && (scope !== 'live' || x.retro === false) && Number.isFinite(x['z' + horizon]));
    const ten = graded(10), all = h === 10 ? ten : graded(h);
    const count = leader['n' + h], clusterCount = leader['clusters' + h];
    const valid = (rows, horizon, clusters) => !rows.some(x => !x.series || ![-1, 1].includes(x.dir)
        || !markDay(x.d) || !markDay(x.ref_d) || x.d >= x.ref_d || x.ref_d > shiftDay(x.d, 14)
        || x.ref_d > shiftDay(lastBar, -horizon) || x.short_hist || (x.elapsed != null && x.elapsed < horizon))
      && new Set(rows.map(marketWeek)).size === clusters
      && new Set(rows.map(x => JSON.stringify([x.series, x.d, x.dir]))).size === rows.length;
    if (!markDay(lastBar) || lastBar > sgtToday() || count !== all.length || !valid(all, h, clusterCount)
        || (h !== 10 && !valid(ten, 10, leader.clusters10))) return null;
    const possible = ten.filter(x => typeof x.contrarian === 'boolean').length;
    const opposed = ten.filter(x => x.contrarian === true).length;
    if (ten.length !== leader.n10 || leader.trend_n10 > possible || opposed > leader.trend_n10
        || (leader.contra_n != null && opposed !== leader.contra_n)
        || ![leader.trend_n10, leader.trend_hit10, leader.hit10].every(v => Number.isInteger(v) && v >= 0 && v <= ten.length)
        || leader.trend_hit10 > leader.trend_n10) return null;
    const certain = possible === leader.trend_n10;
    const known = alignedCalls(ten, all, leader);
    if (!known || ten.filter(x => x.z10 > 0).length > leader.hit10
        || ten.filter(x => x.z10 >= 0).length < leader.hit10) return null;
    // Only assign rounded results when the exact count exhausts a group.
    // A non-positive opposing call could be exactly flat or a trend win.
    const called = all.filter(x => x['z' + h] > 0).length;
    const zeros = all.filter(x => x['z' + h] === 0).length;
    const official = leader['hit' + h];
    if (official != null && (!Number.isInteger(official) || called > official || called + zeros < official)) return null;
    const roundedHits = official === called + zeros, roundedMisses = official === called;
    const won = x => x['z' + h] > 0 || (x['z' + h] === 0 && roundedHits);
    const passiveHit = x => x.contrarian ? x['z' + h] < 0 : won(x);
    const full = h === 10 && certain && completeTrend(leader);
    const identified = all.filter(x => (x.contrarian === true || known.has(x))
      && (x['z' + h] !== 0 || roundedHits || (!x.contrarian && roundedMisses)));
    // The combined view uses its own episode clocks. Split identifiable calls
    // by original logging status without assigning rounded or anonymous hits.
    const origins = scope !== 'all' ? [] : [false, true].map(retro => {
      const rows = identified.filter(x => x.retro === retro);
      return { retro, n: all.filter(x => x.retro === retro).length, paired: rows.length,
        hits: rows.filter(won).length, trend: rows.filter(passiveHit).length,
        clusters: new Set(rows.map(marketWeek)).size, dates: dateSpan(rows.map(x => x.ref_d)) };
    }).filter(x => x.n);
    const pairs = full ? all : identified;
    const hits = full ? leader.hit10 : pairs.filter(won).length;
    const trend = full ? leader.trend_hit10 : pairs.filter(passiveHit).length;
    if (h === 10) {
      const passive = pairs.filter(x => (x.contrarian ? -1 : 1) * x.z10 > 0).length;
      if (pairs.length > leader.trend_n10
          || passive > leader.trend_hit10 || passive + zeros + leader.trend_n10 - pairs.length < leader.trend_hit10) return null;
      if (pairs.length < leader.trend_n10) {
        const aggregate = aggregatePairs(ten, leader);
        if (aggregate) return { ...aggregate, origins };
      }
    }
    if (![hits, trend].every(v => Number.isInteger(v) && v >= 0 && v <= pairs.length)) return null;
    return { hits, trend, count, origins, matched: pairs.length, clusters: new Set(pairs.map(marketWeek)).size,
      dates: dateSpan(pairs.map(x => x.ref_d)), stale: pairs.filter(x => x.stale).length };
  }
  function pairedVoice(calls, leader, scope, lastBar) {
    return `<div class="small" style="max-width:min(640px,calc(100vw - 70px))">
      <b>Paired with prior trend · ${scope === 'live' ? 'logged live' : 'all, including backfills'}</b>
      ${[10, 42].map(h => {
        const x = voicePairs(calls, leader, scope, lastBar, h);
        if (!x) return `<p>${h} sessions · dates or counts unverified, comparison withheld</p>`;
        const origins = x.origins.some(o => o.retro) ? x.origins.map(o =>
          `<br>${o.retro ? 'Reconstructed' : 'Logged live'} · ${o.paired ? `${points(o.hits - o.trend, o.paired)} · speaker ${o.hits}/${o.paired} vs trend ${o.trend}/${o.paired} · ${o.clusters} market-weeks · ${o.dates}` : '0 paired'} · ${o.n - o.paired} unmatched`).join('') : '';
        if (!x.matched) return `<p>${h} sessions · 0 paired · ${x.count} unmatched · no identifiable comparison${origins}</p>`;
        return `<p><b>${h} sessions · ${points(x.hits - x.trend, x.matched)}</b>
          · speaker ${x.hits}/${x.matched} (${pct(x.hits, x.matched)}) · trend ${x.trend}/${x.matched} (${pct(x.trend, x.matched)})
          · ${x.count - x.matched} unmatched of ${x.count} · ${x.clusters}${x.max > x.clusters ? '–' + x.max : ''} paired market-weeks${x.clusters < rankFloor ? ' · sparse, unranked' : ''}
          <br>${x.max ? 'Aggregate only · possible' : 'Reference'} closes ${x.dates} · prices through ${lastBar}${x.stale ? ` · ${x.stale} ${x.max ? 'possible calls' : 'pairs'} on now-stale feeds` : ''}${origins}</p>`;
      }).join('')}
      <p class="muted">Same series, call date and horizon. Opposite trends are explicit. Aligned pairs have identical results, so opposing calls can identify the full 10-session difference even when some aligned dates are unknown. Market-weeks then show bounds. Other ambiguous directions or rounding stay unmatched. Partial samples can overrepresent contrarian views.</p>
      ${scope === 'all' ? '<p class="muted">Origin splits use identifiable pairs in the combined sample. The logged-live filter rebuilds episodes on live entries alone.</p>' : ''}
    </div>`;
  }

  // Voices: each speaker's own directional views, mapped to one market (or to a group of markets that are the
  // same bet) and graded 10 and 42 sessions after the view as z = move / (daily vol x sqrt(sessions)). Market
  // calls (conviction 2-3) are ranked; forecasts (a central-bank action scored on the 2y yield, or a move implied
  // by a mechanism) are shown apart. Conditional and two-sided views are kept for reference but never graded or
  // counted. Ranking and the minimum-sample filter use independent clusters (market group x week), not raw n.
  function renderVoices(d) {
    const c = d.coverage || {};
    const minN = Number(store('vmin') || 3);
    const scope = d.scope === 'live' ? 'live' : 'all';
    const age = voiceAge(c.last_bar);
    const fresh = age >= 0 && c.last_bar >= latestWeekday();
    const ranked = v => v.clusters10 >= rankFloor && completeTrend(v) && fresh;
    // the 2-week hit rate shrunk toward 50%, weighted by independent clusters rather than by graded calls
    const rows = (d.leaders || []).map((v) => ({ ...v, shr10: v.clusters10 ? ((v.hit10 * v.clusters10) / v.n10 + 5) / (v.clusters10 + 10) : null }))
      .filter((v) => (v.clusters10 || 0) >= minN || (minN === 0 && (v.calls > 0 || v.f_n10 > 0)))
      .sort((a, b) => Number(ranked(b)) - Number(ranked(a))
        || (ranked(a) && b.shr10 - a.shr10) || String(a.name).localeCompare(String(b.name)));
    const vrow = (v) => {
      const id = `v-${v.voice}`; const isOpen = state.open.has(id);
      return `<tr class="click" data-id="${esc(id)}" data-voice="${esc(v.voice)}">
        <td><b>${esc(v.name)}</b><div class="muted small">${esc(v.affiliation || '')}${v.retro ? ` · ${v.retro} backfilled call${v.retro === 1 ? '' : 's'}` : ''}${ranked(v) ? '' : ' · unranked'}</div></td>
        <td class="num">${v.calls}${v.ungradable ? ` <span class="muted small" title="short price history: the market cannot be scaled yet">(${v.ungradable} n/a)</span>` : ''}</td>
        <td class="num">${v.n10}${v.n10 ? ` <span class="muted small" title="independent clusters: distinct market group and week">(${v.clusters10})</span>` : ''}</td>
        <td class="num">${pct(v.hit10, v.n10)}</td><td class="num"><b>${v.shr10 == null ? '—' : Math.round(v.shr10 * 100) + '%'}</b></td>
        <td class="num ${cls(v.avg_z10)}">${zf(v.avg_z10)}</td><td class="num">${pct(v.trend_hit10, v.trend_n10)} · n=${esc(v.trend_n10 ?? '—')}
          <div class="muted small">${completeTrend(v) && age >= 0
            ? `paired Δ ${points(v.hit10 - v.trend_hit10, v.n10)}` : 'see pairs'}</div></td>
        <td class="num">${v.n42}${v.n42 ? ` <span class="muted small" title="independent clusters: distinct market group and week">(${v.clusters42})</span>` : ''}</td>
        <td class="num">${pct(v.hit42, v.n42)}</td><td class="num ${cls(v.avg_z42)}">${zf(v.avg_z42)}</td>
        <td class="num">${v.contra_n ? `${v.contra_hit}/${v.contra_n}` : '—'}</td>
        <td class="num">${v.f_n10 ? `${v.f_hit10}/${v.f_n10}` : '—'}</td>
        <td class="num ${cls(v.live_z)}">${v.live ? `${v.live} · ${zf(v.live_z)}` : '—'}</td>
      </tr>${isOpen ? `<tr class="detail"><td colspan="13" id="vd-${esc(v.voice)}"><span class="muted">Loading…</span></td></tr>` : ''}`;
    };
    const crowd = (d.crowd || []).filter((x) => x.voices30 > 0);
    const paused = pausedSince(d.last_entry);
    const spark = (path) => {
      if (!path || !path.length) return '';
      const w = 90, h = 22, vals = path.map((p) => p[1] - p[2]), mx = Math.max(1, ...vals.map(Math.abs));
      const pts = vals.map((v, i) => `${((i / Math.max(1, vals.length - 1)) * w).toFixed(1)},${(h / 2 - (v / mx) * (h / 2 - 2)).toFixed(1)}`).join(' ');
      return `<svg width="${w}" height="${h}" viewBox="0 0 ${w} ${h}"><title>net up minus down, last 30 days · scale ±${mx}</title><line x1="0" y1="${h / 2}" x2="${w}" y2="${h / 2}" stroke="currentColor" opacity=".2"/><polyline points="${pts}" fill="none" stroke="currentColor" stroke-width="1.4"/></svg><span class="muted small"> ±${mx}</span>`;
    };
    const side = (x) => (x.bulls > x.bears ? `${x.bulls} ${esc(x.up_lbl || 'up')} v ${x.bears}` : `${x.bears} ${esc(x.dn_lbl || 'down')} v ${x.bulls}`);
    // a percentile needs a share (20+ active voices that week) and then 60 days of shares
    const pctCell = (x) => (x.voices === 0 || x.share == null
      ? `<span class="muted small" title="${x.voices === 0 ? 'no voices this week' : 'fewer than 20 voices active this week'}">—</span>`
      : x.pct == null ? '<span class="muted small">history &lt; 60d</span>' : Math.round(x.pct * 100));
    const flags = d.flags || [];
    const done = flags.filter((x) => x.fwd10_z != null);
    const paid = done.filter((x) => x.fwd10_z > 0).length;
    const few = (c.clusters10 ?? 0) < rankFloor;
    const regime = c.graded10 ? `Market calls were right ${pct(Math.round(c.hit10 * c.graded10), c.graded10)} of the time at 2 weeks (${c.graded10} graded, ${c.clusters10 ?? 0} independent market-weeks); the prior 20-session trend on ${c.trend_n10 ?? '—'} directional benchmarks was right ${c.trend_hit10 == null ? '—' : Math.round(c.trend_hit10 * 100) + '%'}${few ? ' — too few independent market-weeks yet to tell skill from trend' : ''}. Forecasts, ranked nowhere: ${c.f_graded10 ? `${Math.round(c.f_hit10 * 100)}% of ${c.f_graded10}` : 'none graded yet'}.` : 'No market call has reached its 2-week grade yet.';
    const ids = (a) => a.map((s) => String(s).replace(/\.CLOSE$/, '')).join(', ');
    const feeds = [(c.stale || []).length ? `stale feed: ${ids(c.stale)}` : '', (c.short_hist || []).length ? `short price history: ${ids(c.short_hist)}` : ''].filter(Boolean).join(' · ');
    $('#scoresBody').innerHTML = `
      ${paused ? pausedNote(paused, 'The counts below are the last real ones, not today\'s. Only the grades of earlier calls still move, with prices.') : ''}
      <div class="analytics">
        ${statBox('Views read', `${c.classified ?? 0}/${c.entries ?? 0}`, `${c.with_calls ?? 0} hold a market view`)}
        ${statBox('Market calls', c.episodes ?? 0, `from ${c.market ?? 0} priced market mentions · ${c.f_episodes ?? 0} forecasts kept apart${c.ungradable ? ` · ${c.ungradable} n/a: short price history` : ''}`)}
        ${statBox('Graded at 2 weeks', c.graded10 ?? 0, `10 sessions after the view · ${c.clusters10 ?? 0} independent market-weeks`)}
        ${statBox('Graded at 2 months', c.graded42 ?? 0, '42 sessions after the view')}
        ${statBox('Prices to', esc(c.last_bar || '—'), (fresh ? '' : age > 0 ? `stale by ${age} days · ` : 'clock unverified · ') + (feeds ? esc(feeds) : 'msd daily closes'))}
      </div>
      <p class="note"><b>${esc(regime)}</b></p>
      <p class="note">A call is the speaker's own directional view on one market, or on a group of markets that are the same bet (yields along one curve with the Fed-funds strip; one market's equity indices, with the VIX counted the other way; the oil benchmarks; gold with silver; offshore with onshore yuan): restating it on any of them continues the same call. A call is graded at 2 weeks when it is first seen, when its direction changes, and again only once 15 days have passed since its last 2-week grade in that direction; at 2 months the same way, once 60 days have passed. A day that holds both directions inside a group (a curve or relative-value view) keeps those clocks: a direction the speaker also held the time before continues its call, and a direction they did not hold starts one. Days/weeks views are graded at 2 weeks only, months/long views at 2 months only, unstated views at both, and one view on several markets of a group the same day counts once, on a market that has a price and enough history when one does. z = move ÷ (daily vol × √sessions) from the first close after the view: |z| ≈ 1 is a one-sigma move over that horizon; a market with fewer than 20 daily moves before the view cannot be scaled yet (n/a). "Trend" = how often following the market's prior 20-session trend (up to the day before the view) would have been right where a non-flat trend exists. Expand a voice to compare matched calls at both horizons. Only complete 2-week comparisons with at least ${rankFloor} independent market-weeks rank by shrunk hit rate. Others follow alphabetically. Forecasts (conviction 1: a central-bank action scored on the 2y yield, or a move implied by a stated mechanism), conditional views (${c.conditional ?? 0}) and two-sided views, both directions on one market the same day on overlapping horizons (${c.conflicted ?? 0}), are not ranked${c.unrated ? `; nor are ${c.unrated} views with no conviction recorded` : ''}.</p>
      <div class="toolbar" style="margin-top:12px"><h2 class="sec" style="margin:0">Scoreboard — market calls</h2>
        <div class="seg" id="vminSeg" title="minimum independent clusters graded at 2 weeks">${[0, 3, 5, 10].map((k) => `<button data-k="${k}" class="${k === minN ? 'active' : ''}">${k ? `${k}+ clusters` : 'all'}</button>`).join('')}</div>
        <div class="seg" id="vscopeSeg"><button data-s="all" class="${scope === 'all' ? 'active' : ''}" title="every entry">all entries</button><button data-s="live" class="${scope === 'live' ? 'active' : ''}" title="only entries from 16 Sep 2026 on that were logged within 3 days of the view (entries carried over in the 28 Sep migration count as live): ${c.retro ?? 0} backfilled mentions from ${c.retro_entries ?? 0} entries left out of every figure except attention">logged live</button></div></div>
      <div class="tablewrap"><table class="grid"><thead><tr>
        <th>Voice</th><th title="market calls: a view counts again only on a change of direction or 15+ days after it was last counted">Calls</th><th title="graded at 2 weeks (independent clusters: distinct market group and week)">2w n</th><th>2w hit</th><th title="hit rate shrunk toward 50% by the independent clusters k: (hit rate × k + 5) / (k + 10)">2w shrunk</th><th title="average z at 2 weeks, in 10-session sigmas">2w avg z</th><th title="2-week grades with a non-flat trend. Expand a voice for matched comparisons.">Trend</th>
        <th title="graded at 2 months (independent clusters)">2m n</th><th>2m hit</th><th title="average z at 2 months, in 42-session sigmas">2m avg z</th><th title="calls against the prior trend: hits / graded">Contrarian</th><th title="conviction-1 forecasts graded at 2 weeks: right / graded (not ranked)">Forecasts</th><th title="2-week calls still inside their first 10 sessions: count · z so far">Live</th>
      </tr></thead><tbody>${rows.map(vrow).join('') || `<tr><td colspan="13" class="muted">No voice has ${minN} independent graded market calls yet. Grades accrue as views reach 10 and 42 sessions; the live ledger began on 16 Sep 2026.</td></tr>`}</tbody></table></div>
      <h2 class="sec" style="margin-top:18px">Crowding — distinct voices per market, ${paused ? `7 days to ${longDay(paused)}` : 'last 7 days'}</h2>
      <p class="note">Market calls only, ${scope === 'live' ? 'from entries logged live' : 'from every entry'}. Each voice counts once per market, on its latest view inside the window; a latest day that holds both directions (two-sided, or a short-horizon and a long-horizon view that disagree) counts on neither side. Up/Down is the direction of the quoted number: for yields Up means higher yields (bond-bearish); for USDJPY Up means a stronger dollar. Majority share is the larger side's share of the voices: a crowd of 5+ voices with a majority share of 80%+ is ONE-SIDED, whatever its history. Share is this market's share of all voices active that week (it needs 20+ of them); EXTREME is a one-sided crowd whose share is in the top decile of this market's own trailing year, which needs 60 days with a share.</p>
      <div class="tablewrap"><table class="grid"><thead><tr><th>Market</th><th>Up</th><th>Down</th><th>Voices 7d</th><th>Voices 30d</th><th title="share of voices on the larger side">Majority share</th><th title="this market's share of all voices active this week (20+ needed)">Share</th><th title="percentile of the share against this market's own past year (needs 60 days with a share)">Participation pct</th><th>Net, 30d</th><th></th></tr></thead>
        <tbody>${crowd.map((x) => `<tr><td>${esc(x.name || x.series)}<div class="muted small mono">${esc(x.series)}</div></td><td class="num">${x.bulls} <span class="muted small">${esc(x.up_lbl || 'up')}</span></td><td class="num">${x.bears} <span class="muted small">${esc(x.dn_lbl || 'down')}</span></td><td class="num">${x.voices}</td><td class="num">${x.voices30}</td><td class="num">${x.one_sided == null ? '—' : Math.round(x.one_sided * 100) + '%'}</td><td class="num">${x.share == null ? '—' : Math.round(x.share * 100) + '%'}</td><td class="num">${pctCell(x)}</td><td>${spark(x.path)}</td><td>${x.extreme ? '<span class="pill missed">EXTREME</span>' : x.one_sided_flag ? '<span class="pill closed">ONE-SIDED</span>' : ''}</td></tr>`).join('') || '<tr><td colspan="10" class="muted">No market calls yet.</td></tr>'}</tbody></table></div>
      <h2 class="sec" style="margin-top:18px">One-sided crowds and what followed</h2>
      <p class="note">${done.length ? `After ${done.length} one-sided episode${done.length === 1 ? '' : 's'} with 10 sessions of prices since, the crowd was paid ${paid} time${paid === 1 ? '' : 's'} (average ${zf(avg(done, (x) => n(x.fwd10_z)))} in 10-session sigmas, in the crowd's direction).` : 'No one-sided episode has 10 sessions of prices after it yet.'} An episode starts on the first one-sided day after 14 days without one in the same direction.</p>
      <div class="tablewrap"><table class="grid"><thead><tr><th>Day</th><th>Market</th><th>Crowd</th><th title="top-decile participation against the market's own history">Extreme</th><th title="next 10 sessions, in the crowd's direction, in 10-session sigmas">Next 10 sessions</th></tr></thead>
        <tbody>${flags.map((x) => `<tr><td class="mono">${esc(x.d)}</td><td>${esc(x.name || x.series)}</td><td>${side(x)}</td><td>${x.extreme ? '<span class="pill missed">yes</span>' : x.share == null ? '<span class="muted small" title="fewer than 20 voices active that week">n/a (&lt;20 voices)</span>' : x.pct == null ? '<span class="muted small">history &lt; 60d</span>' : 'no'}</td><td class="num ${cls(x.fwd10_z)}">${x.fwd10_z != null ? zf(x.fwd10_z) + (x.fwd10_z > 0 ? ' paid' : ' washed') : x.fwd_na ? '<span class="muted" title="too little price history to scale the move">n/a</span>' : 'pending'}</td></tr>`).join('') || '<tr><td colspan="5" class="muted">none yet</td></tr>'}</tbody></table></div>
      <h2 class="sec" style="margin-top:18px">Attention — distinct voices per topic per week</h2>
      <p class="note">Every entry, in both scopes. Weeks start on Monday (SGT); ${paused ? `nothing was read after ${longDay(paused)}, so later weeks show a dash.` : 'the last column is the week to date.'}</p>
      ${attentionTable(d.attention || [], paused)}`;
    document.querySelectorAll('#vminSeg button').forEach((b) => (b.onclick = () => { store('vmin', b.dataset.k); renderVoices(d); }));
    document.querySelectorAll('#vscopeSeg button').forEach((b) => (b.onclick = () => { store('vscope', b.dataset.s); state.open.clear(); renderScores('voices'); }));
    bindScoreRows(d);
    document.querySelectorAll('#scoresBody tr.click[data-voice]').forEach(async (tr) => {
      if (!state.open.has(tr.dataset.id)) return;
      const cell = document.getElementById(`vd-${tr.dataset.voice}`);
      try {
        const calls = await rpc('dash_voice', { p_voice: tr.dataset.voice, p_scope: scope });
        const leader = rows.find(v => v.voice === tr.dataset.voice);
        if (cell?.isConnected && leader && Array.isArray(calls)) cell.innerHTML = pairedVoice(calls, leader, scope, c.last_bar) + voiceDetail(calls, scope);
        else if (cell) cell.textContent = 'Calls unavailable';
      }
      catch { if (cell) cell.textContent = 'Calls unavailable'; }
    });
  }

  // The SQL sends eight Monday weeks (SGT), oldest first, every topic in each; the current week is marked partial.
  function attentionTable(rows, paused) {
    const wks = [...new Map(rows.map((r) => [r.wk, r])).values()], topics = [...new Set(rows.map((r) => r.topic))].sort();
    if (!wks.length || !topics.length) return '<div class="muted">No entries yet.</div>';
    const get = (w, t) => rows.find((r) => r.wk === w && r.topic === t)?.voices ?? 0;
    return `<div class="tablewrap"><table class="grid"><thead><tr><th>Topic</th>${wks.map((w) => `<th class="num${w.partial ? ' muted' : ''}"${w.partial ? ` title="week to date: ${w.days} of 7 days"` : ''}>${esc(String(w.wk).slice(5))}${w.partial ? ` <span class="small">(to date, ${w.days}d)</span>` : paused && w.wk <= paused && shiftDay(w.wk, 6) > paused ? ` <span class="small">(to ${esc(paused.slice(5))})</span>` : ''}</th>`).join('')}</tr></thead>
      <tbody>${topics.map((t) => `<tr><td>${esc(t)}</td>${wks.map((w) => { const v = get(w.wk, t); return `<td class="num${v ? '' : ' muted'}">${paused && w.wk > paused ? '—' : v}</td>`; }).join('')}</tr>`).join('')}</tbody></table></div>`;
  }

  function voiceDetail(calls, scope) {
    if (!calls?.length) return '<span class="muted">No priced calls.</span>';
    const live = scope === 'live';
    // A horizon the leaderboard counts is "graded" once its z exists; until then it counts but waits for prices.
    const countedAt = (x) => [x.counted10 && ['2 weeks', x.z10], x.counted42 && ['2 months', x.z42]].filter(Boolean);
    const gradeTag = (x) => {
      const cs = countedAt(x), done = cs.filter((h) => h[1] != null).map((h) => h[0]), wait = cs.filter((h) => h[1] == null).map((h) => h[0]);
      if (!cs.length) return !x.cond && !x.conflicted && !(live && x.retro) && x.first ? 'not graded: an earlier grade still covers it' : '';
      return [done.length ? `graded at ${done.join(' and ')}` : '',
        wait.length ? `counts at ${wait.join(' and ')} (${x.short_hist ? 'n/a: short price history' : 'grade pending'})` : ''].filter(Boolean).join(' · ');
    };
    const tags = (x) => [x.tier === 'forecast' ? 'forecast (not ranked)' : x.tier === 'unrated' ? 'no conviction recorded (not ranked)' : `conviction ${x.conv}`,
      x.cond ? 'conditional (not graded)' : '', x.conflicted ? 'two-sided that day on an overlapping horizon (not graded)' : '',
      x.retro ? (live ? 'backfilled (outside this scope)' : 'backfilled') : '', x.hz && x.hz !== 'unstated' ? `horizon ${x.hz}` : '', x.contrarian ? 'against the prior trend' : '',
      !x.cond && !x.conflicted && !(live && x.retro) && !x.first ? 'restated (part of an earlier call)' : '',
      gradeTag(x), x.short_hist && !countedAt(x).length ? 'n/a: short price history' : ''].filter(Boolean).join(' · ');
    // A z is coloured only where the leaderboard counts it; any other z is muted, and '—' means the horizon does not apply.
    const zc = (x, h) => {
      const counted = h === 10 ? x.counted10 : x.counted42, g = h === 10 ? x.grade10 : x.grade42, z = h === 10 ? x.z10 : x.z42;
      if (counted) return `<td class="num ${cls(z)}">${x.short_hist ? '<span class="muted small" title="short price history">n/a</span>' : zf(z)}</td>`;
      if (!g || z == null) return '<td class="num"><span class="muted small">—</span></td>';
      return `<td class="num"><span class="muted small" title="not counted">(${zf(z)})</span></td>`;
    };
    return `<table class="grid"><thead><tr><th>Date</th><th>Call</th><th>View</th><th title="10-session sigmas; muted in brackets when not counted">2w z</th><th title="42-session sigmas; muted in brackets when not counted">2m z</th><th title="z to the latest close · sessions since the reference close">So far</th></tr></thead><tbody>${calls.map((x) => `<tr>
      <td class="mono">${esc(x.d)}</td>
      <td><b>${esc(x.instr || (x.dir > 0 ? x.up_lbl : x.dn_lbl) + ' ' + (x.name || x.series))}</b><div class="muted small">${esc(x.name || x.series)}: ${esc(x.dir > 0 ? x.up_lbl : x.dn_lbl)} · ${esc(tags(x))}</div></td>
      <td class="small">${esc(x.stance || '')}</td>
      ${zc(x, 10)}${zc(x, 42)}
      <td class="num ${cls(x.z_now)}">${x.z_now == null ? (x.short_hist ? '<span class="muted small" title="short price history">n/a</span>' : '—') : `${zf(x.z_now)} <span class="muted">(${x.elapsed} sess${x.stale ? ', stale feed' : ''})</span>`}</td></tr>`).join('')}</tbody></table>`;
  }

  // Review: what the weekly review learned, and the rule changes it proposed. A proposal goes in
  // force at its apply time unless it is opposed by email reply ("oppose Rnn").
  function renderReview(d) {
    const rules = d.rules || [], lessons = d.lessons || [], cands = d.alias_candidates || [];
    const rpill = (s) => `<span class="pill ${s === 'in_force' ? 'open' : s === 'proposed' ? 'missed' : 'closed'}">${esc(s.replace('_', ' '))}</span>`;
    const para = (t) => esc(t || '').split(/\n{2,}/).map((p) => `<p>${p.replace(/\n/g, '<br>')}</p>`).join('');
    $('#scoresBody').innerHTML = `
      <h2 class="sec">Rule changes</h2>
      <p class="note">Proposed by the weekly review (Saturday) and put in force on Sunday 20:00 SGT unless you reply "oppose Rnn" to the review email. Both pipelines read the rules in force at the start of every run.</p>
      ${rules.map((r) => `<div class="card" style="margin-bottom:10px">
          <div class="row"><b class="mono">${esc(r.rid)}</b> ${rpill(r.status)} <b>${esc(r.title)}</b>
            <span class="muted small">${r.status === 'proposed' ? `applies ${esc(sgt(r.apply_after))}` : r.decided_at ? `${esc(r.status.replace('_', ' '))} ${esc(sgt(r.decided_at))}` : ''} · scope ${esc(r.scope)}</span></div>
          <div class="rich">${para(r.body)}</div>
          <details><summary>Why, evidence and revert condition</summary><div class="kv">
            <div>Why</div><div>${esc(r.rationale || '—')}</div><div>Evidence</div><div>${esc(r.evidence || '—')}</div>
            <div>Revert if</div><div>${esc(r.revert_if || '—')}</div>${r.decided_note ? `<div>Note</div><div>${esc(r.decided_note)}</div>` : ''}</div></details>
        </div>`).join('') || '<div class="card empty">No rule changes yet.</div>'}
      ${cands.length ? `<h2 class="sec" style="margin-top:18px">Possible duplicate voices</h2>
      <p class="note">Speakers of the two pipelines that look like one person (same affiliation and surname, or one name inside the other) but are not joined. Each needs a decision: a row in dash.voice_alias if it is the same voice, in dash.voice_alias_reject if not.</p>
      <div class="tablewrap"><table class="grid"><thead><tr><th>Speaker</th><th>Looks like</th></tr></thead><tbody>${cands.map((a) => `<tr>
        <td>${esc(a.name_a)}<div class="muted small">${esc(a.affiliation_a || '—')} · #${esc(a.speaker_a)}</div></td>
        <td>${esc(a.name_b)}<div class="muted small">${esc(a.affiliation_b || '—')} · #${esc(a.speaker_b)}</div></td></tr>`).join('')}</tbody></table></div>` : ''}
      <h2 class="sec" style="margin-top:18px">Weekly lessons</h2>
      ${lessons.map((l) => `<div class="card" style="margin-bottom:10px"><div class="row"><b>Week of ${esc(l.wk)}</b> <span class="muted">${esc(l.title || '')}</span></div><div class="rich">${para(l.body)}</div></div>`).join('') || '<div class="card empty">The first weekly review runs on Saturday.</div>'}`;
  }

  function bindScoreRows(d) {
    document.querySelectorAll('#scoresBody tr.click').forEach((tr) => (tr.tabIndex = 0, tr.onclick = (e) => {
      if (e.target.closest('a')) return;
      const id = tr.dataset.id; state.open.has(id) ? state.open.delete(id) : state.open.add(id);
      if (state.tab === 'questions') renderQuestions(d); else if (state.tab === 'voices') renderVoices(d);
    }));
  }

  // ---------- search (search.js; owner's ask, 25 Dec 2026) ----------
  const tabButton = (id) => [...document.querySelectorAll(TAB_BUTTONS)].find((b) => b.dataset.tab === id);
  const goTab = (id) => tabButton(id)?.click();
  const buttonName = (b) => b.textContent.replace(/\s*⚠.*$/, '').trim();
  window.MacroDeskLinks?.start({ goTab, tab: () => state.tab, store, redraw: () => render() });
  window.MacroDeskSearch?.start({
    share: ONE, oneTab: ONE, rpc, esc, dayLabel, sgtTime, today: sgtToday, goTab,
    tab: () => state.tab, sourceName: (s, family) => nameOn(family, s),
    tabs: () => [...document.querySelectorAll(TAB_BUTTONS)].filter((b) => b.dataset.tab && !b.hidden).map((b) => ({ id: b.dataset.tab, name: buttonName(b) })),
    tabName: (id) => { const b = tabButton(id); return b ? buttonName(b) : 'This page'; },
    // The daily pages and the old ones of Opus alone: each day once, as its button opens it.
    pages: () => [...MAILED.filter((m) => !HIDDEN.includes(m)).flatMap((m) => (feedIndex || []).filter((x) => markDay(x?.d) && Array.isArray(x.sources) && x.sources.includes(m)).map((x) => ({ m, d: x.d }))),
      ...[...new Set(pageList.filter((x) => x.model === 'opus').map((x) => x.d))].map((d) => ({ m: 'opus', d }))],
    pageHtml: async ({ m, d }) => {
      if (m === 'opus') {
        const page = pageOn(m, d), key = `${m}/${d}/${page.effort || ''}/${page.built_at}`;
        const p = pageCache.get(key) || await rpc('dash_theme_page', { p_model: m, p_d: d, p_effort: page.effort || '' });
        if (p?.model !== m || p.d !== d) throw new Error('no page');
        pageCache.set(key, p);
        return { name: 'Opus 5.6', at: page.built_at, html: window.MacroDeskThemePages.peek(p) };
      }
      const rows = (await feedOf(m, d)).filter((r) => r?.source === m).sort((a, b) => String(b.sent_at).localeCompare(String(a.sent_at)));
      return { name: SOURCE_NAME[m], at: rows[0]?.sent_at, html: rows[0] ? geminiThemes(rows[0], false, 0) : '' };
    },
    goPage: ({ m, d }) => {
      if (OLDER.includes(m)) { state.old = m; store('older', m); layout = 'new'; } else if (m !== NEON) { state.page = m; visit(m); }
      state.date = d; shownModel = m;
      if (m !== 'opus') { const fs = (feedState[`takeaways/${m}`] ||= { index: null, date: null, source: null, rows: {} }); fs.date = d; dayPages = { model: m, shown: '' }; }
      goTab(OLDER.includes(m) ? 'olderpages' : m === NEON ? 'neonnews' : 'themes');
    },
    goFeed: (family, d, source) => {
      const fs = (feedState[family] ||= { index: null, date: null, source: null, rows: {} });
      fs.date = d; fs.source = source; goTab(family);
      if (family === 'grok' && !ONE) showGrok('morning');
    },
    goTrade: (model) => {
      if (ONE) state.model = model; else state.book = model;
      Object.assign(state, { asof: null, tview: 'list', tfilter: 'all', tcol: {} });
      syncTradeView(); goTab('trades');
    },
  });

  window.MacroDeskAppPure = { digestAlert, markAgeLabel }; // pure functions, read by tests/trades_render.cjs
  sb.auth.onAuthStateChange((ev) => {
    if (ev === 'SIGNED_OUT') {
      window.MacroDeskAnalogs?.unmount();
      window.MacroDeskMoves?.unmount?.();
      window.MacroDeskHistory?.clear();
      location.reload();
    }
  });
  boot();
})();
