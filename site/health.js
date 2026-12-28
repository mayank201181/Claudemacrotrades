/* Macro Desk — behind-tab marker (13 Dec 2026). The GitHub job "Desk health" (scripts/desk_health.py, twice an
   hour) checks every GitHub-fed tab against the session it should carry, re-runs a job that is behind and publishes
   health-data/health.json (dates, counts and series ids only). The marker
   puts "⚠" on the button if its job failed, its publication is behind or its check is unavailable.
   Lines lagging inside a current tab are labelled by the tab itself. */
(() => {
  const URL_ = 'https://raw.githubusercontent.com/mayank201181/Claudemacrotrades/health-data/health.json';
  // A button can depend on multiple jobs. Never clear one alert with a healthy sibling.
  const BUTTONS = {
    movers:['Moves'], attention:['Next 2 days','Money due'], technicals:['Technicals','Technicals 4H'], trend:['Trend','Technicals 4H'], drivers:['Drivers','Flows'],
    hybrid:['Hybrid'], vol:['Vol'], countries:['Countries'], cftc:['CFTC'], history:['History'],
    altdata:['Alt data'], asiaflows:['Asia flows'], seasonality:['Seasonality'], analogs:['Analogs']
  };
  const WORKFLOW = {Trend:'trendlabels', 'Alt data':'alt', 'Asia flows':'asiaflows', 'Technicals 4H':'technicals_h4', Moves:'seasonality', 'Next 2 days':'nextdays', 'Money due':'flowcal'};
  const MAX_AGE = 2 * 3600000; // Four missed half-hourly checks. Unknown does not mean the feed is late.
  const SOURCES = {
    asianbondsonline: 'AsianBondsOnline', asx_rba: 'ASX / RBA', bcb: 'BCB', bnm: 'Bank Negara Malaysia',
    bdi: 'Bank of Italy', hkgb: 'HKGB', tpex: 'Taipei Exchange', yahoo_japan: 'Yahoo Finance Japan',
    csi: 'China Securities Index', source_blocked: 'No active feed',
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

  // Match history.engine.schedule("FX", True, ...) and the desk FX holidays.
  function nySession(ms) {
    if (!Number.isFinite(ms)) return '';
    const fmt = new Intl.DateTimeFormat('en-GB', {timeZone:'America/New_York', hourCycle:'h23',
      year:'numeric', month:'numeric', day:'numeric', hour:'numeric'});
    const p = Object.fromEntries(fmt.formatToParts(ms).map(x => [x.type, Number(x.value)]));
    const d = new Date(Date.UTC(p.year, p.month-1, p.day - (p.hour < 17)));
    while ([0,6].includes(d.getUTCDay()) || ['01-01','12-25'].includes(d.toISOString().slice(5,10)))
      d.setUTCDate(d.getUTCDate()-1);
    return d.toISOString().slice(0,10);
  }
  function historyWindow(t, blocked, checked) {
    const utc = s => typeof s === 'string' && Number.isFinite(Date.parse(s))
      && new Date(s).toISOString().replace('.000Z', 'Z') === s && Date.parse(s) <= Math.min(Date.now(),checked);
    const when = s => s.slice(0,16).replace('T', ' ');
    const receipt = (blocked && !t.as_of && t.last_accepted) || t;
    const accepted = utc(receipt.accepted_utc);
    const date = /^\d{4}-\d{2}-\d{2}$/.test(receipt.as_of) && utc(receipt.as_of + 'T00:00:00Z')
      && receipt.as_of <= nySession(accepted ? Date.parse(receipt.accepted_utc) : checked) ? receipt.as_of : '';
    const header = '\nLast accepted edition · ' + (date || 'unknown')
      + (date && accepted ? ' · received ' + when(receipt.accepted_utc) + ' UTC' : '');
    const unknown = header + '\nCoverage change unknown';
    const c = t.coverage;
    const count = n => Number.isSafeInteger(n) && n >= 0 && n <= t.rows;
    if (blocked || !date || !accepted || !utc(c?.at) || c.at > t.accepted_utc || c.asof !== date
        || nySession(Date.parse(c.at)) !== date || (t.expected && date < t.expected) || c.n !== t.rows || !count(t.rows)
        || !t.rows || !count(t.affected) || c.affected !== t.affected || !count(t.stale) || !count(t.failed)
        || Math.max(t.stale, t.failed) > c.affected || t.stale + t.failed < c.affected) return unknown;
    if (c.state === 'window') return unknown + ' · release window changed';
    if (c.state === 'universe') return unknown + ' · series universe changed';
    if (c.state !== 'matched' || !utc(c.prior) || c.prior >= c.at || nySession(Date.parse(c.prior)) !== date
        || !count(c.before) || !c.sources || typeof c.sources !== 'object' || Array.isArray(c.sources)) return unknown;
    let old = 0, current = 0, union = 0;
    const lines = [], totals = {};
    for (const [key, row] of Object.entries(c.sources)) {
      if (!Object.hasOwn(SOURCES, key) || !Array.isArray(row) || row.length !== 3) return unknown;
      const [a, b, both] = row;
      if (!count(a) || !count(b) || (both !== null && (!count(both) || both > Math.min(a,b)))) return unknown;
      old += a;
      current += b;
      union += both === null ? Math.max(a,b) : a + b - both;
      if (b) totals[key] = b;
      lines.push(SOURCES[key] + ' · ' + (both === null ? 'unknown (window changed)'
        : [b - both, a - both, both].join(' / ')));
    }
    const top = Object.keys(totals).sort((a,b) => totals[b] - totals[a] || a.localeCompare(b)).slice(0,3);
    if (old !== c.before || current !== c.affected || union > t.rows || top.length !== Object.keys(t.top_sources || {}).length
        || top.some(k => totals[k] !== t.top_sources[k])) return unknown;
    return header + '\nScans · ' + when(c.prior) + ' → ' + when(c.at) + ' UTC'
      + '\nNewly late / recovered / still missing'
      + '\n' + (lines.join('\n') || 'All sources · 0 / 0 / 0');
  }

  // Native title covers mouse users. A second tap on the active tab or
  // keyboard focus opens the same text without changing the tab label.
  function historyTip() {
    const b = document.querySelector('#mainTabs button[data-tab="history"], .subtabs button[data-tab="history"]');
    if (!b) return;
    const tip = document.createElement('div');
    tip.id = 'historyHealthTip';
    tip.setAttribute('role', 'tooltip');
    function hide() {
      tip.remove();
      b.removeAttribute('aria-describedby');
    }
    function show() {
      if (!b.title) return;
      tip.textContent = b.title;
      tip.style.top = Math.min(innerHeight * .45, b.getBoundingClientRect().bottom + 6) + 'px';
      document.body.append(tip);
      b.setAttribute('aria-describedby', tip.id);
    }
    let activeTouch = false;
    b.addEventListener('pointerdown', e => { activeTouch = e.pointerType === 'touch' && b.classList.contains('active'); });
    b.addEventListener('pointercancel', () => { activeTouch = false; });
    b.addEventListener('click', e => {
      // Do not discard the user's selected range to read its health.
      if (activeTouch && b.title && e.detail > 0) {
        e.stopImmediatePropagation();
        tip.isConnected ? hide() : show();
      }
      activeTouch = false;
    }, true);
    b.addEventListener('focus', () => { if (!activeTouch && b.matches(':focus-visible')) show(); });
    b.addEventListener('blur', hide);
    document.addEventListener('keydown', e => { if (e.key === 'Escape') hide(); });
    document.addEventListener('pointerdown', e => { if (!b.contains(e.target) && !tip.contains(e.target)) hide(); });
  }

  // Narrow History and Analogs use a horizontal scroller. Late style or
  // warning updates can move the selected button past its visible edge.
  function revealTab() {
    const button = document.querySelector('#mainTabs [data-tab="history"].active, #mainTabs [data-tab="analogs"].active, .subtabs [data-tab="history"].active, .subtabs [data-tab="analogs"].active');
    if (!button || button.hidden) return;
    const strip = button.parentElement;
    if (strip.scrollWidth <= strip.clientWidth) return;
    const bounds = strip.getBoundingClientRect(), r = button.getBoundingClientRect();
    if (r.left < bounds.left || r.right > bounds.right)
      strip.scrollLeft += (r.left + r.right - bounds.left - bounds.right) / 2;
  }

  function mark(d) {
    const tabs = Array.isArray(d?.tabs) ? d.tabs : [];
    const checked = Date.parse(d?.checked_utc);
    const age = Date.now() - checked;
    const unknown = !Number.isFinite(age) || age < -300000 ? 'Watchdog unavailable or invalid.'
      : age > MAX_AGE ? 'Watchdog stale for over 2 hours.' : '';
    const stamp = Number.isFinite(checked) ? ' Checked ' +
      new Date(checked + 8 * 3600000).toISOString().slice(0,16).replace('T',' ') + ' SGT.' : '';
    const jobs = Array.isArray(d?.failing_jobs) ? d.failing_jobs : [];
    const monitored = new Set(Array.isArray(d?.monitored) ? d.monitored : []);
    let changed = false;
    for (const [key,names] of Object.entries(BUTTONS)) {
      const b = document.querySelector(`#mainTabs button[data-tab="${key}"], .subtabs button[data-tab="${key}"]`);
      if (!b) continue;
      if (b.dataset.label == null) b.dataset.label = b.textContent;
      const issues = unknown ? [unknown + ' Freshness unknown.'] : [];
      for (const name of names) {
        const wf = (WORKFLOW[name] || name.toLowerCase()) + '.yml';
        const job = jobs.find(s => typeof s === 'string' && s.startsWith(wf + ':'));
        if (job) issues.push(name + (job.includes('run list unavailable') ? ' job status unknown.' : ' last run failed.'));
        const rows = tabs.filter(t => t?.tab === name);
        // Older receipts did not monitor the secondary jobs. Flows is optional.
        if (!rows.length && name !== names[0] && !monitored.has(name)) continue;
        const t = rows[0];
        if (rows.length !== 1 || !['ok','warn','fail'].includes(t.status)) {
          if (!unknown) issues.push(name + ' check missing or invalid.');
        } else if (t.status === 'fail') {
          const attempt = Array.isArray(d.repairs) && d.repairs.find(x => x?.workflow === wf && x.utc === d.checked_utc);
          const retry = attempt?.result === 'dispatched' ? ' Re-run dispatched.' : '';
          issues.push(`${name} behind or unavailable. Data as of ${t.as_of || 'unknown'}${t.expected ? ', due ' + t.expected : ''}${t.error ? ' (' + t.error + ')' : ''}.${retry}`);
        }
      }
      const label = b.dataset.label + (issues.length ? ' ⚠' : '');
      if (label !== b.textContent) { b.textContent = label; changed = true; }
      b.style.color = issues.length ? 'var(--bad, #c62828)' : '';
      b.title = issues.length ? issues.join(' ') + stamp : '';
      if (key === 'history') {
        // Series counts belong in the tooltip only.
        const rows = tabs.filter(row => row?.tab === 'History');
        if (rows.length === 1) b.title += (issues.length ? ' Last count: ' : '') + historyCounts(rows[0]).title
          + historyWindow(rows[0], issues.length, checked);
        const tip = document.getElementById('historyHealthTip');
        if (tip) tip.textContent = b.title;
      }
    }
    if (changed) revealTab();
    window.MacroDeskCloseHealth?.update(d, nySession);
  }

  let request = 0;
  async function load() {
    const ticket = ++request;
    try {
      const r = await fetch(`${URL_}?t=${Date.now()}`, {cache:'no-store', signal:AbortSignal.timeout?.(20000)});
      const doc = r.ok && await r.json();
      if (ticket === request) mark(doc);
    } catch {
      if (ticket === request) mark(null);
    }
  }
  const boot = () => {
    historyTip();
    load();
    setInterval(load, 15 * 60e3);
    document.addEventListener('visibilitychange', () => { if (!document.hidden) load(); });
  };
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', boot); else boot();
  window.MacroDeskHealth = { load, mark, revealTab };
})();
