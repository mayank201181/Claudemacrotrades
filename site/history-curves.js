// History's term-structure sheet. No vendor or prices are loaded before "Curve".
(() => {
  'use strict';
  const structures = {
    '2s10s': {weights:{'2Y':-1, '10Y':1}, formula:'10Y − 2Y'},
    '5s30s': {weights:{'5Y':-1, '30Y':1}, formula:'30Y − 5Y'},
    '2s5s10s': {weights:{'2Y':-1, '5Y':2, '10Y':-1}, formula:'2 × 5Y − 2Y − 10Y'},
  };
  const offsets = [['As of',0],['1M',1],['3M',3],['1Y',12],['5Y',60]];
  const regions = {
    USD:'US', GBP:'UK', EUR:'EU', JPY:'JP', CAD:'CA', AUD:'AU', NZD:'NZ', CHF:'CH',
    MXN:'MX', COP:'CO', CLP:'CL', PLN:'PL', HUF:'HU', KRW:'KR', TWD:'TW', THB:'TH',
    SGD:'SG', INR:'IN', MYR:'MY', CNY:'CN', SEK:'SE', NOK:'NO', ZAR:'ZA', HKD:'HK',
  };
  const months = t => parseFloat(t) * ({D:12/365, W:12/52, M:1, Y:12}[t.at(-1)]);
  const inflation = new Map([['DFII10','US_REAL'], ['T10YIE','US_BE'],
    ['UKREAL10Y','UK_REAL'], ['UKBE10Y','UK_BE']]);
  function identity(m) {
    if (m.asset_class !== 'Rates' || !['bp','%'].includes(m.unit)) return null;
    if (inflation.has(m.id)) {
      const [market,family] = inflation.get(m.id).split('_');
      return {market,family,tenor:'10Y'};
    }
    const curve = /^CRV_([A-Z]{2,3})_(GOV|REAL|BE|SWAP(?:\d+M)?|IRS|OIS)_(\d+(?:\.\d+)?[DWMY])$/.exec(m.id);
    if (curve) return {market:regions[curve[1]] || curve[1], family:curve[2], tenor:curve[3]};
    const gov = /^([A-Z]{2})(\d+[MY])$/.exec(m.id);
    if (gov && m.sub_class === 'Government') return {market:gov[1], family:'BENCH', tenor:gov[2]};
    const swap = /^([A-Z]{3})(\d+[MY])([A-Z0-9]+)$/.exec(m.id);
    if (swap && m.sub_class === 'Swap') return {market:regions[swap[1]] || swap[1], tenor:swap[2],
      family:m.id === 'HUF5YIRS' ? 'IRS' : m.id === 'EUR5YEURIBOR6M' ? 'SWAP6M' : 'SWAP'};
    return null;
  }
  function members(meta, universe) {
    const target = identity(meta);
    if (!target) return [];
    const same = universe.map(m => ({meta:m, ...identity(m)})).filter(x => x.market === target.market);
    // Separate official fitted curves from benchmark yields and DTCC prints.
    // Keep the chosen leg when more than one provider covers the same tenor.
    const unique = new Map();
    for (const x of same) {
      if (x.family !== target.family) continue;
      // The four older bp series are entry points to their publisher's
      // curve. Prefer a complete, consistently sourced CRV family.
      if (inflation.has(x.meta.id) && same.some(y => y.family === x.family && y.tenor === x.tenor &&
          y.meta.id.startsWith('CRV_') && y.meta.rows)) continue;
      const rank = (x.meta.id === meta.id ? 4 : 0) + (x.meta.rows ? 2 : 0) + Number(x.meta.id.startsWith('CRV_'));
      if (!unique.has(x.tenor) || unique.get(x.tenor).rank < rank) unique.set(x.tenor, {...x, rank});
    }
    return [...unique.values()].sort((a,b) => months(a.tenor) - months(b.tenor));
  }
  function prior(to, n) {
    const [y,m,d] = to.split('-').map(Number);
    const date = new Date(Date.UTC(y,m-n,0));
    date.setUTCDate(Math.min(d,date.getUTCDate()));
    return date.toISOString().slice(0,10);
  }
  function atOrBefore(days, target) {
    let lo = 0, hi = days.length;
    while (lo < hi) {
      const mid = Math.floor((lo + hi) / 2);
      if (days[mid] <= target) lo = mid + 1;
      else hi = mid;
    }
    return lo ? days[lo-1] : '';
  }
  function bp(leg, day) {
    const quote = leg.data?.c[leg.lookup.get(day)];
    return Number.isFinite(quote) ? quote * (leg.meta.unit === '%' ? 100 : 1) : null;
  }
  function snapshots(legs, days, asof) {
    // All tenors in a snapshot must share one observed market date. No
    // per-tenor carry, look-ahead or interpolation across a missing leg.
    return offsets.map(([label,n]) => {
      const target = prior(asof,n);
      const day = atOrBefore(days,target);
      return {label, target, day, values:legs.map(leg => bp(leg,day))};
    });
  }
  function derived(legs, name, asOf) {
    const {weights,formula} = structures[name];
    const required = Object.keys(weights).map(t => legs.find(x => x.tenor === t));
    if (required.some(x => !x?.data)) return null;
    const [base] = required;
    const d = [], c = [];
    for (const day of base.data.d) {
      if (asOf && day > asOf) break;
      const values = required.map(x => bp(x,day));
      if (values.some(v => v === null)) continue;
      const value = values.reduce((sum,v,j) => sum + v * weights[required[j].tenor], 0);
      d.push(day);
      c.push(+value.toFixed(10));
    }
    if (!d.length) return null;
    const id = 'DRV_' + base.market + '_' + base.family + '_' + name.toUpperCase();
    const missing = Array(d.length).fill(null), last = d.at(-1);
    const lag = x => (x.meta.raw_lag ?? x.meta.stale ?? 0) + x.data.d.length - 1 - x.lookup.get(last);
    const slowest = required.reduce((a,b) => lag(a) > lag(b) ? a : b);
    const issues = required.map(x => x.meta.status);
    const status = ['failed','blocked','unavailable','below_depth','mismatch'].find(s => issues.includes(s)) || 'ok';
    const failureCode = required.find(x => x.meta.status === status)?.meta.failure_code;
    const schedule = {};
    if (required.every(x => Number.isInteger(x.meta.raw_lag) && Number.isInteger(x.meta.normal_lag))) {
      // A curve spread cannot arrive before every constituent is due. An SDR
      // spread is intermittent even if the most recent prints all coincide.
      schedule.cadence = required.some(x => x.meta.cadence === 'print') ? 'print' : slowest.meta.cadence;
      schedule.raw_lag = lag(slowest);
      schedule.normal_lag = Math.max(...required.map(x => x.meta.normal_lag));
      schedule.allowances = (slowest.meta.next || []).map((_,i) =>
        Math.max(...required.map(x => x.meta.allowances?.[i] ?? x.meta.normal_lag)));
      // An intraday publication or a holiday pause applies to the spread too.
      // Inherit only a shared calendar. Never borrow one leg's exceptions for another.
      const clock = m => JSON.stringify([m.calendar, m.expected, m.next, m.release]);
      if (slowest.meta.release && required.every(x => clock(x.meta) === clock(slowest.meta))) {
        schedule.release = slowest.meta.release;
      }
    }
    const notes = required.map(({meta:m}) => [m.id,m.source,m.source_url,m.source_note,m.second,m.second_source_url,
      m.prefix_last && (m.prefix + ' through ' + m.prefix_last + ' ' + (m.prefix_url || ''))].filter(Boolean).join(' · '));
    return {
      meta:{
        id, name:base.market + ' ' + base.family + ' ' + name + (name === '2s5s10s' ? ' fly' : ''),
        asset_class:'Rates', sub_class:'Curve spread', region:base.meta.region, aliases:name,
        calendar:base.meta.calendar, unit:'bp', bar_type:'close', source:'Stored closes · ' + required[0].meta.source,
        source_note:notes.join(' / '), source_url:required[0].meta.source_url, symbol:formula,
        convention:formula + ' in bp. Only dates observed on every leg.', licence:'Internal use only.',
        first:d[0], primary_first:d[0], last, rows:d.length, checked:'', second:'', splice:'', prefix:'',
        checkInputs:required.map(({meta:m}) => ({id:m.id,accuracy:m.accuracy,quarantine:m.quarantine,expected:m.expected})),
        roll_note:'', ...schedule, next:slowest.meta.next || [],
        stale:schedule.cadence === 'print' ? 0 : Math.max(0,lag(slowest) - (schedule.release?.lag ?? schedule.normal_lag ?? 0)),
        status, failure_code:failureCode,
      },
      data:{id,d,c,o:missing,h:missing,l:missing,rolls:[]},
    };
  }
  function curveRanks({data,meta,lookup},columns) {
    // Rank only a quote on the selected common session, using the complete
    // tenor history before the dated snapshot columns are projected.
    const day = columns[0]?.day;
    return window.MacroDeskHistory?.rankNotes?.(data,meta,lookup?.has(day) ? day : null)
      || ['Unavailable','Unavailable'];
  }
  function workbookItems(legs, columns) {
    const dates = [...new Set(columns.map(c => c.day).filter(Boolean))].sort();
    return legs.map(({meta,data,lookup}) => {
      const indices = data ? dates.filter(d => lookup.has(d)).map(d => lookup.get(d)) : [];
      const subset = {id:meta.id,rolls:[]};
      for (const key of 'dohlc') subset[key] = indices.map(i => data[key][i]);
      const note = data ? 'Blank cells mean no observed quote.' :
        meta.rows ? 'Load failed. No quotes exported for this tenor.' : 'No stored quotes for this tenor.';
      return {rankNotes:curveRanks({meta,data,lookup},columns),meta:{...meta, convention:[meta.convention,'Dated curve snapshots.',note,
        columns.map(c => c.label + ' ' + (c.day || 'unavailable')).join(' · ')].filter(Boolean).join(' ')},data:subset};
    });
  }

  let pending, active;
  function library() {
    if (window.LightweightCharts) return Promise.resolve(window.LightweightCharts);
    if (!pending) pending = new Promise(resolve => {
      const s = document.createElement('script');
      s.src = '/vendor/lightweight-charts-5.3.0/lightweight-charts.standalone.production.js';
      s.onload = () => resolve(window.LightweightCharts);
      s.onerror = () => { pending = null; resolve(null); };
      document.head.append(s);
    });
    return pending;
  }
  const pct = x => x == null ? '—' : (x / 100).toFixed(3);
  function plot(api, node, legs, columns, colors, quote) {
    const css = getComputedStyle(node);
    const color = n => css.getPropertyValue('--' + n).trim();
    // Categorical tenor axis. All formatter paths display tenor labels rather
    // than treating successive points on the curve as successive sessions.
    const title = n => legs[n-1]?.tenor || '';
    const chart = api.createChart(node, {
      autoSize:true,
      layout:{background:{type:'solid',color:color('panel')},textColor:color('muted'),fontSize:11},
      grid:{horzLines:{color:color('line')},vertLines:{visible:false}},
      localization:{timeFormatter:title},
      timeScale:{tickMarkFormatter:title, timeVisible:true, secondsVisible:true, minBarSpacing:1,
        fixLeftEdge:true,fixRightEdge:true,lockVisibleTimeRangeOnResize:true},
      rightPriceScale:{scaleMargins:{top:.1,bottom:.1}},
      handleScroll:{mouseWheel:true,pressedMouseMove:true,horzTouchDrag:true,vertTouchDrag:false},
      handleScale:{mouseWheel:true,pinch:true,axisDoubleClickReset:true,axisPressedMouseMove:true},
    });
    for (let j=columns.length-1; j>=0; --j) {
      const column = columns[j];
      if (!column.day) continue;
      const line = chart.addSeries(api.LineSeries, {
        color:colors[j],lineWidth:j ? 1 : 3,priceLineVisible:false,lastValueVisible:false,
        pointMarkersVisible:true,pointMarkersRadius:j ? 2 : 3,priceFormat:{type:'price',precision:3,minMove:.001},
      });
      line.setData(column.values.map((v,i) => v == null ? {time:i+1} : {
        time:i+1,value:v/100,...(column.values[i+1] === null ? {color:'transparent'} : {}),
      }));
    }
    chart.subscribeCrosshairMove(e => { if (title(e.time)) quote(e.time-1); });
    chart.timeScale().fitContent();
    return chart;
  }

  async function open({meta, universe, load, esc, showDerived, asOf}, replacing = false) {
    if (active) return;
    const group = members(meta,universe);
    if (!group.length) throw Error('No compatible tenors.');
    if (inflation.has(meta.id)) meta = group.find(x => x.tenor === '10Y')?.meta || meta;
    const sheet = document.createElement('dialog');
    sheet.className = 'tc-sheet history-curves';
    sheet.setAttribute('aria-labelledby','curve-title');
    sheet.innerHTML = `
      <style>
        .history-curves { font-variant-numeric:tabular-nums; }
        .history-curves .tc-heading h2 { font:650 1.25rem/1.3 var(--sans); }
        .history-curves button { font-size:13px; min-height:36px; }
        .history-curves button:disabled { opacity:.5; cursor:default; }
        .history-curves input { font:16px var(--sans); border:1px solid var(--line); border-radius:6px; min-height:38px; background:var(--bg); color:var(--ink); padding-inline:5px; }
        .history-curves .tc-tools { gap:6px; flex-wrap:wrap; }
        .history-curves .tc-tools input { margin-right:auto; }
        .history-curves .tc-plot { height:clamp(190px,27dvh,355px); touch-action:none; }
        .history-curves .curve-legend { display:flex; flex-wrap:wrap; gap:5px 14px; margin:10px 0; }
        .history-curves .curve-legend span { font-size:12px; border-left:4px solid; padding-left:5px; }
        .history-curves .curve-legend b { margin-right:4px; }
        .history-curves .curve-compare { overflow:auto; max-height:36dvh; border-block:1px solid var(--line); }
        .history-curves table { width:100%; font-size:12px; border-collapse:separate; border-spacing:0; text-align:right; }
        .history-curves th,.history-curves td { white-space:nowrap; padding:6px 3px; }
        .history-curves th { position:sticky; top:0; background:var(--panel-2); }
        .history-curves th:first-child,.history-curves td:first-child { text-align:left; }
        .history-curves td:nth-child(2) { font-weight:650; }
        .history-curves [aria-current=true] td { background:var(--accent-soft); }
        .history-curves .curve-links { display:flex; gap:6px; flex-wrap:wrap; margin:.55rem 0; }
        .history-curves .curve-links button { flex:1; color:var(--accent); }
        .history-curves p { font-size:12px; color:var(--muted); margin:.35rem 0; }
        .history-curves [data-issue] { color:var(--warn); }
        .history-curves details { overflow-wrap:anywhere; }
        .history-curves [data-quote] { min-height:2.4em; background:var(--panel-2); padding:6px; border-radius:6px; color:var(--ink); }
        .history-curves [data-family] { font-size:13px; max-width:100%; }
        @media(min-width:700px){ .history-curves td,.history-curves th { padding:8px; font-size:14px; } }
      </style>
      <header class="tc-heading"><div><h2 id="curve-title"></h2><p></p></div>
        <select data-family aria-label="Curve family" hidden></select><button data-close>Close</button></header>
      <div role="status">Loading stored tenors…</div>
      <section hidden>
        <div class="tc-tools">
          <input type="date" data-asof aria-label="Curve date">
          <button data-reset>Reset</button><button data-curve-xlsx>Excel</button><button data-curve-csv>CSV</button>
        </div>
        <p data-convention hidden></p>
        <p data-issue role="alert"></p>
        <div class="curve-legend"></div>
        <div class="tc-plot" data-curve-plot></div>
        <p data-quote></p>
        <div class="curve-compare"><table><thead></thead><tbody></tbody></table></div>
        <p>Yields in % · latest session on or before each target · — unquoted</p>
        <strong>Spread history · bp</strong>
        <div class="curve-links"></div>
        <p data-formulas></p>
        <details><summary>Underlying tenors and sources</summary><div></div></details>
        <div class="tc-credit"><a href="https://www.tradingview.com/" target="_blank" rel="noopener noreferrer">TradingView Lightweight Charts™ · © 2025 TradingView, Inc.</a></div>
      </section>`;
    const $ = s => sheet.querySelector(s);
    const trigger = document.activeElement;
    const token = String(Date.now());
    const back = () => { if (history.state?.historyCurve !== token) close(false); };
    let chart, clockTimer;
    function close(pop = true) {
      if (active !== close) return;
      active = null;
      clearInterval(clockTimer);
      window.removeEventListener('popstate',back);
      chart?.remove();
      sheet.close();
      sheet.remove();
      if (trigger?.isConnected) trigger.focus({preventScroll:true});
      if (pop && history.state?.historyCurve === token) history.back();
    }
    active = close;
    const {market,family} = identity(meta);
    const labels = {GOV:'government',BENCH:'benchmark',SWAP:'DTCC swap',SWAP6M:'DTCC 6M swap',
      REAL:'real yield',BE:'breakeven'};
    if (family === 'REAL' || family === 'BE') {
      const info = $('[data-convention]');
      info.hidden = false;
      info.textContent = market === 'UK' ? 'BoE GLC · RPI-linked gilts · continuously compounded spot'
        : 'US constant maturities · ' + (family === 'BE' ? 'same-date nominal par less TIPS real par' : 'TIPS real par');
    }
    $('#curve-title').textContent = market + ' ' + (labels[family] || family) + ' curve';
    $('.tc-heading p').textContent = meta.id + ' · as of ' + meta.last;
    document.body.append(sheet);
    sheet.showModal();
    if (replacing) history.replaceState({...history.state,historyCurve:token},'');
    else history.pushState({...history.state,historyCurve:token},'');
    window.addEventListener('popstate',back);
    sheet.addEventListener('cancel', e => { e.preventDefault(); close(); });
    $('[data-close]').onclick = () => close();
    const renderer = library();
    const legs = [];
    for (let i=0; i<group.length; i+=5) {
      if (active !== close) return;
      legs.push(...await Promise.all(group.slice(i,i+5).map(async leg => {
        if (!leg.meta.rows) return leg;
        try {
          const {data} = await load(leg.meta);
          if (data.id !== leg.meta.id || !data.d.length) return leg;
          return {...leg,data,lookup:new Map(data.d.map((day,i) => [day,i]))};
        } catch { return leg; }
      })));
    }
    if (active !== close) return;
    const days = [...new Set(legs.flatMap(x => x.data?.d || []))].sort();
    if (!days.length) {
      $('[role=status]').textContent = 'No curve observations available. Refresh History and try again.';
      return;
    }
    const api = await renderer;
    if (active !== close) return;
    $('[role=status]').hidden = true;
    $('section').hidden = false;
    const picker = $('[data-asof]');
    picker.min = days[0];
    picker.max = days.at(-1);
    // Offer the other families for this market without stitching different
    // curve definitions together or fetching an unchosen family.
    const choices = new Map([[family,meta]]);
    const target = identity(meta).tenor;
    for (const item of universe) {
      const id = identity(item);
      if (!item.rows || id?.market !== market || id.family === family) continue;
      if (!choices.has(id.family) || (id.tenor === target && !inflation.has(item.id))) choices.set(id.family,item);
    }
    if (choices.size > 1) {
      $('#curve-title').textContent = market + ' curve';
      const publishers = new Set(legs.map(x => x.meta.source));
      $('.tc-heading p').textContent = publishers.size === 1 ? meta.source : publishers.size + ' sources · see tenors';
      const select = $('[data-family]');
      select.hidden = false;
      for (const kind of choices.keys()) {
        const label = labels[kind] || kind;
        select.add(new Option(label[0].toUpperCase()+label.slice(1), kind));
      }
      select.onchange = () => {
        const next = choices.get(select.value);
        close(false);
        open({meta:next,universe,load,esc,showDerived,asOf:picker.value},true);
      };
    }
    const colors = getComputedStyle(document.documentElement).colorScheme === 'dark'
      ? ['#2dd4bf','#60a5fa','#fbbf24','#c4b5fd','#fb7185'] : ['#0f766e','#2563eb','#b45309','#7c3aed','#c02652'];
    const issue = $('[data-issue]');
    const banner = document.createElement('div');
    banner.className = 'hist-banner';
    banner.setAttribute('role','status');
    function caution(x,clock) {
      if (!x.data) return x.meta.rows ? 'unavailable · load failed' : clock?.warning || 'unavailable';
      if (clock) return clock.warning;
      const n = (x.meta.stale || 0) + (x.meta.next || []).filter(s => Date.parse(s) <= Date.now()).length;
      return [n ? 'stale by ' + n + (n === 1 ? ' day' : ' days') : '',
        x.meta.status === 'failed' ? 'update failed' : x.meta.status === 'mismatch' ? 'source mismatch' : ''].filter(Boolean).join(', ');
    }
    function updateClocks() {
      const warnings = [];
      const note = window.MacroDeskHistory?.timing?.(meta)?.banner;
      if (note) {
        banner.textContent = meta.id + ' · ' + note;
        if (!banner.parentNode) issue.before(banner);
      } else banner.remove();
      legs.forEach((leg,i) => {
        const clock = window.MacroDeskHistory?.timing?.(leg.meta);
        const alert = caution(leg,clock);
        if (alert && (!note || leg.meta.id !== meta.id || !leg.data)) warnings.push(leg.tenor + ' ' + alert);
        const stored = clock?.note || leg.meta.last || 'unavailable';
        $('[data-observed="' + i + '"]').textContent = !leg.data && leg.meta.rows ? 'Load failed · ' + stored : stored;
      });
      if (picker.value && picker.value < picker.min) warnings.unshift('No observed nodes on or before ' + picker.value);
      issue.textContent = warnings.join(' · ');
    }
    $('details div').innerHTML = legs.map(({meta:m},i) => {
      const link = /^https:\/\/[a-z0-9.-]+\.[a-z]+\//i.test(m.source_url || '')
        ? `<a href="${esc(m.source_url)}" target="_blank" rel="noopener noreferrer">${esc(m.source)}</a>`
        : esc(m.source);
      return `<p><b>${esc(m.id)}</b> · ${link} · <span data-observed="${i}"></span><br>${esc(m.source_note || m.convention || '')}</p>`;
    }).join('');
    clockTimer = setInterval(updateClocks,60000);
    let columns;
    function readout(i) {
      $('[data-quote]').textContent = legs[i].tenor + ' · ' + columns.map(c =>
        c.label + ' ' + pct(c.values[i])).join(' · ');
      sheet.querySelectorAll('tbody tr').forEach((row,j) => row.setAttribute('aria-current',i === j));
    }
    function draw(day) {
      // Switching to a later-starting family must never advance the as-of date.
      picker.value = day > picker.max ? picker.max : day;
      columns = snapshots(legs,days,picker.value);
      const fallback = columns.filter(c => c.day && c.target !== c.day);
      updateClocks();
      $('.curve-legend').innerHTML = columns.map((c,i) =>
        `<span style="border-left-color:${colors[i]}"><b>${c.label}</b>${esc(c.day || '—')}</span>`).join('');
      $('.curve-legend').title = fallback.map(c => c.label + ' target ' + c.target).join(' · ');
      $('thead').innerHTML = '<tr><th>Tenor</th>' + columns.map(c => '<th>' + c.label + '</th>').join('') + '</tr>';
      $('tbody').innerHTML = legs.map((x,i) => '<tr><td>' + x.tenor + '</td>' +
        columns.map(c => '<td>' + pct(c.values[i]) + '</td>').join('') + '</tr>').join('');
      $('tbody').querySelectorAll('tr').forEach((r,i) => { r.tabIndex = 0; r.onclick = () => readout(i); });
      readout(Math.max(0,legs.findIndex(x => x.meta.id === meta.id)));
      chart?.remove();
      chart = null;
      try {
        if (api) chart = plot(api,$('[data-curve-plot]'),legs,columns,colors,readout);
      } catch { /* the table and exports still work without chart support */ }
      if (!chart) $('[data-curve-plot]').textContent = 'Chart unavailable. See the dated comparison below.';
      for (const button of sheet.querySelectorAll('[data-shape]')) {
        const item = derived(legs,button.dataset.shape,picker.value);
        button.disabled = !item;
        button.onclick = () => {
          if (!item) return;
          close();
          showDerived(item);
        };
      }
      $('section').setAttribute('data-curve-ready','');
    }
    picker.onchange = () => draw(picker.value || meta.last);
    $('[data-reset]').onclick = () => {
      chart?.priceScale('right').applyOptions({autoScale:true});
      chart?.timeScale().fitContent();
    };
    for (const [key, definition] of Object.entries(structures)) {
      const button = document.createElement('button');
      button.dataset.shape = key;
      button.textContent = key + (key === '2s5s10s' ? ' fly' : '');
      button.title = definition.formula;
      $('.curve-links').append(button);
    }
    $('[data-formulas]').textContent = Object.values(structures).map(x => x.formula).join(' · ') +
      '. Requires matching dates on all legs.';
    $('[data-curve-xlsx]').onclick = async () => {
      const items = workbookItems(legs,columns);
      try {
        if (!window.MacroDeskHistoryExport) await import('./history-export.js');
        if (active === close) window.MacroDeskHistoryExport.xlsx(items);
      } catch { issue.textContent = 'Could not prepare workbook.'; }
    };
    $('[data-curve-csv]').onclick = () => {
      const records = [['Tenor','Instrument',...columns.map(c => c.label + ' ' + (c.day || 'unavailable') + ' (%)'),'Source','Unit','Splice','Roll','As of','Source URL',
        'Source locator','Second source','Second URL','Earlier source','Earlier URL','Earlier through','Primary since','Freshness',
        'Full percentile','End percentile']];
      legs.forEach(({tenor,meta:m},i) => records.push([tenor,m.id,...columns.map(c =>
        c.values[i] == null ? '' : c.values[i]/100),m.source,'%',m.splice,m.roll_note,m.last,m.source_url,
        m.source_note,m.second,m.second_source_url,m.prefix,m.prefix_url,m.prefix_last,m.primary_first,
        $('[data-observed="' + i + '"]').textContent,...curveRanks(legs[i],columns)]));
      const cell = v => typeof v === 'number' ? String(v) : '"' +
        String(v ?? '').replace(/[\r\n\t]+/g,' ').replace(/^\s*[=+@-]/, "'$&").replace(/"/g,'""') + '"';
      const csv = records.map(row => row.map(cell).join(',')).join('\r\n');
      const link = document.createElement('a');
      link.href = URL.createObjectURL(new Blob(['\uFEFF',csv],{type:'text/csv;charset=utf-8'}));
      link.download = market + '_' + family + '_' + picker.value + '.csv';
      document.body.append(link);
      link.click();
      link.remove();
      setTimeout(() => URL.revokeObjectURL(link.href),30000);
    };
    draw(asOf || meta.last || picker.max);
  }
  window.MacroDeskCurves = {open,close:() => active?.(),members,snapshots,derived,workbookItems};
})();
