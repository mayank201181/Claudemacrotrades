/* One comparison for Drivers and Technicals. The two chart feeds stay independent. */
(() => {
  'use strict';
  const URL = 'https://raw.githubusercontent.com/mayank201181/Claudemacrotrades/drivers-data/drivers.json';
  const DAY = 86400000;
  const ny = new Intl.DateTimeFormat('en-CA', {timeZone:'America/New_York', hourCycle:'h23', hour:'2-digit'});
  const date = d => typeof d === 'string' && /^\d{4}-\d\d-\d\d$/.test(d) && Number.isFinite(Date.parse(d))
    && new Date(d).toISOString().slice(0,10) === d;
  const weekday = value => ![0,6].includes(new Date(value).getUTCDay());
  const close = d => Date.parse(d) + (ny.format(Date.parse(d)+21*3600000) === '17' ? 21 : 22)*3600000;
  const signed = (v, p=1) => (v < 0 ? '−' : v > 0 ? '+' : '') + Math.abs(v).toFixed(p);
  const bounded = (v,m) => Number.isFinite(v) && Math.abs(v) <= m;
  const legs = ['USDCNH','USDCNY'];
  let cache;

  // Drivers supplies its own document. Fetch once on Technicals, independently of the study shards.
  function load() {
    const slot = Math.floor(Date.now()/300000);
    if (cache?.slot !== slot) {
      const controller = new AbortController();
      const timer = setTimeout(() => controller.abort(), 8000);
      const request = fetch(URL + '?t=' + slot, {cache:'no-cache', credentials:'omit', signal:controller.signal})
        .then(r => r.ok ? r.json() : null).catch(() => null).finally(() => clearTimeout(timer));
      cache = {slot, request};
    }
    return cache.request;
  }

  function comparison(doc, technical, expanded) {
    const r = doc?.rmb, d = r?.as_of;
    if (!date(d) || !weekday(d) || !window.MacroDeskLag?.published?.(doc.built_at,d) ||
        !legs.every(k => date(doc.input_dates?.[k]) && d <= doc.input_dates[k] &&
          close(doc.input_dates[k]) <= Date.parse(doc.built_at)) ||
        !Number.isInteger(r.n) || r.n < 0 || r.n > 252) return '';
    const expiry = Date.parse(r.next_close);
    if (!(expiry > close(d) && expiry <= close(d) + 15*DAY) ||
        !/^\d{4}-\d\d-\d\dT2[12]:00:00\+00:00$/.test(r.next_close) || !weekday(expiry) || ny.format(expiry) !== '17') return '';
    const clock = '<span class="muted">' + d + ' · 17:00 NY</span> <strong class="ti-lag" data-rmb-age></strong>';
    if (r.n < 60) return 'USDCNH − USDCNY · ' + clock + ' · ' + r.n + ' of 60 required prior matches';
    if (!date(r.first) || !date(r.last) || !(r.first < r.last && r.last < d) ||
        !bounded(r.pct,100) || r.pct < 0 || !bounded(r.basis,120000)) return '';
    const rows = [];
    const line = (label,h,y) => '<tr><th scope="row">' + label + '</th><td>' + h + '</td><td>' + y + '</td></tr>';
    const bases = new Set();
    for (const weeks of [1,4]) {
      const move = r['w'+weeks], title = weeks + 'w move';
      if (!date(move?.base) || Date.parse(d)-Date.parse(move.base) !== weeks*7*DAY ||
          ![move.cnh,move.cny].every(v => bounded(v,400))) rows.push(line(title,'—','—'));
      else {
        bases.add(move.base);
        rows.push(line(title + ' <small>from ' + move.base + '</small>', signed(move.cnh,3)+'%', signed(move.cny,3)+'%'));
      }
    }
    const q = r.fix;
    if (q && q.d === d && bases.has(q.base) && [q.cnh,q.cny,q.cnh_change,q.cny_change].every(v => bounded(v,240000))
        && Math.abs(q.cnh-q.cny-r.basis) <= .101) {
      rows.push(line('Spot − PBoC fix <small>pips</small>',signed(q.cnh),signed(q.cny)));
      rows.push(line('Δ gap <small>vs ' + q.base + ' · pips</small>',signed(q.cnh_change),signed(q.cny_change)));
    } else rows.push('<tr><th scope="row">Spot − PBoC fix</th><td colspan="2">Matched gap unavailable</td></tr>');
    const label = k => technical ? '<button type="button" data-open="' + k + '">' + k + '</button>' : k;
    return '<details' + (expanded ? ' open' : '') + '><summary><strong>USDCNH − USDCNY</strong> · ' +
      signed(r.basis) + ' pips · P' + r.pct.toFixed(1) + ' · n=' + r.n + ' · ' + clock + '</summary>' +
      '<div class="rmb-body"><table aria-label="Offshore and onshore RMB at the New York close"><thead><tr><th scope="col">Daily</th><th scope="col">' +
      label(legs[0]) + '<small>Offshore</small></th><th scope="col">' + label(legs[1]) + '<small>Onshore</small></th></tr></thead>' +
      '<tbody>' + rows.join('') + '</tbody></table>' +
      '<div class="muted"><p><b>Positive basis means weaker offshore RMB.</b> Percentile against prior matched closes from ' +
      r.first + ' to ' + r.last + ', with half weight on ties.</p><p>Drivers uses Yahoo CNH=X and band-managed CNY=X. ' +
      'The onshore quote can be unchanged after local trading.</p><p>PBoC central parity via CFETS at 09:15 Shanghai ' +
      'on the same date.</p></div></div></details>';
  }

  async function mount(el, {drivers, technical=false, expanded=false}) {
    el.className = 'rmb-panel';
    el.textContent = 'USDCNH − USDCNY · loading…';
    let doc, html;
    try {
      doc = technical ? await load() : drivers;
      html = comparison(doc,technical,expanded);
    } catch { /* No optional comparison can withhold the main tab. */ }
    if (!el.isConnected) return;
    if (!html) {
      el.textContent = 'USDCNH − USDCNY · matched 17:00 NY comparison unavailable';
      return;
    }
    el.innerHTML = html;
    const age = el.querySelector('[data-rmb-age]'), r = doc.rmb;
    let timer;
    function check() {
      clearTimeout(timer);
      if (!age.isConnected) {
        document.removeEventListener('visibilitychange',check);
        return;
      }
      const now = Date.now(), due = Date.parse(r.next_close);
      // The generic interbank calendar includes makeup weekends and misses some CFETS closures.
      const days = 1 + Math.floor((now-due)/DAY);
      age.textContent = now < due ? '' : 'stale by ' + days + ' calendar day' + (days === 1 ? '' : 's');
      timer = setTimeout(check,60000-now%60000);
    }
    document.addEventListener('visibilitychange',check);
    check();
  }
  window.MacroDeskRMB = {mount};
})();
