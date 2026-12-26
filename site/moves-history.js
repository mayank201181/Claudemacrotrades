/* Loaded by moves.js on the first cell click. Only a date click needs private data. */
const bands = ['≤ −5','−5 to −4','−4 to −3','−3 to −2','−2 to −1','−1 to 0',
  '0 to +1','+1 to +2','+2 to +3','+3 to +4','+4 to +5','≥ +5'];
const next = [1, 2, 5];
const login = 'The chart needs the desk login';
const noChart = 'No daily chart for this market';
const finite = Number.isFinite;
const share = (n, total) => !total ? '—' : n === 0 ? '0%' : n === total ? '100%' :
  n * 100 / total < .05 ? '<0.1%' : (n * 100 / total).toFixed(1) + '%';

async function unpack(d) {
  if (d?.version === 1 && d.gzip) {
    const data = Uint8Array.from(atob(d.gzip), c => c.charCodeAt(0));
    const stream = new Blob([data]).stream().pipeThrough(new DecompressionStream('gzip'));
    d = await new Response(stream).json();
  }
  // Long tapes share the date and next moves across horizons. Expand them
  // once so that lookback changes never need to decode the file again.
  if (Array.isArray(d.packed)) {
    const date = n => new Date(n * 86400e3).toISOString().slice(0, 10);
    const value = n => n == null ? null : n / d.scale;
    let day = 0;
    for (const h of d.h) h.events = [];
    for (const [delta, one, two, five, check, ...entries] of d.packed) {
      day += delta;
      for (let i = 0; i < entries.length; i += 4) {
        const [code, age, change, z] = entries.slice(i, i + 4);
        d.h[Math.floor(code / 12)].events.push([date(day), date(day - age), code % 12,
          value(change), z == null ? null : z / 100, value(one), value(two), value(five), check]);
      }
    }
  }
  return d;
}

