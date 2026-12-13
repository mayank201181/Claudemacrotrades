/* Macro Desk — Health tab (13 Dec 2026, owner's ask: the app is his one daily place, so every tab must be
   verifiably current). The GitHub job "Desk health" (scripts/desk_health.py, twice an hour) checks every
   GitHub-fed tab against the session it should carry, re-runs a job that is behind and publishes
   health-data/health.json (dates, counts and series ids only). This file reads and draws it, and marks the
   Health tab button when any tab is behind. app.js calls MacroDeskHealth.render(el, deps). */
(() => {
  const URL_ = 'https://raw.githubusercontent.com/mayank201181/Claudemacrotrades/health-data/health.json';
  let data = null; let at = 0;
  const COLOR = { ok: 'var(--good, #2e7d32)', warn: 'var(--warn, #b26a00)', fail: 'var(--bad, #c62828)' };
  const WORD = { ok: 'current', warn: 'current, with gaps', fail: 'BEHIND' };

  async function load(force) {
    if (!force && data && Date.now() - at < 5 * 60e3) return data;
    const r = await fetch(`${URL_}?t=${Date.now()}`, { cache: 'no-store' });
    if (!r.ok) throw new Error(`health.json HTTP ${r.status}`);
    data = await r.json(); at = Date.now();
    return data;
  }

  // How old the check itself is: the job runs twice an hour, so over 3 hours means the watchdog is not running.
  const ageH = (d) => (Date.now() - Date.parse(d.checked_utc)) / 3.6e6;

  function mark(d) {
    const b = document.querySelector('#mainTabs button[data-tab="health"]');
    if (!b) return;
    const bad = d.status === 'fail' || ageH(d) > 3;
    b.textContent = bad ? 'Health ⚠' : 'Health';
    b.style.color = bad ? COLOR.fail : '';
  }

  const list = (esc, items, n = 12) => (items && items.length
    ? `<ul class="small" style="margin:.2em 0 .6em 1.1em;padding:0">${items.slice(0, n).map((x) => `<li>${esc(x)}</li>`).join('')}${items.length > n ? `<li class="muted">… ${items.length - n} more</li>` : ''}</ul>` : '');

  function detail(t, esc) {
    const parts = [];
    if (t.error) parts.push(`<div class="small" style="color:${COLOR.fail}">${esc(t.error)}</div>`);
    if (t.stale_unexplained?.length) parts.push(`<div class="small">Stale beyond the known publisher lags:</div>${list(esc, t.stale_unexplained)}`);
    if (Array.isArray(t.stale) && t.stale.length) parts.push(`<div class="small">Behind:</div>${list(esc, t.stale)}`);
    if (t.lagging?.length) parts.push(`<div class="small">Lagging markets:</div>${list(esc, t.lagging)}`);
    if (t.fetch_failed) {
      const by = Object.entries(t.fetch_failed_by_country || {}).map(([c, xs]) => `${c}: ${xs.join('; ')}`);
      parts.push(`<div class="small">${t.fetch_failed} headline lines failed their last fetch (the page shows the last good value, marked "kept"):</div>${list(esc, by, 30)}`);
    }
    if (t.overdue_prints) parts.push(`<div class="small">${t.overdue_prints} headline lines look a release behind their usual lag:</div>${list(esc, t.overdue, 20)}`);
    if (t.market_stale_unexplained?.length) parts.push(`<div class="small">Market lines stale beyond the known lags:</div>${list(esc, t.market_stale_unexplained)}`);
    return parts.join('');
  }

  async function render(el, deps) {
    const { esc, active } = deps;
    el.innerHTML = '<div class="muted">Loading desk health…</div>';
    let d;
    try { d = await load(); } catch (e) {
      if (active()) el.innerHTML = `<div class="ti-lag">Desk health file unavailable (${esc(e.message)}). The check runs on GitHub twice an hour.</div>`;
      return;
    }
    if (!active()) return;
    mark(d);
    const old = ageH(d) > 3;
    const rows = d.tabs.map((t) => `<tr>
        <td><b>${esc(t.tab)}</b></td>
        <td style="color:${COLOR[t.status] || ''};font-weight:700">${esc(WORD[t.status] || t.status)}</td>
        <td class="num">${esc(t.as_of || '—')}</td><td class="num">${esc(t.expected || '—')}</td>
        <td class="small">${t.repair ? `re-run: ${esc(t.repair)}` : ''}${t.note ? `<span class="muted">${esc(t.note)}</span>` : ''}</td></tr>
      ${detail(t, esc) ? `<tr><td></td><td colspan="4">${detail(t, esc)}</td></tr>` : ''}`).join('');
    const today = (d.repairs || []).filter((x) => x.sgt_date === d.checked_sgt.slice(0, 10));
    el.innerHTML = `
      <div class="small" style="margin-bottom:.6em">Checked ${esc(d.checked_sgt)} SGT · prices due as of the ${esc(d.expected_session)} close ·
        overall <b style="color:${COLOR[d.status]}">${esc(WORD[d.status] || d.status)}</b>
        ${old ? `<b class="ti-lag"> · this check is ${Math.floor(ageH(d))} h old: the watchdog itself has not run</b>` : ''}
        · <a href="#" id="hlRefresh">refresh</a></div>
      ${d.failing_jobs?.length ? `<div class="ti-lag" role="alert">Failed job runs: ${list(esc, d.failing_jobs)}</div>` : ''}
      <table class="tbl"><thead><tr><th>Tab</th><th>State</th><th class="num">Data as of</th><th class="num">Expected</th><th>Notes</th></tr></thead>
      <tbody>${rows}</tbody></table>
      ${today.length ? `<div class="small" style="margin-top:.6em">Repairs today: ${list(esc, today.map((x) => `${x.utc.slice(11, 16)} UTC ${x.workflow}: ${x.result}`))}</div>` : ''}
      <div class="muted small" style="margin-top:.8em">Themes, Trades, Grok and Positioning come from the database and are checked by the morning email check (07:55 SGT), which writes only when something is wrong.
      "Current, with gaps" means the tab carries the due session but some lines lag; the tab itself labels them.</div>`;
    el.querySelector('#hlRefresh').onclick = (e) => { e.preventDefault(); data = null; render(el, deps); };
  }

  // Mark the tab button as soon as the page loads, so a behind tab is visible from any view.
  const boot = () => load().then(mark).catch(() => {});
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', boot); else boot();
  window.MacroDeskHealth = { render, load };
})();
