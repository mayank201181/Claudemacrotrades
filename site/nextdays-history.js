// Watch > Next 2 days. Loaded only when a tested release is selected.
// Each row shares one release time and set of published figures across all markets.
const finite = Number.isFinite, dash = '—';
const login = 'The chart needs the desk login', noChart = 'No daily chart for this market';
const spans = [[2, '2Y'], [5, '5Y'], [10, '10Y'], [0, 'All']];
const FOUR = 2, DAILY = 4;
const windows = ['1 day before', '5 days before', 'First 4 hours', '24 trading hours', 'Day 1', '2 days'];
const SGT = new Intl.DateTimeFormat('en-GB', {timeZone: 'Asia/Singapore', year: 'numeric', month: 'short', day: 'numeric'});
const month = new Intl.DateTimeFormat('en-GB', {timeZone: 'Asia/Singapore', year: 'numeric', month: 'short'});
const clock = new Intl.DateTimeFormat('en-GB', {timeZone: 'Asia/Singapore', hour: '2-digit', minute: '2-digit', hourCycle: 'h23'});
const date = utc => SGT.format(new Date(utc));
const day = ms => new Date(ms + 8 * 3600e3).toISOString().slice(0, 10);
const iso = d => /^\d{4}-\d\d-\d\d$/.test(d) && finite(Date.parse(d));
const sign = n => n > 0 ? '+' : n < 0 ? '−' : '';
const move = (n, u) => {
  if (!finite(n)) return dash;
  if (u === '%') n = 100 * Math.expm1(n / 100);     // the file holds logs, the page shows ordinary percentages as Movers does
  const places = u === 'bp' ? 1 : 2;
  const amount = Math.abs(n);
  return sign(n) + (amount && +amount.toFixed(places) === 0 ? amount.toPrecision(1) : amount.toFixed(places)) + u;
};
const times = n => finite(n) ? n.toFixed(2) + 'x' : dash;
const published = (n, u, signed = false) => !finite(n) ? dash :
  (signed || n < 0 ? sign(n) : '') + (+Math.abs(n).toFixed(6)) + u;
const change = (n, prev) => finite(n) && finite(prev) ? published((n - prev) * 100, 'bp', true) : dash;
const direction = n => n > 0 ? 'Above' : n < 0 ? 'Below' : 'In line';

// The clear movers of nextdays/study.json. Almost every date shares its window with some release, so only these
// can explain a move away. A test holds this list to the study.
export const BIG = [
  'Australian CPI', 'Australian GDP', 'Australian jobs', 'Bank of Canada decision', 'Bank of England decision',
  'Bank of Japan decision', 'Canadian jobs', 'Fed decision', 'MAS policy statement', 'New Zealand jobs',
  'RBA decision', 'RBNZ decision', 'Riksbank decision', 'SNB decision', 'UK jobs and pay', 'US CPI',
  'US ISM manufacturing', 'US employment cost index', 'US payrolls'];

const shared = () => !window.MacroDeskChartData || window.MacroDeskChartData.shared();

// nextdays.json can use a different line of the same release. Keep its forecast
// separate from the historical comparisons. A previous figure is never a poll.
function coming(e, detail) {
  if (!e.cons || ['US_10Y', 'US_30Y'].includes(e.id)) return 'No consensus on record';
  const rate = s => /^[+−-]?\d+(\.\d+)?%$/.test(s) ? Number(s.slice(0, -1).replace('−', '-')) : null;
  const expected = detail.policy && change(rate(e.cons), rate(e.prev));
  const caution = ['US_PPI', 'US_RETAIL', 'US_DURABLES', 'DE_CPI', 'FR_CPI', 'CA_CPI'].includes(e.id);
  return 'Calendar consensus ' + e.cons + (expected && expected !== dash ? ' (' + expected + ' expected)' : '') +
    (caution ? ' · The calendar may quote a different measure.' : '');
}

