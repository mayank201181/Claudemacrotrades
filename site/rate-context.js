// One published Technicals snapshot supplies both views. Dates and sources
// are whitelisted before rendering. A later build never refreshes an old bar.
(() => {
  'use strict';
  const spread = 'USD5YSPREAD';
  const ids = ['DFII10','T10YIE',spread];
  const names = ['10Y TIPS real yield','10Y breakeven','5Y SOFR swap spread'];
  const DAY = 86400000;
  const ny = new Intl.DateTimeFormat('en-US', {timeZone:'America/New_York', hourCycle:'h23',
    year:'numeric', month:'2-digit', day:'2-digit', hour:'2-digit'});
  const parts = t => Object.fromEntries(ny.formatToParts(t).map(p => [p.type,p.value]));
  const day = v => typeof v === 'string' && /^\d{4}-\d\d-\d\d$/.test(v) &&
    Number.isFinite(Date.parse(v)) && new Date(v).toISOString().slice(0,10) === v;
  const stamp = v => typeof v === 'string' && day(v.slice(0,10)) &&
    /T(?:[01]\d|2[0-3]):\d\d:\d\d(?:\.\d{1,6})?(?:Z|\+00:00)$/.test(v) ? Date.parse(v) : NaN;
  const number = v => Number.isFinite(v) && Math.abs(v) <= 6000 && +v.toFixed(2) === v;
  const bp = v => number(v) ? (v > 0 ? '+' : v < 0 ? '−' : '') + Math.abs(v) : '—';
  function read(doc) {
    const built = stamp(doc?.snapshot_utc);
    if (doc?.schema !== 1 || !/^[0-9a-f]{20}$/.test(doc.build_id) || !(built <= Date.now()) ||
        doc.as_of !== doc.snapshot_utc.slice(0,10) || !Array.isArray(doc.assets)) return [];
    const nyBuild = parts(built);
    const cutoff = Date.UTC(+nyBuild.year,+nyBuild.month-1,+nyBuild.day) - (+nyBuild.hour < 17 ? DAY : 0);
    const recent = id => {
      const matches = doc.assets.filter(a => a?.id === id);
      const a = matches[0], m = a?.rate_move, tape = id === spread;
      const through = Date.parse(a?.daily);
      const expiry = stamp(m?.expires_utc);
      if (matches.length !== 1 || !m || a.retained || a.underlying !== id || a.group !== 'Rates' ||
          a.barType !== 'close-only' || !['fresh','stale'].includes(a.status) ||
          !Number.isInteger(a.sessions_behind) || a.sessions_behind < 0 ||
          !day(a.daily) || a.daily !== a.last_bar_date || m.as_of !== a.daily || a.as_of !== doc.as_of ||
          through > cutoff || (tape && through + 2*DAY > built) ||
          !(through < expiry && expiry < through + 6*DAY && parts(expiry).hour === '17') ||
          !(tape ? m.source === 'DTCC + US Treasury' : ['FRED','US Treasury'].includes(m.source))) return null;
      const nextTape = stamp(m.next_tape_utc);
      if (tape && !(through + 3*DAY <= nextTape && nextTape <= through + 8*DAY && nextTape % DAY === 0)) return null;
      const lag = window.MacroDeskLagLabel?.(a.daily,id);
      const stale = a.status === 'stale' || a.sessions_behind > 0 || Date.now() >= expiry ||
        !!lag;
      for (const n of [5,21]) {
        const base = m['base_'+n], change = m['change_'+n+'_bp'];
        const span = (through - Date.parse(base)) / DAY;
        if (!day(base) || span < n || span > (n === 5 ? 13 : 40) ||
            !(change === null || (number(change) && (tape || Number.isInteger(change))))) return null;
      }
      const comparable = [5,21].some(n => number(m['change_'+n+'_bp']));
      if (tape && comparable && !number(m.spread_bp)) return null;
      const tapeAge = !tape ? '' : Date.now() < nextTape ? 'latest eligible DTCC day' : 'older than latest eligible DTCC day';
      return {...m, stale, comparable, tapeAge, lag};
    };
    const rows = ids.map(recent);
    const [real,be] = rows;
    if (!real || !be || ['as_of','base_5','base_21','source','expires_utc','stale'].some(k => real[k] !== be[k])) {
      rows[0] = rows[1] = null;
    }
    return rows;
  }
  const dateTag = value => '<time>' + value + '</time>';
  const dated = m => [dateTag(m.as_of), m.source, m.stale && ((m.lag || '<b class="ti-lag">stale</b>') + ' vs NY cash'),
    m.tapeAge].filter(Boolean).join(' · ');
  function drivers(doc) {
    const [real,be,swap] = read(doc);
    const pair = [], tape = [];
    for (const n of [5,21]) {
      const k = 'change_'+n+'_bp', b = 'base_'+n;
      const label = n === 5 ? '1w' : '1m';
      if (number(real?.[k]) && number(be?.[k])) {
        pair.push(label + ' ' + bp(real[k]+be[k]) + 'bp (' + bp(real[k]) + ' TIPS real, ' + bp(be[k]) +
          ' breakeven) <span class="muted small">vs ' + dateTag(real[b]) + '</span>');
      }
      if (number(swap?.[k])) tape.push(label + ' ' + bp(swap[k]) + 'bp <span class="muted small">vs ' + dateTag(swap[b]) + '</span>');
    }
    return '<b>US 10Y nominal</b> ' + (pair.length ? '<span class="muted small">· ' + dated(real) +
      '</span><br>' + pair.join('<br>') : 'real / breakeven split unavailable') +
      '<br><b>USD 5Y swap spread</b> ' + (tape.length ? bp(swap.spread_bp) + 'bp <span class="muted small">· ' +
        dated(swap) + '</span><br>' + tape.join(' · ') +
        '<br><span class="muted small">SOFR OIS trades from 15:00 to 17:00 New York less Treasury par of about 15:30.</span>' : 'unavailable');
  }
  function technicals(doc, only) {
    if ((only && !ids.includes(only)) || !doc.assets.some(a => ids.includes(a.id))) return '';
    const rows = read(doc);
    const body = ids.map((id,i) => {
      if (only && only !== id) return '';
      const m = rows[i];
      const label = only || !doc.assets.some(a => a.id === id) ? names[i] :
        '<button type="button" class="ti-open" data-open="' + id + '">' + names[i] + '</button>';
      const level = id === spread && m?.comparable ? ' ' + bp(m.spread_bp) + 'bp' : '';
      return '<tr><th scope="row">' + label + level + '<small>' + (m ? dated(m) : 'Unavailable') + '</small></th>' +
        [5,21].map(n => '<td>' + bp(m?.['change_'+n+'_bp']) + (m ? '<small>vs ' + m['base_'+n] + '</small>' : '') +
          '</td>').join('') + '</tr>';
    }).join('');
    return '<table class="ti-us-rates" aria-label="US rates, daily changes in bp"><thead><tr><th scope="col">US rates · daily</th>' +
      '<th scope="col">1w Δ bp</th><th scope="col">1m Δ bp</th></tr></thead><tbody>' + body + '</tbody></table>' +
      '<p class="small muted">5 and 21 US bond sessions. A dash means no matched observation. ' +
      (!only || only === spread ? '5Y spread uses SOFR OIS trades from 15:00 to 17:00 New York less Treasury par of about 15:30. Indicative.' :
        '10Y nominal par equals TIPS real yield plus breakeven.') + '</p>';
  }
  window.MacroDeskRealRates = {drivers, technicals};
})();
