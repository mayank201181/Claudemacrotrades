/* Macro Desk — Trades tab (called Trade ideas on its first day; the id stays tradeideas) (owner's ask, 30 Dec 2026, 15:21 SGT). Cash and plain vanilla option ideas of two models, Fable 5.2 and Neon,
   2 days to 3 months. Four sub-tabs (Open, Closed, Changes, Comments: a trial to 9 Jan 2027, migration 077; to end it take it out of VIEWS), one table of seven columns; the last column opens a card with the reasons.
   Entry is the live price after the idea was posted, the close of the first minute if its market was shut, or the level of an order; target on touch, stop on an hourly close.
   Data: rpc dash_ideas (migration 071), rules: supabase/functions/_shared/ideas.ts. app.js calls MacroDeskIdeas.render(el, deps). */
(() => {
  const MON = 'Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec'.split(' '), WHO = { fable: 'Fable 5.2', neon: 'Neon', desk: 'The desk' };
  const VIEWS = [['open', 'Open'], ['closed', 'Closed'], ['changes', 'Changes today'], ['comments', 'Comments']], CLASSES = ['Equities', 'Bonds', 'Rates', 'Commodities', 'FX'];
  const SINCE = [['1', '24 hours'], ['3', '3 days'], ['7', 'A week']], SORT = [['new', 'Newest'], ['best', 'Best first'], ['worst', 'Worst first']], ENDS = { target: 'Target', stop: 'Stopped', time: 'Time ran out', model: 'Closed by the model' };
  const WHY = [['fundamental', 'Fundamental reason'], ['catalyst', 'Catalyst'], ['trigger', 'Trigger'], ['technical', 'Technical level'], ['trend', 'Trend and momentum'], ['positioning', 'Positioning and the crowd'],
    ['priced', 'What is priced'], ['seasonality', 'Seasonality'], ['options', 'Options']];
  const FEW = 20; // below this many closed ideas the card says that a comparison means little
  let data = null, dataAt = 0, gen = 0;
  const ui = { view: 'open', who: '', cls: '', since: '1', sort: 'new', aim: '', days: new Set() };

  const sgt = (t) => new Date(new Date(t).getTime() + 8 * 36e5).toISOString();
  const day = (t) => { const s = typeof t === 'string' && t.length === 10 ? t : sgt(t); return `${Number(s.slice(8, 10))} ${MON[s.slice(5, 7) - 1]}`; };
  const when = (t) => `${day(t)}, ${sgt(t).slice(11, 16)}`;
  const px = (x, v, most = 10) => { // a ratio has no fixed number of decimals: five figures that count
    if (v == null || !Number.isFinite(v)) return '';
    const dp = Math.min(most, x.body.kind === 'ratio' ? Math.min(10, Math.max(0, 4 - Math.floor(Math.log10(Math.abs(v) || 1)))) : x.body.dp ?? 2);
    return `${v.toLocaleString('en-US', { minimumFractionDigits: dp, maximumFractionDigits: dp })}${x.body.kind === 'curve' ? ' bp' : ''}`;
  };
  const R = (v) => (v == null || !Number.isFinite(v) ? '' : `${v > 0 ? '+' : v < 0 ? '−' : ''}${Math.abs(v).toFixed(Math.abs(v) < 9.95 ? 1 : 0)}R`);
  const pc = (v) => (v == null || !Number.isFinite(v) ? '–' : `${Math.round(100 * v)}%`);
  const tone = (v) => (v > 0.005 ? 'pos' : v < -0.005 ? 'neg' : '');
  const atr = (x, level) => (x.s.atr ? `${(Math.abs(level - x.s.entry) / x.s.atr).toFixed(1)} ATR` : '');
  const size = (x) => x.body.size ?? 1, won = (x) => (x.s.r == null ? null : x.s.r * size(x)); // the result in R of the book's budget
  const lv = (x) => x.s.lv?.[x.s.lv.length - 1];
  const option = (x) => !!x.body.option;
  const until = (x) => x.s.until || x.body.until;
  const safe = (u) => (/^https:\/\//.test(u || '') ? u : '');
  // An open idea whose market gave no price for a day or more (weekends left out) says so in its own row.
  function late(t) {
    let n = 0;
    while (t + 864e5 <= Date.now()) { t += 864e5; if (new Date(t).getUTCDay() % 6) n++; }
    return n;
  }
  function stale(x) {
    const n = late(x.s.last_at);
    return n ? `<em class="warn">price of ${day(x.s.last_at)}, stale by ${n} day${n > 1 ? 's' : ''}</em>` : '';
  }
  // Outside New York hours the level of the S&P 500 or Nasdaq 100 behind an option comes from the future and is an estimate.
  const guess = (on) => (on ? '<br>estimate' : '');
  // An order enters only when the market trades at its level or beyond.
  const ORDER = { longbelow: 'Buy at or below', longabove: 'Buy at or above', shortabove: 'Sell at or above', shortbelow: 'Sell at or below' };
  const order = (x) => (option(x) ? `When ${x.body.name} trades ${x.body.order.when}` : ORDER[`${x.body.side}${x.body.order.when}`]);
  const shown = (rows) => rows.filter((x) => !x.s.by); // a card posted again under a new number lives on there only
  const id = (x) => `${x.model[0].toUpperCase()}${x.n}`;
  function legs(x) {
    const k = x.s.K, L = x.body.option.legs, at = (l, i) => (k ? px(x, k[i].k) : px(x, l.level));
    return L.length > 1 ? `${L[0].cp} spread ${at(L[0], 0)} / ${at(L[1], 1)}` : `${L[0].cp} ${at(L[0], 0)}`;
  }
  const name = (x) => (option(x) ? `${x.body.name}: ${legs(x)}` : x.body.kind === 'curve' ? `${x.body.name} ${x.body.side === 'short' ? 'flattener' : 'steepener'}` : `${x.body.side === 'short' ? 'Short' : 'Long'} ${x.body.name}`);

  const title = (x) => `${x.body.hedge ? 'Hedge: ' : ''}${name(x)}`;

  // ---------- the table ----------
  const asked = (l) => (l?.atr ? `${l.atr} ATR` : '');
  // In the table a large price drops decimals so that eight columns fit a phone; the card behind Why has them all.
  const brief = (x, v) => px(x, v, Math.abs(v) >= 1e4 ? 0 : Math.abs(v) >= 1e3 ? 1 : 10);
  // The last full hour of the same contract (of the underlying for an option), always with its own time.
  function current(x) {
    const s = x.s;
    if (s.last == null) return ['', 'no price yet'];
    // New York's last stock bar is half an hour long (15:30 to 16:00), so its price is of 16:00, not of an hour after its start.
    const at = new Date(s.last_at).toLocaleTimeString('en-GB', { timeZone: 'America/New_York', hour: '2-digit', minute: '2-digit' }) === '16:30' ? s.last_at - 18e5 : s.last_at, time = `${day(at)} ${sgt(at).slice(11, 16)}`;
    return [brief(x, s.last), `${option(x) && s.val != null ? `premium ${s.val.toFixed(2)}<br>` : ''}${late(s.last_at) ? `<em class="warn">${time}</em>` : time}${guess(s.last_est)}`];
  }
  // An open market gives its price within 20 minutes or so; an idea that waits longer stands before a shut one.
  const soon = (x) => (x.body.once ? 'price of 16:00 to 18:00 SGT' : Date.now() - new Date(x.posted) > 40 * 60000 ? 'close of the first minute after the open' : 'live price');
  function cells(x, px = brief) {
    const s = x.s, wait = x.status === 'waiting', L = lv(x), first = s.lv?.[0];
    if (option(x)) {
      const width = s.K?.length > 1 ? Math.abs(s.K[0].k - s.K[1].k) : null;
      return { entry: s.entry ? [px(x, s.entry), `premium ${s.prem.toFixed(2)}${guess(s.entry_est)}`] : wait && x.body.order ? [px(x, x.body.order.level), 'order'] : ['', wait ? soon(x) : ''], stop: [`−${size(x).toFixed(1)}R`, 'all the premium'],
        target: width && s.prem ? [`+${((width / s.prem - 1) * size(x)).toFixed(1)}R`, 'most it can make'] : ['None', 'held to expiry'] };
    }
    const far = (k) => (L ? [px(x, L[k]), atr(x, L[k]) + (L[k] !== first[k] ? ', moved' : '')] : x.body[k]?.level ? [px(x, x.body[k].level), ''] : ['', asked(x.body[k])]);
    return { entry: s.entry ? [px(x, s.entry), ''] : wait && x.body.order ? [px(x, x.body.order.level), 'order'] : ['', wait ? soon(x) : ''], stop: far('stop'), target: far('target') };
  }
  function state(x) {
    const s = x.s;
    if (x.status === 'waiting') return `<small>${x.body.order ? `${order(x)} ${px(x, x.body.order.level)}, order good to ${day(x.body.order.until || until(x))}. ` : ''}to ${day(until(x))}, size ${size(x)}R${late(+new Date(x.posted)) > 3 ? `, <em class="warn">no price for ${late(+new Date(x.posted))} days</em>` : ''}</small>`;
    if (x.status === 'void') return `<small>Not entered: ${x.esc(s.void_why || '')}</small>`;
    if (x.status === 'closed') return `<small>${ENDS[s.exit_why] || 'Closed'} ${day(s.exit_at)} at ${px(x, s.exit)} <b class="${tone(s.r)}">${R(won(x))}</b></small>`;
    return `<small>to ${day(until(x))}, ${stale(x)}${stale(x) ? ' ' : ''}<b class="${tone(s.r)}">${R(won(x))}</b>${size(x) === 1 ? '' : ` on ${size(x)}R`}${s.ask ? ', closing' : ''}</small>`;
  }
  const two = (c) => `${c[0] ? `<span>${c[0]}</span>` : ''}${c[1] ? `<small>${c[1]}</small>` : ''}`;
  function table(rows, esc, empty, live) {
    if (!rows.length) return `<p class="muted ti-empty">${empty}</p>`;
    return `<table class="ti-table${live ? ' ti-live' : ''}"><colgroup><col class="ti-c1"><col class="ti-c2"><col class="ti-c3"><col class="ti-c4">${live ? '<col class="ti-c8">' : ''}<col class="ti-c5"><col class="ti-c6"><col class="ti-c7"></colgroup>
      <thead><tr><th>No.</th><th>Trade idea</th><th>Entry date</th><th>Entry</th>${live ? '<th>Current</th>' : ''}<th>Stop</th><th>Take profit</th><th>Why</th></tr></thead><tbody>
      ${rows.map((x) => { const c = cells(x); return `<tr><td class="ti-${x.model}" title="${WHO[x.model]}">${id(x)}</td><td><b>${esc(title(x))}</b>${state(x)}</td><td>${x.s.entry_at ? `<span>${day(x.s.entry_at)}</span><small>${sgt(x.s.entry_at).slice(11, 16)}</small>` : x.status === 'waiting' ? '<small>waiting</small>' : ''}</td>
        <td>${two(c.entry)}</td>${live ? `<td>${two(current(x))}</td>` : ''}<td>${two(c.stop)}</td><td>${two(c.target)}</td><td><button type="button" class="ti-link" data-why="${id(x)}" aria-label="Why: ${esc(title(x))}">Why</button></td></tr>`; }).join('')}</tbody></table>`;
  }

  // ---------- what changed ----------
  const WORD = { stop: 'Stop tightened', target: 'Target moved', until: 'Last day moved', close: 'The model decided to close', keep: 'Hedge looked at again and kept' };
  function events(x) {
    const out = [{ at: +new Date(x.posted), t: 'New idea', y: '' }], s = x.s;
    if (s.entry_at) out.push({ at: s.entry_at, t: `Entered at ${px(x, s.entry)}`, y: '' });
    for (const l of x.log) if (l.do !== 'fix') out.push({ at: l.at, t: `${WORD[l.do]}${['close', 'keep'].includes(l.do) ? '' : ` from ${l.do === 'until' ? day(l.was) : px(x, l.was)} to ${l.do === 'until' ? day(l.to) : px(x, l.to)}`}`, y: l.why });
    if (x.status === 'closed') out.push({ at: s.exit_at, t: `${ENDS[s.exit_why]} at ${px(x, s.exit)}, ${R(won(x))}`, y: '' });
    if (x.status === 'void') out.push({ at: +new Date(x.posted) + 1, t: `Not entered: ${s.void_why || ''}`, y: '' });
    return out;
  }
  function changes(rows, esc) {
    const from = Date.now() - Number(ui.since) * 864e5, ev = rows.flatMap((x) => events(x).filter((e) => e.at >= from).map((e) => ({ ...e, x }))).sort((a, b) => b.at - a.at);
    const rounds = data.rounds.filter((r) => +new Date(r.at) >= from && (!ui.who || r.model === ui.who));
    return `${ev.length ? `<ul class="ti-events">${ev.map((e) => `<li><small>${when(e.at)}</small><div><button type="button" class="ti-link" data-why="${id(e.x)}">${id(e.x)} ${esc(title(e.x))}</button><div>${esc(e.t)}</div>${e.y ? `<div class="muted">${esc(e.y)}</div>` : ''}</div></li>`).join('')}</ul>` : '<p class="muted ti-empty">Nothing changed in this time.</p>'}
      ${rounds.length ? `<h3>Rounds</h3><ul class="ti-events">${rounds.map((r) => `<li><small>${when(r.at)}</small><div><b>${WHO[r.model]}, ${r.round === 'night' ? 'New York' : 'Asia'} round:</b> ${r.fresh ? `${r.fresh} new` : 'no new idea'}, ${r.changed ? `${r.changed} changed` : 'no change of mind'}${r.note ? `<div class="muted">${esc(r.note)}</div>` : ''}</div></li>`).join('')}</ul>` : ''}`;
  }

  // ---------- the daily comments ----------
  const paras = (t, esc) => String(t).split(/\n+/).filter((p) => p.trim()).map((p) => `<p>${esc(p)}</p>`).join('');
  function remark(c, all, esc) {
    const b = c.body, part = (h, t) => (t ? `<h4>${h}</h4>${t}` : ''), links = (b.links || []).filter((l) => safe(l.u));
    const ref = (n) => { const x = all.find((y) => y.model === c.model && y.n === n); return x ? `<button type="button" class="ti-link" data-why="${id(x)}">${id(x)} ${esc(title(x))}</button>` : `${c.model[0].toUpperCase()}${n}`; };
    return `<article class="ti-remark"><h3 class="ti-${c.model}">${WHO[c.model]} <small>${when(c.at)}</small></h3>${b.title ? `<p><b>${esc(b.title)}</b></p>` : ''}<div class="ti-short">${paras(b.short, esc)}</div>
      ${part('Changed since last time', b.changed && paras(b.changed, esc))}${part('The last 24 hours', b.news && paras(b.news, esc))}
      ${part('My positions', b.positions && b.positions.map((p) => `<div class="ti-pos">${p.n.map(ref).join(', ')}${paras(p.say, esc)}</div>`).join(''))}
      ${part('Wider markets', b.macro && paras(b.macro, esc))}${part('Watching', b.watch && `<ul>${b.watch.map((w) => `<li><b>${esc(w.what)}:</b> ${esc(w.then)}</li>`).join('')}</ul>`)}
      ${b.table ? `<div class="ti-wide"><table class="ti-mini"><tr>${b.table.head.map((h) => `<th>${esc(h)}</th>`).join('')}</tr>${b.table.rows.map((r) => `<tr>${r.map((v) => `<td>${esc(v)}</td>`).join('')}</tr>`).join('')}</table></div>${b.table.note ? `<p class="small muted">${esc(b.table.note)}</p>` : ''}` : ''}
      ${part('Sources', links.length && `<ul>${links.map((l) => `<li><a href="${esc(l.u)}" target="_blank" rel="noopener">${esc(l.t || l.u)}</a></li>`).join('')}</ul>`)}</article>`;
  }
  function comments(all, esc) {
    const list = (data.comments || []).filter((c) => !ui.who || [ui.who, 'desk'].includes(c.model)), days = [...new Set(list.map((c) => c.d))].sort().reverse();
    if (!days.length) return '<p class="muted ti-empty">No comment yet.</p>';
    const ORDER_ = ['fable', 'neon', 'desk'], of = (d) => list.filter((c) => c.d === d).sort((a, b) => ORDER_.indexOf(a.model) - ORDER_.indexOf(b.model));
    const last = days[0], missing = ['fable', 'neon'].filter((m) => (!ui.who || ui.who === m) && !of(last).some((c) => c.model === m)), old = late(Date.parse(`${last}T04:00:00Z`));
    const block = (d) => `<div class="ti-remarks">${of(d).map((c) => remark(c, all, esc)).join('')}</div>`;
    return `<h2 class="ti-day">${day(last)}${old ? ` <em class="warn">no newer comment, ${old} weekday${old > 1 ? 's' : ''} old</em>` : ''}</h2>${missing.length ? `<p class="small muted">${missing.map((m) => WHO[m]).join(' and ')}: no comment for this day yet.</p>` : ''}${block(last)}
      ${days.slice(1).map((d) => `<details class="ti-past" data-day="${d}"><summary><b>${day(d)}</b>${of(d).map((c) => `<span><b>${WHO[c.model]}:</b> ${esc(c.body.title || c.body.short)}</span>`).join('')}</summary>${block(d)}</details>`).join('')}
      <p class="small muted">A trial to 9 January 2027. Each model writes once a day, in its Asia round on weekdays, without seeing the other's comment.</p>`;
  }

  // ---------- the card behind Why ----------
  function odds(x, esc) {
    const b = x.body, o = b.odds, h = b.base;
    if (option(x)) {
      return `<h3>Odds and expected value</h3><p>Where the model sees the price at expiry, against the entry price:</p>
        <table class="ti-mini"><tr><th>Price at expiry</th><th>Chance</th></tr>${b.option.ends.map((e) => `<tr><td>${e.pct >= 100 ? '+' : '−'}${Math.abs(e.pct - 100).toFixed(1).replace(/\.0$/, '')}%</td><td>${pc(e.p)}</td></tr>`).join('')}</table>
        ${x.s.ev != null ? `<p>Expected value <b>${R(x.s.ev)}</b>, for each 1R of premium paid.</p>` : ''}
        <p class="muted small">Priced from the quoted volatility of each strike (${b.option.legs.map((l) => `${px(x, l.level)} at ${(100 * l.iv).toFixed(1)}%`).join(', ')}, Interactive Brokers, ${when(b.option.quoted_at)}), moved with the market's volatility index since. Middle price, without the dealing spread.</p>`;
    }
    const rr = x.s.rr ?? (b.stop?.atr && b.target?.atr ? b.target.atr / b.stop.atr : null), loss = x.s.loss ?? 1, coin = rr ? loss / (loss + rr) : null;
    const line = (n, c) => (c ? `<tr><td>${n}</td><td>${pc(c.target)}</td><td>${pc(c.stop)}</td><td>${pc(c.time)}</td><td>${c.apart ?? ''}</td></tr>` : '');
    return `<h3>Odds and expected value</h3><table class="ti-mini"><tr><th></th><th>Target first</th><th>Stop first</th><th>Time out</th><th>Cases</th></tr>
      ${line('<b>The model</b>', o)}${h ? line('Past, all days', h.all) + line('Past, trend like now', h.alike) + line('Past, time of year', h.season) : ''}</table>
      ${x.s.ev != null ? `<p>Expected value <b>${R(x.s.ev)}</b> for each 1R at risk, reward to risk ${rr.toFixed(1)} to 1.${loss > 1 ? ` The stop ${x.body.once ? 'counts once a day' : 'needs an hourly close'}, so a stopped idea loses ${loss.toFixed(2)}R on average; that is counted.` : ''}${coin ? ` With no edge the target would come first ${pc(coin)} of the time; the model says ${pc(o.target / (o.target + o.stop))}.` : ''}</p>` : ''}
      ${b.steps?.length ? `<p>How the model got to its odds:</p><ul>${b.steps.map((t) => `<li>${esc(t)}</li>`).join('')}</ul>` : ''}
      ${h ? `<p class="muted small">Past = every session since ${esc(h.from.slice(0, 4))} with a stop ${h.stop_atr} and a target ${h.target_atr} ATR away, over ${h.days} sessions. Cases = those that do not overlap. Trend like now: ${esc(h.alike_is || 'not known')}.</p>` : ''}`;
  }
  function card(x, esc) {
    const s = x.s, est = s.last_est || s.entry_est || s.exit_est, c = cells(x, px), box = (n, v) => (v[0] || v[1] ? `<div><small>${n}</small>${two(v)}</div>` : ''), links = (x.body.links || []).filter((l) => safe(l.u));
    const clock = (t) => `${day(t)}, ${sgt(t).slice(11, 19)}`, late = s.read_at ? Math.round((s.read_at - s.entry_at) / 6e4) : 0, fixes = (x.log || []).filter((l) => l.do === 'fix');
    const proof = s.read_at ? `<p class="small muted">On this page since ${clock(x.posted)}. Entered at the price of ${clock(s.entry_at)}${late > 1 ? `, which our price feed showed ${late} minutes later` : ''}.</p>` : x.status === 'waiting' ? `<p class="small muted">On this page since ${clock(x.posted)}. ${x.body.once ? `It enters at the afternoon price${x.body.order ? ' of the first day on which that is at its level or beyond' : ''}; posted after 16:00 SGT, from the next trading day.` : x.body.order ? 'It enters when the market trades at its level; if the market opens beyond the level, at the close of the first minute.' : 'If its market is open it enters at the live price. If its market is shut it enters at the close of the first minute after the open, and not at all if that price is already past its stop or target. Futures prices reach us 10 to 20 minutes late and not for every minute, so a future enters at the first price we get after that minute.'}</p>` : '';
    return `<p class="muted small">${id(x)}, ${WHO[x.model]}, ${esc(x.body.cls)}, posted ${when(x.posted)}</p><h2>${esc(title(x))}</h2><p>${state(x)}</p>
      <div class="ti-boxes">${box('Entry', s.entry_at ? [c.entry[0], `${when(s.entry_at)}${c.entry[1] ? `, ${c.entry[1]}` : ''}`] : c.entry)}${['open', 'waiting'].includes(x.status) && s.last != null ? box('Current', [px(x, s.last), current(x)[1]]) : ''}${box('Stop', c.stop)}${box('Take profit', c.target)}${box('Size', [`${size(x)}R`, x.body.bet ? esc(x.body.bet) : ''])}${box('Last day', [day(until(x)), ''])}${s.atr ? box('ATR, 20 days', [px(x, s.atr), x.body.kind === 'curve' ? '' : `${((100 * s.atr) / s.entry).toFixed(1)}%`]) : ''}</div>
      ${x.body.once ? '<p class="small"><b>Booked once a day.</b> Entry, stop and target all count at the late-afternoon price, 16:00 to 18:00 SGT. A stop crossed earlier in the day is booked only at that price, so the loss can be more than 1R.</p>' : ''}
      ${x.body.note ? `<p class="small muted">${esc(x.body.note)} Stop and target both count on an hourly close.</p>` : ''}
      ${proof}${fixes.map((l) => `<p class="small muted">Corrected ${when(l.at)}: ${esc(l.why)}</p>`).join('')}
      ${est ? '<p class="small muted">Estimate: New York was shut at that hour, so the index level is its future less the gap between the two at the last three New York closes, and the premium uses the last quoted volatility of the strikes. It is not a traded option price.</p>' : ''}
      ${x.body.hedge ? `<h3>Why this hedge</h3><p><b>Covers:</b> ${esc(x.body.hedge.covers)}</p><p><b>Costs:</b> ${esc(x.body.hedge.cost)}</p><p><b>Saves:</b> ${esc(x.body.hedge.saves)}</p><p><b>Plan:</b> ${esc(x.body.hedge.plan)} Looked at again ${when(x.body.hedge.review)}.</p>` : ''}
      ${WHY.filter(([k]) => String(x.body.why?.[k] || '').trim()).map(([k, n]) => `<h3>${n}</h3>${paras(x.body.why[k], esc)}`).join('')}
      <h3>What would prove it wrong</h3>${paras(x.body.wrong, esc)}${odds(x, esc)}
      ${links.length ? `<h3>Sources</h3><ul>${links.map((l) => `<li><a href="${esc(l.u)}" target="_blank" rel="noopener">${esc(l.t || l.u)}</a></li>`).join('')}</ul>` : ''}
      <h3>What happened</h3><ul class="ti-events">${events(x).sort((a, b) => b.at - a.at).map((e) => `<li><small>${when(e.at)}</small><div>${esc(e.t)}${e.y ? `<div class="muted">${esc(e.y)}</div>` : ''}</div></li>`).join('')}</ul>`;
  }

  // ---------- stats ----------
  const mean = (a) => (a.length ? a.reduce((p, v) => p + v, 0) / a.length : null), sum = (a) => a.reduce((p, v) => p + v, 0);
  // Hedges are counted apart: they are bought to lose a little, and would distort the hit rate. The risk budget holds both.
  const views = (rows) => rows.filter((x) => !x.body.hedge);
  function stats(rows) {
    const inn = rows.filter((x) => x.s.entry_at), done = inn.filter((x) => x.status === 'closed').sort((a, b) => a.s.exit_at - b.s.exit_at), r = done.map(won), win = r.filter((v) => v > 0), loss = r.filter((v) => v <= 0);
    let run = 0, worst = 0; for (const v of r) { run = v > 0 ? 0 : run + 1; worst = Math.max(worst, run); }
    let top = 0, now = 0, dip = 0; for (const v of r) { now += v; top = Math.max(top, now); dip = Math.max(dip, top - now); }
    const cash = done.filter((x) => !option(x)), open = inn.filter((x) => x.status === 'open');
    return { entered: inn.length, open: open.length, waiting: rows.filter((x) => x.status === 'waiting').length, void: rows.filter((x) => x.status === 'void').length, done: done.length, win: win.length, loss: loss.length,
      hit: done.length ? win.length / done.length : null, avgWin: mean(win), avgLoss: mean(loss), total: done.length ? sum(r) : null, avg: mean(r), openR: open.length ? sum(open.map(won)) : null, worst, dip: done.length ? dip : null,
      best: r.length ? Math.max(...r) : null, bad: r.length ? Math.min(...r) : null, held: mean(done.map((x) => (x.s.exit_at - x.s.entry_at) / 864e5)), ev: mean(done.map((x) => x.s.ev * size(x))),
      said: mean(cash.map((x) => x.body.odds.target)), was: cash.length ? cash.filter((x) => x.s.exit_why === 'target').length / cash.length : null, saidStop: mean(cash.map((x) => x.body.odds.stop)), wasStop: cash.length ? cash.filter((x) => x.s.exit_why === 'stop').length / cash.length : null,
      cash: cash.length, ends: Object.fromEntries(Object.keys(ENDS).map((k) => [k, done.filter((x) => x.s.exit_why === k).length])) };
  }
  // As in the live job: an open or waiting idea can still lose the way to its present stop, or its premium.
  const risk = (x) => (!['open', 'waiting'].includes(x.status) ? 0 : !x.s.lv ? size(x) : size(x) * Math.max(0, ((x.body.side === 'short' ? -1 : 1) * (x.s.entry - lv(x).stop)) / Math.abs(x.s.entry - x.s.lv[0].stop)));
  function budget(cols, head) {
    const both = cols.map(([name, , r]) => ({ two: name === 'Both', net: Math.min(0, sum(r.filter((x) => x.status === 'closed').map(won))), risk: sum(r.map(risk)) }));
    const line = (n, f) => `<tr><td>${n}</td>${both.map((s) => `<td>${f(s)}</td>`).join('')}</tr>`, live = cols[2][2].filter((x) => risk(x) > 0), bets = [...new Set(live.map((x) => x.body.bet || 'Not named'))];
    const of = (rows, b) => sum(rows.filter((x) => (x.body.bet || 'Not named') === b).map(risk)), abs = (v) => `${v.toFixed(1)}R`;
    return `<h3>Risk budget for 2027</h3><table class="ti-mini">${head}${line('Budget for the year', (s) => abs(s.two ? 100 : 50))}${line('Lost so far, net', (s) => (s.two ? '–' : abs(-s.net)))}${line('At risk now', (s) => abs(s.risk))}${line('Still free', (s) => (s.two ? '–' : abs(50 + s.net - s.risk)))}</table>
      ${bets.length ? `<h3>At risk now, by bet</h3><table class="ti-mini">${head}${bets.sort((a, b) => of(live, b) - of(live, a)).map((b) => `<tr><td>${live[0].esc(b)}</td>${cols.map(([, , r]) => `<td>${abs(of(r, b))}</td>`).join('')}</tr>`).join('')}</table>` : ''}`;
  }
  const mention = (rows) => { const s = stats(views(rows)), h = rows.filter((x) => x.body.hedge && x.s.entry_at).length; return `${s.entered} entered, ${s.win} profitable, ${s.loss} unprofitable, ${s.open} still open${h ? `, and ${h} hedge${h > 1 ? 's' : ''}` : ''}`; };
  function statCard(all) {
    const cols = [['Fable', all.filter((x) => x.model === 'fable')], ['Neon', all.filter((x) => x.model === 'neon')], ['Both', all]].map(([n, r]) => [n, stats(views(r)), r]);
    const row = (n, f) => `<tr><td>${n}</td>${cols.map(([, s]) => `<td>${f(s) ?? '–'}</td>`).join('')}</tr>`, rr = (k) => (s) => (s[k] == null ? '–' : `<span class="${tone(s[k])}">${R(s[k])}</span>`), n = (k) => (s) => s[k];
    const head = `<tr><th></th>${cols.map(([c]) => `<th>${c}</th>`).join('')}</tr>`, one = cols[2][1];
    const split = (name, groups, hedges) => { const g = groups.map(([label, test]) => [label, cols.map(([, , r]) => stats((hedges ? r : views(r)).filter(test)))]).filter(([, s]) => s[2].entered);
      return g.length ? `<h3>${name}</h3><table class="ti-mini">${head}${g.map(([l, s]) => `<tr><td>${l}</td>${s.map((v) => `<td>${v.entered ? `${v.win} of ${v.done} won${v.done ? `, <span class="${tone(v.total)}">${R(v.total)}</span>` : ''}` : '–'}</td>`).join('')}</tr>`).join('')}</table>` : ''; };
    const span = (x) => (Date.parse(x.body.until) - Date.parse(x.d)) / 864e5;
    return `<h2>All stats</h2><p class="muted small">Each book has 50R for 2027, counted from the first idea on 31 Dec 2026. An idea risks 1R as a rule, 0.5R or 2R by conviction, from entry to its first stop, or the premium of an option. Price only: no carry, no costs.</p>
      <table class="ti-mini">${head}${row('Entered', n('entered'))}${row('Still open', n('open'))}${row('Profitable', n('win'))}${row('Unprofitable', n('loss'))}${row('Waiting to enter', n('waiting'))}${row('Never entered', n('void'))}</table>
      ${budget(cols, head)}<h3>Closed ideas</h3><table class="ti-mini">${head}${row('Share that made money', (s) => pc(s.hit))}${row('Total', rr('total'))}${row('Average', rr('avg'))}${row('Average win', rr('avgWin'))}${row('Average loss', rr('avgLoss'))}${row('Best', rr('best'))}${row('Worst', rr('bad'))}${row('Longest losing run', n('worst'))}${row('Deepest fall from a high', (s) => (s.dip == null ? '–' : R(-s.dip)))}${row('Average days held', (s) => (s.held == null ? '–' : s.held.toFixed(1)))}</table>
      <h3>Open ideas</h3><table class="ti-mini">${head}${row('Result so far', rr('openR'))}</table>
      <h3>How they ended</h3><table class="ti-mini">${head}${Object.entries(ENDS).map(([k, l]) => row(l, (s) => s.ends[k])).join('')}</table>
      <h3>Are the odds honest?</h3>${one.done < FEW ? `<p class="small warn">Only ${one.done} closed so far. Under ${FEW} this says very little, and quick exits are counted first.</p>` : ''}
      <table class="ti-mini">${head}${row('Target first, as claimed', (s) => pc(s.said))}${row('Target first, in fact', (s) => pc(s.was))}${row('Stop first, as claimed', (s) => pc(s.saidStop))}${row('Stop first, in fact', (s) => pc(s.wasStop))}${row('Expected value claimed', rr('ev'))}${row('Average result', rr('avg'))}</table>
      ${split('By asset class', CLASSES.map((c) => [c, (x) => x.body.cls === c]))}${split('By length', [['Up to 2 weeks', (x) => span(x) <= 14], ['2 to 6 weeks', (x) => span(x) > 14 && span(x) <= 42], ['Longer', (x) => span(x) > 42]])}${split('By size', [['Under 1R', (x) => size(x) < 1], ['1R', (x) => size(x) === 1], ['Over 1R', (x) => size(x) > 1]])}${split('Cash or option', [['Cash', (x) => !option(x)], ['Option', option]])}${split('Hedges, not counted above', [['Hedges', (x) => !!x.body.hedge]], true)}`;
  }

  // ---------- the page ----------
  function sheet(html) {
    let d = document.getElementById('tiSheet');
    if (!d) {
      d = document.createElement('dialog'); d.id = 'tiSheet'; d.className = 'ti-sheet'; document.body.append(d);
      d.addEventListener('click', (e) => { if (e.target === d || e.target.closest('.ti-close')) d.close(); });
    }
    d.innerHTML = `<div class="ti-in"><button type="button" class="ti-close" aria-label="Close">✕</button>${html}</div>`;
    d.showModal(); d.scrollTop = 0;
  }
  const picks = (name, list, on) => `<div class="seg" role="group" aria-label="${name}">${list.map(([k, l]) => `<button type="button" data-set="${name}" data-to="${k}" aria-pressed="${on === k}" class="${on === k ? 'active' : ''}">${l}</button>`).join('')}</div>`;
  const menu = (name, label, list, on) => `<select data-set="${name}" aria-label="${label}">${list.map(([k, l]) => `<option value="${k}" ${on === k ? 'selected' : ''}>${l}</option>`).join('')}</select>`;
  function draw(el, deps) {
    const { esc } = deps, all = shown(data.ideas).map((x) => ({ ...x, esc })), rows = all.filter((x) => (!ui.who || x.model === ui.who) && (!ui.cls || x.body.cls === ui.cls));
    const order = (a, b) => (ui.sort === 'new' ? 0 : ((b.s.r ?? 0) - (a.s.r ?? 0)) * (ui.sort === 'best' ? 1 : -1)), open = rows.filter((x) => ['open', 'waiting'].includes(x.status)).sort(order);
    const closed = rows.filter((x) => ['closed', 'void'].includes(x.status)).sort((a, b) => (b.s.exit_at ?? +new Date(b.posted)) - (a.s.exit_at ?? +new Date(a.posted))).sort(order), again = () => draw(el, deps);
    const seen = Math.max(0, ...open.map((x) => x.s.last_at || 0)), body = { open: () => table(open, esc, all.length ? 'No open idea in this selection.' : 'No idea yet. The first round is on Thursday 31 December, by 11:00 in Singapore.', true), closed: () => table(closed, esc, 'No closed idea in this selection.'), changes: () => changes(rows, esc), comments: () => comments(all, esc) }[ui.view]();
    const html = `<div class="ideas-tab"><div class="ti-bar">${picks('view', VIEWS.map(([k, l]) => [k, k === 'open' ? `${l} ${open.length}` : k === 'closed' ? `${l} ${closed.length}` : l]), ui.view)}
        ${picks('who', [['fable', 'Fable'], ['neon', 'Neon'], ['', 'Both']], ui.who)}${ui.view === 'comments' ? '' : `${menu('cls', 'Asset class', [['', 'All markets'], ...CLASSES.map((c) => [c, c])], ui.cls)}${ui.view === 'changes' ? menu('since', 'Period', SINCE, ui.since) : menu('sort', 'Order', SORT, ui.sort)}`}</div>
      ${ui.view === 'open' ? `<button type="button" class="ti-stats">${mention(all)} <b>All stats ›</b></button>` : ''}${body}
      ${ui.view === 'comments' ? '' : `<p class="small muted">An idea enters at the live price after it stands on this page, never an earlier one. If its market is shut, for the night, a weekend or a holiday, it enters at the close of the first minute after the open (a future: the first price we get after that minute), and not at all if that price is already past its stop or target. No stop, target or close counts on a day on which the market is shut. An order enters when its level trades. Times are Singapore time. Futures prices reach us 10 to 20 minutes late, so an entry can show up that much later, with its true time. Current is the close of the last full hour of the same contract, or of the underlying for an option, with its time. For S&P 500 and Nasdaq 100 options outside New York hours the level is an estimate from the future, and says so. Target counts when touched (if the market opens beyond it, at the price after the open), stop on an hourly close and booked at that close, so a stopped idea can lose more than 1R. ATR is the average daily range of the last 20 sessions.${seen ? ` Prices to ${when(seen)}.` : ''}</p>`}</div>`;
    if (el.querySelector('.ideas-tab') && el.dataset.ideas === html && !ui.aim) return; // a refresh with nothing new leaves the page alone
    el.innerHTML = html; el.dataset.ideas = html;
    el.querySelectorAll('button[data-set]').forEach((b) => b.addEventListener('click', () => { ui[b.dataset.set] = b.dataset.to; again(); }));
    el.querySelectorAll('select[data-set]').forEach((b) => b.addEventListener('change', () => { ui[b.dataset.set] = b.value; again(); }));
    const why = (k) => { const x = all.find((y) => id(y) === k); if (x) sheet(card(x, esc)); };
    el.querySelectorAll('[data-why]').forEach((b) => b.addEventListener('click', () => why(b.dataset.why)));
    el.querySelector('.ti-stats')?.addEventListener('click', () => sheet(statCard(all)));
    el.querySelectorAll('.ti-past').forEach((x) => { x.open = ui.days.has(x.dataset.day); x.addEventListener('toggle', () => ui.days[x.open ? 'add' : 'delete'](x.dataset.day)); });
    if (ui.aim && !/\d{4}-/.test(ui.aim)) why(ui.aim);
    ui.aim = '';
  }
  async function load(rpc) {
    if (data && Date.now() - dataAt < 2 * 60000) return data;
    const got = await rpc('dash_ideas', {});
    if (!got || !Array.isArray(got.ideas)) throw new Error('nothing stored yet');
    dataAt = Date.now();
    return (data = { rounds: [], ...got });
  }
  async function render(el, deps) {
    const my = ++gen;
    if (!data) el.innerHTML = '<div class="muted">Loading trades…</div>';
    try { await load(deps.rpc); } catch {
      if (!data) { if (my === gen && deps.active()) el.innerHTML = '<div class="muted" role="alert">Trades unavailable. Select the tab again to retry.</div>'; return; }
    }
    if (my === gen && deps.active()) draw(el, deps);
  }
  const said = ({ body: b }) => [b.short, b.changed, b.news, ...(b.positions || []).map((p) => p.say), b.macro, ...(b.watch || []).flatMap((w) => [w.what, w.then]), ...(b.table?.rows || []).flat()].filter(Boolean).join(' ');
  const entries = async (rpc) => { const d = await load(rpc); return [...shown(d.ideas).map((x) => ({ k: id(x), d: x.d, name: title(x), who: WHO[x.model], text: [...Object.values(x.body.why || {}), x.body.wrong].join(' ') })),
    ...(VIEWS.some(([k]) => k === 'comments') ? d.comments || [] : []).map((c) => ({ k: `${c.model}|${c.d}`, d: c.d, name: c.body.title || `Comment of ${day(c.d)}`, who: WHO[c.model], text: said(c) }))]; };
  const aim = (k) => { ui.aim = k; if (k.includes('|')) { ui.view = 'comments'; ui.who = ''; ui.days.add(k.split('|')[1]); } };
  window.MacroDeskIdeas = { render, entries, aim, stats };
})();
