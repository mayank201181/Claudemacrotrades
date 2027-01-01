/* Macro Desk — Seasonality tab (15 Dec 2026, owner's ask from screenshots of a Bloomberg seasonality dashboard).
   Data: seasonality/build.py runs inside the History job over every History series and the Seasonality workflow
   publishes derived statistics (per-year window moves, month and ISO-week moves, analog dates, a 1-year
   walk-forward check) to the public seasonality-data branch. No price levels. This file only reads and draws.
   Views: Attention signals (opens first; local entries, agreement across lookbacks), Attention (seasonal windows open now or opening soon, from the whole-year screen), Commentary (the seasonal lines each day's Takeaways edition printed, any past day), Briefing (entries at the latest close), Upcoming (entries over the next 10 weekdays), Multi-table (month and
   week heatmaps), Alignment (month + week agree), Analogs (path shape matches), Stories (whole-year screen + researched reasons), Deep dive (one instrument).
   Honesty columns the screenshots do not have: "Luck" = chance a coin flip gives at least this hit rate in either
   direction, and the expected count of signals by luck alone at the chosen filter. app.js calls
   MacroDeskSeasonality.render(el, deps). */
(() => {
  const BASE = 'https://raw.githubusercontent.com/mayank201181/Claudemacrotrades/seasonality-data/';
  let gen = 0, stop = () => {}, wanted = null;
  const st = { view: 'signals', group: 'FX', h: 5, lb: 3, hit: 100, med: 0.2, next: 10, metric: 'med', clb: 3,
    period: 'mw', month: null, week: null, path: 42, dist: 0.2, sid: '', dh: 5, sort: null, fs: 0.5, sv: 'all', soon: 0, ahead: 14 };
  const VIEWS = [['signals', 'Attention signals'], ['attention', 'Attention'], ['commentary', 'Commentary'], ['briefing', 'Briefing'], ['upcoming', 'Upcoming'], ['multi', 'Multi-table'], ['align', 'Alignment'],
    ['analogs', 'Analogs'], ['stories', 'Stories'], ['deep', 'Deep dive']];
  // Reasons behind strong seasonals: Gemini web research, verified by Claude before it lands on this branch.
  const STORIES = 'https://raw.githubusercontent.com/mayank201181/Claudemacrotrades/seasonality-stories/stories.json';
  const MON = 'Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec'.split(' ');

  // Keep the cache local to one edition. Never date a later file with an old header.
  function edition() {
    const cache = new Map();
    const build = Date.now();
    return (name, meta) => {
      if (!cache.has(name)) {
        const hash = meta?.sha256?.[name];
        const req = (window.MacroDeskRead || fetch)(BASE + name + '?t=' + (hash || build), { credentials: 'omit', cache: 'no-cache' })
          .then(async r => {
            if (!r.ok) throw new Error(name + ' HTTP ' + r.status);
            if (!meta?.sha256) return r.json(); // transition from editions before file hashes
            const bytes = await r.arrayBuffer();
            const digest = new Uint8Array(await crypto.subtle.digest('SHA-256', bytes));
            if (Array.from(digest, b => b.toString(16).padStart(2, '0')).join('') !== hash)
              throw new Error('Seasonality edition changed. Refresh to reload all views.');
            return JSON.parse(new TextDecoder().decode(bytes));
          }).catch(e => { cache.delete(name); throw e; });
        cache.set(name, req);
      }
      return cache.get(name);
    };
  }
  const slug = (s) => s.toLowerCase().replace(/[^a-z0-9]+/g, '_').replace(/^_|_$/g, '');

  // ---- numbers -------------------------------------------------------------------------------------------
  const fin = (v) => v != null && Number.isFinite(v);
  const unitTxt = (u) => (u === '%' ? '%' : ' ' + u);
  const fmt = (v, s, nd) => {
    if (!fin(v)) return '—';
    const x = v / s.scale; const d = nd ?? (s.unit === 'bp' ? 1 : 2);
    return (x > 0 ? '+' : '') + x.toFixed(d) + unitTxt(s.unit);
  };
  const thr = (s, med) => (s.unit === 'bp' ? med * 10 : med) * s.scale; // in stored units
  function stats(vals) {
    const v = vals.filter(fin); const n = v.length;
    if (!n) return null;
    const o = [...v].sort((a, b) => a - b);
    const med = n % 2 ? o[(n - 1) / 2] : (o[n / 2 - 1] + o[n / 2]) / 2;
    const sign = Math.sign(med);
    const hit = sign ? v.filter((x) => Math.sign(x) === sign).length : 0;
    const up = v.filter((x) => x > 0).length;
    let maxI = 0, minI = 0; vals.forEach((x, i) => { if (fin(x)) { if (!fin(vals[maxI]) || x > vals[maxI]) maxI = i; if (!fin(vals[minI]) || x < vals[minI]) minI = i; } });
    return { n, med, avg: v.reduce((a, b) => a + b, 0) / n, hit, up, sign, rate: sign ? hit / n : 0, max: vals[maxI], maxI, min: vals[minI], minI };
  }
  const C = (n, k) => { let r = 1; for (let i = 1; i <= k; i++) r = (r * (n - k + i)) / i; return r; };
  // Chance a fair coin gives a hit rate >= k/n in either direction.
  function luck(k, n) {
    if (!n || 2 * k <= n) return 1; // ties or a flat median cannot imply an extreme sign count
    const kk = Math.max(k, n - k); let p = 0;
    for (let i = kk; i <= n; i++) p += C(n, i);
    p /= 2 ** n;
    return Math.min(1, 2 * p - (2 * kk === n ? C(n, kk) / 2 ** n : 0));
  }
  function passLuck(n, hitPct) { // chance a coin passes the hit filter (either side) with n years
    const k = Math.ceil((hitPct / 100) * n - 1e-9);
    return k <= n / 2 ? 1 : luck(k, n);
  }
  const pctTxt = (p) => (p >= 0.995 ? '≈1' : p < 0.001 ? '<0.1%' : (p * 100).toFixed(p < 0.1 ? 1 : 0) + '%');
  const arrow = (sign) => (sign > 0 ? '<span class="pos">▲</span>' : sign < 0 ? '<span class="neg">▼</span>' : '');
  const hitCell = (x, strong) => (x ? `<b${strong ? '' : ' class="muted"'}>${Math.round(x.rate * 100)}%</b> <span class="small muted">${x.hit}/${x.n}</span> ${arrow(x.sign)}` : '<span class="muted">—</span>');
  // Tested odds under a ten-year count (odds.js): how often the next year went the same way, and what is normal.
  const nextTime = (hit, n) => { const o = window.MacroDeskOdds?.season(hit, n); return o ? `<div class="small muted" title="${o.title}">next time ${o.rate.toFixed(0)}%<br>normal ${o.base.toFixed(0)}%</div>` : ''; };
  const oddsNote = (any = true) => (any && window.MacroDeskOdds?.season(9, 10) ? '<p class="note"><b>Next time</b>, under ten-year counts of 7 or more: how often the following year really went the same way in our test of past windows. <b>Normal</b>: how often any window of the same markets went that way. A small gap means the count says little.</p>' : '');
  // Rows whose own last close is older than the latest History close: say so on the row (AGENTS.md timeliness).
  const behindDays = (s, meta) => Math.round((Date.parse(meta.asof) - Date.parse(s.last)) / 86400000);
  const behind = (s, meta, esc) => {
    const stamp = s.last < meta.asof ? `<span class="pill missed">${behindDays(s, meta)}d behind · last ${esc(s.last)}</span>`
      : `<span class="small muted">${esc(s.last)}</span>`;
    return ' ' + stamp + (s.status === 'mismatch' ? ' <span class="pill missed">source mismatch</span>' : '');
  };
  const tone = (v) => (v > 0 ? 'pos' : v < 0 ? 'neg' : '');

  // ---- shared -----------------------------------------------------------------------------------------------
  const seg = (id, opts, cur, lab) => `<label class="ss-f"><span>${lab}</span><div class="seg" data-k="${id}">${opts.map(([v, l]) => `<button data-v="${v}" class="${String(v) === String(cur) ? 'active' : ''}">${l}</button>`).join('')}</div></label>`;
  const STYLE = `<style>
    .ss .ss-views{display:flex;flex-wrap:wrap;gap:6px;margin:6px 0 10px}
    .ss .ss-views button{font:inherit;font-size:13px;padding:4px 11px;border-radius:8px;border:1px solid var(--line);background:var(--panel);color:var(--ink);cursor:pointer}
    .ss .ss-views button.active{background:var(--ink);color:var(--panel);font-weight:600}
    .ss .ss-bar{display:flex;flex-wrap:wrap;gap:10px 14px;align-items:flex-end;margin:4px 0 8px}
    .ss .ss-f{display:flex;flex-direction:column;gap:3px;font-size:11px;color:var(--muted);text-transform:uppercase;letter-spacing:.03em}
    .ss .ss-f .seg button{font-size:12px;text-transform:none;letter-spacing:0}
    .ss .ss-f{max-width:100%}
    .ss .ss-f .seg{display:flex;flex-wrap:wrap}
    .ss table.grid td.num,.ss table.grid th.num{text-align:right;white-space:nowrap}
    .ss .ss-id{cursor:pointer;color:var(--accent);font-weight:600;text-decoration:underline dotted}
    .ss .ss-heat td{font-size:11.5px;text-align:right;white-space:nowrap;padding:2px 5px}
    .ss .ss-heat th{font-size:11px;padding:3px 5px}
    .ss .ss-heat td.cur,.ss .ss-heat th.cur{outline:2px solid var(--accent);outline-offset:-2px}
    .ss .ss-faded{opacity:.45}
    .ss .ss-lead{font-size:13px;margin:6px 0 8px;padding:8px 10px;border-left:3px solid var(--accent);background:var(--accent-soft);border-radius:6px}
    .ss .ss-breadth,.ss .ss-drawer{font-size:13px;line-height:1.5;margin:6px 0 10px}
    .ss .ss-breadth summary,.ss .ss-drawer summary{cursor:pointer;color:var(--accent)}
    .ss .ss-drawer{position:sticky;left:8px;width:min(710px,80vw);white-space:normal;overflow-wrap:anywhere}
    .ss .ss-blocks{display:grid;gap:8px;grid-template-columns:repeat(auto-fit,minmax(160px,1fr));margin:8px 0}
    .ss .ss-blocks>div{border:1px solid var(--line);padding:6px 10px;border-radius:6px}
    .ss .ss-drawer .ss-month{border-top:1px solid var(--line);margin-top:9px;padding-top:8px}
    .ss .ss-pairs{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,295px),1fr));gap:10px;padding:0;list-style:none}
    .ss .ss-pairs li{border-top:1px solid var(--line);padding:6px 0;font-variant-numeric:tabular-nums}
    .ss [data-compare]{display:block;font-size:12px;margin-top:5px;padding:4px 7px;white-space:nowrap}
    .ss .ss-two{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(380px,100%),1fr));gap:12px}
    .ss select,.ss input{font:inherit;font-size:13px;padding:3px 6px;border:1px solid var(--line);border-radius:6px;background:var(--panel);color:var(--ink)}
    .ss .ss-signals select{max-width:min(100%,320px)}
    @media (max-width: 640px){
      .ss .ss-signals .ss-bar{gap:6px 10px}
      .ss .ss-signals .seg button{padding-inline:7px}
      .ss .ss-signals .ss-holds{column-gap:5px}
    }
    .ss .ss-holds{display:flex;flex-wrap:wrap;gap:4px 8px;padding:4px 0}
    .ss .ss-holds label{display:flex;align-items:center;gap:3px;cursor:pointer;color:var(--ink);font-size:13px;text-transform:none}
    .ss .ss-holds input{margin:0;accent-color:var(--accent)}
    .ss .ss-signals button.ss-id{background:none;border:none;font-size:13px;padding:0}
    .ss .ss-signals tr.click td{white-space:nowrap}
    .ss .ss-signals tr.click td.ss-why{white-space:normal;overflow-wrap:anywhere;min-width:130px;max-width:460px}
    .ss .ss-signals tr[data-signal] td,.ss .ss-signals thead th{padding:4px 8px}
    .ss .ss-name{display:block;max-width:130px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
    .ss .ss-qualified{background:var(--accent-soft)}
    .ss .ss-years{display:grid;grid-template-columns:repeat(auto-fit,minmax(115px,1fr));gap:4px;margin:8px 0;font-variant-numeric:tabular-nums}
  </style>`;

  // Same global FX calendar as scripts/freshness.py. Give the NY 17:00 close three hours.
  const session = d => d.getUTCDay() % 6 && !['01-01', '12-25'].includes(d.toISOString().slice(5, 10));
  function dueClose(now) {
    const ny = Object.fromEntries(new Intl.DateTimeFormat('en-US', { timeZone: 'America/New_York',
      year: 'numeric', month: 'numeric', day: 'numeric', hour: 'numeric', hourCycle: 'h23' })
      .formatToParts(now).map(({ type, value }) => [type, Number(value)]));
    const due = new Date(Date.UTC(ny.year, ny.month - 1, ny.day - Number(ny.hour < 20)));
    while (!session(due)) due.setUTCDate(due.getUTCDate() - 1);
    return due;
  }
  function head(meta, esc) {
    const built = new Date(meta.generated).toLocaleString('en-GB', { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit', timeZone: 'Asia/Singapore' });
    const due = dueClose(new Date());
    const dueIso = due.toISOString().slice(0, 10);
    let missed = 0; for (const d = new Date(meta.asof + 'T00:00:00Z'); d < due;) { d.setUTCDate(d.getUTCDate() + 1); if (session(d)) missed++; }
    const late = meta.asof < dueIso;
    const stale = meta.series.filter((s) => s.last < meta.asof).length;
    const cov = meta.coverage || {};
    const missing = (meta.month_end_unsupported || []).map(x => esc(x.calendar) + ' ' + esc(x.year));
    return `<div class="toolbar" style="margin:0 0 4px"><span class="small">Closes through <b>${esc(meta.asof)}</b> (History database, FX at the 17:00 New York close) · built ${esc(built)} SGT ·
      ${meta.series.length} instruments with 3+ years${cov.short ? ` · <details style="display:inline"><summary style="display:inline;cursor:pointer">${cov.short} below the 3Y + 7d / 500-row minimum</summary><span class="small muted">${(meta.short || []).map(([id, first]) => `${esc(id)} (from ${esc(first)})`).join(', ')}</span></details>` : ''}${cov.error ? ` · ${cov.error} failed` : ''}${stale ? ` · ${stale} behind the latest close` : ''}</span>
      ${late ? `<span class="pill missed">STALE by ${missed} session${missed > 1 ? 's' : ''}: last close ${esc(meta.asof)}, due ${esc(dueIso)}</span>` : ''}
      ${missing.length ? `<span class="warn" role="status">Month-end alignment unavailable · ${missing.join(', ')} · unsupported calendar year</span>` : ''}
      <button class="ghost small" data-ss-refresh>Refresh</button></div>`;
  }

  // ---- Briefing + Upcoming -------------------------------------------------------------------------------------
  const hIdx = (meta, h) => meta.horizons.indexOf(h);
  function rowStats(r, k, hi, lb) { return stats(r[k][hi].slice(0, lb)); }
  function passes(s, x, lb, filter = st) {
    return x && x.n >= lb && x.sign && x.rate * 100 >= filter.hit - 1e-9 && Math.abs(x.med) >= thr(s, filter.med);
  }
  // One sign per actual entry-close year, shared by every instrument and tested
  // date. Reversing all signs leaves two-sided selection and date ties intact.
  function signMasks(years) {
    const pairs = 2 ** (years - 1);
    if (pairs <= 1024) return Array.from({length:pairs}, (_, i) => i);
    let seed = 20261217;
    const sample = new Set();
    while (sample.size < 512) {
      seed ^= seed << 13;
      seed ^= seed >>> 17;
      seed ^= seed << 5;
      sample.add((seed >>> 0) >>> (33 - years));
    }
    return [...sample];
  }
  // Generate in descending order of magnitude once. For a strict majority
  // both central observations have its sign, so we need only that side's
  // middle order statistics. A tie cannot pass any offered hit threshold.
  function signedMedian(window, signs, filter) {
    const {lb, hit} = filter;
    const need = Math.ceil(lb * hit / 100 - 1e-9);
    const pos = (window.positive ^ signs) & window.nonzero;
    let n = 0;
    for (let bits = pos; bits; bits &= bits - 1) n++;
    const negative = window.size - n;
    const count = Math.max(n, negative);
    if (count < need || 2 * count <= lb) return null;
    const sign = n > negative ? 1 : -1;
    const mask = sign === 1 ? pos : window.nonzero ^ pos;
    const middle = Math.floor(lb / 2);
    let seen = 0, last = 0;
    for (const [bit, magnitude] of window.ordered) {
      if (!(bit & mask)) continue;
      if (seen++ === middle) {
        const med = sign * (lb % 2 ? magnitude : (last + magnitude) / 2);
        return {n:lb, sign, med, rate:count/lb};
      }
      last = magnitude;
    }
    return null;
  }
  function breadth(meta, ups, K, filter) {
    const {lb, group, h} = filter, hi = hIdx(meta, h);
    const dates = meta.entries.slice(0, K);
    const years = dates.map(day => Number(day.slice(0, 4)));
    const latest = Math.max(...years);
    if (![3,5,10,20].includes(lb) || !Number.isInteger(latest) || latest - Math.min(...years) > 1 || hi < 0) return null;
    const markets = [];
    let used = 0;
    for (const s of meta.series) {
      if (group !== 'All' && s.group !== group) continue;
      const windows = [];
      for (let k = 0; k < dates.length; k++) {
        const vals = ups[s.id]?.[k]?.[hi]?.slice(0, lb);
        if (vals?.length !== lb || !vals.every(fin)) continue;
        const rolled = /-01-0[1-6]$/.test(dates[k]) ? s.year_rolls?.[k] : 0;
        if (!Number.isInteger(rolled) || rolled < 0 || rolled >= 2**20) return null;
        const shift = latest-years[k], rolls = rolled << shift;
        let positive = 0, nonzero = 0;
        const ordered = [];
        vals.forEach((v, i) => {
          const bit = 1 << (shift + i);
          used |= rolls & bit ? bit << 1 : bit;
          if (v === 0) return;
          if (v > 0) positive |= bit;
          nonzero |= bit;
          ordered.push([bit, Math.abs(v)]);
        });
        ordered.sort((a,b) => b[1] - a[1]);
        windows.push({k, ordered, positive, nonzero, rolls, size:ordered.length});
      }
      if (windows.length) markets.push({s, windows});
    }
    if (!markets.length) return null;
    const select = signs => {
      let n = 0;
      for (const {s, windows} of markets) {
        let best = null;
        for (const win of windows) {
          // Keep both observations when adjacent slots share the same year.
          const local = (signs & ~win.rolls) | ((signs >>> 1) & win.rolls);
          const x = signedMedian(win, local, filter);
          if (passes(s, x, lb, filter) && (!best || Math.abs(x.med) > Math.abs(best.med))) best = x;
        }
        if (best) n++;
      }
      return n;
    };
    const offsets = Array.from({length:lb+2},(_,i)=>i).filter(i=>used & (1<<i));
    const span = offsets.length, last = latest-1-offsets[0], first = latest-1-offsets.at(-1);
    const masks = signMasks(span).map(mask=>offsets.reduce((m,j,i)=>m | (((mask>>>i)&1)<<j),0));
    const counts = masks.map(select).sort((a,b) => a-b);
    const older = markets.filter(({s}) => s.last !== meta.asof || s.status !== 'ok' || s.stale).length;
    return {observed:select(0), counts, eligible:markets.length, older, span, first, last};
  }
  const breadthCache = new WeakMap();
  function breadthPanel(meta, ups, K, observed, esc) {
    const key = [st.group, st.h, st.lb, st.hit, st.med, K].join('|');
    if (!breadthCache.has(ups)) breadthCache.set(ups, new Map());
    const cache = breadthCache.get(ups);
    if (!cache.has(key)) cache.set(key, breadth(meta, ups, K, st));
    const b = cache.get(key);
    if (!b || b.observed !== observed) return '<div class="note">No comparable sign distribution available.</div>';
    const {counts, eligible, older, span, first, last} = b;
    const exact = counts.length === 2 ** (span-1);
    const q = p => counts[Math.ceil(counts.length*p)-1];
    const intro = exact ? 'All' : 'Sampled with seed 20261217,';
    return `<details class="ss-breadth">
      <summary>${esc(meta.asof)} · <b>${observed}/${eligible}</b> names vs annual sign flips · median <b>${stats(counts).med}</b>, range ${counts[0]}–${q(1)}</summary>
      <div>10th–90th percentiles ${q(.1)}–${q(.9)} names. ${intro} ${counts.length*2} sign patterns (${counts.length} reversal pairs, ${new Set(counts).size} distinct counts).
      One sign flip per entry-close year (${first}–${last}) across dependent markets and ${K} date${K===1?'':'s'}, after local holiday rolls.
      Assumes annual sign symmetry. The same hit and size filters apply, zeros count against both signs, and one date per name survives by largest absolute median, earliest on ties.
      ${older} eligible names have an older or unconfirmed input. Descriptive only.</div></details>`;
  }
  // Slice before removing missing observations. A short block must never
  // borrow years from an older one. A zero is observed but confirms neither sign.
  function disjoint(values, year, lb) {
    const blocks = [[0,5],[5,10],[10,20]].map(([a,b]) => {
      const vals = values.slice(a,b).filter(fin);
      return {from:year-b, to:year-1-a, label:(a+1)+'–'+b, vals, loss:b-a-vals.length, x:stats(vals)};
    });
    const sign = blocks[0].x?.sign;
    for (const block of blocks) block.same = sign ? block.vals.filter(v=>v*sign>0).length : null;
    const current = values.slice(0,lb);
    const base = stats(current);
    if (!base || base.n !== lb) return {blocks};
    const omitted = current.map((_,i) => {
      const med = stats(current.filter((_,j)=>j!==i)).med;
      return {year:year-i-1, med, change:med-base.med};
    });
    const extreme = omitted.reduce((a,b) => Math.abs(a.change) >= Math.abs(b.change) ? a : b);
    const range = stats(omitted.map(x=>x.med));
    return {blocks, base, extreme, range};
  }
  function samples(s, values, entry, lb, esc) {
    const {blocks, base, extreme, range} = disjoint(values, Number(entry.slice(0,4)), lb);
    const move = m => esc(fmt(m, s, (s.unit === 'bp' ? 1 : 2) + Number(!Number.isInteger(m))));
    const parts = blocks.map(b => `<div>Years ${b.label} · ${b.from}–${b.to}
      <br><b>${b.x ? move(b.x.med) : '—'}</b> median
      <br>${b.same == null || !b.vals.length ? 'No sign comparison' : b.same+'/'+b.vals.length+(b===blocks[0]?' share median sign':' match years 1–5')}
      <br><span class="muted">${b.vals.length} usable · ${b.loss} missing</span></div>`);
    return `<div class="ss-blocks">${parts.join('')}</div>
      ${!base ? 'Incomplete selected lookback.' : `${lb}Y median <b>${move(base.med)}</b> · omit one year at a time
      <b>${move(range.min)} to ${move(range.max)}</b>.
      ${extreme.change ? `Largest shift ${move(extreme.change)} without ${extreme.year}.` : 'The median never changes.'}
      ${range.min <= 0 && range.max >= 0 ? 'Includes a flat median or a switch in sign.' : ''}`}
      <p class="note">Windows end ${st.h} local sessions after each historical entry. Each block is compared with the median sign in years 1–5. Flat years count in the denominator only. Agree uses nested lookbacks.</p>`;
  }
  const compareButton = (s,k,esc) => `<button type="button" class="ghost" aria-label="Compare years for ${esc(s.id)}" data-compare="${esc(s.id)}" data-entry="${k}" aria-expanded="false">Compare years</button>`;
  function monthEnd(d, s, meta, k, hi, values, lb, esc) {
    const data = d.month_end;
    if (!data || data.unavailable) return esc(data?.unavailable || 'No month-end comparison in this edition.');
    const row = data.entries?.[k];
    if (row?.unsupported) return esc(data.calendar) + ' · schedule unavailable for ' + esc(String(row.entry || meta.entries[k]).slice(0, 4)) + '.';
    if (!row) return 'No scheduled close yet in the target month.';
    const entry = meta.entries[k];
    if (row.entry !== entry || d.asof !== meta.asof || d.id !== s.id ||
        s.scale !== d.scale || s.unit !== d.unit) return 'Inconsistent month-end inputs. Comparison withheld.';
    const move = m => esc(fmt(m, s, (s.unit === 'bp' ? 1 : 2) + Number(!Number.isInteger(m))));
    const sessions = n => Number.isInteger(n) && n>=0 && n<31 ? n+' session'+(n===1?'':'s') : 'Unknown offset';
    const common = [];
    const list = row.years.slice(0,lb).map((y,i) => {
      if (y.unsupported) return `<li>${esc(y.target)} · schedule unavailable</li>`;
      const a = y.original?.ends[hi], b = y.aligned?.ends[hi];
      const dates = leg => `${esc(leg.start)} → ${esc(leg.ends[hi][0])}`;
      const valid = (leg, end) => end && Number.isInteger(end[1]) && end[0] > leg.start && end[0] <= meta.asof;
      if (!valid(y.original,a) || !valid(y.aligned,b) || a[1] !== values[i])
        return `<li>${esc(y.target)} · no complete pair</li>`;
      const days = (Date.parse(y.aligned.start)-Date.parse(y.original.start))/86400000;
      common.push([a[1],b[1]]);
      return `<li><b>${esc(y.target)}</b> · shifted ${days>0?'+':''}${days} calendar day${Math.abs(days)===1?'':'s'}
        <br>Original · ${sessions(y.left)} left · ${move(a[1])}<br>${dates(y.original)}
        <br>Matched · ${sessions(row.left)} left · ${move(b[1])}<br>${dates(y.aligned)}</li>`;
    });
    const med = idx => move(stats(common.map(p => p[idx])).med);
    return `<b>${esc(data.calendar)} · ${sessions(row.left)} to month-end</b>
      <div>Scheduled local entry ${esc(row.reference)} for ${esc(entry)}. ${common.length}/${lb} years paired.
      ${common.length ? `Median over ${meta.horizons[hi]} sessions, calendar <b>${med(0)}</b> vs matched <b>${med(1)}</b>.` : 'Medians withheld.'}</div>
      <details><summary>Historical local closes and day offsets</summary>
      <p class="note">Both entries must fall in that month and have every scheduled close through exit. No missing sessions are filled.</p>
      <ul class="ss-pairs">${list.join('')}</ul></details>`;
  }
  function toggleComparison(btn, meta, ups, esc, read) {
    const tr = btn.closest('tr');
    if (btn.getAttribute('aria-expanded') === 'true') {
      tr.nextElementSibling.remove();
      btn.setAttribute('aria-expanded','false');
      return;
    }
    const s = meta.series.find(row => row.id === btn.dataset.compare);
    const k = Number(btn.dataset.entry), entry = meta.entries[k];
    const values = ups[s.id][k][hIdx(meta,st.h)];
    const detail = document.createElement('tr');
    const td = detail.insertCell();
    td.colSpan = tr.cells.length;
    td.innerHTML = `<section class="ss-drawer">
      <b>${esc(s.id)} · ${esc(entry)} · ${st.h} sessions</b> · through${behind(s,meta,esc)}
      ${samples(s,values,entry,st.lb,esc)}
      <div class="ss-month">Checking month-end comparison…</div>
      </section>`;
    tr.after(detail);
    btn.setAttribute('aria-expanded','true');
    const panel = td.querySelector('.ss-month'), path = 'deep/'+slug(s.id)+'.json';
    if (!meta.sha256?.[path]) {
      panel.textContent = 'Month-end comparison unavailable for this edition.';
      return;
    }
    const hi = hIdx(meta,st.h), lb = st.lb;
    read(path).then(d => {
      if (panel.isConnected) panel.innerHTML = monthEnd(d,s,meta,k,hi,values,lb,esc);
    }).catch(() => { panel.textContent = 'Month-end comparison unverified. Refresh to retry.'; });
  }
  function btCell(meta, bt, sid) {
    const f = bt && bt[sid]; if (!f) return bt === null ? '<span class="muted">…</span>' : 'Unavailable';
    const L = meta.lookbacks.indexOf(st.lb), H = hIdx(meta, st.h), K = meta.hits.indexOf(st.hit), M = meta.meds.indexOf(st.med);
    const at = (((L * meta.horizons.length + H) * meta.hits.length + K) * meta.meds.length + M) * 3;
    const [won, done, pend] = f.slice(at, at + 3);
    if (!done && !pend) return '<span class="muted">no fires</span>';
    const r = done ? won / done : null;
    return `<b class="${r == null ? '' : r > 0.5 ? 'pos' : r < 0.5 ? 'neg' : ''}">${done ? won + '/' + done : '0/0'}</b>${pend ? ` <span class="small muted">${pend} pending at last</span>` : ''}`;
  }
  function luckFooter(meta, ups, k, hi, n) {
    let exp = 0, tested = 0;
    for (const s of meta.series) { if (st.group !== 'All' && s.group !== st.group) continue; const r = ups[s.id]; if (!r) continue;
      for (let kk = 0; kk < k; kk++) { const x = rowStats(r, kk, hi, st.lb); if (x && x.n >= st.lb) { tested++; exp += passLuck(x.n, st.hit); } } }
    return { exp, tested, n };
  }
  const groupSeg = (meta) => seg('group', [['All', 'All'], ...meta.groups.map((g) => [g.name, `${g.name} <span class="muted small">${g.count}</span>`])], st.group, 'Market');
  const filterBar = (meta, extra = '') => `<div class="ss-bar">${groupSeg(meta)}${extra}
      ${seg('h', meta.horizons.map((h) => [h, h + 'D']), st.h, 'Forward')}
      ${seg('lb', meta.lookbacks.map((l) => [l, l + 'Y']), st.lb, 'Lookback')}
      ${seg('hit', meta.hits.map((h) => [h, h + '%']), st.hit, 'Min hit')}
      ${seg('med', meta.meds.map((m) => [m, m + '% · ' + m * 10 + ' bp · ' + m + ' pts/pips']), st.med, 'Min |median|')}</div>`;

  function briefing(el, meta, ups, bt, esc) {
    const hi = hIdx(meta, st.h); const rows = [];
    for (const s of meta.series) {
      if (st.group !== 'All' && s.group !== st.group) continue;
      const r = ups[s.id]; if (!r) continue;
      const x = rowStats(r, 0, hi, st.lb);
      if (!passes(s, x, st.lb)) continue;
      const all = meta.lookbacks.map((lb) => rowStats(r, 0, hi, lb));
      const agree = all.filter((y, i) => y && y.n >= meta.lookbacks[i] * 0.8 && y.sign === x.sign && y.rate * 100 >= st.hit - 1e-9).length;
      rows.push({ s, x, all, agree, luck: luck(x.hit, x.n) });
    }
    rows.sort((a, b) => b.agree - a.agree || a.luck - b.luck || Math.abs(b.x.med) / b.s.scale - Math.abs(a.x.med) / a.s.scale);
    const L = luckFooter(meta, ups, 1, hi);
    const exit = addWeekdays(meta.entries[0], st.h);
    el.innerHTML = filterBar(meta) + `
      <div class="ss-lead"><b>${rows.length}</b> signals for entry at the ${esc(meta.asof)} close, ${st.h} sessions out (exit ≈ ${esc(exit)}).
      Fair signs alone imply about <b>${L.exp.toFixed(0)}</b> of ${L.tested} eligible instruments at the hit cutoff, before applying the median filter. Shared exposures and overlapping years limit inference.</div>
      ${breadthPanel(meta, ups, 1, rows.length, esc)}
      <div class="tablewrap"><table class="grid"><thead><tr><th>#</th><th>Instrument</th>
      <th class="num" title="lookbacks (3/5/10/20Y) that point the same way at the min hit rate">Agree</th>
      ${meta.lookbacks.map((l) => `<th class="num">${l}Y hit</th>`).join('')}
      <th class="num">${st.lb}Y median</th><th class="num">${st.lb}Y avg</th><th class="num" title="best and worst year in the lookback">Best / worst</th>
      <th class="num" title="chance a coin gives at least this hit rate in either direction">Luck</th>
      <th class="num" title="last ${meta.bt_sessions} sessions: every close where this exact rule fired, traded ${st.h} sessions in its direction, non-overlapping, before costs; won/completed">1Y walk-fwd</th></tr></thead><tbody>
      ${rows.map((o, i) => `<tr><td class="muted">${i + 1}</td><td><span class="ss-id" data-sid="${esc(o.s.id)}">${esc(o.s.id)}</span> <span class="small muted">${esc(o.s.name === o.s.id ? o.s.sub : o.s.name)}</span>${behind(o.s, meta, esc)}${compareButton(o.s,0,esc)}</td>
        <td class="num">${o.agree}/4</td>${o.all.map((y, j) => `<td class="num">${hitCell(y, y && y.n >= meta.lookbacks[j])}${y && meta.lookbacks[j] === 10 ? nextTime(y.hit, y.n) : ''}</td>`).join('')}
        <td class="num ${tone(o.x.med)}">${fmt(o.x.med, o.s)}</td><td class="num ${tone(o.x.avg)}">${fmt(o.x.avg, o.s)}</td>
        <td class="num small">${fmt(o.x.max, o.s)} / ${fmt(o.x.min, o.s)}</td><td class="num">${pctTxt(o.luck)}</td><td class="num">${btCell(meta, bt, o.s.id)}</td></tr>`).join('') || `<tr><td colspan="12" class="muted">Nothing passes this filter.</td></tr>`}
      </tbody></table></div>${oddsNote()}
      <p class="note">Each year, enter at the close on or before ${esc(meta.asof.slice(5))} and exit ${st.h} sessions later in that market's own calendar. ${st.lb}Y requires all ${st.lb} prior years (${+meta.asof.slice(0, 4) - st.lb}-${+meta.asof.slice(0, 4) - 1}). Price moves use % for strictly positive histories and points otherwise. Yields and spreads use bp, vols use points and forwards use pips. Agree counts lookbacks with at least 80% of their years. Faded hit cells have partial history.</p>`;
  }

  function addWeekdays(iso, n) { const d = new Date(iso + 'T00:00:00Z'); let k = 0; while (k < n) { d.setUTCDate(d.getUTCDate() + 1); if (d.getUTCDay() % 6) k++; } return d.toISOString().slice(0, 10); }

  function upcoming(el, meta, ups, esc) {
    const hi = hIdx(meta, st.h); const K = Math.min(st.next + 1, meta.entries.length); const rows = [];
    for (const s of meta.series) {
      if (st.group !== 'All' && s.group !== st.group) continue;
      const r = ups[s.id]; if (!r) continue;
      let best = null;
      for (let k = 0; k < K; k++) { const x = rowStats(r, k, hi, st.lb); if (passes(s, x, st.lb) && (!best || Math.abs(x.med) / s.scale > Math.abs(best.x.med) / s.scale)) best = { k, x }; }
      if (best) rows.push({ s, ...best });
    }
    rows.sort((a, b) => Math.abs(b.x.med) / b.s.scale * (b.s.unit === 'bp' ? 0.1 : 1) - Math.abs(a.x.med) / a.s.scale * (a.s.unit === 'bp' ? 0.1 : 1));
    const L = luckFooter(meta, ups, K, hi);
    el.innerHTML = filterBar(meta, seg('next', [[5, '5D'], [10, '10D']], st.next, 'Entries over')) + `
      <div class="ss-lead"><b>${rows.length}</b> instruments have a window from this close through the next ${st.next} weekdays. Largest absolute median of ${K} entry dates per instrument.
      Fair signs alone imply about <b>${L.exp.toFixed(0)}</b> of ${L.tested} instrument-days before the median filter and selection of a single date per instrument.</div>
      ${breadthPanel(meta, ups, K, rows.length, esc)}
      <div class="tablewrap"><table class="grid"><thead><tr><th>Instrument</th><th>Entry (close)</th><th>Exit ≈</th><th class="num">Hit</th><th class="num">Average</th><th class="num">Median</th><th class="num">Years</th><th class="num">Luck</th></tr></thead><tbody>
      ${rows.map((o) => `<tr><td><span class="ss-id" data-sid="${esc(o.s.id)}">${esc(o.s.id)}</span> <span class="small muted">${esc(o.s.group)}</span>${behind(o.s, meta, esc)}${compareButton(o.s,o.k,esc)}</td>
        <td>${esc(meta.entries[o.k])}</td><td>${esc(addWeekdays(meta.entries[o.k], st.h))}</td><td class="num">${hitCell(o.x, true)}${st.lb === 10 ? nextTime(o.x.hit, o.x.n) : ''}</td>
        <td class="num ${tone(o.x.avg)}">${fmt(o.x.avg, o.s)}</td><td class="num ${tone(o.x.med)}">${fmt(o.x.med, o.s)}</td><td class="num">${o.x.n}/${st.lb}</td><td class="num">${pctTxt(luck(o.x.hit, o.x.n))}</td></tr>`).join('') || '<tr><td colspan="8" class="muted">Nothing passes this filter.</td></tr>'}
      </tbody></table></div>${oddsNote(st.lb === 10)}<p class="note">Entry dates are weekdays from the latest close; a market holiday moves that year's entry to the close before. Exit is ${st.h} sessions later.</p>`;
  }

  // ---- Multi-table ---------------------------------------------------------------------------------------------
  function cellStats(byYear, col, lb, asofYear) {
    const ys = Object.keys(byYear).map(Number).sort((a, b) => b - a);
    const vals = [];
    for (const y of ys) { if (vals.length >= lb) break; const v = byYear[y][col]; if (fin(v)) vals.push(v); }
    return stats(vals);
  }
  function heat(v, s, metric) {
    if (!fin(v)) return '';
    if (metric === 'hit') { const d = v - 50; const a = Math.min(1, Math.abs(d) / 50); return `background:color-mix(in srgb,var(${d > 0 ? '--pos' : '--neg'}) ${Math.round(a * 45)}%,transparent)`; }
    const x = v / s.scale * (s.unit === 'bp' ? 0.1 : 1); const a = Math.min(1, Math.abs(x) / 3);
    return `background:color-mix(in srgb,var(${x > 0 ? '--pos' : '--neg'}) ${Math.round(a * 50)}%,transparent)`;
  }
  function multi(el, meta, calP, esc) {
    const g = st.group === 'All' ? meta.groups[0].name : st.group;
    const groupSel = seg('group', meta.groups.map((x) => [x.name, x.name]), g, 'Market');
    const bar = `<div class="ss-bar">${groupSel}${seg('metric', [['hit', 'Hit rate (up)'], ['avg', 'Average'], ['med', 'Median']], st.metric, 'Metric')}${seg('clb', [[3, '3Y'], [5, '5Y'], [10, '10Y'], [20, '20Y']], st.clb, 'Lookback')}</div>`;
    el.innerHTML = bar + '<div class="muted">Loading…</div>';
    calP(g).then((cal) => {
      if (!el.isConnected) return;
      const asof = new Date(meta.asof + 'T00:00:00Z'); const curM = asof.getUTCMonth(); const curW = isoWeek(asof) - 1;
      const ser = meta.series.filter((s) => s.group === g && cal[s.id]);
      const table = (key, cols, labels, cur) => `<div class="tablewrap"><table class="grid ss-heat"><thead><tr><th>Instrument</th>${labels.map((l, i) => `<th class="${i === cur ? 'cur' : ''}">${l}</th>`).join('')}</tr></thead><tbody>
        ${ser.map((s) => `<tr><td><span class="ss-id" data-sid="${esc(s.id)}">${esc(s.id)}</span>${behind(s, meta, esc)}</td>${Array.from({ length: cols }, (_, c) => {
          const x = cellStats(cal[s.id][key], c, st.clb); if (!x) return `<td class="${c === cur ? 'cur' : ''}"></td>`;
          const v = st.metric === 'hit' ? (x.up / x.n) * 100 : st.metric === 'avg' ? x.avg : x.med;
          const txt = st.metric === 'hit' ? Math.round(v) + '%' : fmt(v, s, s.unit === 'bp' ? 0 : 2);
          return `<td class="${c === cur ? 'cur' : ''}${x.n < st.clb ? ' ss-faded' : ''}" style="${heat(v, s, st.metric)}" title="${x.up}/${x.n} up · median ${fmt(x.med, s)} · avg ${fmt(x.avg, s)}">${txt}</td>`; }).join('')}</tr>`).join('')}
        </tbody></table></div>`;
      el.innerHTML = bar + `<h3 style="margin:10px 0 4px">Calendar months</h3>${table('m', 12, MON, curM)}
        <h3 style="margin:14px 0 4px">ISO weeks</h3>${table('w', 53, Array.from({ length: 53 }, (_, i) => 'W' + (i + 1)), curW)}
        <p class="note">Last ${st.clb} completed occurrences of each month (week), close of the previous month (week) to its last close. Hit rate = share of years up. Faded = fewer years than the lookback. Outlined = the current month and week. Hover a cell for up/total, median and average.</p>`;
    }).catch((e) => { el.innerHTML = bar + `<div class="card empty">${esc(e.message)}</div>`; });
  }
  function isoWeek(d) { const t = new Date(Date.UTC(d.getUTCFullYear(), d.getUTCMonth(), d.getUTCDate())); const day = t.getUTCDay() || 7; t.setUTCDate(t.getUTCDate() + 4 - day); const y0 = new Date(Date.UTC(t.getUTCFullYear(), 0, 1)); return Math.ceil(((t - y0) / 86400000 + 1) / 7); }

  // ---- Alignment -----------------------------------------------------------------------------------------------
  function align(el, meta, calP, esc) {
    const asof = new Date(meta.asof + 'T00:00:00Z');
    const m = st.month ?? asof.getUTCMonth(); const w = st.week ?? isoWeek(asof) - 1;
    const bar = `<div class="ss-bar"><label class="ss-f"><span>Month</span><select data-sel="month">${MON.map((x, i) => `<option value="${i}" ${i === m ? 'selected' : ''}>${x}</option>`).join('')}</select></label>
      <label class="ss-f"><span>ISO week</span><select data-sel="week">${Array.from({ length: 53 }, (_, i) => `<option value="${i}" ${i === w ? 'selected' : ''}>W${i + 1}</option>`).join('')}</select></label>
      ${seg('period', [['mw', 'Month + week'], ['m', 'Month'], ['w', 'Week']], st.period, 'Period')}
      ${seg('clb', [[3, '3Y'], [5, '5Y'], [10, '10Y'], [20, '20Y']], st.clb, 'Lookback')}${seg('hit', meta.hits.map((h) => [h, h + '%']), st.hit, 'Min hit (each)')}</div>`;
    el.innerHTML = bar + '<div class="muted">Loading every market…</div>';
    Promise.all(meta.groups.map((g) => calP(g.name).then((c) => [g.name, c]))).then((pairs) => {
      if (!el.isConnected) return;
      const cal = Object.fromEntries(pairs); const rows = []; const breadth = {};
      for (const s of meta.series) {
        const c = cal[s.group] && cal[s.group][s.id]; if (!c) continue;
        const b = breadth[s.group] = breadth[s.group] || { up: 0, dn: 0, n: 0 };
        const xm = cellStats(c.m, m, st.clb), xw = cellStats(c.w, w, st.clb);
        const parts = st.period === 'm' ? [xm] : st.period === 'w' ? [xw] : [xm, xw];
        if (parts.some((x) => !x || x.n < st.clb)) continue;
        b.n++;
        const sign = parts[0].sign;
        if (!sign || parts.some((x) => x.sign !== sign || x.rate * 100 < st.hit - 1e-9)) continue;
        sign > 0 ? b.up++ : b.dn++;
        rows.push({ s, sign, xm, xw, min: Math.min(...parts.map((x) => x.rate)) });
      }
      const magnitude = r => Math.abs((st.period === 'w' ? r.xw : r.xm).med) / r.s.scale;
      rows.sort((a, b) => b.min - a.min || magnitude(b) - magnitude(a));
      // FX currency themes from aligned spot pairs (six letters): base stronger when the pair is higher.
      const cur = {};
      for (const r of rows) { const id = r.s.id; if (r.s.group !== 'FX' || !/^[A-Z]{6}$/.test(id)) continue;
        const [a, q] = [id.slice(0, 3), id.slice(3)]; const [hi, lo] = r.sign > 0 ? [a, q] : [q, a];
        (cur[hi] = cur[hi] || { s: [], w: [] }).s.push(lo); (cur[lo] = cur[lo] || { s: [], w: [] }).w.push(hi); }
      const curRows = Object.entries(cur).sort((a, b) => (b[1].s.length - b[1].w.length) - (a[1].s.length - a[1].w.length));
      const nElig = Object.values(breadth).reduce((a, b) => a + b.n, 0);
      const pl = passLuck(st.clb, st.hit); const exp = nElig * (st.period === 'mw' ? (pl * pl) / 2 : pl);
      const label = st.period === 'w' ? 'W' + (w + 1) : MON[m] + (st.period === 'mw' ? ' + W' + (w + 1) : '');
      el.innerHTML = bar + `<div class="ss-lead"><b>${rows.length}</b> aligned of ${nElig} instruments with ${st.clb} complete occurrences (${label}).
        Independent fair signs imply about <b>${exp.toFixed(0)}</b>${st.period === 'mw' ? ' (overlapping month and week returns can be dependent)' : ''}.</div>
        <div class="ss-two"><div><h3 style="margin:6px 0 4px">FX currency themes</h3><div class="tablewrap"><table class="grid"><thead><tr><th>Currency</th><th>Bias</th><th>Stronger vs</th><th>Weaker vs</th></tr></thead><tbody>
        ${curRows.map(([k, v]) => `<tr><td><b>${k}</b></td><td class="${v.s.length > v.w.length ? 'pos' : v.s.length < v.w.length ? 'neg' : 'warn'}">${v.s.length > v.w.length ? 'Strength' : v.s.length < v.w.length ? 'Weakness' : 'Mixed'}</td><td class="small">${v.s.join(', ') || '—'}</td><td class="small">${v.w.join(', ') || '—'}</td></tr>`).join('') || '<tr><td colspan="4" class="muted">No aligned FX pairs.</td></tr>'}</tbody></table></div></div>
        <div><h3 style="margin:6px 0 4px">Breadth</h3><div class="tablewrap"><table class="grid"><thead><tr><th>Market</th><th class="num">Higher</th><th class="num">Lower</th><th class="num">Eligible</th></tr></thead><tbody>
        ${Object.entries(breadth).map(([k, b]) => `<tr><td>${esc(k)}</td><td class="num pos">${b.up}</td><td class="num neg">${b.dn}</td><td class="num">${b.n}</td></tr>`).join('')}</tbody></table></div></div></div>
        <h3 style="margin:12px 0 4px">Aligned instruments</h3><div class="tablewrap"><table class="grid"><thead><tr><th>Instrument</th><th>Market</th><th>Direction</th>
        <th class="num">${MON[m]} hit</th><th class="num">${MON[m]} median</th><th class="num">W${w + 1} hit</th><th class="num">W${w + 1} median</th></tr></thead><tbody>
        ${rows.map((r) => `<tr><td><span class="ss-id" data-sid="${esc(r.s.id)}">${esc(r.s.id)}</span>${behind(r.s, meta, esc)}</td><td class="small">${esc(r.s.group)}</td><td>${arrow(r.sign)} ${r.sign > 0 ? 'Higher' : 'Lower'}</td>
          <td class="num">${hitCell(r.xm, true)}</td><td class="num ${tone(r.xm?.med)}">${fmt(r.xm?.med, r.s)}</td><td class="num">${hitCell(r.xw, true)}</td><td class="num ${tone(r.xw?.med)}">${fmt(r.xw?.med, r.s)}</td></tr>`).join('') || '<tr><td colspan="7" class="muted">Nothing aligned.</td></tr>'}</tbody></table></div>`;
    }).catch((e) => { el.innerHTML = bar + `<div class="card empty">${esc(e.message)}</div>`; });
  }

  // ---- Analogs -------------------------------------------------------------------------------------------------
  // ---- stories: whole-year screen (seasonality/screen.py) + researched reasons --------------------------------
  const mmdd = (s) => { const [m, d] = s.split('-').map(Number); return MON[m - 1] + ' ' + d; };
  function daysUntil(asof, md) {
    const a = new Date(asof + 'T00:00:00Z'); const [m, d] = md.split('-').map(Number);
    let t = Date.UTC(a.getUTCFullYear(), m - 1, d); if (t < a.getTime()) t = Date.UTC(a.getUTCFullYear() + 1, m - 1, d);
    return Math.round((t - a.getTime()) / 864e5);
  }
  // Attention: windows open now or opening within st.ahead calendar days, strongest first (luck share, then breadth).
  function attentionView(el, meta, sc, stories, esc) {
    const known = stories && stories.episodes ? stories.episodes : {};
    const byId = new Map(meta.series.map((s) => [s.id, s]));
    const u = (e) => (e.unit === '%' ? '%' : ' ' + e.unit);
    const num = (v, e) => (fin(v) ? (v > 0 ? '+' : '') + v.toFixed(e.unit === 'bp' ? 1 : 2) + u(e) : '—');
    const nVar = sc.horizons.length * sc.lookbacks.length;
    const rows = [];
    for (const e of sc.episodes) {
      if (st.group !== 'All' && e.group !== st.group) continue;
      if (e.false_share > st.fs) continue;
      const toStart = daysUntil(meta.asof, e.start), toEnd = daysUntil(meta.asof, e.end);
      const open = toEnd < toStart; // inside the window today
      if (!open && toStart > st.ahead) continue;
      rows.push({ e, open, toStart, toEnd });
    }
    rows.sort((a, b) => a.e.false_share - b.e.false_share || b.e.combos.length - a.e.combos.length || a.e.best.p_drift - b.e.best.p_drift);
    el.innerHTML = `<div class="ss-bar">${groupSeg(meta)}${seg('ahead', [[5, 'Next 5d'], [14, 'Next 14d'], [30, 'Next 30d']], st.ahead, 'Opening within')}
      ${seg('fs', [[0.1, '≤10%'], [0.25, '≤25%'], [0.5, '≤50%'], [1, 'All']], st.fs, 'Luck share')}</div>
      <div class="ss-lead">Seasonal windows open today or opening soon, from the whole-year screen (${nVar} variations: forward ${sc.horizons.join('/')}D × last ${sc.lookbacks.join('/')} years; bars ${Object.entries(sc.bars).map(([k, v]) => k + 'Y ' + Math.round(v * 100) + '%').join(', ')}). Sorted by <b>luck share</b> (placebo windows as strong, per real one; lower is better), then by how many of the ${nVar} variations pass. <b>Base</b> = how often the market moves that way in any window of the same years: a hit rate near base is trend, not season. Screen as of ${esc(sc.asof)}. ${rows.length} windows.</div>
      <div class="tablewrap"><table class="grid"><thead><tr><th>Instrument</th><th>Way</th><th>Window</th><th>Best entry</th><th class="num">Hit</th><th class="num">Median</th><th class="num">Base</th><th class="num">Luck share</th><th class="num">Variations</th><th>Story</th></tr></thead><tbody>
      ${rows.slice(0, 150).map(({ e, open, toStart }) => { const k = known[e.id]; const b = e.best; const s = byId.get(e.series); return `<tr>
        <td><span class="ss-id" data-sid="${esc(e.series)}">${esc(e.series)}</span> <span class="small muted">${esc(e.group)} · through</span>${s ? behind(s, meta, esc) : ' <span class="pill missed">not in this edition</span>'}</td>
        <td class="${e.dir === 'UP' ? 'pos' : 'neg'}">${e.dir}</td>
        <td class="small">${mmdd(e.start)} → ${mmdd(e.end)} <b>${open ? 'open now' : 'opens in ' + toStart + 'd'}</b></td>
        <td class="small">${mmdd(b.entry)} · ${b.h}D · ${b.years}Y</td>
        <td class="num">${b.hit}/${b.years}${nextTime(b.hit, b.years)}</td><td class="num">${num(b.med, e)}</td><td class="num">${Math.round(b.base * 100)}%</td>
        <td class="num">${Math.round(e.false_share * 100)}%</td><td class="num">${e.combos.length}/${nVar}</td>
        <td class="small">${k ? `<b>${esc(k.verdict)}</b> · ${esc(k.mechanism || '')}` : '<span class="muted">queued</span>'}</td></tr>`; }).join('') || '<tr><td colspan="10" class="muted">No windows at this filter.</td></tr>'}</tbody></table></div>${oddsNote(rows.slice(0, 150).some((r) => r.e.best.years === 10))}`;
  }

  // ---- Attention signals: ten-session grids and their grouped shortlist ----------------------------------------
  const signalDefaults = { group: 'All', sid: '', hit: 90, agree: 3, med: { '%': 0.3, bp: 4, pts: 1, pips: 5 },
    holds: [1,2,3,4,5,6,7,8,9,10], part: 1, next: 10, best: true, sort: 'strength', research: 'all', rule: 'both' };
  const signalFilter = { ...signalDefaults, med: { ...signalDefaults.med } };
  // Each part has its own placebo for the same default thresholds and selection.
  const signalDefault = f => ['group','sid','hit','agree','best','research'].every(k => f[k] === signalDefaults[k]) &&
    signalDefaults.holds.every(h => h < 3 || f.holds.includes(h)) && Object.entries(signalDefaults.med).every(([u, m]) => f.med[u] === m);

  function signalRule(values, s, filter = signalDefaults) {
    const cells = {};
    const minimum = (filter.med[s.unit] ?? 0.3) * s.scale;
    let up = 0, down = 0;
    for (const n of [3,5,10,20]) {
      const x = values.length >= n && stats(values.slice(0, n));
      if (!x || x.n !== n) { cells[n] = null; continue; }
      x.qualifies = x.sign !== 0 && x.hit * 100 >= filter.hit * n && Math.abs(x.med) >= minimum;
      if (x.qualifies && x.sign > 0) up++;
      if (x.qualifies && x.sign < 0) down++;
      cells[n] = x;
    }
    const agree = Math.max(up, down), sign = up && down ? 0 : Math.sign(up - down);
    return { pass: sign !== 0 && agree >= filter.agree, agree, sign, cells };
  }

  // At each fixed lookback, comparing the hit count is equivalent to comparing rates.
  const signalRank = (a, b) => b.agree - a.agree || (b.cells[10]?.hit ?? -1) - (a.cells[10]?.hit ?? -1)
    || (b.cells[20]?.hit ?? -1) - (a.cells[20]?.hit ?? -1);
  const signalBest = (a, b) => signalRank(a, b) || Math.abs(b.cells[10]?.med ?? 0) - Math.abs(a.cells[10]?.med ?? 0)
    || a.entry.localeCompare(b.entry) || a.h - b.h;
  // The other way onto the list: right in each of the last five years (main markets, his rule of 1 Jan 2027).
  function signalFive(values, s, filter) {
    const x = signalRule(values, s, filter), five = x.cells[5];
    const pass = !!five && five.hit === 5 && Math.abs(five.med) >= (filter.med[s.unit] ?? 0.3) * s.scale;
    return { ...x, pass, sign: five ? five.sign : 0 };
  }
  // What the long record already lists: a market once per block and direction, or the exact window.
  const signalTaken = (r, part, best) => best ? [r.s.id, Math.floor(r.k / 10) + part - 1, r.sign].join('|') : [r.s.id, r.entry, r.h].join('|');
  function signalRecent(recent, doc, filter, stories) {
    const taken = new Set(signalRows(doc, { ...filter, best: false, research: 'all' }).rows
      .map(r => signalTaken(r, doc.parts ? 1 : doc.part, filter.best)));
    return signalRows(recent, filter, stories, taken).rows;
  }
  function signalRows(doc, filter = signalDefaults, stories, taken) {
    const grouped = !!doc.parts || !!taken;
    const from = taken && filter.next === 10 ? filter.part * 10 - 10 : 0, to = from + filter.next;
    const rows = [];
    let total = 0, covered = 0, markets = 0;
    for (const s of doc.series) {
      if ((filter.group !== 'All' && filter.group !== s.group) || (filter.sid && filter.sid !== s.id)) continue;
      const best = new Map(), start = rows.length;
      let history = false;
      const append = row => {
        if (filter.research === 'all' || !!signalStory(row, stories) === (filter.research === 'yes')) rows.push(row);
      };
      const consider = (k, hi, values, nearby) => {
        const h = doc.holds[hi];
        if (!filter.holds.includes(h)) return;
        total++;
        const rule = (taken ? signalFive : signalRule)(values, s, filter);
        if (rule.cells[10]) { covered++; history = true; }
        if (!rule.pass) return;
        const block = Math.floor(k / 10);
        const row = { ...rule, s, k, hi, h, values, nearby,
          entry: grouped ? s.days[k] : s.entries[k], exit: grouped ? s.days[k+h] : s.exits[k][hi],
          cal: grouped ? s.cal[block] : s.cal };
        if (taken?.has(signalTaken(row, 1, filter.best))) return;
        if (!filter.best) append(row);
        else if (!best.has(block) || signalBest(row, best.get(block)) < 0) best.set(block, row);
      };
      if (grouped) {
        for (const [k, hi, same, count, values] of s.rows)
          if (k >= from && k < to) consider(k, hi, values, same + '/' + count);
      } else s.moves.forEach((day, k) => day.forEach((values, hi) => consider(k, hi, values)));
      // Filter research after choosing winners so the two queues partition the shortlist.
      best.forEach(append);
      if (grouped ? rows.length > start : history) markets++;
    }
    rows.sort((a,b) => {
      const date = a.entry.localeCompare(b.entry);
      return (filter.sort === 'date' ? date || signalRank(a,b) : signalRank(a,b) || date)
        || (a.s.id < b.s.id ? -1 : a.s.id > b.s.id ? 1 : 0);
    });
    return { rows, total, covered, markets };
  }

  const signalDay = (iso, baseYear) => Number(iso.slice(8)) + ' ' + MON[iso.slice(5,7) - 1]
    + (baseYear && Number(iso.slice(0,4)) !== baseYear ? ' ' + iso.slice(2,4) : '');

  // Only what is wrong with the data; the ordinary last close is in the page header.
  const signalNote = (s, meta, esc) => {
    const notes = [];
    if (s.last < meta.asof) notes.push(`<span title="Last close ${esc(s.last)}">${behindDays(s, meta)}d behind</span>`);
    if (s.status === 'mismatch') notes.push('<span title="Our two price sources differ for this market">source mismatch</span>');
    return notes.length ? `<small class="warn ss-name">${notes.join(' · ')}</small>` : '';
  };

  function signalNearby({s, k, hi, sign, cells, nearby}) {
    if (nearby != null) return nearby;
    if (!cells[10]) return '—';
    let same = 0, total = 0;
    for (let i = k-1; i <= k+1; i++) for (let j = hi-1; j <= hi+1; j++) {
      const values = s.moves[i]?.[j];
      if (!values || (i === k && j === hi)) continue;
      total++;
      const x = stats(values.slice(0, 10));
      if (x?.n === 10 && x.sign === sign && x.hit >= 8) same++;
    }
    return same + '/' + total;
  }

  // Index eligible entry dates once per stories edition. Prefer the earlier story on a tie.
  const signalIndexes = new WeakMap();
  function signalIndex(signals) {
    if (signalIndexes.has(signals)) return signalIndexes.get(signals);
    const index = new Map();
    for (const [key, story] of Object.entries(signals)) {
      if (!story || typeof story !== 'object' || !/\|(UP|DN)\|\d{4}-\d{2}-\d{2}$/.test(key)) continue;
      const day = key.slice(-10), prefix = key.slice(0,-10);
      if (!Number.isFinite(Date.parse(day)) || new Date(day).toISOString().slice(0,10) !== day) continue;
      index.set(key, {story, gap:0});
      for (const step of [-1, 1]) {
        const date = new Date(day);
        // A local calendar can include a weekend session. Index it without
        // consuming a weekday from the three on either side of the story.
        for (let gap = 1; gap <= 3;) {
          date.setUTCDate(date.getUTCDate() + step);
          const target = prefix + date.toISOString().slice(0,10);
          const old = index.get(target);
          if (!old || gap < old.gap || (gap === old.gap && day < old.day)) index.set(target, {story, gap, day});
          if (date.getUTCDay() % 6) gap++;
        }
      }
    }
    signalIndexes.set(signals, index);
    return index;
  }
  function signalStory({s, sign, entry}, stories) {
    if (!stories?.signals || typeof stories.signals !== 'object') return null;
    return signalIndex(stories.signals).get(s.id + '|' + (sign > 0 ? 'UP' : 'DN') + '|' + entry);
  }
  function signalWhy(match, esc, unavailable) {
    if (unavailable) return '<span class="muted">research unavailable</span>';
    const story = match?.story;
    const verdict = typeof story?.verdict === 'string' && story.verdict;
    const mechanism = typeof story?.mechanism === 'string' && story.mechanism;
    if (!story) return '<span class="muted">not researched yet</span>';
    const reason = [verdict && `<b>${esc(verdict)}</b>`, mechanism && esc(mechanism)].filter(Boolean).join(' · ');
    return (reason || 'Researched') + (match.day ? ` <small class="muted">researched for entry ${signalDay(match.day)}</small>` : '');
  }
  function signalDetail(row, stories, esc) {
    const {s, entry, exit, h, values, cells} = row, ten = cells[10];
    const x = stats(values), year = i => Number(entry.slice(0,4)) - 1 - i;
    const match = signalStory(row, stories), story = match?.story;
    const odds = ten?.hit >= 7 && nextTime(ten.hit, ten.n);
    const links = (Array.isArray(story?.sources) ? story.sources : []).map(source => {
      const url = typeof source === 'string' ? source : source?.url;
      if (typeof url !== 'string' || !/^https?:\/\//i.test(url)) return '';
      return `<a href="${esc(url)}" target="_blank" rel="noopener noreferrer">${esc(source.title || url)}</a>${source.date ? ' (' + esc(source.date) + ')' : ''}`;
    }).filter(Boolean);
    return `<section class="ss-drawer"><b>${esc(s.id)}${s.name === s.id ? '' : ' · ' + esc(s.name)}${s.derived ? ' (cross)' : ''} · ${esc(entry)} → ${esc(exit)} · ${h}D</b>
      <div>Worst ${year(x.minI)} <b>${esc(fmt(x.min, s))}</b> · Best ${year(x.maxI)} <b>${esc(fmt(x.max, s))}</b>
        · Average ${esc(fmt(x.avg, s))} over ${x.n} years</div>
      ${odds ? `<div>10Y ${hitCell(ten, true)}${odds}</div>` : ''}
      <div class="ss-years">${Array.from({length:20}, (_, i) =>
        `<span>${year(i)} <b class="${tone(values[i])}">${esc(fmt(values[i], s))}</b></span>`).join('')}</div>
      <p>${signalWhy(match, esc, !stories)}</p>${typeof story?.story === 'string' ? `<p>${esc(story.story)}</p>` : ''}
      ${links.length ? `<p>Sources · ${links.join(' · ')}</p>` : ''}
      ${s.derived ? '' : '<button type="button" class="ghost small" data-signal-deep>Open the deep dive</button>'}</section>`;
  }

  const signalRange = part => (part * 10 - 9) + '–' + part * 10;
  function signalEntry(meta, f, esc) {
    if (!meta.signal_blocks) return seg('part', [[1,'Next 10 sessions'], [2,'Following 10 sessions']], f.part, 'Entry');
    const options = meta.signal_blocks.map(({part, from, to}) =>
      `<option value="${esc(part)}" ${f.next === 10 && part === f.part ? 'selected' : ''}>${signalRange(part)} · ${signalDay(from)} to ${signalDay(to)}</option>`);
    return seg('next', [10,50,100,250].map(n => [n,'Next ' + n]), f.part === 1 ? f.next : null, 'Entry')
      + `<label class="ss-f"><span>10 sessions</span><select data-part>
        ${f.next === 10 ? '' : '<option disabled selected value="">Choose a block</option>'}${options.join('')}</select></label>`;
  }
  function signalControls(meta, doc, esc, recent, holds) {
    const f = signalFilter, groups = new Map();
    const grouped = !!doc.parts;
    for (const s of doc.series) groups.set(s.group, (groups.get(s.group) || 0) + 1);
    if (!groups.has(f.group)) f.group = 'All';
    const group = doc.series.filter(s => f.group === 'All' || f.group === s.group);
    if (!group.some(s => s.id === f.sid)) f.sid = '';
    const opts = group.map(s => `<option value="${esc(s.id)}" ${s.id === f.sid ? 'selected' : ''}>${esc(s.id)}${s.name === s.id ? '' : ' · ' + esc(s.name)}</option>`);
    const units = new Set(group.map(s => s.unit));
    const bars = { '%': [0,0.2,0.3,0.5,1], bp: [0,2,4,6,10], pts: [0,0.5,1,2], pips: [0,5,10,20] };
    const medians = Object.entries(bars).filter(([u]) => units.has(u)).map(([u, vals]) =>
      `<label class="ss-f"><span>Min |median| ${u === 'pts' ? 'vol points' : u}</span><select data-unit="${u}">
      ${vals.map(v => `<option value="${v}" ${v === f.med[u] ? 'selected' : ''}>${v + unitTxt(u)}</option>`).join('')}</select></label>`);
    const all = holds.every(h => f.holds.includes(h));
    return `<div class="ss-bar">
      ${signalEntry(meta, f, esc)}
      ${seg('group', [['All','All'], ...[...groups.keys()].sort().map(g => [esc(g), `${esc(g)} <small>${groups.get(g)}</small>`])], esc(f.group), 'Market')}
      <label class="ss-f"><span>Instrument</span><select data-instrument><option value="">All instruments</option>${opts.join('')}</select></label>
      ${seg('hit', (grouped ? [80,90,100] : [70,80,90,100]).map(v => [v, v+'%']), f.hit, 'Min hit')}
      ${medians.join('')}
      ${seg('agree', (grouped ? [3,4] : [1,2,3,4]).map(v => [v, v+' of 4']), f.agree, 'Min agreement')}
      ${recent ? seg('rule', [['both','Either'], ['long','Long record'], ['five','Last 5 years']], f.rule, 'Listed by') : ''}
      ${seg('best', [[1,grouped ? 'Best per 10 sessions' : 'Best per instrument'], [0,'All windows']], +f.best, 'Windows')}
      ${seg('sort', [['strength','Strength'], ['date','Entry date']], f.sort, 'Sort')}
      ${seg('research', [['all','All'], ['yes','Researched'], ['no','Not yet']], f.research, 'Research')}
      <div class="ss-f"><span>Holding periods</span><div class="ss-holds">
      ${[0,...holds].map(h => `<label><input type="checkbox" data-hold="${h}" ${(h ? f.holds.includes(h) : all) ? 'checked' : ''}>${h ? h+'D' : 'All'}</label>`).join('')}
      </div></div></div>
      ${grouped ? '<div class="small muted">For 70% hits or fewer agreeing lookbacks, choose a 10-session block.</div>' : ''}`;
  }

  function signalPlacebo(parts, next) {
    // Each repeat uses the same shifts across blocks, so take the range after summing.
    const counts = parts[0].placebo.counts.map(() => 0);
    let real = 0;
    for (const {part, placebo} of parts) {
      if (part * 10 > next) continue;
      real += placebo.real;
      placebo.counts.forEach((n, i) => { counts[i] += n; });
    }
    return {real, mean: counts.reduce((a,b) => a+b, 0) / counts.length, lo: Math.min(...counts), hi: Math.max(...counts)};
  }

  function signalsView(el, meta, doc, stories, esc, draw, retry, recent) {
    // A failed download is not an empty research list, so it cannot be filtered on.
    if (!stories) signalFilter.research = 'all';
    const f = signalFilter, holds = recent ? recent.holds : doc.holds;
    const controls = signalControls(meta, doc, esc, recent, holds);
    const { rows, total, covered, markets } = signalRows(doc, f, stories);
    const five = recent ? signalRecent(recent, doc, f, stories) : [];
    const grouped = !!doc.parts, baseYear = grouped && Number(doc.asof.slice(0,4)) + 1;
    const p = grouped ? signalPlacebo(doc.parts, f.next) : doc.placebo;
    const cell = (x, s) => {
      if (!x) return '<td class="num muted">—</td>';
      const digits = (s.unit === 'bp' ? 1 : 2) + Number(!Number.isInteger(x.med));
      return `<td class="num${x.qualifies ? ' ss-qualified' : ''}">${hitCell(x, x.qualifies)}<br><span class="${tone(x.med)}">${esc(fmt(x.med, s, digits))}</span></td>`;
    };
    const batch = 300;
    const renderRows = (rows, start) => rows.slice(start, start + batch).map((r, index) => {
      const {s, entry, exit, h, agree, sign, cells, cal} = r;
      return `<tr class="click" data-signal="${start+index}"><td><button type="button" class="ss-id" aria-expanded="false">${esc(s.id)}</button>
          ${s.name.replace('/', '') !== s.id ? `<span class="small muted ss-name" title="${esc(s.name)}">${esc(s.name)}</span>` : ''}${signalNote(s, meta, esc)}</td>
          <td>${cal ? '' : '<span class="warn" title="Approximate dates: no holiday calendar for this market">≈</span> '}${esc(signalDay(entry, baseYear))}</td><td>${esc(signalDay(exit, baseYear))}</td>
          <td>${h}D</td><td>${agree}/4 ${arrow(sign)}</td>${doc.lookbacks.map(n => cell(cells[n], s)).join('')}
          <td>${esc(signalNearby(r))}</td><td class="small ss-why">${signalWhy(signalStory(r, stories), esc, !stories)}</td></tr>`;
    }).join('');
    const coverage = grouped ? `${markets} market${markets === 1 ? '' : 's'} with a match`
      : `${covered} of ${total} windows with 10 years of history | ${markets} markets with that history`;
    const table = (rows, name, nearbyTitle) => `<div class="tablewrap"><table class="grid" data-list="${name}"><thead><tr><th>Instrument</th><th>Entry</th><th>Exit</th><th>Hold</th><th>Agree</th>
      ${doc.lookbacks.map(n => `<th class="num">${n}Y</th>`).join('')}<th title="${nearbyTitle}">Nearby</th><th>Why</th></tr></thead><tbody>
      ${renderRows(rows, 0) || '<tr><td colspan="11" class="muted">No windows at this filter.</td></tr>'}</tbody></table></div>
      ${rows.length > batch ? `<button type="button" class="ghost" data-more="${name}">Show ${batch} more</button>` : ''}`;
    const showLong = !recent || f.rule !== 'five', showFive = recent && f.rule !== 'long';
    const allHolds = holds.every(h => f.holds.includes(h));
    const count = (n, tail) => `<b>${n} ${n === 1 ? 'match' : 'matches'}</b>${tail}`;
    el.innerHTML = controls + `
      <div class="ss-lead" role="status">${showLong ? count(rows.length, recent ? ' on the long record' : '') : ''}${showLong && showFive ? ' + ' : ''}${showFive ? showLong ? `<b>${five.length} more</b> on the last 5 years` : count(five.length, ' on the last 5 years') : ''}
        | Sessions ${grouped ? '1–' + f.next : signalRange(doc.part)} |
        Holds ${allHolds ? holds[0] + '–10D' : f.holds.filter(h => holds.includes(h)).map(h => h + 'D').join(', ') || 'none'}${showLong ? ' | ' + coverage : ''}</div>
      ${stories ? '' : '<p class="note warn">Research unavailable · <button type="button" data-retry>Try again</button></p>'}
      ${showLong ? `${recent ? `<h3>Long record: at least ${f.hit}% in ${f.agree} of 4 look-backs</h3>` : ''}
      ${p && signalDefault(f) ? `<p class="note">On random dates the same default filter finds about ${esc(grouped ? Math.round(p.mean) : p.mean)} ${grouped ? 'market windows' : 'markets'} (${esc(p.lo)} to ${esc(p.hi)}); on the real dates it finds ${esc(p.real)}.</p>` : ''}
      ${table(rows, 'long', 'Neighbouring windows, a day either side in entry or hold, that also worked in at least 8 of the last 10 years')}` : ''}
      ${showFive ? `<h3>Last 5 years: right in 5 of 5</h3>
      <p class="note"><span title="${esc(recent.series.map(s => s.id).join(', '))}">${recent.series.length} main markets</span>, holds from 1 day. Markets already listed above in the same 10 sessions and direction are left out. The 10Y and 20Y columns show whether the longer record agrees.</p>
      ${table(five, 'five', 'Neighbouring windows, a day either side in entry or hold, that also went the same way in 5 of 5 years')}` : ''}
      <p class="note">Enter at the local close. In each prior year, use the close on or before that calendar day and hold for the chosen number of sessions.
      Shaded lookbacks meet both cutoffs. ${recent ? 'The long record tests holds of 3 to 10 days; its look-backs' : 'They'} must agree on direction. All years must be present and flat moves count against the hit rate.
      Nearby checks up to 8 windows in the same 10-session block (enter a day earlier or later, hold a day shorter or longer) and counts those that went the same way in at least 8 of the last 10 years${recent ? ' (5 of 5 in the last-5-years list)' : ''}. Low means the signal depends on the exact day. ≈ marks approximate dates.
      Attention screens the whole year with looser thresholds and ranks by luck share. Added CNH crosses use USDCNH and a second FX leg.</p>`;
    if (!stories) {
      el.querySelectorAll('[data-k=research] button').forEach(b => { b.disabled = true; });
      el.querySelector('[data-retry]').onclick = retry;
    }
    el.querySelectorAll('.seg button').forEach(b => b.onclick = () => {
      const k = b.parentElement.dataset.k, v = b.dataset.v;
      f[k] = ['group','sort','research','rule'].includes(k) ? v : k === 'best' ? Boolean(+v) : +v;
      if (k === 'group') f.sid = '';
      if (k === 'next') {
        f.part = 1;
        if (f.next > 10) {
          f.hit = Math.max(80, f.hit);
          f.agree = Math.max(3, f.agree);
        }
      }
      draw();
    });
    const part = el.querySelector('[data-part]');
    if (part) part.onchange = () => { f.part = +part.value; f.next = 10; draw(); };
    el.querySelector('[data-instrument]').onchange = e => { f.sid = e.target.value; draw(); };
    el.querySelectorAll('[data-unit]').forEach(x => x.onchange = () => { f.med[x.dataset.unit] = +x.value; draw(); });
    el.querySelectorAll('[data-hold]').forEach(x => x.onchange = () => {
      const h = +x.dataset.hold;
      f.holds = holds.filter(v => (!h || h === v) ? x.checked : f.holds.includes(v));
      draw();
    });
    el.querySelectorAll('[data-list]').forEach(grid => {
      const list = grid.dataset.list, items = list === 'five' ? five : rows;
      const tbody = grid.tBodies[0], more = el.querySelector(`[data-more=${list}]`);
      let shown = batch;
      if (more) more.onclick = () => {
        tbody.insertAdjacentHTML('beforeend', renderRows(items, shown));
        shown += batch;
        if (shown >= items.length) more.remove();
      };
      tbody.onclick = e => {
        const tr = e.target.closest('tr[data-signal]');
        if (!tr) return;
        const button = tr.querySelector('button'), r = items[tr.dataset.signal];
        if (button.getAttribute('aria-expanded') === 'true') {
          tr.nextElementSibling.remove();
          button.setAttribute('aria-expanded', 'false');
          return;
        }
        const detail = document.createElement('tr'), td = detail.insertCell();
        td.colSpan = tr.cells.length;
        td.innerHTML = signalDetail(r, stories, esc);
        tr.after(detail);
        button.setAttribute('aria-expanded', 'true');
        const deepButton = td.querySelector('[data-signal-deep]');
        if (deepButton) deepButton.onclick = () => {
          st.sid = r.s.id;
          st.dh = meta.horizons.includes(r.h) ? r.h : st.h;
          st.view = 'deep';
          draw();
        };
      };
    });
  }

  function storiesView(el, meta, sc, stories, esc) {
    const known = stories && stories.episodes ? stories.episodes : {};
    const byId = new Map(meta.series.map((s) => [s.id, s]));
    const u = (e) => (e.unit === '%' ? '%' : ' ' + e.unit);
    const num = (v, e) => (fin(v) ? (v > 0 ? '+' : '') + v.toFixed(e.unit === 'bp' ? 1 : 2) + u(e) : '—');
    const rows = sc.episodes.filter((e) => (st.group === 'All' || e.group === st.group) && e.false_share <= st.fs
      && (st.sv === 'all' || (st.sv === 'story' ? known[e.id] && known[e.id].verdict === 'STORY' : known[e.id]))
      && (!st.soon || daysUntil(meta.asof, e.start) <= st.soon || daysUntil(meta.asof, e.end) < daysUntil(meta.asof, e.start)));
    const shown = rows.slice(0, 300); const pick = st.sort && rows.find((r) => r.id === st.sort);
    const nStory = Object.values(known).filter((x) => x.verdict === 'STORY').length;
    el.innerHTML = `<div class="ss-bar">${groupSeg(meta)}${seg('fs', [[0.1, '≤10%'], [0.25, '≤25%'], [0.5, '≤50%'], [1, 'All']], st.fs, 'Luck share')}
      ${seg('sv', [['all', 'All'], ['done', 'Researched'], ['story', 'Has a story']], st.sv, 'Story')}${seg('soon', [[0, 'Any time'], [10, 'Next 10d'], [30, 'Next 30d']], st.soon, 'Window')}</div>
      <div class="ss-lead">Every series and calendar day, forward 3/5/10/20 sessions over the last 3/5/10/20 completed years (bars: 3Y = 100%, 5Y/10Y/20Y ≥ 80% of years the same way). Passing days next to each other form one window. <b>Base</b> = share of all windows in those years moving that way (drift); <b>luck share</b> = placebo windows (calendar shifted at random each year) as strong or stronger, per real one. Screen as of ${esc(sc.asof)}: ${sc.n_episodes} windows from ${sc.tests.toLocaleString()} tests. Researched ${Object.keys(known).length}, with a story ${nStory}${stories && stories.updated ? ' · stories updated ' + esc(stories.updated) : ''}. Showing ${shown.length} of ${rows.length}.</div>
      <div class="tablewrap"><table class="grid"><thead><tr><th class="num">#</th><th>Instrument</th><th>Way</th><th>Window</th><th>Best entry</th><th class="num">Hit</th><th class="num">Median</th><th class="num">Base</th><th class="num">Luck share</th><th>Story</th></tr></thead><tbody>
      ${shown.map((e) => { const k = known[e.id]; const b = e.best; return `<tr><td class="num">${e.rank}</td><td><span class="ss-id" data-pick="${esc(e.id)}">${esc(e.series)}</span> <span class="small muted">${esc(e.group)} · through</span>${byId.get(e.series) ? behind(byId.get(e.series), meta, esc) : ' <span class="pill missed">not in this edition</span>'}</td>
        <td class="${e.dir === 'UP' ? 'pos' : 'neg'}">${e.dir}</td><td class="small">${mmdd(e.start)} → ${mmdd(e.end)}</td><td class="small">${mmdd(b.entry)} · ${b.h}D · ${b.years}Y</td>
        <td class="num">${b.hit}/${b.years}${nextTime(b.hit, b.years)}</td><td class="num">${num(b.med, e)}</td><td class="num">${Math.round(b.base * 100)}%</td><td class="num">${Math.round(e.false_share * 100)}%</td>
        <td class="small">${k ? `<b>${esc(k.verdict)}</b> · ${esc(k.mechanism || '')}` : '<span class="muted">queued</span>'}</td></tr>
        ${pick && pick.id === e.id ? `<tr class="detail"><td colspan="10">${k ? `<p>${esc(k.story || '')}</p>${k.holds_2027 ? `<p class="small"><b>Still holds in 2027?</b> ${esc(k.holds_2027)}</p>` : ''}<p class="small">${(k.sources || []).map((s) => `<a href="${esc(s.url)}" target="_blank" rel="noopener">${esc(s.title || s.url)}</a>${s.date ? ' (' + esc(s.date) + ')' : ''}`).join(' · ')}</p><p class="small muted">Confidence ${esc(k.confidence || '—')} · checked ${esc(k.verified_at || '')}</p>` : '<p class="muted">Not researched yet.</p>'}
          <p class="small">Years ${b.last_year} back to ${b.first_year}: ${b.moves.map((v) => `<span class="${fin(v) && v > 0 ? 'pos' : 'neg'}">${num(v, e)}</span>`).join(' ')}</p>
          <p class="small muted">Passing combinations (forward D × years): ${e.combos.map((c) => c[0] + 'D×' + c[1] + 'Y').join(', ')} · p vs drift ${b.p_drift} · p vs coin ${b.p_coin}</p>
          <span class="ss-id small" data-sid="${esc(e.series)}">Open the deep dive</span></td></tr>` : ''}`; }).join('') || '<tr><td colspan="10" class="muted">No windows at this filter.</td></tr>'}</tbody></table></div>${oddsNote(shown.some((e) => e.best.years === 10))}`;
  }

  function analogsView(el, meta, an, esc) {
    const L = String(st.path); const rows = [];
    for (const s of meta.series) {
      if (st.group !== 'All' && s.group !== st.group) continue;
      const a = an[s.id] && an[s.id][L]; if (!a || !a.length) continue;
      const within = a.filter((x) => x.dist <= st.dist);
      const f21 = within.map((x) => x.fwd[1]).filter(fin); const up = f21.filter((v) => v > 0).length;
      rows.push({ s, a, within, best: a[0], up, n21: f21.length, med21: stats(f21) });
    }
    rows.sort((a, b) => a.best.dist - b.best.dist);
    const pick = st.sort && rows.find((r) => r.s.id === st.sort);
    el.innerHTML = `<div class="ss-bar">${groupSeg(meta)}${seg('path', meta.paths.map((p) => [p, { 21: '1M', 42: '2M', 63: '3M' }[p] || p + 'd']), st.path, 'Path length')}
      ${seg('dist', [[0.1, '0.10'], [0.15, '0.15'], [0.2, '0.20'], [0.3, '0.30']], st.dist, 'Max distance')}</div>
      <div class="ss-lead">Shape matches of each instrument's last ${st.path} sessions (ending at its own last close, flagged when older than ${esc(meta.asof)}) against paths whose full ${Math.max(...meta.analog_fwd)}-session follow-up ended at least 252 observations earlier. Distance = 1 − correlation. Up to five non-overlapping matches. Forward windows can overlap.</div>
      <div class="tablewrap"><table class="grid"><thead><tr><th>Instrument</th><th class="num">Best distance</th><th class="num">Within cutoff</th><th>Closest analog</th><th class="num">Next 1M: up</th><th class="num">Next 1M median</th></tr></thead><tbody>
      ${rows.map((r) => `<tr><td><span class="ss-id" data-pick="${esc(r.s.id)}">${esc(r.s.id)}</span> <span class="small muted">${esc(r.s.group)} · through</span>${behind(r.s, meta, esc)}</td><td class="num">${r.best.dist.toFixed(3)}</td><td class="num">${r.within.length}/${r.a.length}</td>
        <td class="small">${esc(r.best.start)} → ${esc(r.best.end)}</td><td class="num">${r.n21 ? r.up + '/' + r.n21 : '—'}</td><td class="num ${r.med21 ? tone(r.med21.med) : ''}">${r.med21 ? fmt(r.med21.med, r.s) : '—'}</td></tr>
        ${pick && pick.s.id === r.s.id ? `<tr class="detail"><td colspan="6"><table class="grid"><thead><tr><th>Analog window</th><th class="num">Distance</th><th class="num" title="Standard deviation of path levels (log for prices) vs the latest path (ending ${esc(r.s.last)})">Size vs latest</th>${meta.analog_fwd.map((f) => `<th class="num">Next ${f}D</th>`).join('')}</tr></thead><tbody>
          ${r.a.map((x) => `<tr class="${x.dist > st.dist ? 'ss-faded' : ''}"><td>${esc(x.start)} → ${esc(x.end)}</td><td class="num">${x.dist.toFixed(3)}</td><td class="num">${x.amp == null ? '—' : x.amp.toFixed(2) + '×'}</td>${x.fwd.map((v) => `<td class="num ${tone(v)}">${fmt(v, r.s)}</td>`).join('')}</tr>`).join('')}</tbody></table>
          <span class="ss-id small" data-sid="${esc(r.s.id)}">Open the deep dive</span></td></tr>` : ''}`).join('') || '<tr><td colspan="6" class="muted">No analogs.</td></tr>'}
      </tbody></table></div>`;
  }

  // ---- Deep dive -----------------------------------------------------------------------------------------------
  function pathChart(d, s) {
    const ys = Object.keys(d.paths).map(Number).sort((a, b) => b - a); if (ys.length < 3) return '';
    const cur = ys[0] === +d.asof.slice(0, 4) ? ys[0] : null; const past = ys.filter((y) => y !== cur);
    const samples = [...new Set([5, 10, 20].map(n => Math.min(n, past.length)))];
    const lines = samples.map((n, j) => {
      const weeks = Array.from({ length: 52 }, (_, i) => past.slice(0, n).map(y => d.paths[y][i]).filter(fin));
      const sizes = weeks.map(v => v.length);
      const lo = Math.min(...sizes), hi = Math.max(...sizes);
      const label = (lo === hi ? hi : lo + '–' + hi) + 'Y average';
      return [label, weeks.map(v => v.length ? v.reduce((a, b) => a + b, 0) / v.length : null),
        ['#eb6834', '#6250d6', 'var(--muted)'][j]];
    });
    if (cur) lines.push(['now', d.paths[cur], 'var(--accent)']);
    const all = lines.flatMap((l) => l[1].filter(fin)); if (!all.length) return '';
    const lo = Math.min(0, ...all), hi = Math.max(0, ...all), W = 680, H = 220, Lm = 52, R = 10, T = 10, B = 22;
    const X = (i) => Lm + (i / 51) * (W - Lm - R), Y = (v) => T + (1 - (v - lo) / (hi - lo || 1)) * (H - T - B);
    const p = arr => arr.map((v, i) => fin(v) ? `${fin(arr[i - 1]) ? 'L' : 'M'}${X(i).toFixed(1)},${Y(v).toFixed(1)}` : '').join(' ');
    return `<svg viewBox="0 0 ${W} ${H}" style="width:100%;max-width:${W}px;height:auto"><line x1="${Lm}" x2="${W - R}" y1="${Y(0)}" y2="${Y(0)}" stroke="currentColor" opacity=".3"/>
      ${MON.map((m, i) => `<text x="${X(i * 52 / 12) + 2}" y="${H - 6}" font-size="10" fill="currentColor" opacity=".6">${m}</text>`).join('')}
      <text x="2" y="${T + 8}" font-size="10" fill="currentColor" opacity=".6">${fmt(hi, s, 1)}</text><text x="2" y="${H - B}" font-size="10" fill="currentColor" opacity=".6">${fmt(lo, s, 1)}</text>
      ${lines.map(([n, arr, c]) => `<path d="${p(arr)}" fill="none" stroke="${c}" stroke-width="${n === 'now' ? 2.2 : 1.4}"/>`).join('')}</svg>
      <div class="small">${lines.map(([n, , c]) => `<span style="color:${c}">■</span> ${n === 'now' ? cur + ' so far' : n}`).join(' &nbsp; ')} · cumulative from the prior year-end close, weekly. Ranges give years available per point.</div>`;
  }
  function deep(el, meta, esc, get) {
    const opts = meta.series.map((s) => `<option value="${esc(s.id)}">${esc(s.name)}</option>`).join('');
    const sid = st.sid || (meta.series.find((s) => s.id === 'USDJPY') || meta.series[0]).id;
    const s = meta.series.find((x) => x.id === sid) || meta.series.find((x) => x.id.toUpperCase() === sid.toUpperCase());
    const bar = `<div class="ss-bar"><label class="ss-f"><span>Instrument</span><input list="ssList" value="${esc(sid)}" data-sel="sid" style="min-width:180px"><datalist id="ssList">${opts}</datalist></label>
      ${seg('dh', meta.horizons.map((h) => [h, h + 'D']), st.dh, 'Forward')}</div>`;
    if (!s) { el.innerHTML = bar + '<div class="muted">Pick an instrument.</div>'; return; }
    el.innerHTML = bar + '<div class="muted">Loading…</div>';
    get('deep/' + slug(s.id) + '.json').then((d) => {
      if (!el.isConnected) return;
      if (d.asof !== meta.asof || d.id !== s.id) throw new Error('Seasonality edition changed. Refresh to reload all views.');
      const hi = meta.horizons.indexOf(st.dh); const w = d.windows[hi];
      const lbs = [3, 5, 10, 20, 40];
      const yrs = Object.keys(d.months).map(Number).sort((a, b) => b - a);
      el.innerHTML = bar + `<h3 style="margin:8px 0 2px">${esc(s.id)} <span class="muted small">${esc(s.name)} · ${esc(s.group)} · ${esc(s.unit)} · history from ${esc(s.first)} · through</span>${behind(s, meta, esc)}</h3>
        ${pathChart(d, s)}
        ${meta.sha256?.['deep/'+slug(s.id)+'.json'] ? `<div class="ss-month ss-lead">${monthEnd(d,s,meta,0,hi,w,20,esc)}</div>` : ''}
        <h3 style="margin:12px 0 4px">Enter at the ${esc(meta.asof)} close, hold ${st.dh} sessions</h3>
        <div class="tablewrap"><table class="grid"><thead><tr><th>Lookback</th><th class="num">Hit</th><th class="num">Median</th><th class="num">Average</th><th class="num">Luck</th></tr></thead><tbody>
        ${lbs.map((lb) => { const x = stats(w.slice(0, lb)); return x ? `<tr><td>${lb === 40 ? 'All (≤40Y)' : lb + 'Y'}${x.n < lb ? ' (' + x.n + ' usable)' : ''}</td><td class="num">${hitCell(x, x.n >= lb)}${lb === 10 ? nextTime(x.hit, x.n) : ''}</td><td class="num ${tone(x.med)}">${fmt(x.med, s)}</td><td class="num ${tone(x.avg)}">${fmt(x.avg, s)}</td><td class="num">${x.sign ? pctTxt(luck(x.hit, x.n)) : '—'}</td></tr>` : ''; }).join('')}</tbody></table></div>${oddsNote()}
        <div class="small" style="margin:6px 0;line-height:1.9">${w.map((v, j) => (fin(v) ? `<span style="display:inline-block;min-width:92px">${d.years[j]} <b class="${tone(v)}">${fmt(v, s)}</b></span>` : '')).join('')}</div>
        <h3 style="margin:12px 0 4px">Monthly moves by year</h3><div class="tablewrap"><table class="grid ss-heat"><thead><tr><th>Year</th>${MON.map((x) => `<th>${x}</th>`).join('')}</tr></thead><tbody>
        ${[3, 5, 10, 20].map((lb) => `<tr><td><b>≤${lb}Y med</b></td>${MON.map((_, c) => { const x = cellStats(d.months, c, lb); return x ? `<td style="${heat(x.med, s, 'med')}" title="${x.up}/${x.n} up"><b>${fmt(x.med, s, s.unit === 'bp' ? 0 : 2)}</b> <small>n=${x.n}</small></td>` : '<td></td>'; }).join('')}</tr>`).join('')}
        ${yrs.map((y) => `<tr><td>${y}</td>${d.months[y].map((v) => `<td style="${heat(v, s, 'med')}">${fin(v) ? fmt(v, s, s.unit === 'bp' ? 0 : 2) : ''}</td>`).join('')}</tr>`).join('')}</tbody></table></div>`;
    }).catch((e) => { el.innerHTML = bar + `<div class="card empty">${esc(e.message)}</div>`; });
  }

  // ---- render ------------------------------------------------------------------------------------------------
  function render(el, deps) {
    const { esc, active } = deps;
    const my = ++gen; const live = () => gen === my && active();
    stop();
    const get = edition(), opened = Date.now();
    const refresh = () => { if (live()) render(el, deps); };
    const recheck = () => {
      if (!live()) { stop(); return; }
      if (!document.hidden && Date.now() - opened >= 15 * 60000) refresh();
    };
    const timer = setInterval(recheck, 15 * 60000);
    document.addEventListener('visibilitychange', recheck);
    stop = () => { clearInterval(timer); document.removeEventListener('visibilitychange', recheck); };
    el.innerHTML = '<div class="muted">Loading seasonality…</div>';
    const odds = window.MacroDeskOdds?.load(deps.rpc);
    get('meta.json').then(async meta => {
      await odds;
      if (!live()) return;
      const read = name => get(name, meta);
      const calP = g => read('calendar_' + slug(g) + '.json');
      let ups, storiesRequest;
      const readStories = () => storiesRequest ||= (window.MacroDeskRead || fetch)(STORIES + '?t=' + Date.now(), { credentials: 'omit', cache: 'no-cache' }).then((r) => (r.ok ? r.json() : null)).catch(() => null);
      if (!live()) return;
      if (!meta.groups.some((g) => g.name === st.group) && st.group !== 'All') st.group = meta.groups.some((g) => g.name === 'FX') ? 'FX' : 'All';
      // A News link opens the deep dive of its market, the first of its tickers that this edition carries.
      const asked = wanted; wanted = null;
      const hit = asked && asked.find((id) => meta.series.some((s) => s.id === id));
      if (hit) Object.assign(st, { sid: hit, view: 'deep' });
      const draw = () => {
        if (!live()) return;
        el.innerHTML = `<div class="ss">${STYLE}${head(meta, esc)}<div class="ss-views">${VIEWS.map(([k, l]) => `<button data-view="${k}" class="${k === st.view ? 'active' : ''}">${l}</button>`).join('')}</div><div id="ssBody"></div></div>`;
        const body = el.querySelector('#ssBody');
        el.querySelector('[data-ss-refresh]').onclick = refresh;
        el.querySelectorAll('[data-view]').forEach((b) => (b.onclick = () => { st.view = b.dataset.view; draw(); }));
        if (!ups && (st.view === 'briefing' || st.view === 'upcoming')) {
          body.textContent = 'Loading upcoming dates…';
          read('upcoming.json').then(data => {
            if (!live() || !body.isConnected) return;
            ups = data;
            draw();
          }).catch(e => {
            if (!live() || !body.isConnected) return;
            body.innerHTML = 'Could not load upcoming dates. ' + esc(e.message) + ' <button type="button">Try again</button>';
            body.querySelector('button').onclick = draw;
          });
          return;
        }
        if (st.view === 'briefing') {
          briefing(body, meta, ups, null, esc);
          const complete = bt => {
            if (!live() || !body.isConnected) return;
            const open = new Set([...body.querySelectorAll('[data-compare][aria-expanded=true]')].map(x=>x.dataset.compare));
            briefing(body, meta, ups, bt, esc);
            for (const b of body.querySelectorAll('[data-compare]')) {
              if (open.has(b.dataset.compare)) toggleComparison(b, meta, ups, esc, read);
            }
          };
          read('bt.json').then(complete).catch(e => {
            if (!live() || !body.isConnected) return;
            complete({});
            body.insertAdjacentHTML('afterbegin', `<div class="pill missed">Walk-forward unavailable · ${esc(e.message)}</div>`);
          });
        }
        else if (st.view === 'commentary') {
          // The seasonal lines from each day's Takeaways edition (app.js reads the editions; this file has no database access).
          if (deps.commentary) deps.commentary(body, () => live() && body.isConnected);
          else body.innerHTML = '<div class="card empty">Commentary is not available here.</div>';
        }
        else if (st.view === 'upcoming') upcoming(body, meta, ups, esc);
        else if (st.view === 'multi') multi(body, meta, calP, esc);
        else if (st.view === 'align') align(body, meta, calP, esc);
        else if (st.view === 'analogs') {
          body.innerHTML = '<div class="muted">Loading…</div>';
          read('analogs.json').then(an => {
            if (live() && body.isConnected) analogsView(body, meta, an, esc);
          }).catch(e => { if (live() && body.isConnected) body.textContent = 'Analogs unavailable · ' + e.message; });
        }
        else if (st.view === 'signals') {
          if (!meta.signal_blocks) {
            signalFilter.next = 10;
            if (signalFilter.part > 2) signalFilter.part = 1;
          }
          const {part, next} = signalFilter, grouped = next > 10;
          body.className = 'ss-signals';
          body.textContent = 'Loading attention signals…';
          Promise.all([read(grouped ? 'signals_year.json' : 'signals_' + part + '.json'), readStories(),
            meta.signal_recent ? read('signals_recent.json') : null]).then(([doc, stories, recent]) => {
            if (!live() || !body.isConnected) return;
            const matches = grouped ? doc.hit === 80 && doc.agree === 3 && Array.isArray(doc.parts)
              && doc.parts.length === meta.signal_blocks.length
              && doc.parts.every((p, i) => p.part === meta.signal_blocks[i].part) : doc.part === part;
            if (doc.version !== 1 || doc.asof !== meta.asof || !matches || (recent && (recent.version !== 1 || recent.asof !== meta.asof)))
              throw new Error('Seasonality edition changed. Refresh to reload all views.');
            signalsView(body, meta, doc, stories, esc, draw, () => { storiesRequest = null; draw(); }, recent);
          }).catch(e => {
            if (!live() || !body.isConnected) return;
            body.innerHTML = 'Signals unavailable · ' + esc(e.message) + ' <button type="button">Try again</button>'
              + (grouped || part !== 1 ? ' <button type="button" data-first>Next 10 sessions</button>' : '');
            body.querySelector('button').onclick = draw;
            if (grouped || part !== 1) body.querySelector('[data-first]').onclick = () => {
              signalFilter.part = 1;
              signalFilter.next = 10;
              draw();
            };
          });
          return; // The scanner owns its controls independently of st.
        }
        else if (st.view === 'stories' || st.view === 'attention') {
          body.innerHTML = '<div class="muted">Loading…</div>';
          Promise.all([read('screen.json'), readStories()]).then(([sc, stories]) => {
            if (live() && body.isConnected) (st.view === 'attention' ? attentionView : storiesView)(body, meta, sc, stories, esc);
          }).catch(e => { if (live() && body.isConnected) body.textContent = 'Stories unavailable · ' + e.message + ' (the screen arrives with the next History run)'; });
        }
        else deep(body, meta, esc, read);
        wire(body);
        // Views that load more data re-wire once drawn.
        const mo = new MutationObserver(() => wire(body)); mo.observe(body, { childList: true });
      };
      const wire = (body) => {
        body.querySelectorAll('.seg[data-k] button').forEach((b) => (b.onclick = () => {
          const k = b.parentElement.dataset.k; const v = b.dataset.v; st[k] = isNaN(+v) ? v : +v; draw();
        }));
        body.querySelectorAll('[data-sel]').forEach((x) => (x.onchange = () => { const k = x.dataset.sel; st[k] = k === 'sid' ? x.value.trim() : +x.value; draw(); }));
        body.querySelectorAll('.ss-id[data-sid]').forEach((x) => (x.tabIndex = 0, x.setAttribute('role', 'button'), x.onclick = () => { st.sid = x.dataset.sid; st.view = 'deep'; st.dh = st.h; draw(); }));
        body.querySelectorAll('[data-compare]').forEach(b => b.onclick = () => toggleComparison(b,meta,ups,esc,read));
        body.querySelectorAll('.ss-id[data-pick]').forEach((x) => (x.tabIndex = 0, x.setAttribute('role', 'button'), x.onclick = () => { st.sort = st.sort === x.dataset.pick ? null : x.dataset.pick; draw(); }));
      };
      draw();
    }).catch(e => {
      if (!live()) return;
      el.innerHTML = `<div class="card empty" role="alert">Could not load Seasonality. <button data-ss-refresh>Retry</button></div>`;
      el.querySelector('[data-ss-refresh]').onclick = refresh;
    });
  }

  const aim = (ids) => { wanted = ids?.length ? ids : null; };
  window.MacroDeskSeasonality = { render, aim, shown: () => (st.view === 'deep' ? st.sid : ''), _test: { storiesView, attentionView, stats, luck, passLuck, dueClose, breadth, signMasks, disjoint, monthEnd,
    signalDefaults, signalDefault, signalRule, signalRows, signalNearby, signalDetail, signalsView } };
})();