function cutoff(years) {
  if (!years) return '';
  const now = day(Date.now()), d = new Date(now);
  d.setUTCFullYear(d.getUTCFullYear() - years);
  if (now.endsWith('02-29') && d.getUTCDate() === 1) d.setUTCDate(0);
  return d.toISOString().slice(0, 10);
}

// Python's b85 alphabet saves another 6% on the two widest market tables.
function base85(text) {
  const alphabet = '0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz!#$%&()*+-;<=>?@^_\x60{|}~';
  if (text.length % 5 === 1) throw Error('Incomplete data');
  const result = new Uint8Array(Math.floor(text.length * 4 / 5));
  let pos = 0;
  for (let i = 0; i < text.length; i += 5) {
    let word = 0;
    for (let k = 0; k < 5; k++) {
      const digit = i+k < text.length ? alphabet.indexOf(text[i+k]) : 84;
      if (digit < 0) throw Error('Invalid data');
      word = 85*word + digit;
    }
    if (word > 0xffffffff) throw Error('Invalid word');
    for (let shift = 24; shift >= 0 && pos < result.length; shift -= 8) result[pos++] = word >>> shift;
  }
  return result;
}

function unpack(text, compact = false) {
  const bytes = compact ? base85(text) : Uint8Array.from(atob(text), c => c.charCodeAt(0));
  return new Response(new Blob([bytes]).stream().pipeThrough(new DecompressionStream('gzip')));
}

// The public file groups like bytes across releases for compression. See
// nextdays/history.py. The two close dates are offsets from the UTC release day.
function decode(rows, {markets, compact}, tape, extra) {
  const width = markets.length, n = rows.length * width;
  if (tape.length !== 34 * n) throw Error('Incomplete market data');
  rows.forEach((row, r) => {
    const start = Date.parse(row[0].slice(0, 10)), overlaps = row[6];
    const session = b => b === 255 ? null : new Date(start + (b - 127) * 86400e3).toISOString().slice(0, 10);
    row[6] = markets.map(({unit}, m) => {
      const i = compact ? m * rows.length + r : r * width + m;
      const byte = col => tape[col * n + i];
      if (byte(30) === 255) return null;
      const v = [], shares = [];
      for (let j = 0; j < 12; j++) {
        const u = compact ? byte(j) + 256 * byte(j + 12) : byte(2 * j) + 256 * byte(2 * j + 1);
        const moveScale = (unit === 'bp' ? 100 : 1000) / (compact && j !== DAILY ? 10 : 1);
        const scale = j < 6 ? moveScale : (j === 10 ? 1000 : 100);
        const value = !compact ? u - 32767 : j >= 6 ? u : (u & 1) ? -(u + 1) / 2 : u / 2;
        v.push(u === 65535 ? null : value / scale);
        if (j >= 6) {
          const share = byte(18 + j);
          const correction = compact ? Math.floor(100 * scale ** 2 / (scale ** 2 + u ** 2)) - 100 : 0;
          shares.push(share === 255 ? null : share + correction);
        }
      }
      v.push(...shares);
      v.push(byte(30), byte(31) === 255 ? null : overlaps[byte(31)], session(byte(32)), session(byte(33)));
      return v;
    });
  });
  // Exact values outside the integer scale.
  for (const [i, col, v] of extra) {
    if (!Number.isInteger(i) || !Number.isInteger(col) || col < 0 || col > 11 || !finite(v)) throw Error('Invalid override');
    rows[Math.floor(i / width)][6][i % width][col] = v;
  }
}

