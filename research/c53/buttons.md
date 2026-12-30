# Dashboard faults at 42c1062

## B1 · An access change can fail silently

In a local signed-in session, open Sources → Countries → Code link access. Block Revoke, then Allow, or return 403. The list comes back with the old settings and no warning. A person can leave access in place believing they revoked it. Also try a successful write followed by an unchanged list. An empty response to either list read raises a script error.

Read back the requested state before confirming. The write itself can legitimately return no body. On uncertainty say “Could not confirm the change. Reopen Countries to check access before trying again.” Keep the access list available if only the visitor log fails.

See `access-write-stale-390.png`, `revoke-offline-390.png`.

<details>
<summary>Proposed diff for B1</summary>

```diff
--- a/site/app.js
+++ b/site/app.js
@@ -626,4 +626,11 @@
     let list;
-    try { list = await sb.rpc('dash_country_visitors').then((r) => { if (r.error) throw r.error; return r.data; }); } catch { box.innerHTML = ''; return; }
+    try {
+      const result = await sb.rpc('dash_country_visitors');
+      if (!result.error) list = result.data;
+    } catch { /* Show the access panel independently. */ }
     if (state.tab !== 'countries') return;
+    if (!Array.isArray(list)) {
+      box.innerHTML = '<p role="alert">Could not load visits. Open Countries again to retry.</p><div id="tradeAccessBox"></div>';
+      return tradeAccess();
+    }
     const when = (t) => new Date(t).toLocaleString('en-GB', { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' });
@@ -636,6 +643,31 @@
   // Owner view only: who asked for the Trades share link, the code to give them, and a Revoke button.
-  async function tradeAccess() {
+  async function tradeAccess(change) {
+    const box = $('#tradeAccessBox');
+    if (SHARE || !box || state.tab !== 'countries') return;
+    const current = () => box.isConnected && state.tab === 'countries';
+    const note = document.createElement('p');
+    note.setAttribute('role', 'status');
+    note.textContent = change ? 'Saving and checking access…' : 'Checking access…';
+    box.prepend(note);
     let list;
-    try { list = await sb.rpc('dash_trade_access_list').then((r) => { if (r.error) throw r.error; return r.data; }); } catch { return; }
-    const box = $('#tradeAccessBox'); if (!box || state.tab !== 'countries') return;
+    try {
+      if (change) {
+        box.querySelectorAll('button[data-acc]').forEach(b => { b.disabled = true; });
+        const saved = await sb.rpc('dash_trade_access_set', change);
+        if (saved.error) throw saved.error;
+      }
+      const result = await sb.rpc('dash_trade_access_list');
+      list = result.data;
+      if (result.error || !Array.isArray(list)) throw new Error();
+      if (change && !list.some(v => String(v.id) === change.p_id && v.state === change.p_state)) throw new Error();
+    } catch {
+      if (current()) {
+        note.setAttribute('role', 'alert');
+        note.textContent = change ? 'Could not confirm the change. Reopen Countries to check access before trying again.'
+          : 'Could not load access settings. Open Countries again to retry.';
+        box.replaceChildren(note);
+      }
+      return;
+    }
+    if (!current()) return;
     const when = (t) => new Date(t).toLocaleString('en-GB', { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' });
@@ -647,3 +679,12 @@
       <p class="muted small">Give the code only to the person you expect. A device opens a Trades, whole-dashboard, Themes or Technicals scan link only after its code is typed in; Revoke cuts it off.</p></details>`;
-    box.querySelectorAll('button[data-acc]').forEach((b) => (b.onclick = async () => { b.disabled = true; await sb.rpc('dash_trade_access_set', { p_id: b.dataset.acc, p_state: b.dataset.to }); tradeAccess(); }));
+    if (change) {
+      note.textContent = change.p_state === 'revoked' ? 'Access revoked.' : 'Access granted.';
+      box.prepend(note);
+      box.querySelector('details').open = true;
+    }
+    box.querySelectorAll('button[data-acc]').forEach(b => {
+      b.onclick = () => {
+        if (!b.disabled && current()) tradeAccess({ p_id: b.dataset.acc, p_state: b.dataset.to });
+      };
+    });
   }
```

</details>

## B2 · Two taps can spend two code attempts

On a local Trades link, let access request a name and then a code. Hold each response and press Open twice. Each form sends two calls. The server counts failed guesses and locks at five (`035_share_code_length.sql`). A short code already stops locally. A wrong full-length code receives a distinct correction.

Try spaces alone at either name prompt. The form stays put without explaining why. Disconnect during the initial check or either submit. Even a valid link is called inactive. The first check can also show the navigation and Sign out while approval is pending. This test established a visible shell only. The full-dashboard and Themes index requests also misreport transport failures as inactive links.

Keep the desk hidden until checks finish, accept one submission and show “Checking the code…” or “Enter your name to continue.” Reserve the inactive-link message for explicit denial. For an unreadable result, direct the visitor to the original link because the page strips its credential from the address bar.

See `code-offline-390.png`, `access-hold-390.png`, `spaces-keyed-390.png`, `share-expired-390.png`.

<details>
<summary>Proposed diff for B2</summary>

```diff
--- a/site/app.js
+++ b/site/app.js
@@ -237,5 +237,5 @@
         const name = $('#visitorName').value.replace(/\s+/g, ' ').trim().slice(0, 60);
-        if (!name) return;
+        if (!name) { $('#nameMsg').textContent = 'Enter your name to continue.'; return; }
         store('visitorName', name);
-        $('#nameGate').hidden = true; $('#app').hidden = false;
+        $('#nameGate').hidden = true;
         show(name); log(name); resolve();
@@ -253,3 +253,8 @@
     }
-    const call = (fn, extra) => sb.rpc(fn, { p_k: shareKey, p_device: tradesDevice, ...extra }).then((r) => { if (r.error) throw r.error; return r.data; });
+    const call = async (fn, extra) => {
+      const r = await sb.rpc(fn, { p_k: shareKey, p_device: tradesDevice, ...extra });
+      if (r.error?.message === 'not authorised') return 'denied';
+      if (r.error) throw r.error;
+      return r.data;
+    };
     const stop = (msg) => { $('#app').hidden = true; $('#nameGate').hidden = true; $('#codeGate').hidden = false; $('#codeForm').innerHTML = `<h1>Macro Desk</h1><p class="muted">${msg}</p>`; return false; };
@@ -257,3 +262,6 @@
     let name = (store('visitorName') || '').trim(), st;
-    try { st = await call(ACC, { p_name: name }); } catch { return stop('This link is not active.'); }
+    $('#shareStatus').hidden = false;
+    try { st = await call(ACC, { p_name: name }); }
+    catch { st = 'unknown'; }
+    finally { $('#shareStatus').hidden = true; }
     if (st === 'name') {
@@ -264,5 +272,14 @@
           e.preventDefault();
+          const button = $('#nameForm button');
+          if (button.disabled) return;
           name = $('#visitorName').value.replace(/\s+/g, ' ').trim().slice(0, 60);
-          if (!name) return;
-          try { const r = await call(ACC, { p_name: name }); store('visitorName', name); $('#nameGate').hidden = true; resolve(r); } catch { resolve('error'); }
+          if (!name) { $('#nameMsg').textContent = 'Enter your name to continue.'; return; }
+          button.disabled = true;
+          $('#nameMsg').textContent = 'Checking access…';
+          try {
+            const r = await call(ACC, { p_name: name });
+            if (r === 'pending' || r === 'approved') store('visitorName', name);
+            $('#nameGate').hidden = true;
+            resolve(r);
+          } catch { resolve('unknown'); }
         };
