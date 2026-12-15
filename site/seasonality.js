/* Macro Desk — Seasonality tab (15 Dec 2026, owner's ask from screenshots of a Bloomberg seasonality dashboard).
   Data: seasonality/build.py runs inside the History job over every History series and the Seasonality workflow
   publishes derived statistics (per-year window moves, month and ISO-week moves, analog dates, a 1-year
   walk-forward check) to the public seasonality-data branch. No price levels. This file only reads and draws.
   Views: Briefing (entries at the latest close), Upcoming (entries over the next 10 weekdays), Multi-table (month and
   week heatmaps), Alignment (month + week agree), Analogs (path shape matches), Deep dive (one instrument).
   Honesty columns the screenshots do not have: "Luck" = chance a coin flip gives at least this hit rate in either
   direction, and the expected count of signals by luck alone at the chosen filter. app.js calls
   MacroDeskSeasonality.render(el, deps). */
(() => {
  const BASE = 'https://raw.githubusercontent.com/mayank201181/Claudemacrotrades/seasonality-data/';
  const cache = {}; let gen = 0;
  const st = { view: 'briefing', group: 'FX', h: 5, lb: 3, hit: 100, med: 0.2, next: 10, metric: 'med', clb: 3,
    period: 'mw', month: null, week: null, path: 42, dist: 0.2, sid: '', dh: 5, sort: null };
  const VIEWS = [['briefing', 'Briefing'], ['upcoming', 'Upcoming'], ['multi', 'Multi-table'], ['align', 'Alignment'],
    ['analogs', 'Analogs'], ['deep', 'Deep dive']];
  const MON = 'Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec'.split(' ');

  const get = (name) => {
    if (!cache[name]) {
      const bust = Math.floor(Date.now() / 600000);
      cache[name] = fetch(BASE + name + '?t=' + bust, { credentials: 'omit', cache: 'no-cache' })
        .then((r) => { if (!r.ok) throw new Error(name + ' HTTP ' + r.status); return r.json(); })
        .catch((e) => { delete cache[name]; throw e; });
    }
    return cache[name];
  };
  const slug = (s) => s.toLowerCase().replace(/[^a-z0-9]+/g, '_').replace(/^_|_$/g, '');

  // ---- numbers -------------------------------------------------------------------------------------------
  const fin = (v) => v != null && Number.isFinite(v);
  const unitTxt = (u) => (u === '%' ? '%' : ' ' + u);
  const fmt = (v, s, nd) => {
    if (!fin(v)) return '—';
    const x = v / s.scale; const d = nd ?? (s.unit === 'bp' ? 1 : 2);
    return (x > 0 ? '+' : '') + x.toFixed(d) + unitTxt(s.unit);
  };
  const thr = (s, med) => (s.unit === 'bp' ? med * 10 : med) * s.scale; // in stored units
  function stats(vals) {
    const v = vals.filter(fin); const n = v.length;
    if (!n) return null;
    const o = [...v].sort((a, b) => a - b);
    const med = n % 2 ? o[(n - 1) / 2] : (o[n / 2 - 1] + o[n / 2]) / 2;
    const sign = Math.sign(med);
    const hit = sign ? v.filter((x) => Math.sign(x) === sign).length : 0;
    const up = v.filter((x) => x > 0).length;
    let maxI = 0, minI = 0; vals.forEach((x, i) => { if (fin(x)) { if (!fin(vals[maxI]) || x > vals[maxI]) maxI = i; if (!fin(vals[minI]) || x < vals[minI]) minI = i; } });
    return { n, med, avg: v.reduce((a, b) => a + b, 0) / n, hit, up, sign, rate: sign ? hit / n : 0, max: vals[maxI], maxI, min: vals[minI], minI };
  }
  const C = (n, k) => { let r = 1; for (let i = 1; i <= k; i++) r = (r * (n - k + i)) / i; return r; };
  // Chance a fair coin gives a hit rate >= k/n in either direction.
  function luck(k, n) {
    if (!n) return 1;
    const kk = Math.max(k, n - k); let p = 0;
    for (let i = kk; i <= n; i++) p += C(n, i);
    p /= 2 ** n;
    return Math.min(1, 2 * p - (2 * kk === n ? C(n, kk) / 2 ** n : 0));
  }
  function passLuck(n, hitPct) { // chance a coin passes the hit filter (either side) with n years
    const k = Math.ceil((hitPct / 100) * n - 1e-9);
    return k <= n / 2 ? 1 : luck(k, n);
  }
  const pctTxt = (p) => (p >= 0.995 ? '≈1' : p < 0.001 ? '<0.1%' : (p * 100).toFixed(p < 0.1 ? 1 : 0) + '%');
  const arrow = (sign) => (sign > 0 ? '<span class="pos">▲</span>' : sign < 0 ? '<span class="neg">▼</span>' : '');
  const hitCell = (x, strong) => (x ? `<b${strong ? '' : ' class="muted"'}>${Math.round(x.rate * 100)}%</b> <span class="small muted">${x.hit}/${x.n}</span> ${arrow(x.sign)}` : '<span class="muted">—</span>');
  // Rows whose own last close is older than the latest History close: say so on the row (AGENTS.md timeliness).
  const behindDays = (s, meta) => Math.round((Date.parse(meta.asof) - Date.parse(s.last)) / 86400000);
  const behind = (s, meta, esc) => (s.last < meta.asof ? ` <span class="pill missed" title="this instrument's own last close">stale by ${behindDays(s, meta)}d · last ${esc(s.last)}</span>` : '');
  const tone = (v) => (v > 0 ? 'pos' : v < 0 ? 'neg' : '');

  // ---- shared -----------------------------------------------------------------------------------------------
  const seg = (id, opts, cur, lab) => `<label class="ss-f"><span>${lab}</span><div class="seg" data-k="${id}">${opts.map(([v, l]) => `<button data-v="${v}" class="${String(v) === String(cur) ? 'active' : ''}">${l}</button>`).join('')}</div></label>`;
  const STYLE = `<style>
    .ss .ss-views{display:flex;flex-wrap:wrap;gap:6px;margin:6px 0 10px}
    .ss .ss-views button{font:inherit;font-size:13px;padding:4px 11px;border-radius:8px;border:1px solid var(--line);background:var(--panel);color:var(--ink);cursor:pointer}
    .ss .ss-views button.active{background:var(--ink);color:var(--panel);font-weight:600}
    .ss .ss-bar{display:flex;flex-wrap:wrap;gap:10px 14px;align-items:flex-end;margin:4px 0 8px}
    .ss .ss-f{display:flex;flex-direction:column;gap:3px;font-size:11px;color:var(--muted);text-transform:uppercase;letter-spacing:.03em}
    .ss .ss-f .seg button{font-size:12px;text-transform:none;letter-spacing:0}
    .ss table.grid td.num,.ss table.grid th.num{text-align:right;white-space:nowrap}
    .ss .ss-id{cursor:pointer;color:var(--accent);font-weight:600;text-decoration:underline dotted}
    .ss .ss-heat td{font-size:11.5px;text-align:right;white-space:nowrap;padding:2px 5px}
    .ss .ss-heat th{font-size:11px;padding:3px 5px}
    .ss .ss-heat td.cur,.ss .ss-heat th.cur{outline:2px solid var(--accent);outline-offset:-2px}
    .ss .ss-faded{opacity:.45}
    .ss .ss-lead{font-size:13px;margin:6px 0 8px;padding:8px 10px;border-left:3px solid var(--accent);background:var(--accent-soft);border-radius:6px}
    .ss .ss-two{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(380px,100%),1fr));gap:12px}
    .ss select,.ss input{font:inherit;font-size:13px;padding:3px 6px;border:1px solid var(--line);border-radius:6px;background:var(--panel);color:var(--ink)}
  </style>`;

  function head(meta, esc) {
    const built = new Date(meta.generated).toLocaleString('en-GB', { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit', timeZone: 'Asia/Singapore' });
    // Due = the latest completed New York 17:00 close, with three hours for History and this build (desk health
    // treats a tab as due from 07:15 SGT). Weekends roll back to Friday; market holidays are not modelled, so a
    // holiday shows as one session behind, never the other way round.
    const ny = new Date(new Date().toLocaleString('en-US', { timeZone: 'America/New_York' }));
    const due = new Date(Date.UTC(ny.getFullYear(), ny.getMonth(), ny.getDate()));
    if (ny.getHours() < 20) due.setUTCDate(due.getUTCDate() - 1);
    while (due.getUTCDay() % 6 === 0) due.setUTCDate(due.getUTCDate() - 1);
    const dueIso = due.toISOString().slice(0, 10);
    let missed = 0; for (const d = new Date(meta.asof + 'T00:00:00Z'); d < due;) { d.setUTCDate(d.getUTCDate() + 1); if (d.getUTCDay() % 6) missed++; }
    const late = meta.asof < dueIso;
    const stale = meta.series.filter((s) => s.last < meta.asof).length;
    const cov = meta.coverage || {};
    return `<div class="toolbar" style="margin:0 0 4px"><span class="small">Closes through <b>${esc(meta.asof)}</b> (History database, FX at the 17:00 New York close) · built ${esc(built)} SGT ·
      ${meta.series.length} instruments with 3+ years${cov.short ? ` · <details style="display:inline"><summary style="display:inline;cursor:pointer">${cov.short} with under 3 years left out</summary><span class="small muted">${(meta.short || []).map(([id, first]) => `${esc(id)} (from ${esc(first)})`).join(', ')}</span></details>` : ''}${cov.error ? ` · ${cov.error} failed` : ''}${stale ? ` · ${stale} behind the latest close` : ''}</span>
      ${late ? `<span class="pill missed">STALE by ${missed} session${missed > 1 ? 's' : ''}: last close ${esc(meta.asof)}, due ${esc(dueIso)}</span>` : ''}</div>`;
  }

  // ---- Briefing + Upcoming -------------------------------------------------------------------------------------
  const hIdx = (meta, h) => meta.horizons.indexOf(h);
  function rowStats(r, k, hi, lb) { return stats(r[k][hi].slice(0, lb)); }
  function passes(s, x, lb) { return x && x.n >= lb && x.sign && x.rate * 100 >= st.hit - 1e-9 && Math.abs(x.med) >= thr(s, st.med); }
  function btCell(meta, bt, sid) {
    const f = bt && bt[sid]; if (!f) return '<span class="muted">…</span>';
    const L = meta.lookbacks.indexOf(st.lb), H = hIdx(meta, st.h), K = meta.hits.indexOf(st.hit), M = meta.meds.indexOf(st.med);
    const at = (((L * meta.horizons.length + H) * meta.hits.length + K) * meta.meds.length + M) * 3;
    const [won, done, pend] = f.slice(at, at + 3);
    if (!done && !pend) return '<span class="muted">no fires</span>';
    const r = done ? won / done : null;
    return `<b class="${r == null ? '' : r > 0.5 ? 'pos' : r < 0.5 ? 'neg' : ''}">${done ? won + '/' + done : '0/0'}</b>${pend ? ` <span class="small muted">${pend} live</span>` : ''}`;
  }
  function luckFooter(meta, ups, k, hi, n) {
    let exp = 0, tested = 0;
    for (const s of meta.series) { if (st.group !== 'All' && s.group !== st.group) continue; const r = ups[s.id]; if (!r) continue;
      for (let kk = 0; kk < k; kk++) { const x = rowStats(r, kk, hi, st.lb); if (x && x.n >= st.lb) { tested++; exp += passLuck(x.n, st.hit); } } }
    return { exp, tested, n };
  }
  const groupSeg = (meta) => seg('group', [['All', 'All'], ...meta.groups.map((g) => [g.name, `${g.name} <span class="muted small">${g.count}</span>`])], st.group, 'Market');
  const filterBar = (meta, extra = '') => `<div class="ss-bar">${groupSeg(meta)}${extra}
      ${seg('h', meta.horizons.map((h) => [h, h + 'D']), st.h, 'Forward')}
      ${seg('lb', meta.lookbacks.map((l) => [l, l + 'Y']), st.lb, 'Lookback')}
      ${seg('hit', meta.hits.map((h) => [h, h + '%']), st.hit, 'Min hit')}
      ${seg('med', meta.meds.map((m) => [m, m + '% · ' + m * 10 + 'bp']), st.med, 'Min |median|')}</div>`;

  function briefing(el, meta, ups, bt, esc) {
    const hi = hIdx(meta, st.h); const rows = [];
    for (const s of meta.series) {
      if (st.group !== 'All' && s.group !== st.group) continue;
      const r = ups[s.id]; if (!r) continue;
      const x = rowStats(r, 0, hi, st.lb);
      if (!passes(s, x, st.lb)) continue;
      const all = meta.lookbacks.map((lb) => rowStats(r, 0, hi, lb));
      const agree = all.filter((y, i) => y && y.n >= meta.lookbacks[i] * 0.8 && y.sign === x.sign && y.rate * 100 >= st.hit - 1e-9).length;
      rows.push({ s, x, all, agree, luck: luck(x.hit, x.n) });
    }
    rows.sort((a, b) => b.agree - a.agree || a.luck - b.luck || Math.abs(b.x.med) / b.s.scale - Math.abs(a.x.med) / a.s.scale);
    const L = luckFooter(meta, ups, 1, hi);
    const exit = addWeekdays(meta.entries[0], st.h);
    el.innerHTML = filterBar(meta) + `
      <div class="ss-lead"><b>${rows.length}</b> signals for entry at the ${esc(meta.asof)} close, ${st.h} sessions out (exit ≈ ${esc(exit)}).
      A coin flip would hand you about <b>${L.exp.toFixed(0)}</b> of the ${L.tested} instruments tested at this filter. ${rows.length <= L.exp * 1.5 ? '<b>That is no better than luck: treat the list as noise unless 10Y/20Y agree and the 1-year walk-forward is positive.</b>' : 'More than luck alone, but rank by Agree and the walk-forward, not by the 3Y hit.'}</div>
      <div class="tablewrap"><table class="grid"><thead><tr><th>#</th><th>Instrument</th>
      <th class="num" title="lookbacks (3/5/10/20Y) that point the same way at the min hit rate">Agree</th>
      ${meta.lookbacks.map((l) => `<th class="num">${l}Y hit</th>`).join('')}
      <th class="num">${st.lb}Y median</th><th class="num">${st.lb}Y avg</th><th class="num" title="best and worst year in the lookback">Best / worst</th>
      <th class="num" title="chance a coin gives at least this hit rate in either direction">Luck</th>
      <th class="num" title="last ${meta.bt_sessions} sessions: every close where this exact rule fired, traded ${st.h} sessions in its direction, non-overlapping, before costs; won/completed">1Y walk-fwd</th></tr></thead><tbody>
      ${rows.map((o, i) => `<tr><td class="muted">${i + 1}</td><td><span class="ss-id" data-sid="${esc(o.s.id)}">${esc(o.s.id)}</span> <span class="small muted">${esc(o.s.name === o.s.id ? o.s.sub : o.s.name)}</span>${behind(o.s, meta, esc)}</td>
        <td class="num">${o.agree}/4</td>${o.all.map((y, j) => `<td class="num">${hitCell(y, y && y.n >= meta.lookbacks[j])}</td>`).join('')}
        <td class="num ${tone(o.x.med)}">${fmt(o.x.med, o.s)}</td><td class="num ${tone(o.x.avg)}">${fmt(o.x.avg, o.s)}</td>
        <td class="num small">${fmt(o.x.max, o.s)} / ${fmt(o.x.min, o.s)}</td><td class="num">${pctTxt(o.luck)}</td><td class="num">${btCell(meta, bt, o.s.id)}</td></tr>`).join('') || `<tr><td colspan="12" class="muted">Nothing passes this filter.</td></tr>`}
      </tbody></table></div>
      <p class="note">Each year: enter at the close on or before ${esc(meta.asof.slice(5))} and exit ${st.h} sessions later in that market's own calendar; ${st.lb}Y = the ${st.lb} prior years (${+meta.asof.slice(0, 4) - st.lb}-${+meta.asof.slice(0, 4) - 1}), all required. Moves in % for prices, bp for yields and spreads, points for vols, pips for forwards; bp thresholds are ten times the % ones. Agree counts lookbacks with at least 80% of their years. Faded hit cells have partial history.</p>`;
  }

  function addWeekdays(iso, n) { const d = new Date(iso + 'T00:00:00Z'); let k = 0; while (k < n) { d.setUTCDate(d.getUTCDate() + 1); if (d.getUTCDay() % 6) k++; } return d.toISOString().slice(0, 10); }

  function upcoming(el, meta, ups, esc) {
    const hi = hIdx(meta, st.h); const K = Math.min(st.next + 1, meta.entries.length); const rows = [];
    for (const s of meta.series) {
      if (st.group !== 'All' && s.group !== st.group) continue;
      const r = ups[s.id]; if (!r) continue;
      let best = null;
      for (let k = 0; k < K; k++) { const x = rowStats(r, k, hi, st.lb); if (passes(s, x, st.lb) && (!best || Math.abs(x.med) / s.scale > Math.abs(best.x.med) / s.scale)) best = { k, x }; }
      if (best) rows.push({ s, ...best });
    }
    rows.sort((a, b) => Math.abs(b.x.med) / b.s.scale * (b.s.unit === 'bp' ? 0.1 : 1) - Math.abs(a.x.med) / a.s.scale * (a.s.unit === 'bp' ? 0.1 : 1));
    const L = luckFooter(meta, ups, K, hi);
    el.innerHTML = filterBar(meta, seg('next', [[5, '5D'], [10, '10D']], st.next, 'Entries over')) + `
      <div class="ss-lead"><b>${rows.length}</b> instruments have a window opening in the next ${st.next} weekdays. Best window per instrument out of ${K} entry days, so luck is worse than in the Briefing:
      about <b>${L.exp.toFixed(0)}</b> of ${L.tested} instrument-days pass by chance (rows here overlap days, so compare with care).</div>
      <div class="tablewrap"><table class="grid"><thead><tr><th>Instrument</th><th>Entry (close)</th><th>Exit ≈</th><th class="num">Hit</th><th class="num">Average</th><th class="num">Median</th><th class="num">Years</th><th class="num">Luck</th></tr></thead><tbody>
      ${rows.map((o) => `<tr><td><span class="ss-id" data-sid="${esc(o.s.id)}">${esc(o.s.id)}</span> <span class="small muted">${esc(o.s.group)}</span>${behind(o.s, meta, esc)}</td>
        <td>${esc(meta.entries[o.k])}</td><td>${esc(addWeekdays(meta.entries[o.k], st.h))}</td><td class="num">${hitCell(o.x, true)}</td>
        <td class="num ${tone(o.x.avg)}">${fmt(o.x.avg, o.s)}</td><td class="num ${tone(o.x.med)}">${fmt(o.x.med, o.s)}</td><td class="num">${o.x.n}/${st.lb}</td><td class="num">${pctTxt(luck(o.x.hit, o.x.n))}</td></tr>`).join('') || '<tr><td colspan="8" class="muted">Nothing passes this filter.</td></tr>'}
      </tbody></table></div><p class="note">Entry dates are weekdays from the latest close; a market holiday moves that year's entry to the close before. Exit is ${st.h} sessions later.</p>`;
  }

  // ---- Multi-table ---------------------------------------------------------------------------------------------
  function cellStats(byYear, col, lb, asofYear) {
    const ys = Object.keys(byYear).map(Number).sort((a, b) => b - a);
    const vals = [];
    for (const y of ys) { if (vals.length >= lb) break; const v = byYear[y][col]; if (fin(v)) vals.push(v); }
    return stats(vals);
  }
  function heat(v, s, metric) {
    if (!fin(v)) return '';
    if (metric === 'hit') { const d = v - 50; const a = Math.min(1, Math.abs(d) / 50); return `background:color-mix(in srgb,var(${d > 0 ? '--pos' : '--neg'}) ${Math.round(a * 45)}%,transparent)`; }
    const x = v / s.scale * (s.unit === 'bp' ? 0.1 : 1); const a = Math.min(1, Math.abs(x) / 3);
    return `background:color-mix(in srgb,var(${x > 0 ? '--pos' : '--neg'}) ${Math.round(a * 50)}%,transparent)`;
  }
  function multi(el, meta, calP, esc) {
    const g = st.group === 'All' ? meta.groups[0].name : st.group;
    const groupSel = seg('group', meta.groups.map((x) => [x.name, x.name]), g, 'Market');
    const bar = `<div class="ss-bar">${groupSel}${seg('metric', [['hit', 'Hit rate (up)'], ['avg', 'Average'], ['med', 'Median']], st.metric, 'Metric')}${seg('clb', [[3, '3Y'], [5, '5Y'], [10, '10Y'], [20, '20Y']], st.clb, 'Lookback')}</div>`;
    el.innerHTML = bar + '<div class="muted">Loading…</div>';
    calP(g).then((cal) => {
      if (!el.isConnected) return;
      const asof = new Date(meta.asof + 'T00:00:00Z'); const curM = asof.getUTCMonth(); const curW = isoWeek(asof) - 1;
      const ser = meta.series.filter((s) => s.group === g && cal[s.id]);
      const table = (key, cols, labels, cur) => `<div class="tablewrap"><table class="grid ss-heat"><thead><tr><th>Instrument</th>${labels.map((l, i) => `<th class="${i === cur ? 'cur' : ''}">${l}</th>`).join('')}</tr></thead><tbody>
        ${ser.map((s) => `<tr><td><span class="ss-id" data-sid="${esc(s.id)}">${esc(s.id)}</span></td>${Array.from({ length: cols }, (_, c) => {
          const x = cellStats(cal[s.id][key], c, st.clb); if (!x) return `<td class="${c === cur ? 'cur' : ''}"></td>`;
          const v = st.metric === 'hit' ? (x.up / x.n) * 100 : st.metric === 'avg' ? x.avg : x.med;
          const txt = st.metric === 'hit' ? Math.round(v) + '%' : fmt(v, s, s.unit === 'bp' ? 0 : 2);
          return `<td class="${c === cur ? 'cur' : ''}${x.n < st.clb ? ' ss-faded' : ''}" style="${heat(v, s, st.metric)}" title="${x.up}/${x.n} up · median ${fmt(x.med, s)} · avg ${fmt(x.avg, s)}">${txt}</td>`; }).join('')}</tr>`).join('')}
        </tbody></table></div>`;
      el.innerHTML = bar + `<h3 style="margin:10px 0 4px">Calendar months</h3>${table('m', 12, MON, curM)}
        <h3 style="margin:14px 0 4px">ISO weeks</h3>${table('w', 53, Array.from({ length: 53 }, (_, i) => 'W' + (i + 1)), curW)}
        <p class="note">Last ${st.clb} completed occurrences of each month (week), close of the previous month (week) to its last close. Hit rate = share of years up. Faded = fewer years than the lookback. Outlined = the current month and week. Hover a cell for up/total, median and average.</p>`;
    }).catch((e) => { el.innerHTML = bar + `<div class="card empty">${esc(e.message)}</div>`; });
  }
  function isoWeek(d) { const t = new Date(Date.UTC(d.getUTCFullYear(), d.getUTCMonth(), d.getUTCDate())); const day = t.getUTCDay() || 7; t.setUTCDate(t.getUTCDate() + 4 - day); const y0 = new Date(Date.UTC(t.getUTCFullYear(), 0, 1)); return Math.ceil(((t - y0) / 86400000 + 1) / 7); }

  // ---- Alignment -----------------------------------------------------------------------------------------------
  function align(el, meta, calP, esc) {
    const asof = new Date(meta.asof + 'T00:00:00Z');
    const m = st.month ?? asof.getUTCMonth(); const w = st.week ?? isoWeek(asof) - 1;
    const bar = `<div class="ss-bar"><label class="ss-f"><span>Month</span><select data-sel="month">${MON.map((x, i) => `<option value="${i}" ${i === m ? 'selected' : ''}>${x}</option>`).join('')}</select></label>
      <label class="ss-f"><span>ISO week</span><select data-sel="week">${Array.from({ length: 53 }, (_, i) => `<option value="${i}" ${i === w ? 'selected' : ''}>W${i + 1}</option>`).join('')}</select></label>
      ${seg('period', [['mw', 'Month + week'], ['m', 'Month'], ['w', 'Week']], st.period, 'Period')}
      ${seg('clb', [[3, '3Y'], [5, '5Y'], [10, '10Y'], [20, '20Y']], st.clb, 'Lookback')}${seg('hit', meta.hits.map((h) => [h, h + '%']), st.hit, 'Min hit (each)')}</div>`;
    el.innerHTML = bar + '<div class="muted">Loading every market…</div>';
    Promise.all(meta.groups.map((g) => calP(g.name).then((c) => [g.name, c]))).then((pairs) => {
      if (!el.isConnected) return;
      const cal = Object.fromEntries(pairs); const rows = []; const breadth = {};
      for (const s of meta.series) {
        const c = cal[s.group] && cal[s.group][s.id]; if (!c) continue;
        const b = breadth[s.group] = breadth[s.group] || { up: 0, dn: 0, n: 0 };
        const xm = cellStats(c.m, m, st.clb), xw = cellStats(c.w, w, st.clb);
        const parts = st.period === 'm' ? [xm] : st.period === 'w' ? [xw] : [xm, xw];
        if (parts.some((x) => !x || x.n < st.clb)) continue;
        b.n++;
        const sign = parts[0].sign;
        if (!sign || parts.some((x) => x.sign !== sign || x.rate * 100 < st.hit - 1e-9)) continue;
        sign > 0 ? b.up++ : b.dn++;
        rows.push({ s, sign, xm, xw, min: Math.min(...parts.map((x) => x.rate)) });
      }
      rows.sort((a, b) => b.min - a.min || Math.abs(b.xm.med) / b.s.scale - Math.abs(a.xm.med) / a.s.scale);
      // FX currency themes from aligned spot pairs (six letters): base stronger when the pair is higher.
      const cur = {};
      for (const r of rows) { const id = r.s.id; if (r.s.group !== 'FX' || !/^[A-Z]{6}$/.test(id)) continue;
        const [a, q] = [id.slice(0, 3), id.slice(3)]; const [hi, lo] = r.sign > 0 ? [a, q] : [q, a];
        (cur[hi] = cur[hi] || { s: [], w: [] }).s.push(lo); (cur[lo] = cur[lo] || { s: [], w: [] }).w.push(hi); }
      const curRows = Object.entries(cur).sort((a, b) => (b[1].s.length - b[1].w.length) - (a[1].s.length - a[1].w.length));
      const nElig = Object.values(breadth).reduce((a, b) => a + b.n, 0);
      const pl = passLuck(st.clb, st.hit); const exp = nElig * (st.period === 'mw' ? (pl * pl) / 2 : pl);
      el.innerHTML = bar + `<div class="ss-lead"><b>${rows.length}</b> aligned of ${nElig} instruments with ${st.clb} full years (${MON[m]}${st.period !== 'm' ? ' + W' + (w + 1) : ''}).
        By luck alone about <b>${exp.toFixed(0)}</b>${st.period === 'mw' ? ' (month and week treated as independent coin flips that must agree; real overlap makes this a floor)' : ''}.</div>
        <div class="ss-two"><div><h3 style="margin:6px 0 4px">FX currency themes</h3><div class="tablewrap"><table class="grid"><thead><tr><th>Currency</th><th>Bias</th><th>Stronger vs</th><th>Weaker vs</th></tr></thead><tbody>
        ${curRows.map(([k, v]) => `<tr><td><b>${k}</b></td><td class="${v.s.length > v.w.length ? 'pos' : v.s.length < v.w.length ? 'neg' : 'warn'}">${v.s.length > v.w.length ? 'Strength' : v.s.length < v.w.length ? 'Weakness' : 'Mixed'}</td><td class="small">${v.s.join(', ') || '—'}</td><td class="small">${v.w.join(', ') || '—'}</td></tr>`).join('') || '<tr><td colspan="4" class="muted">No aligned FX pairs.</td></tr>'}</tbody></table></div></div>
        <div><h3 style="margin:6px 0 4px">Breadth</h3><div class="tablewrap"><table class="grid"><thead><tr><th>Market</th><th class="num">Higher</th><th class="num">Lower</th><th class="num">Eligible</th></tr></thead><tbody>
        ${Object.entries(breadth).map(([k, b]) => `<tr><td>${esc(k)}</td><td class="num pos">${b.up}</td><td class="num neg">${b.dn}</td><td class="num">${b.n}</td></tr>`).join('')}</tbody></table></div></div></div>
        <h3 style="margin:12px 0 4px">Aligned instruments</h3><div class="tablewrap"><table class="grid"><thead><tr><th>Instrument</th><th>Market</th><th>Direction</th>
        <th class="num">${MON[m]} hit</th><th class="num">${MON[m]} median</th><th class="num">W${w + 1} hit</th><th class="num">W${w + 1} median</th></tr></thead><tbody>
        ${rows.map((r) => `<tr><td><span class="ss-id" data-sid="${esc(r.s.id)}">${esc(r.s.id)}</span>${behind(r.s, meta, esc)}</td><td class="small">${esc(r.s.group)}</td><td>${arrow(r.sign)} ${r.sign > 0 ? 'Higher' : 'Lower'}</td>
          <td class="num">${hitCell(r.xm, true)}</td><td class="num ${tone(r.xm.med)}">${fmt(r.xm.med, r.s)}</td><td class="num">${hitCell(r.xw, true)}</td><td class="num ${tone(r.xw.med)}">${fmt(r.xw.med, r.s)}</td></tr>`).join('') || '<tr><td colspan="7" class="muted">Nothing aligned.</td></tr>'}</tbody></table></div>`;
    }).catch((e) => { el.innerHTML = bar + `<div class="card empty">${esc(e.message)}</div>`; });
  }

  // ---- Analogs -------------------------------------------------------------------------------------------------
  function analogsView(el, meta, an, esc) {
    const L = String(st.path); const rows = [];
    for (const s of meta.series) {
      if (st.group !== 'All' && s.group !== st.group) continue;
      const a = an[s.id] && an[s.id][L]; if (!a || !a.length) continue;
      const within = a.filter((x) => x.dist <= st.dist);
      const f21 = within.map((x) => x.fwd[1]).filter(fin); const up = f21.filter((v) => v > 0).length;
      rows.push({ s, a, within, best: a[0], up, n21: f21.length, med21: stats(f21) });
    }
    rows.sort((a, b) => a.best.dist - b.best.dist);
    const pick = st.sort && rows.find((r) => r.s.id === st.sort);
    el.innerHTML = `<div class="ss-bar">${groupSeg(meta)}${seg('path', meta.paths.map((p) => [p, { 21: '1M', 42: '2M', 63: '3M' }[p] || p + 'd']), st.path, 'Path length')}
      ${seg('dist', [[0.1, '0.10'], [0.15, '0.15'], [0.2, '0.20'], [0.3, '0.30']], st.dist, 'Max distance')}</div>
      <div class="ss-lead">Shape matches of each instrument's last ${st.path} sessions (ending at its own last close, flagged when older than ${esc(meta.asof)}) against every earlier path that ended more than a year ago (distance = 1 − correlation; 0.2 ≈ 0.8 correlation). Five best, non-overlapping. The forward columns say what followed: treat a 3/5 or 4/5 split as a coin.</div>
      <div class="tablewrap"><table class="grid"><thead><tr><th>Instrument</th><th class="num">Best distance</th><th class="num">Within cutoff</th><th>Closest analog</th><th class="num">Next 1M: up</th><th class="num">Next 1M median</th></tr></thead><tbody>
      ${rows.map((r) => `<tr><td><span class="ss-id" data-pick="${esc(r.s.id)}">${esc(r.s.id)}</span> <span class="small muted">${esc(r.s.group)} · path to ${esc(r.s.last)}</span>${behind(r.s, meta, esc)}</td><td class="num">${r.best.dist.toFixed(3)}</td><td class="num">${r.within.length}/5</td>
        <td class="small">${esc(r.best.start)} → ${esc(r.best.end)}</td><td class="num">${r.n21 ? r.up + '/' + r.n21 : '—'}</td><td class="num ${r.med21 ? tone(r.med21.med) : ''}">${r.med21 ? fmt(r.med21.med, r.s) : '—'}</td></tr>
        ${pick && pick.s.id === r.s.id ? `<tr class="detail"><td colspan="6"><table class="grid"><thead><tr><th>Analog window</th><th class="num">Distance</th><th class="num" title="path volatility vs the latest path (ending ${esc(r.s.last)})">Size vs latest</th>${meta.analog_fwd.map((f) => `<th class="num">Next ${f}D</th>`).join('')}</tr></thead><tbody>
          ${r.a.map((x) => `<tr class="${x.dist > st.dist ? 'ss-faded' : ''}"><td>${esc(x.start)} → ${esc(x.end)}</td><td class="num">${x.dist.toFixed(3)}</td><td class="num">${x.amp == null ? '—' : x.amp.toFixed(2) + '×'}</td>${x.fwd.map((v) => `<td class="num ${tone(v)}">${fmt(v, r.s)}</td>`).join('')}</tr>`).join('')}</tbody></table>
          <span class="ss-id small" data-sid="${esc(r.s.id)}">Open the deep dive</span></td></tr>` : ''}`).join('') || '<tr><td colspan="6" class="muted">No analogs.</td></tr>'}
      </tbody></table></div>`;
  }

  // ---- Deep dive -----------------------------------------------------------------------------------------------
  function pathChart(d, s) {
    const ys = Object.keys(d.paths).map(Number).sort((a, b) => b - a); if (ys.length < 3) return '';
    const cur = ys[0] === +d.asof.slice(0, 4) ? ys[0] : null; const past = ys.filter((y) => y !== cur);
    const avg = (n) => Array.from({ length: 52 }, (_, i) => { const v = past.slice(0, n).map((y) => d.paths[y][i]).filter(fin); return v.length ? v.reduce((a, b) => a + b, 0) / v.length : null; });
    const lines = [[5, avg(5), '#eb6834'], [10, avg(10), '#6250d6'], [20, avg(Math.min(20, past.length)), 'var(--muted)']];
    if (cur) lines.push(['now', d.paths[cur], 'var(--accent)']);
    const all = lines.flatMap((l) => l[1].filter(fin)); if (!all.length) return '';
    const lo = Math.min(0, ...all), hi = Math.max(0, ...all), W = 680, H = 220, Lm = 52, R = 10, T = 10, B = 22;
    const X = (i) => Lm + (i / 51) * (W - Lm - R), Y = (v) => T + (1 - (v - lo) / (hi - lo || 1)) * (H - T - B);
    const p = (arr) => arr.map((v, i) => (fin(v) ? `${X(i).toFixed(1)},${Y(v).toFixed(1)}` : null)).filter(Boolean).join(' ');
    return `<svg viewBox="0 0 ${W} ${H}" style="width:100%;max-width:${W}px;height:auto"><line x1="${Lm}" x2="${W - R}" y1="${Y(0)}" y2="${Y(0)}" stroke="currentColor" opacity=".3"/>
      ${MON.map((m, i) => `<text x="${X(i * 52 / 12) + 2}" y="${H - 6}" font-size="10" fill="currentColor" opacity=".6">${m}</text>`).join('')}
      <text x="2" y="${T + 8}" font-size="10" fill="currentColor" opacity=".6">${fmt(hi, s, 1)}</text><text x="2" y="${H - B}" font-size="10" fill="currentColor" opacity=".6">${fmt(lo, s, 1)}</text>
      ${lines.map(([, arr, c], j) => `<polyline points="${p(arr)}" fill="none" stroke="${c}" stroke-width="${j === 3 ? 2.2 : 1.4}"/>`).join('')}</svg>
      <div class="small">${lines.map(([n, , c]) => `<span style="color:${c}">■</span> ${n === 'now' ? cur + ' so far' : n + 'Y average'}`).join(' &nbsp; ')} · cumulative from the prior year-end close, weekly.</div>`;
  }
  function deep(el, meta, esc, rerender) {
    const opts = meta.series.map((s) => `<option value="${esc(s.id)}">${esc(s.name)}</option>`).join('');
    const sid = st.sid || (meta.series.find((s) => s.id === 'USDJPY') || meta.series[0]).id;
    const s = meta.series.find((x) => x.id === sid) || meta.series.find((x) => x.id.toUpperCase() === sid.toUpperCase());
    const bar = `<div class="ss-bar"><label class="ss-f"><span>Instrument</span><input list="ssList" value="${esc(sid)}" data-sel="sid" style="min-width:180px"><datalist id="ssList">${opts}</datalist></label>
      ${seg('dh', meta.horizons.map((h) => [h, h + 'D']), st.dh, 'Forward')}</div>`;
    if (!s) { el.innerHTML = bar + '<div class="muted">Pick an instrument.</div>'; return; }
    el.innerHTML = bar + '<div class="muted">Loading…</div>';
    get('deep/' + slug(s.id) + '.json').then((d) => {
      if (!el.isConnected) return;
      const hi = meta.horizons.indexOf(st.dh); const w = d.windows[hi];
      const lbs = [3, 5, 10, 20, 40];
      const yrs = Object.keys(d.months).map(Number).sort((a, b) => b - a);
      el.innerHTML = bar + `<h3 style="margin:8px 0 2px">${esc(s.id)} <span class="muted small">${esc(s.name)} · ${esc(s.group)} · ${esc(s.unit)} · history from ${esc(s.first)} · last ${esc(s.last)}</span></h3>
        ${pathChart(d, s)}
        <h3 style="margin:12px 0 4px">Enter at the ${esc(meta.asof)} close, hold ${st.dh} sessions</h3>
        <div class="tablewrap"><table class="grid"><thead><tr><th>Lookback</th><th class="num">Hit</th><th class="num">Median</th><th class="num">Average</th><th class="num">Luck</th></tr></thead><tbody>
        ${lbs.map((lb) => { const x = stats(w.slice(0, lb)); return x ? `<tr><td>${lb === 40 ? 'All (≤40Y)' : lb + 'Y'}</td><td class="num">${hitCell(x, x.n >= Math.min(lb, s.years))}</td><td class="num ${tone(x.med)}">${fmt(x.med, s)}</td><td class="num ${tone(x.avg)}">${fmt(x.avg, s)}</td><td class="num">${pctTxt(luck(x.hit, x.n))}</td></tr>` : ''; }).join('')}</tbody></table></div>
        <div class="small" style="margin:6px 0;line-height:1.9">${w.map((v, j) => (fin(v) ? `<span style="display:inline-block;min-width:92px">${d.years[j]} <b class="${tone(v)}">${fmt(v, s)}</b></span>` : '')).join('')}</div>
        <h3 style="margin:12px 0 4px">Monthly moves by year</h3><div class="tablewrap"><table class="grid ss-heat"><thead><tr><th>Year</th>${MON.map((x) => `<th>${x}</th>`).join('')}</tr></thead><tbody>
        ${[3, 5, 10, 20].map((lb) => `<tr><td><b>${lb}Y med</b></td>${MON.map((_, c) => { const x = cellStats(d.months, c, lb); return x ? `<td style="${heat(x.med, s, 'med')}" title="${x.up}/${x.n} up"><b>${fmt(x.med, s, s.unit === 'bp' ? 0 : 2)}</b></td>` : '<td></td>'; }).join('')}</tr>`).join('')}
        ${yrs.map((y) => `<tr><td>${y}</td>${d.months[y].map((v) => `<td style="${heat(v, s, 'med')}">${fin(v) ? fmt(v, s, s.unit === 'bp' ? 0 : 2) : ''}</td>`).join('')}</tr>`).join('')}</tbody></table></div>`;
    }).catch((e) => { el.innerHTML = bar + `<div class="card empty">${esc(e.message)}</div>`; });
  }

  // ---- render ------------------------------------------------------------------------------------------------
  function render(el, deps) {
    const { esc, active } = deps;
    const my = ++gen; const live = () => gen === my && active();
    const calP = (g) => get('calendar_' + slug(g) + '.json');
    el.innerHTML = '<div class="muted">Loading seasonality…</div>';
    Promise.all([get('meta.json'), get('upcoming.json')]).then(([meta, ups]) => {
      if (!live()) return;
      if (!meta.groups.some((g) => g.name === st.group) && st.group !== 'All') st.group = meta.groups.some((g) => g.name === 'FX') ? 'FX' : 'All';
      const draw = () => {
        if (!live()) return;
        el.innerHTML = `<div class="ss">${STYLE}${head(meta, esc)}<div class="ss-views">${VIEWS.map(([k, l]) => `<button data-view="${k}" class="${k === st.view ? 'active' : ''}">${l}</button>`).join('')}</div><div id="ssBody"></div></div>`;
        const body = el.querySelector('#ssBody');
        el.querySelectorAll('[data-view]').forEach((b) => (b.onclick = () => { st.view = b.dataset.view; draw(); }));
        if (st.view === 'briefing') { briefing(body, meta, ups, null, esc); get('bt.json').then((bt) => { if (live() && st.view === 'briefing' && body.isConnected) { briefing(body, meta, ups, bt, esc); wire(body); } }).catch(() => {}); }
        else if (st.view === 'upcoming') upcoming(body, meta, ups, esc);
        else if (st.view === 'multi') multi(body, meta, calP, esc);
        else if (st.view === 'align') align(body, meta, calP, esc);
        else if (st.view === 'analogs') { body.innerHTML = '<div class="muted">Loading…</div>'; get('analogs.json').then((an) => { if (live() && body.isConnected) { analogsView(body, meta, an, esc); wire(body); } }); }
        else deep(body, meta, esc);
        wire(body);
        // Views that load more data re-wire once drawn.
        const mo = new MutationObserver(() => wire(body)); mo.observe(body, { childList: true });
      };
      const wire = (body) => {
        body.querySelectorAll('.seg[data-k] button').forEach((b) => (b.onclick = () => {
          const k = b.parentElement.dataset.k; const v = b.dataset.v; st[k] = isNaN(+v) ? v : +v; draw();
        }));
        body.querySelectorAll('[data-sel]').forEach((x) => (x.onchange = () => { const k = x.dataset.sel; st[k] = k === 'sid' ? x.value.trim() : +x.value; draw(); }));
        body.querySelectorAll('.ss-id[data-sid]').forEach((x) => (x.onclick = () => { st.sid = x.dataset.sid; st.view = 'deep'; st.dh = st.h; draw(); }));
        body.querySelectorAll('.ss-id[data-pick]').forEach((x) => (x.onclick = () => { st.sort = st.sort === x.dataset.pick ? null : x.dataset.pick; draw(); }));
      };
      draw();
    }).catch((e) => { if (live()) el.innerHTML = `<div class="card empty">Seasonality data not published yet or unreachable: ${esc(e.message || e)}</div>`; });
  }

  window.MacroDeskSeasonality = { render, _test: { stats, luck, passLuck } };
})();