async function load(base, id, request) {
  if (!/^[A-Z0-9_]+$/.test(id)) throw Error('Unknown release');
  const url = new URL('events_history/' + id + '.json', base);
  url.searchParams.set('t', Math.floor(Date.now() / 300e3));
  const res = await (window.MacroDeskRead || fetch)(url, {signal: request.signal, cache: 'no-cache',
    credentials: 'omit', redirect: 'error', referrerPolicy: 'no-referrer'});
  if (!res.ok) throw Error('Missing file');
  const d = await res.json();
  if (d?.v !== 1 || d.kind !== id || !d.markets?.length || !Array.isArray(d.sources) || !Array.isArray(d.gaps) ||
      !d.markets.every(m => m.id && m.name && ['%', 'bp'].includes(m.unit))) throw Error('Different release');
  const [[rows, extra], tape] = await Promise.all([unpack(d.data).json(), unpack(d.tape, d.compact).arrayBuffer()]);
  decode(rows, d, new Uint8Array(tape), extra);
  d.rows = rows.map(([utc, actual, cons, prev, surprise, unit, markets, note]) => {
    // The calendar puts a date-only OPEC meeting at 23:59 Vienna, after
    // midnight here. Keep the meeting date and suppress the placeholder clock.
    const dayOnly = note?.startsWith('Day only');
    const t = Date.parse(dayOnly && id === 'OPEC' ? utc.slice(0, 10) : utc);
    if (!finite(t) || (finite(surprise) && !(finite(actual) && finite(cons))) ||
        ![actual, cons, prev, surprise].every(n => n === null || finite(n)))
      throw Error('Invalid release');
    return {t, dayOnly, actual, cons, prev, surprise, unit: unit || '', markets, note, pending: d.pending?.[utc]};
  });
  return d;
}

// Flat market records hold six signed moves, their sizes and their ordinary-day
// frequencies in the order above, then the flags and exact day 1 chart labels.
function observation(row, index) {
  const v = row.markets[index] || [];
  const [check, overlap, start, end] = v.slice(18);
  let progress;
  if (row.pending?.includes(index)) {
    if (!finite(v[DAILY])) progress = 'Waiting for closes';
    else if (v[5] == null) progress = 'Day 1 only';
  }
  return {...row, moves: v.slice(0, 6), sizes: v.slice(6, 12), shares: v.slice(12, 18), check, overlap, start, end, progress};
}

function median(values) {
  if (!values.length) return null;
  const a = values.slice().sort((a, b) => a - b);
  return (a[(a.length - 1) >> 1] + a[a.length >> 1]) / 2;
}

// Recalculate after every lookback change. Each window uses its own available observations.
function stats(rows, i) {
  const changes = rows.map(r => r.moves[i]).filter(finite);
  const ratios = rows.filter(r => finite(r.moves[i])).map(r => r.sizes[i]).filter(finite);
  const up = changes.filter(n => n > 0).length, down = changes.filter(n => n < 0).length;
  return {n: changes.length, median: median(changes), up, down,
    rate: changes.length ? +(100 * up / changes.length).toFixed(1) + '%' : dash,
    count: ratios.length, bigger: ratios.filter(n => n > 1).length, size: median(ratios)};
}

