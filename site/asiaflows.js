/* Macro Desk — Asia flows tab (16 Dec 2026). Daily and weekly portfolio flows for Korea, Taiwan, Hong Kong, Vietnam, the Philippines, India and Japan in
   USD mn, each against its own history (rolling sums, percentiles, YTD vs last year, the currency over the same
   window). The GitHub job asiaflows/build.py publishes to the asiaflows-data branch; this file only reads and draws.
   Owner's rule: no raw level on its own. app.js calls MacroDeskAsiaFlows.render(el, deps). */
(() => {
  const URL_ = 'https://raw.githubusercontent.com/mayank201181/Claudemacrotrades/asiaflows-data/asiaflows.json';
  let data = null; let dataAt = 0; let gen = 0; const open = new Set(['kr_foreign_kospi']);

  const fin = (v) => v != null && Number.isFinite(Number(v));
  const usd = (v) => (!fin(v) ? '—' : Math.abs(v) >= 1000 ? `${v > 0 ? '+' : ''}${(v / 1000).toFixed(2)}bn` : `${v > 0 ? '+' : ''}${Math.round(v)}m`);
  const tone = (v) => (!fin(v) || v === 0 ? '' : v > 0 ? 'color:var(--pos)' : 'color:var(--neg)');
  const ext = (p) => fin(p) && (p >= 90 || p <= 10);
  const pcell = (p) => `<td class="num"${ext(p) ? ' style="font-weight:700;color:var(--warn)"' : ''}>${fin(p) ? Math.round(p) : '—'}</td>`;
  const vcell = (v) => `<td class="num" style="${tone(v)}">${usd(v)}</td>`;

  // Freshness is decided by the job against each publisher's own calendar (latest session it should have printed,
  // exchange holidays and observed closed days); the file itself is stale when the job has not run for 12 hours.
  function fresh(p, builtAt) {
    if (!p.as_of) return { ok: false, txt: 'no data' };
    if (Date.now() - Date.parse(builtAt) > 12 * 3600 * 1000) return { ok: false, txt: `${p.as_of} (job not run for 12h)` };
    return p.overdue ? { ok: false, txt: `${p.as_of}, ${p.overdue} behind` } : { ok: true, txt: p.as_of };
  }

  // Bars = each day's (week's) net flow; line = rolling sum (20 days / 4 weeks) on its own scale.
  function chart(p) {
    const h = p.hist; if (!h || !h.d || h.d.length < 3) return '<span class="muted small">No history yet.</span>';
    const W = 680, H = 210, L = 52, R = 52, T = 10, B = 22, n = h.d.length;
    const bw = Math.max(1, (W - L - R) / n - 0.6);
    const X = (i) => L + (i / Math.max(1, n - 1)) * (W - L - R - bw);
    const vs = h.v.filter(fin), ms = h.mid.filter(fin);
    const vlo = Math.min(0, ...vs), vhi = Math.max(0, ...vs), mlo = Math.min(0, ...ms), mhi = Math.max(0, ...ms);
    const Y = (v) => T + (1 - (v - vlo) / ((vhi - vlo) || 1)) * (H - T - B);
    const Ym = (v) => T + (1 - (v - mlo) / ((mhi - mlo) || 1)) * (H - T - B);
    const bars = h.v.map((v, i) => (fin(v) ? `<rect x="${X(i).toFixed(1)}" y="${Math.min(Y(v), Y(0)).toFixed(1)}" width="${bw.toFixed(1)}" height="${Math.abs(Y(v) - Y(0)).toFixed(1)}" fill="${v >= 0 ? 'var(--pos)' : 'var(--neg)'}" opacity=".55"/>` : '')).join('');
    let path = '', pen = false; h.mid.forEach((v, i) => { if (fin(v)) { path += `${pen ? 'L' : 'M'}${(X(i) + bw / 2).toFixed(1)},${Ym(v).toFixed(1)} `; pen = true; } else pen = false; });
    const marks = []; h.d.forEach((d, i) => { if (i && d.slice(0, 7) !== h.d[i - 1].slice(0, 7) && (p.freq === 'weekly' ? d.slice(5, 7) === '01' : ['01', '04', '07', '10'].includes(d.slice(5, 7)))) marks.push([i, d.slice(0, 7)]); });
    const lab = p.freq === 'daily' ? '20-day sum' : '4-week sum';
    return `<svg viewBox="0 0 ${W} ${H}" style="width:100%;max-width:${W}px;height:auto" role="img">
      <line x1="${L}" x2="${W - R}" y1="${Y(0)}" y2="${Y(0)}" stroke="currentColor" opacity=".35"/>
      ${marks.map(([i, m]) => `<line x1="${X(i)}" x2="${X(i)}" y1="${T}" y2="${H - B}" stroke="currentColor" opacity=".08"/><text x="${X(i) + 2}" y="${H - 6}" font-size="10" fill="currentColor" opacity=".6">${m}</text>`).join('')}
      ${bars}<path d="${path}" fill="none" stroke="var(--accent)" stroke-width="1.8"/>
      <text x="2" y="${T + 8}" font-size="10" fill="currentColor" opacity=".6">${usd(vhi)}</text><text x="2" y="${H - B}" font-size="10" fill="currentColor" opacity=".6">${usd(vlo)}</text>
      <text x="${W - R + 3}" y="${T + 8}" font-size="10" fill="var(--accent)">${usd(mhi)}</text><text x="${W - R + 3}" y="${H - B}" font-size="10" fill="var(--accent)">${usd(mlo)}</text>
    </svg><div class="small"><span style="color:var(--pos)">■</span>/<span style="color:var(--neg)">■</span> ${p.freq === 'daily' ? 'daily' : 'weekly'} net (left scale) &nbsp; <span style="color:var(--accent)">■</span> ${lab} (right scale)</div>`;
  }

  function row(p, esc, builtAt) {
    const f = fresh(p, builtAt); const isOpen = open.has(p.id);
    if (p.error) return `<tr><td><b>${esc(p.name)}</b></td><td colspan="8" class="muted small">Unavailable this run: ${esc(p.error)}</td></tr>`;
    const fxs = p.fx_sign ? (fin(p.fx_chg_mid) ? `<td class="num" title="% change in ${esc(p.ccy)} per USD over the same window; + = ${esc(p.ccy)} weaker">${p.fx_chg_mid > 0 ? '+' : ''}${p.fx_chg_mid.toFixed(1)}%</td>` : '<td class="num">—</td>') : '<td class="num muted">n/a</td>';
    const unit = p.freq === 'daily' ? 'd' : 'w';
    return `<tr class="click" data-id="${esc(p.id)}"><td><b>${esc(p.name)}</b><div class="muted small">${esc(p.country)} · ${p.freq} · ${p.fx_sign > 0 ? `inflow for ${esc(p.ccy)}` : p.fx_sign < 0 ? `outflow from ${esc(p.ccy)}` : 'domestic, not an FX flow'}</div></td>
      <td class="small"${p.expected ? ` title="latest print expected: ${esc(p.expected)}"` : ''}>${f.ok ? esc(f.txt) : `<span class="pill missed">${esc(f.txt)}</span>`}</td>
      ${vcell(p.last)}${vcell(p.sum_short)}${vcell(p.sum_mid)}${pcell(p.pct_mid)}${vcell(p.sum_long)}${pcell(p.pct_long)}${fxs}</tr>
      <tr><td colspan="9" class="small muted" style="border-top:0;padding-top:0">${esc(p.read || '')}${p.backlog ? ` · still filling history (${p.backlog} days to go)` : ''}${p.warning ? ` · <span class="pill missed">failed this run: ${esc(p.warning)}</span>` : ''}</td></tr>
      ${isOpen ? `<tr class="detail"><td colspan="9">${chart(p)}<p class="note">${esc(p.why)} History since ${esc(p.hist_start)} (${p.n_obs} ${unit === 'd' ? 'days' : 'weeks'}); percentiles rank the rolling sum against every same-length window in that history. YTD ${usd(p.ytd)}${fin(p.ytd_prev) ? `, same point last year ${usd(p.ytd_prev)}` : ''}. <span class="muted">Source: <a href="${esc(p.url)}" target="_blank" rel="noopener">${esc(p.source)}</a>.</span></p></td></tr>` : ''}`;
  }

  function render(el, deps) {
    const { esc, active } = deps;
    const my = ++gen; const live = () => gen === my && active();
    const draw = () => {
      if (!live() || !data) return;
      const built = new Date(data.built_at).toLocaleString('en-GB', { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit', timeZone: 'Asia/Singapore' });
      const countries = [...new Set(data.series.map((p) => p.country))];
      const head = (fq) => `<th>Flow</th><th>As of</th><th>Latest ${fq === 'daily' ? 'day' : 'week'}</th><th>${fq === 'daily' ? '5d' : '1w'}</th><th>${fq === 'daily' ? '20d' : '4w'}</th><th title="percentile of the rolling sum against its own history">Pct</th><th>${fq === 'daily' ? '60d' : '13w'}</th><th>Pct</th><th title="% change in local currency per USD over the same window as the middle sum; + = local currency weaker">FX same window</th>`;
      el.innerHTML = `
        <p class="note">Who is buying and selling Asian assets, in USD mn (positive = net buying). Every flow is read against its own history: rolling sums with their percentile since the series starts, YTD against the same point last year, and the currency's move over the same window so you can see whether price and flow agree. Inflows (foreigners buying local assets) support the local currency; residents buying abroad (Japan) weigh on it. Korea retail and institutions are the domestic other side, not FX flows. Amber percentiles are at or beyond the 90th/10th. Tap a row for the chart. Descriptive only: not tested here as a trading signal.</p>
        <div class="toolbar" style="margin-top:6px"><span class="muted small">${data.series.length} flows · built ${esc(built)} SGT${data.errors && data.errors.length ? ` · <span class="pill missed">failed this run: ${esc(data.errors.join(', '))}</span>` : ''}</span> <button id="afRefresh" class="ghost small">Refresh</button></div>
        ${countries.map((c) => { const ps = data.series.filter((p) => p.country === c); const fq = ps[0].freq;
          return `<h3 style="margin:14px 0 4px">${esc(c)}</h3><div class="tablewrap"><table class="grid"><thead><tr>${head(fq)}</tr></thead><tbody>${ps.map((p) => row(p, esc, data.built_at)).join('')}</tbody></table></div>`; }).join('')}
        ${(data.gaps || []).map((g) => `<p class="note muted small">Not shown: ${esc(g)}</p>`).join('')}`;
      el.querySelector('#afRefresh').onclick = () => { data = null; render(el, deps); };
      el.querySelectorAll('tr.click[data-id]').forEach((tr) => (tr.onclick = () => { const id = tr.dataset.id; open.has(id) ? open.delete(id) : open.add(id); draw(); }));
    };
    if (data && Date.now() - dataAt < 30 * 60 * 1000) return draw();
    el.innerHTML = '<div class="muted">Loading Asia flows…</div>';
    fetch(URL_ + '?t=' + Math.floor(Date.now() / 600000), { credentials: 'omit', cache: 'no-cache' })
      .then((r) => { if (!r.ok) throw new Error('HTTP ' + r.status); return r.json(); })
      .then((d) => { data = d; dataAt = Date.now(); draw(); })
      .catch((e) => { if (live()) el.innerHTML = `<div class="card empty">Could not load Asia flows: ${esc(e.message || e)}</div>`; });
  }

  window.MacroDeskAsiaFlows = { render, fresh };
})();
