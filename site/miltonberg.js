/* Macro Desk — Milton Berg tab (17 Dec 2026). An independent project tab (owner's ask): a public-data rebuild of
   Milton Berg's MB Edge S&P 500 model — rare conjunctions of extremes in price, volume, breadth and volatility that
   fire near lasting lows, plus the mechanical 8% exit. Not read by the Takeaways or the desk pack. The GitHub job
   miltonberg/build.py publishes derived signals and backtest statistics to the milton-data branch (mb.json); this
   file only reads and draws them. app.js calls MacroDeskMilton.render(el, deps). */
(() => {
  const URL_ = 'https://raw.githubusercontent.com/mayank201181/Claudemacrotrades/milton-data/mb.json';
  let data = null; let dataAt = 0; let gen = 0;
  const fin = (v) => v != null && Number.isFinite(Number(v));
  const pc = (v, nd = 1) => (fin(v) ? `${v > 0 ? '+' : ''}${(v * 100).toFixed(nd)}%` : '—');
  const pcu = (v, nd = 1) => (fin(v) ? `${(v * 100).toFixed(nd)}%` : '—');
  const lvl = (v) => (fin(v) ? Number(v).toLocaleString('en-US', { maximumFractionDigits: 0 }) : '—');
  const tone = (v) => (!fin(v) || v === 0 ? '' : v > 0 ? 'color:var(--pos)' : 'color:var(--neg)');

  // Stale when the last S&P 500 close is older than the previous New York session (weekends allowed for).
  function staleness(asOf) {
    const ny = new Date(new Date().toLocaleString('en-US', { timeZone: 'America/New_York' }));
    const d = new Date(ny); if (ny.getHours() < 18) d.setDate(d.getDate() - 1);
    while ([0, 6].includes(d.getDay())) d.setDate(d.getDate() - 1);
    const p2 = (x) => String(x).padStart(2, '0');
    const due = `${d.getFullYear()}-${p2(d.getMonth() + 1)}-${p2(d.getDate())}`;   // NY calendar date, no UTC shift
    if (!asOf) return 'no data';
    if (asOf >= due) return '';
    const days = Math.round((Date.parse(due) - Date.parse(asOf)) / 86400000);
    return `STALE by ${days} day${days === 1 ? '' : 's'} (last close ${asOf}, due ${due}; US holidays can explain one day)`;
  }

  function curveSvg(c) {
    if (!c || !c.d || c.d.length < 3) return '';
    const W = 680, H = 220, L = 46, R = 12, T = 10, B = 22, n = c.d.length;
    const keys = [['wf', 'Walk-forward replica', 'var(--accent)'], ['is', 'In-sample replica (hindsight)', '#eb6834'], ['bh', 'S&P 500 buy and hold', '#888']];
    const all = keys.flatMap(([k]) => c[k]).filter((v) => v > 0).map(Math.log);
    const lo = Math.min(...all), hi = Math.max(...all), span = hi - lo || 1;
    const X = (i) => L + (i / (n - 1)) * (W - L - R), Y = (v) => T + (1 - (Math.log(v) - lo) / span) * (H - T - B);
    const marks = []; c.d.forEach((d, i) => { if (i && d.slice(0, 4) !== c.d[i - 1].slice(0, 4) && +d.slice(0, 4) % 5 === 0) marks.push([i, d.slice(0, 4)]); });
    const path = (arr) => arr.map((v, i) => `${i ? 'L' : 'M'}${X(i).toFixed(1)},${Y(v).toFixed(1)}`).join(' ');
    return `<svg viewBox="0 0 ${W} ${H}" style="width:100%;max-width:${W}px;height:auto" role="img" aria-label="Growth of 1 since 1980, log scale">
      ${marks.map(([i, m]) => `<line x1="${X(i)}" x2="${X(i)}" y1="${T}" y2="${H - B}" stroke="currentColor" opacity=".08"/><text x="${X(i) + 2}" y="${H - 6}" font-size="10" fill="currentColor" opacity=".6">${m}</text>`).join('')}
      <text x="2" y="${T + 8}" font-size="10" fill="currentColor" opacity=".6">×${Math.exp(hi).toFixed(0)}</text><text x="2" y="${H - B}" font-size="10" fill="currentColor" opacity=".6">×${Math.exp(lo).toFixed(1)}</text>
      ${keys.map(([k, , col], j) => `<path d="${path(c[k])}" fill="none" stroke="${col}" stroke-width="${j ? 1.2 : 1.8}"/>`).join('')}
    </svg><div class="small">${keys.map(([, l, col]) => `<span style="color:${col}">■</span> ${l}`).join(' &nbsp; ')} · growth of 1 from 1 Jan 1980, log scale, month ends</div>`;
  }

  function priceSvg(p, hist, trades) {
    if (!p || !p.d || p.d.length < 3) return '';
    const W = 680, H = 220, L = 46, R = 12, T = 10, B = 22, n = p.d.length;
    const lo = Math.min(...p.c), hi = Math.max(...p.c), span = hi - lo || 1;
    const X = (i) => L + (i / (n - 1)) * (W - L - R), Y = (v) => T + (1 - (v - lo) / span) * (H - T - B);
    const at = new Map(p.d.map((d, i) => [d, i]));
    const path = p.c.map((v, i) => `${i ? 'L' : 'M'}${X(i).toFixed(1)},${Y(v).toFixed(1)}`).join(' ');
    // Shade the replica's invested stretches.
    const bands = (trades || []).map((t) => {
      const a = at.get(t.buy); const b = t.sell ? at.get(t.sell) : n - 1;
      return a != null && b != null ? `<rect x="${X(a)}" y="${T}" width="${Math.max(1, X(b) - X(a))}" height="${H - T - B}" fill="var(--accent)" opacity=".08"/>` : '';
    }).join('');
    const dots = (hist || []).map((h) => { const i = at.get(h.date); return i == null ? '' : `<circle cx="${X(i)}" cy="${Y(p.c[i])}" r="${Math.min(6, 2 + Math.log2(h.models))}" fill="#1baf7a" opacity=".85"><title>${h.date}: ${h.models} model(s)</title></circle>`; }).join('');
    const marks = []; p.d.forEach((d, i) => { if (i && d.slice(0, 4) !== p.d[i - 1].slice(0, 4)) marks.push([i, d.slice(0, 4)]); });
    return `<svg viewBox="0 0 ${W} ${H}" style="width:100%;max-width:${W}px;height:auto" role="img" aria-label="S&P 500 with replica signals">
      ${bands}${marks.map(([i, m]) => `<line x1="${X(i)}" x2="${X(i)}" y1="${T}" y2="${H - B}" stroke="currentColor" opacity=".08"/><text x="${X(i) + 2}" y="${H - 6}" font-size="10" fill="currentColor" opacity=".6">${m}</text>`).join('')}
      <text x="2" y="${T + 8}" font-size="10" fill="currentColor" opacity=".6">${lvl(hi)}</text><text x="2" y="${H - B}" font-size="10" fill="currentColor" opacity=".6">${lvl(lo)}</text>
      <path d="${path}" fill="none" stroke="currentColor" stroke-width="1.2"/>${dots}
    </svg><div class="small"><span style="color:#1baf7a">●</span> walk-forward buy signal (size = number of models) · shaded = replica invested · S&P 500 daily close since 2018</div>`;
  }

  function draw(el, deps) {
    const { esc } = deps; const d = data; const s = d.state;
    const stale = staleness(s.date);
    const head = `<div class="card" style="border-left:4px solid ${s.replica === 'LONG' ? 'var(--pos)' : 'var(--neg)'}">
      ${stale ? `<div style="color:var(--warn);font-weight:700">${esc(stale)}</div>` : ''}
      <div style="font-size:1.1em"><b>Replica position: ${esc(s.replica)}</b> since ${esc(s.replica_since)}${s.replica === 'LONG' && fin(s.replica_stop) ? ` · exit on a close below <b>${lvl(s.replica_stop)}</b> (8% under the high since entry)` : ''}</div>
      <div>S&P 500 ${lvl(s.spx)} on ${esc(s.date)} · <span style="${tone(s.dd_ath)}">${pc(s.dd_ath)}</span> from the ${lvl(s.ath)} high of ${esc(s.ath_date)} (8% line ${lvl(s.rule_level)})
      · 60-day low ${lvl(s.low60)} on ${esc(s.low60_date)}, ${s.days_since_low} session(s) ago, <span style="${tone(s.from_low)}">${pc(s.from_low)}</span> off it</div>
      <div class="small muted">Independent project: not read by the Takeaways. Built ${esc(d.generated)} from public data; NYSE breadth runs 1965 to Feb 2020 (Unicorn) and again from ${esc(s.breadth_live_from || '—')} (WSJ diary), so breadth models are silent in the gap.</div></div>`;


    const th = d.thrust;
    const thT = !th ? '' : `<h3>Is a sharp rebound off a 10%+ low a sign the low is not final? (Report 035 check)</h3>
      <div class="small">Milton Berg (Report 035, 18 Dec 2026) read the 15-17 Dec rebound as short of a buy signal: a handful of precedents for an 11% decline
      that held two days with a big day-2 gain went on to lower lows. Tested here on every S&P 500 decline since 1928. Outcomes from the day-2 close, price only;
      "low broken" = a close below the reaction low within 250 sessions. 1928-1949 is a holdout the rule was never fitted on.</div>
      ${th.latest ? `<div class="card"><b>Latest:</b> ${th.latest.kind === 'retest' ? `retest of the ${esc(th.latest.prior_low_date)} low (${lvl(th.latest.prior_low)})` : 'first 10%+ low of the decline'}
        · low ${lvl(th.latest.low)} on ${esc(th.latest.low_date)} (<span style="${tone(th.latest.dd)}">${pc(th.latest.dd)}</span> from the 250-session high)
        · day 2 ${esc(th.latest.day2)}, <span style="${tone(th.latest.g2)}">${pc(th.latest.g2)}</span> off the low · ${pc(th.latest.since)} since</div>` : ''}
      ${(th.tables || []).map((t) => `<div class="small" style="margin-top:6px"><b>${esc(t.kind)}</b> · ${esc(t.period)}</div>
        <table class="grid"><thead><tr><th>Set</th><th class="num">n</th><th class="num">60 sessions, median</th><th class="num">250 sessions, median</th><th class="num">% up after 250</th><th class="num">Worst close in 250, median</th><th class="num">Low broken</th></tr></thead><tbody>
        ${t.rows.map((r) => `<tr><td>${esc(r.set)}</td><td class="num">${r.n}</td><td class="num" style="${tone(r.f60)}">${pc(r.f60)}</td><td class="num" style="${tone(r.f250)}">${pc(r.f250)}</td><td class="num">${pcu(r.hit250, 0)}</td><td class="num" style="color:var(--neg)">${pc(r.worst)}</td><td class="num">${pcu(r.broken, 0)}</td></tr>`).join('')}
        </tbody></table>`).join('')}
      ${(th.ladder || []).length ? `<div class="small" style="margin-top:6px"><b>Does waiting for the lower low pay?</b> First 10%+ low: buy at the day-2 close, or rest an order 5% lower (bought at session 120 if never filled), both held 250 sessions.</div>
        <table class="grid"><thead><tr><th>Period</th><th class="num">n</th><th class="num">Buy at day 2: median / mean</th><th class="num">Wait 5% lower: median / mean</th><th class="num">Order filled</th></tr></thead><tbody>
        ${th.ladder.map((r) => `<tr><td>${esc(r.period)}</td><td class="num">${r.n}</td><td class="num">${pc(r.now)} / ${pc(r.now_mean)}</td><td class="num">${pc(r.wait5)} / ${pc(r.wait5_mean)}</td><td class="num">${pcu(r.fill, 0)}</td></tr>`).join('')}
        </tbody></table>` : ''}
      <div class="small muted">Reading: almost every first 10%+ low is broken later, with or without a sharp rebound, yet the S&P 500 is usually higher a year on.
      "Not the final low" is the base rate, not a sell signal; the size of the day-2 rebound does not separate outcomes consistently across the two samples.</div>`;

    const bt = d.backtest || [];
    const btT = `<h3>Does it work? Backtest since ${d.library.wf_start}</h3>
      <div class="small">The rebuild reproduces Milton Berg's published record only with hindsight. Chosen year by year with what was known at the time, it trails buy and hold.</div>
      <table class="grid"><thead><tr><th>Version</th><th class="num">CAGR</th><th class="num">Max drawdown</th><th class="num">Trades</th><th class="num">Winners</th><th class="num">Time invested</th><th>How the models were chosen</th></tr></thead><tbody>
      ${bt.map((r, i) => `<tr${i === 0 ? ' style="font-weight:700"' : ''}><td>${esc(r.name)}</td><td class="num">${pcu(r.cagr, 2)}</td><td class="num" style="color:var(--neg)">${pc(r.maxdd)}</td><td class="num">${r.trades || '—'}</td><td class="num">${r.trades ? `${r.wins} (${Math.round(100 * r.wins / r.trades)}%)` : '—'}</td><td class="num">${pcu(r.invested, 0)}</td><td class="small">${esc(r.note)}</td></tr>`).join('')}
      </tbody></table>${curveSvg(d.curves)}`;

    const st = d.study || [];
    const stT = `<h3>Signal days vs any day in the same drawdown (walk-forward, ${d.library.wf_start} on)</h3>
      <table class="grid"><thead><tr><th class="num">Horizon</th><th class="num">Signals: median S&P 500 return</th><th class="num">Signals: % up</th><th class="num">Any day 7%+ off the 60-day high: median</th><th class="num">% up</th></tr></thead><tbody>
      ${st.map((r) => `<tr><td class="num">${r.h} days</td><td class="num" style="${tone(r.sig_med - r.base_med)}">${pc(r.sig_med)} (n=${r.sig_n})</td><td class="num">${pcu(r.sig_hit, 0)}</td><td class="num">${pc(r.base_med)}</td><td class="num">${pcu(r.base_hit, 0)}</td></tr>`).join('')}
      </tbody></table><div class="small muted">Green or red = signal median above or below the drawdown-day median. No edge means the signals pick dips no better than buying any dip.</div>`;

    const today = d.today || [];
    const tdT = `<h3>Extremes in effect (last five sessions)</h3>
      ${today.length ? `<table class="grid"><thead><tr><th>Reading</th><th class="num">Sessions ago</th><th class="num">How rare (share of days since 1957)</th></tr></thead><tbody>
      ${today.map((t) => `<tr><td>${esc(t.label)}</td><td class="num">${t.days_ago}</td><td class="num">${pcu(t.freq, 2)}</td></tr>`).join('')}</tbody></table>` : '<div class="muted">No readings rarer than 3% of days.</div>'}`;

    const rec = d.recent || [];
    const rcT = `<h3>Models firing in the last 30 sessions</h3>
      ${rec.length ? rec.slice().reverse().map((r) => `<div class="card"><b>${esc(r.date)}</b> · ${r.live_models} model(s) from today's library · ${r.wf_models} from the walk-forward library in use that day
        ${(r.examples || []).map((m) => `<div style="margin-top:6px"><div>${m.parts.map(esc).join(' <b>and</b> ')}</div>
          <div class="small">Precedents: ${m.precedents.map((p) => `${esc(p.date)} (next year max ${pc(p.max_gain)}, worst ${pc(p.max_dd)}, trade ${pc(p.R)})`).join('; ') || 'none'}</div></div>`).join('')}</div>`).join('') : '<div class="muted">None.</div>'}`;

    const tr = d.trades || [];
    const trT = `<h3>Replica trades (walk-forward, latest last)</h3>
      <table class="grid"><thead><tr><th>Bought (close)</th><th>Sold (close)</th><th class="num">S&P 500 change</th></tr></thead><tbody>
      ${tr.slice(-12).map((t) => `<tr><td>${esc(t.buy)}</td><td>${esc(t.sell || 'open')}</td><td class="num" style="${tone(t.ret)}">${pc(t.ret)}</td></tr>`).join('')}</tbody></table>`;

    const how = `<details><summary><b>How this is built</b></summary><div class="small">
      <p>Milton Berg's method, from his MB Edge reports: day-to-day moves are random, but at lasting lows many independent measures hit
      rare extremes together. Each of his roughly 2,000 models is a conjunction of two to four such extremes (for example "NASDAQ 5-day
      volume at a 200-day high and NASDAQ down 7% in 3 days and VXN up 10% two days running") that in the past fired only near lows.
      The exit is mechanical: the first close 8% or more below the highest close since entry, unless a model fires that day.</p>
      <p>Here: ${d.library.components} public components on the S&P 500, NASDAQ, NASDAQ 100, Russell 2000, SOX, NYSE breadth, VIX and VXN
      (rate-of-change extremes, declines that held their low, up/down streaks, volume highs, closes at the day's extreme, breadth thrusts,
      volatility spikes, and five-day-lagged versions); ${Number(d.library.combos).toLocaleString('en-US')} rare two- and three-way
      conjunctions mined on days 7% or more below the 60-day high since ${esc(d.library.data_start)}. A conjunction becomes a model when
      at least three past signals each made 5% or more under the 8% exit rule, with a median of 10% or more.
      Today's library: ${d.library.live_models} models. Walk-forward: models are re-chosen each 1 January using only trades already closed.</p>
      <p>Returns are price only (no dividends) for every line, with 3-month T-bills while out. Signals act at the signal day's close.</p></div></details>`;

    el.innerHTML = `<div class="mb-tab">${head}${priceSvg(d.price, d.history, tr)}${thT}${btT}${stT}${tdT}${rcT}${trT}${how}</div>`;
  }

  async function render(el, deps) {
    const my = ++gen;
    if (!data || Date.now() - dataAt > 10 * 60000) {
      el.innerHTML = '<div class="muted">Loading the Milton Berg model…</div>';
      try {
        const r = await (window.MacroDeskRead || fetch)(`${URL_}?t=${Math.floor(Date.now() / 600000)}`, { cache: 'no-store' });
        if (!r.ok) throw new Error(`HTTP ${r.status}`);
        data = await r.json(); dataAt = Date.now();
      } catch (e) {
        if (my === gen && deps.active()) el.innerHTML = `<div class="muted" role="alert">Milton Berg data unavailable. Select the tab again to retry.</div>`;
        return;
      }
    }
    if (my !== gen || !deps.active()) return;
    draw(el, deps);
  }
  window.MacroDeskMilton = { render, staleness };
})();