@@ -278,2 +295,4 @@
           // Spaces and hyphens are dropped; a code that cannot be right is stopped here and does not use up a try.
+          const button = $('#codeForm button');
+          if (button.disabled) return;
           const code = $('#visitorCode').value.replace(/[^a-z0-9]/gi, '').toUpperCase();
@@ -281,2 +300,4 @@
           if (/[01ILO]/.test(code)) { $('#codeMsg').textContent = 'The code has no 0, O, 1, I or L. Check it and try again.'; return; }
+          button.disabled = true;
+          $('#codeMsg').textContent = 'Checking the code…';
           try {
@@ -285,3 +306,4 @@
             resolve(r);
-          } catch { resolve('error'); }
+          } catch { resolve('unknown'); }
+          finally { button.disabled = false; }
         };
@@ -289,4 +311,6 @@
     }
-    if (st !== 'approved') return stop(DEAD[st] || 'This link is not active.');
-    $('#codeGate').hidden = true; $('#app').hidden = false;
+    if (st === 'denied') return stop('This link is not active. Ask for a new link.');
+    if (st !== 'approved') return stop(Object.hasOwn(DEAD, st) ? DEAD[st]
+      : 'Could not check access. Check your connection and reopen the original link.');
+    $('#codeGate').hidden = true;
     const t = $('#visitorTag'); t.textContent = name || 'Guest'; t.hidden = false;
@@ -301,3 +325,3 @@
     }
-    $('#login').hidden = true; $('#app').hidden = ANALOGS;
+    $('#login').hidden = true; $('#app').hidden = true;
     if (SCAN) { document.title = 'Technicals scan'; document.querySelectorAll('.login-card h1, .brand').forEach((h) => (h.textContent = 'Technicals scan')); }
@@ -312,8 +336,19 @@
     $('#signout').hidden = true;
-    if (ALL) {
-      try { state.index = await rpc('dash_index'); indexAt = Date.now(); } catch (e) {
-        $('#themesBody').innerHTML = '<div class="card empty">This link is not active.</div>'; return;
+    if (ALL || SHARE === 'themes') {
+      const status = $('#shareStatus');
+      status.hidden = false;
+      try {
+        const index = await rpc('dash_index');
+        if (!Array.isArray(index?.digests)) throw new Error();
+        state.index = index;
+        indexAt = Date.now();
+      } catch (e) {
+        status.textContent = e?.message === 'not authorised' ? 'This link is not active. Ask for a new link.'
+          : 'Could not load this page. Check your connection and reopen the original link.';
+        return;
       }
-      syncChrome(); samePlace(); render(); return;
-    }
+      status.hidden = true;
+    }
+    $('#app').hidden = false;
+    if (ALL) { syncChrome(); samePlace(); render(); return; }
     document.querySelectorAll(TAB_BUTTONS).forEach((b) => { b.hidden = b.dataset.tab !== (SCAN ? 'technicals' : SHARE); });
@@ -328,7 +363,2 @@
     if (state.model === 'gemini' && SHARE !== 'trades' && !TH) state.model = 'fable';
-    if (SHARE === 'themes') {
-      try { state.index = await rpc('dash_index'); indexAt = Date.now(); } catch (e) {
-        $('#themesBody').innerHTML = '<div class="card empty">This link is not active.</div>'; return;
-      }
-    }
     shareReady = SHARE === 'trades' || SHARE === 'grok';
--- a/site/index.html
+++ b/site/index.html
@@ -38,2 +38,3 @@
     <label>Your name <input id="visitorName" maxlength="60" autocomplete="name" required></label>
+    <p id="nameMsg" role="status"></p>
     <div class="row"><button type="submit" class="primary">Open</button></div>
@@ -47,3 +48,3 @@
     <label>Code <input id="visitorCode" maxlength="12" autocomplete="off" autocapitalize="characters" spellcheck="false" required style="letter-spacing:.3em;text-transform:uppercase"></label>
-    <div id="codeMsg" class="muted small"></div>
+    <div id="codeMsg" role="status" class="muted small"></div>
     <div class="row"><button type="submit" class="primary">Open</button></div>
@@ -52,2 +53,3 @@

+<div id="shareStatus" class="login" role="status" hidden>Checking access…</div>
 <div id="app" hidden>
```

</details>

## B3 · Sign-in errors can send the owner to the wrong remedy

With a synthetic session, make `dash_index` return an expired-token 401, go offline or send malformed JSON. All three blame the allow-list. A 200 with no body advances without a usable index. Rejecting refresh returns a bare sign-in screen. Hold refresh for 31 seconds and the page stays blank.

On the login screen double-submit Sign in or Create password before the response arrives. Both send two calls. A wrong password is rejected, but a broken response exposes parser text or an empty error object. Fail only the Sign out request, then allow the reload to succeed. The desk reopens without warning. The handler ignores the sign-out result.

Keep one request in flight, distinguish an expired session from a server refusal and check the returned session. Warn “You may still be signed in” if sign-out is uncertain and offer an explicit retry.

See `index-expired-390.png`, `session-hold-390.png`, `login-empty-390.png`, `create-double-390.png`, `logout-offline-390.png`.

<details>
<summary>Proposed diff for B3</summary>

```diff
--- a/site/app.js
+++ b/site/app.js
@@ -205,11 +205,41 @@
     if (SHARE) return bootShare();
-    const { data } = await sb.auth.getSession();
-    if (!data.session) { $('#login').hidden = false; $('#app').hidden = true; return; }
-    $('#login').hidden = true; $('#app').hidden = false;
+    const status = $('#sessionStatus');
+    $('#login').hidden = true;
+    status.hidden = false;
+    const showLogin = message => {
+      status.hidden = true;
+      $('#app').hidden = true;
+      $('#login').hidden = false;
+      $('#loginMsg').textContent = message;
+    };
+    let session, timer;
     try {
-      [state.index] = await Promise.all([rpc('dash_index'), loadPages()]); indexAt = Date.now();
+      const limit = new Promise((_, reject) => { timer = setTimeout(() => reject(new Error()), 20000); });
+      const result = await Promise.race([sb.auth.getSession(), limit]);
+      if (result.error) throw result.error;
+      session = result.data.session;
+    } catch { return showLogin('Could not check your session. Please sign in again.'); }
+    finally { clearTimeout(timer); }
+    if (!session) return showLogin('Sign in to continue. An earlier session may have expired.');
+    status.textContent = 'Opening the dashboard…';
+    try {
+      const [index] = await Promise.all([rpc('dash_index'), loadPages()]);
+      if (!Array.isArray(index?.digests)) throw new Error();
+      state.index = index;
+      indexAt = Date.now();
     } catch (e) {
-      $('#themesBody').innerHTML = `<div class="card empty">Signed in as ${esc(data.session.user.email)}, but this account is not on the allow-list.</div>`;
+      if (e?.code === 'PGRST301' || /JWT expired/i.test(e?.message))
+        return showLogin('Your session expired. Please sign in again.');
+      showLogin(e?.message === 'not authorised'
+        ? 'This account does not have access. Sign in with another account or sign out.'
+        : 'Could not load your dashboard. Reload the page to try again, or sign out.');
+      const exit = document.createElement('button');
+      exit.type = 'button';
+      exit.textContent = 'Sign out';
+      exit.onclick = signOut;
+      $('#loginMsg').append(' ', exit);
       return;
     }
+    status.hidden = true;
+    $('#app').hidden = false;
     syncChrome(); samePlace(); render();
@@ -337,20 +367,61 @@
   }
