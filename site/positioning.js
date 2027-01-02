/* Macro Desk — Positioning tab. Reads public.dash_positioning (one row per positioning, flow,
   sentiment or implied-vol series in the market database) and dash_positioning_series (3-year
   history for the chart). The CFTC close bridge uses daily chart points. Percentiles and signals
   come from the board. app.js calls MacroDeskPositioning.render(el, deps). */
(() => {
  const GROUPS = ['All', 'FX', 'Rates', 'Equities', 'Commodities', 'Vol'];
  const KIND = { spec: 'futures positioning', retail: 'retail', flow: 'flow', sentiment: 'sentiment', skew: 'skew', leverage: 'leverage',
    basis: 'basis trade', vol: 'implied vol', oi: 'open interest', official: 'official', pricing: 'pricing' };
  const kindOf = (r) => /_OPT$/.test(r.id) && r.kind === 'spec' ? 'futures and options' : KIND[r.kind] || r.kind;
  const DIRECTIONAL = new Set(['spec', 'retail', 'flow', 'sentiment', 'skew', 'leverage', 'pricing']);
  let board = null, boardAt = 0, gen = 0, hist = Object.create(null), problem = '';
  const open = new Set(), mixedHistory = new Set();
  let stopClock;
  // python -m scripts.positioning_calendar
  const configured = 75;
  const closures = {
    XNYS: '260101 260119 260216 260403 260525 260619 260703 260907 261126 261225 270101 270118 270215 270326 270531 270618 270705 270906 271125 271224',
    XSIF: '260101 260119 260216 260525 260619 260703 260907 261012 261111 261126 261225 270101 270118 270215 270326 270531 270618 270705 270906 271011 271111 271125 271224',
    XKRX: '260101 260216 260217 260218 260302 260501 260505 260525 260603 260717 260817 260924 260925 261005 261009 261225 261231 270101 270208 270209 270301 270503 270505 270513 270719 270816 270914 270915 270916 271004 271011 271227 271231',
    XTAI: '260101 260212 260213 260216 260217 260218 260219 260220 260227 260403 260406 260501 260619 260925 260928 261009 261026 261225 270101 270202 270203 270204 270205 270208 270209 270210 270301 270405 270406 270430 270609 270915 270928 271011 271025 271224 271231',
    XNSE: '260126 260303 260326 260331 260403 260414 260501 260528 260626 260914 261002 261020 261110 261124 261225 270126 270310 270322 270326 270414 270415 270517 270616 271029',
    XSES: '260101 260217 260218 260403 260501 260527 260601 260810 261109 261225 270101 270208 270310 270326 270517 270520 270809 271028',
    XHKG: '260101 260217 260218 260219 260403 260406 260407 260501 260525 260619 260701 261001 261019 261225 270101 270208 270209 270326 270329 270405 270513 270609 270701 270916 271001 271008 271227',
    XSHG: '260101 260102 260216 260217 260218 260219 260220 260223 260406 260501 260504 260505 260619 260925 261001 261002 261005 261006 261007 270101 270205 270208 270209 270210 270405 270503 270504 270609 270915 271001 271004 271005',
    XASX: '260101 260126 260403 260406 260608 261225 261228 270101 270126 270326 270329 270614 271227 271228',
    XJPX: '260101 260102 260112 260211 260223 260320 260429 260504 260505 260506 260720 260811 260921 260922 260923 261012 261103 261123 261231 270101 270111 270211 270223 270322 270429 270503 270504 270505 270719 270811 270920 270923 271011 271103 271123 271231',
    XETR: '260101 260403 260406 260501 261224 261225 261231 270101 270326 270329 271224 271231',
  };
  const years = [2026, 2027];
  // end calendar
  // python -m research.c07.g7.clocks
  const equityEarly = '261127 261224 271126';
  const cutHolidays = {
    XFED: '260101 260119 260216 260525 260619 260907 261012 261111 261126 261225 270101 270118 270215 270531 270705 270906 271011 271111 271125',
    XCME: '260101 260403 261126 261225 270101 270326 270705 271125 271224',
  };
  // end close calendars

  function market(r) {
    if (/SGX/.test(r.id)) return 'XSES';
    if (/FXI|EM_IV/.test(r.id)) return 'XNYS';
    if (/SOUTHBOUND|HKEX/.test(r.id)) return 'XHKG';
    return ({
      EQ_KOSPI: 'XKRX', FX_USDKRW: 'XKRX', EQ_TAIEX: 'XTAI', FX_USDTWD: 'XTAI',
      FX_USDINR: 'XNSE', EQ_NIFTY: 'XNSE', RT_IGB10: 'XNSE', EQ_HSI: 'XHKG',
      FX_USDCNH: 'XSHG', EQ_CSI300: 'XSHG', EQ_ASX200: 'XASX', EQ_N225: 'XJPX',
      FX_USDJPY: 'XJPX', EQ_SX5E: 'XETR',
      RT_UST2: 'XSIF', RT_UST5: 'XSIF', RT_UST10: 'XSIF', RT_UST30: 'XSIF',
    })[r.market] || 'XNYS';
  }

  const isCftc = r => /^CFTC/.test(r.label || '') || /\.POS_(CFTC|TFF|COT)_/.test(r.id || '');
  const day = 86400000;
  const week = t => Math.floor((t + 3 * day) / (7 * day)); // Monday boundary
  const ny = new Intl.DateTimeFormat('en-US', {timeZone:'America/New_York', hour:'2-digit', hourCycle:'h23'});
  function cotStatus(r, last) {
    const release = window.MacroDeskCftc?.freshness?.(r.d, new Date(Date.now()));
    const start = new Date(last);
    start.setUTCFullYear(start.getUTCFullYear() - 3);
    const maxWeeks = week(last) - week(start.getTime() + day) + 1;
    // The cached RPC supplies observations, not a promise of weekly resampling.
    // Four lagged reports spanning fewer than four ISO weeks prove duplicate weeks.
    if (mixedHistory.has(r.id) || (r.d4 && week(last) - week(Date.parse(r.d4)) < 4) || r.n3 > maxWeeks) {
      return {...r, stale:true, mixed:true, delay:'Mixed CFTC cadence · comparisons withheld',
        c1:null, c4:null, pct:null, pct_prev:null, pct_all:null, z:null, move_win:null, z_win:null,
        p10:null, p50:null, p90:null, ext:0, div:0, rec:null, read:''};
    }
    if (!release || release.state !== 'ok') {
      const delay = release?.exp ? `${release.state.toUpperCase()} · expected ${release.exp}` : 'CFTC date unverified';
      return {...r, stale:true, delay};
    }
    return r;
  }

  // Daily age is versus the prior venue session, separate from SQL's publication flag.
  function checked(r, today) {
    const last = Date.parse(r.d);
    if (!/^\d{4}-\d{2}-\d{2}$/.test(r.d) || !Number.isFinite(last) ||
        new Date(last).toISOString().slice(0, 10) !== r.d || last > today) {
      return { ...r, stale: true, delay: 'unverified date' };
    }
    if (isCftc(r)) return cotStatus(r, last);
    if (r.f !== 'D') return r;
    let n = 0;
    const venue = market(r), closed = closures[venue];
    // Singapore midnight is still midday in New York.
    const cutoff = venue === 'XNYS' ? 16 : venue === 'XSIF' ? 17 : 0;
    if (cutoff && Date.now() < today && Number(ny.format(Date.now())) < cutoff) today -= day;
    for (let t = last + 86400000; t < today; t += 86400000) {
      const d = new Date(t), year = d.getUTCFullYear();
      if (year < years[0] || year > years[1]) return { ...r, stale: true, delay: 'calendar unavailable' };
      if (d.getUTCDay() % 6 && !closed.includes(d.toISOString().slice(2, 10).replaceAll('-', ''))) n++;
    }
    return n ? { ...r, stale: true, delay: `stale by ${n} day${n === 1 ? '' : 's'}` } : r;
  }

  const num = (v) => (v == null || v === '' || !Number.isFinite(Number(v)) ? null : Number(v));
  // Compact numbers: contracts and currency flows run from fractions to tens of billions.
  const fmt = (v, signed = false) => {
    const x = num(v); if (x == null || Number.isNaN(x)) return '—';
    const a = Math.abs(x), s = signed && x > 0 ? '+' : '';
    const body = a >= 1e9 ? `${(x / 1e9).toFixed(1)}bn` : a >= 1e6 ? `${(x / 1e6).toFixed(2)}m` : a >= 1e4 ? `${(x / 1e3).toFixed(1)}k`
      : a >= 100 ? x.toFixed(0) : a >= 1 ? x.toFixed(2) : x.toFixed(3);
    return s + body;
  };
  const fmtPx = (v) => { const x = num(v); if (x == null) return '—'; const a = Math.abs(x); return a >= 1000 ? x.toFixed(1) : a >= 10 ? x.toFixed(2) : x.toFixed(4); };
  // A monthly row is stored under the first day of its month but holds the month-end (or full-month) figure: name the month.
  const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
  const dayTxt = (r) => { const m = r.f === 'M' && /^(\d{4})-(\d{2})-\d{2}$/.exec(r.d || ''); return m ? `${MONTHS[Number(m[2]) - 1]} ${m[1]}` : r.d || ''; };
  const pctTxt = (p) => (num(p) == null ? '—' : String(Math.round(num(p) * 100)));
  const move = (r, v) => { const x = num(v); if (x == null) return '—'; return r.rates ? `${x > 0 ? '+' : ''}${x.toFixed(0)}bp` : `${x > 0 ? '+' : ''}${x.toFixed(1)}%`; };
  // Futures only, beside a count that includes options (migration 078). Withheld with the rest when the cadence is mixed.
  const futOnly = r => r.fut && num(r.fut.v) != null && !r.mixed ? r.fut : null;
  const splitSides = r => r.split === true && !!futOnly(r);
  const notable = (r) => splitSides(r) || (num(r.ext) || 0) !== 0 || (num(r.div) || 0) !== 0 || (r.rec && r.kind !== 'oi' && r.kind !== 'official');
  const periods = (r) => isCftc(r) ? ['1 report', '4 reports']
    : (r.f === 'M' ? ['1m', '3m'] : r.f === 'Q' ? ['1 period', '2 periods'] : ['1w', '4w']);

  // Some cached descriptions use a superlative for every top/bottom decile observation.
  // Only rec identifies a full-history high/low (ties included).
  function reading(r) {
    const e = num(r.ext);
    if (!e) return r.rec ? '' : r.read || '';
    const name = r.basis === 'change' ? `${periods(r)[1]} change` : 'Reading';
    return `${name} in the ${e > 0 ? 'top' : 'bottom'} decile over 3 years`;
  }

  function pills(r, esc) {
    const out = [];
    const e = num(r.ext) || 0;
    if (r.rec && r.kind !== 'oi' && r.kind !== 'official') out.push(`<span class="pill missed" title="at its full-history extreme, including ties (${esc(String(r.yrs_all ?? ''))} years)">RECORD ${esc(r.rec.toUpperCase())}</span>`);
    if (e && (DIRECTIONAL.has(r.kind) || r.kind === 'basis')) out.push(`<span class="pill missed" title="at or beyond the ${e > 0 ? '90th' : '10th'} percentile of its own last 3 years">EXTREME</span>`);
    else if (e && r.kind === 'vol') out.push(`<span class="pill ${e > 0 ? 'missed' : 'closed'}">VOL ${e > 0 ? 'HIGH' : 'LOW'}</span>`);
    else if (e && r.kind === 'oi') out.push(`<span class="pill closed">OI ${e > 0 ? 'HIGH' : 'LOW'}</span>`);
    if (splitSides(r)) out.push('<span class="pill missed" title="long on one count and short on the other">SIDES DIFFER from futures only</span>');
    if (num(r.div)) out.push(`<span class="pill open" title="positioning moved at least half a standard deviation over the window while price moved at least 0.5 sigma the other way">DIVERGENCE</span>`);
    if (r.stale) out.push(`<span class="pill void">${esc(r.delay || 'STALE')}</span>`);
    return out.join(' ');
  }

  // 0-100 bar with the 10th and 90th percentile marks and a dot at today's reading.
  function pctBar(r) {
    if (r.mixed) return '—';
    const p = num(r.pct); if (p == null) return '<span class="muted small" title="needs two-thirds of a 3-year history">short history</span>';
    const prev = num(r.pct_prev);
    const col = p >= 0.9 || p <= 0.1 ? 'var(--warn)' : 'var(--accent)';
    return `<div style="display:flex;align-items:center;gap:6px"><svg width="70" height="12" viewBox="0 0 70 12" aria-hidden="true">
      <rect x="0" y="5" width="70" height="2" fill="currentColor" opacity=".18"/><line x1="7" y1="2" x2="7" y2="10" stroke="currentColor" opacity=".35"/><line x1="63" y1="2" x2="63" y2="10" stroke="currentColor" opacity=".35"/>
      ${prev != null ? `<circle cx="${(prev * 70).toFixed(1)}" cy="6" r="2.2" fill="none" stroke="currentColor" opacity=".5"/>` : ''}
      <circle cx="${(p * 70).toFixed(1)}" cy="6" r="3.2" fill="${col}"/></svg>
      <span class="mono">${pctTxt(p)}</span>${prev != null ? `<span class="muted small" title="percentile ${periods(r)[1]} ago, against today's 3-year window">from ${pctTxt(prev)}</span>` : ''}</div>`;
  }

  function leanTxt(r) {
    const a = r.asset || 'the market';
    const bond = r.market && r.market.startsWith('RT_') ? ' (bond prices up, yields down)' : '';
    if (r.kind === 'basis') return `Higher = leveraged funds longer ${a} futures. Mostly the cash-futures basis trade (short futures against long cash), so not a view on yields.`;
    if (!num(r.lean)) return 'No direction: participation, implied vol or an official balance.';
    return num(r.lean) > 0 ? `Higher = the crowd or the flow is more on the side of ${a} rising${bond}.` : `Higher = the crowd or the flow is more on the side of ${a} falling${bond}.`;
  }

  function row(r, esc) {
    const id = `pos-${r.id}`; const isOpen = open.has(id);
    const [p1, p4] = periods(r);
    const latest = r.mixed ? '—' : r.basis === 'change' ? `<span title="change over ${p4}">${fmt(r.x, true)}</span> <span class="muted small">chg ${p4}</span>` : fmt(r.v);
    const chg = r.kind === 'flow' && r.basis !== 'change'
      ? `<span title="cumulative flow over ${p4}">${fmt(r.mv, true)}</span> <span class="muted small">${p4} cum</span>`
      : `${fmt(r.c1, true)} · ${fmt(r.c4, true)}`;
    const px = r.px_lbl && r.move_win != null
      ? `${move(r, r.move_win)}<span class="muted small"> ${p4}</span>${r.move_since != null ? ` · ${move(r, r.move_since)}<span class="muted small"> since</span>` : ''}`
      : '<span class="muted">—</span>';
    return `<tr class="click" data-id="${esc(id)}" data-series="${esc(r.id)}">
      <td><b>${esc(r.asset || r.market)}</b><div class="muted small">${esc(r.px_lbl || '')} · ${esc(dayTxt(r) || '—')}</div>${r.stale ? `<div class="pill void">${esc(r.delay || 'STALE')}</div>` : ''}</td>
      <td style="min-width:220px">${esc(r.label)}<div class="muted small"><span class="pill closed"${r.caveat ? ` title="${esc(r.caveat)}"` : ''}>${esc(kindOf(r))}${r.caveat ? ' ⓘ' : ''}</span>${r.kind === 'basis' ? ' not a view on yields' : ''}</div></td>
      <td class="num">${latest}<div class="muted small">${esc(dayTxt(r))}${r.age != null ? ` · ${esc(String(r.age))}d` : ''}</div>${futOnly(r) ? `<div class="muted small" title="futures only, without options${r.fut.d !== r.d ? ', as of ' + esc(r.fut.d) : ''}">futures only ${fmt(r.fut.v)}</div>` : ''}</td>
      <td class="num">${chg}<div class="muted small">${r.kind === 'flow' && r.basis !== 'change' ? '' : `${p1} · ${p4}`}</div></td>
      <td>${pctBar(r)}${num(futOnly(r)?.pct) != null ? `<div class="muted small" title="futures only, against its own last 3 years">futures only ${pctTxt(r.fut.pct)}</div>` : ''}</td>
      <td class="num">${num(r.z) == null ? '—' : `${num(r.z) > 0 ? '+' : ''}${num(r.z).toFixed(1)}`}</td>
      <td class="num">${r.pct_all == null ? '—' : pctTxt(r.pct_all)}${r.yrs_all ? `<div class="muted small">${esc(String(r.yrs_all))}y</div>` : ''}</td>
      <td class="num">${px}</td>
      <td>${esc(reading(r))} ${pills(r, esc)}</td>
    </tr>${isOpen ? `<tr class="detail"><td colspan="9" id="pd-${esc(r.id.replace(/[^A-Za-z0-9_]/g, '_'))}"><span class="muted">Loading…</span></td></tr>` : ''}`;
  }

  // History chart: the ranked reading over 3 years with today's 10th/50th/90th percentile lines,
  // and the market's close on its own scale (thin line).
  const points = h => (h.pts || []).filter(([, v]) => v != null).map(([d, v]) => [Date.parse(d), Number(v)])
    .filter(([t, v]) => Number.isFinite(t) && Number.isFinite(v));
  const duplicateWeeks = pts => new Set(pts.map(([t]) => week(t))).size < pts.length;
  const readingValue = r => num(r.basis === 'change' ? r.x : r.v);
  function chart(h, r, esc) {
    if (h.unavailable || (h.id && h.id !== r.id)) return '<span class="muted">Chart unavailable.</span>';
    const pts = points(h);
    if (pts.length && pts[pts.length - 1][0] !== Date.parse(r.d)) {
      return `<span class="muted">Chart unavailable. Last point ${new Date(pts[pts.length - 1][0]).toISOString().slice(0, 10)}, board ${esc(r.d)}.</span>`;
    }
    const value = readingValue(r);
    if (pts.length && value != null && pts.at(-1)[1] !== value)
      return '<span class="muted">Chart unavailable. Reading revised since this snapshot.</span>';
    if (isCftc(r) && duplicateWeeks(pts))
      return '<span class="muted">Chart unavailable. Multiple CFTC observations in one week.</span>';
    if (pts.length < 2) return '<span class="muted">Not enough history to chart.</span>';
    const px = (h.px || []).map(([d, v]) => [Date.parse(d), Number(v)]).filter(([t, v]) => Number.isFinite(t) && Number.isFinite(v));
    const W = 760, H = 220, L = 54, R = 54, T = 10, B = 22;
    const t0 = pts[0][0], t1 = pts[pts.length - 1][0];
    const ys = pts.map((p) => p[1]).concat([h.p10, h.p90].map(Number).filter(Number.isFinite));
    const y0 = Math.min(...ys), y1 = Math.max(...ys), yr = y1 - y0 || 1;
    const X = (t) => L + ((t - t0) / (t1 - t0 || 1)) * (W - L - R);
    const Y = (v) => T + (1 - (v - y0) / yr) * (H - T - B);
    const line = (arr, f) => arr.map(([t, v]) => `${X(t).toFixed(1)},${f(v).toFixed(1)}`).join(' ');
    const pxIn = px.filter(([t]) => t >= t0 && t <= t1);
    let pxLine = '', pxAxis = '';
    if (pxIn.length > 1) {
      const c0 = Math.min(...pxIn.map((p) => p[1])), c1 = Math.max(...pxIn.map((p) => p[1])), cr = c1 - c0 || 1;
      const YP = (v) => T + (1 - (v - c0) / cr) * (H - T - B);
      pxLine = `<polyline points="${line(pxIn, YP)}" fill="none" stroke="currentColor" stroke-width="1" opacity=".45"/>`;
      pxAxis = `<text x="${W - R + 4}" y="${T + 8}" font-size="10" fill="currentColor" opacity=".6">${esc(fmtPx(c1))}</text><text x="${W - R + 4}" y="${H - B}" font-size="10" fill="currentColor" opacity=".6">${esc(fmtPx(c0))}</text>`;
    }
    const band = (v, dash, lbl) => (Number.isFinite(Number(v)) ? `<line x1="${L}" x2="${W - R}" y1="${Y(Number(v)).toFixed(1)}" y2="${Y(Number(v)).toFixed(1)}" stroke="currentColor" opacity=".35" stroke-dasharray="${dash}"/><text x="${L - 4}" y="${(Y(Number(v)) + 3).toFixed(1)}" font-size="10" text-anchor="end" fill="currentColor" opacity=".6">${lbl}</text>` : '');
    const yr0 = new Date(t0).getUTCFullYear(), yr1 = new Date(t1).getUTCFullYear();
    let ticks = '';
    for (let y = yr0 + 1; y <= yr1; y++) { const t = Date.UTC(y, 0, 1); ticks += `<line x1="${X(t).toFixed(1)}" x2="${X(t).toFixed(1)}" y1="${T}" y2="${H - B}" stroke="currentColor" opacity=".08"/><text x="${X(t).toFixed(1)}" y="${H - 6}" font-size="10" text-anchor="middle" fill="currentColor" opacity=".6">${y}</text>`; }
    const last = pts[pts.length - 1];
    return `<svg viewBox="0 0 ${W} ${H}" style="width:100%;max-width:${W}px;height:auto" role="img" aria-label="${esc(h.label || '')}, last 3 years">
      ${ticks}${band(h.p90, '4 3', 'p90')}${band(h.p50, '1 3', 'p50')}${band(h.p10, '4 3', 'p10')}${pxLine}${pxAxis}
      <polyline points="${line(pts, Y)}" fill="none" stroke="var(--accent)" stroke-width="1.6"/>
      <circle cx="${X(last[0]).toFixed(1)}" cy="${Y(last[1]).toFixed(1)}" r="3" fill="var(--accent)"/>
      <text x="${L - 4}" y="${T + 8}" font-size="10" text-anchor="end" fill="currentColor" opacity=".6">${esc(fmt(y1))}</text>
      <text x="${L - 4}" y="${H - B}" font-size="10" text-anchor="end" fill="currentColor" opacity=".6">${esc(fmt(y0))}</text>
    </svg>
    <div class="muted small">Coloured: ${esc(h.basis === 'change' ? `the ${periods(r)[1]} change` : 'the reading')}, with today's 10th, 50th and 90th percentiles of its last 3 years. Grey: ${esc(h.px_lbl || 'price')}${h.rates ? ' (yield, %)' : ''} on its own scale.</div>`;
  }

  // New York market conventions. See the source notes in research/c07/g7.
  function cut(m) {
    if (/^FX_(USD|EURUSD|AUDUSD|USDJPY)$/.test(m)) return ['XFED',720,'H.10 noon'];
    if (/^RT_UST(2|5|10|30)$/.test(m)) return ['XSIF',930,'CMT 15:30'];
    if (/^EQ_(SPX|NDX)$/.test(m)) return ['XNYS',960,'cash 16:00 (13:00 short days)'];
    if (m === 'CM_GOLD') return ['XCME',810,'gold settlement 13:30'];
    if (m === 'CM_COPPER') return ['XCME',780,'copper futures clock assumed 13:00'];
    if (m === 'CM_WTI' || m === 'CM_HH') return ['XCME',870,'energy futures clock assumed 14:30'];
    return null;
  }

  const isoDay = t => new Date(t).toISOString().slice(0,10);
  function closeAt(t, [venue,minutes]) {
    const d = new Date(t), code = isoDay(t).slice(2).replaceAll('-','');
    if (d.getUTCFullYear() < years[0] || d.getUTCFullYear() > years[1]) return NaN;
    if (!d.getUTCDay() || d.getUTCDay() === 6 || (closures[venue] || cutHolidays[venue]).includes(code)) return null;
    if (venue === 'XNYS' && equityEarly.includes(code)) minutes = 780;
    // All observations are after the NY DST changeover. Work from UTC midnight of the trading date.
    return t + (17 - Number(ny.format(t + 17*3600000)))*3600000 + minutes*60000;
  }

  function bridge(r, h, now, receipt) {
    const start = Date.parse(r.d), clock = cut(r.market);
    if (!clock || !Number.isFinite(start) || isoDay(start) !== r.d || !closeAt(start, clock))
      return ['Missing position close or local calendar · ' + (r.d || 'undated')];
    const release = window.MacroDeskCftc?.releaseOf?.(new Date(start));
    if (!release) return ['CFTC schedule unavailable · ' + r.d];
    const status = window.MacroDeskCftc.freshness(r.d,new Date(now)).state;
    const lines = [`${r.px_lbl} · ${clock[2]} NY · ${r.d} positions${status === 'ok' ? '' : ' · '+status}`,
      `Scheduled ${isoDay(release)} 15:30 NY · publication time unconfirmed`];
    const fail = why => [...lines,why];
    if (release > now) return fail('Scheduled release pending');
    if (!h) return fail('Checking closes…');
    if (!Number.isFinite(receipt) || receipt < release || receipt > now ||
        Date.parse(board?.asof) < release || Date.parse(board?.asof) > now + 60000)
      return fail('Refresh required after scheduled release');
    const series = points(h), last = series.at(-1);
    if (h.id !== r.id || !r.px_lbl || h.px_lbl !== r.px_lbl || h.rates !== r.rates || typeof r.rates !== 'boolean' ||
        series.some(([t],i)=>i && t <= series[i-1][0]) ||
        Boolean(r.rates) !== (clock[0] === 'XSIF') || !last || last[0] !== start || last[1] !== readingValue(r))
      return fail('Missing or unmatched series · moves withheld');
    let first, latest;
    for (let t = start + day; t <= now; t += day) {
      const stamp = closeAt(t,clock);
      if (Number.isNaN(stamp)) return fail('Local calendar unavailable');
      if (stamp > release) {
        if (!first) first = t;
        if (stamp <= now) latest = t;
      }
    }
    if (!latest) return fail('Awaiting first completed close after scheduled release');
    const obs = new Map();
    for (const pair of Array.isArray(h.px) ? h.px : []) {
      if (!Array.isArray(pair)) continue;
      const [d,x] = pair;
      // Reject duplicate dates. A running observation cached before its cutoff must not age into a close.
      obs.set(d, obs.has(d) || !Number.isFinite(x) || (!r.rates && x <= 0) ? null : x);
    }
    if (r.px_d && r.px != null && obs.get(r.px_d) !== num(r.px))
      return fail('Quote differs from the board · refresh required');
    const d1 = isoDay(first), d2 = isoDay(latest);
    const move = (a,b) => r.rates ? 100*(b-a) : 100*(b/a-1);
    const moveText = (a,b) => {
      const x = move(a,b);
      return (x > 0 ? '+' : '') + x.toFixed(r.rates ? 1 : 2) + (r.rates ? ' bp' : '%');
    };
    if (obs.get(r.d) == null) return fail(`Missing position close · ${r.d}`);
    // The board rounds move_since to two decimals. A revised start can
    // change that move even when the most recent quote is unchanged.
    if (r.px_d > r.d && obs.get(r.px_d) != null && Number.isFinite(r.move_since) &&
        Math.abs(move(obs.get(r.d),obs.get(r.px_d)) - r.move_since) > .0050001)
      return fail('Position close differs from the board · refresh required');
    if (obs.get(d1) == null || closeAt(first,clock) > receipt)
      return fail(`Missing first completed close · ${d1}`);
    lines.push(`Position → first close · ${r.d} → ${d1} · ${moveText(obs.get(r.d),obs.get(d1))}`);
    if (latest === first) return fail('Awaiting a subsequent close');
    if (obs.get(d2) == null || closeAt(latest,clock) > receipt)
      return fail(`Missing latest completed close · ${d2}`);
    lines.push(`First → latest close · ${d1} → ${d2} · ${moveText(obs.get(d1),obs.get(d2))}`);
    return lines;
  }

  function detail(r, h, esc) {
    const kv = (k, v) => `<div>${esc(k)}</div><div>${v}</div>`;
    const timing = isCftc(r) ? `<div class="cf-timing"><b>CFTC release bridge</b>
      ${bridge(r,h,Date.now(),h?.receivedAt).map(line => {
        const parts = line.split(' · ');
        if (parts.length !== 3 || !parts[0].includes(' → ')) return `<div>${esc(line)}</div>`;
        return `<div class="cf-move"><div class="muted">${esc(parts[0])}</div>${esc(parts[1])} · <b>${esc(parts[2])}</b></div>`;
      }).join('')}</div>` : '';
    // Mixed report cadence invalidates weekly statistics, but the bridge
    // needs only the exact final observation and its daily price endpoints.
    if (r.mixed) return timing + 'Chart unavailable. ' + esc(r.delay);
    return `${timing}<div class="dgrid"><div>${h ? chart(h, r, esc) : '<span class="muted">Loading chart…</span>'}</div>
      <div><h4>How to read it</h4><div class="kv">
        ${kv('Direction', esc(leanTxt(r)))}
        ${r.sign_note ? kv('Source note', esc(r.sign_note)) : ''}
        ${r.caveat ? kv('Caveat', esc(r.caveat)) : ''}
        ${kv('Ranked on', esc(r.basis === 'change' ? `its ${periods(r)[1]} change` : 'the reading itself'))}
        ${kv('3-year range', `${esc(fmt(r.p10))} (p10) · ${esc(fmt(r.p50))} (p50) · ${esc(fmt(r.p90))} (p90), n ${esc(String(r.n3 ?? '—'))}`)}
        ${kv('Window', `${esc(r.d4 || '—')} → ${esc(r.d || '—')}${r.de && r.de !== r.d ? ` (covers to ${esc(r.de)})` : ''}`)}
        ${r.px_lbl ? kv('Price', `${esc(r.px_lbl)} ${r.px != null ? esc(fmtPx(r.px)) : '—'} on ${esc(r.px_d || '—')}${r.z_win != null ? ` · window move ${esc((num(r.z_win) > 0 ? '+' : '') + num(r.z_win).toFixed(1))} sigma` : ''}`) : ''}
        ${kv('Series', `<span class="mono">${esc(r.id)}</span> · ${esc(r.status || '')}${r.gap_note ? ` · ${esc(r.gap_note)}` : ''}`)}
      </div></div></div>`;
  }

  function render(el, deps) {
    stopClock?.();
    // deps: rpc(fn, args), esc(s), store(k, v), active() — true while this tab is still showing.
    const { rpc, esc, store, active } = deps;
    const my = ++gen;
    const live = () => gen === my && active();
    const pending = new Set();
    const clock = now => {
      const hour = Number(ny.format(now)), age = now - Date.parse(board.asof);
      return [Math.floor((now + 8 * 3600000) / day), hour >= 16, hour >= 17, Math.floor(now/1800000),
        age < -60000, age > 90 * 60000].join('/');
    };
    const draw = () => {
      if (!live() || !board) return;
      const grp = GROUPS.includes(store('posgrp')) ? store('posgrp') : 'All';
      const only = store('posonly') === '1';
      const sort = store('possort') === 'ext' ? 'ext' : 'grp';
      const now = Date.now(), today = Math.floor((now + 8 * 3600000) / 86400000) * 86400000;
      const age = now - Date.parse(board.asof);
      const expired = !Number.isFinite(age) || age < -60000 || age > 90 * 60000; // hourly at :25 + grace
      const all = board.rows.map(r => checked(r, today));
      const count = new Set(all.map(r => r.id).filter(Boolean)).size;
      const warnings = [problem, expired ? 'Cache overdue or timestamp unavailable.' : '',
        count < configured ? `Coverage ${count}/${configured} configured series.` : '',
        count < all.length ? 'Duplicate or missing series IDs.' : ''].filter(Boolean);
      let rows = all.filter((r) => (grp === 'All' || r.grp === grp) && (!only || notable(r)));
      if (sort === 'ext') rows = rows.slice().sort((a, b) => Math.abs((num(b.pct) ?? 0.5) - 0.5) - Math.abs((num(a.pct) ?? 0.5) - 0.5));
      const dir = all.filter((r) => !r.dup_of && !r.stale && DIRECTIONAL.has(r.kind));
      const ext = dir.filter((r) => num(r.ext));
      const div = dir.filter((r) => num(r.div));
      const vol = all.filter((r) => r.kind === 'vol' && num(r.ext) && !r.stale);
      const showSignals = !expired && !problem;
      const cot = all.filter(isCftc);
      const dates = [...new Set(cot.map(r => r.d).filter(Boolean))].sort();
      const cftc = dates.length > 1 ? `${dates[0]} → ${dates.at(-1)}` : dates[0];
      const delayed = cot.filter(r => r.stale);
      const cotWarning = delayed.length ? `${delayed.length}/${cot.length} flagged · ${delayed[0].delay || 'stale'}` : '';
      const stale = all.filter((r) => r.stale);
      const stand = expired || problem ? [] : all.filter((r) => !r.dup_of && !r.stale && notable(r) && r.kind !== 'oi' && r.kind !== 'official');
      const stat = (k, v, s) => `<div class="stat"><div class="k">${k}</div><div class="v">${v}</div><div class="s">${s}</div></div>`;
      el.innerHTML = `
        ${warnings.length ? `<div class="card" role="alert"><b>${esc(warnings.join(' '))}</b></div>` : ''}
        <div class="analytics">
          ${stat('Crowd and flow extremes', showSignals ? ext.length : '—', `of ${dir.length} directional series at a 3-year 90th/10th percentile`)}
          ${stat('Divergences', showSignals ? div.length : '—', 'positioning moving against price over the window')}
          ${stat('Implied vol extremes', showSignals ? vol.length : '—', 'top or bottom decile of 3 years')}
          ${stat('CFTC as of', esc(cftc || '—'), cotWarning ? esc(cotWarning) : 'Mon and Wed positions, out Wed and Fri 15:30 ET (Tue/Fri until 8 Dec 2026)')}
          ${stat('Stale', showSignals ? stale.length : '—', stale.length ? esc(stale.map((r) => r.asset + ' ' + kindOf(r)).slice(0, 3).join(', ')) : showSignals ? 'no flags among returned rows' : 'snapshot unavailable or expired')}
        </div>
        <p class="note">Each series is ranked against its own last 3 years (percentile 0-100, the 3-year low to the high); "History" uses all available observations, with years shown per series. CFTC and ICE Brent rows count futures and options together, options by their delta; futures only stands beside them in grey with its own percentile, and SIDES DIFFER marks a market long on one count and short on the other. CFTC ranks use one report a week. CFTC FX uses Legacy non-commercial net as % of OI. Rates and equities use TFF contracts, commodities use managed money. This board uses three calendar years of observations. The CFTC tab uses up to 156 weekly reports. Everything is in market terms: for USDJPY "long JPY", for bonds "long" means long the bond (yields lower). EXTREME = at or beyond the 90th or 10th percentile. DIVERGENCE = over the last 4 weeks (20 sessions, or 3 months for monthly data) the positioning moved at least half its usual amount one way while the price moved at least 0.5 sigma the other. Leveraged funds' Treasury futures are the cash-futures basis trade, shown but never read as a view on yields. Click a row for the 3-year chart.</p>
        ${stand.length ? `<h2 class="sec" style="margin-top:14px">What stands out</h2>
        <div class="tablewrap"><table class="grid"><thead><tr><th>Market</th><th>Series</th><th>Read</th><th title="percentile in its own last 3 years">3y pct</th><th title="percentile in its full history">History pct</th><th>As of</th><th>Price since</th></tr></thead><tbody>
          ${stand.map((r) => `<tr class="click" data-jump="${esc(r.id)}"><td><b>${esc(r.asset || r.market)}</b><div class="muted small">${esc(dayTxt(r) || "—")}</div></td><td>${esc(r.label)}</td><td>${esc(reading(r))} ${pills(r, esc)}</td><td class="num">${pctTxt(r.pct)}</td><td class="num">${pctTxt(r.pct_all)}</td><td class="mono" style="white-space:nowrap">${esc(dayTxt(r))}</td><td class="num">${r.move_since != null ? `${esc(r.px_lbl || '')} ${move(r, r.move_since)}` : '—'}</td></tr>`).join('')}
        </tbody></table></div>` : ''}
        <div class="toolbar" style="margin-top:16px"><h2 class="sec" style="margin:0">All series</h2>
          <div class="seg filterseg" id="posGrp">${GROUPS.map((g) => `<button data-g="${g}" class="${g === grp ? 'active' : ''}">${g}</button>`).join('')}</div>
          <div class="seg filterseg" id="posOnly"><button data-o="0" class="${only ? '' : 'active'}">all</button><button data-o="1" class="${only ? 'active' : ''}" title="extremes, records and divergences only">notable</button></div>
          <div class="seg filterseg" id="posSort"><button data-s="grp" class="${sort === 'grp' ? 'active' : ''}">by market</button><button data-s="ext" class="${sort === 'ext' ? 'active' : ''}" title="furthest from the 3-year median first">most extreme</button></div>
          <span class="muted small">${rows.length} series · ${Number.isFinite(age) ? `computed ${esc(new Date(board.asof).toLocaleString('en-GB', { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit', timeZone: 'Asia/Singapore' }))} SGT` : 'computation time unavailable'}</span>
          <button id="posRefresh" class="ghost small">Refresh</button></div>
        <div class="tablewrap"><table class="grid"><thead><tr>
          <th>Market</th><th>Series</th><th title="latest reading (for 'chg' series, its change over the window)">Latest</th><th title="change over 1 and 4 periods; flows show the cumulative flow over the window">Change</th>
          <th title="percentile in its own last 3 years; the hollow dot is where it was one window ago">3y pct</th><th title="z-score against the last 3 years">z</th><th title="percentile in its full history">History pct</th>
          <th title="the market over the same window, then since the reading's date">Price</th><th>Read</th></tr></thead>
          <tbody>${rows.map((r) => row(r, esc)).join('') || '<tr><td colspan="9" class="muted">No matching observations.</td></tr>'}</tbody></table></div>
        <h2 class="sec" style="margin-top:18px">Not covered</h2>
        <p class="note">No free source: ${(board.blank || []).map((b) => `${esc(b.market)} ${esc(b.measure)}${b.note ? ` (${esc(b.note)})` : ''}`).join('; ') || 'none'}.</p>
        <p class="note">Wanted from the market database: ${(board.wanted || []).map(esc).join('; ')}.</p>`;
      el.querySelectorAll('#posGrp button').forEach((b) => (b.onclick = () => { store('posgrp', b.dataset.g); draw(); }));
      el.querySelectorAll('#posOnly button').forEach((b) => (b.onclick = () => { store('posonly', b.dataset.o); draw(); }));
      el.querySelectorAll('#posSort button').forEach((b) => (b.onclick = () => { store('possort', b.dataset.s); draw(); }));
      el.querySelector('#posRefresh').onclick = () => { boardAt = 0; render(el, deps); };
      el.querySelectorAll('tr.click[data-jump]').forEach((tr) => (tr.tabIndex = 0, tr.onclick = () => {
        const id = `pos-${tr.dataset.jump}`; open.add(id);
        const r = all.find((x) => x.id === tr.dataset.jump);
        if (r && grp !== 'All' && r.grp !== grp) store('posgrp', 'All');
        if (r && only && !notable(r)) store('posonly', '0');
        draw();
        const target = el.querySelector(`tr[data-id="${CSS.escape(id)}"]`); if (target) target.scrollIntoView({ block: 'center' });
      }));
      el.querySelectorAll('tr.click[data-series]').forEach((tr) => (tr.tabIndex = 0, tr.onclick = () => { const id = tr.dataset.id; open.has(id) ? open.delete(id) : open.add(id); draw(); }));
      // Fill open detail rows, fetching each series' history once.
      rows.filter((r) => open.has(`pos-${r.id}`)).forEach(async (r) => {
        const cell = el.querySelector(`#pd-${r.id.replace(/[^A-Za-z0-9_]/g, '_')}`); if (!cell) return;
        if (r.mixed && !cut(r.market)) { cell.innerHTML = 'Chart unavailable. ' + esc(r.delay); return; }
        cell.innerHTML = detail(r, hist[r.id], esc);
        if (hist[r.id] || pending.has(r.id)) return;
        pending.add(r.id);
        let result;
        const receivedAt = Date.now(); // conservative lower bound, before the history request
        try { result = await rpc('dash_positioning_series', { p_series: r.id }); }
        catch { result = null; }
        pending.delete(r.id);
        if (!live()) return;
        hist[r.id] = result ? {...result, receivedAt} : { unavailable: true, receivedAt };
        // A gap can offset a duplicate week in the total count. Once the
        // matching detail confirms it, also withdraw the cached table signal.
        if (!r.mixed && isCftc(r) && result && (!result.id || result.id === r.id)) {
          const pts = points(result), last = pts.at(-1);
          if (last && last[0] === Date.parse(r.d) && last[1] === readingValue(r) &&
              (r.n3 == null || pts.length === num(r.n3)) && duplicateWeeks(pts)) {
            mixedHistory.add(r.id);
            draw();
            return;
          }
        }
        const again = el.querySelector(`#pd-${r.id.replace(/[^A-Za-z0-9_]/g, '_')}`); if (again && live()) again.innerHTML = detail(r, hist[r.id], esc);
      });
    };
    // The page is cheap to recompute but the data changes at most a few times a day.
    function display() {
      draw();
      let shown = clock(Date.now());
      stopClock = window.MacroDeskCftc?.watch?.(live, boardAt || Date.now(),
        () => { boardAt = 0; render(el, deps); },
        now => {
          const next = clock(now);
          if (next !== shown) { shown = next; draw(); }
        });
    }
    if (board && Date.now() - boardAt < 30 * 60 * 1000) return display();
    el.innerHTML = '<div class="muted">Loading…</div>';
    function failed(why) {
      problem = why + (board?.rows.length ? ' Showing the previous snapshot.' : ' No observations available.');
      if (!board) board = { rows: [] };
      boardAt = 0;
      display();
    }
    rpc('dash_positioning').then((d) => {
      if (!live()) return;
      if (!Array.isArray(d?.rows) || !d.rows.length) return failed('Empty refresh.');
      if (!Number.isFinite(Date.parse(d.asof)) || Date.parse(d.asof) > Date.now() + 60000)
        return failed('Unverified refresh timestamp.');
      if (Date.parse(d.asof) < Date.parse(board?.asof)) return failed('Older refresh.');
      if (board?.asof !== d.asof) mixedHistory.clear();
      board = d;
      boardAt = Date.now();
      hist = Object.create(null);
      problem = '';
      display();
    }, () => { if (live()) failed('Refresh failed.'); });
  }

  window.MacroDeskPositioning = { render };
})();