export function open({button, event, marketId}, {node, seg, when, base}) {
  const sheet = node('dialog', 'tc-sheet nd-sheet'), heading = node('header', 'tc-heading');
  const title = node('h2', '', event.name + ' · Past releases'), closeButton = node('button', '', 'Close');
  title.id = 'nd-title';
  sheet.setAttribute('aria-labelledby', title.id);
  closeButton.type = 'button';
  closeButton.onclick = () => close();
  heading.append(title, closeButton);
  const status = node('p', 'small muted', 'Loading past releases…'), body = node('div');
  status.setAttribute('role', 'status');
  sheet.append(heading, status, body);
  const token = String(Date.now()), request = new AbortController();
  const back = () => { if (history.state?.deskRelease !== token) close(false); };
  const height = new ResizeObserver(() => sheet.style.setProperty('--nd-heading', heading.offsetHeight + 'px'));
  let detail, index, pending, years = 0, alone = false, sort = 'date', desc = true;
  function close(pop = true) {
    if (!sheet.open) return;
    request.abort();
    pending?.abort();
    height.disconnect();
    window.removeEventListener('popstate', back);
    if (document.querySelector('.history-chart[open]')) window.MacroDeskHistoryChart?.close();
    sheet.close();
    sheet.remove();
    if (button.isConnected) button.focus({preventScroll: true});
    if (pop && history.state?.deskRelease === token && !history.state?.deskHistoryChart) history.back();
  }
  sheet.addEventListener('cancel', e => { e.preventDefault(); close(); });
  document.body.append(sheet);
  sheet.showModal();
  height.observe(heading);
  history.pushState({...history.state, deskRelease: token}, '');
  window.addEventListener('popstate', back);

  // The date in Singapore can be a day ahead of the market session. The release
  // file supplies the exact two session labels. Never substitute a nearby bar.
  async function chart(market, start, end, feedback) {
    if (shared()) { feedback.textContent = login; return; }
    pending?.abort();
    const ctl = pending = new AbortController();
    const timer = setTimeout(() => ctl.abort(), 15000);
    feedback.textContent = 'Loading chart…';
    try {
      const item = await window.MacroDeskChartData.historySeries(market.chart, ctl.signal);
      if (!item) { feedback.textContent = noChart; return; }
      if (!item.data.d.includes(end)) { feedback.textContent = 'No daily chart for this date'; return; }
      if (!window.MacroDeskHistoryChart) await import('./history-chart.js');
      if (!sheet.open || !feedback.isConnected || ctl.signal.aborted || shared()) return;
      feedback.textContent = '';
      await window.MacroDeskHistoryChart.open({...item, event: {start, end}});
    } catch (err) {
      feedback.textContent = [401, 403].includes(err.status) ? login : 'Chart unavailable. Try again.';
    } finally {
      clearTimeout(timer);
      if (ctl.signal.aborted) feedback.textContent = pending === ctl ? 'Chart unavailable. Try again.' : '';
    }
  }

  function table(cls, name, labels) {
    const el = node('table', cls), head = el.createTHead().insertRow();
    el.setAttribute('aria-label', name);
    for (const label of labels) {
      const th = node('th', '', label);
      th.scope = 'col';
      head.append(th);
    }
    el.createTBody();
    return el;
  }
  function line(t, label, values, few = false) {
    const tr = t.tBodies[0].insertRow(), th = node('th', '', label);
    th.scope = 'row';
    tr.append(th, ...values.map(v => node('td', '', v)));
    if (few) {
      tr.className = 'muted';
      th.append(node('small', '', 'few cases'));
    }
    return tr;
  }

  function summary(rows, market) {
    const u = market.unit, usable = rows.filter(r => finite(r.sizes[DAILY]) && finite(r.moves[DAILY]));
    const d = stats(usable, DAILY), lead = node('p', 'nd-summary'), by = node('p', 'nd-by');
    const largest = usable.reduce((best, r) => !best || r.sizes[DAILY] > best.sizes[DAILY] ? r : best, null);
    if (d.n) {
      const normal = median(usable.map(r => Math.abs(r.moves[DAILY])));
      const proxy = market.source?.includes('CNY proxy for CNH') ? ' (CNY proxy for daily moves)' : '';
      const count = d.n === rows.length ? d.n + (d.n === 1 ? ' release' : ' releases') :
        d.n + ' of ' + rows.length + ' releases with a day 1 comparison';
      lead.append('For ' + event.name + ' (' + count + ' since ' + month.format(rows.at(-1).t) + '), ' + market.name + proxy + ' moved ',
        node('strong', '', move(normal, u).replace('+', '')), ' on the median day, ',
        node('strong', '', times(d.size)), ' an ordinary day, and more than ordinary on ' + d.bigger + ' of ' + d.n + '.');
    } else lead.textContent = 'No day 1 sizes for ' + market.name + ' in this selection.';
    const reactions = table('nd-reactions', 'Median moves by surprise', ['Consensus', 'Cases', 'Day 1', 'Up', 'Cases', '4 hours', 'Up']);
    for (const s of [1, 0, -1]) {
      const group = rows.filter(r => finite(r.surprise) && Math.sign(r.surprise) === s);
      const daily = stats(group, DAILY), hourly = stats(group, FOUR), label = direction(s);
      const tr = line(reactions, label, [daily.n, move(daily.median, u), daily.rate, hourly.n, move(hourly.median, u), hourly.rate],
        daily.n < 8);
      if (hourly.n < 8 && daily.n >= 8) {
        for (const cell of [...tr.cells].slice(4)) cell.className = 'muted';
        tr.cells[4].append(node('small', '', 'few cases'));
      }
      if (s && daily.n) {
        const lower = daily.median < 0;
        const way = daily.median === 0 ? 'flat' : (lower ? 'down ' : 'up ') + move(Math.abs(daily.median), u).replace('+', '');
        const text = label + ' consensus (' + daily.n + '), ' + way + (lower ? ', lower on ' + daily.down : ', higher on ' + daily.up);
        by.append(node('span', daily.n < 8 ? 'muted' : '', text + (daily.n < 8 ? ' · few cases. ' : '. ')));
      }
    }
    const hasConsensus = rows.some(r => finite(r.cons)), missing = rows.filter(r => !finite(r.surprise)).length;
    if (!hasConsensus && rows.length) by.textContent = 'No consensus on record.';
    const grid = table('nd-windows', 'Before and after', ['Window', 'Cases', 'Median', 'Size', 'Over ordinary']);
    windows.forEach((label, i) => {
      const x = stats(rows, i);
      line(grid, label, [x.n, move(x.median, u), times(x.size), x.count ? x.bigger + ' of ' + x.count : dash]);
    });
    const facts = node('div', 'nd-facts'), before = node('section'), after = node('section');
    before.append(node('h3', '', 'Before and after'), grid);
    if (largest) before.append(node('p', 'small', 'Largest day 1 by size · ' + date(largest.t) + ', ' +
      move(largest.moves[DAILY], u) + ' (' + times(largest.sizes[DAILY]) + ').'));
    facts.append(before);
    if (hasConsensus) {
      after.append(node('h3', '', 'Median moves by surprise'), reactions,
        node('p', 'small muted', 'Up is the share of moves above zero.' + (missing ? ' No surprise recorded for ' + missing + '.' : '')));
      facts.append(after);
    }
    return {lead, by, facts};
  }

  function controls(all, clean) {
    const box = node('div', 'nd-controls');
    const choice = node('select');
    choice.setAttribute('aria-label', 'Market');
    detail.markets.forEach(m => choice.add(new Option(m.name, m.id)));
    choice.selectedIndex = index;
    choice.onchange = () => { index = choice.selectedIndex; render('select'); };
    const groups = [[false, 'All releases (' + all.length + ')'], [true, 'No other big release (' + clean.length + ')']];
    const overlaps = seg('Releases', groups, alone, v => {
      alone = v;
      render('[aria-label="Releases"] .active');
    });
    if (all.length !== clean.length) {
      [all, clean].forEach((rows, i) => {
        const {size, count} = stats(rows, DAILY);
        overlaps.children[i].append(node('small', '', count ? 'Day 1 median ' + times(size) : 'No day 1 sizes'));
      });
    }
    box.append(choice, seg('History length', spans, years, n => {
      years = n;
      render('[aria-label="History length"] .active');
    }), overlaps);
    return box;
  }

  // The detail below each date includes every horizon, its own ordinary move
  // and the frequency of moves at least this large on non-release dates.
  function more(r, market) {
    const box = node('div', 'nd-extra');
    if (finite(r.prev)) box.append(node('p', 'small', 'Previous ' + published(r.prev, r.unit)));
    if (iso(r.start) && iso(r.end)) box.append(node('p', 'small', 'Day 1 compares the market closes of ' +
      date(r.start) + ' and ' + date(r.end) + '.'));
    const t = table('', 'All moves on ' + date(r.t), ['Window', 'Move', 'Size', 'At least as large']);
    windows.forEach((w, i) => line(t, w, [move(r.moves[i], market.unit), times(r.sizes[i]),
      finite(r.shares[i]) ? r.shares[i] + '%' : dash]));
    box.append(t, node('p', 'small muted', 'Last column shows the share of ordinary days with a move at least this large.'));
    return box;
  }

  function dates(rows, market, next) {
    const canChart = r => iso(r.start) && iso(r.end);
    const why = shared() ? login :
      !market.chart ? noChart : !rows.some(canChart) ? 'No chart dates in this selection' : '';
    const entries = node('section', 'nd-entries');
    entries.append(node('h3', '', 'Release dates · Singapore'),
      node('p', 'small muted', (why || 'Select a date for the day 1 chart') + '. Select a size for all six windows.'));
    if (detail.policy) entries.append(node('p', 'small muted', 'Below each rate is the change made or expected from the previous rate.'));
    const t = table('nd-dates', 'Releases and ' + market.name + ' moves',
      ['Date', 'Actual', 'Consensus', 'Surprise', '5 days before', 'First 4 hours', 'Day 1', '2 days', 'Size']);
    const columns = {date: 0, surprise: 3, size: 8};
    const value = r => sort === 'date' ? r.t : sort === 'surprise' ? r.surprise : r.sizes[DAILY];
    const head = t.tHead.rows[0];
    function draw() {
      pending?.abort();
      t.tBodies[0].replaceChildren();
      for (const [key, i] of Object.entries(columns)) {
        const th = head.cells[i];
        if (sort === key) th.setAttribute('aria-sort', desc ? 'descending' : 'ascending');
        else th.removeAttribute('aria-sort');
      }
      if (next) {
        const tr = t.tBodies[0].insertRow(), cell = tr.insertCell();
        cell.colSpan = 9;
        tr.className = 'nd-coming';
        cell.textContent = next;
      }
      const order = rows.slice().sort((a, b) => {
        const x = value(a), y = value(b);
        if (finite(x) !== finite(y)) return finite(x) ? -1 : 1;
        return (desc ? y - x : x - y) || b.t - a.t;
      });
      for (const r of order) {
        const tr = t.tBodies[0].insertRow(), th = node('th');
        tr.className = 'nd-release';
        th.scope = 'row';
        const feedback = node('small', 'warn');
        feedback.setAttribute('role', 'status');
        if (!why && canChart(r)) {
          const link = node('button', 'nd-link', date(r.t));
          link.type = 'button';
          link.setAttribute('aria-haspopup', 'dialog');
          link.title = market.name + ' chart at the close of ' + date(r.end);
          link.onclick = () => chart(market, r.start, r.end, feedback);
          th.append(link, feedback);
        } else th.textContent = date(r.t);
        th.append(node('small', 'muted', r.dayOnly ? 'Meeting date' : clock.format(r.t)));
        tr.append(th);
        for (const n of [r.actual, r.cons]) {
          const cell = tr.insertCell();
          cell.textContent = published(n, r.unit);
          if (detail.policy && finite(n) && finite(r.prev)) cell.append(node('small', '', change(n, r.prev)));
        }
        const surprise = tr.insertCell();
        if (finite(r.surprise)) {
          surprise.textContent = detail.policy ? published(r.surprise * 100, 'bp', true) :
            published(r.surprise, r.unit === '%' ? 'pp' : r.unit, true);
          surprise.append(node('small', '', direction(r.surprise)));
        } else surprise.textContent = finite(r.cons) ? dash : 'No consensus on record';
        for (const i of [1, 2, 4, 5]) tr.insertCell().textContent = move(r.moves[i], market.unit);
        const expand = node('button', 'nd-size', times(r.sizes[DAILY]));
        expand.type = 'button';
        expand.setAttribute('aria-label', 'Size ' + times(r.sizes[DAILY]) + ' and all moves on ' + date(r.t));
        expand.setAttribute('aria-expanded', 'false');
        tr.insertCell().append(expand);
        const notes = [r.note, r.progress, r.check && 'Check print', r.overlap && 'Same day as ' + r.overlap].filter(Boolean);
        let last = tr;
        if (notes.length) {
          last = t.tBodies[0].insertRow();
          last.className = 'nd-flags';
          const cell = last.insertCell();
          cell.colSpan = 9;
          cell.textContent = notes.join(' · ');
        }
        let extra;
        expand.onclick = () => {
          if (extra) { extra.remove(); extra = null; }
          else {
            extra = node('tr', 'nd-inset');
            const cell = extra.insertCell();
            cell.colSpan = 9;
            cell.append(more(r, market));
            last.after(extra);
          }
          expand.setAttribute('aria-expanded', String(!!extra));
        };
      }
    }
    for (const [key, i] of Object.entries(columns)) {
      const th = head.cells[i], b = node('button', '', th.textContent);
      b.type = 'button';
      b.onclick = () => {
        desc = sort !== key || !desc;
        sort = key;
        draw();
        if (t.getBoundingClientRect().top < heading.getBoundingClientRect().bottom)
          sheet.scrollTop += t.getBoundingClientRect().top - heading.getBoundingClientRect().bottom;
      };
      th.replaceChildren(b);
    }
    draw();
    entries.append(t);
    return entries;
  }

  function render(focus) {
    const market = detail.markets[index], start = cutoff(years);
    const all = detail.rows.filter(r => day(r.t) >= start).map(r => observation(r, index));
    const clean = all.filter(r => !BIG.some(name => r.overlap?.includes(name))), rows = alone ? clean : all;
    const next = Date.parse(event.utc) > Date.now() && 'Coming · ' + when(event.utc, event.id) + ' · ' + coming(event, detail);
    const {lead, by, facts} = summary(rows, market);
    const filters = controls(all, clean);
    const notes = node('div', 'small muted nd-method');
    notes.append(node('p', '', 'Sizes compare the absolute move with its average over the previous 42 sessions. ' +
      'Day 1 runs from the last close before release to the first close after it. No other big release omits the dates when one of the other clear movers fell between those closes. ' +
      'Blank windows reflect data gaps, contract switches or breaks that keep the public files from revealing a continuous daily price path.'),
      node('p', '', (market.first ? 'Daily moves from ' + date(market.first) + '. ' : '') +
        (market.hourly ? 'Hourly moves from ' + date(market.hourly) + '. ' : '') +
        [market.source, ...detail.sources].filter(Boolean).join(' · ')));
    const foot = node('p', 'small muted', 'These are past moves, not forecasts. The study found that a release’s tier is firm, but the order of its three markets is not.');
    body.replaceChildren(lead, by, filters);
    if (detail.warning) body.append(node('p', 'small warn', detail.warning));
    if (detail.gaps.length) body.append(node('p', 'small warn', detail.gaps.join(' ')));
    if (rows.length) body.append(facts, dates(rows, market, next));
    else {
      lead.textContent = all.length ? 'Every day 1 window for ' + market.name + ' included another big release. Select All releases to see the dates.' :
        'No releases in this period. Select a longer history to see earlier dates.';
      if (next) body.append(node('p', 'small', next));
    }
    body.append(notes, foot);
    if (focus) filters.querySelector(focus).focus({preventScroll: true});
  }

  const timer = setTimeout(() => request.abort(), 12000);
  load(base, event.id, request).then(d => {
    if (!sheet.open) return;
    detail = d;
    index = marketId ? detail.markets.findIndex(m => m.id === marketId) : 0;
    if (index < 0) throw Error('Market unavailable');
    if (d.measure && d.measure !== event.name) title.append(node('small', 'muted', d.measure));
    render();
    status.hidden = true;
  }).catch(() => {
    status.className = 'small warn';
    status.textContent = 'Past releases unavailable. Reopen to retry.';
  }).finally(() => clearTimeout(timer));
}
