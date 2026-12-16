/* Macro Desk — Alternative data tab (15 Dec 2026). Unorthodox high-frequency series (TSA checkpoint throughput,
   EIA fuel demand, jobless claims, NY Fed WEI, Indeed postings; from 16 Dec ship-tracked trade volumes for 27
   economies and seven chokepoints (IMF PortWatch), Hong Kong Mainland arrivals, US withheld taxes). The GitHub job altdata/build.py publishes derived
   comparisons to the alt-data branch (alt.json); this file only reads and draws them. Owner's rule: no raw level on
   its own, every number sits next to a comparison. New series are added in altdata/registry.py only: this file
   draws any panel by its kind (daily, weekly, level). app.js calls MacroDeskAlt.render(el, deps). */
(() => {
  const URL_ = 'https://raw.githubusercontent.com/mayank201181/Claudemacrotrades/alt-data/alt.json';
  let data = null; let dataAt = 0; let gen = 0; const open = new Set(['tsa', 'pw_exp_wld']);

  const fin = (v) => v != null && Number.isFinite(Number(v));
  const pc = (v, nd = 1) => (fin(v) ? `${v > 0 ? '+' : ''}${(v * 100).toFixed(nd)}%` : '—');
  const big = (v) => (fin(v) ? (Math.abs(v) >= 1e6 ? `${(v / 1e6).toFixed(2)}m` : Math.abs(v) >= 1e4 ? `${(v / 1e3).toFixed(0)}k` : Number(v).toLocaleString('en-US', { maximumFractionDigits: 2 })) : '—');
  const pctl = (p) => (fin(p) ? Math.round(p) : '—');
  const tone = (v, better) => (!fin(v) || v === 0 ? '' : (v > 0) === (better !== 'down') ? 'color:var(--pos)' : 'color:var(--neg)');
  const ext = (p) => fin(p) && (p >= 90 || p <= 10);
  const pcell = (p) => `<td class="num"${ext(p) ? ' style="font-weight:700;color:var(--warn)"' : ''}>${pctl(p)}</td>`;
  const vcell = (v, better, fmt = pc) => `<td class="num" style="${tone(v, better)}">${fmt(v)}</td>`;

  // Freshness against today's Singapore date and the series' own publication lag (set in the registry).
  function fresh(p) {
    if (!p.as_of) return { ok: false, txt: 'no data' };
    const today = new Date(new Date().toLocaleString('en-US', { timeZone: 'Asia/Singapore' }));
    const t0 = Date.UTC(today.getFullYear(), today.getMonth(), today.getDate());
    const age = Math.round((t0 - Date.parse(p.as_of + 'T00:00:00Z')) / 86400000);
    return age <= p.max_lag ? { ok: true, txt: `as of ${p.as_of}` } : { ok: false, txt: `STALE by ${age - p.max_lag} days (as of ${p.as_of})` };
  }

  function lines(h, keys, labels, opt = {}) {
    if (!h || !h.d || h.d.length < 3) return '<span class="muted small">No history.</span>';
    const W = 680, H = 200, L = 48, R = 12, T = 10, B = 22, n = h.d.length;
    const cols = ['var(--accent)', '#eb6834', '#6250d6', '#1baf7a'];
    const all = keys.flatMap((k) => (h[k] || []).filter(fin)); if (!all.length) return '';
    let lo = Math.min(...all), hi = Math.max(...all);
    if (opt.zero) { lo = Math.min(lo, 0); hi = Math.max(hi, 0); }
    const span = hi - lo || 1;
    const X = (i) => L + (i / Math.max(1, n - 1)) * (W - L - R);
    const Y = (v) => T + (1 - (v - lo) / span) * (H - T - B);
    const fmt = opt.pct ? (v) => `${(v * 100).toFixed(0)}%` : big;
    const path = (arr) => { let s = '', pen = false; arr.forEach((v, i) => { if (fin(v)) { s += `${pen ? 'L' : 'M'}${X(i).toFixed(1)},${Y(v).toFixed(1)} `; pen = true; } else pen = false; }); return s; };
    const marks = []; h.d.forEach((d, i) => { if (i && d.slice(0, 7) !== h.d[i - 1].slice(0, 7) && ['01', '07'].includes(d.slice(5, 7))) marks.push([i, d.slice(0, 7)]); });
    return `<svg viewBox="0 0 ${W} ${H}" style="width:100%;max-width:${W}px;height:auto" role="img">
      ${opt.zero ? `<line x1="${L}" x2="${W - R}" y1="${Y(0)}" y2="${Y(0)}" stroke="currentColor" opacity=".35"/>` : ''}
      ${marks.map(([i, m]) => `<line x1="${X(i)}" x2="${X(i)}" y1="${T}" y2="${H - B}" stroke="currentColor" opacity=".08"/><text x="${X(i) + 2}" y="${H - 6}" font-size="10" fill="currentColor" opacity=".6">${m}</text>`).join('')}
      <text x="2" y="${T + 8}" font-size="10" fill="currentColor" opacity=".6">${fmt(hi)}</text><text x="2" y="${H - B}" font-size="10" fill="currentColor" opacity=".6">${fmt(lo)}</text>
      ${keys.map((k, j) => (h[k] ? `<path d="${path(h[k])}" fill="none" stroke="${cols[j % cols.length]}" stroke-width="${j ? 1.2 : 1.8}"/>` : '')).join('')}
    </svg><div class="small">${labels.map((l, j) => `<span style="color:${cols[j % cols.length]}">■</span> ${l}`).join(' &nbsp; ')}</div>`;
  }

  // Seasonal overlay (daily series): 7-day average for each clean year over the same aligned window, today marked.
  function overlay(o) {
    if (!o || !o.series) return '';
    const yrs = Object.keys(o.series).sort(); if (yrs.length < 2) return '';
    const W = 680, H = 200, L = 48, R = 40, T = 10, B = 22, n = o.len;
    const all = yrs.flatMap((y) => o.series[y].filter(fin)); const lo = Math.min(...all), hi = Math.max(...all), span = hi - lo || 1;
    const X = (i) => L + (i / (n - 1)) * (W - L - R), Y = (v) => T + (1 - (v - lo) / span) * (H - T - B);
    const now = n - 1 - o.end_offset;
    const cur = yrs[yrs.length - 1];
    const path = (arr, upto) => arr.map((v, i) => (fin(v) && i <= upto ? `${X(i).toFixed(1)},${Y(v).toFixed(1)}` : null)).filter(Boolean).join(' ');
    return `<svg viewBox="0 0 ${W} ${H}" style="width:100%;max-width:${W}px;height:auto" role="img">
      <line x1="${X(now)}" x2="${X(now)}" y1="${T}" y2="${H - B}" stroke="currentColor" opacity=".3" stroke-dasharray="3 3"/><text x="${X(now) + 3}" y="${H - 6}" font-size="10" fill="currentColor" opacity=".6">latest</text>
      <text x="2" y="${T + 8}" font-size="10" fill="currentColor" opacity=".6">${big(hi)}</text><text x="2" y="${H - B}" font-size="10" fill="currentColor" opacity=".6">${big(lo)}</text>
      ${yrs.map((y) => { const c = y === cur; const arr = o.series[y]; const last = arr.map(fin).lastIndexOf(true);
        return `<polyline points="${path(arr, c ? now : n)}" fill="none" stroke="${c ? 'var(--accent)' : 'currentColor'}" stroke-width="${c ? 2 : 1}" opacity="${c ? 1 : 0.3}"/>${last >= 0 ? `<text x="${X(Math.min(last, c ? now : n - 1)) + 3}" y="${Y(arr[Math.min(last, c ? now : n - 1)]) + 3}" font-size="9" fill="currentColor" opacity="${c ? 1 : 0.55}">${y}</text>` : ''}`; }).join('')}
    </svg><div class="small muted">7-day average, ${n - o.end_offset} days to the latest and ${o.end_offset} ahead, each earlier year aligned by weekday (holiday windows by the holiday). 2020-22 left out.</div>`;
  }

  function cells(p) {
    const L = p.latest || {}; const b = p.better;
    if (p.kind === 'daily') return [vcell(L.yoy7_adj, b), pcell(L.pct_yoy7_adj), vcell(L.yoy28_adj, b), vcell(L.yoy91, b), pcell(L.pct_yoy91),
      `<td class="small">MTD ${pc(L.mtd && L.mtd.yoy_adj)} · vs 2019 ${pc(L.vs2019_7)}${L.seasonal_rank ? ` · rank ${L.seasonal_rank}/${(L.seasonal_years || []).length}` : ''}</td>`];
    if (p.kind === 'weekly') return [vcell(L.yoy4, b), pcell(L.pct_yoy4), vcell(L.wk_yoy, b), vcell(L.yoy13, b), pcell(L.pct_yoy13),
      `<td class="small">${p.level ? `4w level pct ${pctl(p.level.latest.pct)} since ${p.level.latest.pct_start.slice(0, 4)}` : !fin(L.seasonal_rank) ? '4w rank unavailable' : `rank ${L.seasonal_rank}/${(L.seasonal_years || []).length} this week of year`}</td>`];
    const isIdx = fin(L.vs_base);
    return [isIdx ? vcell(L.yoy, b) : vcell(L.yoy_diff, b, (v) => (fin(v) ? `${v > 0 ? '+' : ''}${v.toFixed(2)}` : '—')), pcell(L.pct),
      vcell(L.chg, b, (v) => (fin(v) ? `${v > 0 ? '+' : ''}${v.toFixed(isIdx ? 1 : 2)}` : '—')), '<td class="num">—</td>', '<td class="num">—</td>',
      `<td class="small">${isIdx ? `vs Feb 2020 ${pc(L.vs_base)}` : `${fin(L.value) ? L.value.toFixed(2) : '—'} now`}</td>`];
  }

  function detail(p, esc) {
    const L = p.latest || {};
    let chart = '';
    if (p.kind === 'daily') {
      chart = lines(p.hist, ['yoy7_adj', 'yoy28_adj', 'yoy91'], ['7-day YoY, holiday-adjusted', '28-day YoY, holiday-adjusted', '91-day YoY'], { zero: true, pct: true })
        + overlay(p.overlay);
      const m = L.mtd; const u = esc((p.unit || '').split(' /')[0] || 'units');
      chart = `<div class="small" style="margin:4px 0">Latest day ${esc(L.date)}: ${big(L.value)} ${u}, ${pc(L.day_yoy)} vs ${esc(L.day_comp)} (same weekday).
        ${m ? ` Month to date (${m.days} days from ${esc(m.start)}): ${m.diff > 0 ? '+' : ''}${m.diff.toLocaleString('en-US')} ${u} (${pc(m.yoy)}) day-of-week aligned, ${m.diff_adj > 0 ? '+' : ''}${m.diff_adj.toLocaleString('en-US')} (${pc(m.yoy_adj)}) holiday-adjusted.` : ''}
        ${L.holiday ? ` Inside the ${esc(L.holiday)} window: each day is compared with the same day relative to last year's holiday.` : ''}
        7-day average ${big(L.avg7)}, 91-day ${big(L.avg91)}. Percentiles rank the YoY against every day since ${esc(L.pct_start)} (n=${L.pct_n}).</div>` + chart;
    } else if (p.kind === 'weekly') {
      chart = `<div class="small" style="margin:4px 0">Week ending ${esc(L.date)}: ${big(L.value)} ${esc(p.unit)} (${pc(L.wk_yoy)} YoY); 4-week average ${big(L.avg4)}. Percentiles since ${esc(L.pct_start)}, pandemic comparisons left out (n=${L.pct_n}).</div>`
        + lines(p.hist, ['yoy4', 'yoy13'], ['4-week avg YoY', '13-week avg YoY'], { zero: true, pct: true });
    } else {
      chart = `<div class="small" style="margin:4px 0">${esc(L.date)}: ${fin(L.value) ? L.value.toFixed(2) : '—'} ${esc(p.unit)}; a year earlier (${esc(L.yoy_date || '—')}) ${fin(L.value) && fin(L.yoy_diff) ? (L.value - L.yoy_diff).toFixed(2) : '—'}; percentile since ${esc(L.pct_start)} (pandemic left out, n=${L.pct_n}).</div>`
        + lines(p.hist, ['v'], [esc(p.unit)], {});
    }
    return `${chart}<p class="note">${esc(p.why)}${p.touches ? ` <b>Touches:</b> ${esc(p.touches)}.` : ''} <span class="muted">Source: <a href="${esc(p.url)}" target="_blank" rel="noopener">${esc(p.source)}</a>.</span></p>`;
  }

  function render(el, deps) {
    const { esc, active } = deps;
    const my = ++gen; const live = () => gen === my && active();
    const draw = () => {
      if (!live() || !data) return;
      const groups = [...new Set(data.series.map((p) => p.group))];
      // Alerts were decided at build time: keep only those whose series is still inside its own publication lag today.
      const byId = Object.fromEntries(data.series.map((p) => [p.id, p]));
      const alerts = (data.alerts || []).filter((a) => { const s = byId[a.replace(/^! /, '').split(' | ')[0]]; return s && fresh(s).ok; });
      const built = new Date(data.built_at).toLocaleString('en-GB', { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit', timeZone: 'Asia/Singapore' });
      const head = '<th>Series</th><th>As of</th><th title="main comparison: daily = 7-day YoY holiday-adjusted; weekly = 4-week average YoY; index = YoY; WEI = change vs a year ago">YoY (main)</th><th title="percentile of the main comparison against its own history">Pct</th><th title="daily: 28-day YoY holiday-adjusted; weekly: this week YoY; level: change over 91 days">Shorter / change</th><th title="daily: 91-day YoY; weekly: 13-week average YoY">Trend YoY</th><th>Pct</th><th>Context</th>';
      el.innerHTML = `
        <p class="note">Unorthodox high-frequency reads of the economy. Every number is a comparison, never a level on its own: daily series against the same weekday a year earlier, with a holiday-adjusted version (Thanksgiving, Christmas, Easter, July 4 and the Monday holidays move between years, so inside each holiday window a day is compared with the same day relative to last year's holiday); weekly series by 4- and 13-week averages against the same weeks a year earlier; indexes by YoY, percentile and distance from a base. Percentiles leave out comparisons that touch Mar 2020 to Mar 2022. Green = stronger activity, red = weaker; amber percentiles are at or beyond the 90th/10th. Tap a row for charts and how to read it. Descriptive only: none of these has been tested as a trading signal here.</p>
        ${alerts.length ? `<div class="card" style="margin:8px 0;padding:8px 10px;border-left:3px solid var(--warn)"><b>Alerts today (${alerts.length})</b> <span class="muted small">daily series: 28-day YoY at the 95th/5th percentile of its own history with the 91-day on the same side, or turning sign; weekly: 4-week YoY at the 90th/10th. Facts for the Takeaways (R93), not tested signals.</span><ul class="small" style="margin:4px 0 0 16px;padding:0">${alerts.map((a) => { const f = a.replace(/^! /, '').split(' | '); return `<li><b>${esc(f[1] || '')}</b> (${esc((f[2] || '').replace('as of ', 'as of '))}): ${esc(f[3] || '')}${f[4] ? ` <span class="muted">${esc(f[4])}</span>` : ''}</li>`; }).join('')}</ul></div>` : ''}
        <div class="toolbar" style="margin-top:6px"><span class="muted small">${data.series.length} series · built ${esc(built)} SGT${data.errors && data.errors.length ? ` · <span class="pill missed">failed: ${esc(data.errors.join(', '))}</span>` : ''}</span> <button id="altRefresh" class="ghost small">Refresh</button></div>
        ${groups.map((g) => `<h3 style="margin:14px 0 4px">${esc(g)}</h3><div class="tablewrap"><table class="grid"><thead><tr>${head}</tr></thead><tbody>
          ${data.series.filter((p) => p.group === g).map((p) => {
            const f = fresh(p); const isOpen = open.has(p.id);
            if (p.error) return `<tr><td><b>${esc(p.name)}</b></td><td colspan="7" class="muted small">Unavailable this run: ${esc(p.error)}</td></tr>`;
            return `<tr class="click" data-id="${esc(p.id)}"><td><b>${esc(p.name)}</b><div class="muted small">${esc(p.country)} · ${esc(p.unit)}</div></td>
              <td class="small">${f.ok ? esc(f.txt) : `<span class="pill missed">${esc(f.txt)}</span>`}</td>${cells(p).join('')}</tr>
              <tr><td colspan="8" class="small muted" style="border-top:0;padding-top:0">${esc(p.read || '')}</td></tr>
              ${isOpen ? `<tr class="detail"><td colspan="8">${detail(p, esc)}</td></tr>` : ''}`;
          }).join('')}</tbody></table></div>`).join('')}`;
      el.querySelector('#altRefresh').onclick = () => { data = null; render(el, deps); };
      el.querySelectorAll('tr.click[data-id]').forEach((tr) => (tr.onclick = () => { const id = tr.dataset.id; open.has(id) ? open.delete(id) : open.add(id); draw(); }));
    };
    if (data && Date.now() - dataAt < 30 * 60 * 1000) return draw();
    el.innerHTML = '<div class="muted">Loading alternative data…</div>';
    fetch(URL_ + '?t=' + Math.floor(Date.now() / 600000), { credentials: 'omit', cache: 'no-cache' })
      .then((r) => { if (!r.ok) throw new Error('HTTP ' + r.status); return r.json(); })
      .then((d) => { data = d; dataAt = Date.now(); draw(); })
      .catch((e) => { if (live()) el.innerHTML = `<div class="card empty">Could not load the alternative data: ${esc(e.message || e)}</div>`; });
  }

  window.MacroDeskAlt = { render, fresh };
})();
