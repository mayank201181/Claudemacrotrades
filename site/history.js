// Only imported by the signed-in History view. Data stays in page memory, never Web Storage.
(() => {
  'use strict';
  const style = document.createElement('link');
  style.rel = 'stylesheet';
  style.href = './history.css';
  style.onload = () => window.MacroDeskHealth?.revealTab?.();
  document.head.append(style);

  const periods = { '1M': 1, '3M': 3, '6M': 6, '1Y': 12, '2Y': 24, '5Y': 60, '10Y': 120, '20Y': 240, Max: 0 };
  const pageSize = 50;
  const blockedNote = 'blocked: source refuses cloud IPs';
  const datesBack = (to, months) => {
    const [year, month, day] = to.split('-').map(Number);
    const d = new Date(Date.UTC(year, month - months, 0));
    d.setUTCDate(Math.min(day, d.getUTCDate()));
    return d.toISOString().slice(0, 10);
  };
  function periodBounds({first, last}, preset) {
    const start = preset === 'Max' ? first : datesBack(last, periods[preset]);
    return { from: start < first ? first : start, to: last };
  }
  // Accuracy and publication delays are independent. A failed check belongs
  // in Needs attention while unresolved, independent of the freshness counters.
  const checkNames = {
    integrity:'Daily bar integrity', calendar:'Session calendar', coverage:'Coverage',
    intraday_range:'Intraday range',
    gaps:'Missing sessions', jumps:'Unusual moves', fwd_cip:'Covered interest parity',
    fwd_sign:'Forward points sign', fwd_term:'Forward term structure', futures_basis:'Futures basis',
    etf_corr:'ETF correlation', etf_gap:'ETF tracking gap',
    fx_triangle_close:'FX closing triangle', fx_triangle_open:'FX opening triangle',
    fx_computed:'Calculated FX cross', fx_inputs:'FX inputs', rate_inputs:'Rate inputs',
    fx_inverse:'Inverse FX quote', duplicate:'Duplicate series',
    iv_band:'Implied volatility range', iv_triangle:'Volatility triangle',
    rate_identity:'Rate identity', benchmark_curve:'Benchmark versus curve', swap_spread:'Swap spread',
    curve_gap:'Curve gap', curve_kink:'Curve kink', publisher_sample:'Publisher sample',
    secondary:'Second source comparison',
  };
  const words = value => String(value || '').replaceAll('_',' ');
  const reasons = {
    suspended_tenor:'Treasury suspended publication of this maturity',
    saturday_session:'Saturday session in the historical Japanese curve file',
    seven_day_fix:'the publisher reports this administered rate seven days a week',
    month_end_accrual:'weekend month-end accrual adjustment in the index',
    foreign_holiday:'foreign publisher reported on a local holiday',
    official_holiday:'publisher confirms the holiday observation',
    official_move:'official observations confirm the move',
    related_move:'a related instrument confirms the move',
    checked_range:'independent range check confirms the session',
    verified_basis:'the published conventions account for the difference',
    roll_basis:'documented contract change', term_confirmed:'independent tenor evidence',
    sparse_tenor:'only observed prints are published',
    monthly_release:'monthly release cycle', fixing_calendar:'fixing calendar difference',
    prior_confirmed:'previous independent confirmation',
    fx_roll:'independent quotes support a gap at the New York roll',
    fx_carry:'inactive hourly endpoint with a matching earlier observation',
    verified_repair:'verified replacement', verified_restore:'verified observation restored',
    mask_recount:'coverage recomputed after withholding rejected dates',
    gap_recount:'gap count recomputed',
    quarantined:'observation withheld pending verification',
    evidence_missing:'insufficient independent evidence',
    alternate_outlier:'possible discrepancy in the second source',
    primary_outlier:'possible discrepancy in the primary source',
    fx_primary:'primary FX quote disagrees with independent inputs',
    fx_secondary:'second FX quote disagrees with independent inputs',
    fx_stale_primary:'primary FX quote may be stale', fx_stale_secondary:'second FX quote may be stale',
    fx_direct:'suspect direct cross', fx_base:'suspect base currency leg',
    fx_quote:'suspect quote currency leg', fx_stale_leg:'one FX leg may be stale',
    fx_persistent:'gap also present away from the New York roll',
    fx_roll_only:'inputs agree an hour away from the roll, timing remains unconfirmed',
    fx_mixed:'mixed feeds or leg conventions leave the cause uncertain',
    fx_unproven:'no independent confirmation of the FX gap',
    missing_leg:'required leg unavailable', leg_mismatch:'value differs from its legs',
    duplicate_rounding:'duplicate quotes differ beyond rounding',
    inverse_rounding:'inverse quotes differ beyond rounding',
    iv_range:'implied volatility outside the allowed range',
    iv_inconsistent:'implied correlation outside −1 to +1',
    g10_spread:'above the G10 spread allowance', other_spread:'above the FX spread allowance',
    ndf_spread:'above the NDF spread allowance', no_overlap:'no shared observation dates',
    fitted_zero_vs_bond:'fitted zero rate and bond yield are not comparable',
    missing_curve:'matching curve unavailable', missing_government:'government tenor unavailable',
    benchmark_basis:'benchmark and curve differ beyond tolerance',
    swap_outlier:'spread outside its historical range', isolated_tenor:'tenor outside both neighbours',
    close_mismatch:'closes differ beyond tolerance', primary_only_jump:'large move in the primary feed only',
    move_disagreement:'the sources disagree on the move', unconfirmed_move:'no second source to confirm the move',
    missing_sessions:'missing sessions', partial_candle:'incomplete daily bar', candle_bounds:'price outside the daily range',
    direct_gap:'only the direct cross differs materially at the other venue',
    base_leg_gap:'only the base currency’s USD leg differs materially at the other venue',
    quote_leg_gap:'only the quote currency’s USD leg differs materially at the other venue',
    scale_or_symbol:'large discrepancy, check symbol and scale',
    extreme_range:'exceptional high to low range', invalid_spot:'invalid forward spot input',
    weak_correlation:'correlation below the minimum', tenor_inversion:'forward points invert across tenors',
    fwd_opposite:'tenor signs differ. Carry or fixing effects remain unverified',
    fwd_printed:'simultaneous DTCC prints also show an inversion. Its cause remains unverified',
    fwd_divergent:'simultaneous DTCC prints disagree with the daily inversion',
    fwd_async:'DTCC tenor medians use different hourly spot fixes',
    fwd_bucket:'DTCC expiries vary. A settlement effect remains unverified',
    unexplained_sign:'sign inconsistent with carry', unusual_basis:'basis outside its historical range',
  };
  const unitText = {rho:'correlation excess',r:'correlation shortfall',vol_pt:'vol points'};
  const checkName = code => checkNames[code] || words(code).replace(/^./,s => s.toUpperCase());
  function checkResult([code,check]) {
    const name = checkName(code);
    const unit = unitText[check.unit] || words(check.unit);
    const value = Number.isFinite(check.worst) ? String(+check.worst.toPrecision(6)) : '';
    const size = !value ? '' : unit === 'count' ? 'count ' + value :
      value + (unit === '%' ? '%' : unit ? ' ' + unit : '');
    const worst = check.date || check.status === 'fail' ?
      [check.date || 'date unavailable',size || 'size unavailable'].join(' · ') : '';
    const reason = reasons[check.reason] || words(check.reason);
    const explanation = [name, {pass:'passed',fail:'failed',skip:'skipped'}[check.status]].join(' ');
    const observations = check.n + (check.n === 1 ? ' session' : ' sessions');
    const detail = [explanation, observations, worst && 'worst ' + worst, reason,
      check.failures && check.failures + (check.failures === 1 ? ' failure' : ' failures'),
      check.confirmed && check.confirmed + (check.confirmed === 1 ? ' confirmed move' : ' confirmed moves'),
      check.rolls && check.rolls + (check.rolls === 1 ? ' roll' : ' rolls')].filter(Boolean).join(' · ');
    return {status:check.status,detail,notice:[explanation,worst,reason].filter(Boolean).join(' · ')};
  }
  function checkSummary(results, earlier=false) {
    const passed = results.filter(c => c.status === 'pass').length;
    const skipped = results.filter(c => c.status === 'skip').length;
    const run = results.length - skipped;
    return 'Checks: ' + (run ? passed + ' of ' + run + ' passed' : 'none run') +
      (earlier && run ? ' this run' : '') + (skipped ? ' · ' + skipped + ' skipped' : '');
  }
  // The writer tags each finding by observation date and supplies the first
  // of this ticker's last 20 expected sessions. Never infer age from the
  // currently selected chart range or the user's local clock.
  const priority = {EXPLAINED:1,FIXED:2,UNRESOLVED:3};
  const reviews = new WeakMap();
  function reviewOf(audit) {
    if (reviews.has(audit)) return reviews.get(audit);
    const {groups,since} = audit.verdicts;
    const full = new Map(), recent = new Map(), older = new Map();
    function record(map, group, n, date) {
      if (!n) return;
      const before = map.get(group.check);
      if (!before || priority[group.verdict] > priority[before.verdict] ||
          (group.verdict === before.verdict && before.date < date))
        map.set(group.check,{...group,date});
    }
    for (const g of groups) {
      const split = since ? g.dates.findIndex(d=>d >= since) : -1;
      const first = split < 0 ? g.dates.length : split;
      record(full,g,g.dates.length,g.dates.at(-1));
      record(older,g,first,g.dates[first-1]);
      record(recent,g,g.dates.length-first,g.dates.at(-1));
    }
    const review = {full,recent,older};
    reviews.set(audit,review);
    return review;
  }
  const verdictReason = g => reasons[g.reason] || words(g.reason);
  // Classify the field tested, not the suspected cause. A roll-only gap
  // in a closing triangle or secondary comparison still concerns the close.
  // Keep shared integrity, coverage and unknown checks on the cautious side.
  const rangeCheck = g => g.check === 'fx_triangle_open' || g.check === 'intraday_range';
  const sides = open => ({close:open.some(g=>!rangeCheck(g)),range:open.some(rangeCheck)});
  const datesIn = (g,since,period) => period==='full' ? g.dates : g.dates.filter(d=>
    period==='recent' ? since && d>=since : !since || d<since);
  function reviewedChecks(audit) {
    const review = reviewOf(audit);
    const open = scope => [...review[scope].values()].filter(g=>g.verdict==='UNRESOLVED')
      .sort((a,b)=>b.date.localeCompare(a.date));
    const recent = open('recent'), older = open('older');
    const alerts = (items,label) => items.length && label + ' · ' +
      items.map(g=>checkName(g.check)+' · '+g.date).join(' / ');
    const problems = [alerts(recent,'Last 20 sessions'),alerts(older,'Older history')].filter(Boolean);
    const flagged = !!problems.length;
    const summary = flagged ? 'Unresolved · '+problems.join(' · ') :
      review.full.size ? 'Checks reviewed · no unresolved findings' :
      checkSummary(Object.values(audit.checks));
    return {review,summary,note:summary,flagged,recent:!!recent.length,older:!!older.length,
      recentSides:sides(recent),olderSides:sides(older)};
  }
  function checkReport(m) {
    const audit = m.accuracy;
    if (!audit) return null;
    if (audit.verdicts) return reviewedChecks(audit);
    const results = Object.entries(audit.checks).map(checkResult);
    const failed = results.filter(c => c.status === 'fail');
    // A full scan also seals older failures for the next daily run. That
    // record is already represented by the same check in this full scan.
    const earlier = Object.entries(audit.prior || {}).filter(([code,c]) => {
      const current = audit.checks[code];
      return c.status === 'fail' && !(current?.status === 'fail' &&
        (current.date === c.date || audit.scope === 'full'));
    }).map(checkResult);
    const summary = checkSummary(results,earlier.length);
    const note = [summary,...failed.map(c => c.notice),
      ...earlier.map(c => 'Earlier breach unresolved · ' + c.notice)].join(' · ');
    return {results,earlier,summary,note,flagged:!!(failed.length || earlier.length)};
  }
  function accuracy(meta) {
    if (!meta.checkInputs) return checkReport(meta);
    // Spreads are computed locally. Report each tested input, never imply a
    // separate comparison of a derived value that the job has not verified.
    const inputs = meta.checkInputs.map(m => ({id:m.id,report:checkReport(m)}));
    if (!inputs.some(x => x.report)) return null;
    const note = inputs.map(x => x.id + ' · ' + (x.report?.note || 'checks unavailable')).join(' / ');
    return {note,summary:note,flagged:inputs.some(x => x.report?.flagged)};
  }
  // Use the signed-in index only. One row per pair and cut keeps the
  // open/close sample sizes and any missing overlap explicit.
  function downloadFxReview(review,asof) {
    const basis = {bid:'Dukascopy bid',hourly:'Yahoo hourly',mixed:'Dukascopy and Yahoo'};
    const assessment = {
      no_overlap:'No comparable observations',within_band:'Within the original tolerance',
      recurrent_spread:'Recurring bid spread corroborated at the same cut',
      review_gap:'Unresolved gap at the same cut',alternate_disagrees:'Alternate quotes disagree',
      mixed_cut:'Possible quote timing or venue difference',onshore:'Possible onshore versus NDF difference',
      scale_or_symbol:'Check scale and symbol',
    };
    const rows = [['Index as of','Window (sessions)','Pair','Base USD leg','Quote USD leg','Feed basis',
      'Observation','NY roll','Compared','Carried quotes excluded','Median abs gap (bp)','P90 abs gap (bp)',
      'Max abs gap (bp)','Base before rounding (bp)','Breaches before review','Corroborated spread sessions',
      'Max extra allowance (bp)','Flagged sessions','Reason','Assessment']];
    for (const pair of review) {
      for (const field of ['close','open']) {
        const r = pair[field];
        rows.push([asof,20,pair.pair,pair.left,pair.right,basis[pair.basis],field,
          field === 'open' ? 'Previous day 17:00' : '17:00',r.n,r.carry,r.median,r.p90,r.max,
          pair.base,r.before,r.confirmed,r.extension,r.flagged,r.cause,assessment[r.cause]]);
      }
    }
    downloadRows(rows,'History_FX_gaps_20_sessions_' + asof + '.csv');
  }
  function downloadRows(rows,filename) {
    const cell = value => {
      if (value == null || typeof value === 'number') return value;
      const text = String(value).replace(/[\r\n\t]+/g,' ');
      return '"' + (/^\s*[=+@-]/.test(text) ? "'" : '') + text.replaceAll('"','""') + '"';
    };
    const csv = rows.map(row => row.map(cell).join(',')).join('\r\n');
    const a = document.createElement('a');
    a.href = URL.createObjectURL(new Blob(['\uFEFF',csv],{type:'text/csv;charset=utf-8'}));
    a.download = filename;
    document.body.append(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(a.href),30000);
  }
  function mountVerdicts(panel,series,asof,esc) {
    const reviewed = series.filter(m=>m.accuracy?.verdicts);
    if (!reviewed.length) return;
    panel.insertAdjacentHTML('beforeend', `
      <section class="hist-verdicts">
        <h3>Series by verdict</h3>
        <label>Period <select aria-label="Verdict window">
          <option value="recent">Last 20 sessions</option>
          <option value="older">Older history</option>
          <option value="full">Full history</option>
        </select></label>
        <p>Each ticker counts once per check in the selected period. Unresolved findings take priority,
          then fixes, then explanations. A ticker may have findings in both periods.</p>
        <p>Open / high / low covers the FX open at the New York roll and intraday ranges.
          Close includes all other checks, including coverage and closing gaps seen only at the roll.
          A ticker with both kinds of finding counts on each side.</p>
        ${reviewed.length!==series.length ? '<p>Review pending for '+(series.length-reviewed.length)+' series.</p>' : ''}
        <div class="hist-report-table">
          <table data-verdicts aria-label="Series by verdict">
            <thead><tr><th>Check</th><th>Explained</th><th>Fixed</th><th>Unresolved</th></tr></thead>
            <tbody></tbody>
          </table>
        </div>
        <p data-jump-review></p>
        <label>Finding dates <select aria-label="Finding dates">
          <option value="close">Unresolved close</option>
          <option value="range">Unresolved open / high / low</option>
          <option value="jumps">Unconfirmed moves</option>
          <option value="pending">All unresolved jumps</option>
          <option value="confirmed">Confirmed moves</option>
          <option value="primary">Suspect primary FX closes</option>
        </select></label>
        <button type="button" data-period-csv>Download CSV · selected period</button>
        <button type="button" data-unresolved>All unresolved checks CSV · all dates</button>
        <details class="hist-evidence"><summary>Evidence by ticker</summary>
          <label>Check <select aria-label="Check evidence"></select></label>
          <p>Each reason shows its latest date in this period. The ticker details list all dates.</p>
          <div class="hist-report-table"><table data-evidence aria-label="Check evidence by ticker">
            <thead><tr><th>Ticker</th><th>Verdict</th><th>Reason</th></tr></thead>
            <tbody></tbody></table></div>
        </details>
      </section>`);
    const picker = panel.querySelector('[aria-label="Verdict window"]');
    const select = panel.querySelector('[aria-label="Check evidence"]');
    const detail = panel.querySelector('.hist-evidence');
    // Evidence can contain thousands of historical dates. Show the latest
    // example per group on demand. The private CSV retains every open date.
    function evidence() {
      if (!detail.open) return;
      const lines = [];
      for (const m of reviewed) {
        const {since,groups} = m.accuracy.verdicts;
        const names = [m.source,select.value === 'secondary' &&
          (m.accuracy.reference?.name || m.checked || m.second)].filter(Boolean).join(' / ');
        for (const g of groups) {
          if (g.check !== select.value) continue;
          const dates = datesIn(g,since,picker.value);
          if (!dates.length) continue;
          lines.push({rank:priority[g.verdict],html:`<tr>
            <td>${esc(m.id)}<small>${esc(names)}</small></td>
            <td class="${g.verdict==='UNRESOLVED'?'warn':''}">${esc(g.verdict)}
              <small>${esc(dates.at(-1))}</small></td>
            <td>${esc(verdictReason(g))}<small>${dates.length} ${dates.length===1?'date':'dates'}</small></td>
          </tr>`});
        }
      }
      panel.querySelector('[data-evidence] tbody').innerHTML =
        lines.sort((a,b)=>b.rank-a.rank).map(r=>r.html).join('') ||
        '<tr><td colspan="3">No findings for this check and period.</td></tr>';
    }
    function counts() {
      const totals = new Map();
      // Count each reviewed ticker-date, including confirmations on tickers
      // that have a separate unresolved jump in the same period.
      const confirmed = {moves:0,ids:new Set()}, pending = {moves:0,ids:new Set()};
      for (const m of reviewed) {
        const audit = m.accuracy, review = reviewOf(audit);
        for (const g of audit.verdicts.groups) {
          if (g.check!=='jumps' || g.verdict==='FIXED') continue;
          const n = datesIn(g,audit.verdicts.since,picker.value).length;
          if (!n) continue;
          const total = g.verdict==='EXPLAINED' ? confirmed : pending;
          total.moves += n;
          total.ids.add(m.id);
        }
        for (const code of new Set([...Object.keys(audit.checks),...review.full.keys()])) {
          if (!totals.has(code)) totals.set(code,{EXPLAINED:0,FIXED:0,UNRESOLVED:0});
          const g = review[picker.value].get(code);
          if (g) totals.get(code)[g.verdict]++;
        }
      }
      const moves = (n,label) => n.moves+' '+label+(n.moves===1?' move':' moves')+' in '+n.ids.size+' series';
      panel.querySelector('[data-jump-review]').textContent = 'Reviewed jumps · '+
        moves(confirmed,'confirmed')+' · '+moves(pending,'unresolved');
      const entries = [...totals].sort(([a,x],[b,y])=>y.UNRESOLVED-x.UNRESOLVED ||
        checkName(a).localeCompare(checkName(b)));
      panel.querySelector('[data-verdicts] tbody').innerHTML = entries.map(([code,n])=>`<tr>
        <td>${esc(checkName(code))}</td><td>${n.EXPLAINED}</td><td>${n.FIXED}</td>
        <td class="${n.UNRESOLVED?'warn':''}">${n.UNRESOLVED}</td></tr>`).join('') ||
        '<tr><td colspan="4">No reviewed checks.</td></tr>';
      const chosen = select.value || (totals.has('secondary') ? 'secondary' : entries[0]?.[0]);
      select.innerHTML = entries.map(([code])=>
        `<option value="${esc(code)}">${esc(checkName(code))}</option>`).join('');
      if (chosen) select.value = chosen;
      evidence();
    }
    picker.onchange = counts;
    detail.ontoggle = select.onchange = evidence;
    counts();
    function downloadFindings(period,subset) {
      const verdict = subset==='confirmed' ? 'EXPLAINED' : 'UNRESOLVED';
      const match = {
        all:()=>true,close:g=>!rangeCheck(g),range:rangeCheck,
        jumps:g=>g.check==='jumps' && g.reason==='unconfirmed_move',
        pending:g=>g.check==='jumps',confirmed:g=>g.check==='jumps',
        primary:g=>(g.check==='secondary' && g.reason==='fx_primary') ||
          (g.check==='fx_triangle_close' && g.reason==='fx_direct'),
      }[subset];
      const rows = [];
      for (const m of reviewed) {
        const {since,groups} = m.accuracy.verdicts;
        for (const g of groups) if (g.verdict===verdict && match(g))
          for (const d of datesIn(g,since,period)) rows.push([m.id,g.check,d]);
      }
      rows.sort();
      rows.unshift(['id','check','date']);
      const scope = subset==='confirmed' ? 'confirmed_jumps_' : 'unresolved_'+(subset==='all' ? '' : subset+'_');
      downloadRows(rows,'History_'+scope+(subset==='all' ? '' : period+'_')+asof+'.csv');
    }
    panel.querySelector('[data-unresolved]').onclick = () => downloadFindings('full','all');
    panel.querySelector('[data-period-csv]').onclick = () =>
      downloadFindings(picker.value,panel.querySelector('[aria-label="Finding dates"]').value);
  }
  // These aggregates already belong to the private index. Keep the report
  // out of the initial DOM and do not request any underlying series here.
  function mountReport(panel,report,esc,asof,series,hasVerdicts) {
    const groups = {
      g10_spread:'G10 · bid/ask spread or quote timing',
      ndf_spread:'NDF · onshore and offshore fixing times',
      other_spread:'Other FX · wider spread or quote timing',
    };
    const first = report.window === 'full' ? 'Full history' : 'Append window';
    panel.ontoggle = () => {
      if (!panel.open || panel.querySelector('select')) return;
      if (hasVerdicts) mountVerdicts(panel,series,asof,esc);
      panel.insertAdjacentHTML('beforeend', `
        ${hasVerdicts ? '<h3>Raw checks before review</h3>' : ''}
        <label>Window <select aria-label="Accuracy window">
          <option value="run">${first}</option><option value="recent">Last 20 sessions</option>
          ${report.baseline ? `<option value="baseline">Last full history · ${esc(report.baseline.asof)}</option>` : ''}
        </select></label>
        <p>${hasVerdicts ? 'Raw counts include explained and fixed findings.' :
          'Counts are per check in this window. Earlier unresolved breaches stay flagged on each ticker.'}</p>
        <div class="hist-report-grid"></div>`);
      const picker = panel.querySelector('[aria-label="Accuracy window"]');
      if (report.fx_review?.length) {
        panel.insertAdjacentHTML('beforeend', `
          <h3>FX triangulation · last 20 sessions</h3>
          <p>Absolute gaps in bp between each direct cross and its USD legs at the 17:00 New York roll.
          The CSV always uses the latest 20 expected sessions per pair, regardless of the window above.
          It reports the median, 90th percentile and maximum separately for opens and closes.
          Blank gaps mean no overlap. Known carried quotes are excluded.</p>
          <p>Limits include rounding. Only recurring Dukascopy bid gaps corroborated by all three Yahoo
          hourly quotes qualify for extra allowance, up to 3 bp at close or 5 bp at open.</p>
          <button type="button" data-fx-review>FX gaps CSV · ${report.fx_review.length} pairs</button>`);
        panel.querySelector('[data-fx-review]').onclick = () => downloadFxReview(report.fx_review,asof);
      }
      function draw() {
        const recent = picker.value === 'recent';
        const selected = picker.value === 'baseline' ? report.baseline : report;
        const entries = Object.entries((recent ? selected.recent : selected.counts) || {});
        const fx = [...((recent ? selected.recent_fx : selected.fx) || [])]
          .sort((a,b) => Math.abs(b.bp) - Math.abs(a.bp)).slice(0,10);
        const counts = entries.map(([code,r]) => `<tr>
          <td>${esc(checkName(code))}<small>${esc((r.sessions ?? 0).toLocaleString('en'))} ${r.sessions === 1 ? 'session' : 'sessions'}</small></td>
          <td>${esc(String(r.covered ?? 0))}</td><td>${esc(String(r.pass ?? 0))}</td>
          <td class="${r.fail && !hasVerdicts ? 'warn' : ''}">${esc(String(r.fail ?? 0))}</td>
          <td>${esc(String(r.skip ?? 0))}</td></tr>`).join('');
        const gaps = fx.map(r => `<tr><td>${esc(r.pair)}</td><td>${esc(r.date)}</td>
          <td title="${esc(String(r.bp))}">${esc(String(+r.bp.toPrecision(6)))}</td>
          <td>${esc(groups[r.reason] || reasons[r.reason] || words(r.reason))}</td></tr>`).join('');
        panel.querySelector('.hist-report-grid').innerHTML = `
          <div><h3>Series by check</h3><div class="hist-report-table">
            <table aria-label="Series by check" data-coverage><thead><tr>
              <th>Check</th><th>Covered</th><th>Passed</th><th>Flagged</th><th>Skipped</th>
            </tr></thead><tbody>${counts || '<tr><td colspan="5">No checks in this window.</td></tr>'}</tbody></table>
          </div></div>
          <div><h3>Largest FX close gaps</h3><p>Up to 10 by absolute size. Possible explanations are unconfirmed.</p>
            <div class="hist-report-table"><table aria-label="Largest FX close gaps" data-fx-gaps><thead><tr>
              <th>Pair</th><th>Session</th><th>Gap (bp)</th><th>Group · possible cause</th>
            </tr></thead><tbody>${gaps || '<tr><td colspan="4">No FX comparisons in this window.</td></tr>'}</tbody></table></div>
          </div>`;
      }
      picker.onchange = draw;
      draw();
    };
  }
  const quarantineReasons = {
    level:'level outside the instrument band', range:'implausible range', bounds:'inconsistent candle',
    jump:'exceptional move', invalid:'invalid observation',
  };
  const origins = {chart:'Dukascopy chart',bi5:'Dukascopy archive',stored:'stored bar',derived:'derived series'};
  const dispositions = {
    quarantine:'withheld', verified_bi5:'verified Dukascopy archive', verified_yahoo:'verified Yahoo hourly',
    verified_cross:'Yahoo hourly at 17:00 New York, checked with EUR and GBP triangles from the same publisher',
    verified_chart:'verified Dukascopy chart',
    kept_verified:'prior verified observation retained',
  };
  const eventsFor = m => m.checkInputs ? m.checkInputs.flatMap(x => x.quarantine || []) : m.quarantine || [];
  const heldDays = m => new Set(eventsFor(m).filter(x => x.action === 'quarantine').map(x => x.date));
  // Group by disposition, keeping every flagged date visible and each
  // spreadsheet header below Excel's per-cell size limit.
  function quarantineRows(meta) {
    const rows = [];
    for (const m of meta.checkInputs || [meta]) {
      const grouped = new Map();
      for (const q of m.quarantine || []) {
        const key = [m.id, origins[q.source], quarantineReasons[q.reason], dispositions[q.action]].join(' · ');
        if (!grouped.has(key)) grouped.set(key,[]);
        grouped.get(key).push(q.date);
      }
      for (const [label,dates] of grouped) {
        dates.sort();
        for (let i=0; i<dates.length; i+=20) rows.push(label + ' · ' + dates.slice(i,i+20).join(', '));
      }
    }
    return rows;
  }
  function timing(meta, now = Date.now()) {
    const checks = accuracy(meta);
    const comparison = checks?.review?.full.get('secondary');
    // The ingestion status describes the raw comparison. A resolved
    // difference must not return as a second, unreviewed ticker warning.
    const resolvedMismatch = meta.status === 'mismatch' && comparison && comparison.verdict !== 'UNRESOLVED';
    const clock = publication(resolvedMismatch ? {...meta,status:'ok'} : meta,now);
    const events = eventsFor(meta);
    if (!checks && !events.length) return clock;
    const held = events.filter(x => x.action === 'quarantine');
    const newest = held.reduce((a,b) => !a || a.date < b.date ? b : a,null);
    const unresolved = newest && [held.length + ' quarantined',newest.date,quarantineReasons[newest.reason]].join(' · ');
    const resolved = events.length - held.length;
    const review = [unresolved,resolved && resolved + ' verified after review'].filter(Boolean).join(' · ');
    const stamp = held.some(x => x.date === (meta.storedLast || meta.last)) ?
      'Latest stored session withheld' : clock.stamp;
    const note = [stamp,clock.age,clock.warning,review,checks?.note].filter(Boolean).join(' · ');
    const warning = [clock.warning,unresolved,checks?.flagged && checks.note].filter(Boolean).join(' · ');
    const deferred = !!(clock.deferred || checks?.flagged || unresolved);
    return {...clock,stamp,checks,note,warning,deferred,banner:deferred ? note : ''};
  }
  function describe(clock) {
    const note = [clock.stamp,clock.age,clock.warning].filter(Boolean).join(' · ');
    const deferred = !!(clock.stale || clock.failed || clock.illiquid || clock.sparse || clock.empty);
    return {...clock, deferred, note, banner:deferred ? note : ''};
  }
  // A session may have closed without its publication being due. The server
  // supplies holiday-aware cutoffs and the applicable release lag at each one.
  // Never subtract today's allowance from an earlier, already adjusted lag.
  function publication(meta, now) {
    const next = meta.next || [];
    const elapsed = next.filter(t => Date.parse(t) <= now).length;
    const floor = elapsed && elapsed === next.length ? '+' : '';
    const failed = meta.status === 'failed' || meta.status === 'blocked' ||
      (!!meta.cadence && meta.status === 'unavailable');
    const reason = [meta.source,meta.failure_code].filter(Boolean).join(' ');
    const failure = ['resume','encode','stage'].includes(meta.failure_code) ?
      'storage failed (' + meta.failure_code + ')' : 'fetch failed' + (reason ? ' (' + reason + ')' : '');
    const depth = meta.cadence === 'daily' && meta.rows === 1 ?
      'below depth · one Yahoo cash close · no verified daily archive' : 'below print threshold';
    const issue = ({
      failed:failure, blocked:[meta.source,'publisher blocked (HTTP 403)'].filter(Boolean).join(' · '),
      source_blocked:blockedNote, mismatch:'source mismatch', no_prints:'no prints', below_depth:depth,
      unavailable:failed ? failure : 'unavailable',
    })[meta.status] || '';
    const printed = meta.cadence === 'print';
    const sparse = ['no_prints','below_depth'].includes(meta.status);
    if (!meta.last) return describe({
      stamp:failed ? 'no stored observations' : '', age:'', lagText:'', warning:issue || 'unavailable',
      stale:false, empty:true, sparse, failed, illiquid:false,
    });
    // During rollout a version-1 index may still have the old session counter.
    if (!Number.isInteger(meta.raw_lag) || !Number.isInteger(meta.normal_lag) || !meta.cadence) {
      const n = (meta.stale || 0) + elapsed;
      const text = n ? 'stale by ' + n + floor + (n === 1 ? ' day' : ' days') : '';
      return describe({
        stamp:'as of ' + meta.last, age:'', lagText:text, warning:[text,issue].filter(Boolean).join(' · '),
        stale:!!n, sparse, failed, illiquid:false,
      });
    }
    const raw = meta.raw_lag + elapsed;
    // A release can arrive before or after its local market closes. The
    // index projects cumulative observations due on each UTC release.
    const advance = meta.release?.at.filter(([t]) => Date.parse(t) <= now).at(-1)?.[1] ?? 0;
    const normalLag = elapsed ? meta.allowances?.[elapsed - 1] ?? meta.normal_lag : meta.normal_lag;
    const pending = meta.release ? meta.release.lag + elapsed - advance : normalLag;
    const allowed = meta.cadence === 'monthly' ? pending : normalLag;
    const archive = meta.cadence === 'archive';
    const overdue = printed ? 0 : Math.max(0, raw - pending);
    const illiquid = printed && raw > 60;
    const sessions = n => n + floor + (n === 1 && !floor ? ' session' : ' sessions');
    const period = ['weekly','monthly'].includes(meta.cadence) ? meta.cadence + ' · ' : '';
    const normal = printed || archive || overdue ? '' : 'normal T+' + allowed;
    const stamp = (printed ? 'last print ' : archive ? 'archive through ' : 'last ') +
      meta.last + (normal ? ' (' + normal + ')' : '');
    const through = meta.release && !advance ? ' · due through ' + meta.release.due : '';
    const age = archive && !overdue ? '' : period + 'raw lag ' + sessions(raw) + through;
    const late = overdue ? 'stale by ' + sessions(overdue) + ' beyond normal T+' + allowed :
      illiquid ? 'illiquid' : '';
    const warning = [late, issue, floor && 'refresh calendar'].filter(Boolean).join(' · ');
    const lagText = [normal, age, warning].filter(Boolean).join(' · ');
    return describe({stamp, age, warning, lagText, overdue, raw, allowed, illiquid,
      stale:overdue > 0, sparse, failed});
  }
  function sampleVol(values) {
    if (values.length < 2 || !values.every(Number.isFinite)) return null;
    const mean = values.reduce((a, b) => a + b, 0) / values.length;
    return Math.sqrt(252 * values.reduce((s, x) => s + (x - mean) ** 2, 0) / (values.length - 1));
  }
  const forward = m => m.id.startsWith('FWD_');
  const listed = m => !forward(m) ? m.unit !== 'pips' :
    /^FWD_[A-Z]{6}_(1W|2W|1M|3M|6M|1Y)_[TBO]$/.test(m.id) && m.sub_class === 'TRADED' &&
    m.asset_class === 'FX' && m.unit === 'pips' && m.bar_type === 'close' &&
    ((m.rows > 0 && !!m.sha256) || (m.rows === 0 && !!m.cadence &&
      ['no_prints','below_depth','failed','blocked','unavailable'].includes(m.status)));
  const forwardLabel = m => m.id.endsWith('_B') ? 'Traded · BoE · discontinued' :
    m.id.endsWith('_O') ? 'Traded · CFETS official' : 'Traded · DTCC';
  const forwardTag = m => !forward(m) ? '' :
    '<span class="hist-fwd-tag">' + forwardLabel(m) + '</span>';
  // The displayed observation is identical in both samples. The selected start
  // restricts the extract only. Ties count in full, as in the original rank.
  function closeRanks(data, meta, day) {
    const held = heldDays(meta);
    // Long daily histories only need the calendar check for the last three days of a month.
    const valid = d => typeof d === 'string' && /^\d{4}-(?:0[1-9]|1[0-2])-(?:0[1-9]|[12]\d|3[01])$/.test(d)
      && (d.slice(8) < '29' || (Number.isFinite(Date.parse(d)) && new Date(d).toISOString().slice(0,10) === d));
    // Use completed sessions on every leg, independent of the selected end.
    let latest = new Date(Date.now() + 8*3600000).toISOString().slice(0,10);
    for (const {expected} of [meta,...(meta.checkInputs || [])]) {
      if (expected == null) continue;
      if (!valid(expected)) return null;
      if (expected < latest) latest = expected;
    }
    if (!day || day > latest || held.has(day) || data.d.length !== data.c.length) return null;
    const j = data.d.indexOf(day), target = data.c[j];
    if (j < 0 || !Number.isFinite(target)) return null;
    let count = 0, below = 0, first, last, cut, previous;
    const sample = () => ({n:count, from:first, to:last, pct:100*below/count});
    for (let i=0; i<data.d.length; i++) {
      const d = data.d[i], x = data.c[i];
      if (held.has(d)) continue;
      if (!valid(d) || (previous && d <= previous) || !Number.isFinite(x)) return null;
      previous = d;
      if (d > latest) continue;
      first ||= d;
      last = d;
      count++;
      if (x <= target) below++;
      if (i === j) cut = sample();
    }
    return {day, full:sample(), cut};
  }
  const rankSample = s => `${s.pct.toFixed(1)}% · n=${s.n} · ${s.from} to ${s.to}`;
  function rankNotes(data, meta, day) {
    const r = data && closeRanks(data,meta,day);
    if (!r) return ['Unavailable','Unavailable'];
    return [`${day} · full current history · ${rankSample(r.full)}`,
      `${day} · truncated current history · ${rankSample(r.cut)} · Later revisions may be included. No archived vintage.`];
  }
  function stats(data, meta, indexes) {
    const yieldSeries = meta.asset_class === 'Rates' && meta.unit !== 'price';
    const absolute = yieldSeries || forward(meta);
    const factor = meta.unit === '%' ? 100 : 1;
    const start = data.c[indexes[0]], end = data.c[indexes.at(-1)];
    const deltas = [];
    let printGaps = 0;
    const held = [...heldDays(meta)].sort();
    let at = 0;
    let high = -Infinity, low = Infinity, highDay, lowDay;
    for (const i of indexes) {
      const h = data.h[i] ?? data.c[i], l = data.l[i] ?? data.c[i];
      if (h > high) { high = h; highDay = data.d[i]; }
      if (l < low) { low = l; lowDay = data.d[i]; }
      if (i === indexes[0]) continue;
      // A move across a withheld session is not a one-day return.
      while (at < held.length && held[at] <= data.d[i-1]) at++;
      if (at < held.length && held[at] < data.d[i]) continue;
      if (meta.cadence === 'print') {
        // No holiday calendar for past prints travels with the file. Use only
        // adjacent days or a Friday-to-Monday pair for a one-session change.
        const prevDay = new Date(data.d[i-1]);
        const days = (Date.parse(data.d[i]) - prevDay.getTime()) / 86400000;
        if (days !== 1 && !(days === 3 && prevDay.getUTCDay() === 5)) {
          printGaps++;
          continue;
        }
      }
      const x = data.c[i], prev = data.c[i - 1];
      deltas.push(absolute ? (x - prev) * factor : x > 0 && prev > 0 ? Math.log(x / prev) * 100 : NaN);
    }
    const move = absolute ? (end - start) * factor : start > 0 ? (end / start - 1) * 100 : null;
    const ranks = closeRanks(data,meta,data.d[indexes.at(-1)]);
    return { move, rank:ranks?.full.pct ?? null, ranks, high, low, highDay, lowDay, vol: sampleVol(deltas), volPairs:deltas.length, printGaps,
      unit: forward(meta) ? ' pips' : yieldSeries ? ' bp' : '%' };
  }

  let currentUser, cleanup;
  const files = new Map();
  const basket = new Set();
  function unmount() {
    if (!cleanup) return;
    cleanup();
    cleanup = null;
    window.MacroDeskHistoryChart?.close();
    window.MacroDeskCurves?.close();
  }
  function clear() {
    unmount();
    files.clear();
    basket.clear();
    currentUser = null;
  }
  const tidy = s => s.toLowerCase().replace(/[^a-z0-9]/g, '');
  const num = v => v == null ? '' : String(+v.toPrecision(8));
  const tenors = Object.keys(periods);
  const classes = ['All', 'FX', 'Rates', 'Commodities', 'Equities', 'Vol'];
  async function openChart() {
    if (!window.MacroDeskHistoryChart) await import('./history-chart.js');
    window.MacroDeskHistoryChart.prepare?.();
    return window.MacroDeskHistoryChart;
  }
  const exportModule = () => window.MacroDeskHistoryExport || import('./history-export.js').then(() => window.MacroDeskHistoryExport);

  async function render(el, {esc, session, active}) {
    unmount();
    window.MacroDeskHealth?.revealTab?.();
    const auth = await session();
    if (!active()) return;
    if (!auth?.access_token || !auth.user?.id) {
      clear();
      el.textContent = 'Sign in to open market history.';
      return;
    }
    if (auth.user.id !== currentUser) clear();
    const user = currentUser = auth.user.id;
    const host = document.createElement('section');
    host.className = 'hist';
    const $ = selector => host.querySelector(selector);
    const alive = () => active() && host.parentNode === el && currentUser === user;
    host.textContent = 'Loading the series list…';
    el.replaceChildren(host);
    let timer;
    cleanup = () => {
      clearInterval(timer);
      host.remove();
    };

    async function read(meta) {
      const s = await session();
      if (!alive() || !s?.access_token || s.user?.id !== user) throw new Error('No active session');
      const query = meta ? '?' + new URLSearchParams({id: meta.id, sha: meta.sha256}) : '';
      const r = await fetch('/api/history/read' + query, {
        headers: {Authorization: 'Bearer ' + s.access_token}, cache: 'no-store',
        credentials: 'omit', redirect: 'error', referrerPolicy: 'no-referrer',
      });
      if (!r.ok) throw new Error('History unavailable');
      return r.json();
    }

    const derived = new Map();
    // Withholding can change without a rewrite of the immutable file.
    const cacheKey = meta => meta.id + '/' + meta.sha256 + '/' + [...heldDays(meta)].sort().join(',');
    async function load(meta) {
      if (derived.has(meta.id)) return derived.get(meta.id);
      const key = cacheKey(meta);
      if (!files.has(key)) {
        const pending = read(meta).then(async data => {
          const held = heldDays(meta);
          const removed = data.withheld || [];
          const dates = removed.length ? data.d.concat(removed).sort() : data.d;
          const fields = forward(meta) ? ['o','h','l','c','spot'] : ['o','h','l','c'];
          if (data.id !== meta.id || !removed.every(d => held.has(d)) ||
              dates.length !== meta.rows || dates[0] !== meta.first || dates.at(-1) !== meta.last ||
              (removed.length && new Set(dates).size !== dates.length) ||
              !fields.every(k => data[k]?.length === data.d.length)) {
            throw new Error('Index and file differ');
          }
          // Also guard a cached or pre-rollout response before any forward
          // enrichment, curve arithmetic, charting, statistics or export.
          if (held.size && data.d.some(d => held.has(d))) {
            const keep = data.d.map(d => !held.has(d));
            for (const f of ['d',...fields]) data[f] = data[f].filter((_,i) => keep[i]);
            data.rolls = data.rolls.filter(d => !held.has(d));
          }
          if (forward(meta)) {
            if (!window.MacroDeskForwards) await import('./history-forwards.js');
            return window.MacroDeskForwards.enrich({meta,data});
          }
          return data;
        });
        files.set(key, pending);
        pending.catch(() => { if (files.get(key) === pending) files.delete(key); });
      }
      return files.get(key);
    }

    let index;
    try {
      index = await read();
      if (index.version !== 1 || !Array.isArray(index.series) || !index.series.length) throw new Error();
    } catch {
      if (!alive()) return;
      host.innerHTML = '<div class="card empty" role="alert">History index unavailable. <button>Retry</button></div>';
      $('button').onclick = () => render(el, {esc, session, active});
      return;
    }
    if (!alive()) return;
    index = {...index,series:index.series.filter(listed)};
    const byId = new Map(index.series.map(meta => [meta.id, meta]));
    // A publisher switch can retire a benchmark ticker in favour of an
    // existing tenor. Resolve its aliases to the actual stored object, never
    // to an extra instrument. An extant ID always wins, even when blocked.
    const identifiers = new Map(index.series.map(m => [tidy(m.id),m]));
    const aliases = new Map();
    const searchable = index.series.map(m => {
      const blocked = m.status === 'source_blocked';
      const labels = [m.aliases, blocked && m.symbol].filter(Boolean).join(' ');
      for (const key of labels.toLowerCase().split(/\s+/)) {
        if (!/^(?:[a-z]{2}\d+[my]|\d+)$/.test(key)) continue;
        if (!aliases.has(key)) aliases.set(key,m);
        else if (aliases.get(key) !== m) aliases.set(key,null);
      }
      const terms = [m.id, m.name, labels, blocked ? 'Investing.com ' + blockedNote : '',
        forward(m) ? 'forwards points pips ' + forwardLabel(m) : ''].map(tidy).join(' ');
      return {meta:m,id:tidy(m.id),terms};
    });
    const valid = m => m?.rows > 0 && !!m.sha256;
    for (const id of basket) if (!valid(byId.get(id))) basket.delete(id);
    for (const key of files.keys()) {
      const m = byId.get(key.split('/')[0]);
      if (!m || cacheKey(m) !== key) files.delete(key);
    }
    const regions = [...new Set(index.series.map(m => m.region).filter(Boolean))].sort();
    const filters = index.series.some(forward) ? [...classes, 'Forwards'] : classes;
    const hasChecks = index.series.some(m => m.accuracy);
    const hasVerdicts = index.series.some(m => m.accuracy?.verdicts);
    const hasSchedule = hasChecks || index.series.some(m => m.cadence);
    let asset = 'All', show = 40, slot = 0, selected, page, rows, preset = '1Y', busy = false, exactMatch;
    host.innerHTML = `
      <header class="hist-head"><h1>Historical data</h1>
        <div class="hist-info"><button data-refresh>Refresh</button></div>
      </header>
      <div class="hist-grid">
        <section class="hist-find">
          <div class="hist-query">
            <input type="search" autocomplete="off" aria-label="Search history" placeholder="Ticker, name or alias" spellcheck="false">
            <select aria-label="Region"><option value="">All regions</option>${regions.map(v => '<option>' + esc(v) + '</option>').join('')}</select>
          </div>
          <div class="hist-chips">${filters.map(v => `<button data-class="${v}">${v}</button>`).join('')}</div>
          <div class="hist-fwd-filters" hidden>
            <select aria-label="Forward origin"><option value="">All forwards</option>
              <option value="T">DTCC prints</option><option value="O">CFETS</option><option value="B">BoE archive</option></select>
            <select aria-label="Forward tenor"><option value="">Any tenor</option>
              ${['1W','2W','1M','3M','6M','1Y'].map(t => '<option>'+t+'</option>').join('')}</select>
          </div>
          <div data-basket></div>
          <div class="hist-tools">
            <span data-total role="status"></span>
            <select aria-label="History status" data-status ${hasSchedule ? '' : 'hidden'}>
              <option value="all">All series</option>
              ${hasVerdicts ? `<option value="accuracy">Unresolved checks</option>
                <option value="accuracy_recent">Last 20 sessions</option>
                <option value="accuracy_recent_close">Close · last 20</option>
                <option value="accuracy_recent_range">Open / high / low · last 20</option>
                <option value="accuracy_older">Older history</option>
                <option value="accuracy_older_close">Close · older</option>
                <option value="accuracy_older_range">Open / high / low · older</option>` :
                hasChecks ? '<option value="accuracy">Accuracy flags</option>' : ''}
              <option value="attention">Needs attention</option>
              <option value="stale">Stale</option>
              <option value="failed">Failed updates</option>
              <option value="source_blocked">Source blocked</option>
              <option value="illiquid">Illiquid</option>
              <option value="sparse">No prints / below threshold</option>
            </select>
            <button data-toggle hidden></button>
          </div>
          <div data-exact-note hidden role="status"></div>
          <div class="hist-list"></div>
        </section>
        <section class="hist-view"></section>
      </div>
      <footer class="hist-foot"><span data-health></span>
        ${hasChecks ? '<div data-accuracy></div>' : ''}
        <span class="hist-note">Choose “Needs attention” to see flagged series.</span>
        ${index.accuracy_report ? '<details class="hist-report"><summary>Accuracy report</summary></details>' : ''}
      </footer>
      <div class="hist-error" role="alert" hidden></div>`;
    const query = $('input[type=search]'), region = $('select'), list = $('.hist-list'), view = $('.hist-view');
    const origins = $('[aria-label="Forward origin"]'), term = $('[aria-label="Forward tenor"]');
    const status = $('[data-status]'), clocks = new Map();
    if (index.accuracy_report)
      mountReport($('.hist-report'),index.accuracy_report,esc,index.asof,index.series,hasVerdicts);
    const error = message => {
      const node = $('.hist-error');
      node.hidden = !message;
      node.textContent = message;
    };
    function clockText(c) {
      if (c.banner) return `<span class="hist-banner">${esc(c.banner)}</span>`;
      const age = c.age ? ` <span class="hist-age">${esc(c.age)}</span>` : '';
      return esc(c.stamp) + age + (c.warning ? ` <span class="hist-late">${esc(c.warning)}</span>` : '');
    }
    function badge(m, row = false) {
      const id = esc(m.id);
      return `<span data-clock="${id}"${row ? ` id="hist-clock-${id}"` : ''}>${clockText(clocks.get(m.id) || timing(m))}</span>`;
    }
    function freshness() {
      const now = Date.now();
      let behind = 0, failed = 0, stored = 0, flagged = 0, changed = false;
      const recent = {close:0,range:0,both:0}, older = {close:0,range:0,both:0};
      function countSeries(total,side) {
        if (side?.close) total.close++;
        if (side?.range) total.range++;
        if (side?.close && side.range) total.both++;
      }
      for (const m of byId.values()) {
        const c = timing(m,now), prev = clocks.get(m.id);
        if (prev && (prev.illiquid !== c.illiquid || prev.stale !== c.stale)) changed = true;
        clocks.set(m.id,c);
        if (derived.has(m.id)) continue;
        if (c.failed) failed++;
        if (c.checks?.flagged) flagged++;
        countSeries(recent,c.checks?.recentSides);
        countSeries(older,c.checks?.olderSides);
        if (valid(m)) { stored++; if (c.stale) behind++; }
      }
      if (hasChecks) {
        const label = $('[data-accuracy]');
        if (hasVerdicts) {
          const line = (key,title) => `<tr data-side="${key}"><th scope="row">${title}</th>
            <td class="${recent[key] && key!=='both'?'warn':''}">${recent[key]}</td><td>${older[key]}</td></tr>`;
          label.innerHTML = `<table aria-label="Unresolved series by check and period">
            <thead><tr><th>Unresolved series</th><th>Last 20 sessions</th><th>Older history</th></tr></thead>
            <tbody>${line('close','Close')}${line('range','Open / high / low')}${line('both','Included in both')}</tbody>
          </table>`;
        } else {
          label.textContent = 'accuracy checks: ' + flagged + ' series flagged';
          label.classList.toggle('warn',flagged > 0);
        }
      }
      const count = $('[data-health]');
      count.textContent = index.series.length + ' series · ' + behind + ' stale' + (failed ? ' · ' + failed + ' failed' : '');
      count.classList.toggle('warn', !!behind || !!failed);
      count.title = 'Index as of ' + index.asof + ' · ' + stored + ' with observations';
      status.title = 'Current series appear first. Sources that refuse cloud IPs are listed separately from failed updates.';
      if (changed) hits();
      host.querySelectorAll('[data-clock]').forEach(node => {
        node.innerHTML = clockText(clocks.get(node.dataset.clock));
      });
    }
    const kind = m => m.bar_type === 'ohlc' ? 'OHLC' : 'close only';
    function included(meta) {
      const clock = clocks.get(meta.id);
      switch (status.value) {
        case 'attention': return clock.deferred;
        case 'failed': return clock.failed;
        case 'source_blocked': return meta.status === 'source_blocked';
        case 'stale': return clock.stale;
        case 'illiquid': return clock.illiquid;
        case 'sparse': return clock.sparse;
        case 'accuracy': return clock.checks?.flagged && (!hasVerdicts || !!clock.checks.review);
        case 'accuracy_recent': return clock.checks?.recent;
        case 'accuracy_recent_close': return clock.checks?.recentSides?.close;
        case 'accuracy_recent_range': return clock.checks?.recentSides?.range;
        case 'accuracy_older': return clock.checks?.older;
        case 'accuracy_older_close': return clock.checks?.olderSides?.close;
        case 'accuracy_older_range': return clock.checks?.olderSides?.range;
        default: return true;
      }
    }
    function addButton(m, compact) {
      const inBasket = basket.has(m.id);
      return `<button data-add="${esc(m.id)}" aria-pressed="${inBasket}" aria-label="${inBasket ? 'Remove' : 'Add'} ${esc(m.id)} ${inBasket ? 'from' : 'to'} basket">${compact ? (inBasket ? '✓' : '+') : (inBasket ? '✓ Basket' : '+ Basket')}</button>`;
    }
    function hits() {
      const forwardsOnly = asset === 'Forwards';
      $('.hist-fwd-filters').hidden = !forwardsOnly;
      const terms = query.value.trim().split(/\s+/).map(tidy);
      const matches = searchable.filter(({meta, terms: tokens}) =>
        included(meta) &&
        (forwardsOnly ? forward(meta) && (!origins.value || meta.id.endsWith('_'+origins.value)) &&
          (!term.value || meta.id.split('_')[2] === term.value) : asset === 'All' || meta.asset_class === asset) &&
        (!region.value || meta.region === region.value) &&
        terms.every(t => tokens.includes(t)));
      const exact = terms.join('');
      const target = identifiers.get(exact) || aliases.get(exact);
      exactMatch = matches.find(entry => entry.meta === target)?.meta;
      const notice = $('[data-exact-note]');
      notice.hidden = target?.status !== 'source_blocked' || (matches.length === 1 && exactMatch === target);
      notice.textContent = notice.hidden ? '' : target.id + ' · ' + blockedNote;
      if (exact) {
        const priority = ({id, meta}) => meta === exactMatch ? 0 : forward(meta) ?
          (meta.id.endsWith('_B') ? 6 : 5) : id.startsWith(terms[0]) ? 1 :
          tidy(meta.aliases) === exact ? 2 : meta.asset_class === 'FX' && id.includes('usd') ? 3 : 4;
        matches.sort((a, b) => priority(a) - priority(b));
      }
      // Stable partition before pagination so even an exact match with a
      // failed update cannot displace a current series on an earlier page.
      const deferred = ({meta}) => {
        const c = clocks.get(meta.id);
        if (meta.status === 'source_blocked') return 4;
        if (c.checks?.recent && !status.value.startsWith('accuracy_older')) return 1;
        if (c.checks?.older) return 2;
        return c.deferred ? 3 : 0;
      };
      matches.sort((a,b) => deferred(a) - deferred(b));
      host.querySelectorAll('[data-class]').forEach(b => b.setAttribute('aria-pressed', b.dataset.class === asset));
      $('[data-total]').textContent = matches.length + (matches.length === 1 ? ' match' : ' matches');
      list.innerHTML = matches.slice(0, show).map(({meta: m}, i) => {
        const id = esc(m.id), ok = valid(m);
        const muted = clocks.get(m.id).deferred;
        const group = deferred(matches[i]);
        const heading = group === 1 ? 'Unresolved · last 20 sessions' :
          group === 2 ? 'Unresolved · older history' : 'Needs attention';
        const divider = muted && (i ? deferred(matches[i-1]) !== group : group < 3) ?
          '<div class="hist-divider">' + heading + '</div>' : '';
        return `${divider}<div class="hist-row" data-muted="${muted}" data-selected="${selected?.meta.id === m.id}">
          <button data-open="${id}" ${ok ? '' : 'disabled'} aria-label="${ok ? 'Chart ' : ''}${id}" aria-describedby="hist-clock-${id}">
            <span><strong>${id}</strong> ${forwardTag(m)} ${m.name === m.id ? '' : esc(m.name)}</span>
            <small>${ok ? `since ${esc(m.first.slice(0, 4))} · ${kind(m)}` :
              esc(m.status === 'source_blocked' ? 'Investing.com · ' + m.symbol : m.source)}</small>
            ${badge(m, true)}
            ${m.status === 'source_blocked' && m.convention ? `<small>${esc(m.convention)}</small>` : ''}
          </button>
          ${ok ? `<button data-table="${id}" aria-label="Table ${id}">Table</button>${addButton(m, true)}` :
            m.status === 'source_blocked' && m.source_url ? sourceLink('former', 'Former source', m.source_url, m.source_note) : ''}
        </div>`;
      }).join('') || '<p class="empty">No matches. Try a ticker or clear your filters.</p>';
      if (matches.length > show) list.insertAdjacentHTML('beforeend', '<button data-more>More results</button>');
    }
    function expand(open) {
      const toggle = $('[data-toggle]');
      list.hidden = !open;
      toggle.hidden = !selected;
      toggle.textContent = open ? 'Hide list' : 'Show list';
      toggle.setAttribute('aria-expanded', open);
    }
    function filter() {
      show = 40;
      hits();
      expand(true);
      list.scrollTop = 0;
    }
    function basketBounds() {
      if (selected && preset !== 'Max') return {from: selected.from, to: selected.to};
      const group = [...basket].map(id => byId.get(id));
      const first = group.map(m => m.first).sort()[0], last = group.map(m => m.last).sort().at(-1);
      return periodBounds({first, last}, preset || '1Y');
    }
    function drawBasket() {
      const panel = $('[data-basket]');
      panel.hidden = !basket.size;
      if (!basket.size) return;
      const {from, to} = basketBounds();
      panel.innerHTML = `<div class="hist-tools"><b>Basket · ${basket.size}</b>
        <button data-workbook ${busy ? 'disabled' : ''}>${busy ? 'Preparing…' : 'Excel workbook'}</button></div>
        <div class="hist-picks">${[...basket].map(id => `<button data-remove="${esc(id)}" aria-label="Remove ${esc(id)}">${esc(id)} ${forwardTag(byId.get(id))} ×</button>`).join('')}</div>
        <small>${esc(from)} – ${esc(to)} · ${preset || 'Custom'}</small>`;
    }
    function toggleBasket(id) {
      if (basket.has(id)) basket.delete(id);
      else basket.add(id);
      drawBasket();
      for (const b of host.querySelectorAll('[data-add]')) {
        if (b.dataset.add === id) b.outerHTML = addButton(byId.get(id), !!b.closest('.hist-row'));
      }
      error('');
    }
    async function download(b, type) {
      error('');
      b.disabled = true;
      try {
        const items = [];
        if (type === 'workbook') {
          busy = true;
          drawBasket();
          const bounds = basketBounds();
          for (const id of [...basket]) {
            const meta = byId.get(id);
            const data = await load(meta);
            if (!alive()) return;
            if (!data.d.some(d => d >= bounds.from && d <= bounds.to)) {
              error(id + ' has no bars in this range. Change the range or remove it from the basket.');
              return;
            }
            items.push({meta, data, ...bounds});
          }
        } else {
          items.push({...selected});
        }
        const writer = await exportModule();
        for (const item of items) {
          item.lagText = timing(item.meta).lagText;
          const day = item.data.d.findLast(d => d <= item.to && d >= item.from);
          item.rankNotes = rankNotes(item.data,item.meta,day);
        }
        if (!alive()) return;
        if (type === 'csv') writer.csv(items[0]);
        else writer.xlsx(items);
      } catch {
        if (alive()) error('Download failed. Refresh the index and try again.');
      } finally {
        if (type === 'workbook') { busy = false; drawBasket(); }
        b.disabled = false;
      }
    }
    function summary() {
      const x = stats(selected.data, selected.meta, rows);
      const r = x.ranks;
      const sample = (label,s) => `<p>${label} · ${s.pct.toFixed(1)}% · n=${s.n}<br>${esc(s.from)} to ${esc(s.to)}</p>`;
      const comparison = !r ? '<p class="note">Percentiles unavailable. Check the close dates and values.</p>' :
        `<details class="hist-ranks"><summary>${esc(r.day)} · Truncated current history ${r.cut.pct.toFixed(1)}% vs full ${r.full.pct.toFixed(1)}%</summary>
          ${sample('Full current history',r.full)}
          ${sample('Truncated current history',r.cut)}
          <p>Share of closes at or below the ${esc(r.day)} close. Both samples start at the first available close.
          Revisions after ${esc(selected.to)} may be included. No archived vintage.</p></details>`;
      const change = x.move == null ? '—' : (x.move > 0 ? '+' : '') + x.move.toFixed(2) + x.unit;
      const vol = x.vol == null ? '—' : x.vol.toFixed(2) + x.unit;
      const gaps = x.printGaps ? ` <small>${x.volPairs} daily move${x.volPairs === 1 ? '' : 's'} · ${x.printGaps} gap${x.printGaps === 1 ? '' : 's'} skipped</small>` : '';
      return `<dl class="hist-summary">
        <div><dt>Change</dt><dd class="${x.move > 0 ? 'pos' : x.move < 0 ? 'neg' : ''}">${change}</dd></div>
        <div title="Annualised standard deviation at 252 sessions, using log returns, yield changes in bp or forward-point changes in pips"><dt>Vol · ann.</dt><dd>${vol}${gaps}</dd></div>
        <div title="Percentage of all closes at or below the selected range’s final close"><dt>Full percentile</dt><dd>${r ? x.rank.toFixed(1)+'%' : '—'}</dd></div>
        <div><dt>High</dt><dd>${num(x.high)} <small>${esc(x.highDay)}</small></dd></div>
        <div><dt>Low</dt><dd>${num(x.low)} <small>${esc(x.lowDay)}</small></dd></div>
      </dl>${comparison}`;
    }
    function table() {
      const {data, meta} = selected;
      const end = rows.length - page * pageSize;
      const part = rows.slice(Math.max(0, end - pageSize), end).reverse();
      const pages = Math.ceil(rows.length / pageSize);
      const fields = forward(meta) ? ['c','spot','forward','differential'] : ['o','h','l','c'];
      const headings = forward(meta) ? ['Pips','Spot','Outright','Diff. % p.a.'] : ['Open','High','Low','Close'];
      const body = part.map(i => `<tr><td>${esc(data.d[i])}</td>${fields.map(k =>
        `<td title="${esc(data[k][i] ?? '')}">${k === 'differential' && data[k][i] != null ? data[k][i].toFixed(4) : num(data[k][i])}</td>`).join('')}</tr>`).join('');
      $('[data-bars]').innerHTML = `
        <div class="hist-tools">
          <span>${rows.length.toLocaleString('en-US')} bars · ${esc(meta.unit)}</span>
          <div class="hist-pages">
            <button data-page="-1" aria-label="Newer" ${page ? '' : 'disabled'}>‹</button>
            <select aria-label="Page">${Array.from({length: pages}, (_, n) =>
              `<option value="${n}" ${page === n ? 'selected' : ''}>${n + 1} / ${pages}</option>`).join('')}</select>
            <button data-page="1" aria-label="Older" ${page + 1 < pages ? '' : 'disabled'}>›</button>
          </div>
        </div>
        <div class="hist-scroll">
          <table data-fwd="${forward(meta)}"><thead><tr><th>Date</th>${headings.map(h => '<th>'+h+'</th>').join('')}</tr></thead>
          <tbody>${body}</tbody></table>
        </div>`;
    }
    function drawRange() {
      const {from, to, data} = selected;
      rows = [];
      data.d.forEach((d, i) => { if (from <= d && d <= to) rows.push(i); });
      page = 0;
      $('[data-from]').value = from;
      $('[data-to]').value = to;
      host.querySelectorAll('[data-range]').forEach(b => b.setAttribute('aria-pressed', b.dataset.range === preset));
      host.querySelectorAll('[data-xlsx],[data-csv],[data-chart]').forEach(b => { b.disabled = !rows.length; });
      $('[data-summary]').innerHTML = rows.length ? summary() : '<p class="empty">No sessions in this range.</p>';
      if (rows.length) table();
      else $('[data-bars]').replaceChildren();
      drawBasket();
    }
    function sourceLink(role, label, url, note) {
      // An invalid locator is displayed as text. Never resolve a relative URL
      // on the desk origin, open a non-web scheme or expose the caller URL.
      try {
        const dest = new URL(url);
        if (dest.protocol === 'https:' && !dest.username && !dest.password && !dest.port &&
            /\.[a-z]{2,}$/i.test(dest.hostname) && !/\.(local|internal|localhost)$/i.test(dest.hostname)) {
          return `<a data-source="${role}" href="${esc(dest.href)}" target="_blank" rel="noopener noreferrer"
            referrerpolicy="no-referrer" title="${esc(note || label)}" aria-label="${esc(label)} (opens in new tab)">${esc(label)}</a>`;
        }
      } catch { /* Missing or malformed public link. */ }
      return esc(label);
    }
    function provenance(m) {
      const split = m.prefix && m.prefix_last && m.primary_first;
      const primary = sourceLink('primary', 'Source: ' + m.source, m.source_url, m.source_note);
      const prefix = split && sourceLink('prefix', 'Earlier: ' + m.prefix, m.prefix_url, m.prefix_note);
      const reference = m.checked || m.second;
      const check = reference ? sourceLink('second', (m.checked ? 'checked vs ' : 'Second source: ') + reference,
        m.second_source_url, m.second_source_note) : '';
      const referenceLink = m.accuracy?.reference;
      const compared = referenceLink && m.accuracy.checks?.secondary?.n > 0;
      return `<span>${m.checked || compared ? '' : 'unchecked' + (check ? ' · ' : '')}${check}</span>
        <span>${primary}${split ? ` <span class="hist-period">${esc(m.primary_first)} – ${esc(m.last)}</span>` : ''}</span>
        ${referenceLink ? `<span>${sourceLink('accuracy', (compared ? 'checked vs ' : 'Reference: ') + referenceLink.name,referenceLink.url)}</span>` : ''}
        ${split ? `<span>${prefix} <span class="hist-period">${esc(m.first)} – ${esc(m.prefix_last)}</span></span>` : ''}`;
    }
    function reviewDetails(m) {
      const lines = quarantineRows(m);
      if (!lines.length) return '';
      const actions = new Set(eventsFor(m).map(q => q.action));
      const urls = [m.source_url,m.second_source_url];
      const links = [];
      const yahoo = urls.find(url => /^https:\/\/finance\.yahoo\.com\//.test(url));
      const duka = urls.find(url => /^https:\/\/(?:www\.)?dukascopy\.(com|bank)\//.test(url));
      if (yahoo && (actions.has('verified_yahoo') || actions.has('verified_cross')))
        links.push(sourceLink('recovery','Recovery source · Yahoo hourly',yahoo));
      if (duka && (actions.has('verified_bi5') || actions.has('verified_chart')))
        links.push(sourceLink('recovery','Recovery source · Dukascopy',duka));
      return `<details class="hist-meta" data-quarantine>
        <summary>Quarantine review · ${eventsFor(m).length} records</summary>
        ${links.join(' · ')}
        ${actions.has('quarantine') ? '<p>Withheld dates are excluded from tables, charts, calculations and downloads.</p>' : ''}
        ${lines.map(line => `<p>${esc(line)}</p>`).join('')}
      </details>`;
    }
    function checkDetails(m) {
      const clock = clocks.get(m.id) || timing(m);
      const report = clock.checks;
      if (!report) return '';
      if (!report.results && !report.review) return clock.banner ? '' : `<div class="hist-note">${esc(report.note)}</div>`;
      const audit = m.accuracy;
      const span = [audit.from,audit.through].filter(Boolean).join(' – ');
      const range = [audit.scope === 'full' ? 'Full history' : 'Recent sessions',span,
        audit.gaps + (audit.gaps === 1 ? ' gap' : ' gaps')].filter(Boolean).join(' · ');
      if (report.review) {
        const groups = [...audit.verdicts.groups].sort((a,b)=>priority[b.verdict]-priority[a.verdict]);
        const rows = groups.map(g=>`<li class="${g.verdict==='UNRESOLVED'?'warn':''}">
          ${esc(g.verdict)} · ${esc(checkName(g.check))} · ${esc(verdictReason(g))}
          <details><summary>${g.dates.length} ${g.dates.length===1?'date':'dates'} · latest ${esc(g.dates.at(-1))}</summary>
            ${esc(g.dates.join(' · '))}</details></li>`);
        const raw = Object.entries(audit.checks).map(checkResult);
        return `<details class="hist-checks">
          <summary>${clock.banner ? 'Check details' : esc(report.summary)}</summary>
          ${audit.verdicts.since ? `<p>Last 20 expected sessions from ${esc(audit.verdicts.since)}</p>` :
            '<p>Session boundary unavailable. Retained findings appear under older history.</p>'}
          <ul>${rows.join('')}</ul>
          <details><summary>Raw checks · ${esc(range)}</summary><ul>
            ${raw.map(c=>`<li>${esc(c.detail)}</li>`).join('')}</ul></details>
        </details>`;
      }
      const line = c => `<li class="${c.status === 'fail' ? 'warn' : ''}">${esc(c.detail)}</li>`;
      return `<details class="hist-checks">
        <summary>${clock.banner ? 'Check details' : esc(report.summary)}</summary>
        <p>${esc(range)}</p><ul>${report.results.map(line).join('')}</ul>
        ${report.earlier.length ? `<strong>Earlier breaches still unresolved</strong><ul>${report.earlier.map(line).join('')}</ul>` : ''}
      </details>`;
    }
    // Optional curve module only becomes reachable with published curve metadata.
    const curvesAvailable = index.series.some(s => s.id.startsWith('CRV_') && valid(s));
    async function openCurve() {
      const version = slot;
      try {
        if (!window.MacroDeskCurves) await import('./history-curves.js');
        if (!alive() || version !== slot) return;
        await window.MacroDeskCurves.open({
          meta: selected.meta, asOf: selected.to, universe: index.series, esc,
          load: async meta => ({meta, data: await load(meta)}),
          showDerived: ({meta, data}) => {
            if (!alive() || version !== slot) return;
            ++slot;
            byId.set(meta.id, meta);
            derived.set(meta.id, data);
            preset = '1Y';
            selected = {meta, data, ...periodBounds(meta, preset)};
            detail();
            hits();
          },
        });
      } catch {
        if (alive() && version === slot) error('Could not load this curve. Try another date or refresh the list.');
      }
    }
    function detail() {
      const {meta: m, data} = selected;
      const dates = data.rolls || [];
      const splice = m.bar_type === 'close' ? '' : m.splice;
      view.innerHTML = `
        <div class="hist-identity">
          <div><h2>${esc(m.id)}</h2><span>${m.name === m.id ? esc(m.asset_class) : esc(m.name)}</span></div>
          ${curvesAvailable && m.asset_class === 'Rates' && (/^(Government|Swap|OIS|IRS)/i.test(m.sub_class) || m.id.startsWith('CRV_') || /^(DFII10|T10YIE|UKREAL10Y|UKBE10Y)$/.test(m.id)) ? '<button data-curve>Curve</button>' : ''}
          <button data-chart>Chart ↗</button>
        </div>
        <div class="hist-caption">
          <span>${kind(m)}</span>
          ${badge(m)}
          ${provenance(m)}
        </div>
        ${reviewDetails(m)}
        ${checkDetails(m)}
        ${forward(m) ? `<div class="hist-fwd-note">${forwardTag(m)} <span>Diff. = annualised implied yield differential.</span></div>` : ''}
        ${splice ? `<div class="hist-note">close only before ${esc(splice)}</div>` : ''}
        <details class="hist-meta">
          <summary>Source notes · ${esc(m.unit)}${dates.length ? ' · ' + dates.length + ' rolls' : ''}</summary>
          <p>${esc(m.symbol)} · ${esc(m.calendar)} · ${esc(m.first)} – ${esc(m.last)}</p>
          ${m.source_note ? `<p><b>${esc(m.source)}</b> · ${esc(m.source_note)}</p>` : ''}
          ${m.prefix_last && m.prefix_note ? `<p><b>${esc(m.prefix)}</b> · ${esc(m.prefix_note)}</p>` : ''}
          ${m.second_source_note ? `<p><b>${esc(m.second)}</b> · ${esc(m.second_source_note)}</p>` : ''}
          ${forward(m) ? `<p>${esc(data.method)}</p>` : ''}
          ${m.convention ? `<p>${esc(m.convention)}</p>` : ''}
          ${m.roll_note ? `<p>${esc(m.roll_note)}</p>` : ''}
          ${dates.length ? `<p class="hist-rolls">Roll dates · ${esc(dates.join(', '))}</p>` : ''}
          <p>${esc(m.licence)}</p>
          <p>High and low include closes on days without a range. Vol uses 252 sessions and daily log returns, yield changes in bp or forward-point changes in pips. Percentile compares the final close with all historical closes.</p>
          ${m.cadence === 'print' ? '<p>Print volatility uses adjacent days and Friday to Monday only. Other gaps, including holidays, are excluded. At least two daily moves are needed.</p>' : ''}
        </details>
        <div class="hist-tenors">${tenors.map(t => `<button data-range="${t}">${t}</button>`).join('')}</div>
        <div class="hist-dates">${['from', 'to'].map(key => `
          <label>${key === 'from' ? 'From' : 'To'}<input type="date" data-${key} min="${esc(m.first)}" max="${esc(m.last)}"></label>`).join('')}
        </div>
        <div data-summary></div>
        <div class="hist-actions">${addButton(m, false)}
          <button data-xlsx>Excel</button><button data-csv>CSV</button>
        </div>
        <div data-bars></div>`;
      drawRange();
    }
    async function chart(item, version, service) {
      try {
        const api = await service;
        if (alive() && version === slot) await api.open({...item, lagText: timing(item.meta).lagText});
      } catch {
        if (alive() && version === slot) error('Chart unavailable. The table is still available.');
      }
    }
    async function choose(id, withChart) {
      error('');
      const meta = byId.get(id), version = ++slot;
      if (!valid(meta)) return;
      const service = withChart && Promise.resolve(openChart()).catch(() => null);
      selected = null;
      preset = '1Y';
      view.textContent = 'Loading ' + id + '…';
      try {
        const data = await load(meta);
        if (!alive() || version !== slot) return;
        const visible = data.d.length && (data.d[0] !== meta.first || data.d.at(-1) !== meta.last)
          ? {...meta, storedLast:meta.last, first:data.d[0], last:data.d.at(-1)} : meta;
        selected = {data, meta:visible, ...periodBounds(visible, preset)};
        hits();
        detail();
        const mobile = window.matchMedia('(max-width: 799px)').matches;
        expand(!mobile);
        if (mobile && host.getBoundingClientRect().top < 0) window.scrollTo(0, 0);
        // Wrapped Analytics tabs can push the first observation below a phone screen.
        if (mobile && !withChart) view.querySelector('.hist-scroll tbody tr')?.scrollIntoView?.({block:'nearest'});
        if (withChart && rows.length) await chart(selected, version, service);
      } catch {
        if (!alive() || version !== slot) return;
        selected = null;
        view.textContent = 'Could not load ' + id + '. Refresh the list to retry.';
        expand(true);
      }
    }
    function changeDate(field, value) {
      const {first, last} = selected.meta;
      const d = value || selected[field];
      selected[field] = d < first ? first : d > last ? last : d;
      if (selected.from > selected.to) selected[field === 'from' ? 'to' : 'from'] = selected[field];
      preset = null;
      drawRange();
    }
    query.oninput = filter;
    query.onfocus = () => expand(true);
    query.onkeydown = e => {
      // An exact ticker can sit below current aliases, even beyond the first
      // page. Never open a different instrument when its own file is absent.
      if (e.key === 'Enter') {
        // On a cache hit the dialog can focus Close before this key is
        // released. Consume the Enter here so it cannot activate Close.
        e.preventDefault();
        const key = tidy(query.value);
        if (!exactMatch && !identifiers.has(key) && !aliases.has(key)) list.querySelector('[data-open]:not(:disabled)')?.click();
        else if (valid(exactMatch)) choose(exactMatch.id,true);
      }
      if (e.key === 'Escape' && selected) expand(false);
    };
    host.onchange = e => {
      const input = e.target;
      if (input === region || input === origins || input === term || input === status) filter();
      else if (input.hasAttribute('data-from')) changeDate('from', input.value);
      else if (input.hasAttribute('data-to')) changeDate('to', input.value);
      else if (input.matches('.hist-pages select')) { page = Number(input.value); table(); }
    };
    host.onclick = e => {
      const b = e.target.closest('button');
      if (!b || b.disabled || !alive()) return;
      const k = b.dataset;
      error('');
      if (k.class) { asset = k.class; filter(); }
      else if (k.add || k.remove) toggleBasket(k.add || k.remove);
      else if (k.open || k.table) choose(k.open || k.table, !!k.open);
      else if (k.range) {
        preset = k.range;
        Object.assign(selected, periodBounds(selected.meta, preset));
        drawRange();
      } else if (k.page) { page += Number(k.page); table(); }
      else if ('more' in k) { show += 40; hits(); }
      else if ('toggle' in k) expand(list.hidden);
      else if ('curve' in k) openCurve();
      else if ('chart' in k) chart(selected, slot, openChart());
      else if ('xlsx' in k) download(b, 'xlsx');
      else if ('csv' in k) download(b, 'csv');
      else if ('workbook' in k) download(b, 'workbook');
      else if ('refresh' in k) render(el, {esc, session, active});
    };
    freshness();
    hits();
    drawBasket();
    timer = setInterval(freshness, 60000);
  }
  window.MacroDeskHistory = { render, unmount, clear, timing, quarantineRows, closeRanks, rankNotes };
})();
