/* Macro Desk — Alternative data tab (15 Dec 2026). Unorthodox high-frequency series (TSA checkpoint throughput,
   EIA fuel demand, jobless claims, NY Fed WEI, Indeed postings; from 16 Dec ship-tracked trade volumes for 27
   economies and seven chokepoints (IMF PortWatch), Hong Kong Mainland arrivals, US withheld taxes). The GitHub job altdata/build.py publishes derived
   comparisons to the alt-data branch (alt.json); this file only reads and draws them. Owner's rule: no raw level on
   its own, every number sits next to a comparison. New series are added in altdata/registry.py only: this file
   draws any panel by its kind (daily, weekly, level). app.js calls MacroDeskAlt.render(el, deps). */
(() => {
  const URL_ = 'https://raw.githubusercontent.com/mayank201181/Claudemacrotrades/alt-data/alt.json';
  let focus = ''; let studyOpen = false;
  let data = null; let dataAt = 0; let gen = 0; const open = new Set(['tsa', 'pw_exp_wld']);

  const fin = (v) => v != null && Number.isFinite(Number(v));
  const pc = (v, nd = 1) => (fin(v) ? `${v > 0 ? '+' : ''}${(v * 100).toFixed(nd)}%` : '—');
  const big = (v) => (fin(v) ? (Math.abs(v) >= 1e6 ? `${(v / 1e6).toFixed(2)}m` : Math.abs(v) >= 1e4 ? `${(v / 1e3).toFixed(0)}k` : Number(v).toLocaleString('en-US', { maximumFractionDigits: 2 })) : '—');
  const pctl = (p) => (fin(p) ? Number(p) : '—');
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
    if (!Number.isFinite(age) || age < 0) return {ok:false, txt:'invalid or future observation'};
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
    // Older files may still include an excluded season when the forward edge crosses New Year.
    const yrs = Object.keys(o.series).filter((y) => /^\d{4}$/.test(y) && (+y < 2020 || +y > 2022)).sort();
    if (yrs.length < 2) return '';
    const W = 680, H = 200, L = 48, R = 40, T = 10, B = 22, n = o.len;
    const all = yrs.flatMap((y) => o.series[y].filter(fin)); const lo = Math.min(...all), hi = Math.max(...all), span = hi - lo || 1;
    const X = (i) => L + (i / (n - 1)) * (W - L - R), Y = (v) => T + (1 - (v - lo) / span) * (H - T - B);
    const now = n - 1 - o.end_offset;
    const cur = yrs[yrs.length - 1];
    const path = (arr, upto) => arr.map((v, i) => (fin(v) && i <= upto
      ? `${fin(arr[i - 1]) ? 'L' : 'M'}${X(i).toFixed(1)},${Y(v).toFixed(1)}` : '')).join(' ');
    return `<svg viewBox="0 0 ${W} ${H}" style="width:100%;max-width:${W}px;height:auto" role="img">
      <line x1="${X(now)}" x2="${X(now)}" y1="${T}" y2="${H - B}" stroke="currentColor" opacity=".3" stroke-dasharray="3 3"/><text x="${X(now) + 3}" y="${H - 6}" font-size="10" fill="currentColor" opacity=".6">latest</text>
      <text x="2" y="${T + 8}" font-size="10" fill="currentColor" opacity=".6">${big(hi)}</text><text x="2" y="${H - B}" font-size="10" fill="currentColor" opacity=".6">${big(lo)}</text>
      ${yrs.map((y) => { const c = y === cur; const arr = o.series[y]; const last = arr.map(fin).lastIndexOf(true);
        return `<path d="${path(arr, c ? now : n)}" fill="none" stroke="${c ? 'var(--accent)' : 'currentColor'}" stroke-width="${c ? 2 : 1}" opacity="${c ? 1 : 0.3}"/>${last >= 0 ? `<text x="${X(Math.min(last, c ? now : n - 1)) + 3}" y="${Y(arr[Math.min(last, c ? now : n - 1)]) + 3}" font-size="9" fill="currentColor" opacity="${c ? 1 : 0.55}">${y}</text>` : ''}`; }).join('')}
    </svg><div class="small muted">7-day average, ${n - o.end_offset} days through the latest observation and ${o.end_offset} ahead. Seasons align on the same weekday or holiday at the marker. Seasons 2020–22 excluded.</div>`;
  }

  function cells(p, esc) {
    const L = p.latest || {}; const b = p.better;
    if (p.kind === 'daily') return [vcell(L.yoy7_adj, b), pcell(L.pct_yoy7_adj), vcell(L.yoy28_adj, b), vcell(L.yoy91, b), pcell(L.pct_yoy91),
      `<td class="small">MTD ${pc(L.mtd && L.mtd.yoy_adj)} · vs 2019 ${pc(L.vs2019_7)}${L.seasonal_rank ? ` · rank ${L.seasonal_rank}/${(L.seasonal_years || []).length}` : ''}</td>`];
    if (p.kind === 'weekly') return [vcell(L.yoy4, b), pcell(L.pct_yoy4), vcell(L.wk_yoy, b), vcell(L.yoy13, b), pcell(L.pct_yoy13),
      `<td class="small">${p.level ? `4w level pct ${pctl(p.level.latest.pct)} since ${p.level.latest.pct_start.slice(0, 4)}` : !fin(L.seasonal_rank) ? '4w rank unavailable' : `rank ${L.seasonal_rank}/${(L.seasonal_years || []).length} this week of year`}</td>`];
    const isIdx = fin(L.vs_base);
    const unit = isIdx ? 'pts' : p.id === 'wei' ? 'pp' : esc(p.unit || 'units');
    return [isIdx ? vcell(L.yoy, b) : vcell(L.yoy_diff, b, (v) => (fin(v) ? `${v > 0 ? '+' : ''}${v.toFixed(2)} ${unit}` : '—')), pcell(L.pct),
      vcell(L.chg, b, (v) => (fin(v) ? `${v > 0 ? '+' : ''}${v.toFixed(isIdx ? 1 : 2)} ${unit}` : '—')), '<td class="num">—</td>', '<td class="num">—</td>',
      `<td class="small">${isIdx ? `vs Feb 2020 ${pc(L.vs_base)}` : `${fin(L.value) ? L.value.toFixed(2) : '—'} now`}</td>`];
  }

  function calendar(p, esc) {
    if (!p.calendar) return '';
    const rows = p.latest?.alignment;
    return `<div class="small" style="max-width:min(41rem,78vw);white-space:normal">
      <b>Calendar · ${esc(p.calendar)}</b> · ${esc(fresh(p).txt)}
      ${rows ? `<p>YoY on the same current dates. Per-day shifts may reuse dates. Contiguous blocks follow the
        most frequent holiday in the window (latest in a tie). The headline 91d remains weekday-aligned.</p>
        ${Object.entries(rows).map(([key, w]) => `<p><b>${esc(key)}</b> from ${esc(w.start)} ·
          <b${w.distinct < w.days ? ' style="color:var(--warn)"' : ''}>${esc(w.distinct)}/${esc(w.days)} distinct prior days</b>
          · per day ${pc(w.mapped)} · weekday ${pc(w.weekday)} to ${esc(w.weekday_end)}
          · contiguous ${w.anchor ? esc(w.anchor) + ' ' + pc(w.aligned) + ' to ' + esc(w.aligned_end) : 'unavailable, missing anchor'}</p>`).join('')}` : ''}
    </div>`;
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
        7-day average ${big(L.avg7)}, 91-day ${big(L.avg91)}. 28d pct ${pctl(L.pct_yoy28_adj)}. YoY ranks since ${esc(L.pct_start)} (7d n=${L.pct_n}${fin(L.pct_n_28) ? ` · 28d n=${L.pct_n_28} · 91d n=${L.pct_n_91}` : ''}).</div>` + chart;
    } else if (p.kind === 'weekly') {
      chart = `<div class="small" style="margin:4px 0">Week ending ${esc(L.date)} · ${big(L.value)} ${esc(p.unit)} (${pc(L.wk_yoy)} YoY). 4-week average ${big(L.avg4)}. YoY ranks since ${esc(L.pct_start)} (4w n=${L.pct_n}${fin(L.pct_n_13) ? ` · 13w n=${L.pct_n_13}` : ''}).</div>`
        + lines(p.hist, ['yoy4', 'yoy13'], ['4-week avg YoY', '13-week avg YoY'], { zero: true, pct: true });
    } else {
      chart = `<div class="small" style="margin:4px 0">${esc(L.date)}: ${fin(L.value) ? L.value.toFixed(2) : '—'} ${esc(p.unit)}; a year earlier (${esc(L.yoy_date || '—')}) ${fin(L.value) && fin(L.yoy_diff) ? (L.value - L.yoy_diff).toFixed(2) : '—'}; percentile since ${esc(L.pct_start)} (pandemic left out, n=${L.pct_n}).</div>`
        + lines(p.hist, ['v'], [esc(p.unit)], {});
    }
    return `${calendar(p, esc)}${chart}<p class="note">${esc(p.why)}${p.touches ? ` <b>Touches:</b> ${esc(p.touches)}.` : ''} <span class="muted">Source: <a href="${esc(p.url)}" target="_blank" rel="noopener">${esc(p.source)}</a>.</span></p>`;
  }


  const areas = {
    CHN: 'China', JPN: 'Japan', KOR: 'Korea', TWN: 'Taiwan', HKG: 'Hong Kong', HK: 'Hong Kong',
    IND: 'India', IDN: 'Indonesia', SGP: 'Singapore', THA: 'Thailand', MYS: 'Malaysia', PHL: 'Philippines',
    VNM: 'Vietnam', AUS: 'Australia', AU: 'Australia', NZL: 'New Zealand', DEU: 'Germany', DE: 'Germany',
    FRA: 'France', FR: 'France', GBR: 'UK', GB: 'UK', NL: 'Netherlands', NLD: 'Netherlands',
    ES: 'Spain', IE: 'Ireland', ITA: 'Italy', IT: 'Italy', NOR: 'Norway', US: 'US', USA: 'US',
    CAN: 'Canada', CA: 'Canada', BRA: 'Brazil', CHL: 'Chile', MEX: 'Mexico', ZAF: 'South Africa',
    Global: 'World', World: 'World'
  };
  const economy = (p) => Object.hasOwn(areas, p.country) ? areas[p.country] : (p.country || 'Other');

  // A69 snapshot, 16 Dec 2026. Clean full-period correlations, only aggregate results.
  // [economy, indicator, series id, signed r, alt lead in months, paired periods, target frequency]
  const columns = {"EXP": "Exports", "IMP": "Imports", "EXVOL": "Exp vol", "IMVOL": "Imp vol", "IP": "Industry", "RET": "Retail", "EMP": "Jobs", "UNE": "Jobless", "GDP": "GDP", "CPI": "CPI", "PMI": "PMI", "ORDERS": "PMI orders", "AIR": "Air pax", "JET": "Jet", "GAS": "Petrol", "EARN": "Wages", "VACS": "Vacancies", "GASPRICE": "Fuel CPI", "AIRFARE": "Fare CPI"};
  const snapshots = [
    ["China", "EXP", "cn_mot_teu", -0.524, 1, 24, "M"],
    ["China", "IMP", "pw_imp_chn", -0.694, -2, 44, "M"],
    ["China", "EXVOL", "pw_exp_chn", 0.468, 1, 12, "Q"],
    ["China", "IMVOL", "pw_imp_chn", 0.493, 0, 13, "Q"],
    ["China", "RET", "cn_mot_parcels", 0.859, 3, 20, "M"],
    ["China", "GDP", "pw_exp_chn", -0.537, -2, 14, "Q"],
    ["China", "CPI", "pw_imp_chn", -0.374, -3, 43, "M"],
    ["China", "PMI", "pw_exp_chn", -0.28, -3, 27, "M"],
    ["China", "ORDERS", "pw_exp_chn", -0.14, -3, 27, "M"],
    ["Japan", "EXP", "pw_exp_jpn", -0.325, -3, 43, "M"],
    ["Japan", "IMP", "pw_imp_jpn", -0.28, -3, 43, "M"],
    ["Japan", "EXVOL", "pw_exp_jpn", 0.602, 3, 12, "Q"],
    ["Japan", "IMVOL", "pw_imp_jpn", 0.722, 3, 12, "Q"],
    ["Japan", "IP", "pw_exp_jpn", -0.672, -3, 14, "M"],
    ["Japan", "RET", "pw_exp_jpn", -0.72, -2, 12, "M"],
    ["Japan", "GDP", "pw_exp_jpn", 0.617, 3, 13, "Q"],
    ["Japan", "CPI", "pw_imp_jpn", 0.18, 2, 40, "M"],
    ["Korea", "EXP", "kr_exp20", 0.922, 0, 64, "M"],
    ["Korea", "IMP", "kr_imp20", 0.895, 0, 64, "M"],
    ["Korea", "EXVOL", "kr_exp10", 0.415, -1, 16, "Q"],
    ["Korea", "IMVOL", "kr_imp20", -0.437, 3, 17, "Q"],
    ["Korea", "IP", "pw_exp_kor", 0.654, -2, 14, "M"],
    ["Korea", "RET", "pw_exp_kor", -0.526, 3, 40, "M"],
    ["Korea", "GDP", "pw_exp_kor", 0.749, -2, 14, "Q"],
    ["Korea", "CPI", "pw_imp_kor", 0.262, 2, 42, "M"],
    ["Taiwan", "EXP", "tw_orders", 0.888, 0, 200, "M"],
    ["Taiwan", "EXVOL", "tw_orders", 0.869, 0, 69, "Q"],
    ["Taiwan", "IP", "tw_orders", 0.806, 0, 321, "M"],
    ["Taiwan", "RET", "pw_exp_twn", -0.403, 3, 40, "M"],
    ["Taiwan", "GDP", "pw_exp_twn", -0.483, 3, 13, "Q"],
    ["Hong Kong", "EXP", "pw_exp_hkg", 0.631, -3, 43, "M"],
    ["Hong Kong", "RET", "hk_mainland", 0.579, -2, 42, "M"],
    ["Hong Kong", "GDP", "pw_exp_hkg", 0.481, -2, 14, "Q"],
    ["Hong Kong", "CPI", "hk_mainland", 0.323, -2, 42, "M"],
    ["India", "EXP", "pw_exp_ind", 0.671, 0, 44, "M"],
    ["India", "IMP", "pw_imp_ind", 0.24, -2, 44, "M"],
    ["India", "IP", "pw_imp_ind", 0.593, -2, 13, "Q"],
    ["India", "GDP", "pw_exp_ind", 0.527, -3, 13, "Q"],
    ["India", "CPI", "pw_imp_ind", 0.49, -3, 43, "M"],
    ["Singapore", "EXP", "pw_exp_sgp", -0.296, 1, 42, "M"],
    ["Singapore", "EXVOL", "pw_exp_sgp", 0.199, 1, 12, "Q"],
    ["Indonesia", "EXP", "pw_exp_idn", -0.582, 3, 38, "M"],
    ["Indonesia", "EXVOL", "pw_exp_idn", 0.498, 0, 13, "Q"],
    ["Indonesia", "GDP", "pw_exp_idn", -0.362, -1, 14, "Q"],
    ["Malaysia", "EXP", "pw_exp_mys", -0.59, 2, 39, "M"],
    ["Malaysia", "EXVOL", "pw_exp_mys", -0.752, -2, 13, "Q"],
    ["Malaysia", "IP", "pw_exp_mys", -0.596, 2, 41, "M"],
    ["Malaysia", "RET", "pw_exp_mys", 0.483, -2, 44, "M"],
    ["Malaysia", "GDP", "pw_exp_mys", -0.392, -1, 12, "Q"],
    ["Thailand", "EXP", "pw_exp_tha", 0.344, 0, 43, "M"],
    ["Thailand", "EXVOL", "pw_exp_tha", 0.423, 1, 12, "Q"],
    ["Thailand", "GDP", "pw_exp_tha", -0.254, 2, 13, "Q"],
    ["Vietnam", "EXP", "pw_exp_vnm", -0.35, -3, 43, "M"],
    ["Vietnam", "EXVOL", "pw_exp_vnm", -0.506, -3, 13, "Q"],
    ["Vietnam", "IP", "pw_exp_vnm", -0.49, -3, 26, "M"],
    ["Philippines", "EXP", "pw_exp_phl", -0.286, 2, 39, "M"],
    ["Philippines", "EXVOL", "pw_exp_phl", -0.515, -1, 13, "Q"],
    ["Philippines", "GDP", "pw_exp_phl", 0.28, 2, 13, "Q"],
    ["Australia", "EXP", "pw_exp_aus", -0.261, -1, 43, "M"],
    ["Australia", "EXVOL", "pw_exp_aus", -0.419, 3, 12, "Q"],
    ["Australia", "IP", "au_nsw_demand", 0.269, 0, 230, "M"],
    ["Australia", "RET", "au_nsw_demand", 0.279, 0, 269, "M"],
    ["Australia", "EMP", "indeed_au", -0.826, -3, 41, "M"],
    ["Australia", "UNE", "indeed_au", -0.183, 3, 40, "M"],
    ["Australia", "GDP", "indeed_au", 0.732, 3, 13, "Q"],
    ["New Zealand", "EXP", "pw_exp_nzl", -0.336, 2, 40, "M"],
    ["New Zealand", "EXVOL", "pw_exp_nzl", 0.238, 0, 13, "Q"],
    ["New Zealand", "RET", "pw_exp_nzl", -0.292, -2, 14, "Q"],
    ["New Zealand", "GDP", "pw_exp_nzl", -0.437, -3, 13, "Q"],
    ["Germany", "EXP", "de_truck", 0.645, -1, 175, "M"],
    ["Germany", "IMP", "pw_imp_deu", 0.43, 0, 43, "M"],
    ["Germany", "EXVOL", "pw_exp_deu", 0.497, -1, 13, "Q"],
    ["Germany", "IMVOL", "pw_imp_deu", 0.791, 3, 12, "Q"],
    ["Germany", "IP", "de_truck", 0.862, 1, 175, "M"],
    ["Germany", "RET", "pw_imp_deu", 0.644, 1, 43, "M"],
    ["Germany", "EMP", "indeed_de", 0.591, 3, 13, "Q"],
    ["Germany", "UNE", "indeed_de", -0.751, 3, 40, "M"],
    ["Germany", "GDP", "de_truck", 0.942, 1, 56, "Q"],
    ["Germany", "CPI", "pw_imp_deu", -0.431, -1, 45, "M"],
    ["UK", "EXP", "pw_exp_gbr", 0.414, 2, 39, "M"],
    ["UK", "EXVOL", "pw_exp_gbr", 0.414, 3, 12, "Q"],
    ["UK", "IP", "pw_exp_gbr", -0.341, 1, 43, "M"],
    ["UK", "RET", "pw_exp_gbr", 0.117, 2, 41, "M"],
    ["UK", "EMP", "indeed_gb", 0.095, -3, 41, "M"],
    ["UK", "UNE", "indeed_gb", -0.143, 3, 38, "M"],
    ["UK", "GDP", "indeed_gb", 0.363, 1, 13, "Q"],
    ["France", "EXP", "pw_exp_fra", 0.415, 1, 41, "M"],
    ["France", "EXVOL", "pw_exp_fra", 0.46, 0, 13, "Q"],
    ["France", "IP", "pw_exp_fra", 0.418, -2, 44, "M"],
    ["France", "RET", "pw_exp_fra", 0.35, 1, 43, "M"],
    ["France", "EMP", "indeed_fr", -0.524, 1, 12, "Q"],
    ["France", "UNE", "indeed_fr", -0.259, 0, 43, "M"],
    ["France", "GDP", "indeed_fr", 0.533, 3, 13, "Q"],
    ["Italy", "EXP", "pw_exp_ita", 0.217, -1, 43, "M"],
    ["Italy", "EXVOL", "pw_exp_ita", -0.327, 3, 12, "Q"],
    ["Italy", "IP", "pw_exp_ita", 0.305, -1, 45, "M"],
    ["Italy", "RET", "pw_exp_ita", -0.338, 2, 41, "M"],
    ["Italy", "EMP", "indeed_it", 0.518, 3, 13, "Q"],
    ["Italy", "UNE", "indeed_it", 0.473, -2, 42, "M"],
    ["Italy", "GDP", "indeed_it", -0.567, -2, 13, "Q"],
    ["Netherlands", "EXP", "pw_exp_nld", 0.357, 0, 43, "M"],
    ["Netherlands", "EXVOL", "pw_exp_nld", 0.487, 3, 12, "Q"],
    ["Netherlands", "IP", "pw_exp_nld", 0.248, 1, 43, "M"],
    ["Netherlands", "RET", "pw_exp_nld", 0.44, 1, 43, "M"],
    ["Netherlands", "EMP", "indeed_nl", -0.358, 1, 13, "Q"],
    ["Netherlands", "UNE", "indeed_nl", 0.39, -3, 41, "M"],
    ["Netherlands", "GDP", "pw_exp_nld", 0.63, 3, 13, "Q"],
    ["Ireland", "EMP", "indeed_ie", -0.841, 0, 14, "Q"],
    ["Ireland", "UNE", "indeed_ie", 0.418, 1, 42, "M"],
    ["Ireland", "GDP", "indeed_ie", -0.139, 3, 13, "Q"],
    ["Spain", "EMP", "indeed_es", -0.62, -3, 13, "Q"],
    ["Spain", "UNE", "indeed_es", 0.439, 3, 40, "M"],
    ["Spain", "GDP", "indeed_es", -0.566, 1, 13, "Q"],
    ["Norway", "EXP", "pw_exp_nor", -0.504, 1, 42, "M"],
    ["Norway", "EXVOL", "pw_exp_nor", -0.557, 3, 12, "Q"],
    ["Norway", "IP", "pw_exp_nor", -0.264, 3, 40, "M"],
    ["Norway", "RET", "pw_exp_nor", -0.377, 2, 41, "M"],
    ["Norway", "GDP", "pw_exp_nor", -0.713, 3, 12, "Q"],
    ["US", "EXP", "pw_exp_usa", 0.557, 0, 43, "M"],
    ["US", "IMP", "pw_imp_usa", 0.598, 2, 39, "M"],
    ["US", "EXVOL", "pw_exp_usa", 0.74, -3, 13, "Q"],
    ["US", "IMVOL", "pw_imp_usa", 0.75, 3, 12, "Q"],
    ["US", "IP", "claims", -0.772, 2, 666, "M"],
    ["US", "RET", "tsa", -0.804, 2, 42, "M"],
    ["US", "EMP", "tsa", 0.901, -2, 44, "M"],
    ["US", "UNE", "claims", 0.832, 3, 662, "M"],
    ["US", "GDP", "indeed_us", -0.821, 3, 13, "Q"],
    ["US", "CPI", "pw_imp_usa", -0.193, 3, 39, "M"],
    ["US", "AIR", "tsa", 0.936, 0, 43, "M"],
    ["US", "JET", "jet", 0.685, 0, 378, "M"],
    ["US", "GAS", "gasoline", 0.57, 0, 378, "M"],
    ["US", "EARN", "dts_withheld", -0.148, -2, 196, "M"],
    ["US", "VACS", "indeed_us", 0.862, -1, 43, "M"],
    ["US", "GASPRICE", "gasoline", -0.256, 0, 380, "M"],
    ["US", "AIRFARE", "tsa", -0.746, -1, 43, "M"],
    ["Canada", "EXP", "pw_exp_can", -0.26, 1, 41, "M"],
    ["Canada", "EXVOL", "pw_exp_can", -0.378, 1, 12, "Q"],
    ["Canada", "IP", "pw_exp_can", 0.412, 0, 13, "M"],
    ["Canada", "RET", "pw_exp_can", 0.402, 0, 13, "M"],
    ["Canada", "EMP", "indeed_ca", -0.886, -3, 41, "M"],
    ["Canada", "UNE", "indeed_ca", -0.846, 3, 41, "M"],
    ["Canada", "GDP", "pw_exp_can", 0.5, 0, 14, "Q"],
    ["Brazil", "EXP", "pw_exp_bra", 0.367, 0, 44, "M"],
    ["Brazil", "EXVOL", "pw_exp_bra", 0.805, -1, 13, "Q"],
    ["Brazil", "IP", "pw_exp_bra", -0.488, -3, 14, "M"],
    ["Brazil", "RET", "pw_exp_bra", -0.617, -1, 14, "M"],
    ["Brazil", "GDP", "pw_exp_bra", -0.518, -3, 13, "Q"],
    ["Mexico", "EXP", "pw_exp_mex", -0.315, -2, 44, "M"],
    ["Mexico", "EXVOL", "pw_exp_mex", -0.673, 3, 12, "Q"],
    ["Mexico", "RET", "pw_exp_mex", 0.766, -2, 14, "M"],
    ["Mexico", "GDP", "pw_exp_mex", 0.731, 3, 13, "Q"],
    ["Chile", "EXP", "pw_exp_chl", 0.218, 3, 39, "M"],
    ["Chile", "EXVOL", "pw_exp_chl", 0.794, -1, 13, "Q"],
    ["Chile", "IP", "pw_exp_chl", 0.669, 1, 12, "M"],
    ["Chile", "GDP", "pw_exp_chl", 0.639, -1, 14, "Q"],
    ["South Africa", "EXP", "pw_exp_zaf", 0.243, 0, 43, "M"],
    ["South Africa", "EXVOL", "pw_exp_zaf", 0.338, 0, 13, "Q"],
    ["South Africa", "RET", "pw_exp_zaf", 0.425, -2, 14, "M"],
    ["South Africa", "GDP", "pw_exp_zaf", 0.607, 0, 14, "Q"],
    ["World", "EXP", "pw_cp_hormuz", -0.896, -3, 43, "M"],
    ["World", "IMP", "pw_cp_hormuz", -0.859, -3, 43, "M"],
    ["World", "IP", "pw_cp_hormuz", -0.541, -3, 40, "M"],
    ["World", "GDP", "pw_exp_wld", -0.367, 3, 12, "Q"]
  ];

  function heat(byId, focus, esc) {
    const rows = snapshots.filter(([name, , id]) => byId[id] && (!focus || focus === name));
    if (!rows.length) return '';
    const grid = (keys, onlyUS) => {
      const used = rows.filter((r) => keys.includes(r[1]));
      if (!used.length) return '';
      const countries = [...new Set(used.map((r) => r[0]))];
      const keysUsed = keys.filter((k) => used.some((r) => r[1] === k));
      const names = keysUsed.map((k) => '<th>' + esc(columns[k]) + '</th>').join('');
      const line = (name, key) => {
        const cell = used.find((v) => v[0] === name && v[1] === key);
        if (!cell) return '<td class="muted num">—</td>';
        const [, , id, r, lead, n, freq] = cell;
        const shade = r > 0 ? '25,147,136' : '222,132,59';
        const k = lead > 0 ? '+' + lead : String(lead);
        // Fewer than 24 pairs: the best of seven shifts reaches |r| 0.5 by chance often, so the cell is dimmed.
        const thin = n < 24;
        const label = byId[id].name + ' vs ' + columns[key] + ' · r ' + r.toFixed(3) + ' · lead ' + k +
          ' months · ' + n + (freq === 'Q' ? ' quarters' : ' months') + (thin ? ' · under 24 pairs, likely noise' : '');
        return `<td class="num${thin ? ' muted' : ''}" style="background:rgba(${shade},${thin ? 0.04 : 0.06 + 0.43 * Math.abs(r)})">
          <button type="button" class="ghost small" data-heat="${esc(label)}" title="${esc(label)}"
            aria-label="${esc(label)}" style="color:inherit;white-space:nowrap;border:0;padding:3px">${r.toFixed(2)} · ${k}m</button></td>`;
      };
      return `<div class="tablewrap"><table class="grid"><thead><tr><th>${onlyUS ? 'US detail' : 'Economy'}</th>${names}</tr></thead>
        <tbody>${countries.map((name) => '<tr><th scope="row">' + esc(name) + '</th>' + keysUsed.map((k) => line(name, k)).join('') + '</tr>').join('')}</tbody></table></div>`;
    };
    const keys = Object.keys(columns);
    return `<details id="altStudy" class="card" style="margin:8px 0;padding:8px 10px">
      <summary style="cursor:pointer"><b>Does it lead?</b> &nbsp; Activity vs official prints · 16 Dec 2026</summary>
      <p class="small">Each cell shows the strongest absolute correlation across series and shifts from −3 to +3 months.
        Teal is positive, orange negative. A positive month count means the activity period came first.
        Publication can come later. Full periods, YoY or point changes, at least 12 pairs, pandemic and affected annual bases excluded.
        Selecting the best fit exaggerates its strength; cells with under 24 pairs are greyed out as likely noise. Latest vintages include revisions.</p>
      <p class="small"><b>Forecast check.</b> Korea’s first 20 days of imports cut squared error by 38% against AR(1) and 39% against the last print across 33 months from 2024.
        First-20-day exports lost to the last print. No market alert cleared both placebos and the 5% multiple-testing gate. Descriptive only.</p>
      <div role="status" class="small" id="altCell" style="padding:6px 0">Select a cell for the series and sample size. A dash means no eligible comparison.</div>
      ${grid(keys.slice(0, 12), false)}${grid(keys.slice(12), true)}</details>`;
  }

  function releases(c, esc) {
    if (!c?.releases || (focus && focus !== 'US')) return '';
    const {rows, archive} = c.releases;
    const stale = r => !r.unavailable && [r.source, r.target].some(k => !fresh(archive[k]).ok);
    const utc = stamp => esc(stamp.slice(0, 19).replace('T', ' ')) + ' UTC';
    const rho = x => fin(x) ? x.toFixed(2) : '—';
    function latest(key) {
      const s = archive[key];
      const name = {tsa_month:'TSA', tsa_week:'TSA 28d holiday-aligned', indeed_month:'US postings', indeed_week:'US postings (Fri)',
        ENPLANED:'BTS domestic enplanements', JTSJOL:'BLS openings', jet:'EIA jet 4w', gasoline:'EIA gasoline 4w',
        claims:'Initial claims 4w', dts_withheld:'Treasury withholding 4w', CES0500000017:'BLS private payroll index'}[key];
      if (!s.points) return `${esc(name)} unavailable`;
      const d = Object.keys(s.points).sort().at(-1), v = s.points[d].versions;
      const label = d === s.baseline ? 'baseline' : 'first seen';
      const gap = s.complete_through && s.complete_through < s.expected_period;
      const status = gap ? `incomplete through ${esc(s.expected_period)}, last complete ${esc(s.complete_through)}`
        : s.unavailable ? 'unavailable, prior observations retained' : esc(fresh(s).txt);
      const change = v.at(-1)[1] == null ? 'withdrawn ' + utc(v.at(-1)[0])
        : v.length > 1 ? `revised ${utc(v.at(-1)[0])} ${pc(v.at(-1)[1], 2)}` : 'no revision observed at published precision';
      return `<b>${esc(name)}</b> · ${status} · period to ${esc(d)}
        · ${label} ${utc(v[0][0])} ${pc(v[0][1], 2)}
        · ${change}${s.missing?.length ? ' · missing ' + esc(s.missing.join(', ')) : ''}`;
    }
    return `<details class="card" style="margin:8px 0;padding:8px 10px;overflow-wrap:anywhere">
      <summary><b>US release order</b> · checked ${utc(c.checked_at)}
        ${Date.now() - Date.parse(c.checked_at) >= 30*3600000 || rows.some(stale) ? ' · STALE' : ''}
        ${rows.some(r => r.unavailable) ? ' · incomplete coverage' : ''}</summary>
      <p class="small">Desk captures in UTC. Official release times may differ. Baselines and missing periods excluded. Compare
      full-month TSA totals against BTS domestic scheduled boardings (coverage differs), and mean US postings against
      BLS vacancies. Compare withholding over four weeks to the last Friday of the month against BLS
      private aggregate weekly payrolls (scope differs). Targets via FRED, reviewed after 125, 65 and 45 days respectively. Weekly checks match Friday
      readings to Friday fuel or Saturday claims. WEI shares claims, fuel and tax inputs and cannot confirm them independently.</p>
      <p class="small">All values are YoY. A lead requires the source by the last successful check before the target
      appeared. Withdrawals make the timing uncertain. Correlations use those frozen readings and
      the same periods after revisions, retaining the last capture for dates outside the publisher’s archive.
      The reversal check compares first captures against earlier and later activity periods on identical dates.
      Dashes indicate fewer than 12 pairs or no dispersion. Weekly windows overlap. No forecast inference.</p>
      ${rows.map(r => {
        const m = r.latest;
        return `<details class="small"><summary><b>${esc(r.title)}</b> · ${r.unavailable ? 'unavailable' :
          r.matched ? `${esc(r.earlier)}/${esc(r.matched)} source first` : 'collecting releases'}${stale(r) ? ' · STALE' : ''}</summary>
          <p>${latest(r.source)}</p><p>${latest(r.target)}</p>
          ${r.matched ? `<p>${esc(r.first)} – ${esc(r.last)} · ${esc(r.reversed)} target first · ${esc(r.tied)} tied or uncertain</p>
          ${m ? `<p>${esc(m.period)} source ${pc(m.x,2)} at ${utc(m.source_seen)} · ${esc(m.target_period)} target ${pc(m.y,2)}
            at ${utc(m.target_seen)} · latest versions ${pc(m.revised_x,2)} at ${utc(m.x_updated)}
            / ${pc(m.revised_y,2)} at ${utc(m.y_updated)}<br>
            From ${esc(r.start)} to ${esc(m.period)} · r as observed ${rho(r.as_observed)} vs revised ${rho(r.revised)} (n=${esc(r.earlier)})</p>` : ''}
          <p>Target ±${r.frequency === 'month' ? '1 month' : '4 weeks'} · earlier r ${rho(r.prior)} vs later ${rho(r.later)}
            (n=${esc(r.shifted)}) ${r.shifted ? esc(r.shifted_start) + ' to ' + esc(r.shifted_end) : ''}</p>` : ''}</details>`;
      }).join('')}</details>`;
  }

  function corridor(c, esc) {
    if (!c || (focus && focus !== 'World')) return '';
    const caveat = 'India coverage break unresolved. No rerouting inference. Serial gates can capture the same ship.';
    if (c.regressed_to) return `<p class="note">PortWatch comparison withheld. Joint cutoff fell from ${esc(c.as_of)} to ${esc(c.regressed_to)}. ${caveat}</p>`;
    if (c.unavailable) return `<p class="note">PortWatch comparison unavailable this run. ${caveat}</p>`;
    const stamp = fresh(c);
    const signed = x => (x > 0 ? '+' : '') + Number(x).toLocaleString('en-US');
    return `<details class="card" style="margin:8px 0;padding:8px 10px">
      <summary><b>PortWatch · Red Sea and Cape</b> · ${esc(stamp.txt)} · ${esc(c.matched)}/56 joint days · coverage break unresolved</summary>
      <p class="small">${caveat} Each transit count stands alone. World port exports in metric tonnes measure
      all routes. Changes from ${esc(c.prior_start)} – ${esc(c.prior_end)} to ${esc(c.start)} – ${esc(c.as_of)} (UTC).</p>
      ${c.rows ? Object.entries(c.rows).map(([kind, values]) => `<p class="small"><b>${esc(kind)}</b><br>
        ${Object.entries(values).map(([route, v]) => `${esc(route)} ${signed(v.change)} ${route === 'World' ? 't' : 'transits'} (${pc(v.relative)})`).join(' · ')}</p>`).join('')
        : '<p class="small">Incomplete daily coverage or unbalanced vessel groups. Changes withheld.</p>'}
      <p class="small">Coverage · ${Object.entries(c.coverage).map(([k,v]) => `${esc(k)} through ${esc(v.through)} (${esc(v.days)}/56)`).join(' · ')}</p>
      <p class="small">${c.events.length ? c.events.slice().reverse().map(e =>
        `${esc(e.seen.slice(0,10))} · ${esc(e.overlap)} overlapping days · revised ${esc(e.revised.length)} · lost ${esc(e.lost.length)} · restored ${esc(e.gained.length)}`
      ).join('<br>') : 'No changes to overlapping dates recorded since monitoring began.'}</p></details>`;
  }

  let expiry, resume;
  function render(el, deps) {
    if (resume) {
      clearTimeout(expiry);
      document.removeEventListener('visibilitychange', resume);
      window.removeEventListener('pageshow', resume);
      resume = null;
    }
    const { esc, active } = deps;
    const my = ++gen; const live = () => gen === my && active();
    const draw = () => {
      if (!live() || !data) return;
      const all = [...new Set(data.series.map(economy))].sort();
      if (!all.includes(focus)) focus = '';
      const groups = focus ? [focus] : all;
      const selected = data.series.filter((p) => !focus || economy(p) === focus);
      // Alerts were decided at build time: keep only those whose series is still inside its own publication lag today.
      const byId = Object.fromEntries(data.series.map((p) => [p.id, p]));
      const alerts = (data.alerts || []).filter((a) => { const s = byId[a.replace(/^! /, '').split(' | ')[0]]; return s && (!focus || economy(s) === focus) && fresh(s).ok; });
      const built = new Date(data.built_at).toLocaleString('en-GB', { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit', timeZone: 'Asia/Singapore' });
      function head(kind) {
        const labels = {
          daily: ['7d YoY', 'YoY pct', '28d YoY', '91d YoY', 'YoY pct'],
          weekly: ['4w YoY', 'YoY pct', '1w YoY', '13w YoY', 'YoY pct'],
          level: ['YoY', 'Level pct', '91d Δ', '—', '—'],
        };
        return ['Series', 'As of', ...(labels[kind] || labels.level), 'Context'].map(h => `<th>${h}</th>`).join('');
      }
      el.innerHTML = `
        <div class="toolbar"><label>Economy &nbsp;<select id="altCountry"><option value="">All economies</option>
          ${all.map((g) => `<option value="${esc(g)}" ${focus === g ? 'selected' : ''}>${esc(g)}</option>`).join('')}</select></label>
          <span class="muted small">${selected.length} of ${data.series.length} series</span></div>
        <p class="note">Daily 7d and 28d YoY align by weekday and adjust for the series’ holiday calendar where applicable. The 91d comparison uses weekdays. Weekly series use 52 weeks or the nearest holiday-aligned week for China MoT. Percentiles rank YoY for daily and weekly series, and the level for indexes, customs and orders. Ranks exclude comparisons touching Mar 2020 to Mar 2022. Green indicates stronger activity and red weaker. Amber marks the highest and lowest deciles. Tap a row for charts and definitions.</p>
        ${focus === 'India' ? '<p class="note">The break in PortWatch tonnage remains unexplained. Withhold interpretation of India comparisons.</p>' : ''}
        ${heat(byId, focus, esc)}
        ${corridor(data.comparisons?.route, esc)}
        ${releases(data.comparisons, esc)}
        ${alerts.length ? `<div class="card" style="margin:8px 0;padding:8px 10px;border-left:3px solid var(--warn)"><b>Alerts today (${alerts.length})</b> <span class="muted small">Daily 28d YoY reaches the top or bottom 5% with 91d in the corresponding 20%, or changes sign in 14 days to at least 2% from zero. Weekly 4w YoY and the WEI level use the outer deciles. Descriptive only (R93).</span><ul class="small" style="margin:4px 0 0 16px;padding:0">${alerts.map((a) => { const f = a.replace(/^! /, '').split(' | '); return `<li><b>${esc(f[1] || '')}</b> (${esc((f[2] || '').replace('as of ', 'as of '))}): ${esc(f[3] || '')}${f[4] ? ` <span class="muted">${esc(f[4])}</span>` : ''}</li>`; }).join('')}</ul></div>` : ''}
        <div class="toolbar" style="margin-top:6px"><span class="muted small">${data.series.length} series · built ${esc(built)} SGT${data.errors && data.errors.length ? ` · <span class="pill missed">failed: ${esc(data.errors.join(', '))}</span>` : ''}</span> <button id="altRefresh" class="ghost small">Refresh</button></div>
        ${groups.map((g) => `<h3 style="margin:14px 0 4px">${esc(g)}</h3>${tables(g)}`).join('')}`;

      function tables(g) {
        const items = selected.filter((p) => economy(p) === g);
        return [...new Set(items.map((p) => p.kind))].map((kind) => `
          <div class="tablewrap"><table class="grid"><thead><tr>${head(kind)}</tr></thead><tbody>
          ${items.filter((p) => p.kind === kind).map((p) => {
            const f = fresh(p); const isOpen = open.has(p.id);
            if (p.error) return `<tr><td><b>${esc(p.name)}</b></td><td colspan="7" class="muted small">Unavailable this run: ${esc(p.error)}</td></tr>`;
            return `<tr class="click" data-id="${esc(p.id)}"><td><b>${esc(p.name)}</b><div class="muted small">${esc(p.country)} · ${esc(p.kind)} · ${esc(p.unit)}</div></td>
              <td class="small">${f.ok ? esc(f.txt) : `<span class="pill missed">${esc(f.txt)}</span>`}</td>${cells(p, esc).join('')}</tr>
              <tr><td colspan="8" class="small muted" style="border-top:0;padding-top:0">${esc(p.read || '')}</td></tr>
              ${isOpen ? `<tr class="detail"><td colspan="8">${detail(p, esc)}</td></tr>` : ''}`;
          }).join('')}</tbody></table></div>`).join('');
      }
      const selector = el.querySelector('#altCountry');
      selector.onchange = () => { focus = selector.value; draw(); el.querySelector('#altCountry').focus(); };
      const study = el.querySelector('#altStudy');
      if (study) {
        study.open = studyOpen;
        study.ontoggle = () => { if (study.isConnected) studyOpen = study.open; };
        study.querySelectorAll('button[data-heat]').forEach((btn) => {
          btn.onclick = () => { study.querySelector('#altCell').textContent = btn.dataset.heat; };
        });
      }
      el.querySelector('#altRefresh').onclick = () => { data = null; render(el, deps); };
      el.querySelectorAll('tr.click[data-id]').forEach((tr) => (tr.onclick = () => { const id = tr.dataset.id; open.has(id) ? open.delete(id) : open.add(id); draw(); }));
      if (data.comparisons) {
        if (!resume) {
          resume = () => {
            if (!live() || Date.now() < due) return;
            const expanded = [...el.querySelectorAll('details')].map(d => d.open);
            draw();
            el.querySelectorAll('details').forEach((d,i) => { d.open = expanded[i]; });
          };
          document.addEventListener('visibilitychange', resume);
          window.addEventListener('pageshow', resume);
        }
        const now = Date.now(), ageLimit = Date.parse(data.comparisons.checked_at) + 30*3600000;
        const midnight = now + 86400000 - (now + 8*3600000) % 86400000;
        due = ageLimit > now ? Math.min(ageLimit, midnight) : midnight;
        clearTimeout(expiry);
        expiry = setTimeout(resume, due - now);
      }
    };
    let due;
    if (data && Date.now() - dataAt < 30 * 60 * 1000) return draw();
    el.innerHTML = '<div class="muted">Loading alternative data…</div>';
    fetch(URL_ + '?t=' + Math.floor(Date.now() / 600000), { credentials: 'omit', cache: 'no-cache' })
      .then((r) => { if (!r.ok) throw new Error('HTTP ' + r.status); return r.json(); })
      .then((d) => { data = d; dataAt = Date.now(); draw(); })
      .catch((e) => { if (live()) el.innerHTML = `<div class="card empty">Could not load the alternative data: ${esc(e.message || e)}</div>`; });
  }

  window.MacroDeskAlt = { render, fresh };
})();
