/* The history sheet is loaded on the first sum click. Only a date needs a desk session. */
const finite = Number.isFinite;
const bands = ['0–0.5x', '0.5–1x', '1–2x', '2–3x', '3x+'];
const login = 'The chart needs the desk login';
const noChart = 'No daily chart for this market';
const shared = () => document.body.classList.contains('share') || new URLSearchParams(location.search).get('view') === 'all'
  || !window.MacroDeskChartData || window.MacroDeskChartData.shared();
// A public file cannot choose a different private History series. The last two
// fields are the matching market and the currency, independent of flow direction.
export const subjects = {
  kr_foreign_kospi: ['Foreigners', 'KOSPI shares', 'KOSPI', 'KRW'],
  kr_foreign_kosdaq: ['Foreigners', 'KOSDAQ shares', 'KOSDAQ', 'KRW'],
  kr_retail_kospi: ['Korean individuals', 'KOSPI shares', 'KOSPI', 'KRW'],
  kr_inst_kospi: ['Korean institutions', 'KOSPI shares', 'KOSPI', 'KRW'],
  kr_res_us_equity: ['Korean investors', 'US stocks and ETFs', 'SPX', 'KRW'],
  tw_foreign: ['Foreigners', 'Taiwanese shares', 'TAIEX', 'TWD'],
  hk_southbound: ['Mainland investors', 'Hong Kong shares through Stock Connect', 'HSI', 'HKD'],
  vn_foreign: ['Foreigners', 'Vietnamese shares on HOSE', 'VNINDEX', 'VND'],
  ph_foreign: ['Foreigners', 'Philippine shares', 'PSEI', 'PHP'],
  in_fpi_equity: ['Foreign portfolio investors', 'Indian shares', 'NIFTY', 'INR'],
  in_fpi_debt: ['Foreign portfolio investors', 'Indian debt', 'IN10', 'INR'],
  jp_nonres_equity: ['Foreigners', 'Japanese shares and funds', 'N225', 'JPY'],
  jp_nonres_bonds: ['Foreigners', 'Japanese long bonds', 'JP10Y', 'JPY'],
  jp_res_equity: ['Japanese residents', 'foreign shares and funds', 'SPX', 'JPY'],
  jp_res_bonds: ['Japanese residents', 'foreign long bonds', 'US10Y', 'JPY'],
};
export const names = {N225:'Nikkei 225', SPX:'S&P 500', HSI:'Hang Seng', NIFTY:'Nifty 50', PSEI:'PSEi',
  IN10:'India 10Y yield', JP10Y:'Japan 10Y yield', US10Y:'US 10Y yield'};
const charts = {JP10Y:'CRV_JP_GOV_10Y', US10Y:'CRV_US_GOV_10Y', IN10:null, VNINDEX:null};
const count = n => Number.isInteger(n) && n >= 0 ? n.toLocaleString('en-US') : '—';
const percent = n => finite(n) ? (n > 0 && n < .05 ? '<0.1' : +n.toFixed(1)) + '%' : '—';
function move(n, unit) {
  if (!finite(n)) return '—';
  // Prices are measured in logs. Shown as an ordinary percentage, like Movers: a log move of -20.3 is -18.4%.
  if (unit === '%') n = 100 * Math.expm1(n / 100);
  const rounded = n.toFixed(unit === 'bp' ? 1 : 2);
  return (+rounded > 0 ? '+' : '') + (+rounded ? rounded : rounded.replace('-', '')) + unit;
}
export function node(tag, cls, text) {
  const el = document.createElement(tag);
  if (cls) el.className = cls;
  if (text != null) el.textContent = text;
  return el;
}
function button(text, click) {
  const el = node('button', '', text);
  el.type = 'button';
  el.onclick = click;
  return el;
}
function table(cls, label, headings) {
  const t = node('table', cls), header = t.createTHead().insertRow();
  t.setAttribute('aria-label', label);
  for (const text of headings) {
    const th = node('th', '', text);
    th.scope = 'col';
    header.append(th);
  }
  t.createTBody();
  return t;
}
async function unpack(d) {
  if (d?.version !== 1 || !d.gzip) return d;
  const bytes = Uint8Array.from(atob(d.gzip), c => c.charCodeAt(0));
  const stream = new Blob([bytes]).stream().pipeThrough(new DecompressionStream('gzip'));
  return new Response(stream).json();
}

