/* Macro Desk — Watch > Next 2 days (owner's ask, 26 Dec 2026): the coming releases that move markets, the up to three
   markets each one usually moves most over the next day, and what is unusual in those markets now. The GitHub job
   nextdays.yml writes nextdays-data/nextdays.json (no price or yield level in it); this file only reads and draws it.
   Releases without a clear past reaction are folded away with the smaller ones (his words, 26 Dec 2026).
   attention.js calls MacroDeskNextDays.render(box, meta, live) for its first view. */
(() => {
  'use strict';
  const URL_ = 'https://raw.githubusercontent.com/mayank201181/Claudemacrotrades/nextdays-data/nextdays.json';
  const HOUR = 3600e3, DAY = 24 * HOUR, OUT = 6 * HOUR, MAX_HOURS = 20;
  const ASIA = ['Japan', 'China', 'South Korea', 'India', 'Indonesia', 'Malaysia', 'Philippines', 'Singapore', 'Taiwan', 'Thailand'];
  const SPANS = [[2, '2 days'], [5, '5 days']];
  const SORTS = [['time', 'By time'], ['size', 'By usual reaction'], ['level', 'By critical level']];
  const TIER = {clear: 'Clear mover', some: 'Some reaction', none: 'No clear reaction'}, RANK = {clear: 2, some: 1, none: 0};
  const ui = {span: 2, sort: 'time', who: new Set(), folds: new Set()};
  let cache = null, stop = () => {};

  const fin = v => typeof v === 'number' && Number.isFinite(v);
  const node = (tag, cls, txt) => {
    const el = document.createElement(tag);
    if (cls) el.className = cls;
    if (txt != null) el.textContent = String(txt);
    return el;
  };
  const text = s => typeof s === 'string' && s.trim() !== '';
  const fmt = (o, zone) => new Intl.DateTimeFormat('en-GB', {...o, timeZone: zone});
  const CLOCK = fmt({weekday: 'short', day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit', hourCycle: 'h23'}, 'Asia/Singapore');
  const DATE = fmt({weekday: 'short', day: 'numeric', month: 'short'}, 'UTC'), SHORT = fmt({day: 'numeric', month: 'short'}, 'UTC');
  const date = d => DATE.format(new Date(d)).replace(/,/g, '');
  const short = d => SHORT.format(new Date(d));
  const meetingDay = (utc, kind) => kind === 'OPEC' && new Date(utc).getUTCMinutes() === 59;
  const when = (utc, kind) => meetingDay(utc, kind)
    ? date(utc) + ', meeting date only' : CLOCK.format(new Date(utc)).replace(/,/g, '') + ' SGT';
  const move = (v, unit) => unit === 'bp' ? v.toFixed(1) + 'bp' : v.toFixed(2) + '%';
  const names = list => list.join(', ').replace(/, ([^,]*)$/, ' and $1');
  const many = (n, one, more = one + 's') => `${n} ${n === 1 ? one : more}`;
  const at = e => Date.parse(e.utc);

  const valid = d => d && d.version === 1 && fin(Date.parse(d.built_at)) && Date.parse(d.built_at) < Date.now() + 5 * 60e3 &&
    Array.isArray(d.smaller) && Array.isArray(d.shut) && d.markets && d.sources && Array.isArray(d.events) &&
    d.events.every(e => text(e?.id) && text(e.name) && text(e.country) && fin(at(e)) && Object.hasOwn(TIER, e.tier) && Array.isArray(e.markets));

  async function load(fresh) {
    if (cache && !fresh && Date.now() - cache.at < 5 * 60e3) return cache.data;
    const ctl = new AbortController(), timer = setTimeout(() => ctl.abort(), 8000);
    try {
      const res = await fetch(URL_ + '?t=' + Math.floor(Date.now() / 300e3), {cache: 'no-cache', credentials: 'omit',
        referrerPolicy: 'no-referrer', redirect: 'error', signal: ctl.signal});
      if (!res.ok) throw new Error('HTTP ' + res.status);
      const d = await res.json();
      if (!valid(d)) throw new Error('Unexpected file');
      cache = {data: d, at: Date.now()};
      return d;
    } finally { clearTimeout(timer); }
  }

  // Two and five are business days (his words, 26 Dec 2026): the day running now, if it is one, and the next ones, to the
  // New York close of the last, so a release at 23:00 or 03:00 SGT is inside. A day starts at 17:00 New York, as for closes.
  const NY = new Intl.DateTimeFormat('en-CA', {timeZone: 'America/New_York', year: 'numeric', month: '2-digit', day: '2-digit', hour: '2-digit', hourCycle: 'h23'});
  const tradingDay = t => NY.format(t + 7 * HOUR).slice(0, 10);
  const works = d => ![0, 6].includes(new Date(d).getUTCDay()) && !['01-01', '12-25'].includes(d.slice(5));
  function reach(n) {
    const days = [];
    for (let d = Date.parse(tradingDay(Date.now())); days.length < n; d += DAY) {
      const name = new Date(d).toISOString().slice(0, 10);
      if (works(name)) days.push(name);
    }
    const summer = Date.parse(days.at(-1) + 'T21:00Z');      // 17:00 New York is 21:00 UTC in summer time, else 22:00
    return {days, end: NY.format(summer).slice(-2) === '17' ? summer : summer + HOUR};
  }
  // A release stays for six hours after its time: its day of reaction is still running.
  const due = (e, end) => (e.allday ? Date.parse(e.allday + 'T23:59:59+08:00') > Date.now() : at(e) > Date.now() - OUT) && at(e) < end;
  const picked = c => !ui.who.size || ui.who.has(c) || (ui.who.has('All Asia') && ASIA.includes(c));
  const byTime = (a, b) => at(a) - at(b);
  const size = e => e.markets.length ? Math.max(...e.markets.map(m => m.est)) : 0;
  const ORDER = {
    time: byTime,
    size: (a, b) => RANK[b.tier] - RANK[a.tier] || size(b) - size(a) || byTime(a, b),
    level: (a, b) => (b.crit || 0) - (a.crit || 0) || size(b) - size(a) || byTime(a, b),
  };

  function seg(label, options, current, choose) {
    const box = node('span', 'seg');
    box.setAttribute('role', 'group');
    box.setAttribute('aria-label', label);
    for (const [key, name] of options) {
      const b = node('button', key === current ? 'active' : '', name);
      b.type = 'button';
      b.setAttribute('aria-pressed', String(key === current));
      b.onclick = () => choose(key);
      box.append(b);
    }
    return box;
  }

  function evidence(m) {
    return [
      fin(m.r24) && `last two years ${m.r24.toFixed(1)}x${m.n24 ? `, larger than usual in ${m.ab24} of ${m.n24}` : ''}`,
      fin(m.rL) && `2010 to 2024 ${m.rL.toFixed(1)}x over ${m.nL}`,
      fin(m.r4) && `first 4 hours ${m.r4.toFixed(1)}x`,
    ].filter(Boolean).join('; ');
  }

  // Counted from the event's own day, never from today (his question, 26 Dec 2026).
  const season = s => s?.strong ? `Season, counted from this event: over the 5 sessions ${short(s.start)} to ${short(s.end)} it rose in ` +
    `${s.up} of the past ${s.n} years, median ${s.median > 0 ? '+' : ''}${s.median.toFixed(s.unit === 'bp' ? 1 : 2)}${s.unit}` : '';

  // Only the 92 studied releases have a history file. Keep the rest as plain text.
  function past(e, label, marketId) {
    const b = node('button', label ? 'nd-past small' : 'nd-link', label || e.name);
    b.type = 'button';
    b.setAttribute('aria-haspopup', 'dialog');
    b.onclick = async () => {
      if (b.ariaBusy === 'true') return;
      b.ariaBusy = 'true';
      const notice = b.parentElement.querySelector('.nd-notice');
      notice?.remove();
      try {
        const {open} = await import('./nextdays-history.js');
        if (!b.isConnected || document.querySelector('.nd-sheet')) return;
        open({button: b, event: e, marketId}, {node, seg, when, base: URL_});
      } catch {
        const error = node('span', 'nd-notice small warn', 'Past releases did not load. Select again to retry.');
        error.setAttribute('role', 'status');
        b.after(error);
      } finally { b.removeAttribute('aria-busy'); }
    };
    return b;
  }

  function market(m, d, e) {
    const now = d.markets[m.m], row = node('div', 'nd-market'), who = node('div'), size = node('div'), facts = node('div');
    const link = past(e, null, m.m);
    link.textContent = now?.name || m.m;
    link.setAttribute('aria-label', link.textContent + ' past releases for ' + e.name);
    who.append(link);
    row.onclick = ev => { if (!link.contains(ev.target)) link.click(); };
    if (now) who.append(node('div', now.late ? 'small warn' : 'small muted', `close of ${date(now.last)}` + (now.late ? `, stale by ${many(now.late, 'session')}` : '')));
    const bar = node('div', 'nd-bar'), fill = node('i'), mid = node('u');
    fill.style.width = Math.min(100, m.est * 50) + '%';
    bar.setAttribute('role', 'img');
    bar.setAttribute('aria-label', `${m.est.toFixed(1)} times an ordinary day`);
    bar.append(fill, mid);
    const line = node('div');
    line.append(node('b', '', m.est.toFixed(1) + 'x'), ' an ordinary day');
    size.append(line, bar);
    if (now && fin(m.usual)) size.append(node('div', 'small', `About ${move(m.usual, now.unit)} now, against ${move(now.day, now.unit)} ordinary` +
      (now.implied ? `. Options price ${now.implied.day.toFixed(2)}% a day${now.implied.by ? ` (${now.implied.by})` : ''}, ${short(now.implied.date)}${now.implied.late ? `, stale by ${many(now.implied.late, 'session')}` : ''}` : '')));
    size.append(node('div', 'small muted', evidence(m)));
    const list = node('ul');
    for (const f of [...(now?.facts || ['No recent closes, so its state now is not known']), season(m.season)].filter(Boolean)) list.append(node('li', '', f));
    facts.append(list);
    row.append(who, size, facts);
    return row;
  }

  function event(e, d) {
    const box = node('section', 'nd-event'), head = node('div', 'nd-head');
    box.dataset.id = e.id + '/' + e.utc;
    const title = node('h3');
    title.append(past(e));
    head.append(node('span', 'nd-when', when(e.utc, e.id)), title, past(e, 'Past releases'), node('span', 'pill nd-' + e.tier, TIER[e.tier]));
    if (at(e) <= Date.now()) head.append(node('span', 'small warn', 'already out'));
    if (e.estimated) head.append(node('span', 'small warn', 'date estimated from past releases'));
    head.append(node('span', 'small muted', [e.cons && 'consensus ' + e.cons, e.prev && 'previous ' + e.prev].filter(Boolean).join(', ') || 'no consensus published'));
    box.append(head);
    if (Array.isArray(e.also) && e.also.length) box.append(node('p', 'small warn', `Another calendar has it on ${names(e.also.map(u => when(u, e.id)))}.`));
    for (const m of e.markets) box.append(market(m, d, e));
    return box;
  }

  function fold(key, title, fill) {
    const box = node('details', 'nd-fold'), line = node('summary', '', title);
    box.open = ui.folds.has(key);
    box.ontoggle = () => { box.open ? ui.folds.add(key) : ui.folds.delete(key); };
    box.append(line);
    fill(box);
    return box;
  }

  function closed(d, to) {
    const from = new Date(Date.now() + 8 * HOUR).toISOString().slice(0, 10);
    const days = d.shut.filter(s => s.d >= from && s.d <= to);
    const line = days.map(s => date(s.d) + ' ' + (s.closed.length > 11
      ? 'everywhere' + (s.open ? ' except ' + names(s.open) : '') : names(s.closed)) + (s.unknown ? ` (${names(s.unknown)} not known)` : ''));
    return line.length ? 'Exchanges closed: ' + line.join('; ') + '.' : '';
  }

  function about(box) {
    for (const p of [
      'For each release, the study (made 26 December 2026) took every one since December 2024 and measured the size of the move in the 24 trading hours after it, up or down, against the market\'s own ordinary day at the time. 1.5x means a day half as large again as usual. The same check ran on daily prices from 2010 to 2024.',
      'Two years give only 16 to 24 cases for a monthly release, so the best of 769 pairs would include lucky ones. The estimate starts from an ordinary day and moves away only as far as the first four hours, the 24 hours and the longer history together allow. It is the size of the move, not its direction. Which releases matter is solid; the order of their three markets is much less so.',
      'Clear mover and Some reaction are listed. Of 92 kinds of release, 19 are clear movers, 35 show some reaction and 38 none. Those 38 are in the fold above with the smaller releases nobody tested.',
      'Critical level is a sorting aid, not a forecast: near a 52-week high or low, RSI beyond 70 or 30, a fast recent move, on the Attention list, or sitting on the 200-day or 50-day average. Since 2010 a market near its 52-week extreme moved 11% more after a release, and 13% more with RSI beyond 70 or 30, but it did the same on days without one.',
      'Season is counted from the event\'s own day, not from today: the five sessions that start with the event\'s day, in each of the past ten years. It is printed only when at least 8 of 10 years went the same way. One market in nine does that by luck alone.',
      'An ordinary day is the average size of the last 21 daily moves. The options figure is one-month implied volatility turned into the average one-day move it prices, for any day and not for this one. Price and yield levels are left out because this file is public.',
    ]) box.append(node('p', 'small muted', p));
  }

  function draw(box, d) {
    const again = () => draw(box, d);
    const {days, end} = reach(ui.span), inSpan = d.events.filter(e => due(e, end)), small = d.smaller.filter(e => text(e?.name) && fin(at(e)) && due(e, end));
    const bar = node('div', 'toolbar nd-bar-top');
    bar.append(seg('Days ahead', SPANS, ui.span, v => { ui.span = v; again(); }), seg('Order', SORTS, ui.sort, v => { ui.sort = v; again(); }));
    const chips = node('div', 'nd-chips'), here = new Set([...inSpan, ...small].map(e => e.country));
    chips.setAttribute('role', 'group');
    chips.setAttribute('aria-label', 'Countries');
    for (const c of ['All countries', 'All Asia', ...[...new Set([...here, ...ui.who])].filter(c => c !== 'All Asia').sort()]) {
      const all = c === 'All countries', on = all ? !ui.who.size : ui.who.has(c), b = node('button', on ? 'active' : '', c);
      b.type = 'button';
      b.setAttribute('aria-pressed', String(on));
      b.onclick = () => { all ? ui.who.clear() : ui.who.has(c) ? ui.who.delete(c) : ui.who.add(c); again(); };
      chips.append(b);
    }
    const rows = inSpan.filter(e => picked(e.country)).sort(ORDER[ui.sort]), shown = rows.filter(e => e.tier !== 'none');
    const quiet = rows.filter(e => e.tier === 'none').sort(byTime), rest = small.filter(e => picked(e.country)).sort(byTime);
    const clear = shown.filter(e => e.tier === 'clear').sort(byTime), some = shown.filter(e => e.tier === 'some').sort(byTime);
    const lead = node('h2', 'nd-lead', clear.length ? `${many(clear.length, 'release has', 'releases have')} a clear record of moving markets: ${names(clear.map(e => e.name))}.`
      : some.length ? `No clear market mover. ${many(some.length, 'release has', 'releases have')} some reaction: ${names(some.map(e => e.name))}.`
        : 'Nothing here has a record of moving markets more than an ordinary day.');
    box.replaceChildren(bar, chips, lead);
    const next = !clear.length && d.events.filter(e => e.tier !== 'none' && picked(e.country) && at(e) > Date.now() && !inSpan.includes(e) &&
      (shown.length ? e.tier === 'clear' : true)).sort(byTime)[0];
    if (next) box.append(node('p', '', `The next ${shown.length ? 'clear mover' : 'one that does'}: ${next.name}, ${when(next.utc, next.id)}.`));
    box.append(node('p', 'small muted', `${ui.span} business days: ${date(days[0])}${days.length > 2 ? ' to ' : ' and '}${date(days.at(-1))}, until the New York close (${when(end)}). ` +
      'Weekends, Christmas Day and New Year\'s Day are not counted; a holiday in one country is. Releases on those days still show.'));
    const shutLine = closed(d, days.at(-1));
    if (shutLine) box.append(node('p', 'small muted', shutLine));
    for (const e of shown) box.append(event(e, d));
    if (quiet.length || rest.length) box.append(fold('rest', `${many(quiet.length + rest.length, 'other release')}: no clear reaction in the past, or too small to test`, f => {
      if (quiet.length) {
        f.append(node('p', 'small muted', 'Tested, no clear reaction in the past:'));
        const ul = node('ul');
        for (const e of quiet) {
          const li = node('li');
          li.append(when(e.utc, e.id) + ': ', past(e), e.cons ? ', consensus ' + e.cons : '', e.estimated ? ' (date estimated)' : '',
            e.also?.length ? ` (another calendar has ${names(e.also.map(u => when(u, e.id)))})` : '');
          ul.append(li);
        }
        f.append(ul);
      }
      if (rest.length) {
        f.append(node('p', 'small muted', 'Smaller, not tested:'));
        const ul = node('ul');
        for (const e of rest) ul.append(node('li', '', `${e.allday ? date(e.allday) + ', time not given' : when(e.utc)}: ${e.country}, ${e.name}${e.cons ? ', consensus ' + e.cons : ''}`));
        f.append(ul);
      }
    }));
    box.append(fold('about', 'How to read this, and what the study found', about));
  }

  function stamp(meta, d) {
    const old = (Date.now() - Date.parse(d.built_at)) / HOUR, gaps = Object.entries(d.sources).filter(([, v]) => v !== 'ok').map(([k, v]) => `${k} ${v}`);
    const words = meta.querySelector('.nd-built') || node('span', 'nd-built');
    if (!words.isConnected) meta.replaceChildren(words);        // the button for a newer edition stays beside it
    words.textContent = 'Built ' + when(d.built_at) + (old > MAX_HOURS ? ` · STALE (${Math.floor(old)}h old)` : '') + (gaps.length ? ' · ' + gaps.join('; ') : '');
    meta.className = old > MAX_HOURS || gaps.length ? 'small warn' : 'small muted';
  }

  // Never redrawn under him: a page left open only updates its time stamp, and offers a newer edition on a button.
  async function render(box, meta, live) {
    stop();
    const d = await load();
    if (!live()) return;
    draw(box, d);
    meta.replaceChildren();
    stamp(meta, d);
    let busy = false;
    const look = async () => {
      if (!live()) return stop();
      if (document.hidden || busy) return;
      busy = true;
      try {
        const got = await load();
        if (!live() || got.built_at === d.built_at || meta.querySelector('button')) return;
        const b = node('button', 'ghost', 'Show the edition of ' + when(got.built_at));
        b.type = 'button';
        b.onclick = () => render(box, meta, live);
        meta.append(' ', b);
      } catch { /* the age below says it */ } finally { busy = false; if (live()) stamp(meta, d); }
    };
    const timer = setInterval(look, 10 * 60e3);
    document.addEventListener('visibilitychange', look);
    stop = () => { clearInterval(timer); document.removeEventListener('visibilitychange', look); };
  }

  // Search: every coming release of the file with its date; a tap opens Watch on Next 2 days with that release in view.
  async function list(go) {
    const d = await load(), old = (Date.now() - Date.parse(d.built_at)) / HOUR > MAX_HOURS ? ` · STALE, built ${when(d.built_at)}` : '';
    const hit = (e, more) => ({d: meetingDay(e.utc, e.id) ? e.utc.slice(0, 10) : new Date(at(e) + 8 * HOUR).toISOString().slice(0, 10),
      from: 'Next 2 days', words: `${e.name} ${e.country}`,
      text: `${e.allday ? date(e.allday) : when(e.utc, e.id)} · ${e.country === 'Global' || e.name.startsWith(e.country) ? '' : e.country + ', '}${e.name}${e.cons ? ', consensus ' + e.cons : ''}${more}${old}`,
      go: () => { ui.who.clear(); if (at(e) > reach(2).end) ui.span = 5; if (!RANK[e.tier]) ui.folds.add('rest'); go(); }});
    return [...d.events.filter(e => at(e) > Date.now() - OUT).map(e => hit(e, ` · ${TIER[e.tier]}` +
      (e.tier === 'none' ? '' : ': ' + e.markets.map(m => `${d.markets[m.m]?.name || m.m} ${m.est.toFixed(1)}x`).join(', ')))),
    ...d.smaller.filter(e => due(e, Infinity)).map(e => hit(e, ''))];
  }

  window.MacroDeskNextDays = {render, list};
})();