-  $('#loginForm').onsubmit = async (e) => {
-    e.preventDefault();
-    $('#loginMsg').textContent = 'Signing in…';
-    const { error } = await sb.auth.signInWithPassword({ email: $('#email').value.trim(), password: $('#password').value });
-    $('#loginMsg').textContent = error ? error.message : '';
-    if (!error) boot();
+  let authBusy = false;
+  const credentials = async create => {
+    if (authBusy || !$('#loginForm').reportValidity()) return;
+    const account = { email: $('#email').value.trim(), password: $('#password').value };
+    const buttons = $('#loginForm').querySelectorAll('button');
+    const msg = $('#loginMsg');
+    authBusy = true;
+    buttons.forEach(b => { b.disabled = true; });
+    msg.textContent = create ? 'Creating your account…' : 'Signing in…';
+    try {
+      const result = create
+        ? await sb.auth.signUp({ ...account, options: { emailRedirectTo: location.origin } })
+        : await sb.auth.signInWithPassword(account);
+      if (result.error) throw result.error;
+      if (create) {
+        if (!result.data?.user?.id) throw new Error();
+        msg.textContent = 'Check your inbox for a confirmation link. Then sign in here.';
+      } else {
+        if (!result.data?.session?.user) throw new Error();
+        await boot();
+      }
+    } catch (e) {
+      msg.textContent = /invalid login credentials/i.test(e?.message) ? 'Email or password did not match. Try again.'
+        : /email not confirmed/i.test(e?.message) ? 'Open the confirmation link in your email, then sign in.'
+        : create ? 'Could not confirm account creation. Check your inbox before trying again.'
+        : 'Could not sign in. Check your connection and try again.';
+    } finally {
+      authBusy = false;
+      buttons.forEach(b => { b.disabled = false; });
+    }
   };
-  $('#signupBtn').onclick = async () => {
-    const email = $('#email').value.trim(), password = $('#password').value;
-    if (!email || password.length < 8) { $('#loginMsg').textContent = 'Enter your email and a password of 8+ characters first.'; return; }
-    const { error } = await sb.auth.signUp({ email, password, options: { emailRedirectTo: location.origin } });
-    $('#loginMsg').textContent = error ? error.message : 'Account created. If a confirmation email arrives, open its link once, then sign in here.';
-  };
-  $('#signout').onclick = async () => {
-    await sb.auth.signOut();
-    window.MacroDeskAnalogs?.unmount();
-    location.reload();
-  };
+  $('#loginForm').onsubmit = e => { e.preventDefault(); credentials(false); };
+  $('#signupBtn').onclick = () => credentials(true);
+  async function signOut() {
+    if (authBusy) return;
+    authBusy = true;
+    $('#app').hidden = true;
+    $('#login').hidden = false;
+    const msg = $('#loginMsg');
+    $('#loginForm').querySelectorAll('input,button').forEach(x => { x.disabled = true; });
+    $('#password').value = '';
+    msg.textContent = 'Signing out…';
+    try {
+      const result = await sb.auth.signOut();
+      if (result.error) throw result.error;
+      window.MacroDeskAnalogs?.unmount();
+      location.reload();
+    } catch {
+      authBusy = false;
+      msg.textContent = 'You may still be signed in. Reconnect and try again before leaving this device.';
+      const retry = document.createElement('button');
+      retry.type = 'button';
+      retry.textContent = 'Try signing out again';
+      retry.onclick = signOut;
+      msg.append(' ', retry);
+      retry.focus();
+    }
+  }
+  $('#signout').onclick = signOut;

--- a/site/index.html
+++ b/site/index.html
@@ -19,2 +19,3 @@
 <body>
+<div id="sessionStatus" class="login" role="status" hidden>Checking your session…</div>
 <div id="login" class="login" hidden>
@@ -29,3 +30,3 @@
     </div>
-    <p id="loginMsg" class="muted small"></p>
+    <p id="loginMsg" class="muted small" role="status"></p>
   </form>
```

</details>

## B4 · A slow connection can leave the page waiting

Start signed in on Health. Hold each next tab’s data request open and advance the browser’s page timers by 31 seconds. At both widths, 26 of 31 initial views still display a loading message. For example, try YouTube, History or Studies. Trades has the separate display fault in B5. A rejected request or a browser-reported timeout exercises a different path.

The proposed 20-second limit is a starting point for interactive requests. Retain earlier cancellation and cover response-body reads. Let the existing failure screens or the other fixes below explain the result. Do not replay a write.

See `youtube-hold-390.png`, `history-hold-390.png`.

<details>
<summary>Proposed diff for B4</summary>

```diff
--- a/site/altdata.js
+++ b/site/altdata.js
@@ -464,3 +464,3 @@
     el.innerHTML = '<div class="muted">Loading alternative data…</div>';
-    fetch(URL_ + '?t=' + Math.floor(Date.now() / 600000), { credentials: 'omit', cache: 'no-cache' })
+    (window.MacroDeskRead || fetch)(URL_ + '?t=' + Math.floor(Date.now() / 600000), { credentials: 'omit', cache: 'no-cache' })
       .then((r) => { if (!r.ok) throw new Error('HTTP ' + r.status); return r.json(); })
--- a/site/app.js
+++ b/site/app.js
@@ -15,3 +15,15 @@
   const cfg = window.DASH_CONFIG;
-  const sb = window.supabase.createClient(cfg.supabaseUrl, cfg.supabaseKey, { auth: { persistSession: true } });
+  function readWithLimit(input, options = {}) {
+    const stop = new AbortController(), signal = options.signal || input.signal;
+    const cancel = () => stop.abort();
+    if (signal?.aborted) cancel();
+    else signal?.addEventListener('abort', cancel, { once: true });
+    // Keep the limit active while the caller consumes the response body.
+    setTimeout(() => { signal?.removeEventListener('abort', cancel); cancel(); }, 20000);
+    return fetch(input, { ...options, signal: stop.signal });
+  }
+  window.MacroDeskRead = readWithLimit;
+  const sb = window.supabase.createClient(cfg.supabaseUrl, cfg.supabaseKey, {
+    auth: { persistSession: true }, global: { fetch: readWithLimit }
+  });
   const $ = (s) => document.querySelector(s);
--- a/site/asiaflows.js
+++ b/site/asiaflows.js
@@ -25,3 +25,3 @@
   async function get(file, signal) {
-    const res = await fetch(URL_ + file + '?t=' + Math.floor(Date.now() / 600000), {
+    const res = await (window.MacroDeskRead || fetch)(URL_ + file + '?t=' + Math.floor(Date.now() / 600000), {
       credentials: 'omit', cache: 'no-cache', redirect: 'error', referrerPolicy: 'no-referrer', signal,
--- a/site/cftc.js
+++ b/site/cftc.js
@@ -457,3 +457,3 @@
         pending = true;
-        fetch(BASE + 'hist.json?v=' + encodeURIComponent(data.meta.generated), { credentials: 'omit' })
+        (window.MacroDeskRead || fetch)(BASE + 'hist.json?v=' + encodeURIComponent(data.meta.generated), { credentials: 'omit' })
           .then((r) => { if (!r.ok) throw new Error('HTTP ' + r.status); return r.json(); })
@@ -472,3 +472,3 @@
     el.innerHTML = '<div class="muted">Loading CFTC positioning…</div>';
-    fetch(BASE + 'cftc.json?t=' + Math.floor(Date.now() / 600000), { credentials: 'omit', cache: 'no-cache' })
+    (window.MacroDeskRead || fetch)(BASE + 'cftc.json?t=' + Math.floor(Date.now() / 600000), { credentials: 'omit', cache: 'no-cache' })
       .then((r) => { if (!r.ok) throw new Error('HTTP ' + r.status); return r.json(); })
--- a/site/chart-data.js
+++ b/site/chart-data.js
@@ -10,3 +10,3 @@
     if (shareKey && device) body.share = {key: shareKey, device};
-    const response = await fetch(path, {
+    const response = await (window.MacroDeskRead || fetch)(path, {
       method: 'POST', headers, body: JSON.stringify(body), cache: 'no-store',
@@ -37,3 +37,3 @@
       const query = meta ? '?' + new URLSearchParams({id:meta.id, sha:meta.sha256}) : '';
-      const response = await fetch('/api/history/read' + query, {
+      const response = await (window.MacroDeskRead || fetch)('/api/history/read' + query, {
         headers:{Authorization:'Bearer ' + session.access_token}, cache:'no-store',
--- a/site/countries.js
+++ b/site/countries.js
@@ -432,3 +432,3 @@
   const slug = (c) => c.toLowerCase().replace(/[^a-z]+/g, '_').replace(/^_|_$/g, '');
-  const loadHist = (c) => (histCache[c] ||= fetch(HIST_URL + slug(c) + '.json', { cache: 'no-cache' })
+  const loadHist = (c) => (histCache[c] ||= (window.MacroDeskRead || fetch)(HIST_URL + slug(c) + '.json', { cache: 'no-cache' })
     .then((x) => { if (!x.ok) throw new Error(`HTTP ${x.status}`); return x.json(); }).catch((e) => { delete histCache[c]; throw e; }));
@@ -540,3 +540,3 @@
     if (data && !failed && checkedDay === todaySgt() && Date.now() - checkedAt < refreshMs) return data;
-    if (!loading) loading = fetch(URL, { cache: 'no-cache' }).then((x) => { if (!x.ok) throw new Error(`HTTP ${x.status}`); return x.json(); })
+    if (!loading) loading = (window.MacroDeskRead || fetch)(URL, { cache: 'no-cache' }).then((x) => { if (!x.ok) throw new Error(`HTTP ${x.status}`); return x.json(); })
       .then((j) => {
--- a/site/drivers.js
+++ b/site/drivers.js
@@ -446,7 +446,7 @@
     // Keep the dollar report independent of the Technicals response time.
-    const ratesP = window.MacroDeskRealRates && fetch(RATES_URL + bust, {credentials:'omit', cache:'no-cache'})
+    const ratesP = window.MacroDeskRealRates && (window.MacroDeskRead || fetch)(RATES_URL + bust, {credentials:'omit', cache:'no-cache'})
       .then(r => r.ok ? r.json() : null).catch(() => null);
-    const lagP = fetch(LAG_URL + bust, { credentials: 'omit', cache: 'no-cache' })
+    const lagP = (window.MacroDeskRead || fetch)(LAG_URL + bust, { credentials: 'omit', cache: 'no-cache' })
       .then((r) => (r.ok ? r.json() : null)).catch(() => null);
-    fetch(URL + '?t=' + Math.floor(Date.now() / 300000), { credentials: 'omit', cache: 'no-cache' })
+    (window.MacroDeskRead || fetch)(URL + '?t=' + Math.floor(Date.now() / 300000), { credentials: 'omit', cache: 'no-cache' })
       .then((r) => { if (!r.ok) throw new Error('HTTP ' + r.status); return r.json(); })
--- a/site/history.js
+++ b/site/history.js
@@ -696,3 +696,3 @@
       const query = meta ? '?' + new URLSearchParams({id: meta.id, sha: meta.sha256}) : '';
-      const r = await fetch('/api/history/read' + query, {
+      const r = await (window.MacroDeskRead || fetch)('/api/history/read' + query, {
         headers: {Authorization: 'Bearer ' + s.access_token}, cache: 'no-store',
--- a/site/hybrid.js
+++ b/site/hybrid.js
@@ -31,3 +31,3 @@
     if (version && cache.has(url)) return cache.get(url);
-    const task=fetch(url,{cache:'no-cache',credentials:'omit'}).then(async r=>{
+    const task=(window.MacroDeskRead || fetch)(url,{cache:'no-cache',credentials:'omit'}).then(async r=>{
       if (!r.ok) throw Error('HTTP '+r.status);
--- a/site/miltonberg.js
+++ b/site/miltonberg.js
@@ -144,3 +144,3 @@
       try {
-        const r = await fetch(`${URL_}?t=${Math.floor(Date.now() / 600000)}`, { cache: 'no-store' });
+        const r = await (window.MacroDeskRead || fetch)(`${URL_}?t=${Math.floor(Date.now() / 600000)}`, { cache: 'no-store' });
         if (!r.ok) throw new Error(`HTTP ${r.status}`);
--- a/site/nextdays-history.js
+++ b/site/nextdays-history.js
@@ -121,3 +121,3 @@
   url.searchParams.set('t', Math.floor(Date.now() / 300e3));
-  const res = await fetch(url, {signal: request.signal, cache: 'no-cache',
+  const res = await (window.MacroDeskRead || fetch)(url, {signal: request.signal, cache: 'no-cache',
     credentials: 'omit', redirect: 'error', referrerPolicy: 'no-referrer'});
--- a/site/seasonality.js
+++ b/site/seasonality.js
@@ -27,3 +27,3 @@
         const hash = meta?.sha256?.[name];
-        const req = fetch(BASE + name + '?t=' + (hash || build), { credentials: 'omit', cache: 'no-cache' })
+        const req = (window.MacroDeskRead || fetch)(BASE + name + '?t=' + (hash || build), { credentials: 'omit', cache: 'no-cache' })
           .then(async r => {
@@ -722,3 +722,3 @@
           body.innerHTML = '<div class="muted">Loading…</div>';
-          const sp = fetch(STORIES + '?t=' + Date.now(), { credentials: 'omit', cache: 'no-cache' }).then((r) => (r.ok ? r.json() : null)).catch(() => null);
+          const sp = (window.MacroDeskRead || fetch)(STORIES + '?t=' + Date.now(), { credentials: 'omit', cache: 'no-cache' }).then((r) => (r.ok ? r.json() : null)).catch(() => null);
           Promise.all([read('screen.json'), sp]).then(([sc, stories]) => {
--- a/site/technicals.js
+++ b/site/technicals.js
@@ -91,3 +91,3 @@
     const url = BASE + path + (build ? '?v=' + encodeURIComponent(build) : '');
-    const response = await fetch(url, {cache: 'no-cache', credentials: 'omit', signal});
+    const response = await (window.MacroDeskRead || fetch)(url, {cache: 'no-cache', credentials: 'omit', signal});
     if (!response.ok) throw Error('HTTP ' + response.status);
@@ -191,3 +191,3 @@
       h4doc = null;
-      h4Ready = fetch(H4_URL, {cache:'no-cache', credentials:'omit'}).then(r => { if (!r.ok) throw Error('HTTP ' + r.status); return r.json(); })
+      h4Ready = (window.MacroDeskRead || fetch)(H4_URL, {cache:'no-cache', credentials:'omit'}).then(r => { if (!r.ok) throw Error('HTTP ' + r.status); return r.json(); })
         .then(d => {
--- a/site/trend.js
+++ b/site/trend.js
@@ -128,3 +128,3 @@
   const TL_URL = 'https://raw.githubusercontent.com/mayank201181/Claudemacrotrades/trend-data/labels.json';
-  const fetchLabels = () => fetch(TL_URL, { cache: 'no-cache', credentials: 'omit' })
+  const fetchLabels = () => (window.MacroDeskRead || fetch)(TL_URL, { cache: 'no-cache', credentials: 'omit' })
     .then((r) => (r.ok ? r.json() : Promise.reject(new Error(`labels.json ${r.status}`))));
@@ -354,3 +354,3 @@
   const ui = { view:'read', group:'all', search:'', order:'score', desc:true, more:false };
-  const readFile = name => fetch(TL_URL.replace('labels.json',name),{cache:'no-cache',credentials:'omit'})
+  const readFile = name => (window.MacroDeskRead || fetch)(TL_URL.replace('labels.json',name),{cache:'no-cache',credentials:'omit'})
     .then(r=>{ if (!r.ok) throw Error(name); return r.json(); });
@@ -817,3 +817,3 @@
     let h4Request;
-    const loadH4 = () => h4Request ||= fetch(H4_URL, {cache:'no-cache', credentials:'omit'})
+    const loadH4 = () => h4Request ||= (window.MacroDeskRead || fetch)(H4_URL, {cache:'no-cache', credentials:'omit'})
       .then(r => r.ok ? r.json() : null).catch(() => null);
--- a/site/vol.js
+++ b/site/vol.js
@@ -83,3 +83,3 @@
       if(path==='attention.json'&&AbortSignal.timeout)options.signal=AbortSignal.timeout(8000);
-      const task=fetch(url,options).then(async r=>{
+      const task=(window.MacroDeskRead || fetch)(url,options).then(async r=>{
         if(!r.ok)throw Error('HTTP '+r.status+' for '+path);const d=await r.json();
```

</details>

## B5 · Trade statistics hide the error and Retry

Open Analytics → Trades on ITD. Fail `dash_trades`, return 401 or send a blank or malformed response. Statistics stay blank. The message and Retry are inside the hidden trade list. Switch to the list to see the difference. The initial loading indicator is hidden too.

Put the progress message and “Could not load trades” in the visible panel. Keep the existing Retry action.

See `trades-offline-390.png`, `trades-empty-390.png`.

<details>
<summary>Proposed diff for B5</summary>

```diff
--- a/site/app.js
+++ b/site/app.js
@@ -509,3 +509,3 @@
     if (still()) { keepPage(); return; }
-    const body = $('#'+tab+'Body');
+    const body = tab === 'trades' && state.tview === 'stats' ? $('#analytics') : $('#'+tab+'Body');
     body.innerHTML = `<div class="card empty" role="alert">Could not load ${tab} at ${sgtTime(Date.now())}. <button id="retry-${tab}">Retry</button></div>`;
@@ -1346,3 +1346,6 @@
       if ($('#periodNote')) $('#periodNote').textContent = '';
-      $('#tradesBody').innerHTML = '<div class="muted">Loading…</div>';
+      syncTradeView();
+      $('#tradesBody').textContent = '';
+      $(state.tview === 'stats' ? '#analytics' : '#tradesBody').innerHTML =
+        '<div class="muted" role="status">Loading trades…</div>';
     }
@@ -1369,2 +1372,3 @@
       syncPeriod({});
+      $('#analytics').textContent = '';
       $('#periodNote').textContent = 'YTD unavailable';
```

</details>

## B6 · A full share can open on an empty page

In the same browser, leave the signed-in desk on Themes (`debates`). Open a local full-dashboard share and finish the name and code prompts. The saved tab is unavailable in this view. The page opens with no visible selection or content.

Open News instead when the saved selection is owner-only. This uses the current fallback for older editions and requires no extra warning.

See `share-remembered-390.png`.

<details>
<summary>Proposed diff for B6</summary>

```diff
--- a/site/app.js
+++ b/site/app.js
@@ -62,3 +62,3 @@
   if (!SHARE) { state.page = [...DAILY, 'opus'].includes(visit()) ? visit() : DAILY[0]; state.old = picked('older', ['fable', 'gemini'], 'fable'); state.book = picked('model', BOOKS, 'fable'); }
-  else if (PAGE_TABS.includes(state.tab)) state.tab = 'themes';
+  else if (PAGE_TABS.includes(state.tab) || state.tab === 'debates') state.tab = 'themes';
   const onThemes = () => PAGE_TABS.includes(state.tab), ownThemes = () => !SHARE && onThemes();
```

</details>

## B7 · Sorting and several detail rows require a pointer

On Trades → Trades, Tab through the header and rows. A column filter can take focus, while the sort header and detail rows cannot. Compare a pointer activation. Repeat on Trend headers, Country releases and Seasonality instrument names. The same click-only pattern appears in Asia flows, Alt data, CFTC, Drivers, Positioning, Questions, Voices and History curve readouts.

Make those actions focusable, support Enter and Space, and preserve native link and filter actions inside the row. Keep focus on a matching control when a sort redraws the table.

See `trades-_data_v_list_-390.png`.

<details>
<summary>Proposed diff for B7</summary>

```diff
--- a/site/altdata.js
+++ b/site/altdata.js
@@ -460,3 +460,3 @@
       el.querySelector('#altRefresh').onclick = () => { data = null; render(el, deps); };
-      el.querySelectorAll('tr.click[data-id]').forEach((tr) => (tr.onclick = () => { const id = tr.dataset.id; open.has(id) ? open.delete(id) : open.add(id); draw(); }));
+      el.querySelectorAll('tr.click[data-id]').forEach((tr) => (tr.tabIndex = 0, tr.onclick = () => { const id = tr.dataset.id; open.has(id) ? open.delete(id) : open.add(id); draw(); }));
     };
--- a/site/app.js
+++ b/site/app.js
@@ -79,2 +79,18 @@
   const groupOf = (tab) => Object.keys(GROUPS).find((g) => GROUPS[g].tabs.includes(tab)) || null;
+
+  document.addEventListener('keydown', event => {
+    const el = event.target;
+    if (event.defaultPrevented || event.altKey || event.metaKey || event.ctrlKey ||
+        (event.key !== 'Enter' && event.key !== ' ') || el.tabIndex !== 0 ||
+        !el.matches('tr.click, th.sortable, th.tl-th, b.tl-name, .cty-row, .ss-id, .history-curves tbody tr')) return;
+    event.preventDefault();
+    if (event.repeat) return;
+    const root = el.closest('section, dialog') || document;
+    const key = ['sort','id','gk','k','sid','pick','jump'].find(k => Object.hasOwn(el.dataset,k));
+    el.click();
+    if (key && !el.isConnected) {
+      const peers = root.querySelectorAll(el.localName + '[data-' + key + ']');
+      Array.from(peers).find(x => x.dataset[key] === el.dataset[key] && x.tabIndex === 0)?.focus({preventScroll:true});
+    }
+  });

@@ -2234,3 +2250,3 @@
     if (DESK_OK()) fillCardExtras();
-    document.querySelectorAll('#tradesBody th[data-sort]').forEach((th) => (th.onclick = () => {
+    document.querySelectorAll('#tradesBody th[data-sort]').forEach((th) => (th.tabIndex = 0, th.onclick = () => {
       const k = th.dataset.sort, cur = state.tsort;
@@ -2458,3 +2474,3 @@
   function bindRows(data) {
-    document.querySelectorAll('#tradesBody tr.click').forEach((tr) => (tr.onclick = (e) => {
+    document.querySelectorAll('#tradesBody tr.click').forEach((tr) => (tr.tabIndex = 0, tr.onclick = (e) => {
       if (e.target.closest('a')) return;
@@ -2947,3 +2963,3 @@
   function bindScoreRows(d) {
-    document.querySelectorAll('#scoresBody tr.click').forEach((tr) => (tr.onclick = (e) => {
+    document.querySelectorAll('#scoresBody tr.click').forEach((tr) => (tr.tabIndex = 0, tr.onclick = (e) => {
       if (e.target.closest('a')) return;
--- a/site/asiaflows.js
+++ b/site/asiaflows.js
@@ -289,3 +289,3 @@
       });
-      el.querySelectorAll('tr.click[data-id]').forEach((tr) => (tr.onclick = () => { const id = tr.dataset.id; open.has(id) ? open.delete(id) : open.add(id); draw(); }));
+      el.querySelectorAll('tr.click[data-id]').forEach((tr) => (tr.tabIndex = 0, tr.onclick = () => { const id = tr.dataset.id; open.has(id) ? open.delete(id) : open.add(id); draw(); }));
       // A delayed rank, publisher cutoff or lookback change can replace the original button.
--- a/site/cftc.js
+++ b/site/cftc.js
@@ -433,3 +433,3 @@
       el.querySelector('#cfRefresh').onclick = () => { data = null; hist = null; render(el, deps); };
-      el.querySelectorAll('tr.click[data-id]').forEach((tr) => (tr.onclick = () => {
+      el.querySelectorAll('tr.click[data-id]').forEach((tr) => (tr.tabIndex = 0, tr.onclick = () => {
         const id = tr.dataset.id; open.has(id) ? open.delete(id) : open.add(id); draw();
--- a/site/countries.js
+++ b/site/countries.js
@@ -618,3 +618,3 @@
       }));
-      el.querySelectorAll('.cty-row').forEach((row) => (row.onclick = (event) => {
+      el.querySelectorAll('.cty-row').forEach((row) => (row.tabIndex = 0, row.onclick = (event) => {
         if (event?.target?.closest?.('a')) return;
--- a/site/drivers.js
+++ b/site/drivers.js
@@ -425,3 +425,3 @@
       </ul></details>`;
-    el.querySelectorAll('tr.click[data-k]').forEach((tr) => (tr.onclick = () => { openKey = openKey === tr.dataset.k ? null : tr.dataset.k; draw(el, d, deps); }));
+    el.querySelectorAll('tr.click[data-k]').forEach((tr) => (tr.tabIndex = 0, tr.onclick = () => { openKey = openKey === tr.dataset.k ? null : tr.dataset.k; draw(el, d, deps); }));
     el.querySelectorAll('.dv-chips button').forEach((b) => (b.onclick = () => { store('drivers.group', b.dataset.g); draw(el, d, deps); }));
--- a/site/history-curves.js
+++ b/site/history-curves.js
@@ -399,3 +399,3 @@
         columns.map(c => '<td>' + pct(c.values[i]) + '</td>').join('') + '</tr>').join('');
-      $('tbody').querySelectorAll('tr').forEach((r,i) => { r.onclick = () => readout(i); });
+      $('tbody').querySelectorAll('tr').forEach((r,i) => { r.tabIndex = 0; r.onclick = () => readout(i); });
       readout(Math.max(0,legs.findIndex(x => x.meta.id === meta.id)));
--- a/site/positioning.js
+++ b/site/positioning.js
@@ -403,3 +403,3 @@
       el.querySelector('#posRefresh').onclick = () => { boardAt = 0; render(el, deps); };
-      el.querySelectorAll('tr.click[data-jump]').forEach((tr) => (tr.onclick = () => {
+      el.querySelectorAll('tr.click[data-jump]').forEach((tr) => (tr.tabIndex = 0, tr.onclick = () => {
         const id = `pos-${tr.dataset.jump}`; open.add(id);
@@ -411,3 +411,3 @@
       }));
-      el.querySelectorAll('tr.click[data-series]').forEach((tr) => (tr.onclick = () => { const id = tr.dataset.id; open.has(id) ? open.delete(id) : open.add(id); draw(); }));
+      el.querySelectorAll('tr.click[data-series]').forEach((tr) => (tr.tabIndex = 0, tr.onclick = () => { const id = tr.dataset.id; open.has(id) ? open.delete(id) : open.add(id); draw(); }));
       // Fill open detail rows, fetching each series' history once.
--- a/site/seasonality.js
+++ b/site/seasonality.js
@@ -737,5 +737,5 @@
         body.querySelectorAll('[data-sel]').forEach((x) => (x.onchange = () => { const k = x.dataset.sel; st[k] = k === 'sid' ? x.value.trim() : +x.value; draw(); }));
-        body.querySelectorAll('.ss-id[data-sid]').forEach((x) => (x.onclick = () => { st.sid = x.dataset.sid; st.view = 'deep'; st.dh = st.h; draw(); }));
+        body.querySelectorAll('.ss-id[data-sid]').forEach((x) => (x.tabIndex = 0, x.setAttribute('role', 'button'), x.onclick = () => { st.sid = x.dataset.sid; st.view = 'deep'; st.dh = st.h; draw(); }));
         body.querySelectorAll('[data-compare]').forEach(b => b.onclick = () => toggleComparison(b,meta,ups,esc,read));
-        body.querySelectorAll('.ss-id[data-pick]').forEach((x) => (x.onclick = () => { st.sort = st.sort === x.dataset.pick ? null : x.dataset.pick; draw(); }));
+        body.querySelectorAll('.ss-id[data-pick]').forEach((x) => (x.tabIndex = 0, x.setAttribute('role', 'button'), x.onclick = () => { st.sort = st.sort === x.dataset.pick ? null : x.dataset.pick; draw(); }));
       };
--- a/site/trend.js
+++ b/site/trend.js
@@ -310,3 +310,3 @@
       }));
-      box.querySelectorAll('th.tl-th').forEach((e) => (e.onclick = () => {
+      box.querySelectorAll('th.tl-th').forEach((e) => (e.tabIndex = 0, e.onclick = () => {
         const k2 = e.dataset.k;
@@ -316,3 +316,3 @@
       }));
-      box.querySelectorAll('b.tl-name').forEach((e) => { if (e.dataset.full !== e.dataset.short) { e.style.cursor = 'pointer'; e.onclick = () => { e.textContent = e.textContent === e.dataset.short ? e.dataset.full : e.dataset.short; }; } });
+      box.querySelectorAll('b.tl-name').forEach((e) => { if (e.dataset.full !== e.dataset.short) { e.tabIndex = 0; e.setAttribute('role', 'button'); e.style.cursor = 'pointer'; e.onclick = () => { e.textContent = e.textContent === e.dataset.short ? e.dataset.full : e.dataset.short; }; } });
       box.querySelectorAll('[data-c]').forEach((e) => (e.onclick = () => { tl.cls = e.dataset.c; draw(); }));
@@ -667,3 +667,3 @@
         pane.innerHTML=`<p class="dr-guide">${GRID_LEGEND}</p>`+gridHtml(list,esc,active);
-        pane.querySelectorAll('th[data-gk]').forEach(th=>th.onclick=()=>{
+        pane.querySelectorAll('th[data-gk]').forEach(th=>{ th.tabIndex=0; th.onclick=()=>{
           const k=th.dataset.gk;
@@ -671,3 +671,3 @@
           draw();
-        });
+        }; });
         return;
```

</details>

## B8 · A broken response can expose parser errors

Return HTTP 200 with just an opening brace as the first response on Themes or Studies. The page prints a syntax error. Repeat on Asia flows, Alt data, CFTC, Countries, Drivers, Hybrid, Milton Berg, Seasonality or Vol.

Name the missing page and give a recovery action, for example “Could not load Asia flows. Select the tab again to retry.” Keep the existing Retry buttons where available.

See `debates-bad-390.png`.

<details>
<summary>Proposed diff for B8</summary>

```diff
--- a/site/altdata.js
+++ b/site/altdata.js
@@ -467,3 +467,3 @@
       .then((d) => { data = d; dataAt = Date.now(); draw(); })
-      .catch((e) => { if (live()) el.innerHTML = `<div class="card empty">Could not load the alternative data: ${esc(e.message || e)}</div>`; });
+      .catch((e) => { if (live()) el.innerHTML = `<div class="card empty" role="alert">Could not load the alternative data. Select the tab again to retry.</div>`; });
   }
--- a/site/asiaflows.js
+++ b/site/asiaflows.js
@@ -337,3 +337,3 @@
       .then((d) => { if (live()) { data = d; dataAt = Date.now(); draw(); } })
-      .catch((e) => { if (live()) el.innerHTML = `<div class="card empty">Could not load Asia flows: ${esc(e.message || e)}</div>`; });
+      .catch((e) => { if (live()) el.innerHTML = `<div class="card empty" role="alert">Could not load Asia flows. Select the tab again to retry.</div>`; });
   }
--- a/site/cftc.js
+++ b/site/cftc.js
@@ -475,3 +475,3 @@
       .then((d) => { if (!live()) return; data = d; hist = null; dataAt = Date.now(); display(); })
-      .catch((e) => { if (live()) el.innerHTML = `<div class="card empty">Could not load the CFTC data: ${esc(e.message || e)}</div>`; });
+      .catch((e) => { if (live()) el.innerHTML = `<div class="card empty" role="alert">Could not load the CFTC data. Select the tab again to retry.</div>`; });
   }
--- a/site/countries.js
+++ b/site/countries.js
@@ -566,3 +566,3 @@
     try { d = await load(); } catch (e) {
-      if (my === gen && active()) el.innerHTML = `<div class="empty">Countries data not available yet (${esc(String(e.message || e))}). It is written each morning at 05:40 SGT.</div>`;
+      if (my === gen && active()) el.innerHTML = `<div class="empty" role="alert">Could not load Countries. Select the tab again to retry.</div>`;
       return;
--- a/site/debates.js
+++ b/site/debates.js
@@ -104,3 +104,3 @@
     try { await load(deps.rpc); } catch (e) {
-      if (!data) { if (my === gen && deps.active()) el.innerHTML = `<div class="muted">Themes unavailable (${deps.esc(String(e.message || e))}).</div>`; return; }
+      if (!data) { if (my === gen && deps.active()) el.innerHTML = `<div class="muted" role="alert">Themes unavailable. Select the tab again to retry.</div>`; return; }
     }
--- a/site/drivers.js
+++ b/site/drivers.js
@@ -463,3 +463,3 @@
       }))
-      .catch((e) => { if (live()) el.innerHTML = `<div class="card empty">Could not load the live drivers: ${esc(e.message || e)}</div>`; });
+      .catch((e) => { if (live()) el.innerHTML = `<div class="card empty" role="alert">Could not load the live drivers. Select the tab again to retry.</div>`; });
   }
--- a/site/hybrid.js
+++ b/site/hybrid.js
@@ -794,3 +794,3 @@
         await paint(refreshAllowed);
-      } catch(err){if(alive())el.innerHTML='<article class="hy"><h1>Hybrid</h1>'+errorBox('Market snapshot unavailable. '+err.message)+'</article>';}
+      } catch(err){if(alive())el.innerHTML='<article class="hy"><h1>Hybrid</h1>'+errorBox('Could not load the market snapshot. Check your connection and retry.')+'</article>';}
     }
--- a/site/miltonberg.js
+++ b/site/miltonberg.js
@@ -148,3 +148,3 @@
       } catch (e) {
-        if (my === gen && deps.active()) el.innerHTML = `<div class="muted">Milton Berg data unavailable (${deps.esc(String(e.message || e))}).</div>`;
+        if (my === gen && deps.active()) el.innerHTML = `<div class="muted" role="alert">Milton Berg data unavailable. Select the tab again to retry.</div>`;
         return;
--- a/site/seasonality.js
+++ b/site/seasonality.js
@@ -744,3 +744,3 @@
       if (!live()) return;
-      el.innerHTML = `<div class="card empty">Seasonality unavailable · ${esc(e.message || e)} <button data-ss-refresh>Retry</button></div>`;
+      el.innerHTML = `<div class="card empty" role="alert">Could not load Seasonality. <button data-ss-refresh>Retry</button></div>`;
       el.querySelector('[data-ss-refresh]').onclick = refresh;
--- a/site/studies.js
+++ b/site/studies.js
@@ -102,3 +102,3 @@
       } catch (e) {
-        if (my === gen && deps.active()) el.innerHTML = `<div class="muted">Studies unavailable (${deps.esc(String(e.message || e))}).</div>`;
+        if (my === gen && deps.active()) el.innerHTML = `<div class="muted" role="alert">Studies unavailable. Select the tab again to retry.</div>`;
         return;
--- a/site/vol.js
+++ b/site/vol.js
@@ -492,3 +492,3 @@
         await paint(retry);
-      }catch(ex){if(alive()&&ticket===serial)html('<h1>Vol</h1>'+error(ex.message));}
+      }catch(ex){if(alive()&&ticket===serial)html('<h1>Vol</h1>'+error('Could not load the market snapshot. Check your connection and retry.'));}
     }
```

</details>

## B9 · Date, filter and form controls lack descriptive names

Inspect the accessible names for the previous and next buttons and the date selectors on News, Older pages and YouTube. The buttons provide only arrow characters. Both selectors lack names. Check the indicator and calendar selectors on Countries and the commentary date in Seasonality. The four forms also lack explicit names, although individual login fields have labels.

Give them names such as “Older edition”, “Feed date” and “Calendar country or group” without changing the visible layout.

See `themes-_data_model_opus_-390.png`.

<details>
<summary>Proposed diff for B9</summary>

```diff
--- a/site/app.js
+++ b/site/app.js
@@ -1452,3 +1452,3 @@
       <div class="ss-f"><span>Day</span><div class="seg">${btn('step', '1', '‹ older', false)}${btn('step', '-1', 'newer ›', false)}</div>
-        <select data-cmday>${days.map((d) => `<option value="${d}" ${d === cm.day ? 'selected' : ''}>${esc(dayLabel(d))} ${d.slice(0, 4)}</option>`).join('')}</select></div></div>
+        <select data-cmday aria-label="Commentary date">${days.map((d) => `<option value="${d}" ${d === cm.day ? 'selected' : ''}>${esc(dayLabel(d))} ${d.slice(0, 4)}</option>`).join('')}</select></div></div>
       <p class="note">The seasonal windows each ${esc(cap(cm.model))} Takeaways edition wrote in its CONDITIONAL SETUPS section (extremes scanner, built 06:10 SGT), as sent that morning. A window clears placebo when its hit rate beats the same test on shifted calendars. The Attention and Stories views hold the full whole-year screen.</p>`;
--- a/site/countries.js
+++ b/site/countries.js
@@ -524,3 +524,3 @@
     const evs = (d.cal || []).filter((e) => upcoming(e) && daysTo(e.d) <= calN && (calC === 'All' || e.c === calC || (calC === 'Central banks' && e.k === 'cb')));
-    const tools = `<div class="cal-tools"><select id="calC">${['All', 'Central banks', ...COUNTRIES].map((c) => `<option${c === calC ? ' selected' : ''}>${esc(c)}</option>`).join('')}</select>
+    const tools = `<div class="cal-tools"><select id="calC" aria-label="Calendar country or group">${['All', 'Central banks', ...COUNTRIES].map((c) => `<option${c === calC ? ' selected' : ''}>${esc(c)}</option>`).join('')}</select>
       <div class="seg" id="calN">${[7, 14, 30, 90].map((n) => `<button data-n="${n}" class="${n === calN ? 'active' : ''}">${n}d</button>`).join('')}</div>
@@ -578,3 +578,3 @@
         <button data-v="calendar" class="${view === 'calendar' ? 'active' : ''}">Calendar</button></div>
-        ${view === 'indicator' ? `<select id="ctyInd">${BLOCKS.map(([b, n]) => `<optgroup label="${esc(n)}">${indicators.filter((i) => !HIDE.has(i) && d.rows.some((r) => displayIndicator(r) === i && r.b === b))
+        ${view === 'indicator' ? `<select id="ctyInd" aria-label="Indicator">${BLOCKS.map(([b, n]) => `<optgroup label="${esc(n)}">${indicators.filter((i) => !HIDE.has(i) && d.rows.some((r) => displayIndicator(r) === i && r.b === b))
           .map((i) => `<option value="${esc(i)}"${i === ind ? ' selected' : ''}>${esc(lbl(i))}</option>`).join('')}</optgroup>`).join('')}</select>` : ''}
--- a/site/index.html
+++ b/site/index.html
@@ -20,3 +20,3 @@
 <div id="login" class="login" hidden>
-  <form id="loginForm" class="card login-card">
+  <form id="loginForm" aria-label="Sign in" class="card login-card">
     <h1>Macro Desk</h1>
@@ -34,3 +34,3 @@
 <div id="nameGate" class="login" hidden>
-  <form id="nameForm" class="card login-card">
+  <form id="nameForm" aria-label="Name for shared access" class="card login-card">
     <h1>Macro Desk</h1>
@@ -43,3 +43,3 @@
 <div id="codeGate" class="login" hidden>
-  <form id="codeForm" class="card login-card">
+  <form id="codeForm" aria-label="Access code" class="card login-card">
     <h1>Macro Desk</h1>
@@ -117,3 +117,3 @@
     <div class="sr-panel">
-      <form role="search"><input type="search" placeholder="Search the dashboard" aria-label="Search the dashboard" autocomplete="off" autocapitalize="off" spellcheck="false" enterkeyhint="search"><button type="button" class="ghost" data-close>Close</button><div id="searchIn" class="sr-in" role="group" aria-label="Where to search"></div></form>
+      <form role="search" aria-label="Search the dashboard"><input type="search" placeholder="Search the dashboard" aria-label="Search the dashboard" autocomplete="off" autocapitalize="off" spellcheck="false" enterkeyhint="search"><button type="button" class="ghost" data-close>Close</button><div id="searchIn" class="sr-in" role="group" aria-label="Where to search"></div></form>
       <div id="searchOut" aria-live="polite"></div>
@@ -131,5 +131,5 @@
       <div class="toolbar">
-        <button id="prevDay" class="ghost">‹</button>
-        <select id="dateSel"></select>
-        <button id="nextDay" class="ghost">›</button>
+        <button id="prevDay" aria-label="Older edition" class="ghost">‹</button>
+        <select id="dateSel" aria-label="Edition date"></select>
+        <button id="nextDay" aria-label="Newer edition" class="ghost">›</button>
         <button type="button" class="ghost small tt-about" aria-expanded="false" title="Next 48 hours, key data, the closes this page rests on, what was read" hidden>Notes &amp; data</button>
@@ -142,5 +142,5 @@
       <div class="toolbar">
-        <button id="feedPrev" class="ghost">‹</button>
-        <select id="feedDate"></select>
-        <button id="feedNext" class="ghost">›</button>
+        <button id="feedPrev" aria-label="Older feed" class="ghost">‹</button>
+        <select id="feedDate" aria-label="Feed date"></select>
+        <button id="feedNext" aria-label="Newer feed" class="ghost">›</button>
         <div class="seg" id="sourceSeg"></div>
```

</details>
