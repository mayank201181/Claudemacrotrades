/* Macro Desk — behind-tab marker (13 Dec 2026). The GitHub job "Desk health" (scripts/desk_health.py, twice an
   hour) checks every GitHub-fed tab against the session it should carry, re-runs a job that is behind and publishes
   health-data/health.json (dates, counts and series ids only). The owner asked for no extra tab: this file only
   puts "⚠" on the button of a tab that is behind, with the reason in its tooltip. Tabs that are current are left
   exactly as they are; lines lagging inside a current tab are labelled by the tab itself. */
(() => {
  const URL_ = 'https://raw.githubusercontent.com/mayank201181/Claudemacrotrades/health-data/health.json';
  const KEY = { Technicals: 'technicals', Hybrid: 'hybrid', Vol: 'vol', Drivers: 'drivers', Countries: 'countries', CFTC: 'cftc', History: 'history', Trend: 'trend', 'Alt data': 'altdata', 'Asia flows': 'asiaflows' };
  const SOURCES = {
    asianbondsonline: 'AsianBondsOnline', asx_rba: 'ASX / RBA', bcb: 'BCB', bnm: 'Bank Negara Malaysia',
    boc: 'Bank of Canada', boe: 'Bank of England', bot: 'Bank of Thailand', bundesbank: 'Bundesbank',
    cboe: 'Cboe', cfets: 'CFETS', chinabond: 'ChinaBond', dtcc_forwards: 'DTCC forwards',
    dtcc_swaps: 'DTCC swaps', dtcc_vol: 'DTCC FX volatility', dukascopy: 'Dukascopy', ecb: 'ECB',
    eia: 'EIA', fred: 'FRED', fx_cross: 'FX crosses', investing: 'Investing.com', mas: 'MAS', mnb: 'MNB',
    mof: 'Japan MoF', norges: 'Norges Bank', rba: 'RBA', rbnz: 'RBNZ', riksbank: 'Sveriges Riksbank',
    snb: 'SNB', treasury: 'US Treasury', westmetall: 'Westmetall / LME', yahoo: 'Yahoo Finance',
    yahoo_hourly: 'Yahoo hourly FX', yield_difference: 'Yield spreads', other: 'Other'
  };

  function historyCounts(t) {
    const stale = Number.isSafeInteger(t.stale) && t.stale >= 0 ? t.stale : null;
    const failed = Number.isSafeInteger(t.failed) && t.failed > 0 ? t.failed : 0;
    const details = [stale ? stale + ' stale' : '', failed ? failed + ' failed' : '']
      .filter(Boolean).join(' · ') || (stale === null ? 'Count unavailable' : '0 stale');
    // Older runs lack the overlap count. Keep their two figures separate.
    const distinct = Number.isSafeInteger(t.affected) && t.affected >= Math.max(stale, failed)
      && t.affected <= stale + failed;
    const label = distinct && stale && failed ? t.affected + ' affected' : details;
    const sources = distinct ? Object.entries(t.top_sources || {})
      .filter(([key,n]) => Object.hasOwn(SOURCES, key) && Number.isSafeInteger(n) && n > 0 && n <= t.affected)
      .sort((a,b) => b[1] - a[1]).slice(0, 3).map(([key,n]) => SOURCES[key] + ' (' + n + ')') : [];
    const title = (label === details ? details : label + ' · ' + details)
      + (sources.length ? '. Top sources · ' + sources.join(', ') : '');
    return {label, title};
  }

  function mark(d) {
    // Flows is a section of Drivers. Preserve an independent failure of either feed.
    const flows = (d.tabs || []).find(t => t.tab === 'Flows' && t.status === 'fail');
    for (const t of d.tabs || []) {
      if (t.tab === 'Flows') continue;
      const b = document.querySelector(`#mainTabs button[data-tab="${KEY[t.tab]}"]`);
      if (!b) continue;
      if (b.dataset.label == null) b.dataset.label = b.textContent;
      const flowIssue = t.tab === 'Drivers' && flows;
      const behind = t.status === 'fail' || flowIssue;
      b.textContent = behind ? `${b.dataset.label} ⚠` : b.dataset.label;
      b.title = t.status === 'fail'
        ? `Behind: data as of ${t.as_of || 'unknown'}, due ${t.expected || '?'}${t.error ? ` (${t.error})` : ''}.${t.repair ? ' A re-run has been started automatically.' : ''} Checked ${d.checked_sgt} SGT.`
        : '';
      if (flowIssue) {
        b.title += (b.title ? ' ' : '') + `Foreign flows: ${flows.error || 'behind'}. Data as of ${flows.as_of || 'unknown'}. Checked ${d.checked_sgt} SGT.`;
      }
      b.style.color = behind ? 'var(--bad, #c62828)' : '';
      if (t.tab === 'History') {
        const count = historyCounts(t);
        // Owner's ask (13 Dec 2026): series counts never go on the button. The History tab lists stale and
        // failed series at the bottom of its own page. Only a History job that is itself behind keeps the plain ⚠.
        b.title += (behind ? ' Last count: ' : '') + count.title;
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
