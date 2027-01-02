/* Tested odds (31 Dec 2026): how often the counts on the Seasonality and Hybrid tabs came true the next time.
   Figures: dash.config 'research_tab', key `calibration` (never in this public repo), read through rpc dash_research.
   Without them (share views, a failed read, another lookback) nothing is added and the pages look as before.
     season10: { "7": [wins, cases, ordinary %], ... }          ten-year seasonal counts, 7 to 10 out of 10
     recheck:  optional text, e.g. why the figures are being rechecked; while it is there every figure says so
     cond:     [ [min anchor hits, [[min shown %, hits, cases, ordinary %], ...]], ... ]   both ascending */
(() => {
  'use strict';
  let data = null, at = 0, busy = null;
  const ok = (r) => Array.isArray(r) && r.length >= 3 && r.every(Number.isFinite) && r[r.length - 2] > 0;
  const whole = (n) => n.toLocaleString('en-GB');
  // Never holds a page back for more than two seconds; a late answer serves the next draw.
  function load(rpc) {
    if (data && Date.now() - at < 30 * 60000) return Promise.resolve();
    if (typeof rpc !== 'function') return Promise.resolve();
    busy = busy || Promise.resolve().then(() => rpc('dash_research', {})).then((x) => { if (x && x.calibration) { data = x.calibration; at = Date.now(); } })
      .catch(() => {}).finally(() => { busy = null; });
    return Promise.race([busy, new Promise((r) => setTimeout(r, 2000))]);
  }
  const warn = () => (data.recheck ? `Being rechecked: ${data.recheck} ` : '');
  function season(hit, n) {
    const r = n === 10 && data?.season10?.[hit];
    if (!ok(r)) return null;
    const [wins, cases, base] = r;
    return { rate: 100 * wins / cases, base, recheck: !!data.recheck, title: `${warn()}In our test, ${hit} of 10 went the same way again the next year ${whole(wins)} of ${whole(cases)} times. Any window of the same markets did so ${base.toFixed(0)}% of the time.` };
  }
  function conditional(shown, anchorHits) {
    const last = (rows, x) => (Array.isArray(rows) ? rows.filter((r) => r[0] <= x).pop() : null);
    const r = Number.isFinite(shown) && Number.isFinite(anchorHits) ? last(last(data?.cond, anchorHits)?.[1], 100 * shown + 1e-9) : null;
    if (!ok(r)) return null;
    const [, hits, cases, base] = r;
    return { rate: 100 * hits / cases, base, recheck: !!data.recheck, title: `${warn()}In our test over 10 sessions, figures like this one came true ${whole(hits)} of ${whole(cases)} times. The partner made that move in ${base.toFixed(0)}% of all windows.` };
  }
  window.MacroDeskOdds = { load, season, conditional };
})();
