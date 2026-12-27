# Dashboard and workflow timings

**Seasonality is the longest wait for a usable result.** On a cold 390 px phone the first table took a median **5.54 s** [4.56–5.75]. That was longer than the entire News startup at **5.31 s** [4.76–6.27]. The gap is small enough to reverse on an individual visit. On a warm phone Seasonality still came last at **3.85 s** against **2.36 s** for startup. I used the highest median cold phone time, including initial load, as the deciding measure. On desktop, cold startup took the longest at **2.98 s**, with Seasonality at **1.74 s**. Seasonality was slowest on a warm desktop at **0.82 s**.

The default view requested four files. It received 1,571,458 bytes and had to process 9,775,826 decoded bytes. Main-thread work was 4.34 s, with a longest task of 1.17 s. Even when the warm transfer fell to about 33 kB, the browser still had the same decoded volume and 3.45 s on the main thread. The cost survives caching. A heading appears sooner than the result. On this phone the first table began around 1,037 px from the top, below the 844 px viewport.

The [tab tables](#measurements-by-tab) give the distribution across both devices. The [workflow comparison](#which-scheduled-jobs-take-longest) separates elapsed time from deliberate waits. All browser timings are local measurements taken on 27 December 2026, with synthetic private replies and frozen public inputs.

## Three measured changes

**Start with the first.** Delaying Upcoming gave the largest repeatable benefit across the two harnesses. The second removes two conditional checks but leaves the largest file to be decoded, verified and rendered. The third eliminates a serial read, although the amount of time won varied sharply. All three diffs apply to the original revision and reverse in their separate copies. No framework or build step is needed.

### Paired phone trials

Five repetitions with the same 390 px profile as the main walk, rotating the order of the original and the three variants. This comparison takes the short route from News directly to Seasonality. It uses fresh contexts and a second document for the warm case. Unlike the full walk, the paired run omits tracing and uses only a result observer, two frames, and server request checks. This reduces measurement overhead. The original arm is shared across the three comparisons within each repetition. Times in the two tables need not start at the same baseline.

A saving is **original minus changed** within the same repetition. The headline is the median of the five differences. Negative means slower. The range covers the observed values. Do not add the savings. [paired.cjs](paired.cjs) checked for the actual first News article or Seasonality rows, a live tab selection, the expected changed request counts and no page exception. The primary comparison ran on 27 December from 10:50:49 to 10:54:50 UTC.

| Trial | Original ms | Changed ms | Paired saving ms | Each saving, ms in run order |
|---|---:|---:|---:|---|
| 1. Seasonality cold | 4,504 [3,996–6,309] | 3,343 [2,823–4,557] | 1,289 [−375–2,683] | 2683, -375, 1289, 2023, 1173 |
| 2. Seasonality warm | 4,304 [3,547–5,159] | 3,948 [3,066–6,026] | 346 [−1,674–1,238] | 346, 1212, -1674, -734, 1238 |
| 3. News cold | 5,519 [4,289–5,711] | 4,417 [3,757–5,060] | 1,098 [−770–1,954] | 36, 1098, -770, 1954, 1602 |

### Independent repeat

A second reviewer received the intended comparisons and the diffs without the primary timings. They used a separate checkout and [measurement harness](speed_review.cjs) with the same pinned files, local server and 390 px profile. Each comparison had its own baseline. They alternated the arm order, counted the rendered rows and checked server responses. All 30 arms finished on the first attempt, 10:45:49–10:50:44 UTC on 27 December. Each trial rendered the same three Seasonality rows or one News edition.

| Change | Original ms | Changed ms | Difference of medians | Median paired saving [range] ms | Faster |
|---|---:|---:|---:|---:|---:|
| 1. Cold Seasonality | 4,524 [3,701–5,677] | 3,115 [2,702–5,388] | 1,409 | 999 [−1,060–2,599] | 4/5 |
| 2. Warm Seasonality | 4,029 [2,677–5,005] | 3,712 [3,589–5,900] | 317 | 176 [−1,669–1,188] | 3/5 |
| 3. Cold News | 4,062 [3,859–4,936] | 3,784 [3,493–3,954] | 278 | 380 [15–997] | 5/5 |

**Where the two reads differ**

- **Cold Seasonality** improved in four of five pairs in each harness. Median paired savings were 1,289 and 999 ms. Compared as two independent medians the reductions were 1,161 and 1,409 ms. The missing request was always Upcoming.
- **Warm Seasonality** improved in just three of five pairs in each. Paired savings were 346 and 176 ms. The differences of medians were 357 and 317 ms. Both saw the same public reads disappear. The short walk sometimes also fetched a font. The variation overwhelms any precise time estimate.
- **Cold News** improved in four of five pairs here and five of five in the second harness. The paired medians were 1,098 and 380 ms. The differences of medians were 1,102 and 278 ms. The original took materially longer in the first harness. Both counted two index reads becoming one. I would rely on the removal of a round trip and would not promise a one-second gain.

The direction of all three median changes agreed. The timings measure the entire route to a rendered result, so CPU scheduling, fonts, cache state and the other requests can also contribute. These comparisons do not estimate live Supabase or CDN response times.

### Patch boundaries


Each diff applies and reverses against the pinned tree in its own scratch copy. The savings overlap and must not be added. I also checked how they fit with the [interface proposals](buttons.md). After applying B1–B9 in order, change 1 still applied. Two lines of work need reconciliation before anyone combines them.

- **2 and B4** both change the Seasonality fetch at line 28. Keep the timeout wrapper and pass the hash-dependent cache policy into that call.
- **3 and B3** both change sign-in at `app.js` line 207. Keep the error and expiry checks. Only pass the freshly validated owner index to the first render after a successful sign-in.

The measurements in the tables are for individual changes against the audit version. No combined patch is proposed.

### 1. Fetch Upcoming only when a view needs it

The default Attention view first waits on a 1,380,090-byte decoded file it does not use. Request it on the first visit to Briefing or Upcoming. Keep the current edition reader, discard late replies after navigation and show “Could not load upcoming dates. Try again” on failure. This leaves the 8,200,138-byte screen and the edition checks in place.

**Trade-off.** Some waiting moves to the first visit to Briefing or Upcoming. Switching views while a read is pending must not overwrite the newer view. The recovery probe forced a 503, used Retry, saw rows and found that Briefing reused the response. **Undo** by reversing just this hunk set to restore the eager read.

```diff
--- a/site/seasonality.js
+++ b/site/seasonality.js
@@ -680,5 +680,5 @@
       const read = name => get(name, meta);
       const calP = g => read('calendar_' + slug(g) + '.json');
-      const ups = await read('upcoming.json');
+      let ups;
       if (!live()) return;
       if (!meta.groups.some((g) => g.name === st.group) && st.group !== 'All') st.group = meta.groups.some((g) => g.name === 'FX') ? 'FX' : 'All';
@@ -689,4 +689,17 @@
         el.querySelector('[data-ss-refresh]').onclick = refresh;
         el.querySelectorAll('[data-view]').forEach((b) => (b.onclick = () => { st.view = b.dataset.view; draw(); }));
+        if (!ups && (st.view === 'briefing' || st.view === 'upcoming')) {
+          body.textContent = 'Loading upcoming dates…';
+          read('upcoming.json').then(data => {
+            if (!live() || !body.isConnected) return;
+            ups = data;
+            draw();
+          }).catch(() => {
+            if (!live() || !body.isConnected) return;
+            body.innerHTML = 'Could not load upcoming dates. <button type="button">Try again</button>';
+            body.querySelector('button').onclick = draw;
+          });
+          return;
+        }
         if (st.view === 'briefing') {
           briefing(body, meta, ups, null, esc);
```

### 2. Reuse only the files whose URLs carry the edition hash

Leave the manifest revalidation, missing-hash fallback and existing body verification intact. Permit a fresh browser cache hit for a URL with a full SHA-256. In the warm lab visit this removes two conditional HTTP requests for Upcoming and the screen. The originals got 304s. The saved work is mainly the wait for revalidation. An untimed check still rejected a mismatched screen and revalidated an old edition without hashes before showing the table.

**Trade-off.** A proxy that serves corrupt bytes for a versioned URL could make the existing edition warning recur until the entry expires. The check still rejects the body. There is no change to older unversioned editions. **Undo** by restoring `cache: 'no-cache'` on every branch file.

```diff
--- a/site/seasonality.js
+++ b/site/seasonality.js
@@ -26,5 +26,7 @@
       if (!cache.has(name)) {
         const hash = meta?.sha256?.[name];
-        const req = fetch(BASE + name + '?t=' + (hash || build), { credentials: 'omit', cache: 'no-cache' })
+        // Keep revalidating the manifest. The edition still checks each body below.
+        const policy = /^[a-f0-9]{64}$/.test(hash || '') ? 'default' : 'no-cache';
+        const req = fetch(BASE + name + '?t=' + (hash || build), { credentials: 'omit', cache: policy })
           .then(async r => {
             if (!r.ok) throw new Error(name + ' HTTP ' + r.status);
```

### 3. Use the index already returned during News sign-in

The initial owner request for the News index finishes before the page is drawn. Supply that exact result once to the renderer. Skip the duplicate read only for a valid array on the owner's initial News view. An explicit refresh, a share, another family or a failed first lookup still uses its own request. The separate recovery check counted one call on valid input and two when the first reply was malformed.

**Trade-off.** A delivery landing between the original two reads waits for the next check. Avoid sharing this value between sign-ins. **Undo** by reversing this diff, which restores the extra read and the original function signatures.

```diff
--- a/site/app.js
+++ b/site/app.js
@@ -207,11 +207,12 @@
     if (!data.session) { $('#login').hidden = false; $('#app').hidden = true; return; }
     $('#login').hidden = true; $('#app').hidden = false;
+    let bootIndex;
     try {
-      [state.index] = await Promise.all([rpc('dash_index'), loadPages()]); indexAt = Date.now();
+      [state.index, bootIndex] = await Promise.all([rpc('dash_index'), loadPages()]); indexAt = Date.now();
     } catch (e) {
       $('#themesBody').innerHTML = `<div class="card empty">Signed in as ${esc(data.session.user.email)}, but this account is not on the allow-list.</div>`;
       return;
     }
-    syncChrome(); samePlace(); render();
+    syncChrome(); samePlace(); render(bootIndex);
   }
   // Countries share link: a visitor types a name once per device (no password); the name shows top left
@@ -674,5 +675,5 @@
   document.querySelectorAll('#grokBar button').forEach((b) => (b.onclick = () => { if (b.dataset.g !== grokView) showGrok(b.dataset.g); }));

-  function render() {
+  function render(bootIndex = null) {
     window.MacroDeskHistory?.unmount();
     if (state.tab !== 'movers') window.MacroDeskMoves?.unmount?.();
@@ -680,5 +681,5 @@
     if (state.tab !== 'countries') $('#visitorsBox').innerHTML = '';
     const ft = feedTab();
-    if (ft) return renderFeed(ft);
+    if (ft) return renderFeed(ft, false, bootIndex);
     if (SCORES[state.tab]) return renderScores(state.tab);
     if (grokLive()) return renderGrok();
@@ -919,5 +920,5 @@
   const listOf = (family, d) => (SHARE ? null : (sourceLists || []).find((x) => x.family === family && x.d === d));

-  async function renderFeed(family, force = false) {
+  async function renderFeed(family, force = false, bootIndex = null) {
     if (feedTab() !== family) return; // a previous family's date control may still be settling
     clearOffer();
@@ -934,5 +935,9 @@
       $('#feedBody').innerHTML = '<div class="muted">Loading…</div>';
       try {
-        const [next] = await Promise.all([rpc('dash_feed_index', { p_family: family }), LISTED.includes(family) ? readLists(force) : null]);
+        const useBoot = !SHARE && !force && family === 'takeaways' && Array.isArray(bootIndex);
+        const [next] = await Promise.all([
+          useBoot ? bootIndex : rpc('dash_feed_index', { p_family: family }),
+          LISTED.includes(family) ? readLists(force) : null,
+        ]);
         if (!active()) return;
         if (!Array.isArray(next)) throw new Error();
@@ -1148,5 +1153,5 @@
   async function loadPages() {
     if (SHARE) return;
-    const feeds = rpc('dash_feed_index', { p_family: 'takeaways' }).then((x) => { if (Array.isArray(x)) feedIndex = x; }).catch(() => {});
+    const feeds = rpc('dash_feed_index', { p_family: 'takeaways' }).then((x) => { if (Array.isArray(x)) { feedIndex = x; return x; } }).catch(() => {});
     try {
       const rows = await rpc('dash_theme_pages');
@@ -1155,5 +1160,5 @@
       pagesFailed = false;
     } catch { pagesFailed = true; }
-    await feeds;
+    return feeds;
   }
   // The newest day a daily button has. When that is not today, the button says so.
```

## What the browser measured

The local desk uses Chromium 156.0.8078.79, Playwright 1.66.1, Node 24.22.3 and Singapore time. Five fresh browser contexts per device. Each context makes a cold visit followed by the same walk in a newly loaded document with the HTTP cache retained. Each walk starts at signed-in News, visits the other 30 entries in document order and returns to News. Each tab gets its first visit in that walk, so shared resources can already be present. The initial News load includes the application shell. The News row at the end is a separate return click. Group buttons use the requested sub-tab as their remembered selection, avoiding an unrelated tab load.

- **Phone** uses 390 × 844 CSS px, touch and mobile viewport, 4× CPU slowdown, 10,000,000 bit/s each way and 150 ms latency through CDP. **Desktop** uses 1280 × 900 with no emulation of CPU or network delay. Both use device scale 1. The phone sweeps ran from 10:54:50 until 11:06:13 UTC and desktop from 11:06:13 until 11:09:45 UTC. Both series ran sequentially. Other local test workers were paused for timing.
- **Inputs.** The actual site files at `42c1062`, a synthetic session, invented RPC and History replies and public JSON files by branch SHA in [snapshot.py](snapshot.py). The timed walks used 35 JSON files on 17 of those branches. The standalone Attention and Money due snapshots were available for other controls. The fixed mock date is 24 Dec 2026. A reader sees a small invented News edition. The mock access list and some desk panels have no records. These times describe this workload. A large private edition, real database latency or a production cache policy can change the ranking.
- **Transport.** [local.cjs](local.cjs) serves a single loopback origin over HTTP/2. It replaces the service configuration, maps raw and CDN addresses locally, substitutes two Latin fonts and never forwards requests. Responses use gzip level 6 except for already compressed assets. RPCs are uncached. The public files have a 300-second lifetime, static files 3,600 seconds and an ETag for conditional requests. Chromium trusts only the lab's temporary certificate in addition to normal roots. Broad certificate bypass in the pilot defeated HTTP caching, so those runs were discarded. No service worker or Playwright request interception in the timed runs.
- **Requests** are actual server requests including conditional reads. **Wire bytes** are outbound HTTP/2 response bytes from the local server, including framing and compressed bodies. These exclude TLS record overhead, lower network layers and upstream request bytes. **Decoded bytes** are resource and navigation body sizes from Chromium, including cached bodies. A cached resource can therefore have substantial decoded size and no network request.
- **Content** is navigation start or tab activation to the second animation frame after the first meaningful body mutation. Loading text and empty shells do not qualify. Real empty-state messages do. News waits for the article and Watch for its published stamp. For Seasonality, Hybrid, Vol and Analogs the measurement waits for results in the table. The Seasonality headings are visible earlier. On the phone the table starts below the fold, so this measures when the result is ready to scroll to. First contentful paint of the shell is also reported separately.
- **Main** is the renderer's CDP `TaskDuration` elapsed during the sample. **Longest** is the longest traced main-thread task starting during it, including tasks shorter than 50 ms. Measurement includes work through the first quiet period with no open requests and at least 200 ms since the last transfer. These are wall times spent in tasks. The browser and local server do some work even on a return with no requests.
- **Reading the tables.** Every cell shows the median and [minimum–maximum] of five observations. Times are rounded to whole milliseconds. Counts and bytes are unscaled. Network, decoding, computation and painting overlap. Adding the columns will overstate the wait.
- **Incomplete attempt.** Reusing the first phone browser across pairs gave a 90-second navigation timeout before the second pair reached the page. No tab sample from that attempt entered the estimates. The first pair was complete. The next four started with fresh processes as did the desktop pairs.

## Measurements by tab

### Phone • cold

| Entry | Requests | Wire bytes | Decoded bytes | Content ms | Main ms | Longest ms |
|---|---:|---:|---:|---:|---:|---:|
| First load (News) | 62 [62–62] | 594,381 [594,358–594,404] | 1,803,137 [1,803,137–1,803,137] | 5,310 [4,758–6,266] | 4,489 [3,999–5,161] | 721 [638–852] |
| Movers | 4 [4–4] | 55,471 [55,448–55,471] | 190,604 [190,604–190,604] | 1,142 [790–2,167] | 1,392 [1,045–2,748] | 442 [362–789] |
| Watch | 1 [1–1] | 5,744 [5,744–5,744] | 29,524 [29,524–29,524] | 408 [314–553] | 310 [223–433] | 86 [56–207] |
| Asia flows | 3 [3–3] | 153,927 [153,927–153,950] | 342,923 [342,923–342,923] | 1,027 [982–1,418] | 1,035 [955–1,491] | 526 [413–701] |
| Themes | 1 [1–1] | 212 [189–212] | 189 [189–189] | 331 [278–573] | 265 [185–543] | 78 [58–193] |
| Grok | 1 [1–1] | 269 [269–292] | 936 [936–936] | 400 [295–426] | 307 [210–375] | 92 [46–137] |
| Health | 1 [1–1] | 9,660 [9,660–9,660] | 127,091 [127,091–127,091] | 1,622 [1,127–2,923] | 4,168 [2,477–4,905] | 1,240 [692–1,540] |
| Positioning | 1 [1–1] | 176 [176–176] | 121 [121–121] | 364 [329–496] | 357 [248–466] | 86 [75–162] |
| CFTC | 3 [3–3] | 43,583 [43,583–43,606] | 190,428 [190,428–190,428] | 1,406 [967–2,378] | 1,402 [1,001–2,522] | 728 [359–947] |
| Historical data | 3 [3–3] | 28,426 [28,426–28,449] | 107,928 [107,928–107,928] | 873 [619–1,096] | 605 [391–865] | 201 [74–293] |
| Trend | 5 [5–5] | 119,625 [119,579–119,625] | 934,964 [934,964–934,964] | 3,325 [3,124–5,133] | 4,187 [3,850–6,029] | 1,788 [1,622–2,857] |
| Hybrid | 2 [2–2] | 109,839 [109,816–109,839] | 760,044 [760,044–760,044] | 1,472 [1,401–2,026] | 1,374 [1,280–2,067] | 705 [621–978] |
| Vol | 2 [2–2] | 74,330 [74,307–74,330] | 556,838 [556,838–556,838] | 3,258 [2,557–4,158] | 3,108 [2,370–4,011] | 1,502 [1,272–1,801] |
| Analogs | 3 [3–3] | 136,524 [136,524–136,547] | 393,243 [393,243–393,243] | 720 [600–872] | 1,445 [1,148–2,155] | 686 [466–964] |
| Technicals | 6 [6–6] | 85,884 [85,884–85,884] | 704,786 [704,786–704,786] | 1,910 [1,593–2,544] | 2,277 [1,952–3,248] | 759 [643–1,316] |
| Drivers | 4 [4–4] | 228,887 [228,887–228,910] | 1,153,670 [1,153,670–1,153,670] | 846 [806–1,581] | 1,410 [1,137–2,440] | 367 [206–530] |
| Seasonality | 4 [4–4] | 1,571,458 [1,571,458–1,571,458] | 9,775,826 [9,775,826–9,775,826] | 5,536 [4,559–5,754] | 4,341 [3,507–4,911] | 1,167 [1,057–1,281] |
| Trades | 1 [1–1] | 119 [119–119] | 35 [35–35] | 284 [273–342] | 267 [216–372] | 80 [53–109] |
| Studies | 1 [1–1] | 155 [132–155] | 103 [103–103] | 306 [254–700] | 239 [160–644] | 70 [39–133] |
| Deep dives | 2 [2–2] | 374 [374–397] | 998 [998–998] | 503 [428–553] | 241 [175–306] | 47 [36–91] |
| Alt data | 1 [1–1] | 590,233 [590,233–590,233] | 1,942,812 [1,942,812–1,942,812] | 2,327 [1,764–2,944] | 1,652 [1,261–2,525] | 600 [538–953] |
| YouTube | 3 [3–3] | 447 [447–470] | 999 [999–999] | 615 [504–733] | 475 [302–625] | 114 [71–181] |
| Podcast | 2 [2–2] | 396 [373–396] | 997 [997–997] | 502 [454–535] | 288 [216–410] | 59 [53–90] |
| Substack | 2 [2–2] | 397 [374–397] | 998 [998–998] | 488 [441–540] | 264 [177–363] | 49 [35–98] |
| Voices | 1 [1–1] | 91 [91–114] | 42 [42–42] | 389 [295–514] | 297 [221–433] | 96 [65–225] |
| Review | 1 [1–1] | 93 [70–93] | 25 [25–25] | 267 [227–331] | 167 [117–324] | 40 [31–76] |
| Questions | 1 [1–1] | 65 [65–88] | 16 [16–16] | 305 [292–428] | 235 [189–326] | 70 [63–84] |
| Milton Berg | 1 [1–1] | 32,605 [32,582–32,605] | 114,062 [114,062–114,062] | 680 [609–962] | 577 [486–856] | 297 [218–470] |
| Countries | 4 [4–4] | 372,994 [372,994–373,017] | 2,094,581 [2,094,581–2,094,581] | 2,224 [1,437–4,126] | 2,890 [1,580–4,508] | 650 [461–1,596] |
| Older pages | 1 [1–1] | 298 [275–298] | 947 [947–947] | 268 [249–471] | 210 [174–576] | 70 [62–212] |
| Comparison | 1 [1–1] | 92 [92–115] | 54 [54–54] | 354 [277–390] | 243 [179–389] | 83 [47–143] |
| News (return) | 0 [0–0] | 0 [0–0] | 0 [0–0] | 152 [115–499] | 192 [122–519] | 114 [53–429] |

Browser first contentful paint on navigation was 3,628 [3,524–5,432] ms.

### Phone • warm

| Entry | Requests | Wire bytes | Decoded bytes | Content ms | Main ms | Longest ms |
|---|---:|---:|---:|---:|---:|---:|
| First load (News) | 6 [6–6] | 10,381 [10,358–10,381] | 1,842,677 [1,842,677–1,842,677] | 2,357 [1,861–3,055] | 2,033 [1,474–2,759] | 248 [180–550] |
| Movers | 3 [3–3] | 106 [106–51,301] | 190,604 [190,604–190,604] | 827 [723–1,058] | 866 [762–1,330] | 380 [349–390] |
| Watch | 1 [1–1] | 51 [51–5,744] | 29,524 [29,524–29,524] | 278 [254–348] | 180 [162–221] | 51 [39–60] |
| Asia flows | 2 [2–2] | 56 [56–79] | 303,383 [303,383–303,383] | 738 [641–1,241] | 609 [517–1,133] | 350 [285–847] |
| Themes | 1 [1–1] | 212 [212–212] | 189 [189–189] | 273 [262–374] | 242 [134–300] | 77 [45–122] |
| Grok | 1 [1–1] | 269 [269–292] | 936 [936–936] | 337 [257–607] | 237 [135–472] | 65 [31–204] |
| Health | 1 [1–1] | 9,660 [9,660–9,660] | 127,091 [127,091–127,091] | 1,663 [1,474–2,698] | 3,665 [3,331–6,477] | 1,320 [1,277–2,295] |
| Positioning | 1 [1–1] | 176 [176–176] | 121 [121–121] | 354 [351–776] | 299 [269–863] | 88 [80–237] |
| CFTC | 3 [3–3] | 377 [377–377] | 190,428 [190,428–190,428] | 1,310 [902–1,618] | 1,281 [998–1,664] | 579 [346–816] |
| Historical data | 1 [1–1] | 624 [624–624] | 107,928 [107,928–107,928] | 549 [480–708] | 406 [377–604] | 161 [149–201] |
| Trend | 5 [5–5] | 289 [289–312] | 934,964 [934,964–934,964] | 3,239 [3,159–3,753] | 4,054 [3,995–5,286] | 1,858 [1,717–2,385] |
| Hybrid | 2 [2–2] | 79 [79–102] | 760,044 [760,044–760,044] | 1,533 [1,291–1,622] | 1,396 [1,155–1,666] | 585 [461–861] |
| Vol | 2 [2–2] | 79 [79–102] | 556,838 [556,838–556,838] | 3,191 [2,350–4,421] | 3,388 [2,422–4,293] | 1,331 [986–1,996] |
| Analogs | 3 [3–3] | 29,372 [29,372–29,395] | 393,243 [393,243–393,243] | 613 [478–1,118] | 974 [763–1,963] | 244 [241–441] |
| Technicals | 6 [6–6] | 237 [214–20,880] | 704,786 [704,786–704,786] | 1,843 [1,483–2,239] | 2,282 [1,810–2,832] | 740 [567–1,148] |
| Drivers | 4 [4–4] | 136 [136–228,910] | 1,153,670 [1,153,670–1,153,670] | 919 [682–999] | 1,190 [992–1,469] | 313 [239–426] |
| Seasonality | 4 [4–4] | 33,066 [33,043–33,066] | 9,775,826 [9,775,826–9,775,826] | 3,854 [1,987–3,964] | 3,450 [1,719–3,899] | 941 [516–1,288] |
| Trades | 1 [1–1] | 119 [119–119] | 35 [35–35] | 273 [230–321] | 222 [167–305] | 85 [52–108] |
| Studies | 1 [1–1] | 155 [132–155] | 103 [103–103] | 244 [228–268] | 171 [135–239] | 59 [29–112] |
| Deep dives | 2 [2–2] | 374 [374–397] | 998 [998–998] | 486 [448–594] | 258 [200–327] | 63 [37–104] |
| Alt data | 1 [1–1] | 52 [52–590,233] | 1,942,812 [1,942,812–1,942,812] | 1,733 [1,478–3,369] | 1,630 [1,375–3,024] | 586 [505–1,349] |
| YouTube | 3 [3–3] | 470 [447–470] | 999 [999–999] | 575 [471–853] | 455 [312–932] | 120 [69–175] |
| Podcast | 2 [2–2] | 373 [373–396] | 997 [997–997] | 508 [485–556] | 338 [224–342] | 62 [50–91] |
| Substack | 2 [2–2] | 397 [374–397] | 998 [998–998] | 596 [423–891] | 386 [187–743] | 86 [41–314] |
| Voices | 1 [1–1] | 114 [91–114] | 42 [42–42] | 384 [335–440] | 289 [228–363] | 106 [73–159] |
| Review | 1 [1–1] | 70 [70–93] | 25 [25–25] | 251 [211–280] | 140 [93–192] | 39 [34–50] |
| Questions | 1 [1–1] | 88 [65–88] | 16 [16–16] | 316 [273–474] | 240 [191–416] | 99 [68–155] |
| Milton Berg | 1 [1–1] | 32,582 [32,582–32,605] | 114,062 [114,062–114,062] | 714 [537–756] | 565 [419–716] | 297 [217–367] |
| Countries | 4 [4–4] | 228 [205–228] | 2,094,581 [2,094,581–2,094,581] | 2,084 [1,498–2,571] | 2,497 [1,603–3,001] | 680 [617–817] |
| Older pages | 1 [1–1] | 298 [275–298] | 947 [947–947] | 260 [230–279] | 192 [162–213] | 72 [60–76] |
| Comparison | 1 [1–1] | 115 [115–115] | 54 [54–54] | 307 [288–632] | 202 [167–513] | 70 [55–352] |
| News (return) | 0 [0–0] | 0 [0–0] | 0 [0–0] | 212 [90–297] | 254 [111–315] | 139 [47–224] |

Browser first contentful paint on navigation was 1,444 [900–2,188] ms.

### Desktop • cold

| Entry | Requests | Wire bytes | Decoded bytes | Content ms | Main ms | Longest ms |
|---|---:|---:|---:|---:|---:|---:|
| First load (News) | 62 [62–62] | 594,335 [594,335–594,358] | 1,803,137 [1,803,137–1,803,137] | 2,984 [2,004–4,348] | 2,122 [1,429–3,105] | 451 [274–700] |
| Movers | 4 [4–4] | 55,448 [55,425–55,448] | 190,604 [190,604–190,604] | 310 [177–820] | 514 [208–676] | 165 [69–180] |
| Watch | 1 [1–1] | 5,744 [5,721–5,744] | 29,524 [29,524–29,524] | 55 [42–82] | 51 [40–82] | 14 [11–26] |
| Asia flows | 3 [3–3] | 153,927 [153,927–153,927] | 342,923 [342,923–342,923] | 234 [127–284] | 278 [159–374] | 108 [69–141] |
| Themes | 1 [1–1] | 189 [189–212] | 189 [189–189] | 41 [35–75] | 25 [22–55] | 9 [7–26] |
| Grok | 1 [1–1] | 269 [269–292] | 936 [936–936] | 43 [35–50] | 39 [22–65] | 11 [6–31] |
| Health | 1 [1–1] | 9,660 [9,637–9,660] | 127,091 [127,091–127,091] | 284 [170–530] | 847 [336–1,038] | 441 [93–569] |
| Positioning | 1 [1–1] | 153 [153–176] | 121 [121–121] | 73 [52–120] | 64 [50–119] | 22 [21–32] |
| CFTC | 3 [3–3] | 43,583 [43,560–43,583] | 190,428 [190,428–190,428] | 280 [222–519] | 314 [293–625] | 130 [106–217] |
| Historical data | 3 [3–3] | 28,403 [28,380–28,426] | 107,928 [107,928–107,928] | 140 [92–148] | 133 [105–210] | 44 [21–64] |
| Trend | 5 [5–5] | 119,602 [119,556–119,602] | 934,964 [934,964–934,964] | 711 [485–950] | 891 [676–1,203] | 346 [232–613] |
| Hybrid | 2 [2–2] | 109,816 [109,816–109,816] | 760,044 [760,044–760,044] | 356 [289–831] | 323 [265–855] | 174 [149–388] |
| Vol | 2 [2–2] | 74,284 [74,284–74,307] | 556,838 [556,838–556,838] | 619 [496–748] | 593 [476–725] | 311 [268–409] |
| Analogs | 3 [3–3] | 136,524 [136,501–136,524] | 393,243 [393,243–393,243] | 141 [105–178] | 394 [251–566] | 193 [85–252] |
| Technicals | 6 [6–6] | 85,838 [85,838–85,861] | 704,786 [704,786–704,786] | 503 [450–807] | 756 [703–1,061] | 201 [165–565] |
| Drivers | 4 [4–4] | 228,864 [228,864–228,887] | 1,153,670 [1,153,670–1,153,670] | 213 [157–303] | 364 [265–405] | 92 [64–107] |
| Seasonality | 4 [4–4] | 1,571,435 [1,571,435–1,571,435] | 9,775,826 [9,775,826–9,775,826] | 1,742 [1,537–1,834] | 1,069 [923–1,236] | 295 [252–349] |
| Trades | 1 [1–1] | 102 [102–102] | 35 [35–35] | 64 [47–117] | 75 [48–128] | 16 [14–30] |
| Studies | 1 [1–1] | 155 [132–155] | 103 [103–103] | 47 [38–70] | 35 [24–60] | 9 [8–23] |
| Deep dives | 2 [2–2] | 374 [374–374] | 998 [998–998] | 54 [46–76] | 39 [35–60] | 8 [7–12] |
| Alt data | 1 [1–1] | 590,233 [590,233–590,233] | 1,942,812 [1,942,812–1,942,812] | 566 [566–676] | 328 [260–365] | 116 [111–132] |
| YouTube | 3 [3–3] | 447 [447–447] | 999 [999–999] | 66 [58–106] | 55 [51–100] | 16 [12–24] |
| Podcast | 2 [2–2] | 373 [373–396] | 997 [997–997] | 64 [54–70] | 51 [43–68] | 10 [9–16] |
| Substack | 2 [2–2] | 374 [374–397] | 998 [998–998] | 61 [57–68] | 48 [42–69] | 12 [9–13] |
| Voices | 1 [1–1] | 91 [91–114] | 42 [42–42] | 51 [39–75] | 40 [36–71] | 17 [12–26] |
| Review | 1 [1–1] | 70 [70–93] | 25 [25–25] | 37 [29–50] | 20 [13–38] | 8 [4–14] |
| Questions | 1 [1–1] | 65 [65–88] | 16 [16–16] | 48 [37–153] | 40 [33–62] | 14 [11–22] |
| Milton Berg | 1 [1–1] | 32,582 [32,582–32,605] | 114,062 [114,062–114,062] | 146 [106–174] | 166 [87–285] | 62 [39–99] |
| Countries | 4 [4–4] | 372,994 [372,994–372,994] | 2,094,581 [2,094,581–2,094,581] | 604 [494–807] | 808 [545–909] | 202 [120–271] |
| Older pages | 1 [1–1] | 298 [275–298] | 947 [947–947] | 66 [43–91] | 51 [34–70] | 18 [13–30] |
| Comparison | 1 [1–1] | 92 [92–92] | 54 [54–54] | 60 [43–77] | 44 [30–87] | 16 [9–33] |
| News (return) | 0 [0–0] | 0 [0–0] | 0 [0–0] | 34 [19–58] | 36 [18–60] | 21 [11–36] |

Browser first contentful paint on navigation was 2,536 [1,796–3,364] ms.

### Desktop • warm

| Entry | Requests | Wire bytes | Decoded bytes | Content ms | Main ms | Longest ms |
|---|---:|---:|---:|---:|---:|---:|
| First load (News) | 6 [6–6] | 10,358 [10,358–10,358] | 1,842,677 [1,842,677–1,842,677] | 548 [514–760] | 469 [436–606] | 101 [68–153] |
| Movers | 3 [3–3] | 106 [106–106] | 190,604 [190,604–190,604] | 121 [104–209] | 145 [119–263] | 66 [40–110] |
| Watch | 1 [1–1] | 28 [28–51] | 29,524 [29,524–29,524] | 48 [42–66] | 40 [30–59] | 14 [10–18] |
| Asia flows | 2 [2–2] | 56 [56–56] | 303,383 [303,383–303,383] | 122 [87–129] | 113 [84–132] | 60 [46–66] |
| Themes | 1 [1–1] | 212 [212–212] | 189 [189–189] | 30 [20–58] | 19 [14–31] | 6 [4–11] |
| Grok | 1 [1–1] | 269 [269–292] | 936 [936–936] | 32 [24–52] | 21 [17–28] | 6 [4–13] |
| Health | 1 [1–1] | 9,637 [9,637–9,660] | 127,091 [127,091–127,091] | 274 [253–336] | 593 [543–913] | 249 [205–336] |
| Positioning | 1 [1–1] | 176 [153–176] | 121 [121–121] | 57 [38–62] | 51 [40–55] | 16 [10–18] |
| CFTC | 3 [3–3] | 354 [354–377] | 190,428 [190,428–190,428] | 231 [212–253] | 254 [231–280] | 104 [93–114] |
| Historical data | 1 [1–1] | 601 [601–624] | 107,928 [107,928–107,928] | 99 [79–139] | 113 [93–211] | 53 [32–69] |
| Trend | 5 [5–5] | 266 [266–289] | 934,964 [934,964–934,964] | 631 [420–870] | 838 [527–1,067] | 332 [176–418] |
| Hybrid | 2 [2–2] | 79 [79–79] | 760,044 [760,044–760,044] | 318 [189–360] | 322 [185–361] | 157 [105–190] |
| Vol | 2 [2–2] | 56 [56–79] | 556,838 [556,838–556,838] | 674 [392–850] | 845 [380–851] | 280 [215–491] |
| Analogs | 3 [3–3] | 29,372 [29,349–29,372] | 393,243 [393,243–393,243] | 128 [90–225] | 236 [188–539] | 94 [61–208] |
| Technicals | 6 [6–6] | 191 [168–191] | 704,786 [704,786–704,786] | 363 [264–547] | 558 [371–842] | 147 [117–217] |
| Drivers | 4 [4–4] | 113 [113–136] | 1,153,670 [1,153,670–1,153,670] | 193 [173–282] | 317 [265–442] | 96 [77–110] |
| Seasonality | 4 [4–4] | 33,043 [33,020–33,043] | 9,775,826 [9,775,826–9,775,826] | 822 [791–1,364] | 821 [744–1,400] | 263 [206–418] |
| Trades | 1 [1–1] | 102 [102–102] | 35 [35–35] | 56 [38–102] | 43 [35–348] | 17 [12–54] |
| Studies | 1 [1–1] | 132 [132–155] | 103 [103–103] | 46 [40–60] | 30 [23–48] | 9 [7–17] |
| Deep dives | 2 [2–2] | 374 [374–397] | 998 [998–998] | 65 [44–84] | 49 [35–124] | 10 [7–85] |
| Alt data | 1 [1–1] | 52 [52–52] | 1,942,812 [1,942,812–1,942,812] | 328 [241–406] | 307 [238–380] | 103 [97–212] |
| YouTube | 3 [3–3] | 447 [424–447] | 999 [999–999] | 81 [63–88] | 64 [45–73] | 19 [13–24] |
| Podcast | 2 [2–2] | 373 [373–396] | 997 [997–997] | 56 [50–75] | 41 [37–59] | 8 [7–20] |
| Substack | 2 [2–2] | 374 [374–374] | 998 [998–998] | 54 [49–89] | 43 [27–72] | 7 [6–20] |
| Voices | 1 [1–1] | 114 [91–114] | 42 [42–42] | 42 [37–71] | 46 [23–111] | 12 [8–29] |
| Review | 1 [1–1] | 70 [70–93] | 25 [25–25] | 48 [42–69] | 23 [20–52] | 9 [7–36] |
| Questions | 1 [1–1] | 65 [65–88] | 16 [16–16] | 50 [39–51] | 41 [22–78] | 14 [7–27] |
| Milton Berg | 1 [1–1] | 32,582 [32,582–32,605] | 114,062 [114,062–114,062] | 132 [103–376] | 123 [80–388] | 68 [42–132] |
| Countries | 4 [4–4] | 205 [182–205] | 2,094,581 [2,094,581–2,094,581] | 410 [288–753] | 683 [341–1,012] | 226 [117–274] |
| Older pages | 1 [1–1] | 275 [275–298] | 947 [947–947] | 51 [32–114] | 31 [23–225] | 12 [10–34] |
| Comparison | 1 [1–1] | 92 [92–115] | 54 [54–54] | 47 [44–82] | 33 [21–82] | 10 [5–20] |
| News (return) | 0 [0–0] | 0 [0–0] | 0 [0–0] | 23 [13–174] | 27 [15–175] | 17 [9–149] |

Browser first contentful paint on navigation was 456 [396–612] ms.

## Which scheduled jobs take longest?

**Countries is the persistent delay.** Its 86 completed scheduled runs took 895 s at the median (14 min 55 s) and 1,902 s at worst. The fetch step led on every run and took a median 799.5 s. Excluding its one failure gives 890 s for the workflow. Analogs is higher at 1,247 s, but only **one** scheduled run finished inside the window. Its collect-and-verify step took 1,152 s.

The [desk clock](../../.github/workflows/desk-health-clock.yml#L24-L40) waits 30 minutes between launches by design. Five successful scheduled copies had a median elapsed time of 21,984 s and their loop took a median 19,815 s. Another 43 were cancelled without a recorded job. They explain the shorter all-outcome median and the missing step. Do not read this as computation time.

### Direct schedules

Window from 13 Dec 2026 09:50 UTC inclusive through 27 Dec 09:50 UTC exclusive, by creation time. Fourteen disjoint, paginated daily queries returned **2,549 unique runs**. Of 632 with event `schedule`, 630 finished before the cut, with 578 successes, nine failures and 43 cancellations, across 20 workflow files and 844 recorded jobs. One more Analogs run completed after the cut and one clock was pending. [Money due](../../.github/workflows/flowcal.yml#L3-L7) added its schedule on 27 Dec. It had a push and no observed scheduled run, so it has no median.

Elapsed seconds are `updated_at − run_started_at` for the last attempt, including waits after start. Each step uses its own end and start. In a parallel run the largest single step is an indication of where the time goes. Parallel steps overlap. The winning name is the most frequent per-run longest step. Its median uses only runs it won. The link opens the slowest run and the last column identifies its largest step. Non-success includes cancellations. Public job metadata only, no logs or dispatches.

| Workflow | Runs | Non-success | Median s | Worst s | Most frequent longest step (wins, median s when longest) | Longest step in worst run (s) |
|---|---:|---:|---:|---:|---|---|
| desk-health-clock.yml | 48 | 43 | 7649.5 | [28799](https://github.com/mayank201181/Claudemacrotrades/actions/runs/50527402427) | No step (43, 0) | Start Desk health every 30 minutes, then hand over to a fresh run (19814) |
| analogs.yml | 1 | 0 | 1247 | [1247](https://github.com/mayank201181/Claudemacrotrades/actions/runs/50603308782) | Collect public inputs and verify the derived files (1, 1152) | Collect public inputs and verify the derived files (1152) |
| countries.yml | 86 | 1 | 895 | [1902](https://github.com/mayank201181/Claudemacrotrades/actions/runs/51485811205) | fetch (86, 799.5) | fetch (980) |
| technicals.yml | 28 | 1 | 682 | [885](https://github.com/mayank201181/Claudemacrotrades/actions/runs/49492742391) | Refresh completed sessions and audit the release (25, 312) | Refresh completed sessions and audit the release (318) |
| miltonberg.yml | 14 | 2 | 498 | [695](https://github.com/mayank201181/Claudemacrotrades/actions/runs/51715811987) | Build mb.json (derived signals and backtest statistics, public sources) (14, 478) | Build mb.json (derived signals and backtest statistics, public sources) (666) |
| hybrid.yml | 42 | 0 | 456.5 | [780](https://github.com/mayank201181/Claudemacrotrades/actions/runs/50201636625) | Refresh quotes and derive dashboard (42, 355) | Refresh quotes and derive dashboard (361) |
| alt.yml | 36 | 0 | 276.5 | [610](https://github.com/mayank201181/Claudemacrotrades/actions/runs/50664608109) | Build alt.json and alt_summary.txt (derived comparisons, public sources) (36, 247) | Build alt.json and alt_summary.txt (derived comparisons, public sources) (584) |
| asiaflows.yml | 43 | 0 | 268 | [747](https://github.com/mayank201181/Claudemacrotrades/actions/runs/49918030418) | Build asiaflows.json and asiaflows_summary.txt (43, 246) | Build asiaflows.json and asiaflows_summary.txt (495) |
| flows.yml | 23 | 4 | 171 | [229](https://github.com/mayank201181/Claudemacrotrades/actions/runs/51416666915) | Build and validate an isolated aggregate commit (23, 131) | Build and validate an isolated aggregate commit (171) |
| trendlabels.yml | 67 | 0 | 170 | [314](https://github.com/mayank201181/Claudemacrotrades/actions/runs/50423345092) | Build labels.json (labels, dates and unit-free ratios only; no price levels) (67, 121) | Build labels.json (labels, dates and unit-free ratios only; no price levels) (266) |
| drivers.yml | 20 | 0 | 108.5 | [189](https://github.com/mayank201181/Claudemacrotrades/actions/runs/50107150960) | Build drivers.json (derived statistics only) (20, 39) | Build drivers.json (derived statistics only) (128) |
| technicals_h4.yml | 39 | 0 | 83 | [107](https://github.com/mayank201181/Claudemacrotrades/actions/runs/51226464510) | Build (39, 40) | Build (51) |
| nextdays.yml | 2 | 0 | 66.5 | [70](https://github.com/mayank201181/Claudemacrotrades/actions/runs/52008493382) | Read the calendars and the markets (2, 42.5) | Read the calendars and the markets (45) |
| desk-health.yml | 52 | 0 | 38.5 | [70](https://github.com/mayank201181/Claudemacrotrades/actions/runs/51617777067) | Check every tab and re-run what is behind (46, 13) | Check every tab and re-run what is behind (40) |
| event_analogs.yml | 4 | 0 | 36 | [37](https://github.com/mayank201181/Claudemacrotrades/actions/runs/51710407645) | Run python -m pip install pandas==2.2.3 numpy==2.3.5 exchange-calendars==4.13.4 (2, 11.5) | Count every past case of each setup (12) |
| cftc.yml | 22 | 1 | 31 | [88](https://github.com/mayank201181/Claudemacrotrades/actions/runs/50555990557) | Run python -m pip install pandas==2.2.3 requests==2.32.3 (19, 10) | Build cftc.json and hist.json (derived statistics only) (65) |
| c09odds.yml | 12 | 0 | 30 | [43](https://github.com/mayank201181/Claudemacrotrades/actions/runs/50429266618) | Install pinned requirements (11, 11) | Install pinned requirements (11) |
| attention_forward.yml | 1 | 0 | 23 | [23](https://github.com/mayank201181/Claudemacrotrades/actions/runs/50611964056) | Event and date gate (1, 1) | Event and date gate (1) |
| events48h.yml | 42 | 0 | 16 | [36](https://github.com/mayank201181/Claudemacrotrades/actions/runs/50783432595) | Run actions/checkout@v4 (33, 2) | Set up job (2) |
| seasonality.yml | 48 | 0 | 11 | [31](https://github.com/mayank201181/Claudemacrotrades/actions/runs/51293788878) | Find the newest seasonality artifact from main (39, 1) | Find the newest seasonality artifact from main (5) |

### Other triggers

For jobs on private timers and public hand-offs, event names alone cannot identify a regular schedule. This separate comparison uses completed `workflow_dispatch`, `workflow_run` and marker-push events inside the same window. Manual and automatic dispatches are mixed. History is a useful contrast. Eleven of 19 runs spent their longest step waiting for New York close publications. The overall median was 4,319 s. This group contains 1,644 completed events across 26 workflow files. Of 924 dispatches, 923 completed before the cut. All 706 follow-on runs and 15 marker or trigger pushes did. The two re-run receipts in the full window were ordinary pushes outside both tables. The same method applies.

| Workflow | Runs | Non-success | Median s | Worst s | Most frequent longest step (wins, median s when longest) | Longest step in worst run (s) |
|---|---:|---:|---:|---:|---|---|
| desk-health-clock.yml | 37 | 4 | 19827 | [19840](https://github.com/mayank201181/Claudemacrotrades/actions/runs/51524364289) | Start Desk health every 30 minutes, then hand over to a fresh run (33, 19815) | Start Desk health every 30 minutes, then hand over to a fresh run (19818) |
| history.yml | 19 | 4 | 4319 | [4877](https://github.com/mayank201181/Claudemacrotrades/actions/runs/51450095691) | Wait for the New York close publications (11, 2358) | Wait for the New York close publications (2354) |
| attention_forward.yml | 2 | 1 | 2385 | [2607](https://github.com/mayank201181/Claudemacrotrades/actions/runs/50094539797) | Run python -m research.c13.build --work "$RUNNER_TEMP/c13" (2, 2325.5) | Run python -m research.c13.build --work "$RUNNER_TEMP/c13" (2564) |
| analogs.yml | 16 | 3 | 1720.5 | [2796](https://github.com/mayank201181/Claudemacrotrades/actions/runs/51045375558) | Collect public inputs and verify the derived files (16, 1627) | Collect public inputs and verify the derived files (2671) |
| countries.yml | 3 | 0 | 1374 | [1595](https://github.com/mayank201181/Claudemacrotrades/actions/runs/50044608673) | fetch (3, 810) | fetch (742) |
| technicals.yml | 29 | 2 | 810 | [1748](https://github.com/mayank201181/Claudemacrotrades/actions/runs/49917473075) | Refresh completed sessions and audit the release (25, 341) | Refresh completed sessions and audit the release (339) |
| desk-jobs-trigger.yml | 15 | 0 | 691 | [1204](https://github.com/mayank201181/Claudemacrotrades/actions/runs/49917444656) | Start Vol once Hybrid is done, then the desk health check (15, 670) | Start Vol once Hybrid is done, then the desk health check (1189) |
| hybrid.yml | 29 | 0 | 626 | [1185](https://github.com/mayank201181/Claudemacrotrades/actions/runs/49917463231) | Refresh quotes and derive dashboard (29, 419) | Refresh quotes and derive dashboard (458) |
| alt.yml | 1 | 0 | 449 | [449](https://github.com/mayank201181/Claudemacrotrades/actions/runs/49874102087) | Build alt.json and alt_summary.txt (derived comparisons, public sources) (1, 194) | Build alt.json and alt_summary.txt (derived comparisons, public sources) (194) |
| trendlabels.yml | 25 | 0 | 237 | [902](https://github.com/mayank201181/Claudemacrotrades/actions/runs/49917478052) | Build labels.json (labels, dates and unit-free ratios only; no price levels) (25, 171) | Build labels.json (labels, dates and unit-free ratios only; no price levels) (268) |
| asiaflows.yml | 17 | 0 | 235 | [1014](https://github.com/mayank201181/Claudemacrotrades/actions/runs/49797701892) | Build asiaflows.json and asiaflows_summary.txt (15, 206) | Run python -m asiaflows.probe (11) |
| flows.yml | 41 | 8 | 174 | [220](https://github.com/mayank201181/Claudemacrotrades/actions/runs/51475485379) | Build and validate an isolated aggregate commit (41, 134) | Build and validate an isolated aggregate commit (160) |
| attention.yml | 26 | 0 | 172 | [1177](https://github.com/mayank201181/Claudemacrotrades/actions/runs/51675913156) | Collect optional public scanner and moves while the tab jobs run (16, 140) | Wait for this morning's Hybrid, Vol, Technicals and Trend workflows (1029) |
| desk-jobs-marker.yml | 14 | 0 | 162 | [171](https://github.com/mayank201181/Claudemacrotrades/actions/runs/50686674439) | Remove the marker branch if it carries nothing but trigger/last.txt (14, 152) | Remove the marker branch if it carries nothing but trigger/last.txt (151) |
| vol.yml | 105 | 3 | 122 | [225](https://github.com/mayank201181/Claudemacrotrades/actions/runs/51185213547) | Build and audit the Vol tables (102, 76.5) | Build and audit the Vol tables (172) |
| drivers.yml | 31 | 0 | 113 | [253](https://github.com/mayank201181/Claudemacrotrades/actions/runs/50415013012) | Build drivers.json (derived statistics only) (31, 40) | Build drivers.json (derived statistics only) (164) |
| technicals_h4.yml | 92 | 0 | 82 | [145](https://github.com/mayank201181/Claudemacrotrades/actions/runs/50056068956) | Build (91, 41) | Build (38) |
| nextdays.yml | 2 | 0 | 70 | [77](https://github.com/mayank201181/Claudemacrotrades/actions/runs/51962260592) | Read the calendars and the markets (2, 44.5) | Read the calendars and the markets (44) |
| desk-health.yml | 959 | 21 | 43 | [921](https://github.com/mayank201181/Claudemacrotrades/actions/runs/50647914172) | Check every tab and re-run what is behind (853, 15) | Check every tab and re-run what is behind (12) |
| event_analogs.yml | 5 | 0 | 42 | [43](https://github.com/mayank201181/Claudemacrotrades/actions/runs/51855461868) | Count every past case of each setup (3, 11) | Run python -m pip install pandas==2.2.3 numpy==2.3.5 exchange-calendars==4.13.4 (9) |
| c09odds.yml | 8 | 0 | 40 | [52](https://github.com/mayank201181/Claudemacrotrades/actions/runs/51450113969) | Install pinned requirements (7, 12) | Install pinned requirements (13) |
| moves_late.yml | 25 | 4 | 27 | [3646](https://github.com/mayank201181/Claudemacrotrades/actions/runs/51686659521) | Run python -m pip install numpy==2.3.5 pandas==2.2.3 -r scripts/freshness_requirements.txt (20, 8) | Wait for the late closes and add them (3620) |
| cftc.yml | 5 | 0 | 26 | [37](https://github.com/mayank201181/Claudemacrotrades/actions/runs/50096006936) | Run python -m pip install pandas==2.2.3 requests==2.32.3 (5, 9) | Run python -m pip install pandas==2.2.3 requests==2.32.3 (10) |
| seasonality.yml | 56 | 0 | 20 | [64](https://github.com/mayank201181/Claudemacrotrades/actions/runs/51206078717) | Publish to seasonality-data (38, 4) | Publish to seasonality-data (5) |
| events48h.yml | 81 | 1 | 15 | [33](https://github.com/mayank201181/Claudemacrotrades/actions/runs/51109954305) | Run actions/checkout@v4 (68, 2) | Run actions/checkout@v4 (3) |
| history-marker.yml | 1 | 0 | 5 | [5](https://github.com/mayank201181/Claudemacrotrades/actions/runs/49176896283) | Append only if this marker revision omits History (1, 2) | Append only if this marker revision omits History (2) |

## Replay

Run from the report checkout with a new scratch directory outside Git. Use the pinned checkout in `$W/before` and a Node installation that can resolve Playwright from these scripts. `CHROMIUM` defaults to `/usr/bin/chromium`. The stock browser must be available locally. The setup fetches public inputs. The actual page walks use only the lab.

```sh
W=$(mktemp -d)
git worktree add --detach "$W/before" 42c10620dbe162e5213399573bf5bfed21ea9dc8
python3 research/c53/snapshot.py "$W"
curl -fsSL https://cdn.jsdelivr.net/npm/@supabase/supabase-js@2.45.4/dist/umd/supabase.min.js -o "$W/supabase.min.js"
npm pack --pack-destination "$W" --ignore-scripts @fontsource-variable/inter@6.0.1 @fontsource-variable/jetbrains-mono@6.0.1
tar -xOf "$W/fontsource-variable-inter-6.0.1.tgz" package/files/inter-latin-wght-normal.woff2 > "$W/0.woff2"
tar -xOf "$W/fontsource-variable-jetbrains-mono-6.0.1.tgz" package/files/jetbrains-mono-latin-wght-normal.woff2 > "$W/1.woff2"
python3 research/c53/variants.py "$W"
node research/c53/paired.cjs "$W" 5 > "$W/pairs.jsonl"
node research/c53/bench.cjs "$W" "$W/before" 390 5 > "$W/matrix-phone.jsonl"
node research/c53/bench.cjs "$W" "$W/before" 1280 5 > "$W/matrix-desktop.jsonl"
python3 research/c53/speed_table.py "$W" paired
python3 research/c53/speed_table.py "$W" matrix
```

The SDK SHA-256 was `96277ec00e19df476d7396a8a2586b41ed1033dcf680f5aa79b0c556059792b8`. Font hashes were `547e20084dd8c790810ed9d511253308763e1843eaf701fcb2119e6f317074fc` (Inter) and `71994b58182d2fc513ba3b7b540a23e4c9b27f75012c14c330229ee7ad0f228a` (JetBrains Mono).

For the independent method run `node research/c53/speed_review.cjs research/c53/local.cjs "$W" "$W/before" 5 123 > "$W/review.jsonl"` and `python3 research/c53/speed_summary.py "$W/review.jsonl"`. The recovery probes use `node research/c53/guard_speed.cjs research/c53/local.cjs "$W"`. Run the methods one at a time. Trial records, screenshots, public files and traces stay outside the checkout.

For public run metadata [github.py](github.py) uses GET requests only. With access already available, `python3 research/c53/github.py "$W" cron` and `python3 research/c53/github.py "$W" related` rebuild the two workflow tables. Retention and later changes to a run can affect future results.
