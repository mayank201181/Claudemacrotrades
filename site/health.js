/* Macro Desk — behind-tab marker (13 Dec 2026). The GitHub job "Desk health" (scripts/desk_health.py, twice an
   hour) checks every GitHub-fed tab against the session it should carry, re-runs a job that is behind and publishes
   health-data/health.json (dates, counts and series ids only). The owner asked for no extra tab: this file only
   puts "⚠" on the button of a tab that is behind, with the reason in its tooltip. Tabs that are current are left
   exactly as they are; lines lagging inside a current tab are labelled by the tab itself. */
(() => {
  const URL_ = 'https://raw.githubusercontent.com/mayank201181/Claudemacrotrades/health-data/health.json';
  const KEY = { Technicals: 'technicals', Hybrid: 'hybrid', Vol: 'vol', Drivers: 'drivers', Countries: 'countries', CFTC: 'cftc', History: 'history', Trend: 'trend' };

  function mark(d) {
    for (const t of d.tabs || []) {
      const b = document.querySelector(`#mainTabs button[data-tab="${KEY[t.tab]}"]`);
      if (!b) continue;
      if (b.dataset.label == null) b.dataset.label = b.textContent;
      const behind = t.status === 'fail';
      b.textContent = behind ? `${b.dataset.label} ⚠` : b.dataset.label;
      b.title = behind
        ? `Behind: data as of ${t.as_of || 'unknown'}, due ${t.expected || '?'}${t.error ? ` (${t.error})` : ''}.${t.repair ? ' A re-run has been started automatically.' : ''} Checked ${d.checked_sgt} SGT.`
        : '';
      b.style.color = behind ? 'var(--bad, #c62828)' : '';
      if (t.tab === 'History') {
        const count = Number.isInteger(t.stale) ? t.stale + ' stale' : 'stale count unavailable';
        if (behind || t.status === 'warn') {
          b.textContent += behind ? ' · ' + count : ' ⚠ ' + count;
          b.style.color = behind ? 'var(--neg)' : 'var(--warn)';
        }
        b.title += (behind ? ' Last count: ' : '') + count + (t.failed ? ' · ' + t.failed + ' failed' : '');
      }
    }
  }

  async function load() {
    const r = await fetch(`${URL_}?t=${Date.now()}`, { cache: 'no-store' });
    if (!r.ok) return;
    mark(await r.json());
  }
  const boot = () => { load().catch(() => {}); setInterval(() => load().catch(() => {}), 15 * 60e3); };
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', boot); else boot();
  window.MacroDeskHealth = { load, mark };
})();