// When Asia flows is the first tab the app has not yet configured its chart
// reader. Use the SDK's persisted desk session only on demand. Leave automatic
// refresh and sign-in redirects to the main client. No share can reach this.
let configured = false;
async function series(id, signal) {
  const reader = window.MacroDeskChartData;
  const result = await reader.historySeries(id, signal);
  if (result) configured = true;
  if (configured || signal.aborted || shared() || !window.supabase || !window.DASH_CONFIG) return result;
  const cfg = window.DASH_CONFIG;
  const client = window.supabase.createClient(cfg.supabaseUrl, cfg.supabaseKey, {
    auth: {persistSession:true, autoRefreshToken:false, detectSessionInUrl:false},
  });
  reader.configure(client, cfg);
  configured = true;
  return reader.historySeries(id, signal);
}

export function open({p, horizon, look, looks, choose, get, ordinal, usd, restore, fresh, iso, date, dates, shorter, scanRow}) {
  const [who, what, ref, ccy] = subjects[p.id] || [];
  const market = names[ref] || ref;
  const expected = {index:Object.hasOwn(charts, ref) ? charts[ref] : ref, fx:ccy === 'VND' ? null : 'USD' + ccy};
  const weekly = p.freq === 'weekly', unit = weekly ? 'week' : 'day';
  const windows = weekly ? [1, 4, 13] : [1, 5, 20, 60];
  const amounts = weekly ? [p.last, p.sum_mid, p.sum_long] : [p.last, p.sum_short, p.sum_mid, p.sum_long];
  const sheet = node('dialog', 'tc-sheet asf-sheet'), heading = node('header', 'tc-heading');
  const title = node('h2', '', p.name), stamp = node('p'), label = node('div');
  title.id = 'asf-title';
  sheet.setAttribute('aria-labelledby', title.id);
  label.append(title, stamp);
  heading.append(label, button('Close', () => close()));
  const content = node('div', 'asf-content'), status = node('p', 'small muted', 'Loading past flows…');
  status.setAttribute('role', 'status');
  sheet.append(heading, status, content);
  const token = String(Date.now());
  let asset = scanRow?.market === 'USD/' + ccy ? 'fx' : 'ix';
  let detail, pending, chartAsset = asset, metric = 0, period = scanRow?.next === 2 ? 1 : 2, showAll = false;

  function updateStamp() {
    const f = fresh();
    const issued = detail?.as_of === p.as_of && iso(detail?.known) && detail.known > p.as_of;
    stamp.textContent = dates(f.txt) + (issued ? ' · Available ' + date(detail.known) : '');
    stamp.classList.toggle('asf-late', !f.ok);
  }
  const back = () => { if (history.state?.deskFlow !== token) close(false); };
  const refreshStamp = setInterval(updateStamp, 60000);
  function close(pop = true) {
    if (!sheet.open) return;
    pending?.abort();
    clearInterval(refreshStamp);
    window.removeEventListener('popstate', back);
    document.removeEventListener('visibilitychange', updateStamp);
    sheet.close();
    sheet.remove();
    restore();
    if (pop && history.state?.deskFlow === token && !history.state?.deskHistoryChart) history.back();
  }
  sheet.addEventListener('cancel', e => { e.preventDefault(); close(); });
  document.body.append(sheet);
  sheet.showModal();
  history.pushState({...history.state, deskFlow:token}, '');
  window.addEventListener('popstate', back);
  document.addEventListener('visibilitychange', updateStamp);
  updateStamp();

  async function chart(id, event, feedback) {
    pending?.abort();
    const request = pending = new AbortController();
    const timer = setTimeout(() => request.abort(), 15000);
    feedback.textContent = 'Loading chart…';
    try {
      if (shared()) { feedback.textContent = login; return; }
      const item = await series(id, request.signal);
      if (!item) { feedback.textContent = noChart; return; }
      if (!item.data.d.includes(event.end)) { feedback.textContent = 'No chart on this date'; return; }
      if (!window.MacroDeskHistoryChart) await import('./history-chart.js');
      if (request.signal.aborted || !sheet.open || !feedback.isConnected || shared()) return;
      feedback.textContent = '';
      await window.MacroDeskHistoryChart.open({...item, event});
    } catch (err) {
      feedback.textContent = [401, 403].includes(err.status) ? login : 'Chart unavailable. Try again.';
    } finally {
      clearTimeout(timer);
      if (request.signal.aborted) feedback.textContent = pending === request ? 'Chart unavailable. Try again.' : '';
    }
  }

  function picker(name, items, active, apply) {
    const group = node('div', 'seg');
    group.setAttribute('role', 'group');
    group.setAttribute('aria-label', name);
    for (const [key, text] of items) {
      const btn = button(text, () => {
        if (active === key) return;
        apply(key);
        render();
        content.querySelector('[aria-label="' + name + '"] [aria-pressed=true]').focus({preventScroll:true});
      });
      btn.setAttribute('aria-pressed', String(active === key));
      if (active === key) btn.className = 'active';
      group.append(btn);
    }
    return group;
  }

  function summary(h, data, matches) {
    const box = node('div', 'asf-summary'), lead = node('p'), next = node('p');
    const amount = amounts[windows.indexOf(horizon)];
    box.setAttribute('aria-live', 'polite');
    const span = horizon + ' ' + unit + (horizon === 1 ? '' : 's');
    if (!finite(amount)) {
      lead.textContent = 'No complete sum for the last ' + span + '.';
    } else if (amount === 0) {
      lead.textContent = 'There was no net buying or selling over ' + span + '.';
    } else {
      lead.append(who + (amount > 0 ? ' bought ' : ' sold '),
        node('strong', '', '$' + usd(Math.abs(amount)).replace('+', '')), ' of ' + what + ' in ' + span);
      if (matches && finite(h.size)) lead.append(', ', node('strong', '', h.size.toFixed(1) + 'x'), ' the usual size of the past year');
      if (matches && finite(data.pct)) lead.append(', bigger than ', node('strong', '', Math.floor(data.pct) + '%'),
        ' of ' + (amount > 0 ? 'buying' : 'selling') + ' spells since ' + date(data.first));
      lead.append('.');
    }
    box.append(lead);
    if (!matches) {
      box.append(node('p', 'warn', 'No matching history for this sum. The counts below are from ' + date(detail.as_of) + '.'));
      return box;
    }
    const row = data.b[h.band], five = row?.ix[2];
    if (row) {
      if (row.times < 10) next.className = 'muted';
      if (five[5] && finite(five[6]) && finite(five[3])) {
        next.append('After ' + count(five[5]) + ' separate ' + (five[5] === 1 ? 'case' : 'cases') + ' with a match, ' +
          market + ' moved ', node('strong', '', move(five[6], detail.unit)),
          ' over 5 sessions (median) against ', node('strong', '', move(five[3], detail.unit)),
          ' on ordinary days with a similar move. ');
        const verdict = {none:'No difference that stands out.', higher:'Higher than on matched days.', lower:'Lower than on matched days.'};
        next.append(row.times < 10 ? 'Few cases.' : verdict[row.verdict] || 'Too few matched cases for a comparison.');
      } else {
        next.textContent = five[2] ? 'After ' + count(five[2]) + ' cases the median five-session move was ' +
          move(five[0], detail.unit) + '. No matched days with a complete outcome.' :
          'No complete five-session comparison with ordinary days for this band.';
      }
      box.append(next);
    }
    if (!finite(data.pct) && amount) box.append(node('p', 'small muted',
      !finite(h.size) ? 'History too short for the usual size or its rank.' :
        'History too short for a size rank. At least 60 earlier windows of the same sign are needed.'));
    const coverage = shorter(detail.first, detail.as_of, look);
    if (coverage || !finite(data.pct)) box.append(node('p', 'small muted',
      (coverage ? 'Shorter history. Available only from ' : 'History from ') + date(data.first) + '.'));
    const ranks = node('div', 'asf-percentiles small muted');
    ranks.append(node('span', '', 'Size for its time ' + ordinal(data.pct) + ' (n ' + count(data.n) + ')'),
      node('span', '', 'Dollars ' + ordinal(data.dollar_pct) + ' (n ' + count(data.dollar_n) + ')'));
    box.append(ranks);
    const [index, fx] = h.during || [];
    const during = [finite(index) && market + ' ' + move(index, detail.unit), finite(fx) && ccy + ' vs USD ' + move(fx, '%')];
    if (finite(amount) && during.some(Boolean)) {
      box.append(node('p', 'small', 'During this window · ' + during.filter(Boolean).join(' · ')));
    }
    return box;
  }

  function distribution(data, marked) {
    const flow = asset === 'flow', measure = asset === 'fx' ? '%' : detail.unit;
    const t = table('asf-bands', 'Size for its time', ['Band', weekly ? 'Weeks' : 'Days', 'Times', 'Cases', 'Ordinary']);
    function add(r, i) {
      const all = i === -1, tr = (all ? t.createTFoot() : t.tBodies[0]).insertRow();
      const name = node('th', '', all ? (weekly ? 'All weeks' : 'All days') : (i < 5 ? 'Sell ' : 'Buy ') + bands[i % 5]);
      name.scope = 'row';
      if (!all) tr.dataset.band = i;
      if (i === marked) {
        tr.setAttribute('aria-current', 'true');
        name.append(node('small', 'asf-today', 'This flow'));
      }
      if (!all && r.times < 10) {
        tr.classList.add('asf-few');
        name.append(node('small', '', 'few cases'));
      }
      const days = node('td', '', count(r.days));
      days.append(node('small', '', percent(r.share)));
      tr.append(name, days, node('td', '', count(r.times)));
      function value(v, n) {
        const td = node('td', '', flow || metric ? percent(v) : move(v, measure));
        td.append(node('small', '', 'n ' + count(n)));
        tr.append(td);
      }
      if (flow) {
        value(r.same[1], r.same[0]);
        value(r.same[3], r.same[2]);
      } else {
        const v = r[asset][period];
        value(v[metric], v[2]);
        value(v[metric + 3], v[5]);
      }
    }
    for (const i of [4,3,2,1,0,5,6,7,8,9]) add(data.b[i], i);
    add(data.all, -1);
    return t;
  }

  function episodes(h, from) {
    const box = node('section', 'asf-events');
    const events = h.events.filter(e => e[0] >= from && e[0] < detail.as_of).sort((a,b) => b[0].localeCompare(a[0]));
    box.append(node('h3', '', 'At least 2x usual · ' + count(events.length) + (events.length === 1 ? ' episode' : ' episodes')));
    if (!events.length) {
      box.append(node('p', 'small muted', 'No episodes in this period.'));
      return box;
    }
    const fx = chartAsset === 'fx', key = fx ? 'fx' : 'index', units = fx ? '%' : detail.unit;
    const id = detail.chart?.[key] === expected[key] ? expected[key] : null;
    const why = shared() ? login : !id ? noChart : '';
    const chartName = fx ? 'USD/' + ccy : market;
    box.append(picker('Episodes', [['ix',market], ['fx',ccy]], chartAsset, v => { chartAsset = v; }));
    const scale = fx ? 'Positive means a stronger ' + ccy + '. ' + (why ? '' : 'The USD/' + ccy + ' chart runs the other way. ') :
      !why && ref === 'US10Y' ? 'The chart uses the US Treasury par yield. ' : '';
    box.append(node('p', 'small muted', 'Each peak shows the largest window and its matched day. ' +
      'The count includes overlapping windows. ' + scale + (why || 'Tap a date for the ' + chartName + ' chart.')));
    const t = table('asf-dates', 'Past peaks and matched moves', ['Peak date', 'Flow', weekly ? 'Weeks' : 'Days', 'During', '2d', '5d']);
    const shown = showAll ? events : events.slice(0, 20);
    for (const e of shown) {
      const [peak, start, sum, size, days] = e;
      const end = e[fx ? 17 : 16] || (weekly ? new Date(Date.parse(peak) - 86400000).toISOString().slice(0, 10) : peak);
      const tr = t.tBodies[0].insertRow(), head = node('th');
      head.scope = 'row';
      if (why) head.textContent = date(peak);
      else {
        const feedback = node('small', 'warn');
        feedback.setAttribute('role', 'status');
        // A MOF start date is a Saturday marking the end of the first report
        // week. Its Monday belongs on the chart, including for a one-week flow.
        const left = weekly ? new Date(Date.parse(start) - 5 * 86400000).toISOString().slice(0, 10) : start;
        const btn = button(date(peak), () => chart(id, {start:left > end ? end : left, end}, feedback));
        btn.setAttribute('aria-haspopup', 'dialog');
        btn.setAttribute('aria-label', date(peak) + ' · ' + chartName + ' chart on ' + date(end));
        head.append(btn, feedback);
        if (end !== peak) head.append(node('small', '', 'Chart ' + date(end)));
      }
      if (start !== peak) head.append(node('small', '', 'From ' + date(start)));
      const amount = node('td', '', usd(sum));
      amount.append(node('small', '', size.toFixed(1) + 'x'));
      const k = fx ? 8 : 5, m = fx ? 14 : 12;
      tr.append(head, amount, node('td', '', count(days)), node('td', '', move(e[k], units)),
        node('td', '', move(e[k + 1], units)), node('td', '', move(e[k + 2], units)));
      if (days > 1 && e[18] && e[19]) {
        const span = t.tBodies[0].insertRow(), label = node('th', '', 'Episode from ' + date(e[18]) + ' to ' + date(e[19]));
        span.className = 'asf-match';
        label.colSpan = 6;
        span.append(label);
      }
      if (e[11]) {
        const pair = t.tBodies[0].insertRow(), left = node('th', '', 'Ordinary · ' + date(e[11]));
        left.colSpan = 4;
        pair.className = 'asf-match';
        pair.append(left, node('td', '', move(e[m], units)), node('td', '', move(e[m + 1], units)));
      }
    }
    box.append(t);
    if (shown.length < events.length) box.append(button('Show all ' + count(events.length) + ' episodes', () => {
      showAll = true;
      const expanded = episodes(h, from);
      box.replaceWith(expanded);
      expanded.querySelectorAll('.asf-dates button')[shown.length]?.focus({preventScroll:true});
    }));
    return box;
  }

  function render() {
    pending?.abort();
    const h = detail.windows[horizon], data = h.looks[look];
    const amount = amounts[windows.indexOf(horizon)];
    const matches = detail.as_of === p.as_of && h.sum === amount && (!weekly || horizon !== 1 || p.sum_short === p.last);
    const controls = node('div', 'asf-controls');
    controls.append(picker('Window', windows.map(w => [w, w + unit[0]]), horizon,
      w => { horizon = w; showAll = false; }));
    controls.append(picker('Lookback', looks.map(l => [l,l]), look,
      l => { look = l; choose(l); showAll = false; }));
    const measures = node('div', 'asf-controls');
    measures.append(picker('Market', [['ix',market], ['fx',ccy], ['flow','Next 5 reports']], asset, v => {
      asset = v;
      if (v !== 'flow') chartAsset = v;
    }));
    if (asset !== 'flow') {
      measures.append(picker('Period', [[0,'During'], [1,'Next 2d'], [2,'Next 5d']], period, v => { period = v; }),
        picker('Statistic', [[0,'Median'], [1,'% up']], metric, v => { metric = v; }));
    }
    const note = asset === 'flow' ? 'How often the next five reports added up to buying after a buy, or selling after a sale. The ordinary day uses the same direction as the case.' :
      (period ? 'Next moves start at the first close after publication.' : '“During” covers the flow window itself.') +
      (asset === 'fx' ? ' Positive means ' + ccy + ' strengthened against USD.' : detail.unit === 'bp' ? ' Positive means yields rose.' : '');
    const info = node('p', 'small muted', note + ' Times count separate windows. Ordinary days had similar market moves and flows in the middle half of their history.');
    if (scanRow) {
      info.append(node('span', 'asf-scan-note', 'The scanner pools separate cases at or above its floor. This sheet uses individual bands.' +
        (scanRow.market === 'USD/' + ccy ? ' A rise in USD/' + ccy + ' is a fall in ' + ccy + ' here.' : '')));
    }
    const unscaled = data.all.days - data.b.reduce((n, r) => n + r.days, 0);
    const noBand = node('p', 'small muted', unscaled > 0 ? 'The total includes ' + count(unscaled) +
      (weekly ? ' weeks' : ' days') + ' with zero net flow or too little history for a band.' : '');
    const clocks = [
      iso(detail.noon_first) ? 'noon fixings from ' + date(detail.noon_first) : 'no noon fixings',
      iso(detail.ny_first) ? '17:00 New York from ' + date(detail.ny_first) : 'no 17:00 New York closes',
    ];
    const notes = node('details', 'asf-method');
    notes.append(node('summary', '', 'Dates, sources and how to read the figures'),
      node('p', '', 'Flows from ' + date(detail.first) + ' · ' + count(detail.gaps) + ' missing ' + (weekly ? 'weeks' : 'sessions') +
        '. ' + market + (iso(detail.index_first) ? ' from ' + date(detail.index_first) : ' unavailable') +
        '. For ' + ccy + ' we have ' + clocks.join(' and ') + '. A move never mixes clocks.'),
      node('p', '', 'Usual size is the mean absolute sum of the same length over the preceding ' +
        (weekly ? '52 weeks, with at least 30 sums.' : '250 sessions, with at least 120 sums.') +
        ' Ranks count smaller past sizes of the same sign and half of ties. Missing sessions break a sum.'),
      node('p', '', 'Bands include the lower limit before rounding. Shares use every complete earlier window, including flat flows and windows too early to have a usual size. Times start with the oldest window and skip overlaps.'),
      node('p', '', 'Cases count separate times with a complete outcome. Reports released together share one forward result. The opening comparison uses only matched cases.'),
      node('p', '', 'The five-session medians must differ by more than round-trip costs and the 90% interval from resampling matched cases must exclude zero for the difference to stand out.'),
      node('p', '', 'A dash means a missing observation, too little history or no usable match. Some individual moves are withheld to protect daily price histories. They still count in the table.'),
      node('p', '', dates(detail.sources.join(' '))));
    const foot = node('p', 'small muted', 'A description of the past, not a forecast. In our study of 27 December 2026 none of these patterns held up once the number of patterns tried was allowed for. What did hold: heavy foreign selling in Korea tends to go on, in 548 of 695 cases over the next five reports against 340 on matched days.');
    content.replaceChildren(summary(h, data, matches), controls, measures, info, distribution(data, matches ? h.band : null),
      noBand, episodes(h, data.first), notes, foot);
  }

  async function load() {
    const request = pending = new AbortController();
    const timer = setTimeout(() => request.abort(), 15000);
    try {
      if (!Object.hasOwn(subjects, p.id) || !iso(p.as_of) || p.ccy !== ccy) throw Error('Unknown flow');
      detail = await unpack(await get('flows_history/' + p.id + '.json', request.signal));
      if (!sheet.open) return;
      if (request.signal.aborted || detail?.version !== 1 || detail.id !== p.id || !iso(detail.as_of) ||
          detail.as_of > p.as_of || !iso(detail.first) || detail.first > detail.as_of ||
          detail.index !== ref || detail.fx !== ccy || detail.unit !== (['IN10','JP10Y','US10Y'].includes(ref) ? 'bp' : '%') ||
          !Array.isArray(detail.sources) || !windows.every(w => {
            const h = detail.windows?.[w];
            return h && looks.every(l => {
              const d = h.looks?.[l];
              return d && iso(d.first) && d.first >= detail.first && d.first <= detail.as_of &&
                d.b?.length === 10 && [...d.b, d.all].every(r => r?.same?.length === 4 &&
                [r.fx,r.ix].every(a => a?.length === 3 && a.every(m => m?.length === 7)));
            }) && h.events.every(e => iso(e[0]) && iso(e[1]) && e[1] <= e[0] && e[0] < detail.as_of &&
              finite(e[2]) && finite(e[3]) && e[3] >= 2 && (!e[11] || iso(e[11]) && e[11] < e[0]) &&
              [e[16],e[17]].every(d => !d || iso(d) && d <= e[0] && Date.parse(e[0]) - Date.parse(d) <= 5 * 86400000) &&
              (e.length <= 18 || iso(e[18]) && iso(e[19]) && e[18] <= e[1] && e[0] <= e[19] && e[19] < detail.as_of));
          })) throw Error('Unmatched history');
      updateStamp();
      render();
      status.hidden = true;
    } catch {
      status.className = 'small warn';
      status.textContent = 'No matching history for ' + date(p.as_of) + '. Reopen to retry.';
    } finally { clearTimeout(timer); }
  }
  load();
}
