/* Macro Desk — Asia flows tab (16 Dec 2026). Daily and weekly portfolio flows for Korea, Taiwan, Hong Kong, Vietnam, the Philippines, India and Japan in
   USD mn, each against its own history (rolling sums, percentiles, YTD vs last year, the currency over the same
   window). The GitHub job asiaflows/build.py publishes to the asiaflows-data branch; this file only reads and draws.
   Owner's rule: no raw level on its own. app.js calls MacroDeskAsiaFlows.render(el, deps). */
(() => {
  const ON = false; // Asia flows scanner preview only until the owner reviews the test.
  const URL_ = 'https://raw.githubusercontent.com/mayank201181/Claudemacrotrades/asiaflows-data/';
  let data = null; let dataAt = 0; let gen = 0; const open = new Set(['kr_foreign_kospi']);
  const looks = ['1Y', '2Y', '5Y', '10Y', '20Y', 'Max'];
  let look = 'Max', ranks;
  const day = new Intl.DateTimeFormat('en-GB', {day:'numeric', month:'short', year:'numeric', timeZone:'UTC'});
  const iso = d => typeof d === 'string' && Number.isFinite(dayMs(d));
  const date = d => iso(d) ? day.format(new Date(d)) : '—';
  const dates = text => text.replace(/\b\d{4}-\d\d-\d\d\b/g, date);
  function shorter(first, end, span) {
    if (span === 'Max') return false;
    const d = new Date(end), month = d.getUTCMonth();
    d.setUTCFullYear(d.getUTCFullYear() - parseInt(span));
    if (d.getUTCMonth() !== month) d.setUTCDate(0);
    return first > d.toISOString().slice(0, 10);
  }

  const fin = (v) => v != null && Number.isFinite(Number(v));
  const usd = (v) => (!fin(v) ? '—' : Math.abs(v) >= 1000 ? `${v > 0 ? '+' : ''}${(v / 1000).toFixed(2)}bn` : `${v > 0 ? '+' : ''}${v && Math.abs(v) < 1 ? v.toFixed(2) : Math.round(v)}m`);
  const tone = (v) => (!fin(v) || v === 0 ? '' : v > 0 ? 'color:var(--pos)' : 'color:var(--neg)');
  async function get(file, signal) {
    const res = await fetch(URL_ + file + '?t=' + Math.floor(Date.now() / 600000), {
      credentials: 'omit', cache: 'no-cache', redirect: 'error', referrerPolicy: 'no-referrer', signal,
    });
    if (!res.ok) throw Error('HTTP ' + res.status);
    return res.json();
  }

  function ordinal(pct) {
    if (!Number.isFinite(pct) || pct < 0 || pct > 100) return '—';
    const n = Math.floor(pct);
    return n + (n >= 11 && n <= 13 ? 'th' : ({1:'st', 2:'nd', 3:'rd'}[n % 10] || 'th'));
  }

  // A revision to a single sum must suppress that badge even on the same date.
  function ranked(p, esc, label, span, amount, legacy, previous = null) {
    const line = ranks?.[p.id], h = line?.windows?.[span];
    const matches = Number.isFinite(amount) && iso(p.as_of) && line?.as_of === p.as_of && h?.sum === amount &&
      (p.freq !== 'weekly' || span !== 1 || p.sum_short === p.last);
    const size = matches && Number.isFinite(h.size) && h.size >= 0 ? h.size : null;
    const pct = size != null && amount !== 0 ? h.pct?.[look] : null;
    const valid = ordinal(pct) !== '—';
    const badge = size != null ? `${size.toFixed(1)}x usual, ${ordinal(pct)}` : '—';
    const rare = valid && pct >= 90 ? ' asf-rare' + (pct >= 99 ? ' asf-rarest' : '') : '';
    const fallback = !valid && fin(legacy) ? `<small class="asf-live">live pct ${Number(legacy)}</small>` : '';
    const length = span + (p.freq === 'weekly' ? '-week' : '-day');
    const name = `${p.name}, ${length} flow, ${usd(amount)} USD, ${valid ? badge + ' percentile, ' + look : 'no history rank'}. Open flow history`;
    return `<td class="num" data-label="${label}"><button type="button" class="asf-cell" data-window="${span}"
      aria-haspopup="dialog" aria-label="${esc(name)}"><span style="${tone(amount)}">${usd(amount)}</span>
      <small class="asf-rank${rare}">${badge}</small>${fallback}</button>${fin(previous) ? `<div class="small muted">prev ${usd(previous)}</div>` : ''}</td>`;
  }

  // Freshness is decided by the job against each publisher's own calendar (latest session it should have printed,
  // exchange holidays and observed closed days); the file itself is stale when the job has not run for 12 hours.
  function fresh(p, builtAt) {
    if (!p.as_of) return { ok: false, txt: 'no data' };
    const age = Date.now() - Date.parse(builtAt);
    if (!(age >= 0 && age < 12 * 3600 * 1000)) return { ok: false, txt: `${p.as_of} (build outside last 12h)` };
    if ((p.next_print_at && !(Date.now() < Date.parse(p.next_print_at))) || (p.cash_share && !(Date.now() < Date.parse(p.cash_expires_at)))) {
      return { ok: false, txt: `${p.as_of} (new print due)` };
    }
    if (p.id?.startsWith('in_fpi_') && contextRows(p).some(m => !(Date.now() < stampMs(m.expires_at)))) {
      return { ok: false, txt: `${p.as_of} (new report due)` };
    }
    return p.overdue ? { ok: false, txt: `${p.as_of}, ${p.overdue} behind` } : { ok: true, txt: p.as_of };
  }

  // Lines the reader can tick under a chart: key, daily name, weekly name (null = no such line), colour. The choice
  // holds for every chart and is remembered on the device.
  const LINES = [['s5', '5-day', null, '#d98200'], ['s10', '10-day', '2-week', '#8c6bd1'], ['mid', '20-day', '4-week', 'var(--accent)'],
    ['m3', '3-month', '3-month', '#2f7ed8'], ['m6', '6-month', '6-month', '#c2489b'], ['y1', '1-year', '1-year', '#a07a35'],
    ['ytd', 'YTD', 'YTD', 'currentColor']];
  let picked = new Set(['mid']);
  const lineValues = (p, key) => (key === 'mid' ? p.hist?.mid : p.hist?.sums?.[key]);
  const lineName = (p, line) => (p.freq === 'weekly' ? line[2] : line[1]);
  const lines = (p) => (p.hist?.d ? LINES.filter((l) => lineName(p, l) && lineValues(p, l[0])?.length === p.hist.d.length) : []);
  function picks(p) {
    const all = lines(p);
    if (!all.length || p.hist.d.length < 3) return '';
    return `<fieldset class="asf-picks"><legend>Rolling sums</legend>${all.map((l) => {
      const last = lineValues(p, l[0]).at(-1);
      return `<label><input type="checkbox" data-line="${l[0]}"${picked.has(l[0]) ? ' checked' : ''}><span class="asf-key" style="background:${l[3]}"></span>${lineName(p, l)} <span class="muted">${fin(last) ? usd(last) : 'n/a'}</span></label>`;
    }).join('')}</fieldset>`;
  }

  // Bars = each day's (week's) net flow; lines = the ticked rolling sums, sharing the right-hand scale.
  function chart(p) {
    const h = p.hist; if (!h || !h.d || h.d.length < 3) return '<span class="muted small">No history yet.</span>';
    const phone = window.innerWidth <= 760, W = phone ? 400 : 680, H = phone ? 230 : 210, L = 52, R = 52, T = 10, B = 22, n = h.d.length;
    const bw = Math.max(1, (W - L - R) / n - 0.6);
    const X = (i) => L + (i / Math.max(1, n - 1)) * (W - L - R - bw);
    const on = lines(p).filter((l) => picked.has(l[0]));
    const vs = h.v.filter(fin), ms = on.flatMap((l) => lineValues(p, l[0]).filter(fin));
    // The chart has one zero guide. Both scales must cross it at the same height.
    const vhi = Math.max(0, ...vs.map(Math.abs)), mhi = Math.max(0, ...ms.map(Math.abs));
    const scale = (max) => (v) => T + (1 - v / (max || 1)) * (H - T - B) / 2;
    const Y = scale(vhi), Ym = scale(mhi);
    const bars = h.v.map((v, i) => (fin(v) ? `<rect x="${X(i).toFixed(1)}" y="${Math.min(Y(v), Y(0)).toFixed(1)}" width="${bw.toFixed(1)}" height="${Math.abs(Y(v) - Y(0)).toFixed(1)}" fill="${v >= 0 ? 'var(--pos)' : 'var(--neg)'}" opacity=".55"/>` : '')).join('');
    const curves = on.map((l) => {
      let path = '', pen = false;
      lineValues(p, l[0]).forEach((v, i) => { if (fin(v)) { path += `${pen ? 'L' : 'M'}${(X(i) + bw / 2).toFixed(1)},${Ym(v).toFixed(1)} `; pen = true; } else pen = false; });
      return `<path d="${path}" fill="none" stroke="${l[3]}" stroke-width="1.8"/>`;
    }).join('');
    const marks = []; h.d.forEach((d, i) => { if (i && d.slice(0, 7) !== h.d[i - 1].slice(0, 7) && (p.freq === 'weekly' ? d.slice(5, 7) === '01' : ['01', '04', '07', '10'].includes(d.slice(5, 7)))) marks.push([i, d.slice(0, 7)]); });
    return `<svg viewBox="0 0 ${W} ${H}" style="width:100%;max-width:${W}px;height:auto" role="img">
      <line x1="${L}" x2="${W - R}" y1="${Y(0)}" y2="${Y(0)}" stroke="currentColor" opacity=".35"/>
      ${marks.map(([i, m]) => `<line x1="${X(i)}" x2="${X(i)}" y1="${T}" y2="${H - B}" stroke="currentColor" opacity=".08"/><text x="${X(i) + 2}" y="${H - 6}" font-size="10" fill="currentColor" opacity=".6">${m}</text>`).join('')}
      ${bars}${curves}
      <text x="2" y="${T + 8}" font-size="10" fill="currentColor" opacity=".6">${usd(vhi)}</text><text x="2" y="${H - B}" font-size="10" fill="currentColor" opacity=".6">${usd(-vhi)}</text>
      ${ms.length ? `<text x="${W - 2}" y="${T + 8}" text-anchor="end" font-size="10" fill="currentColor" opacity=".6">${usd(mhi)}</text><text x="${W - 2}" y="${H - B}" text-anchor="end" font-size="10" fill="currentColor" opacity=".6">${usd(-mhi)}</text>` : ''}
    </svg><div class="small"><span style="color:var(--pos)">■</span>/<span style="color:var(--neg)">■</span> ${p.freq === 'daily' ? 'daily' : 'weekly'} net (left scale)${on.length ? ` &nbsp; rolling sums (right scale${on.length > 1 ? ', shared' : ''})` : ''}</div>`;
  }

  function cashShares(p, esc, f) {
    // Only the venue set that runs to the latest print: the KRX-only regime ended in February 2025.
    const groups = (p.cash_share || []).filter((g) => g.end === p.as_of);
    if (!groups.length) return '';
    // A newer print being due does not make a dated ratio wrong: show it with its date and say what is due.
    const lines = groups.map((g) => {
      const known = g.windows.filter((w) => fin(w.share) && fin(w.pct));
      return `<div><b>${esc(g.venue)} · ${esc(g.first)} to ${esc(g.end)}</b></div>` + (known.length ? known.map((w) =>
        `<div>${esc(w.days)}d from ${esc(w.start)} · <b>${w.share > 0 ? '+' : ''}${(100 * w.share).toFixed(3)}%</b> · pct ${esc(w.pct)} · ${esc(w.valid)}/${esc(w.possible)} windows</div>`).join('')
        : '<div>The exchange’s turnover table did not load in this run, so there is no ratio. The flows above are complete.</div>');
    }).join('');
    const basis = p.ccy === 'PHP'
      ? 'PSE daily net in PHP thousands ÷ total market value in the same units, including blocks and odd lots. Daily rows from up to 14 weekly reports. Activity percentages cross-checked.'
      : p.ccy === 'TWD'
      ? 'BFI82U incl. foreign dealers ÷ FMTQIK trade value. Regular, odd-lot, after-hours fixed and block trades. No auctions or tenders.'
      : 'All 12 investor groups’ gross purchases on this board. KRX alone before Nextrade, both venues required thereafter.';
    return `<div class="small" style="max-width:38rem;white-space:normal">
      <b>Foreign net / cash turnover · ${esc(p.ccy)}</b> · ${f.ok ? esc(f.txt) : `<span class="pill missed">${esc(f.txt)}</span>`}
      ${lines}
      <p class="note">${basis} Ratios use local sums, with no FX or hedge adjustment. They do not measure spot settlement.
      Percentiles use complete windows within each venue regime. Gaps and single-window samples have no comparison.</p>
    </div>`;
  }

  // Each publication has its own cutoff. Cash conversion can be unavailable
  // on a day when a local balance or futures position is already final.
  const comparisons = {
    tx: ['tw_foreign', 'TAIFEX · TAIEX futures (TX)', 'Contracts', 0, { contracts: 'Foreign net OI' }],
    hk_balance: ['hk_southbound', 'HKMA · Aggregate balance', 'HKD bn', 3, { hkd_bn: 'Close' }],
    hibor_sofr: ['hk_southbound', '1M HIBOR − overnight SOFR', 'bp', 2, { bp: 'Spread' }],
    hibor_sofrai: ['hk_southbound', '1M HIBOR − 30d compounded SOFR', 'bp', 2, { bp: 'Spread' }],
    in_equity: ['in_fpi_equity', 'NSDL · FPI equity', 'USD mn', 2, { secondary: 'Secondary', primary: 'Primary & others' }],
    in_debt: ['in_fpi_debt', 'NSDL · FPI debt', 'USD mn', 2, { far: 'FAR', general: 'General limit', vrr: 'VRR' }],
  };
  const contextNotes = {
    tw_foreign: 'Foreign and Mainland investors’ long minus short open contracts. Standard TX only. A position can change at expiry.',
    hk_southbound: 'HKAB fixing and NY Fed rates use the same effective date. Overnight SOFR prints the next US business day. The 30-day average is backward-looking. Hong Kong and Stock Connect holidays can differ.',
    in_fpi_equity: 'Confirmed trades by trading day. NSDL prints them in the next session’s report, so its own date is one session later. Secondary covers the stock exchange. Primary & others includes off-exchange activity.',
  };
  const dayMs = (s) => /^\d{4}-\d{2}-\d{2}$/.test(s) && Number.isFinite(Date.parse(s)) &&
    new Date(s).toISOString().slice(0, 10) === s ? Date.parse(s) : NaN;
  const stampMs = (s) => /(?:Z|[+-]\d{2}:\d{2})$/.test(s) ? Date.parse(s) : NaN;
  const contextRows = p => Array.isArray(p.context)
    ? p.context.filter(x => typeof x?.id === 'string' && Object.hasOwn(comparisons, x.id) && comparisons[x.id][0] === p.id) : [];

  function contextItem(p, item, builtAt) {
    const [, title, unit, digits, labels] = comparisons[item.id];
    const start = `<section data-context="${item.id}"><b>${title}</b>`;
    const notice = text => `${start}<div class="asf-notice">${text}</div></section>`;
    const d = dayMs(item.as_of), base = dayMs(item.compared_to), expected = dayMs(item.expected);
    const now = Date.now(), built = stampMs(builtAt), issued = stampMs(item.available_at), expires = stampMs(item.expires_at);
    const date = Number.isFinite(d) ? ` · ${item.as_of}` : '';
    const due = Number.isFinite(expected) ? ` · due ${item.expected}` : '';
    const next = dayMs(item.next_as_of);
    const overdue = now >= expires && next > expected ? next : expected;
    // Past its cutoff a complete report keeps its dated numbers, under a line naming the print that is due.
    let late = now - built >= 12 * 3600000 ? `STALE${date} · last update over 12 hours ago` : '';
    if (d < overdue && (item.status === 'behind' || now >= expires)) {
      const lag = (overdue - d) / 86400000;
      late = `STALE by ${lag} day${lag > 1 ? 's' : ''}${date} · due ${overdue === next ? item.next_as_of : item.expected}`;
      if (item.status !== 'current') return notice(late);
    }
    if (!late && now >= expires) late = `STALE${date} · newer print due`;
    if (item.status === 'blocked') return notice(`Source refused access${due}`);
    if (item.status === 'comparison_unavailable') return notice(`Weekly comparison unavailable${date}`);
    if (item.status !== 'current') return notice(`Unavailable${due}`);
    if (!(now >= built)) return notice(`Unavailable${date}`);
    const keys = Object.keys(labels);
    const finite = n => Number.isFinite(n) && Math.abs(n) < 1e9 && (digits || Number.isInteger(n));
    if (!(issued <= built && d === expected && d <= issued && issued - d <= 7 * 86400000 &&
          expires - issued <= 21 * 86400000 &&
          d - base >= 7 * 86400000 && d - base <= 21 * 86400000 &&
          Object.keys(item.metrics || {}).length === keys.length &&
          keys.every(k => finite(item.metrics?.[k]?.value) && finite(item.metrics?.[k]?.change)))) {
      return notice(`Incomplete report${date}`);
    }
    if (item.id.startsWith('in_') && (p.as_of !== item.as_of || p.expected !== item.expected || p.overdue !== 0 ||
        !Number.isFinite(p.last) || Math.abs(keys.reduce((v, k) => v + item.metrics[k].value, 0) - p.last) > 0.011)) {
      return notice(`Unmatched NSDL report${date}`);
    }
    const number = (v, sign = true) => v.toLocaleString('en-US', {
      signDisplay: sign ? 'exceptZero' : 'auto', minimumFractionDigits: digits, maximumFractionDigits: digits,
    });
    return `${start}${late ? `<div class="asf-notice">${late}</div>` : ''}<dl><dt>${unit}</dt><dd>${item.as_of}</dd><dd>Δ vs ${item.compared_to}</dd>
      ${keys.map(k => `<dt>${labels[k]}</dt><dd>${number(item.metrics[k].value, k !== 'hkd_bn')}</dd>
        <dd>${number(item.metrics[k].change)}</dd>`).join('')}</dl></section>`;
  }

  function contextBlock(ps, builtAt) {
    if (ps.some(p => p.id === 'kr_foreign_kospi')) {
      return '<p class="note">Foreign KOSPI 200 futures positions unavailable. Public KRX data shows investor trading and market-wide open interest separately.</p>';
    }
    const rows = ps.flatMap(p => contextRows(p).map(item => contextItem(p, item, builtAt)));
    if (!rows.length) return '';
    const note = ps.map(p => contextNotes[p.id]).find(Boolean);
    return `<div class="asf-context">${rows.join('')}</div>${note ? `<p class="note">${note}</p>` : ''}`;
  }

  const COLS = { daily: ['Latest day', '5d', '20d', '60d'], weekly: ['Latest week', '4w', '13w'] };

  function row(p, esc, builtAt) {
    const f = fresh(p, builtAt); const isOpen = open.has(p.id);
    const weekly = p.freq === 'weekly', cols = COLS[p.freq] || COLS.daily, total = cols.length + 3;
    if (p.error) return `<tr><td><b>${esc(p.name)}</b></td><td colspan="${total - 1}" class="muted small">Unavailable this run: ${esc(p.error)}</td></tr>`;
    const fxDates = p.fx_window_start && p.fx_window_end ? `${esc(p.fx_window_start)} to ${esc(p.fx_window_end)}` : 'FX dates unavailable';
    const fxs = p.fx_sign ? (fin(p.fx_chg_mid) ? `<td class="num" data-label="${esc(p.ccy)} per USD" title="Positive means ${esc(p.ccy)} weakened against USD">${p.fx_chg_mid > 0 ? '+' : ''}${p.fx_chg_mid.toFixed(2)}%<div class="small muted">${fxDates}</div></td>` : `<td class="num" data-label="${esc(p.ccy)} per USD">—</td>`) : '<td class="num muted asf-nofx">n/a</td>';
    const rank = ranks?.[p.id];
    const from = rank?.as_of === p.as_of && iso(p.as_of) && iso(rank.first) && rank.first <= p.as_of &&
      (look === 'Max' || shorter(rank.first, p.as_of, look)) ?
      `<div class="small muted">${look === 'Max' ? 'Since ' : 'Only since '}${date(rank.first)}</div>` : '';
    const ytd = !fin(p.ytd) ? 'YTD unavailable' : fin(p.ytd_prev)
      ? `YTD ${usd(p.ytd)}, same point last year ${usd(p.ytd_prev)}` : 'No comparison, prior YTD unavailable';
    // Earlier summaries omit the prior-year caveat. Their chart tail can supply
    // the preceding five sessions, but cannot stand in for full rank history.
    // The short live-history ranks remain on the cells that need them. Keep the
    // independent monthly BoK comparison, streak, FX and YTD text intact.
    let read = (p.read || '').replace(/ \((?:\d+(?:st|nd|rd|th)|n\/a) pct(?: since \d{4}-\d\d)?\)/g, '');
    if (!fin(p.ytd_prev)) read = read.replace(/; YTD [+-]?\d+(?:\.\d+)?(?:m|bn)(?=\.|$)/, '. No comparison, prior YTD unavailable');
    if (!p.fx_window_start || !p.fx_window_end) {
      read = read.replace(/\. [A-Z]{3} (?:weakened|strengthened) [\d.]+% vs USD over the same \d+ (?:days|weeks).*$/, '');
    }
    const tail = !fin(p.pct_short) && p.n_short === 5 && fin(p.sum_short) ? (p.hist?.v || []).slice(-10, -5) : [];
    const previous = tail.length === 5 && tail.every(fin) ? tail.reduce((a, b) => a + b, 0) : null;
    const timing = weekly ? 'Week ending Saturday. The MOF classification of investment funds changed in January 2014. ' : '';
    const sums = [[1, p.last, p.pct_last], [weekly ? 4 : 20, p.sum_mid, p.pct_mid], [weekly ? 13 : 60, p.sum_long, p.pct_long]];
    if (!weekly) sums.splice(1, 0, [5, p.sum_short, p.pct_short, previous]);
    return `<tr class="click" data-id="${esc(p.id)}"><td><b>${esc(p.name)}</b><div class="muted small">${esc(p.country)} · ${esc(p.freq)} · ${p.fx_sign > 0 ? `positive = inflow for ${esc(p.ccy)}` : p.fx_sign < 0 ? `positive = outflow from ${esc(p.ccy)}` : 'domestic investor'}</div>${from}</td>
      <td class="small" data-label="As of"${p.expected ? ` title="Latest print expected ${date(p.expected)}"` : ''}>${f.ok ? esc(dates(f.txt)) : `<span class="pill missed">${esc(dates(f.txt))}</span>`}</td>
      ${sums.map((args, i) => ranked(p, esc, cols[i], ...args)).join('')}${fxs}</tr>
      <tr class="asf-read"><td colspan="${total}" class="small muted" style="border-top:0;padding-top:0">${esc(read || '')}${p.backlog ? ` · still filling history (${p.backlog} ${p.id === 'ph_foreign' ? 'weeks' : 'days'} to go)` : ''}${p.warning ? ` · <span class="pill missed">${esc(p.warning)}</span>` : ''}</td></tr>
      ${isOpen ? `<tr class="detail"><td colspan="${total}">${cashShares(p, esc, f)}<div class="asf-chart" data-chart="${esc(p.id)}">${chart(p)}</div>${picks(p)}<p class="note">${timing}${esc(p.why)} Live history since ${date(p.hist_start)} (${esc(p.n_obs ?? '—')} ${weekly ? 'weeks' : 'days'}${p.missing ? `, ${esc(p.missing)} missing` : ''}). ${ytd}. <span class="muted">Source <a href="${esc(p.url)}" target="_blank" rel="noopener">${esc(p.source)}</a>.</span></p></td></tr>` : ''}`;
  }

  const INTRO = 'The multiple compares the sum with the usual absolute sum over the previous year. The rank compares this multiple with past windows of the same length and direction. A dash means no matching rank. “Live pct” uses the shorter tab history and ranks the dollar sum from most negative to most positive. In this table positive FX means the local currency weakened. In the history sheet positive means it strengthened. The table’s 20-session or 4-week FX move uses completed New York closes on or before each endpoint, up to five calendar days earlier. Older conversions use next-day opens. Positive buying abroad is an outflow. Other measures show changes from one week earlier, rolling back for holidays.';

  let expiry, resume;
  function render(el, deps) {
    clearTimeout(expiry);
    if (resume) {
      document.removeEventListener('visibilitychange', resume);
      window.removeEventListener('pageshow', resume);
    }
    const { esc, active, store = () => null } = deps;
    try {
      const saved = JSON.parse(store('asiaflowsSums'));
      if (Array.isArray(saved)) picked = new Set(saved.filter((k) => LINES.some((l) => l[0] === k)));
    } catch { /* keep the current choice */ }
    const my = ++gen; const live = () => gen === my && active();
    const preview = ON || new URLSearchParams(location.search).get('flowscan') === '1';
    let scanner, paintScan;
    const expandedScan = new Set();
    const draw = () => {
      if (!live() || !data) return;
      const builtAt = data.built_at;
      const selected = el.contains(document.activeElement) && document.activeElement.closest('.asf-cell');
      const expanded = el.querySelector('.asf-about')?.open;
      const focused = el.contains(document.activeElement) && document.activeElement.dataset.scanKey;
      const built = new Date(data.built_at).toLocaleString('en-GB', { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit', timeZone: 'Asia/Singapore' });
      const countries = [...new Set(data.series.map((p) => p.country))];
      const head = (fq) => `<th>Flow</th><th>As of</th>${(COLS[fq] || COLS.daily).map((c) => `<th class="num">${c}</th>`).join('')}<th class="num" title="Local currency per USD, using completed closes at or before the middle window endpoints">${fq === 'daily' ? 'FX, 20d' : 'FX, 4w'}</th>`;
      el.innerHTML = `
        <p class="note">Net buying in USD. Tap a sum for similar flows and what followed, or the row for a chart. Ranks compare buying with buying and selling with selling. The 90th and 99th percentiles are highlighted.</p>
        <details class="note asf-about" ${expanded ? 'open' : ''}><summary>How to read this</summary>${INTRO}</details>
        <div class="toolbar asf-toolbar" style="margin-top:6px"><span class="muted small">${data.series.length} flows · built ${esc(built)} SGT${data.errors && data.errors.length ? ` · <span class="pill missed">failed this run: ${esc(data.errors.join(', '))}</span>` : ''}</span> <button id="afRefresh" class="ghost small">Refresh</button></div>
        <div class="asf-compare"><span class="muted small">Lookback</span>
          <div role="group" aria-label="Lookback" class="seg">${looks.map(l => `<button type="button" data-look="${l}" aria-pressed="${l === look}" class="${l === look ? 'active' : ''}">${l}</button>`).join('')}</div>
          <span class="small warn" role="status"></span></div>
        ${preview ? '<div class="asf-scan-slot"></div>' : ''}
        ${countries.map((c) => { const ps = data.series.filter((p) => p.country === c); const fq = ps[0].freq;
          return `<h3 style="margin:14px 0 4px">${esc(c)}</h3><div class="tablewrap asf-grid${fq === 'weekly' ? ' asf-weekly' : ''}"><table class="grid"><thead><tr>${head(fq)}</tr></thead><tbody>${ps.map((p) => row(p, esc, data.built_at)).join('')}</tbody></table></div>${contextBlock(ps, data.built_at)}`; }).join('')}
        ${(data.gaps || []).map((g) => `<p class="note muted small">Not shown: ${esc(g)}</p>`).join('')}`;
      el.querySelector('#afRefresh').onclick = () => { data = ranks = null; render(el, deps); };
      const choose = choice => { look = choice; draw(); };
      el.querySelectorAll('[data-look]').forEach(btn => btn.onclick = () => {
        choose(btn.dataset.look);
        el.querySelector('[data-look="' + look + '"]').focus({preventScroll:true});
      });
      el.querySelectorAll('tr.click[data-id]').forEach((tr) => (tr.onclick = () => { const id = tr.dataset.id; open.has(id) ? open.delete(id) : open.add(id); draw(); }));
      // A delayed rank, publisher cutoff or lookback change can replace the original button.
      const restoreCell = btn => {
        const id = btn.closest('tr').dataset.id, cell = btn.closest('td').cellIndex;
        const row = [...el.querySelectorAll('tr.click[data-id]')].find(r => r.dataset.id === id);
        row?.cells[cell]?.querySelector('button')?.focus({preventScroll:true});
      };
      if (selected) restoreCell(selected);
      const openSheet = async (btn, p, horizon, restore, scanRow) => {
        if (btn.hasAttribute('aria-busy')) return;
        btn.setAttribute('aria-busy', 'true');
        try {
          const mod = await import('./asiaflows-history.js');
          if (!live() || document.querySelector('.asf-sheet[open]')) return;
          mod.open({p, horizon, look:scanRow ? 'Max' : look, looks, choose, get, ordinal, usd, iso, date, dates, shorter,
            restore, scanRow, fresh: () => fresh(p, builtAt)});
        } catch {
          if (live()) el.querySelector('.asf-compare [role="status"]').textContent = 'History unavailable. Try again.';
        } finally { btn.removeAttribute('aria-busy'); }
      };
      el.querySelectorAll('.asf-cell').forEach(btn => btn.onclick = e => {
        e.stopPropagation();
        const p = data.series.find(row => row.id === btn.closest('tr').dataset.id);
        openSheet(btn, p, Number(btn.dataset.window), () => restoreCell(btn));
      });
      if (preview) {
        const focus = key => [...el.querySelectorAll('[data-scan-key]')].find(b => b.dataset.scanKey === key)
          ?.focus({preventScroll:true});
        const show = (btn, p, row) => openSheet(btn, p, row.window, () => focus(btn.dataset.scanKey), row);
        paintScan = () => {
          if (!live() || !scanner) return;
          try {
            scanner.panel(el, scanner.file, data, {date, iso, usd, fresh, show, expanded:expandedScan});
            if (focused) focus(focused);
          } catch {
            el.querySelector('.asf-scan-slot')?.replaceChildren();
            el.querySelectorAll('.asf-scan-marks').forEach(m => m.remove());
          }
        };
        paintScan();
      }
      // Redraw only the charts, so the page keeps its place and the box keeps focus.
      el.querySelectorAll('.asf-picks input').forEach((box) => (box.onchange = () => {
        box.checked ? picked.add(box.dataset.line) : picked.delete(box.dataset.line);
        store('asiaflowsSums', JSON.stringify([...picked]));
        el.querySelectorAll('.asf-picks input').forEach((x) => { x.checked = picked.has(x.dataset.line); });
        el.querySelectorAll('.asf-chart').forEach((c) => { c.innerHTML = chart(data.series.find((p) => p.id === c.dataset.chart)); });
      }));
      clearTimeout(expiry);
      const now = Date.now();
      const due = [Date.parse(data.built_at) + 12 * 3600000, ...data.series.flatMap(p => [Date.parse(p.cash_expires_at), Date.parse(p.next_print_at)]),
        ...data.series.flatMap(p => contextRows(p).map(item => stampMs(item.expires_at)))];
      const next = Math.min(...due.filter(t => t > now));
      if (Number.isFinite(next)) expiry = setTimeout(draw, next - now);
    };
    resume = () => { if (!document.hidden) draw(); };
    document.addEventListener('visibilitychange', resume);
    window.addEventListener('pageshow', resume);
    if (preview) {
      // Never block the underlying table or expose a prior edition on failure.
      Promise.all([import('./asiaflows-scan.js'), get('flows_scan.json', window.AbortSignal?.timeout?.(8000))])
        .then(([{panel}, file]) => {
          if (!live()) return;
          scanner = {panel, file};
          paintScan?.();
        }).catch(() => {});
    }
    if (data && Date.now() - dataAt < 30 * 60 * 1000) return draw();
    el.innerHTML = '<div class="muted">Loading Asia flows…</div>';
    // An unavailable supplement must never hold up the live edition.
    data = ranks = null;
    get('flows_rank.json', window.AbortSignal?.timeout?.(8000)).then(d => {
      if (live() && d?.version === 1 && d.lines) { ranks = d.lines; draw(); }
    }).catch(() => {});
    get('asiaflows.json')
      .then((d) => { if (live()) { data = d; dataAt = Date.now(); draw(); } })
      .catch((e) => { if (live()) el.innerHTML = `<div class="card empty">Could not load Asia flows: ${esc(e.message || e)}</div>`; });
  }

  window.MacroDeskAsiaFlows = { render, fresh };
})();
