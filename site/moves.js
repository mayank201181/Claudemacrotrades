/* Macro Desk — Movers tab (22 Dec 2026, owner's ask; a view of Attention until 25 Dec). Which markets moved most against their own usual move,
   over 1, 2, 5, 10 and 20 sessions. seasonality/moves.py builds moves.json inside the History job (seasonality-data
   branch, no price levels); this file reads, sorts and draws it. A market whose last close is older than the
   edition's says so on its row. app.js calls MacroDeskMoves.tab(el, deps). */
(() => {
  'use strict';
  const URL_ = 'https://raw.githubusercontent.com/mayank201181/Claudemacrotrades/seasonality-data/';
  const GROUPS = ['FX', 'FX crosses', 'Rates', 'Bonds', 'Commodities', 'Equities', 'Credit', 'Vol'];
  const SHOWN = 30, HORIZONS = [1, 2, 5, 10, 20], DAY = 86400e3;
  const YEARS = [1, 2, 5, 10, 20, 0];
  const lookbacks = YEARS.map((y, i) => [i, y ? y + 'Y' : 'Max']);
  // null means latest, '' means waiting for the newest date. Never persist a past date across visits.
  const ui = {h: 0, group: '', way: 0, all: false, look: 3, date: null};
  try {
    const saved = sessionStorage.getItem('moves-lookback');
    if (saved && /^[0-5]$/.test(saved)) ui.look = Number(saved);
  } catch { /* private browsing */ }
  let cache, ranks, sheet;

  const fin = v => typeof v === 'number' && Number.isFinite(v);
  const node = (tag, cls, txt) => {
    const el = document.createElement(tag);
    if (cls) el.className = cls;
    if (txt != null) el.textContent = String(txt);
    return el;
  };
  const iso = s => typeof s === 'string' && /^\d{4}-\d\d-\d\d$/.test(s) && fin(Date.parse(s)) && new Date(s).toISOString().startsWith(s);
  const dateText = new Intl.DateTimeFormat('en-GB', {weekday: 'short', day: 'numeric', month: 'short', timeZone: 'UTC'});
  const day = s => dateText.format(new Date(s)).replace(',', '');
  const signed = (v, d) => (Number(v.toFixed(d)) > 0 ? '+' : '') + (Number(v.toFixed(d)) === 0 ? (0).toFixed(d) : v.toFixed(d));
  const sigma = v => fin(v) ? signed(v, 1) + 'σ' : '—';
  const big = v => fin(v) && Number(Math.abs(v).toFixed(1)) >= 2;      // whatever the table prints as 2.0
  function move(v, unit, minimum = 0) {
    if (!fin(v)) return '';
    const a = Math.abs(v);
    const places = a && a < .01 ? 3 : unit === '%' ? (a >= 9.995 ? 1 : 2) : a && a < .1 ? 2 : 1;
    return signed(v, Math.max(places, minimum)) + (unit === 'pts' ? ' pts' : unit);
  }

  // The latest New York close the edition should hold: 17:00 New York in winter plus three hours for the build.
  function expected(now) {
    let d = new Date(now - 25 * 3600e3);
    const shut = x => [0, 6].includes(x.getUTCDay()) || ['01-01', '12-25'].includes(x.toISOString().slice(5, 10));
    while (shut(d)) d = new Date(d - DAY);
    return d.toISOString().slice(0, 10);
  }

  function valid(d) {
    return d?.version === 1 && iso(d.asof) && fin(Date.parse(d.built_at)) && Date.parse(d.built_at) <= Date.now() + 300e3 &&
      JSON.stringify(d.horizons) === JSON.stringify(HORIZONS) && Array.isArray(d.rows) && d.rows.length > 0 &&
      d.rows.every(r => typeof r.name === 'string' && GROUPS.includes(r.group) && iso(r.last) &&
        ['%', 'bp', 'pts'].includes(r.unit) && [r.move, r.sigma].every(x => Array.isArray(x) && x.length === 5));
  }

  async function get(file, timeout = 10000) {
    const ctl = new AbortController(), timer = setTimeout(() => ctl.abort(), timeout);
    try {
      const res = await fetch(URL_ + file + '?t=' + Math.floor(Date.now() / 300e3), {cache: 'no-cache', credentials: 'omit',
        referrerPolicy: 'no-referrer', redirect: 'error', signal: ctl.signal});
      if (!res.ok) throw new Error('HTTP ' + res.status);
      return await res.json();
    } finally { clearTimeout(timer); }
  }

  async function load() {
    if (cache && Date.now() - cache.at < 5 * 60e3) return cache.data;
    const d = await get('moves.json');
    if (!valid(d)) throw new Error('Unexpected file');
    cache = {data: d, at: Date.now()};
    return d;
  }

  // The files can reach the CDN separately, including on a same-day settlement update.
  const sameEdition = (file, d) => file?.version === 1 && file.asof === d.asof && file.built_at === d.built_at;
  function dateIndex(file, d) {
    if (!sameEdition(file, d) || !Array.isArray(file.dates) || !file.dates.length ||
        !file.dates.every(({date, count}, i, all) => iso(date) && (!i || date < all[i - 1].date) &&
          Number.isInteger(count) && count > 0 && count <= d.rows.filter(r => r.last >= date).length)) throw Error('Invalid dates');
    return file.dates;
  }

  function snapshot(file, d, {date, count}) {
    const markets = new Map(d.rows.map(r => [r.id, r]));
    if (!sameEdition(file, d) || file.date !== date || !Array.isArray(file.rows) || file.rows.length !== count ||
        markets.size !== d.rows.length) throw Error('Wrong edition');
    const vector = a => Array.isArray(a) && a.length === HORIZONS.length;
    const rank = p => p === null || (Number.isInteger(p) && p >= 0 && p <= 100);
    const rows = file.rows.map(r => {
      const market = markets.get(r.id);
      if (!market || typeof r.id !== 'string' || date > market.last || !iso(r.first) || r.first > date ||
          ![r.move, r.sigma].every(a => vector(a) && a.every(v => v === null || fin(v))) ||
          (market.last === date && ['move', 'sigma'].some(k => r[k].some((v, i) => market[k][i] !== v))) ||
          !vector(r.p) || !r.p.every(a => Array.isArray(a) && a.length === YEARS.length && a.every(rank)) ||
          r.move.some((v, i) => v === null && (r.sigma[i] !== null || r.p[i].some(fin))) ||
          [r.private, r.late].some(v => v !== undefined && typeof v !== 'boolean') ||
          (r.disputed !== undefined && !(Array.isArray(r.disputed) && r.disputed.every(s => iso(s) && s <= date))) ||
          (r.from !== undefined && !(iso(r.from) && r.from < date)) ||
          (r.unit !== undefined && (market.last === date || !['%', 'pts'].includes(r.unit) || market.unit === 'bp')) ||
          (r.contract !== undefined && typeof r.contract !== 'string')) throw Error('Invalid reading');
      markets.delete(r.id); // catches duplicates and leaves exactly the omitted markets
      const {name, group, unit} = market;
      return {...r, name, group, unit:r.unit || unit, last:date, behind:0};
    });
    const left = [...markets.values()];
    if (left.some(r => r.last === date)) throw Error('Missing reading');
    return {date, rows, asof:d.asof, left};
  }

  function coverage({rows, date, left}) {
    const text = `${rows.length} of ${rows.length + left.length} markets have a close for ${day(date)}. `;
    if (!left.length) return node('p', 'mv-coverage', text + '0 left out.');
    const list = node('details', 'mv-coverage'), summary = node('summary', '', text);
    summary.append(node('strong', '', left.length + ' left out.'));
    list.append(summary);
    for (const group of GROUPS) {
      const names = left.filter(r => r.group === group).map(r => r.name);
      if (!names.length) continue;
      const line = node('p');
      line.append(node('strong', '', group), ' · ' + names.join(', '));
      list.append(line);
    }
    return list;
  }

  // A late settlement or a failed history build can leave two editions in flight.
  // Never hold up the moves table for the optional ranks.
  async function loadRanks() {
    if (ranks && Date.now() - ranks.at < 5 * 60e3) return ranks.rows;
    try {
      const d = await get('moves_rank.json', 6000);
      if (d?.version === 1 && d.rows && !Array.isArray(d.rows)) {
        ranks = {rows: d.rows, at: Date.now()};
        return ranks.rows;
      }
    } catch { /* the moves stand on their own */ }
    return {};
  }
  function percentile(r, rank, i, look) {
    if (!fin(r.move[i]) || rank?.last !== r.last || rank.move?.[i] !== r.move[i]) return null;
    const p = rank.p?.[i]?.[look];
    return Number.isInteger(p) && p >= 0 && p <= 100 ? p : null;
  }
  function ordinal(p) {
    const suffix = p >= 11 && p <= 13 ? 'th' : ({1: 'st', 2: 'nd', 3: 'rd'})[p % 10] || 'th';
    return fin(p) ? p + suffix : '—';
  }
  function cutoff(last, look) {
    if (!YEARS[look]) return '';
    const d = new Date(last);
    d.setUTCFullYear(d.getUTCFullYear() - YEARS[look]);
    if (d.getUTCDate() === 1 && last.endsWith('02-29')) d.setUTCDate(0);
    return d.toISOString().slice(0, 10);
  }
  const fullDate = new Intl.DateTimeFormat('en-GB', {day: 'numeric', month: 'short', year: 'numeric', timeZone: 'UTC'});
  const date = d => fullDate.format(new Date(d));

  // The two endpoints belong to this row's date. Never look up another day's dollar leg.
  function quoteNotes(r) {
    if (r.group !== 'FX' && r.group !== 'FX crosses') return [];
    const notes = new Map();
    for (const [start, times] of [[false, r.oldQuote], [true, r.oldStart]]) {
      if (!times || typeof times !== 'object' || (start && !fin(r.move[0]))) continue;
      for (const [pair, time] of Object.entries(times)) {
        if (notes.has(pair) || !/^(USD[A-Z]{3}|[A-Z]{3}USD)$/.test(pair) ||
            (r.group === 'FX' && r.id !== 'DXY' && r.id !== pair) ||
            typeof time !== 'string' || !/^(?:[01]\d|2[0-3]):00$/.test(time) || time === '16:00' || time === '17:00') continue;
        const leg = pair === r.id ? '' : pair.slice(0, 3) + '/' + pair.slice(3) + ' ';
        const text = start ? `1d starts from a ${time} price` : `price from ${time} New York`;
        notes.set(pair, leg + text + (time > '17:00' ? ' the night before' : ''));
      }
    }
    return [...notes.values()];
  }

  // Biggest first in the chosen direction. "All" leaves the crosses to their own list.
  function pick(rows, {h, group, way}) {
    return rows.filter(r => (group ? r.group === group : r.group !== 'FX crosses') &&
      (!way || (fin(r.sigma[h]) && Math.sign(r.sigma[h]) === way)))
      .sort((a, b) => (fin(b.sigma[h]) ? Math.abs(b.sigma[h]) : -1) - (fin(a.sigma[h]) ? Math.abs(a.sigma[h]) : -1) ||
        a.name.localeCompare(b.name));
  }

  function seg(label, options, current, choose) {
    const box = node('div', 'seg');
    box.setAttribute('role', 'group');
    box.setAttribute('aria-label', label);
    for (const [value, text] of options) {
      const b = node('button', value === current ? 'active' : '', text);
      b.type = 'button';
      b.setAttribute('aria-pressed', String(value === current));
      b.onclick = () => choose(value);
      box.append(b);
    }
    return box;
  }

  // The large detail module and that market's file load only on a cell or card click.
  async function detail(button, r, i, d, context, card) {
    if (button.ariaBusy === 'true') return;
    button.ariaBusy = 'true';
    const notice = button.closest('.att-tab').querySelector('.mv-notice');
    notice.textContent = '';
    try {
      const {open} = await import('./moves-history.js?c56');
      if (!context.live() || !button.isConnected || document.querySelector('.mv-sheet')) return;
      sheet = open({button, row: r, i, asof: d.asof, look: card ? YEARS.indexOf(0) : ui.look,
        choose: context.choose, ranks: context.reading, selected: !!d.date, card},
        {node, seg, get, move, sigma, date, iso, cutoff, percentile, lookbacks, HORIZONS, YEARS, expected});
    } catch {
      notice.textContent = 'Move history did not load. Select the move to retry.';
    } finally { button.removeAttribute('aria-busy'); }
  }

  function draw(box, d, context) {
    const again = change => { Object.assign(ui, change); draw(box, d, context); };
    const reading = r => d.date ? r : context.rows?.[r.id];
    const count = g => d.rows.filter(r => g ? r.group === g : r.group !== 'FX crosses').length;
    const rows = pick(d.rows, ui), h = HORIZONS[ui.h];
    const scope = (d.date ? rows : pick(d.rows, {...ui, way: 0})).filter(r => fin(r.sigma[ui.h]));
    const many = scope.filter(r => big(r.sigma[ui.h])).length;

    const filters = node('div', 'att-filters mv-filters'), paints = [];
    const look = seg('Lookback', lookbacks, ui.look, context.choose);
    const years = node('div', 'mv-look');
    years.append(node('span', 'small muted', 'Lookback'), look);
    filters.append(
      seg('Asset class', [['', `All ${count('')}`], ...GROUPS.filter(g => count(g) || ui.group === g).map(g => [g, `${g} ${count(g)}`])], ui.group,
        group => again({group, all: false})),
      seg('Direction', [[0, 'Absolute'], [1, 'Up'], [-1, 'Down']], ui.way, way => again({way, all: false})), years);

    const table = node('table', 'mv-table');
    const head = table.createTHead().insertRow();
    head.append(node('th', '', 'Market'));
    HORIZONS.forEach((n, i) => {
      const th = node('th', 'num'), b = node('button', '', `${n}d${i === ui.h ? ' ↓' : ''}`);
      b.type = 'button';
      b.title = `Sort by the biggest ${n}-day move against its usual move`;
      if (i === ui.h) th.setAttribute('aria-sort', 'descending');
      b.onclick = () => again({h: i});
      th.append(b);
      head.append(th);
    });
    const body = table.createTBody();
    for (const r of ui.all ? rows : rows.slice(0, SHOWN)) {
      const tr = body.insertRow(), name = node('th');
      name.scope = 'row';
      tr.dataset.name = r.name;
      name.append(node('span', '', r.name));
      const small = [ui.group ? '' : r.group, r.contract].filter(Boolean).join(' · ');
      if (small) name.append(node('small', 'muted', small));
      if (d.date) {
        if (r.from) name.append(node('small', 'muted', '1d from ' + day(r.from)));
        if (r.late) name.append(node('small', 'warn', 'Before late settlement'));
        if (r.private) name.append(node('small', 'muted', 'Some moves withheld'));
      } else if (r.last < d.asof) name.append(node('small', 'warn', `${day(r.last)} close` +
        (r.behind ? `, stale by ${r.behind} session${r.behind === 1 ? '' : 's'}` : ' (market closed since)')));
      else if (r.last > d.asof) name.append(node('small', 'muted', `${day(r.last)} close`)); // an Asian close, on a daytime rebuild
      for (const note of quoteNotes(r)) name.append(node('small', 'warn mv-quote', note));
      if (r.disputed?.length) name.append(node('small', 'warn', `second source differs on ${r.disputed.map(day).join(', ')}`));
      const short = node('small', 'muted');
      name.append(short);
      tr.append(name);
      paints.push(() => {
        const rank = reading(r), from = cutoff(r.last, ui.look);
        short.hidden = !(from && rank?.last === r.last && iso(rank.first) && rank.first > from && rank.first < r.last);
        short.textContent = short.hidden ? '' : '* Since ' + date(rank.first);
      });
      HORIZONS.forEach((n, i) => {
        const s = r.sigma[i], td = node('td', 'num' + (i === ui.h ? ' mv-on' : ''));
        const value = node('strong', !fin(s) ? 'muted' : big(s) ? 'mv-big' : '', sigma(s));
        const b = node('button', 'mv-cell'), badge = node('span', 'mv-rank');
        b.type = 'button';
        b.setAttribute('aria-haspopup', 'dialog');
        b.onclick = () => detail(b, r, i, d, context);
        const change = move(r.move[i], r.unit);
        b.append(value, node('small', '', change), badge);
        td.append(b);
        paints.push(() => {
          const p = percentile(r, reading(r), i, ui.look);
          badge.textContent = ordinal(p);
          badge.classList.toggle('mv-rare', p >= 90);
          badge.classList.toggle('mv-rarest', p >= 99);
          b.setAttribute('aria-label', [r.name, n + '-day move', fin(s) ? sigma(s) : 'no sigma', change,
            fin(p) ? ordinal(p) + ' percentile' : 'no percentile', lookbacks[ui.look][1], short.textContent].filter(Boolean).join(', '));
        });
        if (fin(s) && Math.abs(s) >= .05) {
          td.classList.add(s > 0 ? 'mv-up' : 'mv-down');
          td.style.setProperty('--mv', Math.min(34, Math.round(Math.abs(s) * 9)) + '%');
        }
        tr.append(td);
      });
    }

    context.paint = () => {
      [...look.children].forEach((b, i) => {
        b.classList.toggle('active', i === ui.look);
        b.setAttribute('aria-pressed', String(i === ui.look));
      });
      paints.forEach(paint => paint());
    };
    context.paint();
    const wrap = node('div', 'mv-wrap'), legend = node('p', 'small mv-legend'), notice = node('p', 'warn small mv-notice');
    notice.setAttribute('role', 'status');
    legend.append(node('span', 'mv-rank mv-rare', '90th'), ' or higher  ', node('span', 'mv-rank mv-rare mv-rarest', '99th'),
      ' or higher · * shorter history');
    wrap.append(table);
    box.replaceChildren(filters,
      node('p', 'small mv-count', `${many} of ${scope.length} moved 2σ or more over ${h} day${h > 1 ? 's' : ''}.` +
        (ui.group ? '' : ' FX crosses have their own list, so one currency does not fill the top.')), legend, notice, wrap);
    if (!d.date) box.prepend(context.scan);
    if (!rows.length) box.append(node('p', 'muted', 'No markets match.'));
    if (rows.length > SHOWN) {
      const more = node('button', 'ghost', ui.all ? `Top ${SHOWN} ▴` : `Show all ${rows.length} ▾`);
      more.type = 'button';
      more.setAttribute('aria-expanded', String(ui.all));
      more.onclick = () => again({all: !ui.all});
      box.append(more);
    }
    const notes = node('details', 'mv-notes small');
    const legacy = d.base?.[4] === 63;
    notes.append(node('summary', '', 'How it is measured, and what is missing'),
      node('p', '', 'The percentile compares the size of the move in either direction with earlier moves over the same number ' +
        'of sessions. Ties count half. It needs 120 past moves. The lookback counts calendar years from each market’s close. ' +
        'Max uses all available history. ' + (d.date ? 'Some moves are withheld to keep daily prices private.' :
          'Select any move to see the dates and what followed.')),
      node('p', '', 'Bands use σ before rounding. A move of exactly +3σ goes in +3 to +4, and −3σ in −4 to −3. ' +
        'Windows overlap, so one shock can count on several days. For separate times, start with the oldest move in the ' +
        'band and count another only when it starts at or after the previous one ended.'),
      node('p', '', legacy ? 'This edition uses average daily moves over one month (1d, 2d and 5d) or three months (10d and 20d). ' +
        'It scales them by 1.2533 and the square root of the number of sessions.' :
        'σ divides the move by 1.2533 times the average size of moves of the same length over the preceding ' +
        'month (1d and 2d), three months (5d and 10d) or six months (20d). The 10d and 20d estimates are rougher ' +
        'because few separate moves fit in that time.'),
      node('p', '', 'When the last FX update is at least two hours before the 17:00 New York cut, “price from” shows the ' +
        'end of its hourly bar because same-day moves can cover different hours. Older dates without hourly data are not checked. ' +
        'The dollar index and crosses use the dollar pairs at that cut.'),
      node('p', '', 'Yields, swaps, curves, spreads, fed funds and bank bills are in basis points: up means a higher yield or a ' +
        'wider spread. Volatility indices are in points. Each current commodity move stays on one futures contract at the ' +
        'exchange’s settlement, except the London Metal Exchange metals, which are the official 3-month price set at ' +
        'midday. A row that says “settlement window” was built before the settlement was out: it has the average price of the ' +
        'minutes in which the exchange sets it, 0.02% away on average. ' +
        (d.date ? 'Past commodity moves use the busiest available contract over the five sessions to that date. Expired contracts may be missing. ' :
          'Older moves can use the front month. See each market for which roll days are left out. ') +
        'Bond and equity funds are adjusted for dividends.'),
      node('p', '', 'Swap rates come from the trades reported to DTCC: the median of those done on trading venues from 15:00 to ' +
        '17:00 where the swap trades, or of the last three before 17:00. Large private trades at old prices are left out; they ' +
        'can pull a whole-day median 30 to 80bp off the market. Against official yields over the past year the daily change ' +
        'was good to about 1bp for the main dollar and euro swaps, and to 2 to 4bp for thin ones such as the UK 2 year and ' +
        'Canada. A row that says “median trade” is the History tab’s rate, up to two sessions old, used only when the trades could not be read.'),
      node('p', '', 'German yields, the French, Italian and Spanish 10 years and the Italian 2 year come from Eurex bond ' +
        'futures at the 17:15 Frankfurt settlement, so an ECB afternoon counts on its own day. The change is that of the most ' +
        'held contract, as the yield of the bond that is cheapest to deliver into it; over a month that can differ from the ' +
        'cash benchmark by a few basis points. Until that settlement is out, German rows are the Bundesbank’s and say “midday ' +
        'fixing”. Australia’s 3 and 10 year yields are the Sydney futures, which quote a yield. The Swiss 10 year is the ' +
        'National Bank’s, set at 13:00 in Zurich. The Hong Kong, Indonesia, Philippines and Thailand curves are the Asian ' +
        'Development Bank’s, in whole basis points. No free daily source was found for New Zealand bond yields or the MOVE ' +
        'index.'),
      node('p', '', 'A dash means a session is missing, there is too little history, or the market did not move at all on most ' +
        'days. The 1 and 2 day columns allow no gap and the longer ones allow one missing close. A swap has a rate only on ' +
        'days it trades, so its 5, 10 and 20 day moves may start up to two sessions early, with σ scaled for the extra days. ' +
        '“Second source differs” names a close used here that is more than 2bp (yields), 0.25% (prices) or 0.1% (FX) away ' +
        'from another source, with nothing yet to say which is right.'));
    const list = (title, items) => {
      if (items?.length) notes.append(node('p', '', title + ' ' + items.map(x => typeof x === 'string' ? x :
        `${x.name} (${day(x.last)})`).join(', ') + '.'));
    };
    list('Left out, last close more than five sessions old:', d.late);
    list('Left out until enough closes are stored:', d.short);
    list('Did not load in this edition:', d.missing);
    box.append(notes);
    if (wanted) {
      const row = [...body.rows].find(x => x.dataset.name === wanted);
      wanted = '';
      if (row) window.MacroDeskAttention?.reveal(row);
    }
  }

  // Search: every market with its moves, and the way to its row.
  let wanted = '';
  async function list() {
    const d = await load(), due = expected(Date.now());
    const old = d.asof < due ? ` · STALE by ${Math.round((Date.parse(due) - Date.parse(d.asof)) / DAY)}d, ${day(due)} close is out` : '';
    return d.rows.map(r => ({name: r.name, group: r.group, d: r.last, from: r.group, words: `${r.name} ${r.group}`,
      text: `${r.name}: ` + [0, 2, 4].filter(i => fin(r.move[i])).map(i => `${HORIZONS[i]}d ${move(r.move[i], r.unit)} (${sigma(r.sigma[i])})`).join(', ') +
        quoteNotes(r).map(note => ' · ' + note).join('') +
        (r.behind ? ` · stale by ${r.behind} session${r.behind === 1 ? '' : 's'}` : '') + (r.disputed?.length ? ` · second source differs on ${r.disputed.map(day).join(', ')}` : '') + old}));
  }
  function aim(name) {
    const r = cache?.data.rows.find(x => x.name === name);
    if (r) { Object.assign(ui, {group: r.group, way: 0, all: true, date: null}); wanted = name; }
  }

  let stop = () => {};
  async function render(host, meta, live) {
    stop();
    let shown = null, busy = false;
    const picker = node('div', 'mv-date'), info = node('div'), box = node('div'), scan = node('div');
    const mode = seg('View', [[false, 'Last market update'], [true, 'Selected date']], ui.date !== null,
      selected => { if (selected !== (ui.date !== null)) show(selected ? '' : null); });
    const select = node('select');
    select.setAttribute('aria-label', 'Market date');
    select.onchange = () => show(select.value);
    picker.append(mode, select);
    info.setAttribute('role', 'status');
    const context = {live, scan, choose(value) {
      ui.look = value;
      try { sessionStorage.setItem('moves-lookback', String(value)); } catch { /* private browsing */ }
      context.paint();
    }};
    // Never hold up the table. A late settlement can change the edition without changing its date.
    let request = 0, lastScan;
    function clearScan() {
      request++;
      lastScan = null;
      scan.replaceChildren();
    }
    function stamp(d) {
      const due = expected(Date.now()), late = d.asof < due;
      const title = ui.date === null ? 'Closes to ' + day(d.asof) :
        ui.date ? 'Selected ' + day(ui.date) + ' ' + ui.date.slice(0, 4) : 'Selected date';
      meta.textContent = title + ' · built ' +
        new Date(Date.parse(d.built_at) + 8 * 3600e3).toISOString().slice(0, 16).replace('T', ' ') + ' SGT' +
        (late ? ` · ${ui.date === null ? '' : 'Edition '}STALE by ${Math.round((Date.parse(due) - Date.parse(d.asof)) / DAY)}d, ${day(due)} close is out` : '');
      meta.className = late ? 'small warn' : 'small muted';
      if (late) clearScan(); // A request can straddle the next edition's deadline.
    }
    async function refreshScan(d) {
      const token = ++request;
      try {
        const [{panel}, data] = await Promise.all([import('./moves-scan.js'), get('moves_scan.json', 6000)]);
        if (token !== request || !live()) return;
        if (d.asof < expected(Date.now())) return clearScan();
        const text = JSON.stringify(data);
        if (text === lastScan) return; // Keep expanded groups and the Back button's focus target.
        const open = (b, r, card) => detail(b, r, HORIZONS.indexOf(card.h), d, context, card);
        scan.replaceChildren(panel(data, d, {node, move, sigma, date, iso, open}));
        lastScan = text;
      } catch { if (token === request) clearScan(); }
    }
    // Only an explicit date request needs the index. A new edition, another pick or
    // switching to latest invalidates every pending response, even on the same day.
    let dates, revision = 0, failed = false;
    function show(value) {
      revision++;
      const selected = value !== null;
      ui.date = value;
      failed = false;
      [...mode.children].forEach((b, i) => {
        b.classList.toggle('active', Boolean(i) === selected);
        b.setAttribute('aria-pressed', String(Boolean(i) === selected));
      });
      select.hidden = !selected || !dates;
      info.replaceChildren();
      stamp(shown);
      if (!selected) {
        draw(box, shown, context);
        if (shown.asof >= expected(Date.now())) refreshScan(shown);
        return;
      }
      clearScan();
      box.replaceChildren();
      info.textContent = 'Loading selected date…';
      loadDate(value, revision);
    }
    async function loadDate(value, token) {
      const current = () => token === revision && live();
      try {
        if (!dates) {
          const index = await get('moves_dates.json');
          if (!current()) return;
          dates = dateIndex(index, shown);
          select.replaceChildren(...dates.map(({date, count}) =>
            new Option(`${day(date)}, ${count} market${count === 1 ? '' : 's'}`, date)));
          select.hidden = false;
        }
        // Open on the newest full day: a holiday with a handful of closes stays in the list only.
        const full = Math.max(...dates.map(d => d.count)) / 2;
        const entry = dates.find(d => d.date === value) || dates.find(d => d.count >= full);
        ui.date = select.value = entry.date;
        stamp(shown);
        const file = await get('moves_dates/' + entry.date + '.json');
        if (!current()) return;
        const data = snapshot(file, shown, entry);
        info.replaceChildren(coverage(data), node('div', 'small muted', 'Includes later corrections to past closes.'));
        if (value && value !== entry.date) {
          info.prepend(node('p', 'small warn', `${day(value)} is no longer available. Showing ${day(entry.date)}.`));
        }
        draw(box, data, context);
      } catch {
        if (!current()) return;
        failed = true;
        box.replaceChildren();
        const retry = node('button', 'ghost mv-retry', 'Retry');
        retry.type = 'button';
        retry.onclick = () => { dates = null; show(ui.date); };
        info.replaceChildren(node('p', 'warn', 'Selected date is not available in this edition.'), retry);
      }
    }
    // While the view stays open: a new edition replaces the table, and an old one starts calling itself stale.
    async function refresh() {
      if (!live()) return stop();
      if (shown && shown.asof < expected(Date.now())) stamp(shown);
      if (busy || document.hidden) return;
      busy = true;
      try {
        context.reading = loadRanks();
        const d = await load();
        if (!live()) return;
        if (d.built_at !== shown?.built_at || d.asof !== shown?.asof || failed) {
          clearScan();
          if (shown) sheet?.superseded();
          else host.replaceChildren(picker, info, box);
          dates = null;
          shown = d;
          show(ui.date);
        } else if (ui.date === null && d.asof >= expected(Date.now())) refreshScan(d);
        context.rows = await context.reading;
        if (live() && ui.date === null) context.paint();
      } catch {
        clearScan();
        if (live() && !shown) {
          box.replaceChildren();
          meta.textContent = 'Movers unavailable right now. Select the tab again to retry.';
        }
      } finally { busy = false; }
      if (live() && shown) stamp(shown);
    }
    const timer = setInterval(refresh, 5 * 60e3);
    document.addEventListener('visibilitychange', refresh);
    stop = () => {
      revision++;
      clearScan();
      clearInterval(timer);
      document.removeEventListener('visibilitychange', refresh);
      sheet?.close();
      sheet = null;
    };
    await refresh();
  }
  function tab(el, deps) {
    const toolbar = node('div', 'toolbar'), meta = node('span', 'small muted', 'Loading…'), box = node('section', 'att-tab');
    meta.setAttribute('role', 'status');
    box.setAttribute('aria-label', 'Movers');
    toolbar.append(meta);
    el.replaceChildren(toolbar, box);
    return render(box, meta, () => deps.active() && box.isConnected);
  }
  window.MacroDeskMoves = {tab, list, aim, unmount: () => { stop(); ui.date = null; }, _test: {pick, expected, move, sigma, valid}};
})();
