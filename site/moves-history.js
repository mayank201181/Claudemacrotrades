/* Loaded by moves.js on the first cell click. Only a date click needs private data. */
const bands = ['≤ −5','−5 to −4','−4 to −3','−3 to −2','−2 to −1','−1 to 0',
  '0 to +1','+1 to +2','+2 to +3','+3 to +4','+4 to +5','≥ +5'];
const next = [1, 2, 5];
const login = 'The chart needs the desk login';
const noChart = 'No daily chart for this market';
const finite = Number.isFinite;
const share = (n, total) => !total ? '—' : n === 0 ? '0%' : n === total ? '100%' :
  n * 100 / total < .05 ? '<0.1%' : (n * 100 / total).toFixed(1) + '%';

const PAGE = 60;
const peakMonth = new Intl.DateTimeFormat('en-US', {month:'short', year:'numeric', timeZone:'UTC'});

// V2 has one shared date and three next moves for all the events at that close.
// The compressed payload is a JSON header, a newline and the event columns.
function unpackColumns(bytes) {
  let pos = bytes.indexOf(10);
  if (pos < 0) throw Error('Missing event columns');
  const d = JSON.parse(new TextDecoder().decode(bytes.subarray(0, pos++)));
  if (d.version !== 2 || !Number.isInteger(d.count) || d.count < 0 || d.count > bytes.length - pos ||
      ![10,100,1000].includes(d.scale) || ![10,100].includes(d.zscale) || ![5, 7].includes(d.h?.length))
    throw Error('Invalid event header');
  function byte() {
    if (pos >= bytes.length) throw Error('Incomplete events');
    return bytes[pos++];
  }
  function integer() {
    let x = 0;
    for (let factor = 1; factor <= 2 ** 49; factor *= 128) {
      const part = byte();
      x += (part & 127) * factor;
      if (part < 128 && Number.isSafeInteger(x)) return x;
    }
    throw Error('Invalid event number');
  }
  const values = (length, scale) => Array.from({length}, () => {
    const n = integer();
    return n === 0 ? null : (n % 2 ? (n - 1) / 2 : -n / 2) / scale;
  });
  const day = n => new Date(n * 86400e3).toISOString().slice(0, 10);
  let at = Date.parse(d.first) / 86400e3;
  const dates = Array.from({length:d.count}, () => at += integer());
  const masks = dates.map(byte);
  const nextMoves = next.map(() => values(d.count, d.scale));
  const events = [];
  for (const h of d.h) h.events = [];
  masks.forEach((mask, j) => {
    if (mask >> d.h.length > 1 || !(mask & ((1 << d.h.length) - 1))) throw Error('Invalid horizons');
    d.h.forEach((h, i) => {
      if (!(mask & (1 << i))) return;
      const code = byte();
      if (code >= 156) throw Error('Invalid bands');
      const e = [day(dates[j]), null, Math.floor(code / 12) - 1, null, null,
        ...nextMoves.map(column => column[j]), mask >> d.h.length, code % 12];
      h.events.push(e);
      events.push([e, dates[j]]);
    });
  });
  for (const [e, end] of events) e[1] = day(end - integer());
  for (const [k, scale] of [[3, d.scale], [4, d.zscale]]) {
    values(events.length, scale).forEach((v, j) => { events[j][0][k] = v; });
  }
  if (pos !== bytes.length) throw Error('Extra event data');
  return d;
}

