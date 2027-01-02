/* Macro Desk, Drivers tab (live since 4 Dec 2026).
   What is driving the dollar and the main FX, gold and equity markets now: rolling 20- and 60-session correlations,
   betas and a small regression per market, each read against its own five-year history. Descriptive context only:
   the separate flows study reports its own verdict. Nothing here gates a card. Data: drivers.json on the public drivers-data branch,
   rebuilt by the "Drivers live" GitHub job (drivers_live/build.py) after the New York close and after the Asia close.
   The October 2026 drivers engine snapshot (dash_drivers, all parts failed holdout) is no longer shown.
   app.js calls MacroDeskDrivers.render(el, deps). */
(() => {
  'use strict';
  const URL = 'https://raw.githubusercontent.com/mayank201181/Claudemacrotrades/drivers-data/drivers.json';
  // Laggard scan (14 Dec 2026): own file on the same branch, built by drivers_live/laggard.py; optional.
  const LAG_URL = 'https://raw.githubusercontent.com/mayank201181/Claudemacrotrades/drivers-data/laggards.json';
  const GROUPS = [['all', 'All'], ['usd', 'Dollar'], ['g10', 'G10'], ['asia', 'Asia'], ['other', 'Gold & equities']];
  let gen = 0, cache = null, openKey = null, lagCache = null, stopLagClock, stopReportClock;
  const RATES_URL = 'https://raw.githubusercontent.com/mayank201181/Claudemacrotrades/technicals-data/indicators.json';
  function showRates(el) {
    const box = el.querySelector('[data-dv-rates]');
    if (!box || !window.MacroDeskRealRates) return;
    const html = window.MacroDeskRealRates.drivers(cache?.rates);
    if (box.innerHTML !== html) box.innerHTML = html;
  }
  const LAG_TTL = 30 * 3600000, DAY = 86400000;

  const ok = (x) => typeof x === 'number' && Number.isFinite(x);
  const f = (x, dp = 2) => (ok(x) ? x.toFixed(dp) : '—');
  const s = (x, dp = 2) => (ok(x) ? (x > 0 ? '+' : x < 0 ? '−' : '') + Math.abs(x).toFixed(dp) : '—');
  const mv = (x, unit, dp) => (ok(x) ? s(x, dp ?? (unit === '%' ? 2 : 1)) + (unit === '%' ? '%' : unit ? ' ' + unit : '') : '—');
  const ord = (p) => (ok(p) ? `${p}${p % 10 === 1 && p !== 11 ? 'st' : p % 10 === 2 && p !== 12 ? 'nd' : p % 10 === 3 && p !== 13 ? 'rd' : 'th'} pct` : '—');
  const sgt = (ts) => (ts ? new Date(ts).toLocaleString('en-GB', { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit', timeZone: 'Asia/Singapore' }) + ' SGT' : '—');
  const tone = (x) => (ok(x) && x > 0 ? 'dv-pos' : ok(x) && x < 0 ? 'dv-neg' : '');
  const usual = (p) => (!ok(p) ? '' : p >= 80 ? '<span class="dv-hi">stronger than usual</span>' : p <= 20 ? '<span class="dv-lo">weaker than usual</span>' : '<span class="muted">about usual</span>');

  function injectStyle() {
    if (document.getElementById('drivers-css')) return;
    const st = document.createElement('style');
    st.id = 'drivers-css';
    st.textContent = `
      .dv-pos { color: var(--pos); } .dv-neg { color: var(--neg); }
      .dv-hi { color: var(--warn); font-weight: 600; } .dv-lo { color: var(--muted); font-style: italic; }
      .dv-box { border-left: 3px solid var(--accent); }
      [data-dv-rates] time { white-space:nowrap; }
      .dv-tag { font-weight: 600; font-size: 15px; margin: 2px 0 8px; }
      .dv-lines { margin: 0; padding-left: 18px; font-size: 13.5px; line-height: 1.55; }
      .dv-lines li { margin: 3px 0; }
      .dv-chips { display: flex; flex-wrap: wrap; gap: 6px; margin: 4px 0 10px; }
      .dv-chips button { font: inherit; font-size: 12.5px; padding: 3px 10px; border-radius: 999px; border: 1px solid var(--line); background: var(--panel); color: var(--ink); cursor: pointer; }
      .dv-chips button[aria-pressed="true"] { border-color: var(--accent); color: var(--accent); background: var(--accent-soft); }
      .dv-cell { display: block; white-space: nowrap; }
      .dv-peer { border-bottom:1px solid var(--line); padding:6px 0; font-size:13px; line-height:1.5; }
      .dv-peer p { margin:8px 0; }
      .dv-cell .muted { font-size: 11.5px; }
      .dv-detail td { background: var(--panel-2); }
      .dv-detail table.grid { font-size: 12.5px; } .dv-detail table.grid th { position: static; }
      .dv-bar { display: inline-block; height: 9px; vertical-align: middle; border-radius: 2px; }
      .dv-spark { vertical-align: middle; }
      .dv-check { position:sticky; left:8px; margin:12px 0 4px; width:min(680px, calc(100vw - 56px));
        font-size:13px; line-height:1.45; white-space:normal; overflow-wrap:anywhere; }
      .dv-check time { white-space:nowrap; }
      .dv-check p { margin:6px 0; }
      .dv-check table { width:100%; border-collapse:collapse; font-variant-numeric:tabular-nums; }
      table.grid .dv-check :is(th,td) { padding:4px 2px; text-align:right; white-space:normal; font-size:12px; }
      table.grid .dv-check th { position:static; }
      table.grid .dv-check th:first-child { text-align:left; }
      .dv-sec { margin: 18px 0 6px; }`;
    document.head.appendChild(st);
  }

  // Inline sparkline; zero line when the series crosses zero.
  function spark(xs, w = 90, h = 22) {
    const v = (xs || []).filter(ok);
    if (v.length < 3) return '';
    const lo = Math.min(...v, 0 < Math.min(...v) ? Math.min(...v) : 0), hi = Math.max(...v, Math.max(...v) < 0 ? 0 : Math.max(...v));
    const rng = hi - lo || 1, X = (i) => (i * (w - 2)) / (v.length - 1) + 1, Y = (y) => h - 2 - ((y - lo) * (h - 4)) / rng;
    const zero = lo < 0 && hi > 0 ? `<line x1="1" x2="${w - 1}" y1="${Y(0)}" y2="${Y(0)}" stroke="var(--line)" stroke-width="1"/>` : '';
    return `<svg class="dv-spark" width="${w}" height="${h}" viewBox="0 0 ${w} ${h}" aria-hidden="true">${zero}<polyline fill="none" stroke="var(--accent)" stroke-width="1.4" points="${v.map((y, i) => `${X(i).toFixed(1)},${Y(y).toFixed(1)}`).join(' ')}"/><circle cx="${X(v.length - 1)}" cy="${Y(v[v.length - 1])}" r="2" fill="var(--accent)"/></svg>`;
  }

  function ageBadge(date, ...symbols) {
    const keys = [date, ...symbols].map(encodeURIComponent).join(' ');
    return `<span data-dv-age="${keys}">${window.MacroDeskLagLabel?.(date, ...symbols) || ''}</span>`;
  }

  function through(date, esc, ...symbols) {
    return date ? `<span class="muted small">to ${esc(date)}</span> ${ageBadge(date, ...symbols)}` : '';
  }

  function dollarBox(d, t, esc) {
    const D = d.dollar || {}, R = D.regime || {}, L = [];
    const dxy = (d.targets || []).find((x) => x.key === 'DXY');
    if (dxy) L.push(`<b>DXY</b> 1d ${mv(dxy.moves['1d'], '%')} · 1w ${mv(dxy.moves['1w'], '%')} · 1m ${mv(dxy.moves['1m'], '%')} · 3m ${mv(dxy.moves['3m'], '%')} <span class="muted small">to ${esc(dxy.last_date)}</span> ${ageBadge(dxy.last_date, dxy.key)}`);
    if (window.MacroDeskRealRates) L.push('<span data-dv-rates></span>');
    for (const r of D.rates || []) {
      L.push(`<b>2y USD−${esc(r.ccy)}</b> ${f(r.diff_bp, 0)}bp <span class="muted small">(US ${f(r.us_2y)}%, ${esc(r.ccy)} ${f(r.other_2y)}% ${esc(r.source || '')})</span> ${through(r.as_of, esc, 'DIFF_' + r.ccy)}
        <span class="small">Separate releases · US through ${esc(r.us_last)} ${ageBadge(r.us_last, 'US2Y')} · ${esc(r.ccy)} through ${esc(r.other_last)} ${ageBadge(r.other_last, r.ccy === 'EUR' ? 'XECB' : 'JPY')}</span> · 1d ${s(r.chg_1d, 0)} · 1w ${s(r.chg_1w, 0)} · 1m ${s(r.chg_1m, 0)}bp ${through(r.fit_to, esc, 'DIFF_' + r.ccy, 'FX')} · ${ord(r.pct_1y)} of 1y <span title="Spread percentile in its trailing year">${spark(r.spread_pct_spark, 70, 18)}</span>`
        + `<br><span class="small">USD vs ${esc(r.ccy)} 1m ${mv(r.usd_1m, '%')}, of which the rate model explains ${mv(r.rate_model_1m, '%')} <span class="muted">(daily fit over 120 sessions, corr ${f(r.corr120)})</span>${ok(r.usd_1m) && ok(r.rate_model_1m) && Math.abs(r.usd_1m) >= 0.3 ? (Math.sign(r.usd_1m) === Math.sign(r.rate_model_1m) && Math.abs(r.rate_model_1m) >= Math.abs(r.usd_1m) / 2 ? ' · <b>rates explain most of it</b>' : ' · <b>most of the move is not rates</b>') : ''}</span>`);
    }
    const rk = D.risk || {};
    if ('hinge60' in rk && !window.MacroDeskLag?.published?.(d.built_at, rk.to)) {
      L.push('<b>Haven test</b> · comparison withheld pending valid publication and observation dates');
    } else if (rk.to && (ok(rk.hedge60) || ok(rk.hedge20) || 'hinge60' in rk)) {
      const slope = n => ok(rk['hinge' + n])
        ? `${mv(rk['hinge' + n], '%', 3)} (${n}d · ${ord(rk['hinge' + n + '_pct5y'])} of 5y)`
        : `${n}d unavailable`;
      const hinge = 'hinge60' in rk
        ? `<br><b>Full-sample down slope</b> ${slope(20)}, ${slope(60)}
           <span class="muted small">· assumes up and down fits meet at zero · requires six moves each way · descriptive only</span>`
        : '';
      L.push(`<b>Haven test</b> · DXY per −1% S&amp;P move · + means a stronger dollar ${through(rk.to, esc, 'SPX', 'DXY')}
        <br><b>Down days only (R37)</b> ${mv(rk.hedge20, '%', 3)} (20d), ${mv(rk.hedge60, '%', 3)} (60d)
        <span class="muted small">· 60d ${ord(rk.hedge60_pct5y)} of 5y, median ${mv(rk.hedge60_med5y, '%', 3)}</span>${hinge}`);
    }
    const sa = D.sell_america;
    if (sa) L.push(`<b>Sell-America days</b> (S&P down more than 0.5%, UST 10y yield up, DXY down) in the last 20 sessions: ${sa.count20}${sa.dates?.length ? ` <span class="muted small">(${esc(sa.dates.join(', '))})</span>` : ''} <span class="muted small">${through(sa.to, esc, 'SPX', 'UST10', 'DXY')} · 5y average ${f(sa.avg5y, 1)}, ${ord(sa.pct5y)}</span>`);
    const cf = D.cftc || {};
    for (const [k, nm] of [['lev', 'leveraged funds'], ['am', 'asset managers']]) {
      const c = cf[k]; if (!c) continue;
      const late = ` <b class="ti-lag" data-dv-cot="${k}"></b>`;
      L.push(`<b>CFTC net USD</b>, ${nm}: ${s(c.usd_bn, 1)}bn <span class="muted small">(${esc(c.as_of)}, 7 G10 currencies, ${c.fut ? 'futures and options' : 'futures'})</span>${late} · 1w ${s(c.chg_1w, 1)} · 4w ${s(c.chg_4w, 1)}bn · ${ord(c.pct_3y)} of 3y${c.fut ? ` <span class="muted small">· futures only ${s(c.fut.usd_bn, 1)}bn, ${ord(c.fut.pct_3y)}${c.fut.usd_bn * c.usd_bn < 0 ? ' <b>SIDES DIFFER</b>' : ''}</span>` : ''} ${spark(c.spark, 70, 18)}`);
    }
    return `<div class="card dv-box" style="margin-bottom:12px">
      <div class="row"><b>What's driving the dollar</b> <span class="muted small">DXY to ${esc(dxy?.last_date || '—')} · built ${esc(sgt(d.built_at))}</span></div>
      <div class="dv-tag">${esc(R.tag || '—')}</div>
      <ul class="dv-lines">${L.map((x) => `<li>${x}</li>`).join('')}</ul>
      <p class="note" style="margin:8px 0 0">The tag uses R37 thresholds. Rates-led means the 2y spread moved with USD over 1m (USD move ≥0.3%). The tag uses the down-day regressions (+0.10% over 60 sessions or −0.10% over 20 per −1% S&amp;P). Sell-America requires 3 of 20 days. CFTC extremes use the bottom and top deciles. Here both official rate legs must share a date. Market pack I can carry or extend a leg with a live change.</p>
    </div>`;
  }

  const historyWindow = k => k === 'USDCNH' ? '≤2y' : '5y';

  function cell(r, esc, target) {
    if (!r) return '<span class="muted">—</span>';
    return `<span class="dv-cell"><b>${esc(r.name)}</b> ${through(r.last_common, esc, target, r.key)} <span class="${tone(r.corr60)}">${s(r.corr60)}</span></span><span class="dv-cell">${usual(r.strength_pct5y)} <span class="muted">${historyWindow(target)} med ${s(r.corr60_med5y)}</span></span>`;
  }

  const dayLabel = (d, esc) => `<time>${esc(d)}</time>`;

  function tokyoView(t, esc, built) {
    const q = t.tokyo;
    if (!q) return '';
    const missing = q.missing?.length ? ` · omitted ${esc(q.missing.join(', '))}` : '';
    const warning = q.reason ? `<p class="note">${esc(q.reason)}</p>` : '';
    const title = `<b>Tokyo close · paired US sessions</b> · ${q.n | 0} common changes${missing}`;
    if (!q.rows?.length) return `<section class="dv-check">${title}${warning}</section>`;
    if (!window.MacroDeskLag?.published?.(built, q.to) || q.n !== 60 || q.to > t.last_date ||
        q.rows.some(r => !(r.prior_first < q.first && r.prior_start < q.start &&
        r.prior_last < q.to && r.shift === r.rank_later - r.rank_known && ok(r.known) && ok(r.later))))
      return '<section class="dv-check">Tokyo comparison withheld · inconsistent dates or coverage</section>';
    const spans = new Map();
    for (const r of q.rows) {
      const label = `${dayLabel(r.prior_first,esc)} to ${dayLabel(r.prior_last,esc)} · last 21 from ${dayLabel(r.prior_start,esc)}`;
      if (!spans.has(label)) spans.set(label, []);
      spans.get(label).push(esc(r.key));
    }
    const m = q.model;
    const parts = m ? `<p><b>Factor contributions · percentage points</b><br>
       Last 21 paired Tokyo changes, ${dayLabel(q.start,esc)} to ${dayLabel(q.to,esc)} · linked move ${mv(m.actual, '%', 3)}. Rank by absolute contribution, excluding the residual.</p>
       <table><thead><tr><th>Factor</th><th>Prior US</th><th>Later US</th><th>Rank Δ</th></tr></thead>
       <tbody>${Object.keys(m.known).map(k => `<tr><th>${esc(k)}</th><td>${s(m.known[k], 3)}</td><td>${s(m.later[k], 3)}</td><td>${s(m.rank_change?.[k],0)}</td></tr>`).join('')}</tbody></table>` : '';
    return `<section class="dv-check">${title}<br>${dayLabel(q.first,esc)} ${through(q.to, esc, t.key, ...q.rows.map(r => r.key))}
      <p>One-session moves on each venue. Prior US had closed before Tokyo.
      Later US closed on Tokyo’s date. Both fits use the same Tokyo days, skipping unmatched changes.
      Associations only. Rank by |ρ|, positive Δ means a lower rank on the later cut.</p>
      <table><thead><tr><th>Driver</th><th>Prior ρ</th><th>Later ρ</th><th>Rank (Δ)</th></tr></thead>
      <tbody>${q.rows.map(r => `<tr><th>${esc(r.key)}</th><td>${s(r.known,3)}</td><td>${s(r.later,3)}</td>
        <td>${f(r.rank_known,0)}→${f(r.rank_later,0)} (${s(r.shift,0)})</td></tr>`).join('')}</tbody></table>
      <details><summary>Prior US session dates</summary>${[...spans].map(([span, keys]) =>
        `<p>${keys.join(', ')}<br>${span}</p>`).join('')}</details>
      ${parts}${warning}</section>`;
  }

  function freezeView(t, esc, built) {
    const q = t.freeze, m = t.model;
    if (!q) return '';
    const heading = '<b>Rolling vs frozen · same 21 changes</b>';
    if (q.reason || !m || !window.MacroDeskLag?.published?.(built, q.to) || q.to !== m.to || q.parts?.length !== m.parts.length ||
        !(q.first < m.fit_first && m.fit_first < q.base && q.base < q.to) ||
        q.parts.some((p,i) => p.key !== m.parts[i].key || !ok(p.contrib)))
      return `<section class="dv-check">${heading}<br>Comparison withheld · ${esc(q.reason || 'inconsistent dates or coverage')}</section>`;
    const largest = q.parts.find(p => p.key === q.largest);
    const scaled = q.parts.find(p => p.key === q.largest_scaled);
    const row = (name, c, p) => `<tr><th>${esc(name)}</th><td>${s(c, 3)}</td><td>${s(p, 3)}</td></tr>`;
    return `<section class="dv-check">${heading}<br>${dayLabel(q.base,esc)} ${through(q.to, esc, t.key, ...m.drivers)} · actual ${mv(m.act_1m, '%', 3)}
      <p>60-change fits · rolling from ${dayLabel(m.fit_first,esc)} through ${dayLabel(q.to,esc)}.
      Frozen from ${dayLabel(q.first,esc)} through ${dayLabel(q.base,esc)}, before the measured period. Current data vintage.</p>
      <table><thead><tr><th>Contribution (pp)</th><th>Rolling</th><th>Frozen</th></tr></thead>
        <tbody>${m.parts.map((p,i) => row(p.key, p.contrib, q.parts[i].contrib)).join('')}
          ${row('Fitted', m.fit_1m, q.fit)}${row('Residual', m.resid_1m, q.residual)}</tbody></table>
      <p>Rolling minus frozen · residual <b>${s(q.delta, 3)} pp</b>.
      Largest absolute β shift in reported units · <b>${esc(q.largest)} ${s(largest?.shift,4)} %/${esc(m.parts.find(p => p.key === q.largest)?.unit)}</b>.
      Largest after scaling by one prior driver SD · <b>${esc(q.largest_scaled)} ${s(scaled?.scaled, 3)} pp</b>.</p>
      <details><summary>Slopes per driver unit</summary><table>
        <thead><tr><th>β</th><th>Rolling</th><th>Frozen</th><th>Δ</th></tr></thead>
        <tbody>${m.parts.map((p,i) => `<tr><th>${esc(p.key)} %/${esc(p.unit)}</th><td>${s(p.beta,4)}</td>
          <td>${s(q.parts[i].beta,4)}</td><td>${s(q.parts[i].shift,4)}</td></tr>`).join('')}</tbody></table></details></section>`;
  }

  function detail(t, esc, report) {
    const dates = report.input_dates;
    const rows = t.drivers.map((r) => `<tr><td><b>${esc(r.name)}</b> ${through(r.last_common, esc, t.key, r.key)}</td>
      <td class="num ${tone(r.corr20)}">${s(r.corr20)}</td><td class="num ${tone(r.corr60)}"><b>${s(r.corr60)}</b></td>
      <td class="num">${s(r.corr60_1m_ago)}</td><td class="num">${s(r.corr60_med5y)}</td>
      <td class="num">${ord(r.strength_pct5y)}<div class="small">${usual(r.strength_pct5y)}</div></td>
      <td class="num">${ok(r.beta60) ? s(r.beta60, Math.abs(r.beta60) < 0.1 ? 3 : 2) : '—'} <span class="muted small">${esc(t.unit)}/${esc(r.unit)}</span></td>
      <td class="num">${mv(r.driver_1m, r.unit)}<div>${through(dates?.[r.key], esc, r.key)}</div></td><td>${spark(r.spark)}</td></tr>`).join('');
    const m = t.model;
    let model = '';
    if (m) {
      const parts = m.parts.concat([{ name: 'Not explained (residual)', contrib: m.resid_1m, unit: '' }]);
      const big = Math.max(0.01, Math.abs(m.act_1m || 0), ...parts.map((p) => Math.abs(p.contrib || 0)));
      const bar = (x) => (ok(x) ? `<span class="dv-bar" style="width:${Math.max(2, Math.round((Math.abs(x) / big) * 110))}px;background:var(${x >= 0 ? '--pos' : '--neg'})"></span>` : '');
      model = `<div class="dv-sec"><b class="small">What explained the last ${m.sessions} sessions</b> <span class="muted small">(60-session regression on ${esc(m.parts.map((p) => p.name).join(', '))}, ${through(m.to, esc, t.key, ...m.drivers)} · R² ${f(m.r2_60)}, ${ord(m.r2_pct5y)} of ${historyWindow(t.key)}, median ${f(m.r2_med5y)}) ${spark(m.r2_spark, 70, 18)}</span>
        <div class="tablewrap"><table class="grid" style="margin-top:4px"><thead><tr><th>Piece</th><th class="num">Driver move</th><th class="num">Beta</th><th class="num">Contribution</th><th></th></tr></thead><tbody>
        <tr><td><b>Actual ${esc(t.name)} move</b></td><td></td><td></td><td class="num"><b>${mv(m.act_1m, t.unit)}</b></td><td>${bar(m.act_1m)}</td></tr>
        ${parts.map((p) => `<tr><td>${esc(p.name)}</td><td class="num">${p.unit !== '' ? mv(p.driver_move, p.unit) : ''}</td><td class="num">${p.unit !== '' && ok(p.beta) ? s(p.beta, 3) : ''}</td><td class="num">${mv(p.contrib, t.unit)}</td><td>${bar(p.contrib)}</td></tr>`).join('')}
        </tbody></table></div></div>`;
    }
    return `<tr class="dv-detail"><td colspan="6">
      <div class="tablewrap"><table class="grid"><thead><tr><th>Driver</th><th class="num" title="correlation of daily changes, last 20 sessions">Corr 20d</th><th class="num" title="last 60 sessions">Corr 60d</th><th class="num" title="the 60d correlation a month ago">1m ago</th><th class="num" title="median 60d correlation over available history">${historyWindow(t.key)} median</th><th class="num" title="where today's strength (corr²) sits in available history">Strength vs ${historyWindow(t.key)}</th><th class="num" title="60d beta: % (or bp) move of the market per unit move of the driver">Beta 60d</th><th class="num">Driver 1m</th><th title="60d correlation, weekly, last year">1y path</th></tr></thead><tbody>${rows}</tbody></table></div>
      ${model}${tokyoView(t, esc, report.built_at)}${freezeView(t, esc, report.built_at)}</td></tr>`;
  }

  function peerView(rows, expired, esc, built) {
    const usable = q => ok(q?.z) && q.peers >= 3 && q.weeks >= 30 && q.n >= 30 && !q.reason;
    const detail = (q) => {
      const sample = ok(q?.n) ? ` · ${q.peers | 0} peers · ${q.weeks | 0} weeks / ${q.n | 0} moves` : '';
      if (!usable(q)) return `— ${esc(q?.reason || 'unavailable')}${sample}`;
      const label = `${s(q.z)}σ · ${esc(q.flag || 'none')}`;
      return (q.changed ? `<b class="dv-hi">changed · ${label}</b>` : label) + sample;
    };
    const markets = [];
    for (const r of rows) {
      if (expired(r) || r.flag === 'stale' || r.trigger?.status === 'STALE') continue;
      const tests = Object.entries(r.h || {}).filter(([, v]) => v?.observed && v.without &&
        v.current > 0 && v.current <= v.eligible && v.date === r.obs_date &&
        v.date <= v.panel_date && window.MacroDeskLag?.published?.(built, v.panel_date));
      if (!tests.length) continue;
      const changed = tests.some(([,v]) => [v.without,v.observed].some(q => usable(q) && q.changed));
      markets.push(`<details class="dv-peer"><summary><b>${esc(r.label || r.key)}</b> ${through(r.obs_date, esc)}
        ${changed ? '<b class="dv-hi">classification changed</b>' : ''}</summary>
        ${tests.map(([h,v]) => `<p><b>${esc(h)} · ${s(v.z)}σ · ${esc(v.flag || 'none')}</b>
          · ${v.current | 0}/${v.eligible | 0} peers at ${esc(v.panel_date)}
          ${v.carried_sessions ? ' · own mark carried' : ''}<br>
          Without ${esc(v.largest)} · ${detail(v.without)}<br>
          Observed only · ${detail(v.observed)}</p>`).join('')}</details>`);
    }
    return markets.length ? `<details class="dv-sec"><summary>Peer sensitivity · ${markets.length} markets</summary>
      <p class="note">Each horizon shows peers contributing now / peers with usable volatility.
      Primary moves may include carry. Refit excluding the largest absolute move in own σ, then separately
      using only unpooled, observed endpoints without FX proxies. Each refit needs 3 peers per date,
      30 paired non-overlapping weeks and 30 paired horizon moves. Each contributing peer needs
      30 weeks and 30 horizon moves in that refit. Classifications precede liquidity and trigger checks.</p>
      ${markets.join('')}</details>` : '';
  }

  // Markets that have not followed a broad move: residual z against a beta-weighted peer basket, the catch-up
  // direction and the momentum-turn trigger (close beyond MA5 or the prior 5-day close range). A flag, never a gate.
  function laggardBox(L, esc, now) {
    const heading = '<h2 class="sec dv-sec">Laggards: who has not followed the move</h2>';
    const age = now - Date.parse(L?.built_at);
    if (!ok(age)) return heading + '<p class="ti-lag">Laggard scan unavailable.</p>';
    if (age > LAG_TTL) return heading +
      `<p class="ti-lag">Stale scan · built ${sgt(L.built_at)} · over 30 hours old. Flags withheld.</p>`;
    // A failed build can leave the prior file in place. Recheck each
    // observation on the same UTC weekday clock as market pack L.
    const today = Math.floor(now / DAY);
    const stamp = r => r.obs_date || r.h?.[r.horizon]?.date || r.trigger?.date;
    function expired(r) {
      const d = Date.parse(stamp(r)) / DAY;
      if (!Number.isInteger(d) || d > today) return true;
      let n = 0;
      for (let i = today - 1; i > d; i--) {
        const weekday = new Date(i * DAY).getUTCDay();
        if (weekday > 0 && weekday < 6 && ++n > (L.thresholds?.max_overdue_sessions ?? 1)) return true;
      }
      return false;
    }
    const markets = [...Object.values(L.rates || {}).flat(), ...(L.fx || [])];
    const all = markets.filter(r => r.flag);
    const current = all.filter(r => r.flag !== 'stale' && r.trigger?.status !== 'STALE' && !expired(r));
    const dated = r => `${r.key} (${stamp(r) || 'undated'})`;
    const lvl = (x, kind) => (ok(x) ? (kind === 'bp' ? x.toFixed(3) + '%' : x.toFixed(x >= 100 ? 2 : 4)) : '—');
    const row = (r, kind) => {
      const v = r.h[r.horizon] || {}, t = r.trigger || {}, u = kind === 'bp' ? 'bp' : '%', dp = kind === 'bp' ? 0 : 2;
      const st = t.status === 'TRIGGERED' ? '<b style="color:var(--warn)">TRIGGERED</b>' : t.status === 'ARMED' ? '<b>ARMED</b>' : '—';
      const lvls = t.rule ? `${esc(t.rule)}: MA5 ${lvl(t.ma5, kind)}, prior 5d ${lvl(t.prior5_low, kind)} to ${lvl(t.prior5_high, kind)}; last ${lvl(t.last, kind)}` : '';
      return `<tr><td><b>${esc(r.label || r.key)}</b><div class="muted small">to ${esc(v.date || t.date || '')} ${window.MacroDeskLagLabel?.(v.date || t.date) || ''}</div></td>
        <td>${esc(r.horizon || '')}</td>
        <td class="num">${mv(v.move, u, dp)}<div class="muted small">plain peer mean ${mv(v.peer, u, dp)}</div>
          <div class="muted small">vol-adjusted basket ${s(v.peer_z, 1)}σ · β ${f(r.beta)} · exp ${mv(v.expected, u, dp)}</div></td>
        <td class="num">${s(v.z, 1)}</td>
        <td><b>${esc(r.direction || '')}</b></td>
        <td>${st}<div class="muted small">${lvls}</div>${ok(r.prints_5d) ? `<div class="muted small">DTCC prints 5d: ${r.prints_5d}</div>` : ''}</td></tr>`;
    };
    const lag = current.filter(r => r.flag === 'laggard').map(r => row(r, L.fx?.includes(r) ? '%' : 'bp'));
    const leaders = current.filter(r => r.flag === 'leader').map(dated);
    const thin = current.filter(r => r.flag === 'thin').map(dated);
    const stale = all.filter(r => !current.includes(r)).map(dated);
    const near = current.filter(r => r.flag === 'near' && r.h?.[r.horizon])
      .map(r => `${dated(r)} ${r.horizon} z ${s(r.h[r.horizon].z, 1)}`);
    const fails = (L.failures || []).length ? `<p class="note small" style="color:var(--warn)">Not loaded: ${esc(L.failures.join('; '))}.</p>` : '';
    return `${heading}
      <p class="note" style="margin:0 0 6px">DTCC 1Y and 2Y swap/OIS medians use UTC trade dates. FX uses 17:00 New York log changes, positive for USD strength. The expected move uses a volatility-adjusted peer basket. The plain mean is for comparison only. Flags require residuals of at least ${L.thresholds?.z ?? 1.5}σ against a basket move of at least ${L.thresholds?.peer_z ?? 1}σ. A turn requires the latest close to cross MA5 or break the prior five closes’ range in the catch-up direction. Built ${sgt(L.built_at)}.</p>
      <div class="tablewrap"><table class="grid"><thead><tr><th>Market</th><th>Horizon</th><th class="num">Move vs peers</th><th class="num">Resid z</th><th>Catch-up</th><th>Status and trigger</th></tr></thead>
      <tbody>${lag.join('') || '<tr><td colspan="6" class="muted">No current laggard among available comparisons.</td></tr>'}</tbody></table></div>
      ${near.length ? `<p class="note small">Near the bar, watch only (residual z ${L.thresholds?.near_z ?? 1}–${L.thresholds?.z ?? 1.5}): ${esc(near.join(', '))}.</p>` : ''}
      ${stale.length ? `<p class="ti-lag">Stale · flags withheld for ${esc(stale.join(', '))}.</p>` : ''}
      ${L.notes?.length ? `<p class="note small">History · ${esc(L.notes.join('. '))}.</p>` : ''}
      ${thin.length ? `<p class="note small">Thin DTCC tape (under ${L.thresholds?.min_prints_5d ?? 10} prints in 5 days), would flag but not shown as one: ${esc(thin.join(', '))}.</p>` : ''}
      ${leaders.length ? `<p class="note small">Leaders (ran ahead of their peers): ${esc(leaders.join(', '))}.</p>` : ''}${fails}${peerView(markets, expired, esc, L.built_at)}`;
  }

  // Recheck the rows at UTC midnight and the file at the first millisecond
  // past the pack's age limit. A sleeping tab can miss either deadline.
  function mountLaggards(box, scan, {active, esc}) {
    stopLagClock?.();
    const expires = Date.parse(scan?.built_at) + LAG_TTL + 1;
    let timer, shown;
    function stop() {
      window.clearTimeout(timer);
      document.removeEventListener('visibilitychange', check);
      window.removeEventListener('focus', check);
      if (stopLagClock === stop) stopLagClock = null;
    }
    function check() {
      if (!box.isConnected || !active()) return stop();
      const now = Date.now(), markup = laggardBox(scan, esc, now);
      if (markup !== shown) {
        const market = d => d.querySelector(':scope > summary b')?.textContent;
        const expanded = new Set(Array.from(box.querySelectorAll('details[open]'), market));
        box.innerHTML = shown = markup;
        for (const d of box.querySelectorAll('details')) d.open = expanded.has(market(d));
      }
      if (!ok(expires) || now >= expires) return stop();
      window.clearTimeout(timer);
      const midnight = (Math.floor(now / DAY) + 1) * DAY;
      timer = window.setTimeout(check, Math.min(expires, midnight) - now);
    }
    if (!box?.isConnected) return;
    stopLagClock = stop;
    document.addEventListener('visibilitychange', check);
    window.addEventListener('focus', check);
    check();
  }

  // Session rolls and COT releases can arrive while a detail is open.
  function mountReportClock(el, dollar, active) {
    stopReportClock?.();
    const box = el.querySelector('.dv-box');
    const cf = dollar?.cftc || {}, tag = dollar?.regime?.tag || '—';
    const bits = tag.split('; '), isCot = bit => bit.startsWith('CFTC ');
    if (!box?.isConnected || (!el.querySelector('[data-dv-age], [data-dv-rates]') && !cf.lev && !cf.am && !bits.some(isCot))) return;
    let timer;
    function stop() {
      window.clearTimeout(timer);
      document.removeEventListener('visibilitychange', check);
      window.removeEventListener('focus', check);
      if (stopReportClock === stop) stopReportClock = null;
    }
    function check() {
      if (!box.isConnected || !active()) return stop();
      const now = Date.now();
      showRates(el);
      for (const node of el.querySelectorAll('[data-dv-age]')) {
        const keys = node.dataset.dvAge.split(' ').map(decodeURIComponent);
        const badge = window.MacroDeskLagLabel?.(...keys) || '';
        if (node.innerHTML !== badge) node.innerHTML = badge;
      }
      const warning = k => {
        const day = cf[k]?.as_of;
        const f = window.MacroDeskCftc?.freshness?.(day, new Date(now));
        if (!day || !f?.exp || f.state === 'unverified' || day > f.exp) return 'report date unverified';
        return day < f.exp ? f.state + ' · expected ' + f.exp : '';
      };
      for (const node of box.querySelectorAll('[data-dv-cot]')) {
        const label = warning(node.dataset.dvCot);
        if (node.textContent !== label) node.textContent = label;
      }
      const lev = warning('lev'), headline = box.querySelector('.dv-tag');
      const value = lev ? bits.map(bit => isCot(bit) ? 'CFTC signal withheld · ' + lev : bit).join('; ') : tag;
      if (headline.textContent !== value) headline.textContent = value;
      window.clearTimeout(timer);
      timer = window.setTimeout(check, 60000 - now % 60000);
    }
    stopReportClock = stop;
    document.addEventListener('visibilitychange', check);
    window.addEventListener('focus', check);
    check();
  }

  function draw(el, d, deps) {
    const { esc, store } = deps;
    const grp = store('drivers.group') || 'all';
    const ts = (d.targets || []).filter((t) => grp === 'all' || t.group === grp);
    const chips = `<div class="dv-chips">${GROUPS.map(([k, l]) => `<button type="button" data-g="${k}" aria-pressed="${k === grp}">${l}</button>`).join('')}</div>`;
    const rows = ts.map((t) => {
      const on = openKey === t.key, m = t.model;
      return `<tr class="click${on ? ' on' : ''}" data-k="${esc(t.key)}" title="tap for every driver and the 1m attribution">
        <td><b>${esc(t.name)}</b><div class="muted small">to ${esc(t.last_date)} ${ageBadge(t.last_date, t.key)}</div></td>
        <td class="num">${mv(t.moves['1m'], t.unit)}<div class="muted small">1w ${mv(t.moves['1w'], t.unit)}</div></td>
        <td>${cell(t.drivers[0], esc, t.key)}</td><td>${cell(t.drivers[1], esc, t.key)}</td>
        <td class="hide-sm">${cell(t.drivers[2], esc, t.key)}</td>
        <td class="num">${m ? `${f(m.r2_60)}<div>${through(m.to, esc, t.key, ...m.drivers)}</div><div class="muted small">${historyWindow(t.key)} med ${f(m.r2_med5y)}</div>` : '—'}</td></tr>${on ? detail(t, esc, d) : ''}`;
    }).join('');
    const fails = (d.failures || []).length ? `<p class="note" style="color:var(--warn)">Not loaded this run: ${esc(d.failures.join('; '))}. Rows that need it are left out.</p>` : '';
    el.innerHTML = `<div class="toolbar"><h2 class="sec" style="margin:0">Drivers</h2><button id="dvRefresh" class="ghost small">Refresh</button></div>
      ${dollarBox(d, null, esc)}
      <div data-rmb></div>
      <section id="dvFlows" aria-label="Foreign flows into US equity funds"></section>
      <section id="dvLaggards" aria-label="Laggards"></section>
      <h2 class="sec dv-sec">What's moving each market</h2>
      <p class="note" style="margin:0 0 6px">Ranked by absolute correlation over 60 common changes. The sign follows the quoted pair. Strength compares squared correlation with up to five years of history (two for USDCNH, 80th percentile or above, 20th or below). Tap a row for the regression and contributions. Separate driver moves use each market’s own dates. Fits use common dates, so 21 changes can span different periods.</p>
      ${chips}
      <div class="tablewrap"><table class="grid"><thead><tr><th>Market</th><th class="num">1m move</th><th>Driver 1 (corr 60d)</th><th>Driver 2</th><th class="hide-sm">Driver 3</th><th class="num" title="R² of the 60-session regression">Model R²</th></tr></thead>
      <tbody>${rows || '<tr><td colspan="6" class="muted">No rows.</td></tr>'}</tbody></table></div>
      ${fails}
      <details style="margin-top:10px"><summary class="small">How this is built</summary><ul class="small" style="margin:6px 0 0;padding-left:18px">
        <li>The market correlations, betas and regressions of daily changes are descriptive. The flows study has its own tests. Nothing here moves a card.</li>
        <li>Windows ${d.windows?.short ?? 20} and ${d.windows?.long ?? 60} sessions; every 60d read is compared with the available history up to ${d.windows?.history_years ?? 5} years (two for USDCNH).</li>
        <li>From 1 June 2026 FX uses completed Yahoo hourly bars ending at 17:00 New York. Earlier history uses the next calendar day’s open as a proxy when available (no Monday open for Friday). Other daily inputs use completed venue sessions. Same-date fits can pair a Tokyo close with a later US move. They measure association across those different cuts.</li>
        <li>Rates: US 2y from the US Treasury par curve (FRED DGS2 for history), EUR 2y from the ECB AAA curve, JPY 2y from Japan's MOF; the spread uses same-date observations. The 1m rate and FX moves use the last 21 joint changes. Contributions link daily beta effects using the target’s prior cumulative return. USDCNH uses only offshore Yahoo hourly closes. USDCNY uses the onshore CNY=X series. The paired panel uses exact calendar weeks and excludes all proxy bars.</li>
        <li>Each market is excluded from its own basket. G10 rates use G10 peers, Asia and EM rates use G10 and Asia, and FX uses the other available USD pairs. Divide each move by its own trailing two-year standard deviation before averaging. Fit β on non-overlapping weeks, bounded at 0 and 3. Multiply β by the basket mean and the market’s own horizon volatility to get the expected move. Divide the residual by its trailing standard deviation for z.</li>
        <li>Laggards use 5, 21 and 63 weekdays. Earlier marks can carry for one weekday in FX and two in rates. A carried latest mark cannot flag. Thin DTCC days pool up to three report days. The market table counts observed closes, so gaps can change the period. The weak historical catch-up results in docs/laggard_scan.md used the earlier unscaled basket.</li>
        <li>CFTC: net USD of leveraged funds and asset managers against seven G10 currencies, futures and options together (options by their delta), futures only beside it, USD bn at weekly spot.</li>
        <li>Rebuilt by a GitHub job after the New York close (about 06:40 SGT) and after the Asia close (about 18:40 SGT). The October 2026 drivers engine snapshot that failed its holdout is retired.</li>
      </ul></details>`;
    el.querySelectorAll('tr.click[data-k]').forEach((tr) => (tr.tabIndex = 0, tr.onclick = () => { openKey = openKey === tr.dataset.k ? null : tr.dataset.k; draw(el, d, deps); }));
    el.querySelectorAll('.dv-chips button').forEach((b) => (b.onclick = () => { store('drivers.group', b.dataset.g); draw(el, d, deps); }));
    // The user can leave and reopen the cached view before rates arrive.
    if (cache?.d === d) cache.refreshRates = () => { if (deps.active()) showRates(el); };
    mountReportClock(el, d.dollar, deps.active);
    mountLaggards(el.querySelector('#dvLaggards'), lagCache, deps);
    window.MacroDeskFlows?.mount(el.querySelector('#dvFlows'), deps);
    window.MacroDeskRMB?.mount(el.querySelector('[data-rmb]'), {drivers:d, expanded:grp === 'asia'});
    el.querySelector('#dvRefresh').onclick = () => { cache = null; window.MacroDeskFlows?.reset(); render(el, deps); };
  }

  function render(el, deps) {
    const { esc, active } = deps;
    stopReportClock?.();
    stopLagClock?.();
    injectStyle();
    const my = ++gen, live = () => gen === my && active();
    if (cache && Date.now() - cache.at < 15 * 60 * 1000) return draw(el, cache.d, deps);
    el.innerHTML = '<div class="muted">Loading…</div>';
    const bust = '?t=' + Math.floor(Date.now() / 300000);
    // Keep the dollar report independent of the Technicals response time.
    const ratesP = window.MacroDeskRealRates && (window.MacroDeskRead || fetch)(RATES_URL + bust, {credentials:'omit', cache:'no-cache'})
      .then(r => r.ok ? r.json() : null).catch(() => null);
    const lagP = (window.MacroDeskRead || fetch)(LAG_URL + bust, { credentials: 'omit', cache: 'no-cache' })
      .then((r) => (r.ok ? r.json() : null)).catch(() => null);
    (window.MacroDeskRead || fetch)(URL + '?t=' + Math.floor(Date.now() / 300000), { credentials: 'omit', cache: 'no-cache' })
      .then((r) => { if (!r.ok) throw new Error('HTTP ' + r.status); return r.json(); })
      .then((d) => lagP.then((l) => {
        if (!live()) return;
        lagCache = l;
        cache = { d, at: Date.now() };
        const entry = cache;
        ratesP?.then(rates => {
          entry.rates = rates;
          if (entry === cache) entry.refreshRates?.();
        });
        draw(el, d, deps);
      }))
      .catch((e) => { if (live()) el.innerHTML = `<div class="card empty" role="alert">Could not load the live drivers. Select the tab again to retry.</div>`; });
  }

  window.MacroDeskDrivers = { render };
})();