export function open({button, row, i, asof, look, choose, ranks}, helpers) {
  const {node, seg, get, move, sigma, date, iso, cutoff, percentile, lookbacks, HORIZONS, YEARS, expected} = helpers;
  const sheet = node('dialog', 'tc-sheet mv-sheet'), heading = node('header', 'tc-heading');
  const title = node('h2', '', row.name + ', ' + HORIZONS[i] + '-day moves');
  title.id = 'mv-title';
  sheet.setAttribute('aria-labelledby', title.id);
  const done = node('button', '', 'Close');
  done.type = 'button';
  done.onclick = () => close();
  heading.append(title, done);
  const content = node('div', 'mv-content');
  const status = node('p', 'small muted', 'Loading past moves…');
  status.setAttribute('role', 'status');
  sheet.append(heading, status, content);
  const token = String(Date.now());
  let detail, rank, pending, metric = 0, expanded = -1, old = false;
  function superseded() {
    if (!sheet.open || old) return;
    old = true;
    const notice = node('p', 'small warn', 'A new edition is available. Reopen the move to update.');
    notice.setAttribute('role', 'status');
    heading.after(notice);
    const marker = sheet.querySelector('.mv-current small');
    if (marker) marker.textContent = 'This close';
  }
  const back = () => { if (history.state?.deskMove !== token) close(false); };
  function close(pop = true) {
    if (!sheet.open) return;
    pending?.abort();
    window.removeEventListener('popstate', back);
    if (document.querySelector('.history-chart[open]')) window.MacroDeskHistoryChart?.close();
    sheet.close();
    sheet.remove();
    if (button.isConnected) button.focus({preventScroll: true});
    if (pop && history.state?.deskMove === token && !history.state?.deskHistoryChart) history.back();
  }
  sheet.addEventListener('cancel', e => { e.preventDefault(); close(); });
  document.body.append(sheet);
  sheet.showModal();
  history.pushState({...history.state, deskMove: token}, '');
  window.addEventListener('popstate', back);

  // Never substitute the nearest private bar for a missing or withdrawn close.
  async function chart(event, feedback) {
    pending?.abort();
    const request = pending = new AbortController();
    const timer = setTimeout(() => request.abort(), 15000);
    const reader = window.MacroDeskChartData;
    feedback.textContent = 'Loading chart…';
    try {
      if (reader.shared()) { feedback.textContent = login; return; }
      const load = async () => {
        if (!window.MacroDeskHistoryChart) await import('./history-chart.js');
        window.MacroDeskHistoryChart.prepare?.();
        return window.MacroDeskHistoryChart;
      };
      const [item, viewer] = await Promise.all([reader.historySeries(detail.chart, request.signal), load()]);
      if (!item) { feedback.textContent = noChart; return; }
      if (!item.data.d.includes(event.end)) { feedback.textContent = 'No daily chart for this date'; return; }
      if (!sheet.open || !feedback.isConnected || request.signal.aborted || reader.shared()) return;
      feedback.textContent = '';
      await viewer.open({...item, event});
    } catch (err) {
      feedback.textContent = [401,403].includes(err.status) ? login : 'Chart unavailable. Try again.';
    } finally {
      clearTimeout(timer);
      if (request.signal.aborted) feedback.textContent = pending === request ? 'Chart unavailable. Try again.' : '';
    }
  }

  function table(cls, names) {
    const t = node('table', cls);
    const head = t.createTHead().insertRow();
    for (const text of names) {
      const cell = node('th', '', text);
      cell.scope = 'col';
      head.append(cell);
    }
    t.createTBody();
    return t;
  }

  // Units are printed once above each table to leave space for the dates on mobile.
  const value = v => finite(v) ? move(v, row.unit).replace(/(%|bp| pts)$/, '') : '—';
  function dates(b, count, from) {
    const box = node('div', 'mv-events');
    const entries = detail.h[i].events.filter(e => e[2] === b && e[0] >= from && e[0] < detail.asof)
      .sort((a, b) => b[0].localeCompare(a[0]));
    if (entries.length !== count) return node('p', 'small warn', 'The dates do not match this count. Reopen to retry.');
    const why = !detail.chart ? noChart : !window.MacroDeskChartData || window.MacroDeskChartData.shared() ? login : '';
    const {chartFirst, chartLast} = detail;
    const covered = end => (!chartFirst || end >= chartFirst) && (!chartLast || end <= chartLast);
    let hint = why || 'Select a date for its chart';
    if (!why && entries.some(([end]) => !covered(end))) {
      const range = [chartFirst && 'from ' + date(chartFirst), chartLast && 'through ' + date(chartLast)];
      hint = 'Daily charts only ' + range.filter(Boolean).join(' ');
    }
    box.append(node('p', 'small', 'Moves in ' + row.unit + ' · ' + hint));
    const t = table('mv-dates', ['Date', 'Move', 'σ', '1d', '2d', '5d']);
    for (const [end,start,,change,s,one,two,five,check] of entries) {
      const tr = t.tBodies[0].insertRow(), cell = node('th');
      cell.scope = 'row';
      if (why || !covered(end)) cell.textContent = date(end);
      else {
        const link = node('button', '', date(end));
        link.type = 'button';
        link.setAttribute('aria-haspopup', 'dialog');
        const feedback = node('small', 'warn');
        feedback.setAttribute('role', 'status');
        link.onclick = () => chart({start, end}, feedback);
        cell.append(link, feedback);
      }
      if (check) cell.append(node('small', 'warn', 'Check print'));
      tr.append(cell, node('td', '', value(change)), node('td', '', sigma(s).replace('σ', '')));
      for (const v of [one, two, five]) tr.append(node('td', '', value(v)));
    }
    box.append(t);
    return box;
  }

  function distribution(data, today, from) {
    const total = data.a[0] || 0;
    const t = table('mv-bands', ['Band σ', 'Days', 'Share', 'Times', 'Next 1d', 'Next 2d', 'Next 5d']);
    const body = t.tBodies[0];
    function add(b, line, label) {
      const n = line[0] || 0;
      const tr = (b < 0 ? t.createTFoot() : body).insertRow();
      const head = node('th');
      head.scope = 'row';
      const mark = b >= 0 && b === today;
      if (mark) {
        tr.classList.add('mv-current');
        tr.setAttribute('aria-current', 'true');
      }
      if (n && b >= 0 && (b <= 2 || b >= 9)) {
        const control = node('button', '', label);
        control.type = 'button';
        control.setAttribute('aria-expanded', String(expanded === b));
        control.setAttribute('aria-label', label + ' sigma, ' + n + (n === 1 ? ' date' : ' dates'));
        tr.classList.add('mv-more');
        tr.onclick = () => {
          expanded = expanded === b ? -1 : b;
          render();
          const anchor = content.querySelector('[data-band="' + b + '"] button');
          anchor.focus({preventScroll:true});
          // Make room for the first few dates, also when switching from a long list.
          const rect = anchor.getBoundingClientRect();
          if (rect.top < heading.getBoundingClientRect().bottom || rect.bottom > sheet.getBoundingClientRect().bottom - 150)
            anchor.scrollIntoView({block:'center'});
        };
        head.append(control);
      } else head.textContent = label;
      if (b >= 0) tr.dataset.band = b;
      if (mark) head.append(node('small', '', old || row.behind || row.last !== asof || asof < expected(Date.now()) ? 'This close' : 'Today'));
      const fraction = node('td', 'mv-fraction', share(n, total));
      if (n && b >= 0) fraction.style.setProperty('--fraction', 'max(1px,' + 100 * n / total + '%)');
      tr.append(head, node('td', '', n), fraction, node('td', '', line[1] || 0));
      next.forEach((h, k) => {
        const [median, cases, same] = line.slice(2 + k * 3, 5 + k * 3);
        const rate = share(same, cases);
        const cell = node('td', '', [value(median), rate, cases || 0][metric]);
        cell.title = cases ? 'Next ' + h + 'd median ' + move(median, row.unit) + ', ' + rate +
          ' in the same direction, ' + cases + ' cases' : 'No complete cases';
        tr.append(cell);
      });
      if (b >= 0 && expanded === b) {
        const cell = body.insertRow().insertCell();
        cell.colSpan = 7;
        cell.className = 'mv-inset';
        cell.append(dates(b, n, from));
      }
    }
    for (let b = bands.length - 1; b >= 0; b--) add(b, data.b[b], bands[b]);
    const missing = data.u ?? total - data.b.reduce((n, r) => n + (r[0] || 0), 0);
    if (missing) {
      const tr = body.insertRow();
      tr.className = 'muted';
      const label = node('th', '', 'No usual day');
      label.scope = 'row';
      tr.append(label, node('td', '', missing), node('td', '', share(missing, total)));
      const rest = tr.insertCell();
      rest.colSpan = 4;
      rest.textContent = 'Included in all days';
    }
    add(-1, data.a, 'All days');
    return t;
  }

  function summary(data, matches) {
    const h = HORIZONS[i], p = percentile(row, rank, i, look);
    const line = node('p', 'mv-summary');
    if (!finite(row.move[i])) {
      line.textContent = 'No ' + h + '-day move for this close.';
      return line;
    }
    line.append(node('strong', '', move(row.move[i], row.unit) + (finite(row.sigma[i]) ? ' (' + sigma(row.sigma[i]) + ')' : '')));
    if (!finite(p)) {
      line.append(matches && data.a[0] < 120 ? ' · Fewer than 120 earlier moves.' : ' · No percentile for this close.');
      return line;
    }
    const years = YEARS[look], start = cutoff(row.last, look);
    const first = iso(rank.first) ? rank.first : detail.first;
    const from = start > first ? start : first;
    const span = years && start >= first ? ' in the last ' + years + (years === 1 ? ' year' : ' years') + ',' : '';
    line.append(' is bigger than ', node('strong', '', p + '%'), ' of ' + h + '-day moves' + span + ' since ' + date(from) + '.');
    return line;
  }

  function render(focus) {
    pending?.abort();
    const h = HORIZONS[i], start = cutoff(detail.asof, look);
    const from = start > detail.first ? start : detail.first;
    const data = detail.h[i].tables[look];
    const matches = detail.asof === row.last && detail.move[i] === row.move[i] && detail.sigma[i] === row.sigma[i];
    title.textContent = row.name + ', ' + h + '-day moves';
    const info = node('div', 'small mv-info');
    const lag = row.behind ? ' · stale by ' + row.behind + (row.behind === 1 ? ' session' : ' sessions') : '';
    info.append(node('span', lag ? 'warn' : 'muted', 'Close ' + date(row.last) + lag));
    if (asof !== row.last) info.append(' · Edition ' + date(asof));
    if (asof < expected(Date.now())) info.append(node('span', 'warn', ' · Stale edition'));
    if (start && start < detail.first) info.append(node('div', 'warn', '* Only available since ' + date(detail.first) + '.'));
    if (!matches) info.append(node('div', 'warn', 'These counts are from the ' + date(detail.asof) + ' edition. This move is not marked.'));
    else if (finite(row.move[i]) && !finite(row.sigma[i])) info.append(node('div', 'muted', 'No usual day for this move.'));
    if (row.disputed?.length) info.append(node('div', 'warn', 'Second source differs on ' + row.disputed.map(date).join(', ') + '.'));
    const controls = node('div', 'mv-controls');
    function select(label, choices, current, apply) {
      const group = node('div', 'mv-look');
      group.append(node('span', 'small muted', label), seg(label, choices, current, n => {
        if (n === current) return;
        apply(n);
        render(label);
      }));
      controls.append(group);
    }
    select('Lookback', lookbacks, look, n => { look = n; expanded = -1; choose(n); });
    select('Horizon', HORIZONS.map((h, k) => [k, h + 'd']), i, n => { i = n; expanded = -1; });
    select('Next move', [[0, 'Median (' + row.unit + ')'], [1, 'Same way'], [2, 'Cases']], metric, n => { metric = n; });
    const notes = node('div', 'small muted mv-method');
    notes.append(node('p', '', 'Bands use σ before rounding. Days can overlap. Times shows separate moves in each band. ' +
      'Same way shows how often the move continued. Cases shows how many had all the next days needed.'));
    notes.append(node('p', '', 'History starts ' + date(detail.first) + '. ' + detail.source.join(' ')
      .replace(/\b\d{4}-\d\d-\d\d\b/g, d => iso(d) ? date(d) : d)));
    const labels = {doubt:'disputed', quarantine:'withheld', roll:'roll', price:'non-positive price'};
    const left = Object.entries(labels).filter(([k]) => detail.left[k]).map(([k, text]) => detail.left[k] + ' ' + text);
    if (left.length) notes.append(node('p', '', 'Days left out · ' + left.join(' · ')));
    content.replaceChildren(summary(data, matches), info, controls, distribution(data, matches ? detail.band[i] : null, from), notes);
    if (focus) controls.querySelector('[aria-label="' + focus + '"] [aria-pressed=true]').focus({preventScroll:true});
  }

  async function load() {
    try {
      rank = (await ranks)[row.id];
      if (!sheet.open) return;
      const slug = rank?.slug || row.id.toLowerCase().replace(/[^a-z0-9]+/g, '_').replace(/^_+|_+$/g, '');
      if (!/^[A-Za-z0-9_-]+$/.test(slug)) throw Error('Invalid file name');
      detail = await unpack(await get('moves_history/' + slug + '.json'));
      if (!sheet.open) return;
      if (detail.version !== 1 || detail.id !== row.id || detail.name !== row.name || detail.group !== row.group ||
          detail.unit !== row.unit || !iso(detail.asof) || detail.asof > row.last) throw Error('Different market or edition');
      if (detail.unavailable || detail.first === detail.asof) {
        status.className = 'small warn';
        status.textContent = 'History unavailable for the ' + date(row.last) + ' close.';
        return;
      }
      if (!iso(detail.first) || detail.first > detail.asof || !Array.isArray(detail.source) ||
          (detail.chartFirst && !iso(detail.chartFirst)) || (detail.chartLast && !iso(detail.chartLast)) ||
          detail.h?.length !== HORIZONS.length ||
          ![detail.move,detail.sigma,detail.band].every(a => a?.length === HORIZONS.length) ||
          !detail.h.every(h => h.tables.length === YEARS.length && h.tables.every(t =>
            t.b.length === bands.length && t.b.every(b => b.length === 0 || b.length === 11) && t.a.length === 11) &&
            h.events.every(e => iso(e[0]) && iso(e[1]) && e[1] < e[0])))
        throw Error('Invalid history');
      render();
      status.hidden = true;
    } catch {
      status.className = 'small warn';
      status.textContent = 'No matching history for the ' + date(row.last) + ' close. Reopen to retry.';
    }
  }
  load();
  return {close, superseded};
}
