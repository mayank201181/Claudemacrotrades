/* Macro Desk — reads only the email-gated dash_* RPCs. Everything shown is what the
   routines wrote at the time; live marks come from the hourly dash-mark job. */
(function start(query) {
  // Run first in the head. Keep the existing RPC argument only in this closure.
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
  const sb = window.supabase.createClient(cfg.supabaseUrl, cfg.supabaseKey, { auth: { persistSession: true } });
  const $ = (s) => document.querySelector(s);
  const store = (k, v) => { try { if (v === undefined) return localStorage.getItem(k); localStorage.setItem(k, v); } catch { return null; } };

  // Share links: ?view=countries (public data, no sign-in) and ?view=themes&k=<key> (themes only, key-gated RPCs).
  // Both run this same file, so every change to those tabs shows on the share links too.
  // ?view=trades&k=<key> (own key) also needs an 8-character code from the owner once per device (tradesGate).
  // ?view=all&k=<key> (own key, 2 Dec 2026): every tab except History, read only, behind the same name + code gate; each read goes
  // through dash_share_all, which only calls the read functions it names (no owner list, no writes).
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
  const SCAN = SHARE === 'scan';
  const ANALOGS = SHARE === 'analogs';
  let analogApproved = false;
  // History has no sharing mode. Never restore it implicitly, even on the full-dashboard link.
  const lastTab = store('tab');
  const initialTab = analogLink ? 'analogs' : qs.get('view') === 'history' ? 'history' : (lastTab === 'history' ? null : lastTab);
  const state = { tab: (ALL ? null : SCAN ? 'technicals' : SHARE) || initialTab || 'themes', model: store('model') || 'fable', sub: store('sub') || 'entered', tfilter: store('tfilter') || 'all', period: store('period') === 'ytd' ? 'ytd' : 'itd', asof: null, index: null, date: null, trades: {}, open: new Set() };

  // ---------- helpers ----------
  const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const n = (v) => (v == null || v === '' ? null : Number(v));
  const fmt = (v, d = 2) => (n(v) == null || Number.isNaN(n(v)) ? '—' : n(v).toFixed(d));
  const fmtR = (v) => (n(v) == null ? '—' : `${n(v) >= 0 ? '+' : ''}${n(v).toFixed(2)}R`);
  const cls = (v) => (n(v) == null ? '' : n(v) > 0 ? 'pos' : n(v) < 0 ? 'neg' : '');
  // Carded levels print exactly as written; only computed prices (live marks) are rounded.
  const lvl = (v) => { const x = n(v); if (x == null) return '—'; return String(+x.toPrecision(10)); };
  const px = (v) => { const x = n(v); if (x == null) return '—'; const a = Math.abs(x); return a >= 1000 ? x.toFixed(1) : a >= 10 ? x.toFixed(2) : a >= 1 ? x.toFixed(3) : x.toFixed(4); };
  const avg = (arr, f) => (arr.length ? arr.reduce((a, x) => a + f(x), 0) / arr.length : null);
  let seq = 0; // guards against a slow response overwriting a newer view
  const dirTxt = (d) => (d == null ? '—' : Number(d) > 0 ? 'Long' : 'Short');
  const dayLabel = (d) => new Date(d + 'T00:00:00Z').toLocaleDateString('en-GB', { weekday: 'short', day: 'numeric', month: 'short', timeZone: 'UTC' });
  const ago = (ts) => { if (!ts) return ''; const m = Math.round((Date.now() - new Date(ts).getTime()) / 60000); return m < 60 ? `${m}m ago` : m < 2880 ? `${Math.round(m / 60)}h ago` : `${Math.round(m / 1440)}d ago`; };
  const SHARE_RPC = SHARE === 'trades' ? { dash_trades: 'dash_share_trades' }
    : { dash_index: 'dash_share_index', dash_digest: 'dash_share_digest', dash_feed_index: 'dash_share_feed_index', dash_feed: 'dash_share_feed' };
  let tradesDevice = '';
  const rpc = async (fn, args) => {
    if (ANALOGS) throw new Error('No dashboard reads on this view');
    if (ALL) { const { data, error } = await sb.rpc('dash_share_all', { p_k: shareKey, p_device: tradesDevice, p_fn: fn, p_args: args || {} }); if (error) throw error; return data; }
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
    const { data } = await sb.auth.getSession();
    if (!data.session) { $('#login').hidden = false; $('#app').hidden = true; return; }
    $('#login').hidden = true; $('#app').hidden = false;
    try {
      state.index = await rpc('dash_index'); indexAt = Date.now();
    } catch (e) {
      $('#themesBody').innerHTML = `<div class="card empty">Signed in as ${esc(data.session.user.email)}, but this account is not on the allow-list.</div>`;
      return;
    }
    syncChrome(); render();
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
    setTimeout(() => $('#visitorName').focus(), 50);
    return new Promise((resolve) => {
      $('#nameForm').onsubmit = (e) => {
        e.preventDefault();
        const name = $('#visitorName').value.replace(/\s+/g, ' ').trim().slice(0, 60);
        if (!name) return;
        store('visitorName', name);
        $('#nameGate').hidden = true; $('#app').hidden = false;
        show(name); log(name); resolve();
      };
    });
  }
  // Trades share link: name once, then an 8-character code that only the owner receives (by email and in his
  // visitor list). The server approves this device when the code matches; every later open is checked there.
  async function tradesGate() {
    const ACC = ALL || ANALOGS ? 'dash_all_access' : SCAN ? 'dash_scan_access' : TH ? 'dash_th_access' : 'dash_trades_access', UNL = ALL || ANALOGS ? 'dash_all_unlock' : SCAN ? 'dash_scan_unlock' : TH ? 'dash_th_unlock' : 'dash_trades_unlock';
    tradesDevice = store('tradesDevice') || '';
    if (tradesDevice.length < 24) {
      tradesDevice = (window.crypto?.randomUUID ? crypto.randomUUID() + crypto.randomUUID() : `${Math.random()}${Math.random()}${Math.random()}`).replace(/[^0-9a-z]/gi, '').slice(0, 48);
      store('tradesDevice', tradesDevice);
    }
    const call = (fn, extra) => sb.rpc(fn, { p_k: shareKey, p_device: tradesDevice, ...extra }).then((r) => { if (r.error) throw r.error; return r.data; });
    const stop = (msg) => { $('#app').hidden = true; $('#nameGate').hidden = true; $('#codeGate').hidden = false; $('#codeForm').innerHTML = `<h1>Macro Desk</h1><p class="muted">${msg}</p>`; return false; };
    const DEAD = { locked: 'Too many wrong codes. Ask Mayank for a new link.', revoked: 'This link is no longer active for you.', busy: 'Too many requests right now. Try again in an hour.' };
    let name = (store('visitorName') || '').trim(), st;
    try { st = await call(ACC, { p_name: name }); } catch { return stop('This link is not active.'); }
    if (st === 'name') {
      $('#app').hidden = true; $('#nameGate').hidden = false;
      setTimeout(() => $('#visitorName').focus(), 50);
      st = await new Promise((resolve) => {
        $('#nameForm').onsubmit = async (e) => {
          e.preventDefault();
          name = $('#visitorName').value.replace(/\s+/g, ' ').trim().slice(0, 60);
          if (!name) return;
          try { const r = await call(ACC, { p_name: name }); store('visitorName', name); $('#nameGate').hidden = true; resolve(r); } catch { resolve('error'); }
        };
      });
    }
    if (st === 'pending') {
      $('#app').hidden = true; $('#codeGate').hidden = false;
      setTimeout(() => $('#visitorCode').focus(), 50);
      st = await new Promise((resolve) => {
        $('#codeForm').onsubmit = async (e) => {
          e.preventDefault();
          // Codes are 8 characters from A-Z and 2-9 without I, L, O (migration 035), the same on all three links.
          // Spaces and hyphens are dropped; a code that cannot be right is stopped here and does not use up a try.
          const code = $('#visitorCode').value.replace(/[^a-z0-9]/gi, '').toUpperCase();
          if (code.length !== 8) { $('#codeMsg').textContent = 'The code is 8 characters.'; return; }
          if (/[01ILO]/.test(code)) { $('#codeMsg').textContent = 'The code has no 0, O, 1, I or L. Check it and try again.'; return; }
          try {
            const r = await call(UNL, { p_code: code });
            if (r === 'pending') { $('#codeMsg').textContent = 'That code did not match. Check with Mayank and try again.'; $('#visitorCode').value = ''; return; }
            resolve(r);
          } catch { resolve('error'); }
        };
      });
    }
    if (st !== 'approved') return stop(DEAD[st] || 'This link is not active.');
    $('#codeGate').hidden = true; $('#app').hidden = false;
    const t = $('#visitorTag'); t.textContent = name || 'Guest'; t.hidden = false;
    return true;
  }
  async function bootShare() {
    if (['themes', 'grok', 'trades', 'all', 'scan', 'analogs'].includes(SHARE) && !shareKey) {
      $('#login').hidden = true; $('#app').hidden = true;
      $('#codeForm').textContent = 'Reopen the original link to refresh this shared view.';
      $('#codeGate').hidden = false;
      return;
    }
    $('#login').hidden = true; $('#app').hidden = ANALOGS;
    if (SCAN) { document.title = 'Technicals scan'; document.querySelectorAll('.login-card h1, .brand').forEach((h) => (h.textContent = 'Technicals scan')); }
    if (SHARE === 'trades' || ALL || SCAN || ANALOGS || TH) {
      if (!(await tradesGate())) return;
      analogApproved = ANALOGS;
    } else await nameGate();
    // The scan link also logs each open in the visitor list under the Countries tab, like the name-gated links.
    if (SCAN) sb.rpc('dash_country_visit', { p_name: (store('visitorName') || 'Guest').slice(0, 42) + ' · Technicals scan', p_device: 'ts-' + tradesDevice.slice(0, 40) }).then(() => {}, () => {});
    if (TH) sb.rpc('dash_country_visit', { p_name: (store('visitorName') || 'Guest').slice(0, 50) + ' · Themes', p_device: 'th-' + tradesDevice.slice(0, 40) }).then(() => {}, () => {});
    document.body.classList.add('share');
    $('#signout').hidden = true;
    if (ALL) {
      try { state.index = await rpc('dash_index'); indexAt = Date.now(); } catch (e) {
        $('#themesBody').innerHTML = '<div class="card empty">This link is not active.</div>'; return;
      }
      syncChrome(); render(); return;
    }
    document.querySelectorAll('#mainTabs button').forEach((b) => { b.hidden = b.dataset.tab !== (SCAN ? 'technicals' : SHARE); });
    // The Trades link shows all three books (Gemini added 1 Dec 2026); the other links have no Gemini view.
    // The Themes-only code link (?view=th) shows Gemini too (16 Dec 2026): migration 044 serves its editions stripped.
    if (SHARE !== 'trades' && !TH) document.querySelectorAll('#modelSeg button').forEach((b) => { if (b.dataset.model === 'gemini') b.hidden = true; });
    $('#signout').hidden = true;
    if (state.model === 'gemini' && SHARE !== 'trades' && !TH) state.model = 'fable';
    if (SHARE === 'themes') {
      try { state.index = await rpc('dash_index'); indexAt = Date.now(); } catch (e) {
        $('#themesBody').innerHTML = '<div class="card empty">This link is not active.</div>'; return;
      }
    }
    shareReady = SHARE === 'trades' || SHARE === 'grok';
    indexAt = Date.now();
    syncChrome(); render();
  }
  $('#loginForm').onsubmit = async (e) => {
    e.preventDefault();
    $('#loginMsg').textContent = 'Signing in…';
    const { error } = await sb.auth.signInWithPassword({ email: $('#email').value.trim(), password: $('#password').value });
    $('#loginMsg').textContent = error ? error.message : '';
    if (!error) boot();
  };
  $('#signupBtn').onclick = async () => {
    const email = $('#email').value.trim(), password = $('#password').value;
    if (!email || password.length < 8) { $('#loginMsg').textContent = 'Enter your email and a password of 8+ characters first.'; return; }
    const { error } = await sb.auth.signUp({ email, password, options: { emailRedirectTo: location.origin } });
    $('#loginMsg').textContent = error ? error.message : 'Account created. If a confirmation email arrives, open its link once, then sign in here.';
  };
  $('#signout').onclick = async () => {
    await sb.auth.signOut();
    window.MacroDeskAnalogs?.unmount();
    location.reload();
  };

  // ---------- missing-digest banner ----------
  // The day's Fable and Opus Macro Takeaways are both due by 07:45 Singapore time (hard deadline since 7 Dec 2026).
  // If either row is still absent at 07:50, every tab says which: the scheduled task can die without sending
  // anything (8 to 10 Nov 2026).
  function digestAlert(index, nowMs) {
    const sgt = new Date(nowMs + 8 * 3600000);
    const today = sgt.toISOString().slice(0, 10);
    if (sgt.getUTCHours() * 60 + sgt.getUTCMinutes() < 7 * 60 + 50) return '';
    const days = (m) => (index?.digests || []).filter((x) => x.model === m).map((x) => String(x.d).slice(0, 10)).sort();
    const missing = [['fable', 'Fable'], ['opus', 'Opus']].filter(([m]) => !days(m).includes(today));
    if (!missing.length) return '';
    const latest = missing.map(([m, name]) => { const ds = days(m); return `${missing.length > 1 ? name + ' ' : ''}${ds.length ? dayLabel(ds[ds.length - 1]) : 'none'}`; }).join(', ');
    return `No ${missing.map(([, name]) => name).join(' or ')} Macro Takeaways for ${dayLabel(today)} in the dashboard (checked ${sgt.toISOString().slice(11, 16)} SGT). Latest: ${latest}.`;
  }
  const refreshAfter = 10 * 60000;
  let indexAt = 0, refreshing = false, shareReady = false, indexFailed = false;
  async function refreshIndex(resume = false) {
    // Standalone Trades and Grok shares have no dash_index. Wait for their own gate.
    if (document.hidden || refreshing || (!state.index && !shareReady)) return;
    if (Date.now() - indexAt < (resume ? 60000 : refreshAfter)) return;
    refreshing = true;
    try {
      if (state.index) {
        try {
          const next = await rpc('dash_index');
          if (!Array.isArray(next?.digests)) throw new Error();
          if (state.date === datesFor(state.model)[0]) state.date = null;
          state.index = next;
          indexFailed = false;
          syncChrome();
        } catch {
          indexFailed = true;
          // A failed index must not suppress independent book and feed refreshes.
          if (state.tab === 'themes' && !feedTab()) {
            delivery('digest', null, null, [], () => false, 'Edition list unavailable · showing previous view');
            return;
          }
        }
      }
      indexAt = Date.now();
      const feed = feedTab();
      if (feed) await renderFeed(feed, true);
      else if (state.tab === 'themes') await renderThemes();
      else if (state.tab === 'trades') await renderTrades();
      else if (SCORES[state.tab]) await renderScores(state.tab, true);
    } finally {
      refreshing = false;
    }
  }
  document.addEventListener('visibilitychange', () => refreshIndex(true));
  window.addEventListener?.('focus', () => refreshIndex(true));
  setInterval(refreshIndex, 5 * 60000);

  function failedRead(tab, retry) {
    const body = $('#'+tab+'Body');
    body.innerHTML = `<div class="card empty" role="alert">Could not load ${tab} at ${sgtTime(Date.now())}. <button id="retry-${tab}">Retry</button></div>`;
    $('#retry-'+tab).onclick = retry;
  }
  const bookHeading = bk => bk ? `book ${bk.updated || ''}${bk.ingested_at ? ' · synced ' + ago(bk.ingested_at) : ''}` : '';

  // ---------- chrome ----------
  const canOpenAnalogs = () => ANALOGS ? analogApproved : (!SHARE || ALL) && !!state.index;
  function syncChrome() {
    // Intraday top lists (Pre-London 13:00, Pre-New York 19:00 SGT; 16 Dec 2026): a Themes-only button for the owner and
    // the whole-dashboard link (?view=all reads every feed by design, 030). The Themes-only links cannot read family
    // 'intraday' (044 serves only grok and takeaways), so the button stays hidden there.
    if (state.model === 'intraday' && (state.tab !== 'themes' || (SHARE && !ALL))) state.model = 'fable';
    const ib = document.querySelector('#modelSeg button[data-model="intraday"]');
    if (ib) ib.hidden = (!!SHARE && !ALL) || state.tab !== 'themes';
    document.querySelectorAll('#mainTabs button').forEach((b) => {
      if (b.dataset.tab === 'history') b.hidden = !!SHARE || !state.index;
      if (b.dataset.tab === 'analogs') b.hidden = !canOpenAnalogs();
      b.classList.toggle('active', b.dataset.tab === state.tab);
    });
    document.querySelectorAll('#modelSeg button').forEach((b) => b.classList.toggle('active', b.dataset.model === state.model));
    document.querySelectorAll('#tradeSeg button').forEach((b) => b.classList.toggle('active', b.dataset.sub === state.sub));
    const ft = feedTab();
    $('#view-themes').hidden = state.tab !== 'themes' || !!ft;
    $('#view-trades').hidden = state.tab !== 'trades';
    $('#view-scores').hidden = !!ft || (!SCORES[state.tab] && !['positioning', 'trend', 'drivers', 'countries', 'hybrid', 'vol', 'cftc', 'altdata', 'asiaflows', 'seasonality', 'history', 'technicals'].includes(state.tab));
    $('#view-feed').hidden = !ft;
    $('#modelSeg').hidden = !!FEEDS[state.tab] || ['voices', 'review', 'positioning', 'trend', 'drivers', 'countries', 'hybrid', 'vol', 'cftc', 'altdata', 'asiaflows', 'seasonality', 'history', 'technicals'].includes(state.tab);
    if (state.tab !== 'trades') $('#freshness').textContent = bookHeading(state.index?.book?.[state.model]);
    const al = SHARE ? '' : digestAlert(state.index, Date.now());
    $('#alertBar').hidden = !al; $('#alertBar').textContent = al;
    // This view has its own approval and exchange-specific freshness checks.
    if (state.tab === 'analogs') {
      $('#view-scores').hidden = !canOpenAnalogs();
      $('#modelSeg').hidden = true;
      $('#freshness').textContent = '';
    }
  }
  document.querySelectorAll('#mainTabs button').forEach((b) => (b.onclick = () => {
    if (ANALOGS || (b.dataset.tab === 'analogs' && !canOpenAnalogs())) return;
    if (b.dataset.tab === 'history' && SHARE) return;
    state.tab = b.dataset.tab;
    if (state.tab !== 'history') store('tab', state.tab);
    syncChrome(); render();
  }));
  document.querySelectorAll('#modelSeg button').forEach((b) => (b.onclick = () => { state.model = b.dataset.model; if (!SHARE) store('model', state.model); state.date = null; state.open.clear(); syncChrome(); render(); }));
  document.querySelectorAll('#tradeSeg button').forEach((b) => (b.onclick = () => { state.sub = b.dataset.sub; store('sub', state.sub); state.open.clear(); syncChrome(); render(); }));

  // Owner view only: who opened the Countries share link (names typed at the name box, newest first).
  async function visitors() {
    const box = $('#visitorsBox');
    if (SHARE) { box.innerHTML = ''; return; }
    let list;
    try { list = await sb.rpc('dash_country_visitors').then((r) => { if (r.error) throw r.error; return r.data; }); } catch { box.innerHTML = ''; return; }
    if (state.tab !== 'countries') return;
    const when = (t) => new Date(t).toLocaleString('en-GB', { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' });
    const split = (nm) => { const m = String(nm).match(/^(.*) · (Themes|Grok|Hybrid|Vol|CFTC|Technicals scan|Technicals)$/); return m ? [m[1], m[2]] : [nm, 'Countries']; };
    box.innerHTML = `<details class="card visitors"><summary>Who opened the share links <span class="muted small">(${list.length} ${list.length === 1 ? 'entry' : 'entries'})</span></summary>
      ${list.length ? `<table class="visitors-t"><thead><tr><th>Name</th><th>Link</th><th>Last opened</th><th>First</th><th>Visits</th></tr></thead><tbody>${list.map((v) => { const [nm, ln] = split(v.name); return `<tr><td>${esc(nm)}</td><td>${ln}</td><td>${when(v.last)}</td><td>${when(v.first)}</td><td>${v.visits}</td></tr>`; }).join('')}</tbody></table>` : '<p class="muted small">Nobody yet.</p>'}
      <p class="muted small">Names are typed by visitors, not checked. Includes visits to name-gated share links.</p></details><div id="tradeAccessBox"></div>`;
    tradeAccess();
  }
  // Owner view only: who asked for the Trades share link, the code to give them, and a Revoke button.
  async function tradeAccess() {
    let list;
    try { list = await sb.rpc('dash_trade_access_list').then((r) => { if (r.error) throw r.error; return r.data; }); } catch { return; }
    const box = $('#tradeAccessBox'); if (!box || state.tab !== 'countries') return;
    const when = (t) => new Date(t).toLocaleString('en-GB', { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' });
    const waiting = list.filter((v) => v.state === 'pending').length;
    const status = (v) => v.state === 'pending' ? `waiting · code <b class="mono">${esc(v.code)}</b>${v.tries ? ` · ${v.tries} wrong` : ''}` : esc(v.state);
    const act = (v) => v.state === 'approved' ? `<button class="link" data-acc="${esc(v.id)}" data-to="revoked">Revoke</button>` : v.state === 'revoked' || v.state === 'locked' ? `<button class="link" data-acc="${esc(v.id)}" data-to="approved">Allow</button>` : '';
    box.innerHTML = `<details class="card visitors" ${waiting ? 'open' : ''}><summary>Code link access <span class="muted small">(${list.length} ${list.length === 1 ? 'person' : 'people'}${waiting ? `, ${waiting} waiting for a code` : ''})</span></summary>
      ${list.length ? `<div class="tablewrap"><table class="visitors-t"><thead><tr><th>Name</th><th>Status</th><th>Asked</th><th>Last opened</th><th>Visits</th><th></th></tr></thead><tbody>${list.map((v) => `<tr><td>${esc(v.name)}</td><td>${status(v)}</td><td>${when(v.requested)}</td><td>${v.visits ? when(v.last) : '—'}</td><td>${v.visits}</td><td>${act(v)}</td></tr>`).join('')}</tbody></table></div>` : '<p class="muted small">Nobody has asked yet.</p>'}
      <p class="muted small">Give the code only to the person you expect. A device opens a Trades, whole-dashboard, Themes or Technicals scan link only after its code is typed in; Revoke cuts it off.</p></details>`;
    box.querySelectorAll('button[data-acc]').forEach((b) => (b.onclick = async () => { b.disabled = true; await sb.rpc('dash_trade_access_set', { p_id: b.dataset.acc, p_state: b.dataset.to }); tradeAccess(); }));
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

  function render() {
    window.MacroDeskHistory?.unmount();
    window.MacroDeskAnalogs?.unmount();
    if (state.tab !== 'countries') $('#visitorsBox').innerHTML = '';
    const ft = feedTab();
    if (ft) return renderFeed(ft);
    if (SCORES[state.tab]) return renderScores(state.tab);
    // Positioning lives in positioning.js and draws into the scores panel.
    if (state.tab === 'positioning') return window.MacroDeskPositioning.render($('#scoresBody'), { rpc, esc, store, active: () => state.tab === 'positioning' });
    // Trend lives in trend.js and draws into the same panel.
    if (state.tab === 'trend') return window.MacroDeskTrend.render($('#scoresBody'), { rpc, esc, store, active: () => state.tab === 'trend' });
    // Drivers lives in drivers.js and draws into the same panel.
    if (state.tab === 'drivers') return window.MacroDeskDrivers.render($('#scoresBody'), { rpc, esc, store, active: () => state.tab === 'drivers' });
    if (state.tab === 'technicals') {
      window.MacroDeskChartData?.configure(sb, cfg, {shareKey: ALL || SCAN ? shareKey : '', device: ALL || SCAN ? tradesDevice : ''});
      return window.MacroDeskTechnicals.render($('#scoresBody'), { esc, store, active: () => state.tab === 'technicals' });
    }
    if (state.tab === 'history') return renderHistory();
    // CFTC lives in cftc.js (public CFTC data from the cftc-data branch, no database call).
    if (state.tab === 'cftc') return window.MacroDeskCftc.render($('#scoresBody'), { esc, store, active: () => state.tab === 'cftc' });
    // Alternative data lives in altdata.js (public series from the alt-data branch, no database call).
    if (state.tab === 'altdata') return window.MacroDeskAlt.render($('#scoresBody'), { esc, store, active: () => state.tab === 'altdata' });
    // Asia flows live in asiaflows.js (public flows from the asiaflows-data branch, no database call).
    if (state.tab === 'asiaflows') return window.MacroDeskAsiaFlows.render($('#scoresBody'), { esc, store, active: () => state.tab === 'asiaflows' });
    // Seasonality lives in seasonality.js (derived statistics from the seasonality-data branch, no database call).
    if (state.tab === 'seasonality') return window.MacroDeskSeasonality.render($('#scoresBody'), { esc, store, active: () => state.tab === 'seasonality' });
    if (state.tab === 'vol') return window.MacroDeskVol.render($('#scoresBody'), { esc, store, active: () => state.tab === 'vol' });
    if (state.tab === 'analogs' && canOpenAnalogs()) return window.MacroDeskAnalogs.render($('#scoresBody'), { esc, store, active: () => state.tab === 'analogs' && canOpenAnalogs() });
    if (state.tab === 'hybrid') return window.MacroDeskHybrid.render($('#scoresBody'), { esc, store, active: () => state.tab === 'hybrid' });
    // Countries lives in countries.js (public official data from the countries-data branch, no database call).
    if (state.tab === 'countries') {
      visitors();
      window.MacroDeskChartData?.configure(sb, cfg, {shareKey: ALL ? shareKey : '', device: ALL ? tradesDevice : ''});
      return window.MacroDeskCountries.render($('#scoresBody'), { esc, store, active: () => state.tab === 'countries' });
    }
    return state.tab === 'themes' ? renderThemes() : renderTrades();
  }

  // ---------- feed tabs (YouTube / Podcast / Grok / Substack) ----------
  const FEEDS = {
    youtube: { name: 'YouTube Digest', open: /take|overview/i },
    podcast: { name: 'Podcast Digest', open: /take|overview|synthesis/i },
    grok: { name: 'Grok Full Consolidated', open: /network pulse a|markets intel/i },
    substack: { name: 'Newsletters (from the Email Digest)', open: /market/i },
    // Not a tab: the Gemini Takeaways editions, shown on Themes and Questions when the Gemini button is on.
    takeaways: { name: 'Gemini Macro Takeaways', open: /top line|trade book|positions/i },
    // Not a tab either: the intraday top lists, shown on Themes when the Pre-London / Pre-NY button is on. All sections open.
    intraday: { name: 'Pre-London / Pre-New York', open: /[\s\S]?/ },
  };
  // The feed a tab shows: its own, or the Gemini editions on Themes and Questions (the Gemini book is on Trades).
  function feedTab() {
    if (FEEDS[state.tab] && state.tab !== 'takeaways' && state.tab !== 'intraday') return state.tab;
    if (state.model === 'intraday' && state.tab === 'themes') return 'intraday';
    if (state.model === 'gemini' && (state.tab === 'themes' || state.tab === 'questions')) return 'takeaways';
    return null;
  }
  const SOURCE_NAME = { fable: 'Fable 5.2', opus: 'Opus 5.5', chatgpt: 'ChatGPT', gemini: 'Gemini', claude: 'Claude', crowding: 'Crowding check', grokbot: 'Grok Bot',
    carbon: 'Carbon', neon: 'Neon', pipeline_neon: 'Pipeline Neon', prelondon: 'Pre-London 13:00', preny: 'Pre-New York 19:00' };
  const feedState = {};

  // Active editions only. STATUS.md schedule, items 32/50/72, docs/input_map.md
  // and docs/history.md (Grok crowding moved to daily on 1 Nov). A start isn't a deadline.
  const editions = {
    digest: { fable: { target: '08:30', limit: '09:00' }, opus: { target: '08:30', limit: '09:00' } },
    youtube: { opus: { start: '05:00' }, gemini: {} },
    podcast: { opus: { start: '06:00' }, gemini: { start: '05:15' } },
    grok: { chatgpt: {}, grokbot: { start: '06:50' }, crowding: { start: '06:20' } },
    substack: { gemini: {}, chatgpt: {} },
    takeaways: { carbon: { start: '07:05' }, neon: { start: '07:20' }, pipeline_neon: { start: '06:45', approximate: true } },
    intraday: { prelondon: { target: '13:00' }, preny: { target: '19:00', weekdays: true } },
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
        || readable(x.intro) || x.themes?.length || x.sixty?.length);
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
    } else if (today < due || (deadline != null && now < deadline) || (plan.start && now < mins(plan.start))) status = 'not due';
    else if (deadline != null && now > deadline) status = 'delayed';
    else if (deadline != null) status = 'due';
    const gap = days?.some(d => d < prev) && !days.includes(prev) ? ` · skipped ${prev} in index (cause unknown)` : '';
    const mark = received ? last?.[field] : null;
    const observedMinute = !received ? (due === today && days ? now : null)
      : mark && d10(sgtTime(mark)) === due ? mins(sgtTime(mark).slice(11, 16)) : null;
    const delta = observedMinute == null || usual == null ? null : observedMinute - usual;
    const timing = usual == null ? 'usual time and delay unknown'
      : `usual ${field === 'parsed' ? 'parse' : 'send'} ${clockOf(usual)} · ${delta == null ? 'delay unknown'
        : (received ? '' : 'now ') + (delta > 0 ? '+' : '') + delta + ' min'} · median n=${n} (${prior.at(-1).d} to ${prior[0].d})`;
    return `<span class="edition" data-edition="${src}"><b class="${/delayed|unreadable/.test(status) ? 'ti-lag' : ''}">${esc(SOURCE_NAME[src])} · ${status}</b>
      <br>Expected ${due} · ${clock}${gap}
      <br>Last accepted (parse) ${last?.parsed ? sgtTime(last.parsed) : 'unknown'}${last?.sent ? ' · sent ' + sgtTime(last.sent) : ''}
      ${latest ? ' · edition ' + latest + (missing && !received ? ' unreadable' : '') : ' · no verified edition'}
      <br>${timing}</span>`;
  }

  // Show today's delivery even when browsing an archive. Limit comparisons to the selected
  // family/model, on its existing gated RPC, after the selected edition is on screen.
  const receiptCache = new WeakMap();
  function delivery(family, index, date, rows, active, title = '') {
    const digest = family === 'digest', model = state.model, at = Date.now(), today = sgtToday();
    if (digest && indexFailed) index = null;
    const checked = index && (digest ? indexAt : feedState[family]?.at) || at;
    const box = digest ? $('#digestMeta') : $('#feedMeta');
    const sources = Object.keys(editions[family]).filter(src => !digest || model === src);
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
      box.innerHTML = esc(title) + `<span class="deliveries">${sources.map(src =>
        editionStatus(family, src, days[src], records, at)).join('')}</span>SGT · checked ${sgtTime(checked)} · last parse may include replays.`;
    };
    paint();
    if (digest && SHARE && !ALL) return; // stripped digest RPC omits both clocks
    async function load(d) {
      try {
        const detail = digest ? [await rpc('dash_digest', { p_model: model, p_d: d })]
          : await rpc('dash_feed', { p_family: family, p_d: d });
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

  async function renderFeed(family, force = false) {
    if (feedTab() !== family) return; // a previous family's date control may still be settling
    const my = ++seq;
    const fs = (feedState[family] ||= { index: null, date: null, source: null, rows: {} });
    const active = () => my === seq && feedTab() === family;
    if (force || !fs.index?.length || Date.now() - fs.at >= refreshAfter) {
      $('#feedMeta').textContent = '';
      $('#feedDate').innerHTML = '';
      $('#feedDate').onchange = $('#feedPrev').onclick = $('#feedNext').onclick = null;
      $('#sourceSeg').innerHTML = '';
      $('#feedBody').innerHTML = '<div class="muted">Loading…</div>';
      try {
        const next = await rpc('dash_feed_index', { p_family: family });
        if (!active()) return;
        if (!Array.isArray(next)) throw new Error();
        if (fs.date === fs.index?.[0]?.d) fs.date = null;
        fs.index = next.filter(x => markDay(x?.d) && x.d <= sgtToday());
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
    const ds = fs.index.map((x) => x.d);
    if (!ds.length) { delivery(family, fs.index, null, [], active); $('#feedBody').innerHTML = `<div class="card empty">No ${esc(FEEDS[family].name)} emails ingested yet.</div>`; $('#feedDate').innerHTML = ''; $('#sourceSeg').innerHTML = ''; return; }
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
      const next = fs.rows[key] || await rpc('dash_feed', { p_family: family, p_d: key });
      if (!active()) return;
      if (!Array.isArray(next)) throw new Error();
      fs.rows[key] = next.filter(x => x?.source && (!x.d || x.d === key) && (!x.family || x.family === family));
    } catch {
      if (active()) {
        delivery(family, fs.index, key, [], active, 'Selected edition unreadable');
        failedRead('feed', () => renderFeed(family, true));
      }
      return;
    }
    const rows = fs.rows[key] || [];
    if (!rows.length) {
      delivery(family, fs.index, key, [], active, 'Selected edition unreadable');
      $('#feedBody').innerHTML = '<div class="card empty">Nothing for this date.</div>';
      return;
    }
    const sources = [...new Set(rows.map((r) => r.source))];
    const pref = [fs.source, state.model, 'preny', 'prelondon', 'carbon', 'opus', 'fable', 'chatgpt', 'grokbot', 'gemini', 'claude'];
    const src = pref.find((s) => s && sources.includes(s)) || sources[0];
    // Only a click pins a source. An automatic Pre-London choice should advance when Pre-NY arrives.
    $('#sourceSeg').innerHTML = sources.length > 1 ? sources.map((s) => `<button data-src="${esc(s)}" class="${s === src ? 'active' : ''}">${esc(SOURCE_NAME[s] || s)}</button>`).join('') : '';
    $('#sourceSeg').hidden = sources.length < 2;
    document.querySelectorAll('#sourceSeg button').forEach((b) => (b.onclick = () => { fs.source = b.dataset.src; renderFeed(family); }));
    const parts = rows.filter((r) => r.source === src);
    const listed = Object.hasOwn(editions[family], src) ? '' : ' · outside active list, timing unknown';
    delivery(family, fs.index, key, rows, active, `Viewing ${SOURCE_NAME[src] || src} · ${key}${listed}`);
    const qOnly = family === 'takeaways' && state.tab === 'questions';
    const openRe = qOnly ? /question|qxx/i : FEEDS[family].open;
    const included = s => !qOnly || /question|qxx|brier|scorecard/i.test(s.title);
    if (!parts.some(r => (!qOnly && r.intro?.trim()) || (r.sections || []).some(included))) {
      $('#feedBody').innerHTML = `<div class="card empty">${qOnly ? 'No questions section' : 'No displayable sections'} in this edition.</div>`;
      return;
    }
    if (family === 'takeaways' && state.tab === 'themes') { $('#feedBody').innerHTML = parts.map((r) => geminiThemes(r, parts.length > 1)).join('') || '<div class="card empty">Nothing for this date.</div>'; return; }
    $('#feedBody').innerHTML = (qOnly ? '<p class="note">Gemini keeps its own open questions; they are shown as each edition printed them (not scored here).</p>' : '') + parts.map((r) => `
      ${parts.length > 1 ? `<h2 class="sec">${esc(r.subject)}</h2>` : ''}
      ${r.intro && !qOnly ? `<div class="card rich small" style="margin-bottom:12px">${r.intro}</div>` : ''}
      ${(r.sections || []).filter(included).map((s, i) => `<div class="card" style="margin-bottom:10px"><details ${openRe.test(s.title) || (i === 0 && !r.sections.some((x) => openRe.test(x.title))) ? 'open' : ''}>
        <summary><b>${esc(s.title || 'Digest')}</b></summary><div class="rich">${s.html}</div></details></div>`).join('')}
    `).join('') || '<div class="card empty">Nothing for this date.</div>';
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
  function geminiThemes(r, many) {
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
  const datesFor = (m) => (state.index?.digests || []).filter((x) => x?.model === m && markDay(x.d) && x.d <= sgtToday()).map((x) => x.d);
  $('#dateSel').onchange = (e) => { state.date = e.target.value; renderThemes(); };
  $('#prevDay').onclick = () => step(1);
  $('#nextDay').onclick = () => step(-1);
  function step(k) { const ds = datesFor(state.model); const i = ds.indexOf(state.date); const j = i + k; if (j >= 0 && j < ds.length) { state.date = ds[j]; renderThemes(); } }

  async function renderThemes() {
    const my = ++seq;
    const active = () => my === seq && state.tab === 'themes' && !feedTab();
    const status = (g, title) => delivery('digest', state.index?.digests, g || title ? state.date : null, g ? [g] : [], active, title);
    $('#digestMeta').textContent = '';
    const ds = datesFor(state.model);
    if (!ds.length) { status(); $('#themesBody').innerHTML = '<div class="card empty">No digests ingested for this model yet.</div>'; $('#dateSel').innerHTML = ''; return; }
    if (!state.date || !ds.includes(state.date)) state.date = ds[0];
    $('#dateSel').innerHTML = ds.map((d) => `<option value="${d}" ${d === state.date ? 'selected' : ''}>${dayLabel(d)}${d === ds[0] ? ' · latest' : ''}</option>`).join('');
    $('#themesBody').innerHTML = '<div class="muted">Loading…</div>';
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
    status(g, `Viewing ${state.date} · built ${g.built || '—'} SGT`);
    const sub = (g.subject || '').split('|').slice(1).join('|').trim();
    const secs = (g.sections || []).filter((s) => s.key !== 'themes_intro' &&
      (['radar', 'tape', 'ledger', 'synthesis', 'stances', 'odds'].includes(s.key) || /ODDS BOARD/i.test(s.title || '')));
    const nameOf = { radar: 'Radar', tape: 'Tape', ledger: 'Ledger', synthesis: 'Cross-theme synthesis & caveats', stances: 'Stance shifts', odds: 'Open questions · odds board' };
    $('#themesBody').innerHTML = `
      ${sub ? `<div class="subject">Odds moved: ${esc(sub)}</div>` : ''}
      <div class="card sixty"><h2 class="sec">The last 24h in 60 seconds</h2>${(g.sections || []).filter((s) => s.key === 'sixty_intro').map((s) => `<div class="rich small">${s.html}</div>`).join('')}<ol class="rich">${(g.sixty || []).map((li) => `<li>${li}</li>`).join('')}</ol></div>
      <h2 class="sec">Themes</h2>
      ${!SHARE ? (g.sections || []).filter(s => s.key === 'themes_intro').map(s => `<div class="card rich">${s.html}</div>`).join('') : ''}
      ${(g.themes || []).map((t) => `
        <article class="card theme">
          <h3>${t.n}. ${esc(t.title)}</h3>
          ${t.breadth ? `<div class="breadth">${esc(t.breadth)}</div>` : ''}
          ${t.lean_html ? `<div class="lean rich">${t.lean_html}</div>` : ''}
          <details><summary>Full theme — what happened, voices, positioning, sources</summary><div class="rich">${t.html}</div></details>
        </article>`).join('')}
      <div class="section-grid">
        ${secs.map((s) => `<div class="card"><details ${s.key === 'synthesis' || /ODDS BOARD/i.test(s.title || '') ? 'open' : ''}><summary><b>${esc(nameOf[s.key] || s.title)}</b></summary><div class="rich">${s.html}</div></details></div>`).join('')}
      </div>`;
  }

  // ---------- trades ----------
  async function renderTrades() {
    const my = ++seq;
    const active = () => my === seq && state.tab === 'trades';
    $('#freshness').textContent = '';
    $('#tradeMeta').textContent = '';
    $('#analytics').innerHTML = '';
    $('#tradesBody').innerHTML = '<div class="muted">Loading…</div>';
    let full;
    try {
      full = await rpc('dash_trades', { p_model: state.model });
      if (!Array.isArray(full?.trades)) throw new Error();
    } catch {
      if (active()) {
        $('#tradeDate').innerHTML = '';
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
    const data = state.period === 'ytd' ? window.MacroDeskYTD?.ytdView?.(book, state.asof || sgtToday()) : book;
    if (!data) {
      syncPeriod({});
      $('#periodNote').textContent = 'YTD unavailable';
      $('#tradesBody').textContent = 'Reload the page or choose ITD.';
      return;
    }
    syncPeriod(data);
    renderAnalytics(data);
    if (state.sub === 'entered') renderEntered(data); else renderTested(data);
  }
  function syncPeriod(data) {
    document.querySelectorAll('#periodSeg button').forEach((b) => b.classList.toggle('active', b.dataset.p === state.period));
    const p = data.period;
    $('#periodNote').innerHTML = !p ? 'inception to date: every trade since the book began'
      : `year to date: ${p.year} only${p.carried ? ` · ${p.carried} trade${p.carried === 1 ? '' : 's'} carried in from ${p.year - 1}` : ''}`
      + (data.asof?.endsWith('-12-31') ? ' · frozen year-end marks where available. Timed fills and exits before 08:00 SGT on 1 Jan count here.' : '')
      + (p.fallback?.length ? ` · <b class="ti-lag">book mark used for ${esc(p.fallback.join(', '))} (see dates below)</b>` : '')
      + (p.unmarked.length ? ` · <b class="ti-lag">no year-end mark: ${esc(p.unmarked.join(', '))} (full R shown)</b>` : '');
  }
  document.querySelectorAll('#periodSeg button').forEach((b) => (b.onclick = () => { state.period = b.dataset.p; store('period', state.period); state.open.clear(); renderTrades(); }));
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
    const m = t.marks?.at(-1);
    return weeklyDate(t, m) && markedR(m.r) ? m : null;
  };
  const curR = (t) => {
    if (isClosed(t)) return n(t.result_r);
    if (t.status !== 'open') return null; // pending, missed, void, vetoed carry no R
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
  const staleTxt = (t) => markAgeLabel(liveAsOf(t), Date.now(), t);
  const staleTag = (t) => { const s = staleTxt(t); return s ? ` <b class="ti-lag" title="Hourly mark of ${esc(sgtTime(t.live.as_of))}; expected within the last 2 market hours">${s}</b>` : ''; };
  function staleBanner(data) {
    if (data.asof) return '';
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
    const note = (stale ? ` <b class="ti-lag">(${stale} stale excluded)</b>` : '')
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
      const m = t.marks?.at(-1);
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
          (live ? fill > on || stampFill > ms : !weeklyDate(t, m) || !markedR(m.r))) {
        unpriced.push(t); continue;
      }
      // Keep the original total and its explicit full-R fallback intact. No ITD in YTD components.
      if (t.carry?.missing || on < start || (start && !markDay(fill) && !t.carry)) { missing.push(t); continue; }
      const basis = isConvex(t) ? (live ? 'Modeled' : 'Modeled book') : live ? 'Hourly'
        : t.tclass === 'macro' ? 'Weekly' : 'Book';
      if (!groups.has(basis)) groups.set(basis, []);
      const row = { t, at: stamp || on, frozen };
      groups.get(basis).push(row);
      included++;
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
        return stat('Open', v, !open.length ? (inner ? 'no daily trade open' : 'none open') : unmarked ? `${unmarked} of ${open.length} not marked yet` : `${what ? what + ' ' : ''}marked ${fmtR(openR)} ${data.asof ? 'at that day\'s marks' : 'now'}${note}${sizedSum(fresh, curR)}`, cls(openR), openCoverage(trades, data));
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
    $('#tradeMeta').textContent = bk?.scorecard ? `Book scorecard: ${bk.scorecard}` : '';
  }

  // Status filter on the Entered list (owner's ask, 1 Dec 2026). Won and lost go by booked R; durable is the 3-month class.
  const viewDay = () => state.asof || sgtToday();
  const TFILTERS = {
    all: { label: 'All', test: () => true },
    newday: { label: 'New today', test: (t) => startOf(t) === viewDay() },
    closedday: { label: 'Closed today', test: (t) => isFinal(t) && (endOf(t) === viewDay() ||
      (state.period === 'ytd' && window.MacroDeskYTD?.annualDay?.(t.closed || t.last_seen) === viewDay())) },
    open: { label: 'Open', test: (t) => t.status === 'open' },
    pending: { label: 'Pending', test: (t) => t.status === 'pending' },
    won: { label: 'Won', test: t => closeClass(t) === 'won' },
    lost: { label: 'Lost', test: t => closeClass(t) === 'lost' },
    flat: { label: 'Flat', test: t => closeClass(t) === 'flat' },
    missed: { label: 'Missed / void / vetoed', test: (t) => /missed|void|vetoed/.test(t.status || '') },
    durable: { label: 'Durable (3-month)', test: (t) => isDurable(t) },
  };
  // Entry and exit dates under the status, so they show on a phone too (his ask 1 Dec 2026).
  const datesTxt = (t) => { const a = startOf(t), b = endOf(t); return a ? `in ${dMon(a)}${b ? ' · out ' + dMon(b) : ''}` : (b ? `out ${dMon(b)}` : ''); };
  function statusPill(t) { const s = t.status || ''; const c = s === 'open' || s === 'pending' ? 'open' : /missed|void|vetoed/.test(s) ? 'missed' : 'closed'; return `<span class="pill ${c}">${esc(s || '—')}</span>`; }

  function renderEntered(data) {
    const all = data.trades || [];
    if (!all.length) { $('#tradesBody').innerHTML = '<div class="card empty">No trades in the book yet.</div>'; return; }
    const f = TFILTERS[state.tfilter] ? state.tfilter : 'all';
    const counts = Object.fromEntries(Object.entries(TFILTERS).map(([k, v]) => [k, all.filter(v.test).length]));
    const chips = `<div class="seg filterseg" id="tfilterSeg">${Object.entries(TFILTERS).map(([k, v]) => counts[k] || ['all', 'newday', 'closedday'].includes(k) || k === f
      ? `<button data-f="${k}" class="${k === f ? 'active' : ''}">${state.asof && /day$/.test(k) ? v.label.replace('today', 'on ' + dMon(state.asof)) : v.label} <span class="muted small">${counts[k]}</span></button>` : '').join('')}</div>`;
    const trades = all.filter(TFILTERS[f].test);
    // Open and pending first (newest first), then closed (latest close first), then missed, void and vetoed.
    const rank = (t) => (isActive(t) ? 0 : isClosed(t) ? 1 : 2);
    const when = (t) => String((isClosed(t) ? t.closed : null) || t.opened || t.first_seen || '').slice(0, 10);
    trades.sort((a, b) => rank(a) - rank(b) || when(b).localeCompare(when(a)) || String(b.pid).localeCompare(String(a.pid)));
    // OPEN AND PENDING (R01 item 7): convexity rows come after the linear rows.
    const anyCx = trades.some(isConvex);
    const ordered = trades.some((t) => isConvex(t) && isActive(t))
      ? [...trades.filter((t) => isActive(t) && !isConvex(t)), ...trades.filter((t) => isActive(t) && isConvex(t)), ...trades.filter((t) => !isActive(t))]
      : trades;
    const rows = ordered.map((t) => {
      if (isConvex(t)) return convexRow(t);
      const r = curR(t); const lv = liveMark(t), weekly = weeklyMark(t);
      const flags = lv && t.status === 'open' ? [lv.stop_closed_h ? '<span class="neg">stop closed (hourly)</span>' : lv.stop_closed ? '<span class="neg">stop closed (daily)</span>' : lv.stop_touched ? '<span class="warn">stop touched intraday</span>' : '', lv.target_touched ? '<span class="pos">target touched</span>' : lv.target_closed ? '<span class="pos">target closed</span>' : ''].filter(Boolean).join(' · ') : '';
      const id = `${t.model}-${t.pid}`; const isOpen = state.open.has(id);
      return `<tr class="click" data-id="${id}">
          <td class="mono">${esc(t.pid)}</td>
          <td><b>${esc(t.title)}</b><div class="muted small">${esc(t.asset_class || '')} · ${isDurable(t) ? '<b>durable</b> (3-month' + (t.meta?.horizon ? ', to ' + esc(t.meta.horizon) : '') + ')' : esc(t.tclass || '')}${flags ? ' · ' + flags : ''}${carryTag(t)}</div>${whyLine(t)}</td>
          <td>${statusPill(t)}${datesTxt(t) ? `<div class="muted small nowrap">${esc(datesTxt(t))}</div>` : ''}</td>
          <td class="num hide-sm">${esc(startOf(t))}</td>
          <td class="num">${lvl(t.entry)}</td><td class="num">${lvl(t.stop)}</td><td class="num">${lvl(t.target)}</td>
          <td class="num hide-sm">${fmt(t.rr)}</td>
          <td class="num hide-sm">${t.p != null ? `${fmt(t.p, 0)}%` : '—'} / ${fmtR(t.ev)}${thinTag(t)}</td>
          <td class="num">${weekly ? lvl(weekly.mark) : t.status === 'open' && lv ? px(lv.price) : isClosed(t) ? 'closed' : t.asofOpen && t.marks?.length ? lvl(t.marks[t.marks.length - 1].mark) : '—'}<div class="muted small">${weekly ? 'weekly mark ' + esc(d10(weekly.d)) : t.status === 'open' && lv ? ago(lv.as_of) + staleTag(t) : t.asofOpen && t.marks?.length ? 'mark ' + esc(d10(t.marks[t.marks.length - 1].d)) : esc((t.closed || '').slice(0, 10))}</div></td>
          <td class="num ${cls(r)}">${rCell(t, r)}</td>
        </tr>${isOpen ? `<tr class="detail"><td colspan="11">${tradeDetail(t)}</td></tr>` : ''}`;
    }).join('');
    const asofNote = data.asof ? `<div class="card asof-note"><b>Book as it stood on ${dayLabel(data.asof)}</b> <span class="muted small">· rebuilt from each card's opened, filled and closed dates and the daily marks up to that day; open R is the last daily mark on or before it. Twin valuations are unavailable here. Rolled levels and card text may reflect later edits. Pick "latest" above to return.</span></div>` : '';
    $('#tradesBody').innerHTML = `${asofNote}${chips}${trades.length ? '' : '<div class="card empty">No trades in this group.</div>'}<div class="tablewrap" ${trades.length ? '' : 'hidden'}><table class="grid"><thead><tr>
      <th>P</th><th>Trade</th><th>Status</th><th class="hide-sm">Opened</th><th>Entry</th><th>Stop</th><th>Target</th><th class="hide-sm">R:R</th><th class="hide-sm">p / EV</th><th>Mark</th><th>R</th>
      </tr></thead><tbody>${rows}</tbody></table></div>
      ${state.model === 'gemini' ? '<p class="note">The Gemini book reads Carbon and Pipeline Neon. A pending order waits for the edition reporting its fill. Hourly R uses desk prices. Imported history keeps its original booked R. Forward and NDF levels shift to spot when the card supplies a spot reference. A dropped open card needs a recent mark to record a result. Wins and losses use the sign of the selected period’s R.</p>' : `<p class="note">Daily linear cards use the selected period’s R. A win starts at +0.10R and a loss at −0.10R. Closes inside the band are flat. Durable and convexity filters use the sign of R.</p>`}
      ${all.some((t) => t.tclass === 'macro') ? '<p class="note">Durable (Mnn): the three-month sleeve, carded by the Sunday task from the fundamentals base and loaded each week from its Drive file. Stop and target are judged on daily closes; R is the hourly mark where a Yahoo price exists, else the sleeve\'s own weekly mark. Never in the daily book\'s totals.</p>' : ''}
      ${state.model !== 'gemini' ? '<p class="note">Daily linear exits use a target touch and a stop on an hourly close. If both occur in the same bar the stop takes precedence. The flags show what the marker observed. The book records the exit.</p>' : ''}
      ${anyCx ? '<p class="note">For convexity, 1R is the premium. Open R uses the model mark.</p>' : ''}`;
    bindRows(data);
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
    return `<tr class="click" data-id="${id}">
        <td class="mono">${esc(t.pid)}</td>
        <td><b>${esc(t.title)}</b><div class="muted small">C · ${esc(g.factor || '—')}${flags ? ' · ' + flags : ''}${carryTag(t)}</div>${whyLine(t)}</td>
        <td>${statusPill(t)}<div class="muted small">cut ${esc(dMon(cutDate(t)))}${left}</div>${datesTxt(t) ? `<div class="muted small nowrap">${esc(datesTxt(t))}</div>` : ''}</td>
        <td class="num hide-sm">${esc(startOf(t))}</td>
        <td class="num">${lvl(t.entry)}</td><td class="num">—</td>
        <td class="num">${esc(g.strike || '—')}${mark != null ? `<div class="muted small">(${esc(awayTxt(t, mark))})</div>` : ''}</td>
        <td class="num hide-sm">${fmt(t.rr)}</td>
        <td class="num hide-sm">${pTxt} / ${fmtR(t.ev)}${thinTag(t)}</td>
        <td class="num">${live ? px(lv.price) : isClosed(t) ? 'closed' : '—'}<div class="muted small">${live ? `${ago(lv.as_of)}${staleTag(t)}${lv.v != null ? ` · V ${(n(lv.v) * 100).toFixed(1)}%` : ''}` : esc((t.closed || '').slice(0, 10))}</div></td>
        <td class="num ${cls(r)}">${rCell(t, r)}</td>
      </tr>${isOpen ? `<tr class="detail"><td colspan="11">${tradeDetail(t)}</td></tr>` : ''}`;
  }

  // A trade carried into the year (YTD view): the mark it counts from.
  function carryTag(t) {
    const c = t.carry;
    if (!c) return '';
    if (c.missing) return ' · <b class="ti-lag">carried, no year-end mark: full R</b>';
    return ` · <span class="warn" title="${esc(c.src)}: ${esc(c.basis)}">carried from ${esc(dMon(c.d))} at ${lvl(c.mark)} (${fmtR(c.r)} booked in ${esc(c.d.slice(0, 4))})</span>`;
  }

  // R66 (7 Dec 2026, owner's ask): the one-line reason for the trade shows on the row itself; a live card without one
  // is flagged, since it cannot be evaluated later.
  function whyLine(t) {
    const why = String(t.thesis || '').trim();
    if (why) return `<div class="small why" title="${esc(why)}"><b>Why:</b> ${esc(why.length > 140 ? why.slice(0, 137) + '…' : why)}</div>`;
    return isClosed(t) ? '' : '<div class="small neg"><b>No rationale recorded</b></div>';
  }

  function tradeDetail(t) {
    const visibleMarks = t.tclass === 'macro' && !t.asofOpen ? (t.marks || []).filter(m => weeklyDate(t, m)) : t.marks;
    const marks = (visibleMarks || []).slice().reverse().map((m) => `<tr><td class="mono">${esc(m.d)}</td><td class="num">${lvl(m.mark)}</td><td class="num ${cls(m.r)}">${fmtR(m.r)}</td><td>${esc(m.note || '')}</td></tr>`).join('');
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
        <div>Ref / entry</div><div class="mono">${lvl(t.ref)} / ${lvl(t.entry)}</div><div>Filled</div><div>${esc(t.filled || '—')}</div>
        <div>p vs p0</div><div>${t.p != null ? fmt(t.p, isConvex(t) && isSpreadCard(t) ? 1 : 0) + '%' : '—'} vs ${t.p0 != null ? fmt(t.p0, isConvex(t) ? 1 : 0) + '%' : '—'}</div>
        ${isConvex(t) ? convexDetail(t) : ''}
        <div>Factor</div><div>${esc(meta.factor || '—')}</div><div>Crowd / priced</div><div>${esc(meta.crowd || '—')} / ${esc(meta.priced || '—')}</div>
        <div>Review</div><div>${esc(t.review || '—')}</div><div>Linked</div><div>${esc(meta.linked || '—')}</div>
        ${isClosed(t) ? `<div>Exit</div><div>${esc(t.exit_reason || '—')} · ${noResult(t) ? 'no result' : fmtR(t.result_r) + sizedTag(t, t.result_r)}${t.carry && !t.carry.missing && n(t.itd?.result_r) != null ? ` this year · ${fmtR(t.itd.result_r)} since inception` : ''}</div>` : ''}
        ${Object.keys(meta).filter((k) => /^ye\d{4}$/.test(k) && meta[k] && typeof meta[k] === 'object').sort().map((k) => `<div>Year-end ${esc(k.slice(2))}</div><div class="mono">${lvl(meta[k].mark)} on ${esc(d10(meta[k].d))} = ${fmtR(meta[k].r)} <span class="muted">(${esc(meta[k].basis || '')})</span></div>`).join('')}
        ${lv && isConvex(t) ? `<div>${t.status === 'open' ? 'Live' : 'Final mark'}</div><div class="mono">${px(lv.price)} (${ago(lv.as_of)}) · V ${lv.v != null ? (n(lv.v) * 100).toFixed(1) + '%' : '—'} = ${fmtR(lv.r)} · daily ${px(lv.daily_close)} on ${esc(lv.daily_close_d || '')} · V ${lv.daily_v != null ? (n(lv.daily_v) * 100).toFixed(1) + '%' : '—'} = ${fmtR(lv.daily_r)}</div>
        ${lv.touched_at ? `<div>Touched</div><div class="mono">${esc(sgtTime(lv.touched_at))} at ${px(lv.touched_px)} · frozen at ${fmtR(lv.r)}</div>` : ''}
        ${lv.settled_px != null ? `<div>Settled</div><div class="mono">${px(lv.settled_px)} · paid ${(n(lv.paid) * 100).toFixed(1)}% = ${fmtR(lv.r)}</div>` : ''}
        <div>Since fill</div><div class="mono">hi ${px(lv.hi_since_fill)} · lo ${px(lv.lo_since_fill)} (live bars)</div>` : ''}
        ${lv && !isConvex(t) ? `<div>Live</div><div class="mono">${px(lv.price)} (${ago(lv.as_of)}) · daily ${px(lv.daily_close)} on ${esc(lv.daily_close_d || '')} = ${fmtR(lv.daily_r)}</div>
        <div>Since fill</div><div class="mono">hi ${px(lv.hi_since_fill)} · lo ${px(lv.lo_since_fill)}</div>` : ''}
      </div></div>
      <div><h4>Marks (book)</h4>${marks ? `<table class="grid"><tbody>${marks}</tbody></table>` : '<div class="muted">—</div>'}
        ${log ? `<h4 style="margin-top:10px">Log</h4><ul class="small" style="margin:0;padding-left:16px">${log}</ul>` : ''}</div>
    </div>`;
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
    document.querySelectorAll('#tradesBody tr.click').forEach((tr) => (tr.onclick = (e) => {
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

  async function renderScores(tab, force = false) {
    const body = $('#scoresBody');
    body.innerHTML = '<div class="muted">Loading…</div>';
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
    const qrow = (q, resolved) => {
      const id = `q-${q.model}-${q.qid}`; const isOpen = state.open.has(id);
      return `<tr class="click" data-id="${id}">
        <td class="mono">${esc(q.qid)}</td>
        <td>${esc(q.question || '')}<div class="muted small">${esc(q.bucket || '')}${q.rule ? ' · rule: ' + esc(q.rule).slice(0, 160) : ''}</div></td>
        <td class="num">${esc(q.resolves || '—')}</td>
        <td class="num ${cls(q.net_total)}">${q.net_total == null ? '—' : (q.net_total > 0 ? '+' : '') + q.net_total}</td>
        ${resolved ? `<td>${q.status === 'resolved' ? `<b>${esc(q.outcome || '')}</b>` : `<span class="muted">${esc(q.status)}</span>`}</td><td>${verdictPill(q.verdict)}</td><td>${verdictPill(q.verdict_lead2)}</td>`
                   : `<td class="small">${esc(q.last_implied || 'n/a')}</td><td class="num">${esc(q.last_move || q.first_arrow || '—')}</td>`}
      </tr>${isOpen ? `<tr class="detail"><td colspan="7">${questionDetail(q)}</td></tr>` : ''}`;
    };
    const ev = (d.evidence || []).filter((e) => e.n >= 2);
    $('#scoresBody').innerHTML = `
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
      <h2 class="sec" style="margin-top:16px">Open questions</h2>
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
      <h2 class="sec" style="margin-top:18px">Crowding — distinct voices per market, last 7 days</h2>
      <p class="note">Market calls only, ${scope === 'live' ? 'from entries logged live' : 'from every entry'}. Each voice counts once per market, on its latest view inside the window; a latest day that holds both directions (two-sided, or a short-horizon and a long-horizon view that disagree) counts on neither side. Up/Down is the direction of the quoted number: for yields Up means higher yields (bond-bearish); for USDJPY Up means a stronger dollar. Majority share is the larger side's share of the voices: a crowd of 5+ voices with a majority share of 80%+ is ONE-SIDED, whatever its history. Share is this market's share of all voices active that week (it needs 20+ of them); EXTREME is a one-sided crowd whose share is in the top decile of this market's own trailing year, which needs 60 days with a share.</p>
      <div class="tablewrap"><table class="grid"><thead><tr><th>Market</th><th>Up</th><th>Down</th><th>Voices 7d</th><th>Voices 30d</th><th title="share of voices on the larger side">Majority share</th><th title="this market's share of all voices active this week (20+ needed)">Share</th><th title="percentile of the share against this market's own past year (needs 60 days with a share)">Participation pct</th><th>Net, 30d</th><th></th></tr></thead>
        <tbody>${crowd.map((x) => `<tr><td>${esc(x.name || x.series)}<div class="muted small mono">${esc(x.series)}</div></td><td class="num">${x.bulls} <span class="muted small">${esc(x.up_lbl || 'up')}</span></td><td class="num">${x.bears} <span class="muted small">${esc(x.dn_lbl || 'down')}</span></td><td class="num">${x.voices}</td><td class="num">${x.voices30}</td><td class="num">${x.one_sided == null ? '—' : Math.round(x.one_sided * 100) + '%'}</td><td class="num">${x.share == null ? '—' : Math.round(x.share * 100) + '%'}</td><td class="num">${pctCell(x)}</td><td>${spark(x.path)}</td><td>${x.extreme ? '<span class="pill missed">EXTREME</span>' : x.one_sided_flag ? '<span class="pill closed">ONE-SIDED</span>' : ''}</td></tr>`).join('') || '<tr><td colspan="10" class="muted">No market calls yet.</td></tr>'}</tbody></table></div>
      <h2 class="sec" style="margin-top:18px">One-sided crowds and what followed</h2>
      <p class="note">${done.length ? `After ${done.length} one-sided episode${done.length === 1 ? '' : 's'} with 10 sessions of prices since, the crowd was paid ${paid} time${paid === 1 ? '' : 's'} (average ${zf(avg(done, (x) => n(x.fwd10_z)))} in 10-session sigmas, in the crowd's direction).` : 'No one-sided episode has 10 sessions of prices after it yet.'} An episode starts on the first one-sided day after 14 days without one in the same direction.</p>
      <div class="tablewrap"><table class="grid"><thead><tr><th>Day</th><th>Market</th><th>Crowd</th><th title="top-decile participation against the market's own history">Extreme</th><th title="next 10 sessions, in the crowd's direction, in 10-session sigmas">Next 10 sessions</th></tr></thead>
        <tbody>${flags.map((x) => `<tr><td class="mono">${esc(x.d)}</td><td>${esc(x.name || x.series)}</td><td>${side(x)}</td><td>${x.extreme ? '<span class="pill missed">yes</span>' : x.share == null ? '<span class="muted small" title="fewer than 20 voices active that week">n/a (&lt;20 voices)</span>' : x.pct == null ? '<span class="muted small">history &lt; 60d</span>' : 'no'}</td><td class="num ${cls(x.fwd10_z)}">${x.fwd10_z != null ? zf(x.fwd10_z) + (x.fwd10_z > 0 ? ' paid' : ' washed') : x.fwd_na ? '<span class="muted" title="too little price history to scale the move">n/a</span>' : 'pending'}</td></tr>`).join('') || '<tr><td colspan="5" class="muted">none yet</td></tr>'}</tbody></table></div>
      <h2 class="sec" style="margin-top:18px">Attention — distinct voices per topic per week</h2>
      <p class="note">Every entry, in both scopes. Weeks start on Monday (SGT); the last column is the week to date.</p>
      ${attentionTable(d.attention || [])}`;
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
  function attentionTable(rows) {
    const wks = [...new Map(rows.map((r) => [r.wk, r])).values()], topics = [...new Set(rows.map((r) => r.topic))].sort();
    if (!wks.length || !topics.length) return '<div class="muted">No entries yet.</div>';
    const get = (w, t) => rows.find((r) => r.wk === w && r.topic === t)?.voices ?? 0;
    return `<div class="tablewrap"><table class="grid"><thead><tr><th>Topic</th>${wks.map((w) => `<th class="num${w.partial ? ' muted' : ''}"${w.partial ? ` title="week to date: ${w.days} of 7 days"` : ''}>${esc(String(w.wk).slice(5))}${w.partial ? ` <span class="small">(to date, ${w.days}d)</span>` : ''}</th>`).join('')}</tr></thead>
      <tbody>${topics.map((t) => `<tr><td>${esc(t)}</td>${wks.map((w) => { const v = get(w.wk, t); return `<td class="num${v ? '' : ' muted'}">${v}</td>`; }).join('')}</tr>`).join('')}</tbody></table></div>`;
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

  // Recognize declared tests only when the reader exposes their inputs.
  const scopes = r => r.scope === 'both' ? ['fable', 'opus'] : ['fable', 'opus'].filter(k => k === r.scope);
  const decided = r => observed(r.decided_at) ? d10(sgtTime(r.decided_at)) : null;
  function ruleTest(r) {
    const text = String(r.revert_if || '').replace(/\s+/g, ' ').trim();
    if (r.status !== 'in_force' || !scopes(r).length || !decided(r)) return null;
    switch (r.rid) {
      case 'R06':
        if (/the estimate unavailable on 3 or more runs in a week\.$/.test(text) && r.body?.includes('prior estimate n/a'))
          return { name: 'Latest week · explicit prior estimate n/a on ≥ 3 runs · dated PBOC theme lines only, arithmetic and weekly review unknown',
            days: 7, timing: true, rolling: true, prior: true, max: 3 };
        break;
      case 'R09':
        if (r.scope === 'both' && /once 20 WITH cards have closed across both books, their realised R averages 0\.5R or more above their adjusted-gate EV/.test(text))
          return { name: 'WITH · mean booked R less adjusted EV ≥ +0.50R · both books pooled · pre EV reconstructed at R09 payoffs', need: 20, pooled: true };
        break;
      case 'R10':
        if (r.scope === 'both' && /, the forecast block missing on 3 or more runs in a week,/.test(text))
          return { name: 'Latest week · forecast block missing on ≥ 3 retained Trend runs · Tue–Sat SGT · sign and option checks unavailable',
            days: 7, rolling: true, forecasts: true, max: 3 };
        break;
      case 'R18':
        if (/the scorer skips more than a third of the twins written/.test(text))
          return { name: 'Current skipped fraction of written twins, by opening cohort · > ⅓ · historical skip times unavailable', need: 1 };
        break;
      case 'R23':
        if (r.scope === 'both' && /^Revert if the calibration block fails to run on 2 consecutive reviews, or when the decision of item 4 has been taken and recorded \(the cut stays in the review's query either way\)\.$/.test(text)
            && r.body?.includes('At 40 closed cards with a p, or at the weekly review of Sat 30 Jan 2027, whichever comes first'))
          return { name: 'Fable weekly calibration · target Brier vs the cohort rate by close date · cumulative progress to 40 or 30 Jan 2027 · review failures and decision unknown',
            fableOnly: true, subset: true, cutoff: '2027-01-30' };
        break;
      case 'R30': case 'R31':
        if (/^Revert if 5 thematic cards opened under this rule stop out in a row,/.test(text))
          return { name: 'Longest streak of thematic stop exits in close order ≥ 5', need: 5 };
        break;
      case 'R33': case 'R38': case 'R92':
        if (/^Revert if the dashboard loses (?:or garbles )?a section/.test(text))
          return { name: 'Parsed section continuity on paired dates · missing output cannot establish email clipping or cause',
            days: 14, content: 'sections', excerpt: true };
        break;
      case 'R46':
        if (/^Revert if the dashboard Questions page loses moves on a day the board printed them,/.test(text))
          return { name: 'Retained NET tags missing on Questions · ≥ 1 affected day · unreadable tags and original mail unavailable',
            days: 14, content: 'moves', excerpt: true };
        break;
      case 'R52':
        if (/^Revert if, at R23's 40-close read or 30 Jan 2027, cards that were cal-negative or would have failed on costs show realised R at or below -0\.3R per card over 15 or more closes\.$/.test(text))
          return { name: 'Explicit cal-negative tags · booked mean ≤ −0.30R · costs-only cases and R23 review status unavailable',
            need: 15, cutoff: '2027-01-30' };
        break;
      case 'R68':
        if (r.scope === 'both' && /R09 20-close calibration if closed WITH cards whose evidence was CFTC only show realised R at least 0\.5R below their plain EV/.test(text))
          return { name: 'Explicit CFTC-only WITH tags · mean booked less plain EV ≤ −0.50R · pooled · R09 calibration clock unavailable',
            pooled: true, subset: true };
        break;
      case 'R60':
        if (/^Revert if, after 15 limit fills or at 31 Jan 2027, limit-filled cards show realised R at or below -0\.3R per card\.$/.test(text))
          return { name: 'Logged limit fills · mean booked R on closes ≤ −0.30R', need: 15, unit: 'limit fills', alternative: '2027-01-31' };
        break;
      case 'R65':
        if (/^After 20 closed cards under R65, the far-target cards' realised R per card is below the near-target cards' and below zero\.$/.test(text))
          return { name: 'Tested target pairs · far mean R below near and zero · >1 ATR separation per R65 paired disclosure, original ATR unavailable for independent checks', need: 20 };
        break;
      case 'R85':
        if (/^Revert or trim if, after 20 closed cards under this rule or at the 31 Jan 2027 review, cards with judged p >= 55% hit below 45%, or the book's cum R under this rule is below -5R\.$/.test(text))
          return { name: 'Stated p ≥ 55% · target rate < 45% · or all daily closes < −5.00R total', need: 20, alternative: '2027-01-31' };
        break;
      case 'R90':
        if (/^Revert or trim if, over six weeks, laggard-tagged cards close below -3R in total,/.test(text))
          return { name: 'Retained ISO-dated laggard tags · total booked R < −3.00R', days: 42 };
        break;
      case 'R83': case 'R84':
        if (/^Only on the owner's word\. If the edition lands after 09:00 SGT on two days in a week,/.test(text))
          return { name: 'Latest week · send after 09:00 SGT on ≥ 2 days · start-time check only, owner decides', days: 7, timing: true, rolling: true, deadline: '09:00', max: 2 };
        break;
      case 'R37': case 'R39': {
        const heading = r.rid === 'R37' ? 'DOLLAR DRIVERS' : 'ASIA RATES';
        if (/^Revert if the block is missing or misread on three days in two weeks,/.test(text))
          return { name: `Latest fortnight · parsed ${heading} heading absent on ≥ 3 days · misreads and original content unknown`,
            days: 14, timing: true, rolling: true, heading, max: 3 };
        break;
      }
      case 'R86':
        if (/^Revert or trim with R85 at its review \(20 closes or 31 Jan 2027\), or if the runs cannot finish all inputs inside R83's 09:00 SGT limit\.$/.test(text))
          return { name: 'Latest week · sends after 09:00 SGT · input completion unknown', days: 7, timing: true,
            rolling: true, deadline: '09:00', max: 1 };
        break;
      case 'R89':
        if (r.scope === 'fable' && /^Revert if, over four weeks, .*send time moves later by more than 5 minutes on average\.$/.test(text))
          return { name: 'Mean same-day send > 5 min later · matched offsets excluding sends ≥ 1h past 08:30 SGT · content quality unknown',
            days: 28, timing: true, mean: true, deadline: '08:30' };
        break;
      case 'R91': case 'R93': case 'R94': {
        const weeks = r.rid === 'R91' ? 'two' : 'three';
        const start = r.rid === 'R93' ? 'Revert if after three weeks ' : `Revert if, over ${weeks} weeks, `;
        const marker = r.rid === 'R91' && text.endsWith('or the footer line is missing in more than half the editions.') ? 'bundle'
          : r.rid === 'R94' && text.includes('no lead from the sweep is carded') ? 'sweep' : '';
        const extra = marker === 'bundle' ? ' · Bundle line absent in > 50% of readable footers'
          : marker === 'sweep' ? ' · zero days reporting a carded sweep lead, theme changes unknown' : '';
        if (text.startsWith(start) && /editions land later than the R83\/R84 (?:send )?target because of/.test(text))
          return { name: 'Sends after 08:30 SGT target · cause unknown' + extra, timing: true, deadline: '08:30', marker,
            days: weeks === 'two' ? 14 : 21, max: 1 };
      }
    }
    // Earlier schedule rules also contain causal clauses. Compare the direct
    // observable only. A timestamp cannot attribute a delay to a particular step.
    const late = text.match(/(?:land(?:s)? after |the |its )((?:08:15|07:45)) SGT(?: landing)? on (?:2|two)(?: or more)? days/);
    if (late && /^R(?:19|21|22|24|25|27|48|49|75|82)$/.test(r.rid)) {
      const marker = r.rid === 'R75' && text.startsWith('Revert if the block is missing or stale on 3 runs in a week,') ? 'reversals' : '';
      const rolling = !!marker || ['R48','R49'].includes(r.rid);
      const former = late[1] === '07:45';
      const extra = (former ? ' · former target withdrawn 14 Dec 2026 by R83/R84' : '')
        + (marker ? ' · reversals absent or explicitly stale on ≥ 3 runs, unreported staleness unknown' : '');
      return { name: `${rolling ? 'Latest' : 'First'} week · sends after ${late[1]} SGT vs 2 days · cause unknown${extra}`,
        days: 7, timing: true, deadline: late[1], max: 2, fableOnly: /Fable edition/.test(text), rolling, former, marker };
    }
    if (/^R(?:50|55)$/.test(r.rid) && /edition lands after 08:15 SGT because of it/.test(text)) {
      return { name: 'First week · any send after 08:15 SGT · cause unknown, timing only',
        days: 7, timing: true, deadline: '08:15', max: 1, fableOnly: /Fable edition/.test(text) };
    }
    return null;
  }

  // SGT calendar windows with equal exposure, excluding the activation day
  // (opening dates have no time) and the incomplete current day.
  function ruleWindow(r, check, today) {
    const day = decided(r);
    if (!day || r.status !== 'in_force') return null;
    const last = [r.review_due, check?.cutoff, shiftDay(today, -1)].filter(d => markDay(d) && d < today).sort()[0];
    const days = Math.min(check?.days || Infinity, (Date.parse(last) - Date.parse(day)) / 86400000);
    const end = check?.rolling ? last : shiftDay(day, days);
    return days > 0 ? { day, days, before: [shiftDay(day, -days), shiftDay(day, -1)], after: [shiftDay(end, 1 - days), end] } : null;
  }
  const booked = cards => cards.reduce((a, t) => a + Number(t.result_r), 0);
  // A sub-cent gap still has a side. Only suppress floating-point residue.
  const ruleR = x => !Number.isFinite(x) || Math.abs(x) >= .005 ? fmtR(x) :
    Math.abs(x) < 1e-12 ? fmtR(0) : (x > 0 ? '+' : '') + Number(x.toPrecision(2)) + 'R';
  const probability = t => markedR(t.p) && t.p >= 0 && t.p <= 100;
  const indeterminate = t => /indeterminate/i.test([t.status, t.exit_reason, t.review, t.title,
    t.meta?.exit, t.meta?.exit_note, t.meta?.outcome, t.meta?.result].join(' '));
  const sameIdea = (x, t) => (!x.model || x.model === t.model) && (!x.proxy || !t.proxy || x.proxy === t.proxy)
    && (x.direction == null || t.direction == null || +x.direction === +t.direction);
  function targetGroup(t, ledger) {
    if (!markedR(t.target) || !markedR(t.ref) || ![-1, 1].includes(t.direction)) return null;
    const pair = ledger.filter(x => x.d === t.opened && x.covered_by === t.pid && x.verdict === 'carded');
    if (pair.length !== 1 || !sameIdea(pair[0], t)) return null;
    const reason = pair[0].reason;
    if (typeof reason !== 'string' || reason.match(/\b(?:near|judged)\s+[+-]?[\d.]+\s+rr\b/gi)?.length !== 2) return null;
    const fields = reason.match(/\bnear\s+([+-]?[\d.]+)\s+rr\b.*?\bjudged\s+([+-]?[\d.]+)\s+rr\b/i);
    if (!fields || !markedR(fields[1]) || !markedR(fields[2])
        || t.direction * (fields[1] - t.ref) <= 0 || t.direction * (fields[2] - fields[1]) <= 0) return null;
    return +t.target === +fields[1] ? 'near' : +t.target === +fields[2] ? 'far' : null;
  }
  function ruleSample(r, books, [start, end], before) {
    // As in scripts/weekly_review/cuts.sql, use booked unit R, outside the sleeve and premium book.
    if (r.rid === 'R23') {
      // The standing sample is cumulative. Compare equal close-date windows separately.
      const rows = books.flatMap(b => b.trades).filter(t => t.model === 'fable' && !['macro','convexity'].includes(t.tclass)
        && isClosed(t) && probability(t) && markedR(t.result_r) && !indeterminate(t));
      const dated = rows.filter(t => markDay(d10(t.closed)) && (!t.opened || (markDay(t.opened) && t.opened <= d10(t.closed))));
      const eligible = dated.filter(t => d10(t.closed) <= end);
      const cohort = eligible.filter(t => d10(t.closed) >= start), n = cohort.length;
      const y = t => +(t.status === 'closed-target');
      const rate = avg(cohort, y);
      const brier = n ? avg(cohort, t => (t.p / 100 - y(t)) ** 2) : null;
      const score = n ? `p less target rate ${points(avg(cohort, t => t.p / 100) - rate, 1)} · Brier ${brier.toFixed(3)} vs ${(rate * (1 - rate)).toFixed(3)}` : 'no rated closes';
      return { n, incomplete: true, text: `${start} – ${end} · n=${n} · ${score} · ${eligible.length}/40 cumulative by ${end} · ${rows.length - dated.length} undated` };
    }
    const linear = books.flatMap(b => b.trades).filter(t => !isDurable(t) && !isConvex(t));
    if (r.rid === 'R18') {
      const written = linear.filter(t => t.meta && Object.hasOwn(t.meta, 'twin'));
      const cohort = written.filter(t => markDay(t.opened) && t.opened >= start && t.opened <= end);
      const skipped = cohort.filter(t => /^skipped\b/.test(t.meta.twin_state)).length, n = cohort.length;
      const unknown = cohort.filter(t => !/^skipped\b/.test(t.meta.twin_state) &&
        (!/^(?:open|touch|expiry|view)$/.test(t.meta.twin_state) || !observed(t.meta.twin_asof)
          || d10(sgtTime(t.meta.twin_asof)) < t.opened)).length;
      const missing = written.filter(t => !markDay(t.opened)).length;
      return { n, incomplete: !!(unknown || missing), text: `${start} – ${end} · ${skipped}/${n} skipped · gap ${n && !unknown ? points(skipped - n / 3, n) : '—'} · ${unknown} unscored · ${missing} undated` };
    }
    const all = linear.filter(t => isClosed(t) && t.status !== 'closed-reader');
    const validFill = t => t.filled == null || (markDay(d10(t.filled)) && d10(t.filled) >= t.opened && d10(t.filled) <= d10(t.closed));
    const cards = all.filter(t => markDay(t.opened) && t.opened >= start && t.opened <= end &&
      markDay(d10(t.closed)) && d10(t.closed) >= t.opened && d10(t.closed) <= end && validFill(t) && markedR(t.result_r));
    const invalid = all.filter(t => !markDay(t.opened) || (t.opened >= start && t.opened <= end &&
      (!markDay(d10(t.closed)) || d10(t.closed) < t.opened || (d10(t.closed) <= end && (!validFill(t) || !markedR(t.result_r)))))).length;
    const none = 'no comparable closes';
    let n = cards.length, sample, value = none, incomplete = invalid > 0;
    if (r.rid === 'R52' || r.rid === 'R68') {
      const cftc = r.rid === 'R68', eligible = cftc ? cards.filter(t => /^with\b/i.test(t.meta?.crowd || '')) : cards;
      const selected = eligible.filter(t => {
        const book = books.find(b => b.trades.includes(t));
        const tags = (book?.tested || []).filter(x => x.covered_by === t.pid && x.d === t.opened && x.verdict === 'carded'
          && (!x.model || x.model === t.model));
        if (tags.length !== 1 || typeof tags[0].reason !== 'string') return false;
        const tag = tags[0];
        if (!sameIdea(tag, t) || ['p', 'rr'].some(key => tag[key] != null && t[key] != null && +tag[key] !== +t[key])) return false;
        if (!cftc) return /(?:^|[·,;]\s*)cal-negative(?:\s*[·,;]|$)/i.test(tags[0].reason);
        return /(?:^|[·,;]\s*)crowd with \(CFTC, no haircut, R68\)(?:\s*[·,;]|$)/i.test(tag.reason)
          && probability(t) && markedR(t.rr) && t.rr > 0;
      });
      n = selected.length;
      const mean = avg(selected, t => +t.result_r - (cftc ? t.p / 100 * (+t.rr + 1) - 1 : 0));
      value = (n ? `${ruleR(mean)} per card · gap ${ruleR(mean + (cftc ? .5 : .3))}` : 'no verified tags')
        + ` · ${n}/${eligible.length} tagged and usable · subset only`;
      incomplete = true;
      return { n, incomplete, text: `${start} – ${end} · ${value}${invalid ? ` · ${invalid} invalid records` : ''}` };
    } else if (r.rid === 'R85') {
      const rated = cards.filter(probability);
      // R71: retain booked R on indeterminate bars but exclude them from calibration.
      const ambiguous = rated.filter(indeterminate);
      const high = rated.filter(t => t.p >= 55 && !ambiguous.includes(t));
      const hits = high.filter(t => t.status === 'closed-target').length;
      incomplete ||= rated.length !== n || !high.length;
      if (n) value = (high.length ? `${hits}/${high.length} targets (${pct(hits, high.length)}) · gap ${points(hits - .45 * high.length, high.length)}` : 'no eligible p')
        + ` · ${n - rated.length} p unknown · total ${ruleR(booked(cards))} · gap ${ruleR(booked(cards) + 5)}`
        + ` · ${ambiguous.length} indeterminate omitted from calibration only`;
    } else if (r.rid === 'R60') {
      // A logged fill starts the trial clock even if the realised outcome is still unknown.
      const fills = linear.filter(t => (t.status === 'open' || isClosed(t)) &&
        markDay(t.opened) && t.opened >= start && t.opened <= end && (t.log || []).some(l => {
          const tag = /^(?:(P\d+)\s+)?filled \(limit\) at\b/i.exec(l.text);
          const fill = t.filled == null ? l.d : d10(t.filled);
          return tag && (!tag[1] || tag[1] === t.pid) && markDay(l.d) && markDay(fill)
            && fill >= t.opened && fill <= l.d && l.d <= end
            && (!isClosed(t) || (markDay(d10(t.closed)) && l.d <= d10(t.closed)));
        }));
      const realised = fills.filter(t => cards.includes(t));
      sample = fills.length;
      n = realised.length;
      incomplete ||= n !== sample;
      const mean = avg(realised, t => +t.result_r);
      const readers = fills.filter(t => t.status === 'closed-reader' && d10(t.closed) <= end).length;
      value = (n ? `${ruleR(mean)} per card · gap ${ruleR(mean + .3)}` : none)
        + ` · ${sample} limit fills · ${sample - n} without a scorable close in the window`
        + (readers ? ` · reader exits excluded from realised R ${readers}` : '');
    } else if (r.rid === 'R09') {
      // Before R09, the stored EV does not use R09 payoffs. Rebuild them only for known WITH calls.
      const withCrowd = cards.filter(t => /^with\b/i.test(t.meta?.crowd || ''));
      const selected = withCrowd.filter(t => before ? probability(t) && markedR(t.rr) && t.rr > 0 : markedR(t.ev));
      const adj = t => before ? .75 * t.rr * t.p / 100 - 1.5 * (1 - t.p / 100) : Number(t.ev);
      const mean = avg(selected, t => Number(t.result_r) - adj(t));
      n = selected.length;
      incomplete ||= n < withCrowd.length;
      if (n) value = `${ruleR(mean)} per card · gap ${ruleR(mean - .5)}`;
    } else if (r.rid === 'R30' || r.rid === 'R31') {
      const rows = cards.filter(t => t.tclass === 'thematic');
      n = rows.length;
      let best = 0, run = 0, ambiguous = false;
      for (const d of [...new Set(rows.map(t => d10(t.closed)))].sort()) {
        const group = rows.filter(t => d10(t.closed) === d);
        const stops = group.filter(t => t.status === 'closed-stop').length;
        if (stops && stops < group.length) ambiguous = true;
        run = stops === group.length ? run + stops : 0;
        best = Math.max(run, best);
      }
      incomplete ||= ambiguous;
      if (n) value = ambiguous || invalid ? 'order incomplete or same-day ties' : `${best} stops · gap ${best - 5} to 5`;
    } else if (r.rid === 'R65') {
      const classified = cards.map(t => ({ t, kind: targetGroup(t, books[0].tested || []) }));
      const group = k => classified.filter(x => x.kind === k).map(x => x.t);
      const near = group('near'), far = group('far');
      const av = group => avg(group, t => Number(t.result_r));
      incomplete ||= !near.length || !far.length || near.length + far.length !== n;
      if (n) value = `Far ${ruleR(av(far))} (n=${far.length}) · near ${ruleR(av(near))} (n=${near.length})`
        + ` · gap ${ruleR(far.length && near.length ? av(far) - av(near) : null)} · ${n - near.length - far.length} unclassified`;
    } else if (r.rid === 'R90') {
      const tagged = cards.filter(t => [t.title, t.thesis, t.structure].some(s => {
        const on = /\[laggard (\d{4}-\d\d-\d\d)\]/i.exec(s)?.[1];
        return markDay(on) && on <= t.opened;
      }));
      n = tagged.length;
      if (n) value = `${ruleR(booked(tagged))} · gap ${ruleR(booked(tagged) + 3)} · retained tags only`;
    }
    return { n, sample, incomplete, text: `${start} – ${end} · n=${n} · ${value}${invalid ? ` · ${invalid} records with unusable dates or outcomes` : ''}` };
  }

  // R10. One retained report per scheduled SGT date, shared by both books.
  // Late backfills can replace a missing run. Never count one as contemporary.
  function forecastBlock(payload, d) {
    const r = payload?.run;
    if (d < '2026-10-27' || r?.run_date !== d || !['OK','PARTIAL'].includes(r.status) || r.data_path !== 'server'
        || typeof r.report !== 'string' || ![r.run_utc, r.computed_at].every(s => observed(s) && d10(sgtTime(s)) === d)
        || Date.parse(r.computed_at) < Date.parse(r.run_utc) || !Number.isInteger(r.n_assets) || r.n_assets < 1) return null;
    const lines = r.report.trim().split(/\r?\n/);
    const first = lines.indexOf('BEGIN_TREND_MONITOR|v2'), last = lines.indexOf('END_TREND_MONITOR');
    const meta = lines[first + 1]?.split('|');
    if (first < 0 || last <= first || lines.lastIndexOf(lines[first]) !== first || lines.lastIndexOf(lines[last]) !== last
        || meta?.[0] !== 'META' || meta[1] !== d || !observed(meta[2])
        || Date.parse(meta[2]) !== Date.parse(r.run_utc) || +meta[4] !== r.n_assets || meta.at(-1) !== r.data_path) return null;
    const rows = lines.slice(first + 2, last).filter(s => s.startsWith('STATE|')).map(s => s.split('|'));
    const ids = new Set(rows.map(s => s[2]));
    if (ids.size !== r.n_assets || rows.length !== ids.size || rows.some(s => s[1] !== d || !s[2])) return null;
    const tail = lines.slice(last + 1);
    if (!tail.length) return false;
    const start = tail.indexOf('BEGIN_FORECASTS|v1');
    if (start < 1 || !tail.slice(0, start).some(s => /^CARVER FORECASTS\b/.test(s))
        || tail.at(-1) !== 'END_FORECASTS' || tail.length - start - 2 !== ids.size) return null;
    for (const line of tail.slice(start + 1, -1)) {
      const f = line.split('|');
      if (f.length !== 11 || f[0] !== 'FORECAST' || f[1] !== d || !ids.delete(f[2])
          || (f[3] !== 'NA' && (!markDay(f[3]) || f[3] > d))) return null;
    }
    return true;
  }

  async function forecastSample([start, end], active, check) {
    let n = 0, missing = 0, unknown = 0;
    for (let d = start; d <= end; d = shiftDay(d, 1)) {
      if (!active()) throw new Error();
      if (new Date(d).getUTCDay() < 2) continue;
      // First scheduled run with the block, per docs/history.md.
      if (d < '2026-10-27') { unknown++; continue; }
      const present = forecastBlock(await rpc('dash_trend', { p_run_date: d }), d);
      if (present == null) { unknown++; continue; }
      n++;
      if (!present) missing++;
    }
    return { n, incomplete: !!unknown, text: `${start} – ${end} · ${missing}/${n} missing blocks · gap ${n ? missing - check.max : '—'} to ${check.max} · ${unknown} unavailable or replayed` };
  }

  // Only unambiguous, retained lines count. Unavailable source material is
  // different from an absent line in a readable edition.
  function retainedMarker(row, kind) {
    if (kind === 'prior') {
      if (!Array.isArray(row.themes) || row.themes.some(t => typeof t?.html !== 'string')) return null;
      const lines = row.themes.flatMap(t => evidenceText(t.html).split('\n')).filter(s => /\bPBOC fix\b/i.test(s));
      const line = lines[0] || '';
      const d = /\bPBOC fix (\d{4}-\d\d-\d\d):\s*\d+(?:\.\d+)?\s+vs est\s+\d+(?:\.\d+)?\s*=/i.exec(line)?.[1];
      if (lines.length !== 1 || !markDay(d) || d >= row.d || d < shiftDay(row.d, -10)
          || (line.match(/\bprior\b/gi) || []).length !== 1) return null;
      if (/\|\s*prior estimate n\/a\s*(?:\||$)/i.test(line)) return true;
      return /\|\s*prior [+\-−]?\d+(?:\.\d+)?(?: pips)?\s*(?:\||$)/i.test(line) ? false : null;
    }
    const sections = row.sections;
    if (!Array.isArray(sections) || !sections.length || sections.some(s => typeof s?.html !== 'string')) return null;
    if (kind === 'reversals') {
      if (sections.some(s => typeof s.title !== 'string' || !s.title.trim())) return null;
      const blocks = sections.filter(s => /^REVERSALS TODAY(?:$| *[·:|—–(-])/i.test(s.title.trim()));
      const lines = sections.flatMap(s => evidenceText(s.html).split('\n')).filter(Boolean);
      const mentions = lines.filter(s => /\bREVERSALS TODAY\b/i.test(s));
      if (!blocks.length && mentions.length) return mentions.length === 1 &&
        /^REVERSALS TODAY:\s*trend labels unavailable\s*\(.+\)\s*\.?$/i.test(mentions[0].trim()) ? true : null;
      if (blocks.length && mentions.some(s => /^\s*REVERSALS TODAY:/i.test(s))) return null;
      if (!blocks.length) return lines.length ? true : null;
      if (blocks.length !== 1) return null;
      const body = evidenceText(blocks[0].html);
      const text = blocks[0].title + ' ' + body;
      if (/\b(?:trend labels|reversals(?: today)?)\s*:?\s*(?:unavailable|stale)\b|^\s*stale\b/i.test(text) || /^stale\b/i.test(body)) return true;
      return body ? false : null;
    }
    const footer = sections.filter(s => s.key === 'footer');
    if (footer.length !== 1) return null;
    const text = evidenceText(footer[0].html);
    if (!text) return null;
    if (kind === 'bundle') return !/(?:^|[·|;])\s*Bundle:\s*\S/im.test(text);
    const lines = text.split('\n').filter(s => /Angle sweep:/i.test(s));
    if (lines.length !== 1 || (lines[0].match(/Angle sweep:/gi) || []).length !== 1) return null;
    const m = /(?:^|[·|;])\s*Angle sweep:\s*([^·]+)·\s*angles (\d+)\/(\d+)\s*·\s*blind spots (\d+) \(explained (\d+)\)\s*·\s*leads (\d+) tested (\d+) carded (\d+)(?=\s*(?:$|[·|;]))/i.exec(lines[0]);
    if (!m || !/\b(?:[01]?\d|2[0-3]):[0-5]\d\b/.test(m[1]) || /\bstale\b/i.test(m[1])
        || (m[1].match(/\d{4}-\d\d-\d\d/g) || []).some(d => d !== row.d)) return null;
    const counts = m.slice(2).map(Number);
    const [used, total, spots, explained, leads, tested, carded] = counts;
    if (!counts.every(Number.isSafeInteger) || used > total || explained > spots || tested > leads || carded > tested) return null;
    return carded > 0;
  }

  // Landing checks need a detail read per date. The index's build clock does
  // not prove a send. Keep missing and operational failures separate (weekly_review.md).
  async function landingSample(model, [start, end], active, check) {
    const index = new Set(datesFor(model));
    const sends = new Map();
    let late = 0, n = 0, lost = 0, unknown = 0;
    let seen = 0, found = 0;
    for (let d = start; d <= end; d = shiftDay(d, 1)) {
      if (!active()) throw new Error();
      // The 08:15 clock began on this date (docs/weekly_review.md).
      if (!index.has(d) || (check.deadline === '08:15' && d < '2026-11-06')) { unknown++; continue; }
      const row = await rpc('dash_digest', { p_model: model, p_d: d });
      if (row?.model !== model || row.d !== d || !observed(row.sent_at) || d10(sgtTime(row.sent_at)) !== d) { unknown++; continue; }
      if (check.marker || check.prior) {
        const hit = retainedMarker(row, check.prior ? 'prior' : check.marker);
        if (hit !== null) { seen++; if (hit) found++; }
        if (check.prior) { if (hit === null) unknown++; continue; }
      }
      if (check.heading) {
        const sections = row.sections;
        if (!Array.isArray(sections) || !sections.length || sections.some(s => typeof s?.title !== 'string' || !s.title.trim())) {
          unknown++; continue;
        }
        const wanted = new RegExp('^' + check.heading + '(?:$| *[·:|—–(-])', 'i');
        if (!sections.some(s => wanted.test(s.title.trim().replace(/\s+/g, ' ')))) late++;
        n++; continue;
      }
      const delay = Date.parse(row.sent_at) - Date.parse(d + 'T' + check.deadline + ':00+08:00');
      if (delay >= 3600000) { lost++; continue; }
      if (check.mean) {
        const offset = (Date.parse(d) - Date.parse(start)) / 86400000;
        sends.set(offset, (Date.parse(row.sent_at) - Date.parse(d + 'T00:00:00+08:00')) / 60000);
        n++; continue;
      }
      n++; if (delay > 0) late++;
    }
    if (check.prior) return { n: seen, incomplete: !!unknown, text: `${start} – ${end} · ${found}/${seen} prior estimates unavailable · gap ${seen ? found - check.max : '—'} to ${check.max} · ${unknown} unknown` };
    if (check.mean) return { n, sends, incomplete: !!(unknown || lost), text: `${start} – ${end} · ${n} sends · ${lost} ≥ 1h late · ${unknown} missing or unknown` };
    if (check.heading) return { n, incomplete: !!unknown, text: `${start} – ${end} · ${late}/${n} missing headings · gap ${n ? late - check.max : '—'} to ${check.max} · ${unknown} unknown` };
    let extra = '';
    if (check.marker) {
      const unread = n + lost + unknown - seen;
      const label = check.marker === 'bundle' ? `Bundle lines absent · gap ${seen ? points(found - seen / 2, seen) : '—'} to 50%`
        : check.marker === 'sweep' ? 'days reporting a carded lead vs 0' : `reversals absent or flagged · gap ${seen ? found - 3 : '—'} to 3`;
      extra = ` · ${found}/${seen} ${label} · ${unread} unknown${unread ? ' (partial)' : ''}`;
    }
    const clock = check.former ? 'past former target' : 'late';
    return { n, incomplete: !!(lost || unknown || (check.marker && seen < n)), text: `${start} – ${end} · ${late}/${n} ${clock} · gap ${n ? late - check.max : '—'} to ${check.max}`
      + ` · ${lost} ≥ 1h ${clock} · ${unknown} missing or unknown${extra}` };
  }

  // Count only retained section types and explicit NET tags (questions.ts).
  // Read each authorized edition on demand. Never store or display its body.
  function evidenceText(html) {
    const arrows = { uarr: '↑', darr: '↓', harr: '↔', nbsp: ' ', middot: '·' };
    return html.replace(/<br\s*\/?>|<\/(?:p|li|div|tr|h[1-6])>/gi, '\n').replace(/<[^>]+>/g, '')
      .replace(/&(nbsp|middot|[udh]arr);/g, (_, name) => arrows[name])
      .replace(/&#([xX][\da-fA-F]+|\d+);/g, (entity, name) => {
        const n = Number(/^[xX]/.test(name) ? '0' + name : name);
        return n <= 0x10ffff ? String.fromCodePoint(n) : entity;
      }).replace(/[\u200b\u200c\u200d\ufeff]/g, '').trim();
  }
  function digestEvidence(row) {
    if (!Array.isArray(row.sections) || !Array.isArray(row.themes) || !Array.isArray(row.sixty)) return null;
    const parts = [...row.sections, ...row.themes];
    if (parts.some(s => typeof s?.html !== 'string') || row.sixty.some(s => typeof s !== 'string')) return null;
    const sections = row.sections.map(s => evidenceText(s.html)), themes = row.themes.map(s => evidenceText(s.html));
    const sixty = row.sixty.map(evidenceText);
    const keys = new Set(row.sections.map(s => s.key).filter((k, i) => sections[i] && /^(tape|radar|ledger|synthesis|stances|footer)$/.test(k)));
    if (sixty.some(Boolean)) keys.add('sixty');
    if (themes.some(Boolean)) keys.add('themes');
    const code = { '↑↑': 'UU', '↑': 'U', '↔': 'N', '↓': 'D', '↓↓': 'DD' };
    const tags = new Map();
    for (const s of [...sixty, ...sections, ...themes]) {
      for (const [, id, arrow] of s.matchAll(/\[\d+\]\s*(Q\d{2,})\s+NET\s*(↑↑|↓↓|↑|↓|↔)(?![↑↓↔])/gi)) {
        const qid = id.toUpperCase(), net = code[arrow];
        if (tags.has(qid) && tags.get(qid) !== net) return null;
        tags.set(qid, net);
      }
    }
    return keys.size || tags.size || sections.some(Boolean) ? { keys, tags, d: row.d } : null;
  }

  async function contentComparison(model, window, active, check) {
    const index = new Set(datesFor(model)), moves = new Map(), questions = check.content === 'moves';
    async function read(d) {
      if (!active()) throw new Error();
      if (!index.has(d)) return null;
      const row = await rpc('dash_digest', { p_model: model, p_d: d });
      if (row?.d !== d || row.model !== model || !observed(row.sent_at) || d10(sgtTime(row.sent_at)) !== d) return null;
      return digestEvidence(row);
    }
    let anchor = '', stable;
    if (questions) {
      const data = await rpc('dash_questions', {});
      const current = data?.questions?.filter(q => q.model === model);
      if (!current?.length || current.some(q => !q.qid || !Array.isArray(q.days) || q.days.some(m => !markDay(m?.d)))) throw new Error();
      for (const q of current) {
        for (const m of q.days) if (markDay(m.d) && m.d >= window.before[0] && m.d <= window.after[1]) {
          const key = m.d + '/' + q.qid;
          moves.set(key, moves.has(key) || !/^(?:UU|U|N|D|DD)$/.test(m.net) ? null : m.net);
        }
      }
    } else {
      // A dropped section needs an independent, complete pre-window baseline.
      const first = shiftDay(window.before[0], -7);
      anchor = ` · stable types from ${first} – ${shiftDay(window.before[0], -1)}`;
      for (let i = 0; i < 7; i++) {
        const baseline = await read(shiftDay(first, i));
        if (!baseline) { stable = []; break; }
        stable = stable ? stable.filter(k => baseline.keys.has(k)) : [...baseline.keys];
      }
      anchor += ` · ${stable.length} comparable types`;
    }
    const a = [], b = [];
    for (let i = 0; i < window.days; i++) {
      const pair = await Promise.all([window.before, window.after].map(h => read(shiftDay(h[0], i))));
      if (!pair.every(x => x && (questions ? x.tags.size : stable.length))) continue;
      a.push(pair[0]); b.push(pair[1]);
    }
    const describe = (records, dates) => {
      let failures = 0, total = 0, missing = 0, changed = 0;
      for (const item of records) {
        const start = missing;
        if (questions) {
          for (const [id, sign] of item.tags) {
            const key = item.d + '/' + id;
            total++;
            if (!moves.has(key)) missing++;
            else if (moves.get(key) !== sign) changed++;
          }
        } else {
          total += stable.length;
          missing += stable.filter(k => !item.keys.has(k)).length;
        }
        if (missing > start) failures++;
      }
      const n = records.length;
      const summary = n ? `${failures}/${n} days affected · ${missing}/${total} ${questions ? 'moves' : 'stable sections'} absent · gap ${failures - 1} to 1 day` : 'no comparable days';
      return { n, incomplete: true, text: `${dates.join(' – ')} · ${summary}${changed ? ` · ${changed} conflicting tags` : ''}` };
    };
    return [describe(a, window.before), describe(b, window.after), ` · ${a.length}/${window.days} matched edition days${anchor}`];
  }

  // A comparison is explicitly requested on the gated page. No history of
  // private cards or email content is persisted or passed into the markup.
  function bindRuleChecks(entries) {
    const my = seq;
    document.querySelectorAll('#scoresBody [data-check-rule]').forEach(button => {
      const { r, check, window } = entries[button.dataset.checkRule];
      const out = button.nextElementSibling;
      const active = () => seq === my && state.tab === 'review' && button.isConnected;
      button.onclick = async () => {
        if (button.disabled || !active()) return;
        button.disabled = true;
        out.textContent = 'Checking…';
        try {
          const models = check.fableOnly ? ['fable'] : scopes(r);
          const groups = check.forecasts ? [['Trend']] : check.pooled ? [models] : models.map(m => [m]);
          const results = await Promise.all(groups.map(async group => {
            let a, b, sync = '';
            if (check.forecasts) {
              [a, b] = await Promise.all([window.before, window.after].map(span => forecastSample(span, active, check)));
            } else if (check.content) {
              if (indexFailed) throw new Error();
              [a, b, sync] = await contentComparison(group[0], window, active, check);
            } else if (check.timing) {
              if (indexFailed) throw new Error();
              [a, b] = await Promise.all([window.before, window.after].map(span => landingSample(group[0], span, active, check)));
              if (check.mean) {
                const offsets = [...a.sends.keys()].filter(i => b.sends.has(i));
                sync = ` · ${offsets.length}/${window.days} paired`;
                if (offsets.length) {
                  const mean = x => avg(offsets, i => x.sends.get(i));
                  const delta = mean(b) - mean(a);
                  for (const x of [a, b]) x.text += ` · paired mean ${clockOf(Math.min(1439, Math.round(mean(x))))} SGT`;
                  sync += ` · Δ ${delta.toFixed(2)} min · gap to +5 min ${(delta - 5).toFixed(2)} min`;
                } else sync += ' · mean change unavailable';
              }
            } else {
              const books = await Promise.all(group.map(async model => {
                const data = await rpc('dash_trades', { p_model: model });
                if (!Array.isArray(data?.trades) || data.trades.some(t => t.model !== model)
                    || new Set(data.trades.map(t => t.pid)).size !== data.trades.length) throw new Error();
                return data;
              }));
              const stamps = books.map(d => d.book?.ingested_at);
              if (stamps.some(s => s && !observed(s))) throw new Error();
              // Twin states describe the current snapshot, even for older opening cohorts.
              const required = r.rid === 'R18' ? shiftDay(sgtToday(), -1) : window.after[1];
              const stale = stamps.some(s => !s || d10(sgtTime(s)) < required) ||
                books.some(b => !markDay(d10(b.book?.updated)) || d10(b.book.updated) < required || d10(b.book.updated) > sgtToday());
              sync = ' · synced ' + stamps.map(s => s ? sgtTime(s) : 'unknown').join(' / ') + (stale ? ' · freshness unverified' : '');
              a = ruleSample(r, books, window.before, true);
              b = ruleSample(r, books, window.after, false);
              b.incomplete ||= stale;
            }
            const dateReview = check.alternative && window.after[1] >= check.alternative;
            const short = check.need ? !dateReview && (b.sample ?? b.n) < check.need : !check.excerpt && !check.subset && window.days < check.days;
            if (dateReview) sync += ' · review cutoff reached';
            const status = short ? 'Too early' : !a.n || !b.n || a.incomplete || b.incomplete ? 'Incomplete comparison' : 'Sample available';
            return `<b>${esc(group.join(' + '))} · ${status}</b>${sync}<div>Before ${a.text}</div><div>After ${b.text}</div>`;
          }));
          if (active()) out.innerHTML = results.join('<br>') + '<div>Descriptive only · no automatic rule judgment.</div>';
        } catch {
          if (active()) out.textContent = 'Before and after unavailable · retry the check.';
        } finally { button.disabled = false; }
      };
    });
  }

  function rulePanel({ r, check, window }, i, rules, today) {
    if (r.status !== 'in_force') return r.status === 'proposed' ? '<div class="small">Proposed · unscored</div>' : '';
    const activated = decided(r), due = markDay(r.review_due) ? r.review_due : null;
    const dates = `Activated ${activated ? sgtTime(r.decided_at) : 'unknown'} · review ${due || 'unknown'}`
      + (due && due <= today ? (due === today ? ' · due today' : ' · review date passed') : '');
    const others = rules.filter(x => x !== r && ['in_force', 'reverted', 'superseded'].includes(x.status)
      && scopes(x).some(k => scopes(r).includes(k)));
    const concurrent = window ? others.filter(x => decided(x) && decided(x) >= window.before[0] && decided(x) <= window.after[1]) : [];
    const changes = concurrent.map(x => `${esc(x.rid)} · ${esc(x.status)} · ${decided(x)}`).join('<br>');
    const compare = !activated ? 'Activation unknown' : !window ? 'No complete observation window'
      : !check ? 'No structured observations for the declared condition' : '';
    const availability = !window || indexFailed || !Array.isArray(state.index?.digests) ? '' : scopes(r).map(model => {
      const dates = [...new Set(datesFor(model))];
      const count = ([a, b]) => dates.filter(d => d >= a && d <= b).length;
      return `${model} ${count(window.before)}/${window.days} before, ${count(window.after)}/${window.days} after`;
    }).join(' · ');
    return `<details class="rule-evidence small">
      <summary>${dates} · ${compare ? 'unscored' : 'compare samples'}</summary>
      <div>Declared outcome and threshold · ${esc(r.revert_if || 'unknown')}</div>
      ${window ? `<div>Before ${window.before.join(' – ')} · after ${window.after.join(' – ')}</div>
        ${availability ? `<div>Edition index coverage · ${availability} · outcomes checked separately</div>` : ''}
        <details><summary>${concurrent.length} overlapping changes · ${others.filter(x => !decided(x)).length} undated</summary>
        Same-scope decisions from the first baseline day through the final comparison day, including intervening dates. Only the latest decision survives.<br>${changes}</details>` : ''}
      ${compare ? `<div>Before and after unavailable · ${compare} · no judgment</div>`
        : `<div>${esc(check.name)} · ${check.excerpt ? 'first 14-day sample' : check.subset ? 'subset only' : check.need ? check.need + ' ' + (check.unit || 'observations') : check.days + ' complete days'}${check.alternative ? ' or ' + check.alternative : ''}</div>
          <button class="ghost small" data-check-rule="${i}">${check.forecasts ? 'Check forecast runs' : check.content ? 'Check parsed coverage' : check.heading ? 'Check headings' : check.prior ? 'Check prior estimates' : check.marker ? 'Check sends and content' : check.timing ? 'Check sends' : 'Check book records'}</button>
          <div aria-live="polite"></div>`}
    </details>`;
  }

  // Review: what the weekly review learned, and the rule changes it proposed. A proposal goes in
  // force at its apply time unless it is opposed by email reply ("oppose Rnn").
  function renderReview(d) {
    const rules = d.rules || [], lessons = d.lessons || [], cands = d.alias_candidates || [];
    const today = sgtToday();
    const entries = rules.map(r => {
      const check = ruleTest(r);
      return { r, check, window: ruleWindow(r, check, today) };
    });
    const rpill = (s) => `<span class="pill ${s === 'in_force' ? 'open' : s === 'proposed' ? 'missed' : 'closed'}">${esc(s.replace('_', ' '))}</span>`;
    const para = (t) => esc(t || '').split(/\n{2,}/).map((p) => `<p>${p.replace(/\n/g, '<br>')}</p>`).join('');
    $('#scoresBody').innerHTML = `
      <h2 class="sec">Rule changes</h2>
      <p class="note">Proposed by the weekly review (Saturday) and put in force on Sunday 20:00 SGT unless you reply "oppose Rnn" to the review email. Both pipelines read the rules in force at the start of every run.</p>
      <p class="note">Before and after · read ${sgtTime(scoreCache.review?.at || Date.now())}. Equal complete days on either side of activation, through yesterday or the declared window or review date. Compare daily linear cards opened and closed inside each window, in booked unit R. Gaps are observed less threshold. Other changes can overlap. Missing evidence stays unscored.</p>
      ${rules.map((r, i) => `<div class="card" style="margin-bottom:10px">
          <div class="row"><b class="mono">${esc(r.rid)}</b> ${rpill(r.status)} <b>${esc(r.title)}</b>
            <span class="muted small">${r.status === 'proposed' ? `applies ${esc(sgt(r.apply_after))}` : r.decided_at ? `${esc(r.status.replace('_', ' '))} ${esc(sgt(r.decided_at))}` : ''} · scope ${esc(r.scope)}</span></div>
          ${rulePanel(entries[i], i, rules, today)}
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
    bindRuleChecks(entries);
  }

  function bindScoreRows(d) {
    document.querySelectorAll('#scoresBody tr.click').forEach((tr) => (tr.onclick = (e) => {
      if (e.target.closest('a')) return;
      const id = tr.dataset.id; state.open.has(id) ? state.open.delete(id) : state.open.add(id);
      if (state.tab === 'questions') renderQuestions(d); else if (state.tab === 'voices') renderVoices(d);
    }));
  }

  window.MacroDeskAppPure = { digestAlert, markAgeLabel }; // pure functions, read by tests/trades_render.cjs
  sb.auth.onAuthStateChange((ev) => {
    if (ev === 'SIGNED_OUT') {
      window.MacroDeskAnalogs?.unmount();
      window.MacroDeskHistory?.clear();
      location.reload();
    }
  });
  boot();
})();
