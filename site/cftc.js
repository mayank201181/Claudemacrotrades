/* Macro Desk — CFTC tab (12 Dec 2026; twice-weekly COT from 14 Dec 2026). Commitments of Traders, futures only, from the CFTC public API.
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
  let data = null; let dataAt = 0; let hist = null; let gen = 0; const open = new Set();

  const fin = (v) => v != null && Number.isFinite(Number(v));
  const fmt = (v, signed = false) => {
    if (!fin(v)) return '—'; const x = Number(v), a = Math.abs(x), s = signed && x > 0 ? '+' : '';
    return s + (a >= 1e6 ? `${(x / 1e6).toFixed(2)}m` : a >= 1e4 ? `${(x / 1e3).toFixed(1)}k` : x.toFixed(0));
  };
  const z = (v) => (fin(v) ? `${v > 0 ? '+' : ''}${Number(v).toFixed(1)}` : '—');
  const pc = (v) => (fin(v) ? Math.round(v) : '—');
  const ext = (p) => fin(p) && (p >= 90 || p <= 10);
  const pcell = (p) => `<td class="num${ext(p) ? ' ext' : ''}"${ext(p) ? ' style="font-weight:700;color:var(--warn)"' : ''}>${pc(p)}</td>`;
  const zcell = (v) => `<td class="num"${fin(v) && Math.abs(v) >= 2 ? ' style="font-weight:700;color:var(--warn)"' : ''}>${z(v)}</td>`;
  const gk = (r, slot) => SLOTS[slot][r.report];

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
  function freshness(reportDate, now = new Date(Date.now())) {
    let exp = null, rel = null;
    for (let back = 0; back < 21 && !exp; back++) {
      const d = new Date(Date.UTC(now.getUTCFullYear(), now.getUTCMonth(), now.getUTCDate() - back));
      const r = releaseOf(d);
      if (r && r <= now) { exp = d.toISOString().slice(0, 10); rel = r; }
    }
    const start = Date.parse(`${reportDate}T00:00:00Z`);
    if (!exp || !Number.isFinite(start) || start > now || new Date(start).toISOString().slice(0, 10) !== reportDate)
      return { state: 'unverified', exp };
    if (reportDate >= exp) return { state: 'ok', exp };
    for (let step = 1; step <= 14; step++) {
      const missed = releaseOf(new Date(start + step * 86400000));
      if (missed && missed < rel) rel = missed;
    }
    const days = Math.floor((now - rel) / 86400000);
    return { state: (now - rel) / 86400000 > 3.5 ? 'stale' : 'late', exp, days };
  }

  function spark(vals) {
    const v = (vals || []).filter(fin); if (v.length < 3) return '';
    const lo = Math.min(...v, 0), hi = Math.max(...v, 0), w = 80, h = 20, span = hi - lo || 1;
    const y = (x) => (h - 2 - ((x - lo) / span) * (h - 4)).toFixed(1);
    const pts = v.map((x, i) => `${((i / (v.length - 1)) * w).toFixed(1)},${y(x)}`).join(' ');
    return `<svg width="${w}" height="${h}" viewBox="0 0 ${w} ${h}" aria-hidden="true"><line x1="0" x2="${w}" y1="${y(0)}" y2="${y(0)}" stroke="currentColor" opacity=".25"/><polyline points="${pts}" fill="none" stroke="var(--accent)" stroke-width="1.4"/></svg>`;
  }

  // 5-year chart: net of each trader group (left scale) and open interest (shaded, right scale).
  function chart(h, r, groups) {
    if (!h || !h.d) return '<span class="muted">No history.</span>';
    const W = 680, H = 220, L = 46, R = 46, T = 10, B = 22, n = h.d.length;
    const cols = ['var(--accent)', '#eb6834', '#1baf7a', '#6250d6', '#e87ba4'];
    const all = groups.flatMap((g) => (h[g] || []).filter(fin)); if (!all.length) return '';
    const lo = Math.min(...all, 0), hi = Math.max(...all, 0), span = hi - lo || 1;
    const oi = h.oi || [], oiHi = Math.max(...oi.filter(fin), 1);
    const X = (i) => L + (i / Math.max(1, n - 1)) * (W - L - R);
    const Y = (v) => T + (1 - (v - lo) / span) * (H - T - B);
    const YO = (v) => T + (1 - v / oiHi) * (H - T - B);
    const line = (arr) => arr.map((v, i) => (fin(v) ? `${X(i).toFixed(1)},${Y(v).toFixed(1)}` : null)).filter(Boolean).join(' ');
    const oiPath = `M${X(0)},${YO(0)} ` + oi.map((v, i) => `L${X(i).toFixed(1)},${YO(fin(v) ? v : 0).toFixed(1)}`).join(' ') + ` L${X(n - 1)},${YO(0)} Z`;
    const years = []; h.d.forEach((d, i) => { if (i && d.slice(0, 4) !== h.d[i - 1].slice(0, 4)) years.push([i, d.slice(0, 4)]); });
    return `<svg viewBox="0 0 ${W} ${H}" style="width:100%;max-width:${W}px;height:auto" role="img" aria-label="${r.key} net positions, 5 years">
      <path d="${oiPath}" fill="currentColor" opacity=".07"/>
      <line x1="${L}" x2="${W - R}" y1="${Y(0)}" y2="${Y(0)}" stroke="currentColor" opacity=".35"/>
      ${years.map(([i, y]) => `<line x1="${X(i)}" x2="${X(i)}" y1="${T}" y2="${H - B}" stroke="currentColor" opacity=".08"/><text x="${X(i) + 2}" y="${H - 6}" font-size="10" fill="currentColor" opacity=".6">${y}</text>`).join('')}
      <text x="2" y="${T + 8}" font-size="10" fill="currentColor" opacity=".6">${fmt(hi)}</text><text x="2" y="${H - B}" font-size="10" fill="currentColor" opacity=".6">${fmt(lo)}</text>
      <text x="${W - R + 4}" y="${T + 8}" font-size="10" fill="currentColor" opacity=".45">OI ${fmt(oiHi)}</text>
      ${groups.map((g, k) => (h[g] ? `<polyline points="${line(h[g])}" fill="none" stroke="${cols[k % cols.length]}" stroke-width="${k ? 1.2 : 1.8}"/>` : '')).join('')}
    </svg><div class="small">${groups.map((g, k) => `<span style="color:${cols[k % cols.length]}">■</span> ${SHORT[g]}`).join(' &nbsp; ')} &nbsp; <span class="muted">shaded: open interest</span></div>`;
  }

  function detail(r, esc) {
    const order = r.report === 'tff' ? ['lev', 'am', 'dealer', 'nc', 'cm'] : ['mm', 'pm', 'sd', 'nc', 'cm'];
    const rows = order.filter((k) => r.g[k]).map((k) => { const g = r.g[k]; return `<tr><td>${SHORT[k]}</td><td class="num">${fmt(g.long)}</td><td class="num">${fmt(g.short)}</td><td class="num"><b>${fmt(g.net, true)}</b></td><td class="num">${fmt(g.chg, true)}</td><td class="num">${fmt(g.chg_last, true)}</td><td class="num">${fin(g.poi) ? g.poi.toFixed(1) + '%' : '—'}</td>${pcell(g.poi_p3y)}${pcell(g.p1y)}${pcell(g.p3y)}${pcell(g.p5y)}${zcell(g.z1y)}${zcell(g.z3y)}${zcell(g.z5y)}${zcell(g.fz)}</tr>`; }).join('');
    const h = hist && hist[r.key];
    return `<div class="tablewrap"><table class="grid"><thead><tr><th>Group</th><th>Long</th><th>Short</th><th>Net</th><th title="change over about one week">Δ wk</th><th title="change since the previous report">Δ last</th><th>Net % OI</th><th title="percentile of net % OI, 3 years">%OI pct 3y</th><th>Pct 1y</th><th>Pct 3y</th><th>Pct 5y</th><th>z 1y</th><th>z 3y</th><th>z 5y</th><th title="one-week change over the 3-year standard deviation of weekly changes">Flow z</th></tr></thead><tbody>${rows}</tbody></table></div>
      <div class="muted small" style="margin:4px 0 8px">${esc(r.name)} · CFTC code <span class="mono">${esc(r.code)}</span> · ${esc(r.note || 'long = long the contract')} · OI ${fmt(r.oi)} (${fmt(r.oi_chg, true)} wk, ${fmt(r.oi_chg_last, true)} since last report; pct 1y ${pc(r.oi_p1y)}, 3y ${pc(r.oi_p3y)}, 5y ${pc(r.oi_p5y)})${r.key.startsWith('UST') || ['ULTRA', 'BOND', 'ULTRA10'].includes(r.key) ? ' · leveraged funds in Treasury futures are mostly the cash-futures basis trade (short futures against long cash), not a view on yields; asset managers hold the other side' : ''}</div>
      ${h ? chart(h, r, order.filter((k) => h[k])) : '<span class="muted">Loading 5-year chart…</span>'}`;
  }

  function render(el, deps) {
    const { esc, store, active } = deps;
    const my = ++gen; const live = () => gen === my && active();
    const draw = () => {
      if (!live() || !data) return;
      const asset = ASSETS.includes(store('cftcAsset')) ? store('cftcAsset') : 'All';
      const slot = SLOTS[store('cftcSlot')] ? store('cftcSlot') : 'spec';
      const sort = ['mkt', 'ext', 'flow'].includes(store('cftcSort')) ? store('cftcSort') : 'mkt';
      const m = data.meta; const f = freshness(m.report_date);
      let rows = data.rows.filter((r) => asset === 'All' || r.asset === asset);
      const g = (r) => r.g[gk(r, slot)] || {};
      if (sort === 'ext') rows = rows.slice().sort((a, b) => Math.abs((g(b).p3y ?? 50) - 50) - Math.abs((g(a).p3y ?? 50) - 50));
      if (sort === 'flow') rows = rows.slice().sort((a, b) => Math.abs(g(b).fz ?? 0) - Math.abs(g(a).fz ?? 0));
      const specExt = data.rows.filter((r) => ext((r.g[gk(r, 'spec')] || {}).p3y));
      const ncExt = data.rows.filter((r) => ext((r.g.nc || {}).p3y));
      const flows = data.rows.filter((r) => Math.abs((r.g[gk(r, 'spec')] || {}).fz ?? 0) >= 2);
      const stat = (k, v, s) => `<div class="stat"><div class="k">${k}</div><div class="v">${v}</div><div class="s">${s}</div></div>`;
      const fresh = f.state === 'ok' ? `positions ${dow(m.report_date)} ${esc(m.report_date)} · current · ${m.cadence === 'semiweekly' ? 'twice weekly (Mon out Wed, Wed out Fri)' : 'weekly'}`
        : f.state === 'late' ? `<span class="pill open">LATE</span> expected ${dow(f.exp)} ${esc(f.exp)} report; a US holiday can push the release a day or two`
        : `<span class="pill missed">STALE by ${f.days} days</span> expected ${dow(f.exp)} ${esc(f.exp)} report`;
      const names = (list) => esc(list.slice(0, 6).map((r) => r.key).join(', ')) + (list.length > 6 ? '…' : '');
      el.innerHTML = `
        <div class="analytics">
          ${stat('COT report date', esc(m.report_date), fresh)}
          ${stat('Spec extremes (3y)', specExt.length, specExt.length ? names(specExt) : 'none at the 90th/10th percentile')}
          ${stat('Legacy spec extremes (3y)', ncExt.length, ncExt.length ? names(ncExt) : 'none')}
          ${stat('Big weekly spec flows', flows.length, flows.length ? names(flows) : 'no |flow z| ≥ 2 this week')}
        </div>
        ${m.lagging && m.lagging.length ? `<p class="note"><span class="pill void">LAGGING</span> ${esc(m.lagging.join(', '))} not in the latest report.</p>` : ''}
        <p class="note">Futures only. Net = longs minus shorts in contracts; long means long the contract (currency futures are the currency against USD, so long JPY = short USDJPY; DXY long = long USD; Treasury futures long = yields lower). Since 14 Dec 2026 the CFTC reports twice a week (Monday and Wednesday positions); history before that is Tuesdays. To keep the history comparable, percentiles and z-scores rank the newest net against one report per week over the last 52 / 156 / 260 weeks (0 = window low, 100 = high); Δ wk is the change over about one week, Δ last the change since the previous report (in the row detail); flow z is the one-week change against the 3-year spread of weekly changes; charts plot one point per week. Bold amber = at or beyond the 90th/10th percentile or |z| ≥ 2. Commodities have no TFF report, so their "spec" is managed money (Disaggregated). Tap a row for every trader group and a 5-year chart.</p>
        <div class="toolbar" style="margin-top:10px;flex-wrap:wrap;gap:6px">
          <div class="seg" id="cfA">${ASSETS.map((a) => `<button data-v="${a}" class="${a === asset ? 'active' : ''}">${a}</button>`).join('')}</div>
          <div class="seg" id="cfS">${Object.entries(SLOTS).map(([k, s]) => `<button data-v="${k}" class="${k === slot ? 'active' : ''}" title="${esc(s.lbl)}">${esc({ spec: 'Lev funds / MM', inst: 'Asset mgr / Producer', dealer: 'Dealer / Swap', nc: 'Legacy spec', cm: 'Legacy comm' }[k])}</button>`).join('')}</div>
          <div class="seg" id="cfO"><button data-v="mkt" class="${sort === 'mkt' ? 'active' : ''}">by market</button><button data-v="ext" class="${sort === 'ext' ? 'active' : ''}" title="furthest from the 3-year median first">most extreme</button><button data-v="flow" class="${sort === 'flow' ? 'active' : ''}" title="largest |flow z| first">biggest flow</button></div>
          <span class="muted small">${rows.length} markets · ${esc(SLOTS[slot].lbl)} · built ${esc(new Date(m.generated).toLocaleString('en-GB', { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit', timeZone: 'Asia/Singapore' }))} SGT</span>
          <button id="cfRefresh" class="ghost small">Refresh</button>
        </div>
        <div class="tablewrap"><table class="grid"><thead><tr>
          <th>Market</th><th title="net contracts, this group">Net</th><th title="change over about one week">Δ wk</th><th>Net % OI</th><th>Pct 1y</th><th>Pct 3y</th><th>Pct 5y</th><th>z 3y</th><th title="one-week change over the 3-year standard deviation of weekly changes">Flow z</th>
          <th>Open interest</th><th>OI Δ wk</th><th title="open interest percentile, 3 years">OI pct 3y</th><th title="spec net (lev funds / managed money), last 52 weeks">52w spec</th></tr></thead><tbody>
          ${rows.map((r) => {
            const x = g(r); const id = r.key; const isOpen = open.has(id);
            return `<tr class="click" data-id="${esc(id)}"><td><b>${esc(r.key)}</b> <span class="muted small">${esc(r.grp)}</span><div class="muted small">${esc(r.name)}${r.d !== m.report_date ? ` · <span class="pill void">as of ${esc(r.d)}</span>` : ''}${slot !== 'nc' && slot !== 'cm' ? ` · ${SHORT[gk(r, slot)]}` : ''}</div></td>
              <td class="num"><b>${fmt(x.net, true)}</b></td><td class="num">${fmt(x.chg, true)}</td><td class="num">${fin(x.poi) ? x.poi.toFixed(1) + '%' : '—'}</td>
              ${pcell(x.p1y)}${pcell(x.p3y)}${pcell(x.p5y)}${zcell(x.z3y)}${zcell(x.fz)}
              <td class="num">${fmt(r.oi)}</td><td class="num">${fmt(r.oi_chg, true)}</td>${pcell(r.oi_p3y)}<td>${spark(r.spark)}</td></tr>
              ${isOpen ? `<tr class="detail"><td colspan="13" id="cfd-${esc(id)}">${detail(r, esc)}</td></tr>` : ''}`;
          }).join('') || '<tr><td colspan="13" class="muted">No markets.</td></tr>'}
        </tbody></table></div>
        <p class="note">Source: ${esc(m.source)}. Market list follows the CFTC Positioning Monitor. The CFTC publishes Monday positions on Wednesday and Wednesday positions on Friday, 15:30 New York (Tuesday positions on Friday until 8 Dec 2026); the job checks after every release and daily.</p>`;
      const bind = (sel, key) => el.querySelectorAll(`${sel} button`).forEach((b) => (b.onclick = () => { store(key, b.dataset.v); draw(); }));
      bind('#cfA', 'cftcAsset'); bind('#cfS', 'cftcSlot'); bind('#cfO', 'cftcSort');
      el.querySelector('#cfRefresh').onclick = () => { data = null; hist = null; render(el, deps); };
      el.querySelectorAll('tr.click[data-id]').forEach((tr) => (tr.onclick = () => {
        const id = tr.dataset.id; open.has(id) ? open.delete(id) : open.add(id); draw();
        if (open.has(id) && !hist) {
          fetch(BASE + 'hist.json?v=' + encodeURIComponent(data.meta.generated), { credentials: 'omit' })
            .then((r) => { if (!r.ok) throw new Error('HTTP ' + r.status); return r.json(); })
            .then((h) => { hist = h; draw(); })
            .catch((e) => { const c = el.querySelector(`#cfd-${CSS.escape(id)}`); if (c) c.insertAdjacentHTML('beforeend', `<div class="muted small">Chart unavailable: ${esc(e.message || e)}</div>`); });
        }
      }));
    };
    if (data && Date.now() - dataAt < 30 * 60 * 1000) return draw();
    el.innerHTML = '<div class="muted">Loading CFTC positioning…</div>';
    fetch(BASE + 'cftc.json?t=' + Math.floor(Date.now() / 600000), { credentials: 'omit', cache: 'no-cache' })
      .then((r) => { if (!r.ok) throw new Error('HTTP ' + r.status); return r.json(); })
      .then((d) => { data = d; dataAt = Date.now(); draw(); })
      .catch((e) => { if (live()) el.innerHTML = `<div class="card empty">Could not load the CFTC data: ${esc(e.message || e)}</div>`; });
  }

  window.MacroDeskCftc = { render, freshness };
})();
