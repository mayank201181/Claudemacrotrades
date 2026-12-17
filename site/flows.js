/* Optional, aggregate-only Drivers inset. Render a dated week or a visible failure,
   never substitute zeros for missing classes, origin reports, FX or weeks. */
(() => {
  'use strict';
  const DATA = 'https://raw.githubusercontent.com/mayank201181/Claudemacrotrades/flows-data/flows.json';
  const STUDY = 'https://github.com/mayank201181/Claudemacrotrades/blob/main/flows/study.md';
  const LINK = '<a href="' + STUDY + '" target="_blank" rel="noopener noreferrer">Study ↗</a>';
  const HEADING = '<h2>Foreign flows into US equity funds</h2>';
  const DAY = 86400000, WEEK = DAY * 7;
  const venues = { Japan: 'XJPX', Europe: 'XLON', Korea: 'XKRX', Taiwan: 'XTAI', Canada: 'CAD', Australia: 'XASX', Other: 'FX' };
  const origins = Object.keys(venues);
  const ranges = { '6M': 26, '1Y': 52, '2Y': 104, Max: Infinity };
  let request, stopClock, range = '1Y';

  const num = Number.isFinite;
  const day = v => typeof v === 'string' && /^\d{4}-\d{2}-\d{2}$/.test(v) &&
    +v.slice(0, 4) >= 1990 && num(Date.parse(v)) && new Date(v).toISOString().slice(0, 10) === v;
  const date = (d, year = true) => day(d) ? new Date(d).toLocaleDateString('en-GB',
    { timeZone: 'UTC', day: 'numeric', month: 'short', year: year ? 'numeric' : undefined }) : '—';
  const signed = (n, dp = 2) => !num(n) ? '—' : n === 0 ? '0' :
    (n < 0 ? '−' : '+') + (Math.abs(n) < 10 ** -dp ? +Math.abs(n).toPrecision(1) : Math.abs(n).toFixed(dp));
  const rank = x => num(x) && x >= 0 && x <= 100 ? 'p' + Math.round(x) : '';
  const comp = (p, z) => [rank(p), num(z) ? signed(z, 1) + 'σ' : ''].filter(Boolean).join(' · ') || 'no baseline';
  const val = (v, p, z) => num(v) ? '<b>' + signed(v) + '</b><small>' + comp(p, z) + '</small>' : '—';
  const get = (r, key) => r?.series?.[key] || {};

  // The build counts already overdue publications. Add any sessions missed since
  // its NEXT deadline, so even a stopped job cannot leave a green current label.
  function late(origin, key) {
    if (!origin || origin.status === 'unavailable' || !day(origin.as_of)) return 'unavailable';
    const due = Date.parse(origin.next_due_utc);
    if (!num(due) || !Number.isInteger(origin.stale_days) || origin.stale_days < 0) return 'freshness unknown';
    let n = origin.stale_days;
    if (Date.now() >= due) {
      // Each 22:15 UTC FX deadline is the next morning in Singapore. Take
      // the difference of two calendar-aware session counts to include the
      // reporting date but exclude sessions whose deadline has not passed.
      const count = t => window.MacroDeskLag?.(new Date(t).toISOString().slice(0, 10), venues[key]);
      const end = due + Math.floor((Date.now() - due) / DAY) * DAY;
      const extra = count(due - DAY) - count(end);
      if (!num(extra)) return 'past deadline';
      n += Math.max(1, extra);
    }
    if (day(origin.due) && origin.as_of < origin.due && !n) return 'past deadline';
    return n ? 'stale by ' + n + (n === 1 ? ' day' : ' days') : origin.status === 'ok' ? '' : 'freshness unknown';
  }

  function summary(rows) {
    const t = get(rows.at(-1), 'total');
    if (!num(t.value)) return 'Unhedged weekly flow unavailable.';
    const first = rows.find(r => num(get(r, 'total').avg4));
    const v = Math.abs(t.value);
    const amount = 'USD ' + (v > 0 && v < .01 ? (v * 1000).toFixed(1) + 'm' : v.toFixed(2) + 'bn');
    const lead = 'Unhedged ' + (t.value < 0 ? 'outflow' : t.value > 0 ? 'inflow' : 'net flow') +
      ' <b>' + amount + '</b> (' + comp(t.pct, t.z) + '). ';
    return lead + (num(t.avg4) ? '4w average <b>' + signed(t.avg4) + 'bn</b> (' +
      comp(t.pct4, t.z4) + ' since ' + first.date.slice(0, 4) + ').' : '4w average unavailable.');
  }

  // Compare current dedicated assets, including hedged classes, with the
  // external benchmark. The observed cash series is never scaled to match it.
  function coverage(d) {
    const c = d.coverage;
    if (!c) return '<p class="eqf-sub">Fund coverage unavailable. Observed flows only.</p>';
    const amounts = [c.total, c.Japan, c.Europe, c.hedged, c.unhedged, c.pct];
    const close = (a,b) => Math.abs(a-b) < 1e-7;
    if (!day(c.as_of) || c.as_of !== d.as_of || !(c.total > 0) || !amounts.every(v => num(v) && v >= 0) ||
        !close(c.Japan+c.Europe,c.total) || !close(c.hedged+c.unhedged,c.total) ||
        !close(c.pct,c.total/16) || !Number.isInteger(c.classes) || c.classes < 1)
      throw new Error('Invalid coverage');
    const asset = v => '$' + (v > 0 && v < .1 ? (v*1000).toFixed(1)+'m' : v.toFixed(1)+'bn');
    return `<div class="eqf-coverage" aria-label="US mandate coverage">
      <b>Covers ${asset(c.total)}</b> · <b>${c.pct.toFixed(2)}%</b> of Nomura’s ~$1.6trn
      <div>Japan ${asset(c.Japan)} · Europe ${asset(c.Europe)} · ${(c.hedged/c.total*100).toFixed(1)}% hedged</div>
      <div>${date(c.as_of)} · ${asset(c.unhedged)} unhedged · No rescaling</div></div>`;
  }

  const pilots = {IE00B6YX5C33:'SPY5', IE000XZSV718:'SPYL'};
  const tickers = {
    ...pilots, IE00B5BMR087:'CSPX', IE0031442068:'IUSA', IE00B53SZB19:'CNDX', IE00B4L5Y983:'SWDA',
    IE00B3VWM098:'CUS1', IE00B52SFT06:'CSUS', IE00B3WJKG14:'IUIT', IE00B42NKQ00:'IUES',
    IE00B43HR379:'IUHC', IE00B4JNQZ49:'IUFS', IE00BD1F4M44:'IUVL', IE00BD1F4L37:'IUQA',
    IE00B6R52259:'SSAC', IE00BMTX1Y45:'I500', IE00BYVQ9F29:'NQSE', IE00B3ZW0K18:'IUSE',
    IE00B441G979:'IWDE', IE00B3XXRP09:'VUSA', IE00BFMXXD54:'VUAA', IE00B3RBWM25:'VWRL',
    IE00B3YCGJ38:'SPXS', IE000Z9SJA06:'XDPU', IE00BJ0KDQ92:'XDWD', LU1681043599:'CW8'
  };

  function capture(d) {
    const c = d.coverage;
    if (!c) return '';
    const m = c.mufg;
    const records = Object.entries(c.prospective || {});
    if (!Number.isInteger(m?.registered) || !Number.isInteger(m.failed) ||
        m.failed < 0 || m.registered < m.failed || typeof m.refused !== 'boolean' ||
        typeof c.private_ready !== 'boolean' || (!c.private_ready && records.length))
      throw new Error('Invalid source status');
    const mu = !m.registered ? 'MUFG awaits its first runner check.' :
      `MUFG reported ${m.registered-m.failed} of ${m.registered} histories.` +
      (m.refused ? ' Access was refused for the remaining requests.' : '');
    const observations = records.map(([id,r]) => {
      if (!/^[A-Z]{2}[A-Z0-9]{9}[0-9]$/.test(id) || !day(r?.start) || !day(r.last) ||
          r.last < r.start || r.active !== (r.last > r.start) || Date.parse(r.last) > Date.parse(d.generated_utc))
        throw new Error('Invalid prospective dates');
      const note = pilots[id] ? 'full issuer history retained, counted once' :
        r.active ? 'multiple observations' : 'awaiting a second valuation';
      return `<li><b>${tickers[id] || id}</b> · prospective from ${date(r.start)} · latest ${date(r.last)} · ${note}</li>`;
    });
    const pending = c.private_ready ? 'Awaiting the first dated observation.' :
      m.registered ? 'Private capture unavailable.' : 'Prospective capture has not started.';
    return `<p class="eqf-sub">${c.classes} dedicated US share classes. ${mu}</p>
      <p><b>UCITS daily capture</b></p>
      ${observations.length ? '<ul class="eqf-observations">'+observations.join('')+'</ul>' :
        '<p class="eqf-sub">'+pending+'</p>'}`;
  }

  function bands(rows, thresholds) {
    const { low, high } = thresholds || {};
    const supported = num(low) && num(high) && low < high;
    const a = supported ? low : .9, b = supported ? high : 3.1;
    const last = rows.slice(-4), flows = last.map(r => get(r, 'total').value);
    const counts = last.length === 4 && flows.every(num) && Date.parse(last[3].date) - Date.parse(last[0].date) === 3 * WEEK
      ? ' Last 4 weeks vs ' + (supported ? 'desk' : 'Nomura') + ' cutoffs · ' +
        flows.filter(x => x < a).length + ' below, ' + flows.filter(x => x > b).length + ' above.' : '';
    return 'Nomura’s broader basket · +0.9 / +3.1 bn weekly. ' +
      (supported ? 'Desk ' + signed(a) + ' / ' + signed(b) + ' bn.' : 'No validated desk band.') + counts;
  }

  function breakdown(d, w, ages, esc) {
    const body = origins.map(key => {
      const o = d.origins[key], s = get(w, key), age = ages[key];
      const title = key === 'Europe' ? 'Europe UCITS' : key;
      const pair = /^[A-Z]{6}$/.test(o?.pair || '') ? o.pair : '';
      if (age === 'unavailable' && !num(s.value) && !num(s.avg4)) return '';
      return `<tr><th scope="row">${title}<small>Latest report ${date(o?.as_of)}</small>
        <small data-eqf-age="${key}"></small></th>
        <td>${val(s.value, s.pct, s.z)}</td><td>${val(s.avg4, s.pct4, s.z4)}</td>
        <td>${pair && num(s.fx_pct) ? signed(s.fx_pct) + '%<small>' + esc(pair) + ' ' +
          (rank(s.fx_rank) || 'no baseline') + '</small>' : '—'}</td></tr>`;
    }).join('');
    const absent = origins.filter(k => ages[k] === 'unavailable');
    const other = [['hedged','Hedged US'],['global_us','Global × US']].map(([key, label]) => {
      const s = get(w, key);
      return `<tr><th scope="row">${label}</th><td>${val(s.value, s.pct, s.z)}</td><td>${val(s.avg4, s.pct4, s.z4)}</td><td>—</td></tr>`;
    }).join('');
    return `<div><table aria-label="Unhedged flows by origin and separate buckets, USD billions">
      <caption>Week ended ${date(w.date)} · flows and FX</caption>
      <thead><tr><th scope="col">Origin</th><th scope="col">Week</th><th scope="col">4w avg</th><th scope="col">FX w/w</th></tr></thead>
      <tbody>${body}${other}</tbody></table>
      <p class="eqf-sub">USD bn. Each number ranks against its own history (p = percentile, σ = z-score). FX follows the quoted pair. Hedged and US-weighted global funds are separate.</p>
      ${absent.length ? '<p class="eqf-sub">Unavailable · ' + absent.join(', ') + '.</p>' : ''}</div>`;
  }

  function matched(d) {
    const m = d.matched_4w;
    if (!m) return '';
    const unavailable = '<p class="eqf-alert">Matched 4w comparison unavailable.</p>';
    if (m.end !== d.week_end || !window.MacroDeskLag?.published?.(d.generated_utc, m.end) || !day(m.prior_end) || !day(m.base) ||
        Date.parse(m.end) - Date.parse(m.prior_end) !== 4*WEEK ||
        Date.parse(m.prior_end) - Date.parse(m.base) !== 4*WEEK) return unavailable;
    const rows = [], notes = [];
    const old = ['Japan','Europe'].every(key => Date.parse(d.origins[key]?.due) >= Date.parse(m.end) + WEEK);
    const cash = v => signed(v, 3);
    const cell = v => `<td>${signed(v.pct)}%<small>${cash(v.cash)} bn</small></td>`;
    const classes = n => n + (n === 1 ? ' class' : ' classes');
    const opening = v => {
      const first = date(v.first), span = v.first === v.last ? first : first + '–' + date(v.last);
      return (num(v.coverage) ? v.coverage.toFixed(1)+'%' : 'unknown') + ' (' + span + ', ' +
        classes(v.open_classes) + ', ' + v.missing + ' missing)';
    };
    for (const key of ['Japan', 'Europe']) {
      const r = m.origins?.[key], a = r?.prior, b = r?.latest;
      if (!a || !b || ![r.eligible,r.matched,r.entries,r.excluded,r.hedged,r.global_count,
          a.open_classes,b.open_classes,a.missing,b.missing].every(v => Number.isInteger(v) && v >= 0) ||
          r.matched + r.entries + r.excluded !== r.eligible) return unavailable;
      const label = `<th scope="row">${key}<small>${r.matched}/${classes(r.eligible)}</small>
        <small data-eqf-age="${key}"></small></th>`;
      let delta = 0, share = 'No matched denominator.';
      if (!r.matched) {
        rows.push(`<tr>${label}<td colspan="3">No complete class</td></tr>`);
      } else {
        if (![a.cash,b.cash,a.pct,b.pct].every(num) || ![a.first,a.last,b.first,b.last].every(day) ||
            ![a,b].every(v => v.cash * v.pct >= 0 && v.open_classes <= r.eligible && v.open_classes >= r.matched + v.missing &&
              (v.missing ? v.coverage === null : num(v.coverage) && v.coverage > 0 && v.coverage <= 100)) ||
            !(a.first <= a.last && a.last <= m.base && b.first <= b.last && b.last <= m.prior_end)) return unavailable;
        delta = b.cash - a.cash;
        share = `Share of unhedged opening assets · ${opening(a)} then ${opening(b)}.`;
        rows.push(`<tr>${label}${cell(a)}${cell(b)}<td>${signed(b.pct-a.pct)} pp<small>${cash(delta)} bn</small></td></tr>`);
      }
      const bridge = [r.reported_delta,r.entry_delta,r.exclusion_delta].every(num) &&
        Math.abs(r.reported_delta-delta-r.entry_delta-r.exclusion_delta) < 1e-7
        ? `Cash Δ ${cash(r.reported_delta)} · matched ${cash(delta)} · entrants (${r.entries}) ${cash(r.entry_delta)} · excluded (${r.excluded}) ${cash(r.exclusion_delta)}.`
        : `Cash bridge unavailable. Entrants ${r.entries} · excluded ${r.excluded}.`;
      notes.push(`<p><b>${key}</b> · ${bridge} ${share}
        Outside this basket · ${r.hedged} hedged · ${r.global_count} global.</p>`);
    }
    return `<div class="eqf-more"><b>Unhedged US mandates · same classes over both periods</b>
      ${old ? '<small class="eqf-alert">Stale week</small>' : ''}
      <p class="eqf-sub">Prior 4w to ${date(m.prior_end)} · latest 4w to ${date(m.end)}.
      Net cash (USD bn) as % of each period’s opening assets.</p>
      <table><thead><tr><th>Origin</th><th>Prior</th><th>Latest</th><th>Change</th></tr></thead>
        <tbody>${rows.join('')}</tbody></table><details><summary>Cash and coverage reconciliation · USD bn</summary>
      ${notes.join('')}<p>Entrants begin after ${date(m.base)}. Other exclusions lack a complete eight weeks or an eligible opening valuation and FX close. Only reported contributions enter the bridge.</p></details></div>`;
  }

  function detail(d) {
    const row = d.daily?.find(r => r.date === d.as_of);
    const keys = ['total', ...origins, 'hedged', 'global_us'];
    const body = keys.map(k => {
      const s = get(row, k);
      if (!num(s.value)) return '';
      const name = {total:'Unhedged US', hedged:'Hedged US', global_us:'Global × US'}[k] || k;
      return `<tr><th scope="row">${name}</th><td>${signed(s.value)}</td><td>${comp(s.pct, s.z)}</td></tr>`;
    }).join('');
    return `<details class="eqf-more"><summary>Daily flows and coverage · ${date(d.as_of)}</summary>
      ${body ? '<table><thead><tr><th>Series</th><th>USD bn</th><th>vs history</th></tr></thead><tbody>' +
        body + '</tbody></table>' : '<p>No daily observations for this date.</p>'}
      ${capture(d)}
      <p>Fund domicile and listing approximate investor origin. Report dates can lag trade dates.
      The weekly chart uses Friday endings. Nomura’s cutoffs describe same-week returns on a different basket.</p>
      <p class="eqf-sub">Built ${new Date(d.generated_utc).toLocaleString('en-GB', { timeZone:'Asia/Singapore',
        day:'numeric', month:'short', year:'numeric', hour:'2-digit', minute:'2-digit' })} SGT.</p></details>`;
  }

  // Keep calendar gaps on the time axis. Never join lines over missing Fridays.
  function plot(root, all) {
    const target = root.querySelector('.eqf-chart');
    root.querySelectorAll('[data-weeks]').forEach(b => {
      b.setAttribute('aria-pressed', String(b.dataset.weeks === range));
      b.onclick = () => { range = b.dataset.weeks; plot(root, all); };
    });
    const end = Date.parse(all.at(-1).date);
    const rows = all.filter(r => end - Date.parse(r.date) < ranges[range] * WEEK);
    root.querySelector('.eqf-dxy').textContent = rows.some(r => num(r.dxy) && r.dxy > 0)
      ? 'DXY · right, start = 100' : 'DXY unavailable';
    const start = Date.parse(rows[0].date);
    const count = 1 + (end - start) / WEEK;
    const x = r => ((Date.parse(r.date) - start) / WEEK + .5) / count * 1000;
    const bar = r => get(r, 'total').value, mean = r => get(r, 'total').avg4;
    const fx0 = rows.find(r => num(r.dxy) && r.dxy > 0)?.dxy;
    const fx = r => num(r.dxy) && r.dxy > 0 ? 100 * r.dxy / fx0 : null;
    const values = rows.flatMap(r => [bar(r), mean(r)]).filter(num);
    if (!values.length) { target.textContent = 'No unhedged flows for this range.'; return; }
    const min = Math.min(...values, 0), max = Math.max(...values, 0);
    const step = (max - min || .04) / 4;
    const unit = 10 ** Math.floor(Math.log10(step));
    const nice = [1, 2, 2.5, 5, 10].find(u => u * unit >= step) * unit || step;
    const low = Math.floor(min / nice), high = Math.max(low + 1, Math.ceil(max / nice));
    const y = v => (high - v / nice) / (high - low) * 180;
    const dollars = rows.map(fx).filter(num);
    const bottom = Math.floor(Math.min(...dollars, 100) - .2);
    const top = Math.ceil(Math.max(...dollars, 100) + .2);
    const right = d => (top - d) / (top - bottom) * 180;
    let grid = '', ticks = '';
    for (let i = low; i <= high; i++) {
      const py = y(i * nice);
      grid += `<line x1="0" x2="1000" y1="${py}" y2="${py}" stroke="${i ? 'var(--line)' : 'var(--muted)'}"/>`;
      ticks += `<span class="eqf-tick eqf-left" style="top:${py / 1.8}%">${+((i * nice).toPrecision(3))}</span>`;
    }
    if (dollars.length) {
      for (const v of [top, (top + bottom) / 2, bottom]) {
        ticks += `<span class="eqf-tick eqf-right eqf-dxy" style="top:${right(v) / 1.8}%">${v}</span>`;
      }
    }
    const width = Math.min(85, 730 / count);
    const bars = rows.filter(r => num(bar(r))).map(r =>
      `<rect x="${x(r) - width / 2}" width="${width}" y="${y(Math.max(0,bar(r)))}"
        height="${Math.abs(y(bar(r)) - y(0))}" fill="var(--accent)" opacity=".46"/>`).join('');
    function line(fn, scale, color) {
      let path = '', prev;
      for (const r of rows) {
        if (!num(fn(r))) continue;
        const t = Date.parse(r.date);
        path += (t - prev === WEEK ? 'L' : 'M') + x(r) + ' ' + scale(fn(r));
        prev = t;
      }
      return path ? `<path d="${path}" stroke="${color}"/>` : '';
    }
    const label = t => new Date(t).toLocaleDateString('en-GB', { timeZone:'UTC', month:'short', year:'2-digit' }).replace(' ', ' ’');
    const dates = count < 14 ? [date(rows[0].date, false), date(rows.at(-1).date, false)] :
      [start, (end + start) / 2, end].map(label);
    target.innerHTML = `<div class="eqf-plot" tabindex="0" role="slider" aria-label="Inspect weekly flow and DXY"
        aria-valuemin="0" aria-valuemax="${rows.length - 1}">
      <svg aria-hidden="true" viewBox="0 0 1000 180" preserveAspectRatio="none">
        ${grid}${bars}${line(mean, y, 'var(--ink)')}${line(fx, right, 'var(--dollar)')}
        <line class="eqf-marker" stroke="var(--muted)" vector-effect="non-scaling-stroke" stroke-dasharray="3 3" y1="0" y2="180"/>
      </svg>${ticks}</div>
      <div class="eqf-labels">${dates.map(v => '<span>' + v + '</span>').join('')}</div>
      <div class="eqf-info"></div>`;
    const pane = target.querySelector('.eqf-plot'), marker = pane.querySelector('.eqf-marker');
    const read = target.querySelector('.eqf-info');
    let selected;
    function select(i) {
      if (i === selected || !rows[i]) return;
      selected = i;
      const r = rows[i];
      marker.setAttribute('x1', x(r)); marker.setAttribute('x2', x(r));
      const t = get(r, 'total');
      const hint = (v,p) => num(v) && rank(p) ? '<small>' + rank(p) + '</small>' : '';
      read.innerHTML = `<b>${date(r.date)}</b> <span>Wk ${signed(bar(r))}${hint(bar(r), t.pct)}</span>
        <span>4w ${signed(mean(r))}${hint(mean(r), t.pct4)}</span>
        <span class="eqf-dxy">DXY ${num(fx(r)) ? fx(r).toFixed(1) : '—'}</span>`;
      pane.setAttribute('aria-valuenow', i);
      pane.setAttribute('aria-valuetext', read.textContent.replace(/\s+/g, ' '));
    }
    pane.onkeydown = e => {
      const keys = { ArrowLeft: selected - 1, ArrowRight: selected + 1, Home: 0, End: rows.length - 1 };
      if (Object.hasOwn(keys, e.key)) { e.preventDefault(); select(keys[e.key]); }
    };
    pane.onpointerdown = pane.onpointermove = e => {
      const box = pane.getBoundingClientRect();
      const p = (e.clientX - box.left) / box.width * 1000;
      let idx = 0;
      while (idx + 1 < rows.length && p >= (x(rows[idx]) + x(rows[idx + 1])) / 2) idx++;
      select(idx);
    };
    select(rows.length - 1);
  }

  function show(el, d, esc) {
    const rows = d.weekly;
    const build = Date.parse(d.generated_utc);
    if (d.version !== 1 || d.verdict !== 'DESCRIPTIVE ONLY' || !d.origins || !num(build) ||
        Date.parse(d.week_end) > build || Date.parse(d.as_of) > build ||
        !day(d.week_end) || !day(d.as_of) || !Array.isArray(rows) || rows.at(-1)?.date !== d.week_end ||
        rows.some((r, i) => !day(r.date) || new Date(r.date).getUTCDay() !== 5 || (i && rows[i-1].date >= r.date))) {
      throw new Error('Invalid aggregate snapshot');
    }
    const ages = Object.fromEntries(origins.map(k => [k, late(d.origins[k], k)]));
    const last = rows.at(-1);
    el.innerHTML = `<div class="eqf-head">${HEADING}<span class="eqf-sub">Week ended ${date(last.date)}</span></div>
      <p data-eqf-age="summary"></p>
      <p class="eqf-main">${summary(rows)}</p>
      ${coverage(d)}
      <p class="eqf-sub">${esc(d.scope)}</p>
      <p class="eqf-sub">${bands(rows, d.thresholds)}</p>
      <div class="eqf-body"><div>
        <div class="eqf-controls"><b>Unhedged · USD bn</b>
          <div class="eqf-range" role="group" aria-label="Chart range">
          ${Object.keys(ranges).map(k => '<button type="button" data-weeks="' + k + '">' + k + '</button>').join('')}</div></div>
        <div class="eqf-key"><span class="eqf-bars">Week</span><span>4w avg</span>
          <span class="eqf-dxy"></span></div>
        <div class="eqf-chart"></div>
        <div class="eqf-verdict"><b>DESCRIPTIVE ONLY</b> · Frozen study sample · ${esc(d.finding || 'No validated lead.')} ${LINK}</div>
      </div>${breakdown(d, last, ages, esc)}</div>
      ${matched(d)}${detail(d)}`;
    plot(el, rows);
  }

  function mountClock(el, d, active) {
    let timer;
    function stop() {
      window.clearTimeout(timer);
      document.removeEventListener('visibilitychange', check);
      window.removeEventListener('focus', check);
      if (stopClock === stop) stopClock = null;
    }
    function check() {
      if (!el.isConnected || !active()) return stop();
      const ages = Object.fromEntries(origins.map(k => [k, late(d.origins[k], k)]));
      ages.summary = origins.filter(k => ages[k] && ages[k] !== 'unavailable').map(k => k + ' ' + ages[k]).join(' · ');
      for (const node of el.querySelectorAll('[data-eqf-age]')) {
        const text = ages[node.dataset.eqfAge];
        if (node.textContent !== text) node.textContent = text;
        node.hidden = !text;
        node.classList.toggle('eqf-alert', !!text);
      }
      window.clearTimeout(timer);
      if (d.matched_4w) timer = window.setTimeout(check, 60000 - Date.now() % 60000);
    }
    stopClock?.();
    stopClock = stop;
    document.addEventListener('visibilitychange', check);
    window.addEventListener('focus', check);
    check();
  }

  // Each draw receives a new parent. A late response cannot overwrite a newer
  // render or another tab. The optional request never blocks the Drivers fetch.
  async function mount(el, {esc, active}) {
    stopClock?.();
    el.className = 'eqf';
    el.innerHTML = HEADING + '<p class="eqf-sub">Loading flows…</p>';
    let current;
    try {
      if (!request || Date.now() - request.at >= 900000) {
        const result = fetch(DATA + '?t=' + Math.floor(Date.now()/300000),
          { credentials:'omit', cache:'no-cache', signal:window.AbortSignal?.timeout?.(15000) })
          .then(r => { if (!r.ok) throw new Error('Missing snapshot'); return r.json(); });
        request = { at:Date.now(), result };
      }
      current = request;
      const d = await current.result;
      if (el.isConnected && active() && current === request) {
        show(el, d, esc);
        mountClock(el, d, active);
      }
    } catch {
      if (el.isConnected && active() && (!current || current === request)) {
        request = null;
        el.innerHTML = HEADING + '<p>Flow aggregates unavailable. Use Refresh to retry.</p>' +
          '<p class="eqf-sub">DESCRIPTIVE ONLY · ' + LINK + '</p>';
      }
    }
  }
  window.MacroDeskFlows = { mount, reset: () => { stopClock?.(); request = null; } };
})();
