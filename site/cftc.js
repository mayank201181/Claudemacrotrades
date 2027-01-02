/* Macro Desk — CFTC tab (12 Dec 2026; twice-weekly COT from 14 Dec 2026). Commitments of Traders, futures and options
   combined (options in delta equivalents) with the futures-only count beside it, from the CFTC public API.
   The GitHub job cftc_live/build.py publishes derived numbers to the cftc-data branch (cftc.json, hist.json);
   this file only reads and draws them. Financial futures use the TFF report (leveraged funds, asset managers,
   dealers), commodities the Disaggregated report (managed money, producers, swap dealers); every market also
   carries the Legacy report (non-commercial = speculative, commercial). app.js calls MacroDeskCftc.render(el, deps). */
(() => {
  const BASE = 'https://raw.githubusercontent.com/mayank201181/Claudemacrotrades/cftc-data/';
  const ASSETS = ['All', 'FX', 'Rates', 'Equities', 'Energy', 'Metals'];
  // Column groups: the same slot holds the TFF group for financials and the Disaggregated one for commodities.
  const SLOTS = {
    spec: { lbl: 'Spec (lev funds / managed money)', tff: 'lev', disagg: 'mm' },
    inst: { lbl: 'Asset managers / producers', tff: 'am', disagg: 'pm' },
    dealer: { lbl: 'Dealers / swap dealers', tff: 'dealer', disagg: 'sd' },
    nc: { lbl: 'Legacy non-commercial (spec)', tff: 'nc', disagg: 'nc' },
    cm: { lbl: 'Legacy commercial', tff: 'cm', disagg: 'cm' },
  };
  const SHORT = { lev: 'Lev funds', am: 'Asset mgrs', dealer: 'Dealers', mm: 'Managed money', pm: 'Producers', sd: 'Swap dealers', nc: 'Legacy non-comm', cm: 'Legacy comm' };
  let data = null; let dataAt = 0; let hist = null; let gen = 0; let stopClock; const open = new Set();
  const cacheMs = 30 * 60000;

  const fin = (v) => v != null && Number.isFinite(Number(v));
  const fmt = (v, signed = false) => {
    if (!fin(v)) return '—'; const x = Number(v), a = Math.abs(x), s = signed && x > 0 ? '+' : '';
    return s + (a >= 1e6 ? `${(x / 1e6).toFixed(2)}m` : a >= 1e4 ? `${(x / 1e3).toFixed(1)}k` : x.toFixed(0));
  };
  const z = (v) => (fin(v) ? `${v > 0 ? '+' : ''}${Number(v).toFixed(1)}` : '—');
  const pc = (v) => (fin(v) ? Math.round(v) : '—');
  const ext = (p) => fin(p) && (p >= 90 || p <= 10);
  const pcell = (p, under = '') => `<td class="num${ext(p) ? ' ext' : ''}">${ext(p) ? `<span style="font-weight:700;color:var(--warn)">${pc(p)}</span>` : pc(p)}${under}</td>`;
  const zcell = (v, n) => `<td class="num"${fin(v) && Math.abs(v) >= 2 ? ' style="font-weight:700;color:var(--warn)"' : ''}>${z(v)}${Number.isInteger(n) && fin(v) ? `<div class="muted small">n ${n}</div>` : ''}</td>`;
  // Futures only, beside the main count: its own net and its own percentile. SIDES DIFFER = long on one count, short on the other.
  const split = g => g?.split === true && fin(g.fut?.net) ? '<span class="pill missed" title="Long on one count and short on the other">SIDES DIFFER</span>' : '';
  const futNet = g => fin(g?.fut?.net) ? `<div class="muted small" title="futures only">fut ${fmt(g.fut.net, true)}</div>` : '';
  const futPct = (g, k) => fin(g?.fut?.[k]) ? `<div class="muted small" title="futures only, against its own history"${ext(g.fut[k]) ? ' style="font-weight:700;color:var(--warn)"' : ''}>fut ${pc(g.fut[k])}</div>` : '';
  const gk = (r, slot) => SLOTS[slot][r.report];
  const legacyFlow = r => r.d >= SEMI && !r.flow_leg;
  const group = (r, k) => {
    const g = r.g[k];
    if (!fin(g?.net)) return {};
    return legacyFlow(r) || (r.d >= SEMI && !Number.isInteger(g.flow_n)) ? {...g, fz:null} : g;
  };
  const spans = (r, k) => r.g[k]?.spans || r.spans || {};
  const gap = (r) => !r.wk_ago && r.prev && Date.parse(r.d) - Date.parse(r.prev) > 10 * 86400000;
  const sparse = (r, k) => gap(r) || spans(r, k)['3y'];
  function coverage(r, k) {
    const span = s => `${s.reports} reports in ${s.weeks} weeks`;
    const text = Object.entries(spans(r, k)).map(([label, s]) => `${label} ${span(s)}`);
    const g = r.g[k];
    if (g?.flow_span) text.push(`Flow ${g.flow_n ?? g.flow_span.reports - 1} changes from ${span(g.flow_span)}`);
    if (g?.poi_span) text.push(`Net %OI 3y ${span(g.poi_span)}`);
    for (const [label, s] of Object.entries(r.oi_spans || {})) text.push(`OI ${label} ${span(s)}`);
    if (gap(r)) text.unshift(`prior report ${r.prev}`);
    return text.length ? 'Sparse · ' + text.join(' · ') : '';
  }

  // Release schedule. Until 8 Dec 2026: Tuesday positions out Friday. From 14 Dec 2026 (twice weekly): Monday
  // positions out Wednesday, Wednesday positions out Friday. 15:30 New York. Tentative holiday moves through 2027
  // mirror cftc_live/schedule.py. LATE for 3.5 days from the first missed release, then STALE.
  const SEMI = '2026-12-14';
  const SHIFT = {
    '2026-12-23': '2026-12-30', '2026-12-30': '2027-01-04',
    '2027-06-16': '2027-06-21', '2027-11-10': '2027-11-15',
    '2027-11-24': '2027-11-29', '2027-12-22': '2027-12-27',
  };
  const nyHour = new Intl.DateTimeFormat('en-US', { timeZone: 'America/New_York', hourCycle: 'h23', hour: '2-digit' });
  const DOW = ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat'];
  const dow = (iso) => (iso ? DOW[new Date(`${iso}T00:00:00Z`).getUTCDay()] : '');
  function releaseOf(d) {
    const iso = d.toISOString().slice(0, 10), w = d.getUTCDay();
    let rel = null;
    if (iso === '2027-12-29') return null; // no 31 Dec release listed
    if (iso >= SEMI) { if (w === 1 || w === 3) rel = SHIFT[iso] ? new Date(`${SHIFT[iso]}T00:00:00Z`) : new Date(d.getTime() + 2 * 86400000); }
    else if (w === 2) rel = new Date(d.getTime() + 3 * 86400000);
    if (!rel) return null;
    const winter = rel.getTime() + 20.5 * 3600000;
    return new Date(winter + (15 - Number(nyHour.format(winter))) * 3600000);
  }
  function expected(now) {
    let exp = null, rel = null;
    for (let back = 0; back < 21 && !exp; back++) {
      const d = new Date(Date.UTC(now.getUTCFullYear(), now.getUTCMonth(), now.getUTCDate() - back));
      const r = releaseOf(d);
      if (r && r <= now) { exp = d.toISOString().slice(0, 10); rel = r; }
    }
    return {exp, rel};
  }
  function freshness(reportDate, now = new Date(Date.now())) {
    let {exp, rel} = expected(now);
    const start = Date.parse(`${reportDate}T00:00:00Z`);
    if (!exp || !Number.isFinite(start) || start > now || new Date(start).toISOString().slice(0, 10) !== reportDate)
      return { state: 'unverified', exp };
    if (reportDate > exp || (reportDate >= SEMI && !releaseOf(new Date(start))))
      return { state: 'unverified', exp };
    if (reportDate === exp) return { state: 'ok', exp };
    for (let step = 1; step <= 14; step++) {
      const missed = releaseOf(new Date(start + step * 86400000));
      if (missed && missed < rel) rel = missed;
    }
    const days = Math.floor((now - rel) / 86400000);
    return { state: (now - rel) / 86400000 > 3.5 ? 'stale' : 'late', exp, days };
  }

  function edition(m) {
    const f = freshness(m.report_date);
    if (f.state === 'unverified' || !(m.expected_report || m.nikkei)) return f;
    const generated = Date.parse(m.generated), due = releaseOf(new Date(m.report_date));
    return !due || !Number.isFinite(generated) || generated < due || generated > Date.now() + 60000
      ? {state:'unverified',exp:f.exp} : f;
  }

  // Both boards can stay open across a release, including the standalone CFTC view.
  // Recheck clocks locally on the minute. Read only at a new release or cache expiry.
  function watch(live, loadedAt, refresh, recheck) {
    const doc = window.document;
    if (!doc) return;
    const initial = expected(new Date(loadedAt)).exp;
    let timer;
    function stop() {
      window.clearTimeout(timer);
      doc.removeEventListener('visibilitychange', tick);
      window.removeEventListener('focus', tick);
    }
    function tick() {
      window.clearTimeout(timer);
      if (!live()) return stop();
      if (doc.hidden) return;
      const now = Date.now();
      if (now - loadedAt >= cacheMs || expected(new Date(now)).exp !== initial) {
        stop();
        refresh();
        return;
      }
      timer = window.setTimeout(tick, 60000 - now % 60000);
      recheck(now);
    }
    doc.addEventListener('visibilitychange', tick);
    window.addEventListener('focus', tick);
    tick();
    return stop;
  }

  function spark(vals) {
    if (!vals?.length || vals.some(v => !fin(v))) return '—';
    const v = vals; if (v.length < 3) return '';
    const lo = Math.min(...v, 0), hi = Math.max(...v, 0), w = 80, h = 20, span = hi - lo || 1;
    const y = (x) => (h - 2 - ((x - lo) / span) * (h - 4)).toFixed(1);
    const pts = v.map((x, i) => `${((i / (v.length - 1)) * w).toFixed(1)},${y(x)}`).join(' ');
    return `<svg width="${w}" height="${h}" viewBox="0 0 ${w} ${h}" aria-hidden="true"><line x1="0" x2="${w}" y1="${y(0)}" y2="${y(0)}" stroke="currentColor" opacity=".25"/><polyline points="${pts}" fill="none" stroke="var(--accent)" stroke-width="1.4"/></svg>`;
  }

  // Up to 260 reports. Use elapsed time, leaving missing weeks and unavailable legs blank.
  function chart(h, r, groups) {
    if (!h || !h.d) return '<span class="muted">No history.</span>';
    if (h.d.at(-1) !== r.d || (h.oi?.at(-1) ?? null) !== (r.oi ?? null) ||
        groups.some(k => (h[k]?.at(-1) ?? null) !== (r.g[k]?.net ?? null)))
      return '<span class="pill void">Chart unavailable. Table and history differ. Refresh to retry.</span>';
    const W = 680, H = 220, L = 46, R = 46, T = 10, B = 22, n = h.d.length;
    const cols = ['var(--accent)', '#eb6834', '#1baf7a', '#6250d6', '#e87ba4'];
    const all = groups.flatMap((g) => (h[g] || []).filter(fin)); if (!all.length) return '';
    const lo = Math.min(...all, 0), hi = Math.max(...all, 0), span = hi - lo || 1;
    const oi = h.oi || [], oiHi = oi.some(fin) ? Math.max(...oi.filter(fin)) : null;
    const dates = h.d.map(d => Date.parse(d));
    const X = (i) => L + ((dates[i] - dates[0]) / Math.max(1, dates[n-1] - dates[0])) * (W - L - R);
    const Y = (v) => T + (1 - (v - lo) / span) * (H - T - B);
    const YO = (v) => T + (1 - v / (oiHi || 1)) * (H - T - B);
    const path = (arr, shade = false) => {
      const parts = [];
      arr.forEach((v, i) => {
        if (!fin(v)) return;
        const x = X(i).toFixed(1), y = (shade ? YO(v) : Y(v)).toFixed(1);
        if (!fin(arr[i-1]) || dates[i] - dates[i-1] > 10 * 86400000) {
          parts.push(shade ? `M${x},${YO(0)}` : `M${x},${y}`);
        }
        parts.push(`L${x},${y}`);
        if (shade && (!fin(arr[i+1]) || dates[i+1] - dates[i] > 10 * 86400000)) parts.push(`L${x},${YO(0)}Z`);
      });
      return parts.join(' ');
    };
    const years = []; h.d.forEach((d, i) => { if (i && d.slice(0, 4) !== h.d[i - 1].slice(0, 4)) years.push([i, d.slice(0, 4)]); });
    return `<svg viewBox="0 0 ${W} ${H}" style="width:100%;max-width:${W}px;height:auto" role="img" aria-label="Net positions by report date">
      <path d="${path(oi, true)}" fill="currentColor" opacity=".07"/>
      <line x1="${L}" x2="${W - R}" y1="${Y(0)}" y2="${Y(0)}" stroke="currentColor" opacity=".35"/>
      ${years.map(([i, y]) => `<line x1="${X(i)}" x2="${X(i)}" y1="${T}" y2="${H - B}" stroke="currentColor" opacity=".08"/><text x="${X(i) + 2}" y="${H - 6}" font-size="10" fill="currentColor" opacity=".6">${y}</text>`).join('')}
      <text x="2" y="${T + 8}" font-size="10" fill="currentColor" opacity=".6">${fmt(hi)}</text><text x="2" y="${H - B}" font-size="10" fill="currentColor" opacity=".6">${fmt(lo)}</text>
      <text x="${W - R + 4}" y="${T + 8}" font-size="10" fill="currentColor" opacity=".45">OI ${fmt(oiHi)}</text>
      ${groups.map((g, k) => (h[g] ? `<path d="${path(h[g])}" fill="none" stroke-linecap="round" stroke="${cols[k % cols.length]}" stroke-width="${k ? 1.2 : 1.8}"/>` : '')).join('')}
    </svg><div class="small">${groups.map((g, k) => `<span style="color:${cols[k % cols.length]}">■</span> ${SHORT[g]}`).join(' &nbsp; ')} &nbsp; <span class="muted">shaded: open interest</span></div>`;
  }

  const weeklyLeg = r => legacyFlow(r) ? 'legacy Δ · Flow z withheld'
    : !r.wk_ago ? 'no weekly comparison' : r.flow_leg || 'weekly';
  const flowTitle = 'Weekly change minus mean, divided by sample SD of up to 156 matched weekly changes';
  function detail(r, esc, historyError) {
    const order = r.report === 'tff' ? ['lev', 'am', 'dealer', 'nc', 'cm'] : ['mm', 'pm', 'sd', 'nc', 'cm'];
    const rows = order.filter((k) => r.g[k]).map((k) => { const g = group(r, k); return `<tr><td>${SHORT[k]}${coverage(r, k) ? `<div class="muted small">${esc(coverage(r, k))}</div>` : ""}</td><td class="num">${fmt(g.long)}</td><td class="num">${fmt(g.short)}</td><td class="num"><b>${fmt(g.net, true)}</b>${futNet(g)}${split(g)}</td><td class="num">${fmt(g.chg, true)}</td><td class="num">${fmt(g.chg_last, true)}</td><td class="num">${fin(g.poi) ? g.poi.toFixed(1) + '%' : '—'}</td>${pcell(g.poi_p3y)}${pcell(g.p1y, futPct(g, 'p1y'))}${pcell(g.p3y, futPct(g, 'p3y'))}${pcell(g.p5y, futPct(g, 'p5y'))}${zcell(g.z1y)}${zcell(g.z3y)}${zcell(g.z5y)}${zcell(g.fz, g.flow_n)}</tr>`; }).join('');
    const h = hist && hist[r.key];
    return `<div class="tablewrap"><table class="grid"><thead><tr><th>Group</th><th>Long</th><th>Short</th><th>Net</th><th title="change over about one week">Δ wk</th><th title="change since the previous report">Δ last</th><th>Net % OI</th><th title="percentile of net % OI, 3 years">%OI pct 3y</th><th>Pct 1y</th><th>Pct 3y</th><th>Pct 5y</th><th>z 1y</th><th>z 3y</th><th>z 5y</th><th title="${flowTitle}">Flow z</th></tr></thead><tbody>${rows}</tbody></table></div>
      <div class="muted small" style="margin:4px 0 8px">${esc(r.name)} · ${esc(r.d)} · Δ wk ${esc(weeklyLeg(r))} from ${esc(r.wk_ago || "—")} · Δ last ${dow(r.d)} vs ${dow(r.prev)} ${esc(r.prev || "—")} · CFTC code <span class="mono">${esc(r.code)}</span> · ${esc(r.note || 'long = long the contract')} · OI ${fmt(r.oi)} (${fmt(r.oi_chg, true)} wk, ${fmt(r.oi_chg_last, true)} since last report; pct 1y ${pc(r.oi_p1y)}, 3y ${pc(r.oi_p3y)}, 5y ${pc(r.oi_p5y)})${r.key.startsWith('UST') || ['ULTRA', 'BOND', 'ULTRA10'].includes(r.key) ? ' · leveraged funds in Treasury futures are mostly the cash-futures basis trade (short futures against long cash), not a view on yields; asset managers hold the other side' : ''}</div>
      ${h ? chart(h, r, order) : historyError || hist ? '<span class="muted">Chart unavailable. Refresh to retry.</span>' : '<span class="muted">Loading chart…</span>'}`;
  }

  const signed = (v, digits=0) => Number.isFinite(v) ?
    (v > 0 ? '+' : '') + v.toLocaleString('en-US', {minimumFractionDigits:digits,maximumFractionDigits:digits}) : '—';
  const rank = v => Number.isFinite(v) ? 'p' + v.toFixed(1) : '—';
  const cards = html => `<div class="cf-cards">${html}</div>`;

  function legCard(r, slot, date, esc) {
    const k = gk(r, slot), a = group(r, k).attribution;
    const change = (x, title, baseline) => {
      const head = `<div class="muted">${title} · vs ${esc(baseline || '—')}</div>`;
      if (!x || x.from !== baseline || ![x.long,x.short,x.oi,x.net_pp,x.legs_pp,x.oi_pp].every(Number.isFinite))
        return head + 'Incomplete legs, OI or baseline';
      return head + `<div>Long ${signed(x.long)} ${rank(legacyFlow(r) ? null : x.long_p)} · Short ${signed(x.short)} ${rank(legacyFlow(r) ? null : x.short_p)}</div>
        <div>OI ${signed(x.oi)} · Spreading ${signed(x.spread)}</div>
        <div><b>Net/OI ${signed(x.net_pp,2)} pp</b> · legs ${signed(x.legs_pp,2)} · OI effect ${signed(x.oi_pp,2)}</div>`;
    };
    const same = r.prev && r.prev === r.wk_ago && a?.week && a?.last;
    return `<article><b>${esc(r.key)}</b> · ${SHORT[k]} · ${esc(r.d)} ${r.d !== date ? ' · late' : ''}
      ${change(a?.last, same ? esc(weeklyLeg(r)) : 'Last report', r.prev)}
      ${same ? '' : change(a?.week, esc(weeklyLeg(r)), r.wk_ago)}
      <div class="muted">Prior weekly changes · ${Number.isInteger(a?.n) ? a.n : '—'}/156</div></article>`;
  }

  function divergence(rows, date, esc) {
    const block = basis => {
      const list = rows.filter(r => (r.grp === 'UST') === basis);
      if (!list.length) return '';
      const eligible = r => r.d === date && r.joint?.d === date && r.joint?.n === 156 &&
        Number.isFinite(r.joint.gap) && ['lev','am','nc'].every(k => Number.isFinite(r.joint.p?.[k]));
      const score = r => eligible(r) ? r.joint.gap : -1;
      return `<h4>${basis ? 'Treasuries · includes cash–futures basis exposure' : 'Other financial futures'}</h4>` +
        cards(list.sort((a,b) => score(b) - score(a)).map(r => {
          const j = r.joint;
          const head = `<b>${esc(r.key)}</b> · ${esc(r.d)}${r.d !== date ? ' · late' : ''}`;
          const n = `<div class="muted">${Number.isInteger(j?.n) ? j.n : '—'}/156 joint · ${Number.isInteger(j?.missing) ? j.missing : '—'} missing</div>`;
          if (!eligible(r)) return `<article>${head} · withheld${n}</article>`;
          return `<article>${head}<div>Lev ${rank(j.p.lev)} · AM ${rank(j.p.am)} · NC ${rank(j.p.nc)}</div>
            <b>${j.gap.toFixed(1)} pt spread</b> · ${signed(j.prev_n === 156 ? j.chg4 : null,1)} vs ${esc(j.prev_d || '4w ago')}
            ${n}</article>`;
        }).join(''));
    };
    return `<p class="note">Net/OI ranks on the same 156 weekly dates, ordered by highest minus lowest rank.
      Leveraged funds and asset managers overlap Legacy non-commercial (NC). Never add them.
      Four-week change compares each window with its own earlier ranks.</p>` + block(false) + block(true);
  }

  function nikkei(pair, esc) {
    const keys = ['NKY','NKY_JPY'], c = pair.contracts;
    const ok = pair.n >= 125 && pair.last === pair.d && keys.every(k => c[k]?.covered && c[k].n >= 125 && c[k].d === pair.d);
    return `<p class="note">${esc(String(pair.n))}/156 common weeks through ${esc(pair.d)}. OI in each contract’s own units on
      ${esc(pair.last || '—')} vs its common-week median. ${ok ? '' : 'Paired ranks withheld. Both need the latest report and 125 common weeks.'}</p>` +
      cards(keys.map((k,i) => {
        const x = c[k] || {};
        return `<article><b>${i ? 'JPY' : 'USD'} · ${k}</b> · ${esc(x.d || 'missing')}${x.d !== pair.d ? ' · late' : ''}
          <div>${esc(String(x.reports ?? 0))}/156 reports · ${esc(String(x.n ?? 0))} usable</div>
          <div>OI ${esc(pair.last || '—')} · ${fmt(x.oi)} vs ${fmt(x.median_oi)} · ${rank(ok ? x.oi_p : null)}</div>
          <div>Lev funds net/OI · ${rank(ok ? x.lev_p : null)}</div></article>`;
      }).join(''));
  }

  // Risk units take precedence for Treasuries. The original contract table and chart remain below.
  function exposures(rows, slot, m, f, esc, expanded) {
    const x = m.exposures, date = m.report_date;
    if (!x) return '';
    const prior = Date.parse(date) - 7 * 86400000;
    const transition = date >= SEMI && prior < Date.parse(SEMI);
    const baseline = new Date(transition ? Date.parse(SEMI) - 6 * 86400000 : prior).toISOString().slice(0,10);
    if (f.state !== 'ok' || x.d !== date || m.expected_report !== date || x.from !== baseline ||
        !(Date.parse(m.expected_release_utc) <= Date.parse(m.generated) && Date.parse(m.generated) <= Date.now() &&
          Date.now() < Date.parse(m.next_release_utc))) {
      return '<p class="note">Treasury risk, USD and options wedge withheld · stale or unverified release.</p>';
    }
    const label = `${dow(date)} ${esc(date)} vs ${dow(baseline)} ${esc(baseline)}${transition ? ' · transition' : ''}`;
    const group = SLOTS[slot].tff;
    const both = m.basis === 'combined'; // older editions: futures only
    const only = (n, unit) => Number.isFinite(n) ? `<div class="muted small">fut ${scaled(n,unit)}</div>` : '';
    const hasNet = (key,k) => rows.some(r => r.key === key && r.d === date && Number.isFinite(r.g[k]?.net));
    const scaled = (n, unit) => n && Math.abs(n/unit) < 0.005 ? (n < 0 ? '−<0.01' : '+<0.01') : signed(n/unit,2);
    const pair = (n, chg, unit) => [n,chg].every(Number.isFinite)
      ? `<b>${scaled(n,unit)}</b> <span class="muted">Δ ${scaled(chg,unit)}</span>` : '—';
    const blocks = [];
    if (rows.some(r => r.grp === 'UST')) {
      const keys = ['UST2','UST5','UST10','ULTRA10','BOND','ULTRA'];
      const risk = x.ust?.[group], alone = both ? x.ust_fut?.[group] : null;
      const eligible = key => hasNet(key,group) &&
        ['dv01','dv01_chg','ty','ty_chg'].every(field => Number.isFinite(risk?.[key]?.[field]));
      const body = ['total',...keys].map(key => {
        const v = (key === 'total' ? keys.every(eligible) : eligible(key)) ? risk[key] : null;
        return `<tr><th>${key === 'total' ? 'All six' : key}</th><td>${pair(v?.dv01,v?.dv01_chg,1e6)}${only(alone?.[key]?.dv01,1e6)}</td>
          <td>${pair(v?.ty,v?.ty_chg,1e3)}${only(alone?.[key]?.ty,1e3)}</td></tr>`;
      }).join('');
      blocks.push(`<article id="cf-duration"><b>Treasury futures${both ? ' and options' : ''} · estimated</b>
        <table><thead><tr><th>Net</th><th>DV01 · $m/bp</th><th>TY equiv · k</th></tr></thead><tbody>${body}</tbody></table>
        <div class="muted">Positive gains as yields fall. One TY = one UST10 future (6½y proxy). Includes cash–futures basis exposure.</div>
        <div class="muted">Model uses each day's US Treasury par curve, shortest eligible half-year maturity and a conversion factor priced at 6% yield. Actual cheapest-to-deliver bonds and rolls can differ.</div>
      </article>`);
    }
    if (rows.some(r => r.asset === 'FX')) {
      const g10 = ['EUR','JPY','GBP','CHF','CAD','AUD','NZD'], em = ['MXN','BRL','ZAR'];
      const usd = x.usd?.[group], alone = both ? x.usd_fut?.[group] : null;
      const missing = [...g10,...em].filter(k => !hasNet(k,group) || !Array.isArray(usd?.missing) || usd.missing.includes(k));
      const valid = k => ['usd','chg'].every(field => Number.isSafeInteger(usd?.[k]?.[field]));
      const body = [['total','All ten',[...g10,...em]],['G10','G10',g10],['EM','EM',em]].map(([k,name,keys]) => {
        const ok = valid(k) && (k !== 'total' || (valid('G10') && valid('EM'))) && !keys.some(c => missing.includes(c));
        const v = ok ? usd[k] : null;
        return `<tr><th>${name}</th><td>${pair(v?.usd,v?.chg,1e9)}${only(alone?.[k]?.usd,1e9)}</td></tr>`;
      }).join('');
      blocks.push(`<article id="cf-usd"><b>Net USD via FX futures${both ? ' and options' : ''} · positive = long USD</b>
        <table><thead><tr><th>Basket</th><th>USD bn</th></tr></thead><tbody>${body}</tbody></table>
        <div class="muted">G10 · ${g10.join(' ')}<br>EM · ${em.join(' ')}<br>DXY excluded. Only complete baskets count.</div>
        ${missing.length ? `<div class="cf-missing">Missing position, units or close on either date · ${missing.join(', ')}</div>` : ''}
        <div class="muted">Long foreign futures reduce USD. Multiply by contract size and USD per unit at each 17:00 New York close (Yahoo hourly). USD/JPY, USD/CHF, USD/CAD, USD/MXN, USD/BRL and USD/ZAR are inverted.</div>
      </article>`);
    }
    const risk = blocks.length ? `<section class="cf-risk"><b>${SHORT[group]}</b> · ${label}
      <div class="muted small">Changes include revaluation. A dash means an incomplete comparison. ${both ? 'Small grey “fut” = futures only. ' : ''}Contract counts remain in the table below.</div>
      ${cards(blocks.join(''))}</section>` : '';
    const wedges = rows.map(r => {
      const order = Object.keys(SLOTS).map(s => gk(r,s));
      const body = order.map(k => {
        const w = r.d === date && Number.isFinite(r.g[k]?.net) ? x.wedge?.[r.key]?.[k] : null;
        const ok = Number.isSafeInteger(w?.net) && Number.isSafeInteger(w?.chg);
        return `<tr${gk(r,slot) === k ? ' class="cf-picked"' : ''}><th>${SHORT[k]}</th>
          <td>${ok ? signed(w.net) : '—'}</td><td>${ok ? signed(w.chg) : '—'}</td></tr>`;
      }).join('');
      return `<article><b>${esc(r.key)}</b> · ${esc(r.d)}${r.d !== date ? ' · late' : ''}
        <table><thead><tr><th>Group</th><th>Wedge</th><th>Δ</th></tr></thead><tbody>${body}</tbody></table></article>`;
    });
    return risk + `<details class="cf-compare cf-risk" id="cf-options" ${expanded.has('cf-options') ? 'open' : ''}>
      <summary>Options wedge · ${label}</summary>
      <p class="note">What options add: CFTC combined net less futures-only net, in delta-equivalent contracts. Positive adds long exposure.
      Both reports must match the contract, group and dates. A dash means missing data. Trader classification can shift.
      Legacy overlaps TFF and Disaggregated groups. The selected group is highlighted.</p>
      ${cards(wedges.join(''))}</details>`;
  }

  function comparisons(rows, slot, m, f, esc, expanded) {
    if (f.state === 'unverified') return '';
    return exposures(rows, slot, m, f, esc, expanded) + detailsPanels(rows, slot, m, f, esc, expanded);
  }

  function detailsPanels(rows, slot, m, f, esc, expanded) {
    const date = m.report_date, tff = rows.filter(r => r.report === 'tff');
    if (!m.nikkei && !rows.some(r => r.joint)) return ''; // pre-upgrade publication
    const panel = (id, name, html) => `<details class="cf-compare" id="${id}" ${expanded.has(id) ? 'open' : ''}>
      <summary>${name} · ${esc(date)}${f.state === 'ok' ? '' : ' · ' + f.state.toUpperCase()}</summary>${html}</details>`;
    return panel('cf-legs', 'Long, short & OI changes',
      `<p class="note">Contracts. Long additions and short reductions lift net. Spreading stays separate.
        Leg percentiles use 125–156 prior matched weekly changes. Shorter intervals show amounts only.
        Net/OI change in percentage points splits into the change in net at old OI and the effect of new OI on today’s net.</p>` +
      cards(rows.map(r => legCard(r, slot, date, esc)).join(''))) +
      (tff.length ? panel('cf-ranks','Participant divergence',divergence(tff, date, esc)) : '') +
      (m.nikkei?.contracts && m.nikkei.d === date && rows.some(r => r.asset === 'Equities')
        ? panel('cf-pair','CME Nikkei · USD & JPY',nikkei(m.nikkei, esc)) : '');
  }

  function render(el, deps) {
    stopClock?.();
    const { esc, store:persist, active } = deps;
    // A jump must select the requested group even on read-only browser storage.
    const selected = new Map();
    function store(key, value) {
      if (value === undefined) return selected.has(key) ? selected.get(key) : persist(key);
      selected.set(key,value);
      persist(key,value);
    }
    const my = ++gen; const live = () => gen === my && active();
    const attention = window.MacroDeskAttention?.create('cftc',live,'Positioning');
    let pending = false, historyError = false, shown;
    const draw = () => {
      if (!live() || !data) return;
      const asset = ASSETS.includes(store('cftcAsset')) ? store('cftcAsset') : 'All';
      const slot = SLOTS[store('cftcSlot')] ? store('cftcSlot') : 'spec';
      const sort = ['mkt', 'ext', 'flow'].includes(store('cftcSort')) ? store('cftcSort') : 'mkt';
      const m = data.meta; const f = edition(m);
      shown = f;
      let rows = data.rows.filter((r) => asset === 'All' || r.asset === asset);
      const g = (r) => group(r, gk(r, slot));
      if (sort === 'ext') rows = rows.slice().sort((a, b) => Math.abs((g(b).p3y ?? 50) - 50) - Math.abs((g(a).p3y ?? 50) - 50));
      if (sort === 'flow') rows = rows.slice().sort((a, b) => Math.abs(g(b).fz ?? 0) - Math.abs(g(a).fz ?? 0));
      const current = (r, k) => r.d === m.report_date && !sparse(r, k) ? group(r, k) : {};
      const specExt = data.rows.filter((r) => ext(current(r, gk(r, 'spec')).p3y));
      const ncExt = data.rows.filter((r) => ext(current(r, 'nc').p3y));
      const flows = data.rows.filter(r => {
        const spec = current(r, gk(r, 'spec'));
        return !spec.flow_span && Math.abs(spec.fz ?? 0) >= 2;
      });
      const unavailable = data.rows.filter(r => !fin(r.oi) || Object.keys(SLOTS).some(k => !fin(r.g[gk(r, k)]?.net)));
      const thin = data.rows.filter(r => r.oi_spans || Object.keys(SLOTS).some(slot => {
        const k = gk(r, slot);
        return sparse(r, k) || r.g[k]?.flow_span || r.g[k]?.poi_span;
      }));
      const stat = (k, v, s) => `<div class="stat"><div class="k">${k}</div><div class="v">${v}</div><div class="s">${s}</div></div>`;
      const fresh = f.state === 'unverified' ? '<span class="pill void">Unverified report date</span>'
        : f.state === 'ok' ? `positions ${dow(m.report_date)} ${esc(m.report_date)} · current · ${m.cadence === 'semiweekly' ? 'twice weekly (Mon out Wed, Wed out Fri)' : 'weekly'}`
        : f.state === 'late' ? `<span class="pill open">LATE</span> expected ${dow(f.exp)} ${esc(f.exp)} report; a US holiday can push the release a day or two`
        : `<span class="pill missed">STALE by ${f.days} days</span> expected ${dow(f.exp)} ${esc(f.exp)} report`;
      const names = (list) => esc(list.slice(0, 6).map((r) => r.key).join(', ')) + (list.length > 6 ? '…' : '');
      const summary = (title, list) => f.state === 'ok' ? stat(title, list.length, names(list) || 'none in eligible rows')
        : stat(title, '—', 'awaiting current report');
      const expanded = new Set(Array.from(el.querySelectorAll('details.cf-compare[open]'), p => p.id));
      const focused = el.querySelector('tr.at-target')?.dataset?.id;
      el.innerHTML = `
        <div data-attention></div>
        <div class="analytics">
          ${stat('COT report date', esc(m.report_date), fresh)}
          ${summary('Spec extremes (3y)', specExt)}
          ${summary('Legacy spec extremes (3y)', ncExt)}
          ${m.basis === 'combined' ? summary('Sides differ from futures only', data.rows.filter(r => [gk(r, 'spec'), 'nc'].some(k => r.d === m.report_date && r.g[k]?.split === true))) : ''}
          ${data.rows.some(r => r.d === m.report_date && legacyFlow(r)) ? stat('Big weekly spec flows', '—', 'awaiting matched flows') : summary('Big weekly spec flows', flows)}
        </div>
        ${m.lagging && m.lagging.length ? `<p class="note"><span class="pill void">LAGGING</span> ${esc(m.lagging.join(', '))} not in the latest report.</p>` : ''}
        ${m.missing?.length ? `<p class="note" role="alert">Missing markets · ${esc(m.missing.join(', '))}</p>` : ''}
        ${unavailable.length ? `<p class="note" role="alert">Incomplete groups or OI · ${names(unavailable)}</p>` : ''}
        ${thin.length ? `<p class="note">Sparse history · ${names(thin)}. Summaries require a current net and 156 consecutive weekly reports for ranks or 157 for flows.</p>` : ''}
        <p class="note">${m.basis === 'combined' ? 'Futures and options together, options counted by their delta. Small grey “fut” = futures only, ranked against its own history. SIDES DIFFER = long on one count, short on the other.' : 'Futures only.'} Net = longs minus shorts in contracts; long means long the contract (currency futures are the currency against USD, so long JPY = short USDJPY; DXY long = long USD; Treasury futures long = yields lower). Mon and Wed positions since 14 Dec 2026, Tuesdays before. Net ranks and z-scores include the latest report from each observed week. 1y / 3y / 5y mean up to 52 / 156 / 260 reports. Gaps extend the span. Δ wk and Flow z compare Monday with Monday or Wednesday with Wednesday. Up to 156 weekly changes include the old weekly series but exclude gaps and the switch itself. The first Mon and Wed vs Tue are context only. Δ last shows the prior release separately. Bold amber = at or beyond the 90th/10th percentile or |z| ≥ 2. Commodities have no TFF report, so their "spec" is managed money (Disaggregated). Tap a row for all trader groups, comparison dates and up to 260 reports.</p>
        <div class="toolbar" style="margin-top:10px;flex-wrap:wrap;gap:6px">
          <div class="seg filterseg" id="cfA">${ASSETS.map((a) => `<button data-v="${a}" class="${a === asset ? 'active' : ''}">${a}</button>`).join('')}</div>
          <div class="seg filterseg" id="cfS">${Object.entries(SLOTS).map(([k, s]) => `<button data-v="${k}" class="${k === slot ? 'active' : ''}" title="${esc(s.lbl)}">${esc({ spec: 'Lev funds / MM', inst: 'Asset mgr / Producer', dealer: 'Dealer / Swap', nc: 'Legacy spec', cm: 'Legacy comm' }[k])}</button>`).join('')}</div>
          <div class="seg filterseg" id="cfO"><button data-v="mkt" class="${sort === 'mkt' ? 'active' : ''}">by market</button><button data-v="ext" class="${sort === 'ext' ? 'active' : ''}" title="furthest from the 3-year median first">most extreme</button><button data-v="flow" class="${sort === 'flow' ? 'active' : ''}" title="largest |flow z| first">biggest flow</button></div>
          <span class="muted small">${rows.length} markets · ${esc(SLOTS[slot].lbl)} · built ${esc(new Date(m.generated).toLocaleString('en-GB', { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit', timeZone: 'Asia/Singapore' }))} SGT</span>
          <button id="cfRefresh" class="ghost small">Refresh</button>
        </div>
        ${comparisons(rows, slot, m, f, esc, expanded)}
        <div class="tablewrap"><table class="grid"><thead><tr>
          <th>Market</th><th title="net contracts, this group">Net</th><th title="change over about one week">Δ wk</th><th>Net % OI</th><th>Pct 1y</th><th>Pct 3y</th><th>Pct 5y</th><th>z 3y</th><th title="${flowTitle}">Flow z</th>
          <th>Open interest</th><th>OI Δ wk</th><th title="open interest percentile, 3 years">OI pct 3y</th><th title="spec net (lev funds / managed money), last 52 weekly observations">52 obs spec</th></tr></thead><tbody>
          ${rows.map((r) => {
            const x = g(r); const id = r.key; const isOpen = open.has(id);
            return `<tr class="click" data-id="${esc(id)}"><td><b>${esc(r.key)}</b> <span class="muted small">${esc(r.grp)}</span><div class="muted small">${esc(r.name)} · ${r.d !== m.report_date ? `<span class="pill void">as of ${esc(r.d)}</span>` : esc(r.d)}${!fin(x.net) ? ' <span class="pill void">unavailable</span>' : ''}${coverage(r, gk(r, slot)) ? `<div>${esc(coverage(r, gk(r, slot)))}</div>` : ''}${slot !== 'nc' && slot !== 'cm' ? ` · ${SHORT[gk(r, slot)]}` : ''}</div></td>
              <td class="num"><b>${fmt(x.net, true)}</b>${futNet(x)}${split(x)}</td><td class="num">${fmt(x.chg, true)}<div class="muted small">${esc(weeklyLeg(r))}</div></td><td class="num">${fin(x.poi) ? x.poi.toFixed(1) + '%' : '—'}</td>
              ${pcell(x.p1y, futPct(x, 'p1y'))}${pcell(x.p3y, futPct(x, 'p3y'))}${pcell(x.p5y, futPct(x, 'p5y'))}${zcell(x.z3y)}${zcell(x.fz, x.flow_n)}
              <td class="num">${fmt(r.oi)}</td><td class="num">${fmt(r.oi_chg, true)}</td>${pcell(r.oi_p3y)}<td>${sparse(r, gk(r, 'spec')) ? 'Sparse' : spark(r.spark)}</td></tr>
              ${isOpen ? `<tr class="detail"><td colspan="13" id="cfd-${esc(id)}">${detail(r, esc, historyError)}</td></tr>` : ''}`;
          }).join('') || '<tr><td colspan="13" class="muted">No markets.</td></tr>'}
        </tbody></table></div>
        <p class="note">Source: ${esc(m.source)}. Market list follows the CFTC Positioning Monitor. The CFTC publishes Monday positions on Wednesday and Wednesday positions on Friday, 15:30 New York (Tuesday positions on Friday until 8 Dec 2026); the job checks after every release and daily.</p>`;
      const bind = (sel, key) => el.querySelectorAll(`${sel} button`).forEach((b) => (b.onclick = () => { store(key, b.dataset.v); draw(); }));
      bind('#cfA', 'cftcAsset'); bind('#cfS', 'cftcSlot'); bind('#cfO', 'cftcSort');
      el.querySelector('#cfRefresh').onclick = () => { data = null; hist = null; render(el, deps); };
      el.querySelectorAll('tr.click[data-id]').forEach((tr) => (tr.tabIndex = 0, tr.onclick = () => {
        const id = tr.dataset.id; open.has(id) ? open.delete(id) : open.add(id); draw();
      }));
      const market = row => data.rows.find(r => r.key === row.id && r.d === row.obs_date);
      const show = id => window.MacroDeskAttention.reveal(
        [...el.querySelectorAll('tr.click[data-id]')].find(tr => tr.dataset.id === id));
      attention?.(el.querySelector('[data-attention]'), [f.state !== 'unverified' && {
        built:m.generated,
        match:(row,doc) => doc.report_date === m.report_date && Object.hasOwn(SHORT,row.x.group) &&
          fin(market(row)?.g[row.x.group]?.net),
        lag:row => edition(m).state !== 'ok' || row.obs_date !== m.report_date,
      }], row => {
        // A link from another tab can carry an older report date than this table.
        const r = data.rows.find(r => r.key === row.id), k = r && Object.keys(SLOTS).find(key => gk(r,key) === row.x.group);
        if (!k) return;
        store('cftcSlot',k);
        if (asset !== 'All' && asset !== r.asset) store('cftcAsset',r.asset);
        open.add(r.key);
        draw();
        show(r.key);
      });
      if (focused) show(focused); // a chart can arrive after the jump
      if (!pending && !hist && !historyError && rows.some(r => open.has(r.key))) {
        pending = true;
        (window.MacroDeskRead || fetch)(BASE + 'hist.json?v=' + encodeURIComponent(data.meta.generated), { credentials: 'omit' })
          .then((r) => { if (!r.ok) throw new Error('HTTP ' + r.status); return r.json(); })
          .then((h) => { if (live()) { hist = h; historyError = !h; draw(); } })
          .catch(() => { if (live()) { historyError = true; draw(); } });
      }
    };
    function display() {
      draw();
      stopClock = watch(live, dataAt, () => { dataAt = 0; render(el, deps); }, () => {
        const f = edition(data.meta);
        if (shown.state !== f.state || shown.days !== f.days) draw();
      });
    }
    if (data && Date.now() - dataAt < cacheMs) return display();
    el.innerHTML = '<div class="muted">Loading CFTC positioning…</div>';
    (window.MacroDeskRead || fetch)(BASE + 'cftc.json?t=' + Math.floor(Date.now() / 600000), { credentials: 'omit', cache: 'no-cache' })
      .then((r) => { if (!r.ok) throw new Error('HTTP ' + r.status); return r.json(); })
      .then((d) => { if (!live()) return; data = d; hist = null; dataAt = Date.now(); display(); })
      .catch((e) => { if (live()) el.innerHTML = `<div class="card empty" role="alert">Could not load the CFTC data. Select the tab again to retry.</div>`; });
  }

  window.MacroDeskCftc = { render, freshness, watch, releaseOf };
})();
