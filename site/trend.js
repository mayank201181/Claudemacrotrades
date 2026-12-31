/* Macro Desk — Trend tab. Match the public TA summary to its TL1 release.
   The dated run selector still controls the independent stored TM1 board.
   app.js calls MacroDeskTrend.render(el, deps). */
(() => {
  function h4Expire(d) {
    // A 4-hour document the hourly job has not refreshed is not current (Codex P1 on #543). The job runs hourly
    // Sun-Fri UTC, so allow 3 hours on those days and up to 30 hours across the Saturday gap.
    if (!d || !d.assets) return d;
    const now = new Date(Date.now()), age = (now - Date.parse(d.generated_utc)) / 36e5;
    const max = now.getUTCDay() === 6 || (now.getUTCDay() === 0 && now.getUTCHours() < 23) ? 30 : 3;
    if (!(age >= 0 && age <= max)) d.expired = true;
    return d;
  }
  const CLASSES = ['fx', 'rates', 'commodities', 'equities'];
  const CLASS_NAME = { fx: 'FX', rates: 'Rates', commodities: 'Commodities', equities: 'Equities' };
  const STATES = ['STRONG_UP', 'UP', 'NEUTRAL', 'DOWN', 'STRONG_DOWN'];
  const STATE_NAME = { STRONG_UP: 'Strong up', UP: 'Up', NEUTRAL: 'Neutral', DOWN: 'Down', STRONG_DOWN: 'Strong down' };
  const cache = {}; let gen = 0, unsubscribe; const open = {};

  // Round half away from zero on the number's shortest decimal form, as the report does (2.675 → 2.68).
  const fnum = (x, dp) => {
    if (x == null || x === '' || !Number.isFinite(Number(x))) return 'NA';
    const v = Number(x);
    const [mant, ex] = String(Math.abs(v)).split('e');
    const [ip, fp = ''] = mant.split('.');
    let digits = ip + fp, point = ip.length + (ex ? Number(ex) : 0);
    if (point <= 0) { digits = '0'.repeat(1 - point) + digits; point = 1; }
    if (digits.length < point + dp + 1) digits += '0'.repeat(point + dp + 1 - digits.length);
    let kept = BigInt(digits.slice(0, point + dp));
    if (digits[point + dp] >= '5') kept += 1n;
    let s = kept.toString().padStart(dp + 1, '0');
    if (dp > 0) s = s.slice(0, s.length - dp) + '.' + s.slice(s.length - dp);
    return v < 0 && kept !== 0n ? '-' + s : s;
  };
  const sgn = (x, dp) => { const s = fnum(x, dp); return s !== 'NA' && Number(x) > 0 && /[1-9]/.test(s) ? '+' + s : s; };
  const sig = (x) => (x == null ? 'NA' : Number(x) > 0 ? '+1' : Number(x) < 0 ? '−1' : '0');
  const sgt = (ts) => (ts ? new Date(ts).toLocaleString('en-GB', { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit', timeZone: 'Asia/Singapore' }) + ' SGT' : '—');

  // Styles for this tab only (chips coloured by state; the palette follows the site's light/dark tokens).
  function injectStyle() {
    if (document.getElementById('trend-css')) return;
    const s = document.createElement('style');
    s.id = 'trend-css';
    s.textContent = `
      .tr-class { margin-bottom: 12px; }
      .tr-class h3 { margin: 0 0 8px; font-size: 14px; }
      .tr-row { display: grid; grid-template-columns: 96px 1fr; gap: 8px; align-items: start; padding: 5px 0; border-top: 1px solid var(--line); }
      .tr-row:first-of-type { border-top: none; }
      .tr-lbl { font-size: 11.5px; color: var(--muted); text-transform: uppercase; letter-spacing: .4px; padding-top: 6px; }
      .tr-chips { display: flex; flex-wrap: wrap; gap: 6px; }
      .tr-chip { display: grid; gap: 1px; text-align: left; padding: 5px 9px; border-radius: 8px; border: 1px solid var(--line); background: var(--panel-2); min-width: 116px; }
      .tr-chip b { font-size: 13px; } .tr-chip span { font-size: 11px; color: var(--muted); font-family: var(--mono); white-space: nowrap; }
      .tr-chip.on { outline: 2px solid var(--accent); outline-offset: 1px; }
      .st-STRONG_UP { background: color-mix(in srgb, var(--pos) 24%, var(--panel)); border-color: var(--pos); }
      .st-UP { background: color-mix(in srgb, var(--pos) 9%, var(--panel)); border-color: color-mix(in srgb, var(--pos) 55%, var(--line)); }
      .st-DOWN { background: color-mix(in srgb, var(--neg) 9%, var(--panel)); border-color: color-mix(in srgb, var(--neg) 55%, var(--line)); }
      .st-STRONG_DOWN { background: color-mix(in srgb, var(--neg) 24%, var(--panel)); border-color: var(--neg); }
      .tr-chip .susp { color: var(--warn); }
      .tr-none { color: var(--muted); font-size: 12px; padding-top: 6px; }
      .tr-detail { margin-top: 8px; padding: 10px 12px; border-radius: 8px; background: var(--panel-2); }
      .tr-sigs { font-family: var(--mono); font-size: 12px; }
      .tr-mark { color: var(--warn); font-weight: 600; }
      tr.tr-diff td { background: color-mix(in srgb, var(--warn) 10%, transparent); }
      pre.tr-report { white-space: pre-wrap; overflow-wrap:anywhere; font-size: 11.5px; line-height: 1.45; background: var(--panel-2); padding: 10px; border-radius: 8px; margin: 8px 0 0; }
      tr.tl-stale td { color: var(--muted); background:var(--panel-2); }
      .tl-tag { font-size: 12px; } .tl-fading { color: var(--neg); font-weight: 600; } .tl-pull { color: var(--warn); } .tl-run { color: var(--accent); }
      .tl-up { color: var(--pos); } .tl-dn { color: var(--neg); }
      table.tl-grid td.tl-stats { white-space: normal; min-width: 16rem; font-size: 11px; line-height: 1.35; color: var(--muted); } .tl-newdot { color: var(--warn); font-size: 10px; }
      .tl-rev { margin: 6px 0 0; padding-left: 20px; font-size: 12.5px; } .tl-rev li { margin: 2px 0; }
      .tl-seg { display: inline-flex; gap: 4px; flex-wrap: wrap; } .tl-seg .tl-on, th.tl-on { color: var(--accent); font-weight: 700; }
      table.tl-grid { font-size: 12px; } table.tl-grid td, table.tl-grid th { padding: 4px 5px; white-space: nowrap; }
      table.tl-grid td.tl-tag { white-space: normal; min-width: 0; } table.tl-grid { width: 100%; } th.tl-th { cursor: pointer; user-select: none; } td.tl-chg { font-weight: 600; white-space: nowrap; padding-left: 2px; padding-right: 2px; font-size: 12px; }
      @media (max-width: 640px) { .tr-row { grid-template-columns: 1fr; gap: 4px; } .tr-lbl { padding-top: 0; } .tr-chip { min-width: 0; flex: 1 1 128px; } }`;
    document.head.appendChild(s);
  }

  const statusPill = (s, esc) => `<span class="pill ${s === 'OK' ? 'open' : s === 'PARTIAL' || s === 'SUSPECT' ? 'missed' : 'void'}">${esc(s)}</span>`;
  const usable = (r) => r.status === 'OK' || r.status === 'SUSPECT';
  const rvUnit = (r) => (r.asset_class === 'rates' ? 'bp/yr' : '%');

  function chip(r, esc, on) {

    return `<button class="tr-chip st-${esc(r.state || 'NEUTRAL')}${on ? ' on' : ''}" data-a="${esc(r.asset_id)}" title="${esc(`${r.asset_id}: ${r.state || 'NA'} for ${r.state_age ?? 'NA'} sessions (from ${r.prev_state || 'NA'} at t-1); dist200 ${fnum(r.dist200_sig, 2)} sigma; rv20 percentile ${fnum(r.rv20_pct3y, 0)} of 3 years`)}">
      <b>${esc(r.asset_id)}${r.status === 'SUSPECT' ? ' <span class="susp" title="a move over 6 sigma, unverified">⚠</span>' : ''}</b>
      ${r.delay ? `<span class="susp">${esc(r.delay)}</span>` : ''}
      <span>${esc(r.last_date || 'Date unavailable')}</span>
      <span>${esc(r.prev_state || 'NA')} → ${esc(String(r.state_age ?? 'NA'))}d</span>
      <span>d200 ${esc(sgn(r.dist200_sig, 2))} · rv p${esc(fnum(r.rv20_pct3y, 0))}</span></button>`;
  }

  function detail(r, esc) {
    const kv = (k, v) => `<div>${esc(k)}</div><div>${v}</div>`;
    const px = (x) => esc(fnum(x, r.px_dp));
    const rates = r.asset_class === 'rates';
    const range = [r.level,r.high_52w,r.low_52w].every(x=>x!=null && Number.isFinite(Number(x))) &&
      Number(r.high_52w)!==Number(r.low_52w) ?
      100*(Number(r.level)-Number(r.low_52w))/(Number(r.high_52w)-Number(r.low_52w)) : null;
    return `<div class="tr-detail"><div class="kv">
      ${kv('Asset', `<b>${esc(r.asset_id)}</b> · ${esc(r.asset_class)} · ${statusPill(r.status, esc)}${r.bar_final === 'N' ? ' <span class="muted small">last bar not confirmed final</span>' : ''}`)}
      ${kv('Last bar', `${esc(r.last_date || 'NA')} · ${rates ? 'yield' : 'close'} ${px(r.level)}${rates ? '%' : ''} · ${esc(sgn(r.dist200_sig,2))}σ vs 200d${rates ? " in bond terms" : ""}`)}
      ${kv('State', `${esc(r.state || 'NA')} for ${esc(String(r.state_age ?? 'NA'))} sessions · t-1 ${esc(r.prev_state || 'NA')}`)}
      ${kv('Ensembles', `<span class="tr-sigs">all ${esc(sgn(r.all_ens, 2))} = mean(MA ${esc(sgn(r.ma_ens, 2))}, TS ${esc(sgn(r.ts_ens, 2))}, Donchian ${esc(sgn(r.don_ens, 2))})</span>`)}
      ${kv('MA', `<span class="tr-sigs">10/50 ${sig(r.ma_10_50)} · 20/100 ${sig(r.ma_20_100)} · 50/200 ${sig(r.ma_50_200)}</span>`)}
      ${kv('Momentum', `<span class="tr-sigs">21 ${sig(r.ts_21)} · 63 ${sig(r.ts_63)} · 126 ${sig(r.ts_126)} · 252 ${sig(r.ts_252)}</span>`)}
      ${kv('Donchian', `<span class="tr-sigs">20 ${sig(r.don_20)} · 55 ${sig(r.don_55)} · 120 ${sig(r.don_120)} · 250 ${sig(r.don_250)}</span>`)}
      ${kv('Stretch', `dist200 ${esc(sgn(r.dist200_sig, 2))} sigma <span class="muted small">(distance from the 200-session average in 21-session sigmas)</span>`)}
      ${kv('Realised vol', `rv20 ${esc(fnum(r.rv20, 1))} · rv60 ${esc(fnum(r.rv60, 1))} ${rvUnit(r)} · rv20 percentile ${esc(fnum(r.rv20_pct3y, 0))} of 3 years (${esc(sgn(r.rv20_pct_chg5d, 0))} in 5 sessions)`)}
      ${kv('Prior 52 weeks', `${pct(range,1)} of prior range · high ${px(r.high_52w)} · low ${px(r.low_52w)}${r.new_52w_high ? ' · <b>new high</b>' : ''}${r.new_52w_low ? ' · <b>new low</b>' : ''}${rates ? ' <span class="muted small">(in bond-price terms: the high is the lowest yield)</span>' : ''}`)}

    </div></div>`;
  }

  // An event's prev / value in the units of its type, as in the report.
  function evVal(e, r, which) {
    if (which === 'value' && e.value_date) return e.value_date;
    const x = e[which];
    switch (e.event_type) {
      case 'STATE_CHANGE': case 'STRETCH_UP': case 'STRETCH_DN': case 'STRETCH_END': case 'DATA_SUSPECT': return fnum(x, 2);
      case 'MA_CROSS': case 'TS_FLIP': case 'DON_FLIP': return x == null ? 'NA' : String(x);
      case 'NEW_52W_HIGH': case 'NEW_52W_LOW': return fnum(x, r ? r.px_dp : 2);
      case 'VOL_HIGH': case 'VOL_JUMP': return fnum(x, 0);
      default: return x == null ? 'NA' : String(x);
    }
  }

  // Trend labels TL1 (spec v1, 12 Dec 2026): scripts/trendlabels on the public branch trend-data, built by the
  // "Trend labels" GitHub job after the New York close. Shown above the TM1 board, with TM1's state beside each row.
  const TL_URL = 'https://raw.githubusercontent.com/mayank201181/Claudemacrotrades/trend-data/labels.json';
  const fetchLabels = () => (window.MacroDeskRead || fetch)(TL_URL, { cache: 'no-cache', credentials: 'omit' })
    .then((r) => (r.ok ? r.json() : Promise.reject(new Error(`labels.json ${r.status}`))));
  const TL_CLASS = [['all', 'All'], ['fx', 'FX'], ['rates', 'Rates'], ['commodities', 'Cmdty'], ['equities', 'Equity'], ['ratio', 'Ratio']];
  const tl = { sort: 'act', dir: -1, cls: 'all', win: 1, unrev: false, x4: 'any' };
  const H4_URL = 'https://raw.githubusercontent.com/mayank201181/Claudemacrotrades/technicals-h4-data/h4.json';
  // TL1-to-Technicals aliases for the same instruments, including front metals futures.
  const venues = {AS51:'ASX200', NKY:'N225', TWSE:'TAIEX', GOLD:'GOLD_FUT', SILVER:'SILVER_FUT',
    JGB10Y:'JP10Y', EUR10Y_AAA:'EU10Y', UST2Y:'US2Y', UST5Y:'US5Y', UST10Y:'US10Y', UST30Y:'US30Y'};
  const technicalId = r => r.technical_id || venues[r.asset] || r.asset;
  // Both legs in calculation order. A shared calendar alone cannot identify a tenor.
  const joint = {US_JP_2Y:['US2Y','JP2Y'], US_JP_10Y:['US10Y','JP10Y'], US_DE_10Y:['US10Y','DE10Y'],
    COPPER_GOLD:['COPPER',venues.GOLD], GOLD_SILVER:[venues.GOLD,venues.SILVER], NDX_SPX:['NDX','SPX'],
    HSI_SPX:['HSI','SPX'], KOSPI_SPX:['KOSPI','SPX'], SPX_UTEN:['SP500TR','UTEN_TR']};
  const calendars = ids => ids.map(id => id === 'JP2Y' ? 'JPY' : id === 'SP500TR' || id === 'UTEN_TR' ? 'SPX' : id);

  // The source counts lags at its cutoff. Keep that floor as time advances.
  const num = (x, d=0) => Number.isFinite(x) ? fnum(x,d) : '—';
  const isDay = s => /^\d{4}-\d\d-\d\d$/.test(s || '') && Number.isFinite(Date.parse(s));
  const nyClock = () => Object.fromEntries(new Intl.DateTimeFormat('en-CA', {
    timeZone:'America/New_York',hourCycle:'h23',hour:'2-digit',year:'numeric',month:'2-digit',day:'2-digit',
  }).formatToParts(Date.now()).map(p=>[p.type,p.value]));
  function liveLag(r) {
    const day = r.last_bar_date || r.last_date, floor = r.sessions_behind;
    if (!isDay(day) || !window.MacroDeskLag) return floor ?? null;
    const code = technicalId(r), markets = joint[r.asset] ? calendars(joint[r.asset]) : [code];
    let count = window.MacroDeskLag(day, ...markets);
    // The prior Singapore date can include an unfinished NY session.
    const clock = nyClock(), key = `${clock.year}-${clock.month}-${clock.day}`;
    const bell = code==='MOVE' ? 18 : /^(SPX|NDX|RTY|EWZ|CPER|TLT|GLD|USO|NDX_SPX|HSI_SPX|KOSPI_SPX|SPX_UTEN)$/.test(code) ? 16 :
      r.cls==='fx' || r.cls?.endsWith('_fx') || r.cls==='commodities' || r.roll_sensitive ||
      /^(DXY|VIX|VXN|OVX|COPPER_GOLD|GOLD_SILVER|US_.*|US\d+Y(?:\d+Y)?)$/.test(code) ? 17 : 0;
    if (Number(clock.hour)<bell && day<key) {
      const prior = new Date(Date.parse(key)-86400000).toISOString().slice(0,10);
      count -= window.MacroDeskLag(prior, ...markets) || 0;
    }
    return Math.max(count || 0, floor ?? 0, r.stale || r.status === 'stale' ? 1 : 0);
  }

  // Changes in the last n sessions from the row's daily history (p primary, s short, m momentum state -2..2).
  // Score: short flip 3, primary flip 2, momentum turned against the short trend 2, softening 1, back with trend 1;
  // +3 when the row now reads "Counter-trend move fading" and something changed in the window.
  function changesIn(r, n) {
    const h = r.history || [], out = [];
    let score = 0, upS = 0, dnS = 0;
    const add = (w, dir) => { score += w; if (dir > 0) upS += w; else if (dir < 0) dnS += w; };
    for (let k = Math.max(1, h.length - n); k < h.length; k++) {
      const a = h[k - 1], b = h[k], day = b.d || `${h.length - k} sessions ago`;
      if (b.s !== a.s) { add(3, b.s); out.push(`short ${b.s > 0 ? '▲' : '▼'} flip (${day})`); }
      if (b.p != null && a.p != null && b.p !== a.p) { add(2, b.p); out.push(`primary ${b.p > 0 ? '▲' : b.p < 0 ? '▼' : 'flat'} (${day})`); }
      if (b.m !== a.m) {
        const rel = b.m * b.s, was = a.m * a.s;
        if (rel === -2 && was !== -2) { add(2, -b.s); out.push(`momentum turned (${day})`); }
        else if (rel === -1 && was >= 0) { add(1, -b.s); out.push(`momentum softening (${day})`); }
        else if (rel > 0 && was < 0) { add(1, b.s); out.push(`momentum back with trend (${day})`); }
      }
    }
    const lp = (h[h.length - 1] || {}).p ?? (r.primary === 'Up' ? 1 : r.primary === 'Down' ? -1 : 0);
    if (score && r.read.startsWith('Counter-trend move fading')) add(3, lp);
    return { score, up: upS, dn: dnS, net: upS - dnS, out };
  }
  const shortRead = (t) => t.startsWith('Counter-trend move fading') ? 'Counter fading'
    : t.startsWith('Counter-trend move running (') ? 'Counter running, softening'
    : t.startsWith('Counter-trend') ? 'Counter running'
    : t.startsWith('Pullback') ? (t.includes('ranging') ? 'Pullback, ranging' : 'Pullback, trending') + (t.includes('noise') ? ' (Asia FX: noise)' : '')
    : t;
  const momShort = (m) => ({ 'Momentum up': 'With', 'Momentum down': 'With', 'Momentum softening': 'Softening', 'Momentum turned': 'Turned' }[m] || m.replace('Momentum ', ''));
  const READ_RANK = { 'Counter fading': 0, 'Counter running, softening': 1, 'Counter running': 2 };

  // Trend statistics, attention and reviewed marks (owner's ask, 15 Dec 2026, from his work Trend + Momentum screen).
  const REV_KEY = 'macrodesk.tl.reviewed';
  const reviewed = () => { try { return JSON.parse(localStorage.getItem(REV_KEY) || '{}'); } catch { return {}; } };
  const revSig = (r) => r.changes?.length ? r.last_date + '|' + r.changes.join(';') : '';
  function statsText(st) {
    if (!st) return '';
    const u = st.unit === 'bp' ? ' bp' : '%', f = (v) => (v > 0 ? '+' : '') + Number(v).toFixed(st.unit === 'bp' ? 1 : 2) + u;
    if (st.kind === 'counter') {
      const at = st.episodes ? `At this depth ${st.realigned}/${st.episodes} (${Math.round(100 * st.realigned / st.episodes)}%) realigned · ${st.flipped} flipped first` : 'No past episode this deep';
      const held = st.held_n ? ` · held 30 sessions ${st.held}/${st.held_n} (${Math.round(100 * st.held / st.held_n)}%)${st.held_pending ? ' · ' + st.held_pending + ' pending' : ''}` : '';
      return `Close vs MA20 ${f(st.close_vs_ma20)} · p${st.pct} · P95 ${f(st.p95)} · max ${f(st.max)} (${st.max_date}) · since ${st.since}<br>${at}${held}`;
    }
    return `${st.direction === 'up' ? 'Up' : 'Down'} gap MA5−MA35 ${f(st.gap)} · p${st.pct}${st.pct >= 90 ? ' stretch' : ''} · P90 ${f(st.p90)} · P95 ${f(st.p95)} ${st.max == null ? '' : ` · max ${f(st.max)} (${st.max_date})`} · n ${st.n}`;
  }

  function labelsHtml(lab) {
    if (!lab || lab.error) return `<h2 class="sec">Trend labels</h2><div class="card empty">Trend labels not loaded${lab?.error ? `: ${lab.error.replace(/[<>&]/g, '')}` : ''}.</div>`;
    return '<div id="tlBox"></div>';
  }

  function mountLabels(box, lab, byId, esc, loadH4) {
    if (!box || !lab || lab.error) return;
    const up = (x) => x > 0;
    const rows = lab.rows.map((raw) => {
      const lag = liveLag(raw);
      const r = {...raw, sessions_behind:lag, stale:raw.stale || lag > 0};
      const h = r.history || [], last = h[h.length - 1] || {};
      const c = [1, 2, 3].map((n) => changesIn(r, n));
      return { r, s: last.s ?? (r.short === 'Trend up' ? 1 : -1), p: last.p ?? (r.primary === 'Up' ? 1 : r.primary === 'Down' ? -1 : 0), c, read: shortRead(r.read), mom: momShort(r.momentum) };
    });
    const key = {
      asset: (x) => x.r.asset, short: (x) => x.s * 1000 + x.r.short_days, mom: (x) => ({ Turned: 0, Softening: 1, With: 2 }[x.mom] ?? 3),
      primary: (x) => x.p, read: (x) => READ_RANK[x.read] ?? (x.read.startsWith('Pullback') ? 3 : 4),
      chg: (x) => x.c[tl.win - 1].net, act: (x) => x.c[tl.win - 1].score,
      att: (x) => x.r.stats?.attention ?? -1, str: (x) => Math.abs(x.r.stats?.strength ?? 0),
    };
    const hasStats = rows.some((x) => x.r.stats);
    let h4;
    const h4of = x => {
      const a = h4?.assets?.[technicalId(x.r)];
      return a?.current && a.trend && !h4.expired ? a : null;
    };
    const market = id => [...box.querySelectorAll('.tl-name')].find(el => el.dataset.full === id);
    const draw = () => {
      const selected = box.querySelector('.at-target .tl-name')?.dataset.full;
      const liveH4 = !!h4 && !h4Expire(h4).expired;
      if (h4 !== undefined && !liveH4) tl.x4 = 'any';
      const seen = reviewed();
      const fresh = (x) => !x.r.stale && !!revSig(x.r) && seen[x.r.asset] !== revSig(x.r);
      const x4ok = (x) => {
        if (!liveH4 || tl.x4 === 'any') return true;
        const t = h4of(x)?.trend;
        if (!t || x.r.stale) return false;
        return tl.x4 === 'agree' ? t.s === x.s : t.s !== x.s;
      };
      const list = rows.filter((x) => (tl.cls === 'all' || x.r.cls === tl.cls) && (!tl.unrev || fresh(x)) && x4ok(x));
      const unrev = rows.filter(fresh).length;
      const k = key[tl.sort] || key.act;
      list.sort((a, b) => { const va = k(a), vb = k(b); return (va < vb ? -1 : va > vb ? 1 : 0) * tl.dir || b.c[tl.win - 1].score - a.c[tl.win - 1].score || a.r.asset.localeCompare(b.r.asset); });
      const pm = (c) => [c.up ? `<span class="tl-up">+${c.up}</span>` : '', c.dn ? `<span class="tl-dn">−${c.dn}</span>` : ''].filter(Boolean).join('/');
      const arr = (v) => !v ? 'Flat' : `<span class="${up(v) ? 'tl-up' : 'tl-dn'}">${up(v) ? '▲' : '▼'}</span>`;
      const th = (id, label, tip, cls = '') => `<th class="tl-th ${cls}${tl.sort === id ? ' tl-on' : ''}" data-k="${id}" title="${esc(tip)}">${label}${tl.sort === id ? (tl.dir < 0 ? ' ↓' : ' ↑') : ''}</th>`;
      const body = list.map((x) => {
        const r = x.r, t = byId[r.asset];
        const proxy = { WTI:'USO', BRENT:'BNO', NATGAS:'UNG', GOLD:'GLD', SILVER:'SLV', COPPER:'CPER' }[r.asset];
        const note = r.cls === 'rates' ? 'bond price direction, up means yield down' : proxy ? proxy+' ETF proxy' : 'stored quote';
        const tip = `${r.read}. Up = ${r.up_means}. Last bar ${r.last_date}${r.sessions_behind ? ` (${r.sessions_behind} session behind)` : ''}. ${r.source}. MA5−MA35 ${fnum(r.spread_atr, 2)} ATR (flip ±${r.band_atr}). TM1 ${t?.state || 'NA'} (${note}, ${t?.last_date || 'date unavailable'}).${x.c[2].out.length ? ' Last 3 sessions: ' + x.c[2].out.join('; ') : ''}`;
        const chg = x.c[tl.win - 1];
        const st = r.stats;
        const frame = h4of(x), t4 = frame?.trend;
        const when = frame?.last_bar_end_utc ? esc(frame.last_bar_end_utc.slice(0,16).replace('T',' ')) + ' UTC' : 'Bar time unavailable';
        const h4Cell = liveH4 ? `<td class="tl-hourly" title="${t4 ? esc('4-hour: ' + t4.momentum + ', short trend ' + t4.s_bars + ' bars, MA5−MA35 ' + t4.spread_atr + ' ATR' + (t4.flipped ? ', flipped on the last 4-hour bar' : '')) : 'no current 4-hour bar'}">${t4 ? arr(t4.s) + (t4.flipped ? '<b class="tl-newdot">•</b>' : '') + `<span class="muted"> ${esc(String(t4.s_bars))}b</span><small class="dr-clock"><time>${when}</time></small>` : '—'}</td>` : '';
        const statCells = hasStats ? `<td class="tl-stats small">${statsText(st)}</td><td class="num">${st ? esc(String(st.attention)) : '—'}</td><td class="num ${st?.strength > 0 ? 'tl-up' : st?.strength < 0 ? 'tl-dn' : ''}">${st ? esc(Number(st.strength).toFixed(2)) : '—'}</td>` : '';
        return `<tr class="${r.stale ? 'tl-stale' : ''}" title="${esc(tip)}"><td title="${esc(r.asset)}">${fresh(x) ? '<span class="tl-newdot" title="Changed, not yet reviewed">●</span> ' : ''}<b class="tl-name" data-full="${esc(r.asset)}" data-short="${esc(r.asset.replace(/_AAA$/, ''))}">${esc(r.asset.replace(/_AAA$/, ''))}</b>${r.sessions_behind ? '<span class="tr-mark">*</span>' : ''}
          <small class="dr-clock${r.stale?' warn':''}">${esc(r.last_date || 'No date')}${r.stale?' · '+num(r.sessions_behind)+' behind':''}</small></td>
          <td>${arr(x.p)}</td>
          <td>${arr(x.s)}<span class="muted"> ${esc(String(r.short_days))}d</span></td>
          <td class="${x.mom === 'Turned' ? 'tl-fading' : x.mom === 'Softening' ? 'tl-pull' : ''}">${esc(x.mom)}</td>
          <td class="tl-tag ${x.read === 'Counter fading' ? 'tl-fading' : x.read.startsWith('Pullback') ? 'tl-pull' : x.read.startsWith('Counter') ? 'tl-run' : ''}">${esc(x.read)}</td>
          <td class="num tl-chg">${pm(chg) || (chg.score ? 'Flat' : '')}</td>${h4Cell}${statCells}</tr>`;
      }).join('');
      // Notice board: top 20 by changes in the chosen window.
      const n = tl.win, changed = list.filter((x) => !x.r.stale && x.c[n - 1].score > 0);
      const top = changed.sort((a, b) => b.c[n - 1].score - a.c[n - 1].score || a.r.asset.localeCompare(b.r.asset)).slice(0, 20);
      const notice = top.map((x) => `<li class="${x.read === 'Counter fading' ? 'tl-fading' : ''}"><b>${esc(x.r.asset)}</b> ${pm(x.c[n - 1])} · ${esc(x.c[n - 1].out.join(', '))} → ${esc(x.read)}</li>`).join('')
        || `<li class="muted">Nothing changed in the last ${n} session${n > 1 ? 's' : ''}.</li>`;
      const rev = changed.length;
      box.innerHTML = `
        <h2 class="sec">TL1 · Trend labels</h2>
        <div class="card" style="margin-bottom:10px">
          <div class="row"><b>What to notice</b>
            <span class="tl-seg">${[1, 2, 3].map((w) => `<button class="ghost small${tl.win === w ? ' tl-on' : ''}" data-w="${w}">${w}d</button>`).join('')}</span>
            <span class="muted small">top 20 by fresh changes · computed ${esc(sgt(lab.generated_utc))} · ${rev} current markets changed</span></div>
          <ol class="tl-rev">${notice}</ol></div>
        <div class="tl-seg" style="margin:0 0 6px">${TL_CLASS.map(([c, nm]) => `<button class="ghost small${tl.cls === c ? ' tl-on' : ''}" data-c="${c}">${nm}</button>`).join('')}
          <button class="ghost small${tl.unrev ? ' tl-on' : ''}" data-unrev title="Latest session only, current rows with a TL1 reversal">Unreviewed changes (${unrev})</button>
          <button class="ghost small" data-markrev ${unrev ? '' : 'disabled'}>Mark all reviewed</button>
          ${liveH4 ? `<span class="muted small">Daily × 4H</span>${[['any','Any'],['agree','Agree'],['split','Disagree']].map(([k, n]) => `<button class="ghost small${tl.x4 === k ? ' tl-on' : ''}" data-x4="${k}">${n}</button>`).join('')}` : ''}</div>
        ${liveH4 ? `<p class="note">4H built ${esc(sgt(h4.generated_utc))} · compare short trends only where both frames are current.</p>` :
          h4 !== undefined ? `<p class="note warn" role="status">4H ${h4?.expired ? 'stale or invalid' : 'unavailable'}. Refresh to retry.</p>` : ''}
        <div class="tablewrap"><table class="grid tl-grid"><thead><tr>
          ${th('asset', 'Asset', 'sort by name')}${th('primary', '20/100', 'primary trend: MA20 vs MA100')}${th('short', '5/35', 'short trend: MA5 vs MA35 with ATR buffer; days in state')}
          ${th('mom', 'Mom', 'momentum vs the short trend: With, Softening (below MA5 band), Turned (beyond the prior 5-day low/high)')}${th('read', 'Read', 'read tag; hover a row for the full text')}
          <th class="tl-th tl-on" data-k="dx" title="${tl.win}-day window; tap: most active, then net up, then net down">Δ${tl.sort === 'act' ? 'Σ' : tl.dir < 0 ? '+' : '−'}</th>
          ${liveH4 ? '<th title="Short trend (MA5 vs MA35) on 4-hour bars, New York 17:00 grid; bars in state; • = flipped on the last 4-hour bar">4H</th>' : ''}
          ${hasStats ? `<th title="Counter-trend: close vs MA20 against the primary trend, its percentile, and what past episodes this deep did (short trend realigned first vs primary flipped first; realigned and held 30 sessions). Aligned: MA5−MA35 gap and its stretch percentile.">Trend statistics</th>${th('att', 'Attention', 'sorting score: 6 short flip, 5 momentum turned, 4 primary flip, 3/2 depth or stretch at p95/p90, 2 counter with realign rate ≥60% on 10+ episodes, + |MA5−MA35| ATR up to 3')}${th('str', 'Strength', 'MA5−MA35 spread in ATR, signed by the short trend')}` : ''}
        </tr></thead><tbody>${body}</tbody></table></div>
        ${hasStats ? '<p class="note">Aligned gaps are signed in the short trend’s direction. Counter-trend p ranks the signed deviation across bars. P95 and max measure adverse distances only. TL1 takes the upper middle ER60 observation for even samples.</p>' : ''}
        <p class="note">Tap a header to sort (again to reverse); the 1d/2d/3d buttons set the Δ window for both the list and the table. Rates are yields (▲ = yields up); USDxxx ▲ = USD up. 20/100 = primary trend (MA20 vs MA100); 5/35 = short trend (MA5 vs MA35), with days in state. Δ = what changed inside the window, split by direction (+up / −down): 5/35 flip 3, 20/100 flip 2, momentum turned 2, softening 1, back with trend 1, each toward the way it points; +3 toward the 20/100 direction if it now reads "counter fading". Flat means the primary trend turned neutral with no directional points. A blank means nothing changed. Tap Δ to sort by most active (Σ), net up (+), then net down (−). The "What to notice" list names each change. Dated rows marked * are behind the latest session. Hover or long-press a row for the full read, source and TM1 state. <a href="https://claude.ai/artifact/CLMHW2Z7NeV8gvwjax3wr3" target="_blank" rel="noopener">Spec</a>.</p>`;
      // Keep phone labels in step with the optional H4 and statistics columns.
      const headings = Array.from(box.querySelectorAll('.tl-grid th'), th => th.textContent.replace(/ [↑↓]$/, ''));
      box.querySelectorAll('.tl-grid tbody tr').forEach(tr => Array.from(tr.cells).forEach((td,i) => {
        if (i) td.dataset.field = headings[i];
      }));
      box.querySelectorAll('th.tl-th').forEach((e) => (e.tabIndex = 0, e.onclick = () => {
        const k2 = e.dataset.k;
        if (k2 === 'dx') { if (tl.sort === 'act') { tl.sort = 'chg'; tl.dir = -1; } else if (tl.sort === 'chg' && tl.dir < 0) tl.dir = 1; else { tl.sort = 'act'; tl.dir = -1; } return draw(); }
        if (tl.sort === k2) tl.dir = -tl.dir; else { tl.sort = k2; tl.dir = k2 === 'asset' || k2 === 'mom' || k2 === 'read' ? 1 : -1; }
        draw();
      }));
      box.querySelectorAll('b.tl-name').forEach((e) => { if (e.dataset.full !== e.dataset.short) { e.tabIndex = 0; e.setAttribute('role', 'button'); e.style.cursor = 'pointer'; e.onclick = () => { e.textContent = e.textContent === e.dataset.short ? e.dataset.full : e.dataset.short; }; } });
      box.querySelectorAll('[data-c]').forEach((e) => (e.onclick = () => { tl.cls = e.dataset.c; draw(); }));
      box.querySelectorAll('[data-w]').forEach((e) => (e.onclick = () => { tl.win = Number(e.dataset.w); draw(); }));
      box.querySelectorAll('[data-x4]').forEach((e) => (e.onclick = () => { tl.x4 = e.dataset.x4; draw(); }));
      const ur = box.querySelector('[data-unrev]'); if (ur) ur.onclick = () => { tl.unrev = !tl.unrev; draw(); };
      const mr = box.querySelector('[data-markrev]'); if (mr) mr.onclick = () => {
        const m = reviewed(); rows.filter(fresh).forEach((x) => { m[x.r.asset] = revSig(x.r); });
        try { localStorage.setItem(REV_KEY, JSON.stringify(m)); } catch {}
        tl.unrev = false; draw();
      };
      if (selected) window.MacroDeskAttention.reveal(market(selected)?.closest('tr'));
    };
    draw();
    loadH4().then(d => {
      if (!box.isConnected) return;
      h4 = d?.assets ? h4Expire(d) : null;
      draw();
      if (h4 && !h4.expired) {
        const timer = window.setInterval(() => {
          if (!box.isConnected) window.clearInterval(timer);
          else if (h4Expire(h4).expired) { window.clearInterval(timer); draw(); }
        }, 60000);
      }
    });
    return row => {
      if (!market(row.id)) {
        Object.assign(tl,{cls:'all',unrev:false,x4:'any'});
        draw();
      }
      window.MacroDeskAttention.reveal(market(row.id)?.closest('tr'));
    };
  }


  const names = { all:'All', g10_fx:'G10 FX', asia_fx:'Asia FX', em_fx:'EM FX', rates:'Rates',
    equities:'Indices', commodities:'Commodities', ratio:'Ratios', volatility:'Vol', other:'Other' };
  const views = { read:'Desk read', frames:'Daily vs weekly', breadth:'Breadth', strength:'FX strength', divergence:'Divergence' };
  const ui = { view:'read', group:'all', search:'', order:'score', desc:true, more:false, frames:'all' };
  const readFile = name => (window.MacroDeskRead || fetch)(TL_URL.replace('labels.json',name),{cache:'no-cache',credentials:'omit'})
    .then(r=>{ if (!r.ok) throw Error(name); return r.json(); });
  const signed = (x,d=1) => Number.isFinite(x) ? sgn(x,d) : '—';
  const rank = x => Number.isFinite(x) ? 'p'+num(x) : '—';
  const pct = (x,d=0) => Number.isFinite(x) ? num(x,d)+'%' : '—';
  const arrow = x => x === 1 ? '<b class="pos">↑</b>' : x === -1 ? '<b class="neg">↓</b>' : x===0 ? '•' : '—';
  const deltaText = x => [x.atr == null ? '' : signed(x.atr,2)+' ATR',
    x.pct == null ? '' : signed(x.pct,2)+'%'].filter(Boolean).join(' / ') || '—';
  const measure = (heading,value,extra='') => `<div><span>${heading}</span><strong>${value}</strong><small>${extra}</small></div>`;
  function dateLine(r, lag = r.sessions_behind) {
    const day = isDay(r.last_bar_date) ? r.last_bar_date : '';
    const state = lag > 0 ? `${num(lag)} behind` : r.status === 'partial' ? 'Partial' : lag === 0 ? 'Current' : 'Lag unknown';
    return `<small class="dr-clock${!day || lag !== 0 || r.status === 'partial' ? ' warn' : ''}">${day ? day+' · '+state : 'Unavailable'}</small>`;
  }
  function readable(s, lab) {
    return s?.schema === 1 && Number.isFinite(Date.parse(s.as_of)) && s.as_of === lab?.generated_utc &&
      Array.isArray(s.rows) && s.rows.length > 0 && s.n_rows === s.rows.length &&
      new Set(s.rows.map(x=>x.asset)).size === s.n_rows && s.rows.every(r => /^[A-Z0-9_]+$/.test(r.asset) &&
        Object.hasOwn(names, r.cls) && r.as_of === s.as_of && (r.last_bar_date == null ? r.status === 'unavailable' :
          isDay(r.last_bar_date) && r.last_bar_date <= s.as_of.slice(0,10) &&
          Number.isInteger(r.sessions_behind) && r.sessions_behind >= 0));
  }
  function breadthHtml(doc, esc) {
    const labels = {primary_up:'Primary up', short_up:'Short up', turned_week:'Turned this week'};
    const html = Object.entries(doc.breadth || {}).map(([k,r])=>`<section class="dr-group">
      <h4>${esc(names[k] || k)} <span>${num(r.n_fresh)} / ${num(r.n_members)} covered${r.partial?' · partial':''}</span></h4>
      ${dateLine(r,liveLag({...r,cls:k}))}
      <div class="dr-metrics">${Object.entries(labels).map(([key,label])=>{
        const x = r[key] || {};
        return measure(label, `${pct(x.share_pct,1)} · ${rank(x.pct5y)}`,
          `n ${num(x.n)} · ${num(x.n5y)} prior<br>1w ${signed(x.delta_1w_pp)} pp (${num(x.n_1w)})<br>1m ${signed(x.delta_1m_pp)} pp (${num(x.n_1m)})`);
      }).join('')}</div></section>`).join('');
    return html?'<p>Participation · changes over 5 and 20 sessions in percentage points · prior 5y rank. n counts eligible members.</p>'+html:'<p>Breadth unavailable.</p>';
  }
  function strengthHtml(doc, esc) {
    const html = Object.entries(doc.strength || {}).map(([ccy,r])=>`<section class="dr-group">
      <h4>${esc(ccy)} <span>${num(r.n_pairs)} peers${r.partial?' · partial':''}</span></h4>
      ${dateLine(r,liveLag({...r,cls:'fx'}))}<div class="dr-metrics">${[5,20,60].map(w=>{
        const v=r.windows?.[w]||{};
        return measure(w+' sessions', `${signed(v.log_pct,2)}% · z ${signed(v.z2y,2)}`,
          `Ahead of ${pct(v.stronger_pct)}<br>${num(v.n)} peers · ${num(v.n2y)} prior`);
      }).join('')}</div></section>`).join('');
    return html?'<p>Equal-weight log return vs available crosses · z vs prior 2 years. Positive means stronger. Each window shows the share of peers outperformed.</p>'+html:'<p>Strength unavailable.</p>';
  }
  function gapHtml(d, esc, full = false) {
    if (!d || !['ok','partial'].includes(d.status)) return `<span class="muted">Residual unavailable · ${esc((d?.status || 'outside coverage').replaceAll('_',' '))}</span>`;
    return `<div class="dr-metrics dr-two">${['1d','5d'].map(w=>{
      const x=d[w];
      if (!x) return measure(w,'Unavailable');
      const parts = Object.entries(x.contributions_pct || {}).map(([key,v])=>
        `${esc(key)} ${signed(v,2)} pp (${esc(x.driver_dates?.[key] || '—')})`);
      return measure(`${w} actual vs implied`, `${signed(x.actual_pct,2)}% vs ${signed(x.implied_pct,2)}%`,
        `<b class="${x.flag?'warn':''}">${signed(x.residual_atr,2)} ATR · z ${signed(x.z,2)}${x.flag?' · flagged':''}</b> · n ${num(x.n)}`+
        (full?`<br>${esc(x.beta_source)} through ${esc(x.fit_to)}<br>${parts.join(' · ')}`:''));
    }).join('')}</div>`;
  }
  function ladderHtml(f,esc) {
    if (!f) return '';
    const models = list=>list.map(x=>esc(x.toUpperCase().replace('_','/'))).join(' + ');
    const rows = side=>(f[side] || []).map(m=>`<li>${models(m.models)} · ${deltaText(m)} · ${num(m.count)} here, ${num(m.cumulative)} through</li>`).join('');
    const slow=f.tsmom_12_1;
    return `<details><summary>Flip ladder · public price proxy</summary>
      <p>Crosses require a move beyond the boundary. Actual CTA holdings and flows are unknown. Yield percentages are relative changes in yield.</p>
      ${['up','down'].map(side=>`<b>${side==='up'?'Higher':'Lower'} close</b><ul>${rows(side)||'<li>No measured reversal</li>'}</ul>`).join('')}
      ${f.roll_through.map(v=>`<p>${models([v.model])} reverses on an unchanged next close. ${v.cancel_in_domain?'Cancellation at '+deltaText(v):'Cancellation outside the positive range.'}</p>`).join('')}
      ${slow?`<p>12–1 momentum ${arrow(slow.sign)} · next ${arrow(slow.next_sign)}. The next close enters in ${num(slow.applies_in)} sessions at a boundary ${deltaText(slow)} away.</p>`:''}</details>`;
  }
  function contextHtml(data,r,esc,manifest) {
    const a=data.rows?.find(x=>x.asset===r.asset), pool=data.pools?.[a?.pool_key];
    if (data.as_of!==r.as_of || data.as_of!==manifest.as_of || !data.definitions_sha256 ||
        data.definitions_sha256!==manifest.definitions_sha256 || !a || a.last_bar_date!==r.last_bar_date || !pool ||
        pool.last_bar_date!==a.last_bar_date || data.min_dates!==40) throw Error('Mixed release');
    const table=(row,label)=>{
      if (row.cells?.length!==12 || row.as_of!==data.as_of) throw Error('Grid unavailable');
      return `<h4>${label} · ${esc(row.last_bar_date)}</h4><div class="dr-grid">${row.cells.map(c=>{
        const current=a.short===c.short && a.tercile===c.tercile;
        const range=(v,d=2)=>v.map(x=>num(x,d)).join(' to ');
        return `<div class="dr-cell${current?' dr-current':''}">
          <b>${c.short===1?'Up':'Down'} · ${esc(c.tercile)} · ${num(c.horizon)} sessions</b>
          <small>n ${num(c.n)} dates · ${num(c.n_moves)} moves</small>
          ${c.n<40||c.status!=='ok'?'<strong>too few</strong>':
          `<strong>Median ${signed(c.median_atr,2)} ATR</strong>Middle 50% ${range([c.p25_atr,c.p75_atr])}
          <br>90% CI ${range(c.median_ci90_atr)}<br>Hit ${pct(c.hit_pct,1)} · 90% CI ${range(c.hit_ci90_pct,1)}%`}
          <small>CONTEXT ONLY · A58/C01 found no tradable edge</small></div>`;
      }).join('')}</div>`;
    };
    return `<p>Short state × MA20 extension tercile. Signed moves in starting ATR20. A hit follows the short state. Non-overlapping dates, 90% block bootstrap intervals. The current cells are outlined.</p>`+
      table(a,esc(r.asset))+table(pool,esc(names[r.cls])+' pool');
  }

  function cotLabel(day, late) {
    const f = window.MacroDeskCftc?.freshness?.(day, new Date(Date.now()));
    if (f?.exp && day && day < f.exp) return 'delayed · expected ' + f.exp;
    if (late) return 'delayed';
    return day && f?.exp === day && f.state === 'ok' ? '' : 'report date unverified';
  }
  function updateCot(el) {
    for (const node of el.querySelectorAll('[data-tr-cot]')) {
      const value = cotLabel(node.dataset.trCot, node.dataset.late === '1');
      if (node.textContent !== value) node.textContent = value;
    }
  }
  function deskDetails(r, doc, esc) {
    const c=r.confluence, a=r.agreement, cot=r.cftc, peer=r.laggard, y=r.range52;
    const scan = peer && Number.isFinite(Date.parse(peer.as_of)) ? esc(sgt(peer.as_of)) : 'time unverified';
    const ratio=doc.ratios?.[r.asset];
    const notes=[r.bar_note, r.roll_sensitive && 'Unadjusted front contract. Rolls affect comparisons.',
      r.history_warning && 'History includes a flagged source anomaly.', ratio?.up_means, ratio?.source].filter(Boolean);
    const exts=['20','100','200'].map(n=>{
      const x=r.extension?.[n];
      return measure('MA'+n, `${x?.atr!=null ? signed(x.atr,2)+' ATR · ' : ''}${rank(x?.pct)}`, `${num(x?.n)} prior sessions`);
    });
    const age=r.ages||{};
    const time=a ? `Daily ${arrow(a.daily)} · weekly ${arrow(a.weekly)} ${esc(a.weekly_date||'—')} · monthly ${arrow(a.monthly)} ${esc(a.monthly_date||'—')} · sum ${signed(a.score,0)} / 3` : '';
    const chart = window.MacroDeskTechnicals?.chartButton?.({id:r.asset},esc,true) || '';
    return `<header class="dr-chart-head"><h4>${esc(r.asset)}</h4>${chart}<span role="status"></span></header>
      <p><strong>${esc(r.line)}</strong></p>
      ${notes.length?`<p class="warn">${notes.map(x=>esc(x)).join(' · ')}</p>`:''}
      <p>${esc(r.read?shortRead(r.read):'No read')} · read age ${num(age.read?.days)}d · ${rank(age.read?.pct)} vs ${num(age.read?.n)} prior spells</p>
      <p>${esc(({tl1:'TL1',technicals:'Technicals',technicals_then_tl1:'Technicals + TL1',ratio:'Ratio'})[r.origin]||'No history')} · ${num(r.bars)} bars · ${esc(sgt(r.as_of))}</p>
      <div class="dr-metrics">${['primary','short','momentum'].map(k=>{
        const t=age[k];
        return measure(esc(r[k]||'—'),t?`${t.left_censored?'≥':''}${num(t.days)}d · ${rank(t.pct)}`:'—', `${num(t?.n)} past spells`);
      }).join('')}${exts.join('')}
      ${measure('RSI 14',rank(r.rsi14?.pct),num(r.rsi14?.n)+' prior')}
      ${measure('RV 20',rank(r.rv20?.pct),num(r.rv20?.n)+' prior')}
      ${measure('52w range',pct(y?.pct,1),y?`High ${num(y.days_high)}d · low ${num(y.days_low)}d`:'—')}</div>
      <p>${time}</p>
      ${c?`<p>Technicals ${esc(c.last_bar_date)} · ${c.matched?'aligned':'<b class="warn">separate or stale bar</b>'}
        · net ${signed(c.net,0)}/5 · 1d ${signed(c.change_1,0)} · 5d ${signed(c.change_5,0)} · new ${esc(c.new.join(', ')||'none')}</p>`:''}
      ${cot?`<p>CFTC ${esc(cot.contract)} · ${cot.group==='mm'?'managed money':'leveraged'} · ${esc(cot.report_date)}
        <b class="warn" data-tr-cot="${esc(cot.report_date||'')}" data-late="${cot.late?1:0}">${esc(cotLabel(cot.report_date,cot.late))}</b> · quote z ${signed(cot.quote_z3y,2)} vs contract z ${signed(cot.net_z3y,2)} · up to 156 weekly reports, gaps can extend the window</p>`:''}
      ${peer?`<p>Peers ${esc(peer.horizon)} · ${esc(peer.flag||'inside band')} · quote z ${signed(peer.quote_z,2)} · ${esc(peer.last_bar_date)} ${peer.matched?'':'· unmatched'}
        <br>Laggards scan ${scan} · later scans can revise the same date${r.asset.endsWith('USD')?' · sign reversed from USD strength':''}</p>`:''}
      ${r.divergence?`<details><summary>Driver contributions and dates</summary>${gapHtml(r.divergence,esc,true)}</details>`:''}
      ${ladderHtml(r.flips,esc)}
      ${doc.context && r.bars ? '<details data-context><summary>State context · A58/C01 found no tradable edge</summary><div></div></details>' : ''}`;
  }
  function stripHtml(r,doc,esc) {
    const e=r.extension?.['20'],t=r.ages?.short,f=r.flips,b=doc.breadth?.[r.cls],d=r.divergence;
    const top=`<div class="dr-asset"><b>${esc(r.asset)}${r.bar_note?' <span class="warn">~</span>':''}</b>${dateLine(r,r.lag)}</div>`;
    const pill=(k,v)=>`<span><span class="dr-key">${k} </span>${v}</span>`;
    const up=r.primary==='Flat'?0:r.primary==='Up'?1:r.primary==='Down'?-1:null;
    const q=f?.nearest_up,p=f?.nearest_down;
    const turn=r.momentum?momShort(r.momentum):'—';
    const breadth=b?.last_bar_date===r.last_bar_date && b.sessions_behind===0?b.short_up:null;
    const z=w=>d?.[w]?.z==null?'—':signed(d[w].z,1)+(d[w].flag?'!':'');
    const main=`${top}
      <div class="dr-state">${pill('20/100',arrow(up))} ${pill('5/35',arrow(r.agreement?.daily)+' '+(t?num(t.days)+'d':''))}
        <small class="${turn==='Turned'?'warn':''}">${esc(turn)} · ${esc(r.read?shortRead(r.read):'—')}</small></div>
      <div>${pill(r.asset==='VIX'?'VIX':'MA20',`<b>${rank(r.asset==='VIX'?doc.ratios?.VIX?.close_pct_5y:e?.pct)}</b>`)}${e?.atr!=null?'<small>'+signed(e.atr)+' ATR</small>':''}</div>
      <div>${pill('Flips',`${signed(q?.atr)} / ${signed(p?.atr)}`)}<small><span class="dr-desktop">higher / lower ATR</span><span class="dr-mobile">↑ / ↓ ATR</span></small></div>
      <div>${pill('Short ↑',pct(breadth?.share_pct))}${breadth?`<small>${rank(breadth.pct5y)} · n ${num(breadth.n)}</small>`:''}</div>
      <div class="${d?.flag?'warn':''}">${pill('z',z('1d')+' / '+z('5d'))}<small>1d / 5d</small></div>`;
    const gap=ui.view==='divergence';
    return `<details class="dr-row${r.lag===0 && r.status==='fresh'?'':' dr-delayed'}" data-desk-asset="${esc(r.asset)}">
      <summary class="${gap?'dr-gap':''}">${gap?top+gapHtml(d,esc):main}</summary>
      <div class="dr-expand"></div></details>`;
  }
  // Trend grid (owner's layout, 18 Dec 2026): one sortable row per market. Column 1 = market coloured by the
  // 20/100 trend with the 5/35 arrow and days; column 2 = the raw momentum ladder (amber when it opposes 5/35).
  const MOM = {2:'⇈',1:'↑',0:'•','-1':'↓','-2':'⇊'};
  const GRID_LEGEND = 'Market colour = 20/100 trend; small arrow = 5/35 trend and its days. Mom: ↑/↓ close above/below MA5, ⇈/⇊ also broke the prior 5-day high/low, amber = against the 5/35. Gaps in ATR20 with their percentile vs own history (size, either sign). Revert % = past counter moves this deep that realigned with the 20/100 (n episodes). Flips: how far price must move, and hold for 5 sessions (5/35) or 20 sessions (20/100), to flip that trend; "now" = holding here flips it. Grey rows are behind the latest session. Tap a header to sort, a row for details. Rates are yields.';
  const GRID_COLS = [
    ['asset','Market','Ticker coloured by the 20/100 trend (MA20 vs MA100); small arrow = 5/35 trend (MA5 vs MA35) and days in it'],
    ['mom','Mom','Last close vs MA5 (↑ above, ↓ below); doubled when it also broke the prior 5-day high (⇈) or low (⇊). Amber = against the 5/35 arrow'],
    ['score','Score','Attention score: 6 short flip, 5 momentum turned, 4 long flip, 3/2 stretch at p95/p90, 2 high revert rate on 10+ episodes, + |MA5−MA35| ATR up to 3'],
    ['g20','20/100|ATR','MA20 − MA100 in ATR20 (sorted by size, either sign)'],
    ['g20p','20/100|pctl','Percentile of today’s |MA20 − MA100| gap vs this market’s own history (up to 5 years)'],
    ['g5','5/35|ATR','MA5 − MA35 in ATR20 (sorted by size, either sign)'],
    ['g5p','5/35|pctl','Percentile of today’s |MA5 − MA35| gap vs own history'],
    ['rev','Revert|% (n)','Counter-trend rows only: share of past counter moves at least this deep where the 5/35 realigned with the 20/100 before the 20/100 flipped; n = episodes'],
    ['f5','Flip|5/35','Move that flips the 5/35 trend (with its ATR band) if price holds there for 5 sessions, in ATR20 (today) and % (bp for yields). "now" = holding today\'s close flips it'],
    ['f20','Flip|20/100','Move that flips the 20/100 trend if price holds there for 20 sessions, in ATR20 (today) and % (bp for yields). "now" = holding today\'s close flips it'],
  ];
  const gridKey = {
    asset:r=>r.asset, mom:r=>r.grid?.mom, score:r=>r.grid?.score,
    g20:r=>abs(r.grid?.gaps?.['20_100']?.atr), g20p:r=>r.grid?.gaps?.['20_100']?.pct,
    g5:r=>abs(r.grid?.gaps?.['5_35']?.atr), g5p:r=>r.grid?.gaps?.['5_35']?.pct,
    rev:r=>r.grid?.revert?.pct, f5:r=>abs(r.grid?.flips?.['5_35']?.atr), f20:r=>abs(r.grid?.flips?.['20_100']?.atr),
  };
  function abs(x) { return Number.isFinite(x) ? Math.abs(x) : null; }
  const sideOf = r => r.primary==='Up'?1:r.primary==='Down'?-1:0;
  const shortOf = r => r.short==='Trend up'?1:r.short==='Trend down'?-1:0;
  function gridRow(r, esc, live) {
    const g=r.grid||{}, p=sideOf(r), s=shortOf(r), mom=g.mom, days=r.ages?.short?.days;
    const cls=x=>x>0?'pos':x<0?'neg':'';
    const gap=k=>{const x=g.gaps?.[k];return [`<td class="num ${cls(x?.atr)}">${signed(x?.atr,1)}</td>`,
      `<td class="num${x?.pct>=90?' tg-hot':''}">${rank(x?.pct)}</td>`];};
    const flip=k=>{
      const f=g.flips?.[k];
      if (!f) return '<td class="num">—</td>';
      const unit=f.bp!=null?signed(f.bp,0)+' bp':f.pct!=null?signed(f.pct,2)+'%':'';
      return `<td class="num ${cls(f.to)}">${f.to>0?'↑':'↓'} ${f.now?'now':num(Math.abs(f.atr),1)}<small>${f.now?'':esc(unit)}</small></td>`;
    };
    const against = mom && s && Math.sign(mom)===-s;
    const rv=g.revert;
    const name=`<b class="${cls(p)}">${esc(r.asset)}</b>${r.bar_note?'<span class="warn">~</span>':''}`+
      (s?` <span class="tg-s ${cls(s)}">${s>0?'↑':'↓'}${days!=null?num(days)+'d':''}</span>`:'');
    return `<tr class="tg-row${live?'':' tg-stale'}" data-desk-asset="${esc(r.asset)}" tabindex="0" title="${esc(r.line||'')}">
      <td class="tg-c1">${name}${live?'':`<small class="warn">${esc(r.last_bar_date||'no bar')} · ${r.lag>0?num(r.lag)+' behind':esc(r.status)}</small>`}</td>
      <td class="tg-c2 ${against?'tg-amber':cls(mom)}">${mom==null?'—':MOM[mom]}</td>
      <td class="num"><b>${g.score!=null?num(g.score,1):'—'}</b></td>
      ${gap('20_100').join('')}${gap('5_35').join('')}
      <td class="num">${rv?.pct!=null?pct(rv.pct)+` <small>(${num(rv.n)})</small>`:rv?`— <small>(0)</small>`:'—'}</td>
      ${flip('5_35')}${flip('20_100')}</tr>`;
  }
  function gridHtml(list, esc, active) {
    const head=GRID_COLS.map(([k,label,tip],i)=>`<th class="tl-th${i<2?' tg-c'+(i+1):''}${ui.order===k?' tl-on':''}" data-gk="${k}" title="${esc(tip)}">${label.split('|').join('<br>')}${ui.order===k?(label.includes('|')?' ':'<br>')+(ui.desc?'↓':'↑'):''}</th>`).join('');
    return `<div class="tg-wrap"><table class="grid tg"><thead><tr>${head}</tr></thead><tbody>${
      list.map(r=>gridRow(r,esc,active(r))).join('')||'<tr><td colspan="10">No matching markets in this view.</td></tr>'}</tbody></table></div>`;
  }
  // Daily against weekly (owner's ask, 31 Dec 2026). The same TL1 rules on daily and weekly bars, from two_frames.py.
  const READS = {
    with:['Turned with weekly','Daily momentum turned in the last 3 sessions to the side of the weekly trend'],
    against:['Turned against weekly','Daily momentum turned in the last 3 sessions away from the weekly trend'],
    both:['Weekly fading too','Daily and weekly momentum are both against the weekly trend'],
    pullback:['Pullback, weekly holds','Daily momentum is against the weekly trend, weekly momentum still with it'],
    lagging:['Daily back, weekly not yet','Daily momentum is with the weekly trend, weekly momentum still against it'],
    agree:['All agree','Daily momentum, weekly trend and weekly momentum are on one side'],
  };
  const FRAME_FILTERS = {all:'All', with:'Turned with weekly', against:'Turned against weekly', weekly:'Weekly turning this week',
    both:'Weekly fading too', pullback:'Pullback, weekly holds', lagging:'Daily back, weekly not yet', agree:'All agree'};
  const READ_ORDER = Object.keys(READS);
  const framesOk = r => !!r.frames2?.read;
  const frameMatch = (r,k) => k==='all' || framesOk(r) && (k==='weekly' ? r.frames2.week_turning : r.frames2.read===k);
  const FRAME_COLS = [
    ['asset','Market','Quote or yield. Rates are yields, so up = yield up'],
    ['fread','Read','What the daily is doing against the weekly'],
    ['fdm','Daily|momentum','Side of daily momentum and sessions since it turned'],
    ['fdt','Daily|5/35','Side of the daily 5/35 trend and its days'],
    ['fwm','Weekly|momentum','Side of weekly momentum with the running week included, and weeks since it turned. Amber = it turned in the latest week, and while that week runs it can still flip back'],
    ['fwt','Weekly|5/35','Side of the weekly 5/35 trend and its weeks'],
  ];
  const frameKey = {
    fread:r=>framesOk(r)?-READ_ORDER.indexOf(r.frames2.read)-(r.frames2.daily.mom_n||0)/1000:null,
    fdm:r=>framesOk(r)?-r.frames2.daily.mom_n:null, fdt:r=>framesOk(r)?-r.frames2.daily.trend_n:null,
    fwm:r=>framesOk(r)?-r.frames2.now.mom_n:null, fwt:r=>framesOk(r)?-r.frames2.now.trend_n:null,
  };
  const FRAMES_LEGEND = 'Momentum turns when the close breaks the prior 5-bar high or low, or moves clearly to the other side of the 5-bar average. Same rule on daily and weekly bars. With or against means the weekly 5/35 trend, not weekly momentum. The weekly includes the running week. d = sessions, w = weeks since the turn, + = older than the history, ~ = a session is missing in the last five weeks. Tested on 53 markets since 2000 (study C62): the weekly trend gave the same answer as the daily 25/175 average on 98% of turns and paid no better. A map, not a signal.';
  function framesRow(r, esc, live) {
    const f=r.frames2, side=x=>x>0?'pos':x<0?'neg':'';
    const cell=(v,n,turned,unit,amber,tip='')=>`<td class="num ${amber?'tg-amber':side(v)}"${tip?` title="${esc(tip)}"`:''}>${v>0?'↑':v<0?'↓':'—'} ${n==null?'':num(n)+(turned?'':'+')+unit}</td>`;
    const ok=framesOk(r);
    return `<tr class="tg-row${live?'':' tg-stale'}" data-desk-asset="${esc(r.asset)}" tabindex="0">
      <td class="tg-c1"><b class="${ok?side(f.now.trend):''}">${esc(r.asset)}</b>${f?.missing?`<span class="warn" title="${num(f.missing)} sessions missing in the last five weeks">~</span>`:''}${live?'':`<small class="warn">${esc(r.last_bar_date||'no bar')} · ${r.lag>0?num(r.lag)+' behind':esc(r.status)}</small>`}</td>
      ${ok?`<td class="tf-read"><b class="${side(f.daily.mom)}">${READS[f.read][0]}</b></td>
      ${cell(f.daily.mom,f.daily.mom_n,f.daily.mom_turned,'d')}${cell(f.daily.trend,f.daily.trend_n,f.daily.trend_turned,'d')}
      ${cell(f.now.mom,f.now.mom_n,f.now.mom_turned,'w',f.week_turning,f.week_turning?(f.now.complete?'Turned this week':'Turning in the running week, so it can still flip back'):'')}
      ${cell(f.now.trend,f.now.trend_n,f.now.trend_turned,'w')}`:'<td colspan="5" class="muted">No reading: the weekly history is short</td>'}</tr>`;
  }
  function framesHtml(list, esc, active, counts) {
    const chips=Object.entries(FRAME_FILTERS).map(([k,v])=>`<button data-frames="${k}" aria-pressed="${ui.frames===k}"${READS[k]?` title="${esc(READS[k][1])}"`:''}>${v} <span class="muted">${num(counts[k])}</span></button>`).join('');
    const head=FRAME_COLS.map(([k,label,tip],i)=>`<th class="tl-th${i?'':' tg-c1'}${ui.order===k?' tl-on':''}" data-gk="${k}" title="${esc(tip)}">${label.split('|').join('<br>')}${ui.order===k?' '+(ui.desc?'↓':'↑'):''}</th>`).join('');
    return `<div class="dr-groups tf-chips" role="group" aria-label="Daily against weekly">${chips}</div><p class="dr-guide">${FRAMES_LEGEND}</p>
      <div class="tg-wrap"><table class="grid tg tf"><thead><tr>${head}</tr></thead><tbody>${
      list.map(r=>framesRow(r,esc,active(r))).join('')||'<tr><td colspan="6">No matching markets in this view.</td></tr>'}</tbody></table></div>`;
  }
  function gridStyle() {
    if (document.getElementById('tg-css')) return;
    const s=document.createElement('style'); s.id='tg-css';
    s.textContent=`
      .tg-wrap { overflow-x:auto; -webkit-overflow-scrolling:touch; margin-top:6px; }
      table.tg { font-size:12.5px; border-collapse:separate; border-spacing:0; width:100%; }
      table.tg th, table.tg td { padding:4px 5px; white-space:nowrap; border-bottom:1px solid var(--line); background:var(--panel); }
      table.tg th { font-size:11px; line-height:1.25; vertical-align:bottom; text-align:center; cursor:pointer; user-select:none; position:sticky; top:0; z-index:2; }
      table.tg td small { display:block; font-size:10.5px; color:var(--muted); }
      table.tg .tg-c1 { position:sticky; left:0; z-index:1; width:108px; min-width:108px; max-width:108px; white-space:normal; overflow-wrap:anywhere; }
      table.tg .tg-c2 { position:sticky; left:108px; z-index:1; min-width:36px; text-align:center; font-size:15px; font-weight:700; border-right:1px solid var(--line); }
      table.tg th.tg-c1, table.tg th.tg-c2 { z-index:3; font-size:11px; font-weight:600; }
      table.tg td.num { text-align:right; }
      table.tg .tg-s { font-size:11px; font-weight:600; }
      table.tg td.tg-amber { color:var(--warn); background:color-mix(in srgb, var(--warn) 16%, var(--panel)); }
      table.tg .tg-hot { color:var(--warn); font-weight:700; }
      table.tg tr.tg-row { cursor:pointer; }
      table.tg tr.tg-stale td { color:var(--muted); background:var(--panel-2, var(--panel)); }
      table.tg tr.tg-stale td b, table.tg tr.tg-stale td .tg-s { color:var(--muted); }
      table.tg tr.tg-open td { background:var(--accent-soft); }
      table.tf td.tf-read { white-space:normal; min-width:120px; }
      .tf-chips { flex-wrap:wrap; margin-top:6px; }
      table.tg td.tg-detail { white-space:normal; padding:8px 10px; background:var(--panel-2, var(--panel)); }
      table.tg td.tg-detail > div { position:sticky; left:8px; max-width:min(92vw, 900px); }`;
    document.head.appendChild(s);
  }

  function mountDesk(box,data,esc) {
    if (!box) return;
    const doc=data.summary;
    if (!readable(doc,data.labels)) {
      box.innerHTML='<p role="status" class="note">Desk read unavailable for this release. Refresh for matching labels and comparisons.</p>';
      return;
    }
    const rows=doc.rows.map(r=>({...r,lag:liveLag(r)})), index=new Map(rows.map(r=>[r.asset,r]));
    const active=r=>r?.status==='fresh' && r.lag===0;
    const events=(doc.changes||[]).filter(e=>e.as_of===doc.as_of && e.sessions_behind===0 &&
      (e.asset?active(index.get(e.asset)) && index.get(e.asset).last_bar_date===e.last_bar_date:liveLag(e)===0));
    const eventRank=new Map(events.slice().reverse().map(e=>[e.asset,e.rank]));
    const sizes=rows.filter(active).length, missing=rows.filter(r=>!r.last_bar_date).length;
    const blocked=Object.entries(doc.ratios||{}).filter(([,r])=>!r.last_bar_date).map(([id,r])=>id.replaceAll("_"," ")+" · "+r.status.replaceAll("_"," "));
    const notice=[...(doc.missing_inputs||[]).map(x=>x+' unavailable'),...blocked];
    const eventHtml=()=>events.slice(0,ui.more?events.length:4).map(e=>
      `<li><b>${esc(e.asset||names[e.cls])}</b><span>${esc(e.line)}</span><time title="${esc(sgt(e.as_of))}">${esc(e.last_bar_date.slice(5))}</time></li>`).join('') ||
      '<li class="muted">No eligible new changes in this release.</li>';
    const greatest=(values,cmp)=>{const xs=values.filter(Number.isFinite).map(x=>Math.abs(x));return xs.length?cmp(...xs):null;};
    const orders={
      change:['Changes first',r=>eventRank.has(r.asset)?-eventRank.get(r.asset):null],
      asset:['Market',r=>r.asset],ext:['MA20 percentile',r=>r.extension?.['20']?.pct],
      age:['Age percentile',r=>r.ages?.short?.pct], near:['Nearest flip',r=>greatest([r.flips?.nearest_up?.atr,r.flips?.nearest_down?.atr],Math.min)],
      net:['Net / 5',r=>r.confluence?.matched?r.confluence.net:null],
      residual:['Residual |z|',r=>greatest(['1d','5d'].map(w=>r.divergence?.[w]?.z),Math.max)],
      mtf:['Agreement',r=>r.agreement?.score],lag:['Sessions behind',r=>r.lag],
      ...Object.fromEntries(FRAME_COLS.filter(([k])=>k!=='asset').map(([k,label])=>[k,['D/W '+label.replace('|',' '),frameKey[k]]])),
      ...Object.fromEntries(GRID_COLS.filter(([k])=>k!=='asset').map(([k,label])=>[k,[label.replace('|',' '),gridKey[k]]])),
    };
    gridStyle();
    const showEvents=()=>{
      box.querySelector('ol').innerHTML=eventHtml();
      const b=box.querySelector('[data-more]');
      if (b) b.textContent=ui.more?'Show four':'All '+events.length;
    };
    box.innerHTML=`<section class="dr-events">
      <header><h3>What changed today</h3>${events.length>4?'<button class="small" data-more></button>':''}</header>
      <div class="muted">${esc(sgt(doc.as_of))} · ${sizes}/${rows.length} current · ${rows.length-sizes-missing} delayed or partial · ${missing} missing</div>
      <ol></ol>${notice.length?`<div class="warn">${esc(notice.join(' · '))}</div>`:''}</section>
      <nav class="dr-nav" aria-label="Comparison views">${Object.entries(views).map(([k,v])=>`<button data-view="${k}">${v}</button>`).join('')}</nav>
      <div class="dr-controls"><div class="dr-groups" aria-label="Market class">${Object.entries(names).filter(([k])=>k==='all'||rows.some(r=>r.cls===k))
        .map(([k,v])=>`<button data-class="${k}">${v}</button>`).join('')}</div>
      <div class="dr-tools"><input type="search" aria-label="Find a market" placeholder="Find a market" maxlength="32">
        <select aria-label="Sort market rows">${Object.entries(orders).map(([k,v])=>`<option value="${k}">${v[0]}</option>`).join('')}</select>
        <button data-dir aria-label="Reverse sort"></button><span class="muted" aria-live="polite"></span>
      </div></div><div class="dr-results"></div>`;
    showEvents();
    const more=box.querySelector('[data-more]');
    if (more) more.onclick=()=>{ui.more=!ui.more;showEvents();};
    const pane=box.querySelector('.dr-results'),search=box.querySelector('input');
    const sort=box.querySelector('select'),reverse=box.querySelector('[data-dir]');
    search.value=ui.search;
    let context;
    function draw() {
      const grouped=['read','frames','divergence'].includes(ui.view);
      box.querySelector('.dr-controls').hidden=!grouped;
      box.querySelectorAll('[data-view]').forEach(b=>b.setAttribute('aria-pressed',b.dataset.view===ui.view));
      box.querySelectorAll('[data-class]').forEach(b=>b.setAttribute('aria-pressed',b.dataset.class===ui.group));
      if (!grouped) {
        pane.innerHTML=ui.view==='breadth'?breadthHtml(doc,esc):strengthHtml(doc,esc);
        return;
      }
      const list=rows.filter(r=>(ui.group==='all'||r.cls===ui.group)&&r.asset.includes(ui.search.trim().toUpperCase())&&
        (ui.view!=='divergence'||r.divergence));
      const counts=Object.fromEntries(Object.keys(FRAME_FILTERS).map(k=>[k,list.filter(r=>active(r)&&frameMatch(r,k)).length]));
      if (ui.view==='frames') list.splice(0,list.length,...list.filter(r=>frameMatch(r,ui.frames)));
      const key=orders[ui.order][1];
      list.sort((a,b)=>{
        const x=key(a),y=key(b);
        return (ui.order!=='lag'&&ui.order!=='asset'?Number(active(b))-Number(active(a)):0)||
          Number(x==null)-Number(y==null)||(x<y?-1:x>y?1:0)*(ui.desc?-1:1)||a.asset.localeCompare(b.asset);
      });
      sort.value=ui.order;
      reverse.textContent=ui.desc?'↓':'↑';
      box.querySelector('.dr-tools span').textContent=list.length+' / '+rows.length;
      const legend=ui.view==='read'?'↑ = quote or yield up. Flips are price proxies. Actual CTA positions are unknown. ~ marks a bar note. Tap a row for details.':
        'Actual vs implied · signed residual in ATR. A flag requires more than 2σ vs prior residuals. The fit ends before the measured move.';
      if (ui.view==='read' || ui.view==='frames') {
        pane.innerHTML=ui.view==='frames'?framesHtml(list,esc,active,counts):`<p class="dr-guide">${GRID_LEGEND}</p>`+gridHtml(list,esc,active);
        pane.querySelectorAll('[data-frames]').forEach(b=>b.onclick=()=>{ui.frames=b.dataset.frames;draw();});
        pane.querySelectorAll('th[data-gk]').forEach(th=>{ th.tabIndex=0; th.onclick=()=>{
          const k=th.dataset.gk;
          if (ui.order===k) ui.desc=!ui.desc; else { ui.order=k; ui.desc=k!=='asset'; }
          draw();
        }; });
        return;
      }
      pane.innerHTML=`<p class="dr-guide">${legend}</p>`+(list.map(r=>stripHtml(r,doc,esc)).join('')||'<p>No matching markets in this view.</p>');
    }
    // The grid needs no Technicals fetch. Prepare the public index only on
    // expansion and keep the private reads behind the second tap.
    let snapshot;
    function bindChart(card, row) {
      const trigger = card.querySelector('[data-chart]');
      if (!trigger) return;
      const tech = window.MacroDeskTechnicals, message = card.querySelector('.dr-chart-head span');
      const unavailable = reason => {
        trigger.disabled = true;
        trigger.title = message.textContent = reason;
      };
      async function prepare() {
        snapshot ||= tech.chartIndex().catch(() => { snapshot = null; return null; });
        const release = await snapshot;
        if (!trigger.isConnected) return;
        if (!release) {
          message.textContent = 'Chart index unavailable. Tap Chart to retry.';
          return;
        }
        message.textContent = '';
        const find = id => release.assets.find(a => a.id === id);
        const ids = joint[row.asset];
        let asset = find(technicalId(row));
        if (ids) {
          const legs = ids.map(id => find(id) || {id});
          // The Japanese two-year tenor is held only by signed-in History.
          const missing = legs.filter(a => !a.daily && !(a.id === 'JP2Y' && !window.MacroDeskChartData?.shared?.()));
          if (missing.length) return unavailable('Missing leg: ' + missing.map(a => a.id).join(', '));
          const spread = row.asset.startsWith('US_');
          asset = {id:row.asset, name:ids.join(spread ? ' − ' : ' / '), legs, spread,
            group:spread ? 'Rates' : 'Ratio', calendars:calendars(ids)};
        }
        if (!asset?.daily && !ids) return unavailable('No Technicals bars for ' + technicalId(row));
        return {release, asset};
      }
      prepare();
      trigger.onclick = async () => {
        const target = await prepare();
        if (!target) return;
        if (!trigger.isConnected || trigger.disabled) return;
        const {release, asset} = target;
        window.MacroDeskCharts.open(asset, {...tech.chartOptions(release,asset,card),
          trigger, frame:'D', unavailable});
      };
    }

    // Tap a grid row to open the full statistics below it.
    function toggleRow(tr) {
      const next=tr.nextElementSibling;
      if (next?.classList.contains('tg-more')) { next.remove(); tr.classList.remove('tg-open'); return; }
      const row=index.get(tr.dataset.deskAsset);
      const more=document.createElement('tr'); more.className='tg-more';
      more.innerHTML=`<td class="tg-detail" colspan="${tr.cells.length}"><div class="dr-expand">${deskDetails(row,doc,esc)}</div></td>`;
      tr.after(more); tr.classList.add('tg-open');
      bindChart(more, row);
    }
    pane.addEventListener('click',e=>{
      const tr=e.target.closest('tr.tg-row');
      if (tr && !e.target.closest('a,button,summary')) toggleRow(tr);
    });
    pane.addEventListener('keydown',e=>{
      const tr=e.target.closest?.('tr.tg-row');
      if (tr && (e.key==='Enter'||e.key===' ')) { e.preventDefault(); toggleRow(tr); }
    });
    pane.addEventListener('toggle',async e=>{
      const el=e.target;
      if (!el.open) return;
      if (el.matches('[data-desk-asset]')) {
        const detail=el.querySelector('.dr-expand');
        if (!detail.innerHTML) {
          const row=index.get(el.dataset.deskAsset);
          detail.innerHTML=deskDetails(row,doc,esc);
          bindChart(detail,row);
        } else updateCot(detail);
      } else if (el.matches('[data-context]')) {
        const host=el.closest('[data-desk-asset]')||el.closest('tr.tg-more')?.previousElementSibling;
        const root=el.querySelector('div'),row=index.get(host.dataset.deskAsset);
        root.textContent='Loading context…';
        try {
          context ||= readFile('ta_context.json');
          root.innerHTML=contextHtml(await context,row,esc,doc.context);
        } catch {
          context=null;
          root.textContent='No matching state context. Refresh to retry.';
        }
      }
    },true);
    box.querySelectorAll('[data-class]').forEach(b=>b.onclick=()=>{ui.group=b.dataset.class;draw();});
    box.querySelectorAll('[data-view]').forEach(b=>b.onclick=()=>{
      ui.view=b.dataset.view;
      if(ui.view==='divergence'){ui.order='residual';ui.desc=true;}
      if(ui.view==='frames'){ui.order='fread';ui.desc=true;}
      if(ui.view==='read'&&frameKey[ui.order]){ui.order='score';ui.desc=true;}
      draw();
    });
    search.oninput=()=>{ui.search=search.value;draw();};
    sort.onchange=()=>{ui.order=sort.value;ui.desc=!['asset','near'].includes(ui.order);draw();};
    reverse.onclick=()=>{ui.desc=!ui.desc;draw();};
    draw();
  }


  function render(el, deps) {
    // deps: rpc(fn, args), esc(s), store(k, v), active() — true while this tab is still showing.
    const { rpc, esc, store, active } = deps;
    injectStyle();
    unsubscribe?.();
    const refreshAge = () => {
      if (live() && !want && !document.hidden) ratesTick?.();
      const built = cache.latest?.at || 0;
      if (live() && !want) updateCot(el);
      if (live() && !want && !document.hidden && (Date.now()-built > 300000 ||
          Math.floor(Date.now()/3600000) !== Math.floor(built/3600000))) {
        delete cache.latest;
        render(el,deps);
      }
    };
    document.addEventListener?.('visibilitychange',refreshAge);
    let reportTimer, policy, policyAt, ratesTick, rateVersion = 0;
    const lastDue = () => {
      const due = new Date(Date.now() - 30 * 60000);
      while (due.getUTCDay() < 2) due.setUTCDate(due.getUTCDate() - 1);
      return due.toISOString().slice(0, 10);
    };
    unsubscribe = () => {
      document.removeEventListener?.('visibilitychange',refreshAge);
      window.clearTimeout?.(reportTimer);
    };
    const my = ++gen;
    const live = () => gen === my && active();
    const want = store('trenddate') || ''; // '' = the latest run
    const attention = !want && window.MacroDeskAttention?.create('trend',live,'Trend');
    // The summary's late flag is fixed at build time. An already expanded
    // detail can cross the Wednesday or Friday release before the next build.
    function reportTick() {
      if (!live()) return;
      updateCot(el);
      ratesTick?.();
      reportTimer = window.setTimeout(reportTick, 60000 - Date.now() % 60000);
    }
    if (!want && (window.MacroDeskCftc?.freshness || window.MacroDeskFXCarry) && window.setTimeout) reportTick();
    // Memoize only for this render. Refresh must also fetch a new H4 release.
    let h4Request;
    const loadH4 = () => h4Request ||= (window.MacroDeskRead || fetch)(H4_URL, {cache:'no-cache', credentials:'omit'})
      .then(r => r.ok ? r.json() : null).catch(() => null);
    const draw = (d) => {
      if (!live()) return;
      const run = d.run, states = (d.states || []).map(r => ({
        ...r, delay: run?.fetch_errors?.['_lag_' + r.asset_id],
      })), events = d.events || [], barriers = d.barriers || [];
      const toolbar = `<div class="toolbar dr-bar"><h2 class="sec" style="margin:0">Trend</h2>
        <input type="date" id="trDate" aria-label="Stored TM1 run date" value="${esc(want || run?.run_date || '')}" style="font:inherit;padding:4px 8px;border:1px solid var(--line);border-radius:6px;background:var(--panel);color:var(--ink)">
        <button id="trLatest" class="ghost small"${want ? '' : ' disabled'}>Latest</button>
        <button id="trRefresh" class="ghost small">Refresh</button></div>`;
      const scanner = want ? '<p class="note">Stored TM1 run. Select Latest for the desk read.</p>' :
        '<div data-attention></div><section class="dr" id="trendDesk"></section>' + labelsHtml(d.labels);
      const mount = byId => {
        if (want) return;
        try {
          mountDesk(el.querySelector('#trendDesk'),d,esc);
        } catch {
          const desk=el.querySelector('#trendDesk');
          if (desk) desk.textContent='Could not validate this desk read. Refresh for a matching release.';
        }
        const jump = mountLabels(el.querySelector('#tlBox'),d.labels,byId,esc,loadH4);
        if (!jump || !attention) return;
        const market = row => d.labels.rows.find(r => r.asset === row.id && r.last_date === row.obs_date);
        attention(el.querySelector('[data-attention]'), [{
          built:d.labels.generated_utc, day:d.labels.run_date,
          match:market, lag:row => liveLag(market(row)) ?? true,
        }], jump);
      };
      if (!run) {
        el.innerHTML = toolbar + scanner + `<div class="card empty">${d.tmError ? "Stored TM1 board unavailable." : want ? `No run stored for ${esc(want)}.` : 'No Trend Monitor run stored yet. The dash-trend job runs at 08:30 SGT, Tuesday to Saturday.'}</div>`;
        mount({});
        return wire(d);
      }
      const byId = Object.fromEntries(states.map((r) => [r.asset_id, r]));
      const nUsable = states.filter(usable).length;
      const errs = Object.entries(run.fetch_errors || {});
      const asOf = CLASSES.map((c) => `${CLASS_NAME[c]} ${esc(run.as_of?.[c] || 'NA')}`).join(' · ');
      const stat = (k, v, s) => `<div class="stat"><div class="k">${k}</div><div class="v">${v}</div><div class="s">${s}</div></div>`;
      // The latest usable run survives a failed attempt. Flag missed 08:30 SGT Tue–Sat runs.
      const expected = lastDue();
      const missed = !want && (!run.run_date || run.run_date < expected);
      const stale = states.filter((r) => r.status === 'STALE' || r.delay), susp = states.filter((r) => r.status === 'SUSPECT' || r.status === 'REJECTED');

      const board = CLASSES.map((c) => {
        const rows = states.filter((r) => r.asset_class === c);
        const ok = rows.filter(usable), bad = rows.filter((r) => !usable(r));
        const sel = open[c] && ok.find((r) => r.asset_id === open[c]);
        return `<div class="card tr-class"><h3>${CLASS_NAME[c]} <span class="muted small">as of ${esc(run.as_of?.[c] || 'NA')}</span></h3>
          ${STATES.map((s) => {
            const xs = ok.filter((r) => r.state === s);
            return `<div class="tr-row"><div class="tr-lbl">${STATE_NAME[s]}</div><div class="tr-chips">${xs.map((r) => chip(r, esc, sel && sel.asset_id === r.asset_id)).join('') || '<span class="tr-none">–</span>'}</div></div>`;
          }).join('')}
          ${bad.length ? `<div class="note">Not usable: ${bad.map((r) => `${esc(r.asset_id)} (${esc(r.status)}${r.delay ? ', ' + esc(r.delay) : ''}${r.last_date ? `, last ${esc(r.last_date)}` : ''})`).join(', ')}.</div>` : ''}
          ${sel ? detail(sel, esc) : ''}</div>`;
      }).join('');

      const evRows = events.map((e) => {
        const r = byId[e.asset_id];
        return `<tr><td><b>${esc(e.asset_id)}</b></td><td>${esc(e.event_type)}${e.detail ? `<div class="muted small">${esc(e.detail)}</div>` : ''}</td>
          <td class="num">${esc(evVal(e, r, 'prev'))} → ${esc(evVal(e, r, 'value'))}</td>
          <td>${r?.state ? `<span class="pill closed">${esc(r.state)}</span> <span class="muted small">age ${esc(String(r.state_age ?? 'NA'))}</span>` : '<span class="muted">NA</span>'}</td>
          <td class="num hide-sm">${esc(sgn(r?.dist200_sig, 2))}</td><td class="num hide-sm">${esc(fnum(r?.rv20_pct3y, 0))}</td>
          <td>${r ? statusPill(r.status, esc) : ''}</td></tr>`;
      }).join('');

      const fx = window.MacroDeskFXCarry, fxRows = [];
      const cell = (b, dp) => {
        if (!b) return '<td class="num">—</td>';
        const adj = Number(b.vol_mult) !== 1;
        const t = `barrier ${fnum(b.barrier, dp)} (${b.side} ${fnum(b.k, 1)} sigma over 21 sessions); touch probability ${fnum(b.p_model, 3)} on rv60, ${fnum(b.p_adj, 3)} with vol_mult ${fnum(b.vol_mult, 2)}${b.lookup_hit === 'Y' ? '' : ' (no lookup line)'}`;
        return `<td class="num" title="${esc(t)}"><div>${esc(fnum(b.barrier, dp))}${adj ? ` <span class="tr-mark">×${esc(fnum(b.vol_mult, 2))}</span>` : ''}</div>
          <div class="small"><span title="Zero log drift" class="muted">${esc(fnum(b.fair_per100, 1))}</span> → <b data-tr-prob>—</b><div class="muted" data-tr-delta></div></div></td>`;
      };
      const rowsOf = (bars, dpOf, ref, errors) => [...new Set(bars.map((b) => b.pair))].map((p) => {
        const bs = bars.filter((b) => b.pair === p), dp = dpOf[p] ?? 4, b0 = bs[0];
        const f = (side, k) => bs.find((b) => b.side === side && Number(b.k) === k);
        const legs = [f('up', 1), f('up', 2), f('down', 1), f('down', 2)].filter(Boolean);
        const idx = fxRows.push({p, b0, legs, state:ref[p], delay:errors?.['_lag_' + p],
          fallback:/17:00 New York close failed|Yahoo daily bars used/i.test(errors?.[p])}) - 1;
        return `<tr data-tr-row="${idx}"><td><b>${esc(p)}</b><div class="muted small">${esc(b0.last_date || '')}</div></td><td class="num">${esc(fnum(b0.spot, dp))}<div class="muted small">${sgn(ref[p]?.dist200_sig,2)}σ vs MA200</div></td><td class="num">${esc(fnum(b0.rv60, 1))}<div class="muted small">vs ${fnum(ref[p]?.rv20,1)} 20d</div></td>
          <td class="num"><div data-tr-drift class="small muted">${want ? 'Archived' : 'Loading…'}</div></td>
          ${cell(f('up', 1), dp)}${cell(f('up', 2), dp)}${cell(f('down', 1), dp)}${cell(f('down', 2), dp)}</tr>`;
      }).join('');
      const barHead = '<thead><tr><th>Pair</th><th class="num">Spot</th><th class="num" title="60-session realised vol, % a year">rv60</th><th class="num" title="Terms less base policy rate, bp per year">Fwd drift</th><th class="num">UP 1σ</th><th class="num">UP 2σ</th><th class="num">DN 1σ</th><th class="num">DN 2σ</th></tr></thead>';
      const barRows = rowsOf(barriers, Object.fromEntries(states.map((r) => [r.asset_id, r.px_dp])), byId, run.fetch_errors);

      // Leave the stored board usable while optional public rates arrive. A late
      // response can update only its own connected nodes and generation.
      const paintRates = async (row, version) => {
        const {p, b0, legs, state, delay, fallback} = fxRows[row.dataset.trRow];
        const d = b0.last_date;
        let q;
        if (!fx) q = {reason:'policy unavailable'};
        else if (fallback) q = {reason:'NY close unavailable · daily fallback'};
        else if (run.run_date < lastDue() || !isDay(run.run_date) || !(Date.parse(run.run_utc) <= Date.now()) ||
            !isDay(d) || d >= run.run_date || state?.asset_class !== 'fx' || state.status !== 'OK' || delay ||
            state.bar_final !== 'Y' || d !== state.last_date || state.level !== b0.spot || state.rv60 !== b0.rv60 ||
            liveLag({asset:p, cls:'fx', last_date:d}) > 0)
          q = {reason:'stale or unverified spot'};
        else {
          try { q = await (await (policy ||= fx.open()))(p, d); }
          catch { q = {reason:'policy unavailable'}; }
        }
        if (!live() || version !== rateVersion || !row.isConnected) return;
        const host = row.querySelector('[data-tr-drift]');
        host.textContent = q.reason || `${sgn(q.drift_bp, 1)} bp`;
        if (!q.reason) {
          const [a,b] = q.rate_dates;
          host.title = `${p.slice(0,3)} ${a} · ${p.slice(3)} ${b} · vs ${q.comparison_date} · Countries ${q.source_utc}`;
          host.innerHTML += `<div>1w ${sgn(q.drift_bp-q.prior_drift_bp, 1)} bp</div><div>${a}${a===b ? '' : '<br>' + b}</div>`;
        } else host.removeAttribute('title');
        row.querySelectorAll('[data-tr-prob]').forEach((v,i) => {
          const b = legs[i], cmp = b.spot === b0.spot && b.rv60 === b0.rv60 && fx?.compare(b, q);
          v.textContent = cmp ? fnum(100 * cmp.p_carry, 1) : '—';
          v.title = cmp ? 'With policy drift' : (q.reason || 'Barrier inputs do not reconcile');
          v.nextElementSibling.textContent = cmp ? `1w ${sgn(cmp.change_1w_pp, 2)} pp` : '';
        });
      };

      // TM1.1 shadow (FX at the 17:00 New York close), shown beside TM1 until a switch is decided.
      const sh = d.shadow;
      let shadowHtml = '';
      if (sh && Array.isArray(sh.states)) {
        const sById = Object.fromEntries(sh.states.map((r) => [r.asset_id, r]));
        const fxRows = states.filter((r) => r.asset_class === 'fx');
        const agree = fxRows.filter((r) => sById[r.asset_id] && sById[r.asset_id].state === r.state).length;
        const cmpRows = fxRows.map((r) => {
          const s = sById[r.asset_id], dp = r.px_dp ?? 4;
          const diff = s && s.state !== r.state;
          const bp = s && Number(r.level) > 0 && Number(s.level) > 0 ? 1e4 * Math.log(Number(s.level) / Number(r.level)) : null;
          const st = (x) => (x?.state ? `${esc(STATE_NAME[x.state] || x.state)} <span class="muted small">${esc(String(x.state_age ?? 'NA'))}</span>` : '<span class="muted">NA</span>');
          return `<tr${diff ? ' class="tr-diff"' : ''}><td><b>${esc(r.asset_id)}</b>${diff ? ' <span class="tr-mark" title="TM1 and TM1.1 states differ">≠</span>' : ''}</td>
            <td>${st(r)}</td><td class="num">${esc(fnum(r.level, dp))}<div class="muted small">${esc(r.last_date || 'NA')}</div></td>
            <td>${st(s)}</td><td class="num">${esc(fnum(s?.level, dp))}<div class="muted small">${esc(s?.last_date || 'NA')}${s && s.status !== 'OK' ? ` · ${esc(s.status)}` : ''}</div></td>
            <td class="num">${esc(sgn(bp, 0))}</td></tr>`;
        }).join('');
        const shEvents = (sh.events || []).map((e) => `<li><b>${esc(e.asset_id)}</b> ${esc(e.event_type)}${e.detail ? ` ${esc(e.detail)}` : ''} ${esc(evVal(e, sById[e.asset_id], 'prev'))} → ${esc(evVal(e, sById[e.asset_id], 'value'))}</li>`).join('');
        const shErrs = Object.entries(sh.fetch_errors || {});
        shadowHtml = `
        <h2 class="sec" style="margin-top:16px">FX at the 5pm New York close <span style="text-transform:none;letter-spacing:0">(${esc(sh.params_version)} shadow)</span></h2>
        <p class="note" style="margin:0 0 8px">Same rules and parameters as ${esc(run.params_version)}, but each FX close is the 17:00 New York price, built from hourly bars, so at the morning run the spot is a few hours old instead of about a day. It runs beside ${esc(run.params_version)} for two weeks before any switch; ${esc(run.params_version)} stays the board above. States agree on <b>${agree} of ${fxRows.length}</b> pairs; computed ${esc(sgt(sh.run_utc))}, ${statusPill(sh.status, esc)}.</p>
        <div class="tablewrap"><table class="grid"><thead><tr><th>Pair</th><th>${esc(run.params_version)} state</th><th class="num">${esc(run.params_version)} spot</th><th>${esc(sh.params_version)} state</th><th class="num">${esc(sh.params_version)} spot</th><th class="num" title="${esc(sh.params_version)} spot vs ${esc(run.params_version)} spot, basis points">Δ bp</th></tr></thead>
          <tbody>${cmpRows}</tbody></table></div>
        <div class="tablewrap" style="margin-top:10px"><table class="grid">${barHead}
          <tbody>${rowsOf(sh.barriers || [], Object.fromEntries(sh.states.map((r) => [r.asset_id, r.px_dp])), sById, sh.fetch_errors) || '<tr><td colspan="8" class="muted">No usable FX pair in the shadow run.</td></tr>'}</tbody></table></div>
        <p class="note">The ${esc(sh.params_version)} barrier board, from the 17:00 New York spot; same formulas as above.</p>
        ${shEvents ? `<details><summary>${esc(sh.params_version)} events (${(sh.events || []).length})</summary><ul class="small" style="margin:6px 0 0;padding-left:18px">${shEvents}</ul></details>` : ''}
        ${shErrs.length ? `<details><summary>${esc(sh.params_version)} fetch notes (${shErrs.length})</summary><ul class="small" style="margin:6px 0 0;padding-left:18px">${shErrs.map(([k, v]) => `<li><b>${esc(k)}</b> ${esc(v)}</li>`).join('')}</ul></details>` : ''}`;
      }

      el.innerHTML = toolbar + scanner + `<div class="dr-stored">
        <h2 class="sec" style="margin-top:16px">Trend Monitor TM1 <span style="text-transform:none;letter-spacing:0">(old; slow: MA 10/50 to 50/200, 1–12 month momentum, 20–250 day breakouts, so it lags the 5/35 short trend above)</span></h2>
        <div class="card" style="margin-bottom:12px">
          ${missed ? `<div role="alert"><b>Stale run · expected ${expected}. Showing the last available snapshot.</b></div>` : ''}
          ${!states.length || states.length < run.n_assets ? '<div role="alert">Incomplete snapshot</div>' : ''}
          <div class="row"><b>Run ${esc(run.run_date)}</b> ${statusPill(run.status, esc)} <span class="muted small">params ${esc(run.params_version)} · computed ${esc(sgt(run.run_utc))} from ${esc(run.data_path)} fetches</span></div>
          <div class="muted small" style="margin-top:4px">as of ${asOf} · usable ${nUsable}/${esc(String(run.n_assets))} · events ${esc(String(run.n_events))}${run.last_bar_utc ? ` · last FX bar ${esc(sgt(run.last_bar_utc))}` : ''}</div>
          ${errs.length ? `<details><summary>Fetch notes (${errs.length})</summary><ul class="small" style="margin:6px 0 0;padding-left:18px">${errs.map(([k, v]) => `<li><b>${esc(k)}</b> ${esc(v)}</li>`).join('')}</ul></details>` : ''}
        </div>
        <div class="analytics">
          ${stat('Usable', `${nUsable}/${esc(String(run.n_assets))}`, 'OK or SUSPECT; 90%+ = run OK')}
          ${stat('Events', esc(String(run.n_events)), 'state changes, crosses, flips, breaks, vol, stretch')}
          ${stat('Stale', stale.length, stale.length ? esc(stale.map((r) => r.asset_id + (r.delay ? ' ' + r.delay : '')).slice(0, 4).join(' · ')) : 'no flags in stored run')}
          ${stat('Suspect', susp.length, susp.length ? esc(susp.map((r) => r.asset_id).slice(0, 4).join(', ')) : 'no move over 6 sigma')}
        </div>
        <h2 class="sec" style="margin-top:16px">State board <span style="text-transform:none;letter-spacing:0">(TM1, old, slow horizon)</span></h2>
        <p class="note" style="margin:0 0 8px">State = the mean of three ensembles (moving-average crosses, time-series momentum, Donchian breakouts) on the log price, or on minus the yield for rates, so "up" for a rate means bonds rallying. Each chip shows the last bar, prior state, current age, stretch vs the 200-session average and three-year RV20 percentile. Tap a chip for its signals.</p>
        <p class="note">TM1 uses a separate hourly cut for USDCNH and daily quotes for USDINR and USDIDR. Other FX pairs can fall back to daily quotes when the 17:00 New York close is unavailable. Check the run’s fetch notes.</p>
        ${board}
        <h2 class="sec" style="margin-top:16px">Events (${esc(String(events.length))})</h2>
        <div class="tablewrap"><table class="grid"><thead><tr><th>Asset</th><th>Event</th><th class="num">Prev → now</th><th>State</th><th class="num hide-sm">dist200</th><th class="num hide-sm" title="rv20 percentile of 3 years">rv20 pct</th><th>Status</th></tr></thead>
          <tbody>${evRows || '<tr><td colspan="7" class="muted">No events in this run.</td></tr>'}</tbody></table></div>
        <h2 class="sec" style="margin-top:16px">FX barrier board <span style="text-transform:none;letter-spacing:0">(21 sessions, rv60)</span></h2>
        <div class="tablewrap"><table class="grid">${barHead}
          <tbody>${barRows || '<tr><td colspan="8" class="muted">No usable FX pair in this run.</td></tr>'}</tbody></table></div>
        <p class="note"><b>Zero drift → with policy drift</b> · one-touch probability in % below each barrier. Both use the same rv60 multiplier and continuous monitoring. The 1w changes hold today's barrier and vol fixed.</p>
        <details><summary>Drift, dates and missing rates</summary><p class="note">Annual log drift uses the Countries policy rate of the terms currency less the base rate in bp. Long-base carry has the opposite sign. Dates below drift follow pair order. The comparison uses the rates in force seven days before the spot date. USDINR and USDIDR retain their TM1 daily quote date. A failed 17:00 New York cut on other pairs disables the overlay. Inputs use the latest published history and can be revised. Archived runs keep only the stored probabilities.</p>
        <p class="note">The zero-drift probability is 2Φ(−k ÷ vol_mult). The second uses the same log-distance and 21/252 horizon with forward drift added. Both are undiscounted. Policy rates omit offshore basis, NDF pricing, curve shape and meeting paths. A dash means missing or unverified inputs, including a pending policy decision or an unavailable short rate.</p></details>
        ${shadowHtml}
        <details style="margin-top:6px"><summary>Text report</summary><pre class="tr-report mono">${esc(run.report || '')}</pre></details></div>`;
      mount(byId);
      if (!want && fxRows.length) {
        ratesTick = (initial) => {
          if (document.visibilityState === 'hidden' && !initial) return;
          if (policy && Date.now() - policyAt > 15 * 60000) policy = null;
          if (!policy) policyAt = Date.now();
          const version = ++rateVersion;
          for (const row of el.querySelectorAll('[data-tr-row]')) paintRates(row, version);
        };
        ratesTick(true);
      }
      el.querySelectorAll('.dr-stored table').forEach(table=>{
        const heads = Array.from(table.querySelectorAll('thead th'),h=>h.textContent);
        table.querySelectorAll('tbody tr').forEach(tr=>Array.from(tr.cells).forEach((c,i)=>{
          if (c.colSpan===1) c.dataset.field=heads[i]||'';
        }));
      });
      el.querySelectorAll('.tr-chip').forEach((b) => (b.onclick = () => {
        const r = byId[b.dataset.a]; if (!r) return;
        open[r.asset_class] = open[r.asset_class] === r.asset_id ? null : r.asset_id;
        draw(d);
      }));
      wire(d);
    };
    const wire = () => {
      const inp = el.querySelector('#trDate');
      if (inp) inp.onchange = () => { store('trenddate', inp.value || ''); render(el, deps); };
      const latest = el.querySelector('#trLatest');
      if (latest) latest.onclick = () => { store('trenddate', ''); render(el, deps); };
      el.querySelector('#trRefresh').onclick = () => { delete cache[want || 'latest']; render(el, deps); };
    };
    // A dated TM1 run is immutable. New labels may arrive during the day.
    const key = want || 'latest', hit = cache[key];
    if (hit && Date.now() - hit.at < (want ? 30 : 5) * 60 * 1000) return draw(hit.d);
    el.innerHTML = '<div class="muted">Loading…</div>';
    const labels=want ? null : fetchLabels().catch(()=>({error:'Latest labels unavailable'}));
    const summary=want ? null : readFile('ta_summary.json').catch(()=>null);
    Promise.all([Promise.resolve().then(()=>rpc('dash_trend',{p_run_date:want||null})).catch(()=>({tmError:true})),labels,summary])
      .then(([stored,labels,summary])=>{
        if (!live()) return;
        const d={...stored,labels,summary};
        if (!d.tmError && (want || readable(summary,labels))) cache[key]={d,at:Date.now()};
        draw(d);
      })
      .catch((e) => { if (live()) el.innerHTML = `<div class="card empty">Could not load: ${esc(e.message || e)}</div>`; });
  }

  window.MacroDeskTrend = { render };
})();