async function unpack(d) {
  if (![1, 2].includes(d?.version)) throw Error('Unknown detail version');
  if (d.gzip) {
    const data = Uint8Array.from(atob(d.gzip), c => c.charCodeAt(0));
    const stream = new Blob([data]).stream().pipeThrough(new DecompressionStream('gzip'));
    const response = new Response(stream);
    const decoded = d.version === 2 ? unpackColumns(new Uint8Array(await response.arrayBuffer())) : await response.json();
    if (d.version !== decoded.version || (d.id && d.id !== decoded.id) || (d.asof && d.asof !== decoded.asof))
      throw Error('Mismatched history');
    d = decoded;
  }
  // The first edition used JSON quartets for sigma-only events.
  if (d.version === 1 && Array.isArray(d.packed)) {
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

function sizeLabels(step, unit) {
  const edge = n => Number((n * step).toFixed(6)) + (unit === 'pts' ? ' pts' : unit);
  return bands.map((_, b) => {
    if (b === 0) return '≤ ' + edge(-5);
    if (b === 11) return '≥ ' + edge(5);
    const k = b < 6 ? b - 5 : b - 6;
    return edge(k) + ' to ' + edge(k + (b < 6 ? -1 : 1));
  });
}

export function open({button, row, i, asof, look, choose, ranks, card, selected}, helpers) {
  const {node, seg, get, move, sigma, date, iso, cutoff, percentile, lookbacks, HORIZONS, YEARS, expected} = helpers;
  const tableBox = button.closest('.att-tab');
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
  // A reload can leave the previous sheet's state in history, even at the same wall time.
  const token = String(performance.timeOrigin + performance.now());
  let detail, rank, pending, metric = card ? 1 : 0, expanded = '', visible = PAGE, old = false;
  function superseded() {
    if (!sheet.open || old) return;
    old = true;
    const notice = node('p', 'small warn', 'A new edition is available. Reopen the move to update.');
    notice.setAttribute('role', 'status');
    heading.after(notice);
    for (const marker of sheet.querySelectorAll('.mv-current small:not(.warn), .mv-now small:not(.warn)')) marker.textContent = 'This close';
    const now = sheet.querySelector('.mv-usual strong');
    if (now) now.textContent = now.textContent.replace(' now ', ' at this close ');
  }
  const back = () => { if (history.state?.deskMove !== token) close(false); };
  function close(pop = true) {
    if (!sheet.open) return;
    pending?.abort();
    window.removeEventListener('popstate', back);
    if (document.querySelector('.history-chart[open]')) window.MacroDeskHistoryChart?.close();
    sheet.close();
    sheet.remove();
    // Changing lookback can re-sort the table while the sheet is open.
    const trigger = button.isConnected ? button : [...tableBox.querySelectorAll('tr[data-name]')]
      .find(tr => tr.dataset.name === row.name)?.querySelector('[data-slot="' + button.dataset.slot + '"]');
    trigger?.focus({preventScroll:true});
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
      const item = await reader.historySeries(detail.chart, request.signal);
      if (!item) { feedback.textContent = noChart; return; }
      if (!item.data.d.includes(event.end)) { feedback.textContent = 'No daily chart for this date'; return; }
      if (!window.MacroDeskHistoryChart) await import('./history-chart.js');
      if (!sheet.open || !feedback.isConnected || request.signal.aborted || reader.shared()) return;
      feedback.textContent = '';
      // The file holds no start for the current move. Name one only if these closes give the same move.
      const {d, c} = item.data, at = d.indexOf(event.end), h = HORIZONS[i], from = c[at - h];
      if (!event.start && finite(from)) {
        const v = row.unit === '%' ? (c[at] / from - 1) * 100 : c[at] - from;
        const near = scale => Math.abs(v * scale - row.move[i]) <= (row.unit === 'bp' ? .06 : .006);
        if (near(1) || (row.unit === 'bp' && near(100))) event = {...event, start:d[at - h]};
      }
      await window.MacroDeskHistoryChart.open({...item, event});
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

  // Keep small size bands distinguishable up to the precision of published moves.
  function digits() {
    if (selected) return 0;
    const step = detail.h[i].step;
    return !step ? 0 : Math.min(3, String(Number(step.toFixed(6))).split('.')[1]?.length || 0);
  }
  const reading = v => move(v, row.unit, digits());
  // Units are printed once above each table to leave space for the dates on mobile.
  const value = v => finite(v) ? reading(v).replace(/(%|bp| pts)$/, '') : '—';
  const blocked = () => !detail.chart ? noChart : !window.MacroDeskChartData || window.MacroDeskChartData.shared() ? login : '';
  const covered = end => (!detail.chartFirst || end >= detail.chartFirst) && (!detail.chartLast || end <= detail.chartLast);
  const nowLabel = () => old || row.behind || row.last !== asof || asof < expected(Date.now()) ? 'This close' : 'Today';
  function chartLink(event, text) {
    const link = node('button', '', text), feedback = node('small', 'warn');
    link.type = 'button';
    link.setAttribute('aria-haspopup', 'dialog');
    feedback.setAttribute('role', 'status');
    link.onclick = e => {
      e.stopPropagation(); // the row around it opens its dates
      chart(event, feedback);
    };
    return [link, feedback];
  }
  function dates(kind, b, count, from, mark) {
    const box = node('div', 'mv-events');
    const entries = detail.h[i].events.filter(e => e[kind === 'size' ? 9 : 2] === b && e[0] >= from && e[0] < detail.asof)
      .sort((a, b) => b[0].localeCompare(a[0]));
    if (entries.length !== count) return node('p', 'small warn', 'The dates do not match this count. Reopen to retry.');
    const why = blocked(), {chartFirst, chartLast} = detail;
    let hint = why || 'Select a date for its chart';
    if (!why && (entries.some(([end]) => !covered(end)) || (mark && !covered(detail.asof)))) {
      const range = [chartFirst && 'from ' + date(chartFirst), chartLast && 'through ' + date(chartLast)];
      hint = 'Daily charts only ' + range.filter(Boolean).join(' ');
    }
    box.append(node('p', 'small', 'Moves in ' + row.unit + ' · ' + hint));
    const coarse = detail.scale === 10 && row.unit === '%';
    const eventValue = v => coarse && finite(v) ? (v > 0 ? '+' : '') + v.toFixed(1) : value(v);
    if (coarse) box.append(node('p', 'small', 'Events rounded to 0.1%. Bands use the original moves.'));
    const t = table('mv-dates', ['Date', 'Move', 'σ', '1d', '2d', '5d']);
    const body = t.tBodies[0];
    function add([end,start,,change,s,one,two,five,check], into = body) {
      const tr = into.insertRow(), cell = node('th');
      cell.scope = 'row';
      if (why || !covered(end)) cell.textContent = date(end);
      else cell.append(...chartLink({start, end}, date(end)));
      if (check) cell.append(node('small', 'warn', 'Check print'));
      tr.append(cell, node('td', '', eventValue(change)), node('td', '', sigma(s).replace('σ', '')));
      for (const v of [one, two, five]) tr.append(node('td', '', eventValue(v)));
      return cell;
    }
    // The current move leads the list. The counts are past moves only, so it stays out of them.
    if (mark) {
      const now = node('tbody', 'mv-now');
      t.insertBefore(now, body);
      add([detail.asof, null, b, row.move[i], row.sigma[i]], now).append(node('small', '', nowLabel()));
    }
    const more = node('button', 'ghost mv-show-more', 'Show more');
    more.type = 'button';
    function append() {
      const first = body.rows.length;
      entries.slice(first, visible).forEach(e => add(e));
      more.hidden = visible >= entries.length;
      if (first) {
        const row = body.rows[first];
        row.tabIndex = -1;
        row.focus({preventScroll:true});
      }
    }
    more.onclick = () => { visible += PAGE; append(); };
    box.append(t, more);
    append();
    return box;
  }

  function distribution(kind, data, today, from) {
    const total = data.a[0] || 0, sized = kind === 'size';
    const labels = sized ? sizeLabels(detail.h[i].step, row.unit) : bands;
    const lines = sized ? data.s : data.b;
    const t = table('mv-bands mv-' + kind, [sized ? 'Move' : 'Band σ', 'Days', 'Share', 'Times', 'Next 1d', 'Next 2d', 'Next 5d']);
    t.setAttribute('aria-label', sized ? 'By size of the move' : 'By σ');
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
        const key = kind + b;
        control.setAttribute('aria-expanded', String(expanded === key));
        control.setAttribute('aria-label', label + (sized ? ', ' : ' sigma, ') + n + (n === 1 ? ' date' : ' dates'));
        tr.classList.add('mv-more');
        tr.onclick = () => {
          expanded = expanded === key ? '' : key;
          visible = PAGE;
          render();
          const anchor = content.querySelector('.mv-' + kind + ' [data-band="' + b + '"] button');
          anchor.focus({preventScroll:true});
          // Make room for the first few dates, also when switching from a long list.
          const rect = anchor.getBoundingClientRect();
          if (rect.top < heading.getBoundingClientRect().bottom || rect.bottom > sheet.getBoundingClientRect().bottom - 150)
            anchor.scrollIntoView({block:'center'});
        };
        head.append(control);
      } else head.textContent = label;
      if (b >= 0) tr.dataset.band = b;
      if (mark) {
        const label = node('small', '', nowLabel());
        if (blocked() || !covered(detail.asof)) head.append(label);
        else {
          const [link, feedback] = chartLink({end:detail.asof}, '');
          link.className = 'mv-today';
          link.setAttribute('aria-label', label.textContent + ', chart of ' + date(detail.asof));
          link.append(label);
          head.append(link, feedback);
        }
      }
      const fraction = node('td', 'mv-fraction', share(n, total));
      if (n && b >= 0) fraction.style.setProperty('--fraction', 'max(1px,' + 100 * n / total + '%)');
      tr.append(head, node('td', '', n), fraction, node('td', '', line[1] || 0));
      next.forEach((h, k) => {
        const stride = detail.version === 2 ? 5 : 3;
        const [median, cases, same, z, known] = line.slice(2 + k * stride, 2 + (k + 1) * stride);
        const rate = share(same, cases);
        const scaled = finite(z) ? (z >= .005 ? '+' : '') + (Math.abs(z) < .005 ? 0 : z).toFixed(2) : '—';
        const cell = node('td', '', [value(median), rate, cases || 0, scaled][metric]);
        cell.title = cases ? 'Next ' + h + 'd median ' + reading(median) + ', ' + rate +
          ' in the same direction, ' + cases + ' cases' : 'No complete cases';
        if (metric === 3) cell.title = known ? 'Median ' + scaled + 'σ from ' + known + ' cases' : 'No usable scale';
        tr.append(cell);
      });
      if (b >= 0 && expanded === kind + b) {
        const cell = body.insertRow().insertCell();
        cell.colSpan = 7;
        cell.className = 'mv-inset';
        cell.append(dates(kind, b, n, from, mark));
      }
    }
    for (let b = bands.length - 1; b >= 0; b--) add(b, lines[b], labels[b]);
    const missing = total - lines.reduce((n, r) => n + (r[0] || 0), 0);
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

  function usualLine(data, matches) {
    const u = detail.h[i].usual, h = HORIZONS[i];
    const fmt = v => {
      const places = Math.max(digits(), v < .01 ? 4 : row.unit === '%' || v < 1 ? 2 : 1);
      return (v < .0001 ? '<0.0001' : v.toFixed(places)) + (row.unit === 'pts' ? ' pts' : row.unit);
    };
    const current = !old && !row.behind && row.last === asof && asof >= expected(Date.now());
    const line = node('p', 'mv-usual');
    if (matches && finite(u)) {
      line.append(node('strong', '', 'Usual ' + h + '-day move ' + (current ? 'now ' : 'at this close ') + fmt(u) + '.'));
    } else line.append('No usual ' + h + '-day move for this close.');
    if (data.span.length) {
      const [lo, hi, month] = data.span;
      line.append(' In this lookback it ranged from ' + fmt(lo) + ' to ' + fmt(hi) +
        ' (highest ' + peakMonth.format(new Date(month + '-01')) + ').');
    } else line.append(' Too few earlier moves to show a range.');
    return line;
  }

  function summary(data, matches) {
    const h = HORIZONS[i], p = percentile(row, rank, i, look);
    const line = node('p', 'mv-summary');
    if (!finite(row.move[i])) {
      line.textContent = 'No ' + h + '-day move for this close.';
      return line;
    }
    line.append(node('strong', '', reading(row.move[i]) + (finite(row.sigma[i]) ? ' (' + sigma(row.sigma[i]) + ')' : '')));
    if (!finite(p)) {
      line.append(matches && data.a[0] < 120 ? ' · Fewer than 120 earlier moves.' : ' · No percentile for this close.');
      return line;
    }
    const years = YEARS[look], start = cutoff(row.last, look);
    const first = iso(rank?.first) ? rank.first : row.extra?.first || detail.first;
    const from = start > first ? start : first;
    const span = years && start >= first ? ' in the last ' + years + (years === 1 ? ' year' : ' years') : ' since ' + date(from);
    line.append(' is bigger than ', node('strong', '', p + '%'), ' of ' + h + '-day moves' + span + '.');
    return line;
  }

  function render(focus) {
    pending?.abort();
    const h = HORIZONS[i], start = cutoff(selected ? row.last : detail.asof, look);
    title.textContent = row.name + ', ' + h + '-day moves';
    const info = node('div', 'small mv-info');
    const lag = row.behind ? ' · stale by ' + row.behind + (row.behind === 1 ? ' session' : ' sessions') : '';
    info.append(node('span', lag ? 'warn' : 'muted', (selected ? 'Selected date ' : 'Close ') + date(row.last) + lag));
    if (asof !== row.last) info.append(' · Edition ' + date(asof));
    if (asof < expected(Date.now())) info.append(node('span', 'warn', ' · Stale edition'));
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
    select('Lookback', lookbacks, look, n => { look = n; expanded = ''; visible = PAGE; choose(n); });
    const available = HORIZONS.slice(0, Math.min(row.move.length, selected ? row.move.length : detail.h.length));
    select('Horizon', available.map((h, k) => [k, h + 'd']).sort(([a], [b]) => HORIZONS[a] - HORIZONS[b]), i, n => { i = n; expanded = ''; visible = PAGE; });
    const restore = () => {
      if (focus) controls.querySelector('[aria-label="' + focus + '"] [aria-pressed=true]').focus({preventScroll:true});
    };
    if (selected) {
      if (row.contract) info.append(' · ' + row.contract);
      if (h === 1 && row.from) info.append(' · from ' + date(row.from));
      if (row.private && !finite(row.move[i])) info.append(node('div', 'muted', 'Some moves are withheld to keep daily prices private.'));
      if (row.late) info.append(node('div', 'warn', 'Before late settlement'));
      content.replaceChildren(summary(null, false), info, controls,
        node('p', 'small muted', 'Bands and charts are only available in Last market update.'));
      restore();
      return;
    }
    const from = start > detail.first ? start : detail.first;
    const data = detail.h[i].tables[look];
    const matches = detail.asof === row.last && detail.move[i] === row.move[i] && detail.sigma[i] === row.sigma[i];
    if (start && start < detail.first) info.append(node('div', 'warn', '* Only available since ' + date(detail.first) + '.'));
    if (!matches) info.append(node('div', 'warn', 'These counts are from the ' + date(detail.asof) + ' edition. This move is not marked.'));
    else if (finite(row.move[i]) && !finite(row.sigma[i])) info.append(node('div', 'muted', 'No usual day for this move.'));
    const choices = [[0, 'Median (' + row.unit + ')'], [1, 'Same way'], [2, 'Cases']];
    if (detail.version === 2) choices.push([3, 'Median (σ)']);
    select('Next move', choices, metric, n => { metric = n; });
    const notes = node('div', 'small muted mv-method');
    notes.append(node('p', '', 'Bands use the readings before rounding. Days can overlap. Times shows separate moves in each band. ' +
      'Same way shows how often the move continued. Cases shows how many had all the next days needed.'));
    if (detail.version === 2) notes.append(node('p', '', 'Median (σ) compares each next move with the usual move of that length ' +
      'known at the close. It leaves out cases without a usual move. Size bands stay fixed for the year, using the 99th ' +
      'percentile of move sizes over the ten years to last December, divided by five and rounded to a convenient step.'));
    notes.append(node('p', '', 'History starts ' + date(detail.first) + '. ' + detail.source.join(' ')
      .replace(/\b\d{4}-\d\d-\d\d\b/g, d => iso(d) ? date(d) : d)));
    const labels = {doubt:'disputed', quarantine:'withheld', roll:'roll', price:'non-positive price'};
    const left = Object.entries(labels).filter(([k]) => detail.left[k]).map(([k, text]) => detail.left[k] + ' ' + text);
    if (left.length) notes.append(node('p', '', 'Days left out · ' + left.join(' · ')));
    content.replaceChildren(summary(data, matches), info, controls);
    if (card && metric === 1 && HORIZONS[i] === card.h) {
      const way = Math.sign(card.sigma) === card.direction ? 'the move continuing' : 'a reversal';
      content.append(node('p', 'small mv-scan-note', 'The card counted ' + way + ' over ' + card.k +
        ' days after separate ' + (card.sigma > 0 ? 'rises' : 'falls') + ' of at least ' + card.floor +
        'σ. “Same way” counts the move continuing within each band. Days can overlap.'));
    }
    if (detail.version === 2) content.append(node('h3', '', 'By σ: against the usual move just before each date'));
    content.append(distribution('sigma', data, matches ? detail.band[i] : null, from));
    if (detail.version === 2) {
      content.append(usualLine(data, matches), node('h3', '', 'By size of the move'),
        distribution('size', data, matches ? detail.h[i].sizeBand : null, from));
    }
    content.append(notes);
    restore();
  }

  async function load() {
    try {
      // The selected file already has its own as-of ranks. Never consult the latest history here.
      if (selected) {
        rank = row;
        render();
        status.hidden = true;
        return;
      }
      rank = (await ranks)[row.id];
      if (!sheet.open) return;
      const slug = rank?.slug || row.id.toLowerCase().replace(/[^a-z0-9]+/g, '_').replace(/^_+|_+$/g, '');
      if (!/^[A-Za-z0-9_-]+$/.test(slug)) throw Error('Invalid file name');
      detail = await unpack(await get('moves_history/' + slug + '.json'));
      if (!sheet.open) return;
      if (detail.id !== row.id || detail.name !== row.name || detail.group !== row.group ||
          detail.unit !== row.unit || !iso(detail.asof) || detail.asof > row.last) throw Error('Different market or edition');
      if (detail.unavailable || detail.first === detail.asof) {
        status.className = 'small warn';
        status.textContent = 'History unavailable for the ' + date(row.last) + ' close.';
        return;
      }
      const v2 = detail.version === 2, width = v2 ? 17 : 11;
      const validRows = group => Array.isArray(group) && group.length === 12 &&
        group.every(r => Array.isArray(r) && (r.length === 0 || r.length === width));
      const days = rows => rows.reduce((n, r) => n + (r[0] || 0), 0);
      const validBand = b => Number.isInteger(b) && b >= 0 && b < 12;
      function validTable(t) {
        if (!validRows(t.b) || t.a.length !== width) return false;
        if (!v2) return true;
        return validRows(t.s) && days(t.b) + t.u === t.a[0] && days(t.s) === t.a[0] &&
          Array.isArray(t.span) && (!t.span.length || (t.span.length === 3 && t.span.slice(0,2).every(finite) && iso(t.span[2] + '-01')));
      }
      if (!iso(detail.first) || detail.first > detail.asof || !Array.isArray(detail.source) ||
          (detail.chartFirst && !iso(detail.chartFirst)) || (detail.chartLast && !iso(detail.chartLast)) ||
          ![5, 7].includes(detail.h?.length) || i >= detail.h.length ||
          ![detail.move,detail.sigma,detail.band].every(a => a?.length === detail.h.length) ||
          !detail.h.every(h => (!v2 || (finite(h.step) && h.step > 0 && (h.sizeBand === null || validBand(h.sizeBand)))) &&
            h.tables.length === YEARS.length && h.tables.every(validTable) &&
            h.events.every(e => iso(e[0]) && iso(e[1]) && e[1] < e[0] && e[0] < detail.asof &&
              (!v2 || (e.length === 10 && (e[2] === -1 || validBand(e[2])) && validBand(e[9]))))))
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
