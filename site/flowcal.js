/* Watch > Money due. Daily amounts are payment exposures, never predicted trades. */
(() => {
  'use strict';
  const SOURCE = 'https://raw.githubusercontent.com/mayank201181/Claudemacrotrades/flowcal-data/flowcal.json';
  const HOUR = 3600e3, DAY = 24 * HOUR, WEEK = 7 * DAY;
  const CURRENCY = {
    AUD:'Australian dollar', BRL:'Brazilian real', CAD:'Canadian dollar', CHF:'Swiss franc',
    CNH:'offshore Chinese yuan', EUR:'euro', GBP:'British pound', HKD:'Hong Kong dollar',
    IDR:'Indonesian rupiah', INR:'Indian rupee', JPY:'Japanese yen', KRW:'Korean won',
    MXN:'Mexican peso', NOK:'Norwegian krone', NZD:'New Zealand dollar', PHP:'Philippine peso',
    RUB:'Russian rouble', SEK:'Swedish krona', SGD:'Singapore dollar', THB:'Thai baht',
    TWD:'New Taiwan dollar', USD:'United States dollar'
  };
  const BASIS = {company:'Company statement', exchange:'Exchange or depository ownership',
    'press estimate':'Press estimate', 'our estimate':'Our estimate', 'not known':'Foreign part not published'};
  const SIDE = {buys:'May buy', sells:'May sell', unknown:'Side not known'};
  const PERIODS = {five:'Next 5 business days', four:'Next 4 weeks', all:'All dates'};
  const NY = new Intl.DateTimeFormat('en-CA', {timeZone:'America/New_York', year:'numeric',
    month:'2-digit', day:'2-digit', hour:'2-digit', hourCycle:'h23'});
  const when = new Intl.DateTimeFormat('en-GB', {timeZone:'Asia/Singapore', day:'numeric',
    month:'short', hour:'2-digit', minute:'2-digit', hourCycle:'h23'});
  const stamp = new Intl.DateTimeFormat('en-GB', {timeZone:'UTC', day:'numeric', month:'short'});
  const heading = new Intl.DateTimeFormat('en-GB', {timeZone:'UTC', weekday:'long', day:'numeric', month:'long'});
  const iso = t => new Date(t).toISOString().slice(0,10);
  const localDay = () => iso(Date.now() + 8 * HOUR);
  const short = d => stamp.format(Date.parse(d));
  const long = d => short(d) + ' ' + d.slice(0,4);
  const work = d => ![0,6].includes(new Date(d).getUTCDay()) && !['01-01','12-25'].includes(d.slice(5));
  const age = t => Date.now() - Date.parse(t);
  const positive = v => Number.isFinite(v) && v > 0;
  const day = d => typeof d === 'string' && /^\d{4}-\d\d-\d\d$/.test(d) && Number.isFinite(Date.parse(d)) && iso(d) === d;
  let period = 'five', cache, timer;

  function el(tag, cls, words) {
    const n = document.createElement(tag);
    if (cls) n.className = 'fc-' + cls;
    if (words != null) n.textContent = words;
    return n;
  }

  function link(label, href) {
    try {
      const url = new URL(href);
      if (url.protocol !== 'https:' || url.username || url.password || url.port) throw new Error('Bad link');
      const a = el('a', '', label);
      a.href = url.href;
      a.target = '_blank';
      a.rel = 'noopener noreferrer';
      return a;
    } catch { return el('span', '', 'Link unavailable'); }
  }

  // As in Next 2 days, the New York day turns at 17:00, including in summer.
  // Count trading days, but keep payments on intervening local holidays.
  function windowDates(through) {
    const start = NY.format(Date.now() + 7 * HOUR).slice(0,10);
    let end = through, close = Date.parse(start) - DAY;
    while (!work(iso(close))) close -= DAY;
    if (period === 'four') end = iso(Date.parse(start) + 27 * DAY);
    if (period === 'five') {
      let count = 0;
      for (let t = Date.parse(start); count < 5; t += DAY) {
        end = iso(t);
        if (work(end)) count++;
      }
    }
    return {start, end, close:iso(close)};
  }

  const daysOld = (d, today) => Math.max(0, Math.floor((Date.parse(today) - Date.parse(d)) / DAY));
  const units = (n, what) => n + ' ' + what + (n === 1 ? '' : 's');
  function howOld(ms) {
    if (ms >= 2 * DAY) return units(Math.floor(ms / DAY), 'day');
    if (ms >= HOUR) return units(Math.floor(ms / HOUR), 'hour');
    return ms >= 60000 ? units(Math.floor(ms / 60000), 'minute') : 'less than a minute';
  }
  function amount(v, currency = '$') {
    if (!positive(v)) return 'not published';
    const prefix = currency === '$' ? '$' : currency + ' ';
    for (const [base, scale] of [[1e12,'trillion'], [1e9,'billion'], [1e6,'million'], [1e3,'thousand']]) {
      if (v >= base) return prefix + (v / base).toLocaleString('en-US', {maximumFractionDigits:2}) + ' ' + scale;
    }
    return prefix + v.toLocaleString('en-US', {maximumFractionDigits:2});
  }
  const exact = v => positive(v) ? v.toLocaleString('en-US', {maximumFractionDigits:2}) : 'not published';
  const pct = v => !positive(v) ? 'not published' : v < .001 ? 'below 0.001%' : v.toFixed(v < .1 || Math.abs(v - 1) < .005 ? 3 : 2) + '%';
  const sized = r => positive(r.pct) && positive(r.foreign_usd) && !r.prior;
  const bySize = (a, b) => (b.pct || 0) - (a.pct || 0) || (b.foreign_usd || 0) - (a.foreign_usd || 0) ||
    (b.usd || 0) - (a.usd || 0) || a.name.localeCompare(b.name);

  async function read() {
    if (cache && Date.now() - cache.time < 300e3) return cache.data;
    const ctl = new AbortController(), timeout = setTimeout(() => ctl.abort(), 12000);
    try {
      const res = await fetch(SOURCE + '?t=' + Math.floor(Date.now() / 300e3),
        {cache:'no-cache', credentials:'omit', referrerPolicy:'no-referrer', redirect:'error', signal:ctl.signal});
      if (!res.ok) throw new Error('Calendar unavailable');
      const d = await res.json();
      if (d?.schema !== 1 || !(age(d.built_at) >= 0) || !day(d.through) || !d.sources || !Array.isArray(d.rows) ||
          !d.rows.length || !d.rows.every(r => day(r.date) && day(r.sg_date) && day(r.sg_end) &&
            Date.parse(r.read_at) <= Date.parse(d.built_at) && Object.hasOwn(CURRENCY, r.currency) &&
            Object.hasOwn(SIDE, r.side) && typeof r.name === 'string' && Array.isArray(r.links) &&
            [r.amount,r.usd,r.foreign_usd,r.pct].every(v => v == null || positive(v)))) {
        throw new Error('Unexpected calendar');
      }
      cache = {time:Date.now(), data:d};
      return d;
    } finally { clearTimeout(timeout); }
  }

  function warnings(r, close, today) {
    const flags = [];
    if (r.carried) flags.push('Last good read ' + howOld(age(r.read_at)) + ' ago');
    if (r.checked && daysOld(r.checked, today) >= 30) flags.push('Last checked ' + long(r.checked));
    if (r.disagreement?.length) flags.push('Dates differ. Also reported for ' + r.disagreement.map(long).join(', '));
    if (r.amount_conflict) flags.push('Reported amounts differ');
    const old = r.conversion_date ? daysOld(r.conversion_date, close) : 0;
    if (r.conversion_expired) flags.push('Dollar calculation expired');
    else if (old) flags.push('Conversion stale by ' + units(old, 'day'));
    else if (r.amount && !r.usd) flags.push('Dollar conversion unavailable');
    return flags;
  }

  function comparison(p) {
    if (!p) return 'No past case.';
    const n = p.count;
    let match = 'Direction cannot be scored.';
    if (p.aligned != null) {
      match = n === 1 ? 'The currency ' + (p.aligned ? 'moved' : 'did not move') + ' with the possible flow.' :
        'The currency moved with the possible flow on ' + p.aligned + ' of ' + n + ' days.';
    }
    const change = n === 1 ? 'The absolute move was ' : 'The median absolute move was ';
    return units(n, 'past case') + ' with ' + (p.size === 'gross' ? 'total payments' : 'overseas amounts') +
      ' ' + p.band + ' of a trading day. ' + match + ' ' + change + p.typical.toFixed(2) + ' times an ordinary day’s move.';
  }

  function detail(r) {
    const box = el('div', 'detail');
    const field = (title, words) => {
      const section = el('div');
      section.append(el('strong','label',title), el('p','',words));
      box.append(section);
    };
    const sg = long(r.sg_date) + (r.sg_date === r.sg_end ? '' : ' to ' + long(r.sg_end));
    const published = r.first_public ? (r.known_by ? 'Public by ' : 'First public on ') + long(r.first_public) + '.' :
      'First public date not published.';
    field('Parties and possible exchange', 'From ' + r.payer + ' to ' + r.recipient + '. ' + r.reason);
    field('When', 'Local date ' + long(r.date) + '. Singapore ' + sg + '. ' + r.timing + ' ' + published);
    const gross = r.amount ? r.currency + ' ' + exact(r.amount) + (r.estimate ? ' estimate' : '') : 'not published';
    const dollars = r.usd ? '$' + exact(r.usd) + (r.conversion_date || (r.estimate && !r.fixed_usd) ? ' estimate' : '') :
      r.amount ? 'unavailable' : 'not published';
    const using = r.conversion_date ? ' Dollar estimate uses ' + r.conversion_source + ' on ' + long(r.conversion_date) + '.' : '';
    field('Total in ' + CURRENCY[r.currency] + ' and United States dollars', gross + '. Dollar total ' + dollars + '.' + using);
    const part = r.foreign_usd ? '$' + exact(r.foreign_usd) +
      (r.foreign_basis !== 'company' || r.conversion_date || r.estimate ? ' estimate' : '') :
      r.fraction ? 'Dollar conversion unavailable' : 'not published';
    const ratio = r.fraction ? ' (' + pct(r.fraction * 100) + ' of the total)' : '';
    field('Overseas part', part + ratio + '. ' + (r.fraction ? BASIS[r.foreign_basis] + '. ' : '') + r.note);
    const normal = r.normal_usd ? 'A normal day in ' + CURRENCY[r.currency] + ' is ' + amount(r.normal_usd) + '.' :
      'Separate spot and forward turnover is not published for this currency.';
    field('Past cases', comparison(r.past) + ' ' + normal);
    if (r.prior) field('Previous payment', long(r.prior.date) + ' at ' + amount(r.prior.amount,r.currency) + '. No payment announced this year.');
    const sources = el('div','evidence');
    sources.append(el('strong','label','Sources'));
    const list = el('p','links');
    for (const [name, url] of [[r.publisher,r.url], ...r.links]) list.append(link(name,url));
    sources.append(list, el('p','hint','Read ' + long(iso(Date.parse(r.read_at) + 8 * HOUR)) + '.' +
      (r.checked ? ' Hand check ' + long(r.checked) + '. ' + r.owner + ' to review by ' + long(r.review) + '.' : '')));
    box.append(sources);
    return box;
  }

  function entry(r, scale, close, today) {
    const fold = el('details', 'row fc-' + r.side), line = el('summary','line');
    fold.dataset.id = r.id;
    const label = el('span','currency');
    const code = el('b','code',r.currency);
    code.title = CURRENCY[r.currency];
    label.append(code, el('span','side', SIDE[r.side]));
    const main = el('span','main');
    const status = r.prior ? 'Expected, not announced' : 'Date ' + r.status;
    main.append(el('strong','event',r.event), el('span','hint',status + ' · Singapore ' +
      short(r.sg_date) + (r.sg_date === r.sg_end ? '' : ' to ' + short(r.sg_end))));
    for (const note of warnings(r,close,today)) main.append(el('span','warn',note));
    const total = el('span','total');
    const local = r.amount ? amount(r.amount,r.currency) : amount(r.usd);
    total.append(el('span','hint',r.estimate ? 'Total estimate' : 'Total'), el('span','number',local));
    const foreign = el('span','foreign');
    const estimate = r.foreign_usd && (r.foreign_basis !== 'company' || r.estimate || r.conversion_date);
    foreign.append(el('span','hint',estimate ? 'Overseas estimate' : 'Overseas'), el('b','number',amount(r.foreign_usd)));
    const size = el('span','size');
    size.append(el('span','hint','Share of a day'), el('b','number',sized(r) ? pct(r.pct) : 'not published'));
    if (sized(r) && r.pct > 1) {
      const bar = el('span','track'), fill = el('span','fill');
      fill.style.width = Math.min(100, r.pct * 100 / scale) + '%';
      bar.setAttribute('aria-hidden','true');
      bar.append(fill);
      size.append(bar);
    }
    line.append(label,main,total,foreign,size);
    fold.append(line);
    // Large unsized days never need hundreds of source links until opened.
    fold.addEventListener('toggle', () => {
      if (fold.open && fold.children.length === 1) fold.append(detail(r));
    });
    return fold;
  }

  function group(rows, scale, close, today, earlierDates = []) {
    const days = new Map();
    for (const r of earlierDates) days.set(r.milestone, []);
    for (const r of rows) {
      if (!days.has(r.date)) days.set(r.date, []);
      days.get(r.date).push(r);
    }
    const frag = document.createDocumentFragment();
    for (const day of [...days.keys()].sort()) {
      const list = days.get(day).sort(bySize);
      const section = el('section','day'), title = el('h3','dayname',heading.format(Date.parse(day)));
      section.dataset.day = day;
      if (list.length) title.append(el('span','count', list.length + (list.length === 1 ? ' entry' : ' entries')));
      section.append(title);
      // Earlier funding and conversion dates are reminders, never a second ranked payment.
      for (const r of earlierDates.filter(r => r.milestone === day)) {
        const note = el('details','marker');
        note.dataset.id = 'reminder-' + r.id;
        note.append(el('summary','reveal',r.milestone_text), detail(r));
        section.append(note);
      }
      // Central bank currency sales run for weeks, so no one-day comparison exists. They still stay in view.
      const shown = r => sized(r) || r.kind === 'official_fx_sale';
      const rest = list.filter(r => !shown(r));
      for (const r of list.filter(shown)) section.append(entry(r,scale,close,today));
      if (rest.length) {
        const fold = el('details','more');
        fold.append(el('summary','reveal',rest.length + (rest.length === 1 ? ' entry' : ' entries') +
          ' without a turnover comparison'));
        for (const r of rest) fold.append(entry(r,scale,close,today));
        section.append(fold);
      }
      frag.append(section);
    }
    return frag;
  }

  function leaders(rows) {
    const heading = el('div','leaders');
    if (!rows.length) return el('p','hint','No overseas amount with a turnover comparison in this window.');
    heading.append(el('h3','label','Largest overseas payments by share of daily turnover'));
    for (const r of rows.slice(0,3)) {
      const action = {dividend:'may pay foreign holders', official_redemption:'may repay overseas holders',
        official_coupon:'may pay foreign holders interest of', stake_sale:'involves', takeover:'involves'}[r.kind] || 'involves';
      const name = r.kind === 'takeover' || r.kind === 'stake_sale' ? 'The ' + r.name : r.name;
      const line = el('p','lead');
      line.append(el('b','leadname',name), ' ' + action + ' an estimated ',
        el('b','',amount(r.foreign_usd)), ' on ' + short(r.date) + ' (' + pct(r.pct) + ' of daily ' + CURRENCY[r.currency] + ' trading).');
      heading.append(line);
    }
    return heading;
  }

  function footer(d, rows, hidden) {
    const fold = el('details','foot');
    const list = Object.values(d.sources);
    const failed = list.filter(s => s.state !== 'ok').map(s => s.name);
    const dates = [...new Set(rows.map(r => r.checked).filter(Boolean))].sort();
    const days = [...new Set([...dates, ...list.filter(s => s.read_at).map(s => iso(Date.parse(s.read_at) + 8 * HOUR))])].sort();
    const span = days.length ? short(days[0]) + (days.length > 1 ? ' to ' + short(days.at(-1)) : '') : 'unavailable';
    const line = el('summary','reveal','Sources read ' + span + ' · Partial company and index coverage. No comprehensive intervention schedule.');
    if (failed.length) line.append(el('span','warn','Unavailable now · ' + failed.join(', ')));
    if (hidden) line.append(el('span','warn',units(hidden,'record') + ' older than seven days hidden.'));
    const times = el('div','reads');
    for (const src of list) {
      const last = src.read_at ? long(iso(Date.parse(src.read_at) + 8 * HOUR)) : 'no successful read';
      const item = el('div','read');
      item.append(src.url ? link(src.name,src.url) : el('b','',src.name), el('span',src.state === 'ok' ? 'hint' : 'warn',
        last + (src.state === 'ok' ? '' : src.state === 'carried' ? ' · using the previous read' : ' · unavailable')));
      if (src.as_of) item.append(el('span','hint','Publication or observation ' + long(src.as_of)));
      if (src.coverage) item.append(el('span','hint',src.coverage));
      times.append(item);
    }
    for (const date of dates) {
      const publishers = [...new Set(rows.filter(r => r.checked === date).map(r => r.publisher))].sort();
      times.append(el('div','read', 'Hand checks on ' + long(date) + ' · ' + publishers.join(', ')));
    }
    const notes = el('p','', 'Read dates use Singapore time. Each payment links to the underlying evidence.');
    const methodology = el('p');
    methodology.append('A normal day is global spot and outright forward turnover for the currency in the ',
      link('Bank for International Settlements 2025 survey', d.survey), '. The comparison uses the overseas part before any conversion. ' +
      'Past cases are from the earlier calendar study. None established a reliable currency move.');
    fold.append(line, notes, methodology, el('p','',
      'Where no time is given, Singapore dates cover an indicative nine to five local working day. ' +
      'Share repurchases, lock-up ends, commodity rolls and routine bill rollovers are excluded.'), times);
    return fold;
  }

  function draw(box, meta, d, failed, change) {
    const today = localDay(), {start,end,close} = windowDates(d.through), old = age(d.built_at);
    const data = d.rows.filter(r => daysOld(r.date,today) <= 3);
    const kept = data.filter(r => r.provider === 'manual' || age(r.read_at) <= WEEK).map(r =>
      r.conversion_date && daysOld(r.conversion_date, iso(Date.now())) > 7 ?
        {...r, conversion_date:null, usd:null, foreign_usd:null, pct:null, past:null, conversion_expired:true} : r);
    const recent = kept.filter(r => r.date < start);
    const active = kept.filter(r => r.date >= start && r.date <= end);
    const earlierDates = kept.filter(r => r.milestone >= start && r.milestone <= end && !r.disagreement?.length);
    const ranked = active.filter(sized).sort(bySize);
    const scale = Math.max(1, ...[...active,...recent].filter(sized).map(r => Math.ceil(r.pct)));
    const wrap = el('div','wrap');
    meta.textContent = 'Built ' + when.format(Date.parse(d.built_at)) + ' Singapore · ' + howOld(old) + ' old';
    if (old > 16 * HOUR || failed) {
      meta.append(el('strong','warn',failed ? ' Refresh failed. Showing the last file.' : ' Stale file.'));
    }
    const filters = el('div','filters'), choices = el('div','choices');
    choices.setAttribute('role','group');
    choices.setAttribute('aria-label','Money due window');
    for (const [id, label] of Object.entries(PERIODS)) {
      const b = el('button','choice',label);
      b.type = 'button';
      b.dataset.period = id;
      b.setAttribute('aria-pressed',String(id === period));
      b.onclick = () => change(id);
      choices.append(b);
    }
    filters.append(choices, el('span','hint', 'Through ' + long(end) + ' · New York close'));
    wrap.append(filters);
    if (d.through < end || d.through < start) wrap.append(el('p','warn','File ends on ' + long(d.through) + '. Later days are not covered.'));
    if (old > 16 * HOUR || failed) wrap.append(el('p','warn','Check the dated sources before using these amounts.'));
    if (active.length || earlierDates.length) {
      wrap.append(leaders(ranked));
      const guide = el('p','guide', 'Local payment dates. Overseas amounts are in United States dollars. Conversion may happen separately.');
      if (scale > 1) guide.append(' Bars above 1% use a common scale up to ' + scale + '%.');
      wrap.append(guide, group(active,scale,close,today,earlierDates));
    } else {
      wrap.append(el('p','none','No dated entries available for this window.'));
    }
    if (recent.length) {
      const earlier = el('details','earlier');
      earlier.append(el('summary','reveal','Previous three days · ' + recent.length), group(recent,scale,close,today));
      wrap.append(earlier);
    }
    wrap.append(footer(d,kept,data.length - kept.length));
    box.replaceChildren(wrap);
  }

  async function render(box, meta, live) {
    clearTimeout(timer);
    let data, failed = false;
    const paint = id => {
      if (!live()) return;
      if (id) period = id;
      const open = id ? [] : [...box.querySelectorAll('details[open]')].map(n => n.dataset.id ||
        (n.classList.contains('fc-more') ? n.parentNode.dataset.day : n.className));
      draw(box, meta, data, failed, paint);
      if (id) box.querySelector('.fc-choice[aria-pressed="true"]').focus({preventScroll:true});
      if (open.length) for (const n of box.querySelectorAll('details')) {
        if (open.includes(n.dataset.id || (n.classList.contains('fc-more') ? n.parentNode.dataset.day : n.className))) n.open = true;
      }
    };
    async function refresh() {
      if (!live()) return;
      try {
        data = await read();
        failed = false;
      } catch (err) {
        if (!cache) throw err;
        data = cache.data;
        failed = true;
      }
      if (!live()) return;
      paint();
      // An unattended page must roll the window and expire failed feeds too.
      timer = setTimeout(refresh, 60000);
    }
    await refresh();
  }
  window.MacroDeskFlowCal = {render};
})();
