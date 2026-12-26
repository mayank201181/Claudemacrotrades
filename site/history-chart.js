/* Uses the Technicals chart sheet, palette and vendored Lightweight Charts 5.3.
   All tenors and aggregation run on the selected private series in memory. */
(() => {
  'use strict';
  const TENORS = {'1M':1, '3M':3, '6M':6, '1Y':12, '2Y':24, '5Y':60, '10Y':120, '20Y':240};
  const eventFormat = new Intl.DateTimeFormat('en-GB',{year:'numeric',month:'short',day:'numeric',timeZone:'UTC'});
  const eventDay = d => eventFormat.format(new Date(d));
  let loading, active;

  function library() {
    if (window.LightweightCharts) return Promise.resolve(window.LightweightCharts);
    if (!loading) loading = new Promise((resolve, reject) => {
      const script = document.createElement('script');
      script.src = '/vendor/lightweight-charts-5.3.0/lightweight-charts.standalone.production.js';
      script.onload = () => resolve(window.LightweightCharts);
      script.onerror = () => {
        loading = null;
        script.remove();
        reject(Error('Chart library unavailable. Close and try again.'));
      };
      document.head.append(script);
    });
    return loading;
  }

  function start(end, months) {
    const [y,m,d] = end.split('-').map(Number);
    const last = new Date(Date.UTC(y,m-months,0));
    last.setUTCDate(Math.min(d,last.getUTCDate()));
    return last.toISOString().slice(0,10);
  }

  function horizon(first, last) {
    const choices = {};
    for (const [name,months] of Object.entries(TENORS)) {
      const from = start(last,months);
      if (from >= first) choices[name] = from;
    }
    choices.Max = first;
    return choices;
  }

  function interval(from, to) {
    return from < start(to,240) ? 'Monthly' : from < start(to,24) ? 'Weekly' : 'Daily';
  }

  // Keep close-only and OHLC segments distinct even within a splice week.
  // Week boundaries are Monday UTC. Time labels use the last actual session.
  function aggregate(data, from, to, frame, splice) {
    const bars = [], rolls = new Set(data.rolls);
    let bar, key;
    for (let i = 0; i < data.d.length; i++) {
      const date = data.d[i];
      if (date < from) continue;
      if (date > to) break;
      const candle = Number.isFinite(data.o[i]) && Number.isFinite(data.h[i]) && Number.isFinite(data.l[i]);
      const group = frame === 'Monthly' ? date.slice(0,7) :
        frame === 'Weekly' ? Math.floor((Date.parse(date) / 86400000 + 3) / 7) : date;
      if (group !== key || bar.candle !== candle) {
        key = group;
        bar = {first:date, firstClose:data.c[i], candle, rolls:[],
          open:candle ? data.o[i] : null, high:candle ? data.h[i] : null, low:candle ? data.l[i] : null};
        bars.push(bar);
      }
      if (candle) {
        bar.high = Math.max(bar.high, data.h[i]);
        bar.low = Math.min(bar.low, data.l[i]);
      }
      bar.time = date;
      bar.close = data.c[i];
      if (data.forward) bar.derived = [bar.close,data.spot[i],data.forward[i],data.differential[i]];
      if (rolls.has(date)) bar.rolls.push(date);
      if (splice === date) bar.splice = date;
    }
    return bars;
  }

  function change(meta, first, last) {
    if (meta.unit === 'pips') return (last > first ? '+' : '') + (last-first).toFixed(2) + ' pips';
    const rates = meta.asset_class === 'Rates' && meta.unit !== 'price';
    if (!rates && first <= 0) return 'Change n/a';
    const value = rates ? (last - first) * (meta.unit === 'bp' ? 1 : 100) : (last / first - 1) * 100;
    return (value > 0 ? '+' : '') + value.toFixed(2) + (rates ? ' bp' : '%');
  }

  function draw(api, dialog, meta, bars, log, frame, event) {
    const find = selector => dialog.querySelector(selector);
    const style = getComputedStyle(dialog);
    const color = key => style.getPropertyValue('--' + key).trim();
    const last = bars.at(-1);
    const magnitude = Math.abs(last.close);
    const precision = Math.min(9, Math.max(meta.asset_class === 'FX' && magnitude < 50 ? 5 : 2,
      magnitude > 0 ? 4 - Math.floor(Math.log10(magnitude)) : 2));
    const format = {type:'price', precision, minMove:10 ** -precision};
    const chart = api.createChart(find('.tc-plot'), {
      autoSize:true,
      localization:{locale:'en-US',timeFormatter:date => date},
      layout:{background:{type:'solid',color:color('panel')},textColor:color('muted'),fontSize:11,attributionLogo:true},
      grid:{horzLines:{color:color('line')},vertLines:{visible:false}},
      timeScale:{minBarSpacing:0.01,fixLeftEdge:true,fixRightEdge:true,lockVisibleTimeRangeOnResize:true},
      rightPriceScale:{scaleMargins:{top:.11,bottom:.11},autoScale:true,mode:log ? api.PriceScaleMode.Logarithmic : api.PriceScaleMode.Normal},
      crosshair:{mode:api.CrosshairMode.Normal},
      handleScroll:{mouseWheel:true,pressedMouseMove:true,horzTouchDrag:true,vertTouchDrag:false},
      handleScale:{mouseWheel:true,pinch:true,axisDoubleClickReset:true,axisPressedMouseMove:true}
    });

    // Do not join two close-only stretches across an intervening candle.
    for (const candle of [true,false]) {
      if (!bars.some(b => b.candle === candle)) continue;
      const common = {priceFormat:format,priceLineVisible:false,lastValueVisible:last.candle === candle};
      const series = candle ? chart.addSeries(api.CandlestickSeries, {...common,
        upColor:color('pos'),downColor:color('neg'),wickUpColor:color('pos'),wickDownColor:color('neg'),borderVisible:false}) :
        chart.addSeries(api.LineSeries, {...common,color:color('accent'),lineWidth:2,
          pointMarkersVisible:true,pointMarkersRadius:1.4});
      const markers = [];
      series.setData(bars.map((b,i) => {
        const time = b.time;
        if (b.candle !== candle) return {time};
        if (b.rolls.length) markers.push({time,position:'belowBar',shape:'circle',size:.65,color:color('warn')});
        // On longer tenors the marker belongs to the week or month containing the day.
        if (event?.start && b.first <= event.start && event.start <= time)
          markers.push({time,position:'belowBar',shape:'arrowUp',color:color('accent'),text:'Start'});
        if (event && b.first <= event.end && event.end <= time)
          markers.push({time,position:'aboveBar',shape:'arrowDown',color:color('warn'),text:'End'});
        if (candle) return {time,open:b.open,high:b.high,low:b.low,close:b.close};
        return {time,value:b.close,...(bars[i+1]?.candle ? {color:'transparent'} : {})};
      }));
      if (markers.length) api.createSeriesMarkers(series,markers);
    }

    const byTime = new Map(bars.map(b => [b.time,b]));
    const time = find('.tc-quote time'), values = find('.tc-quote').querySelectorAll('b');
    const label = find('[data-events]');
    function readout(b) {
      time.dateTime = b.time;
      time.textContent = event ? eventDay(b.time) : b.time;
      (b.derived || [b.open,b.high,b.low,b.close]).forEach((v,i) => {
        values[i].textContent = v == null ? '—' : b.derived ? String(+v.toPrecision(8)) : v.toFixed(precision);
      });
      label.textContent = [b.splice && 'Splice ' + b.splice, b.rolls.length && 'Roll ' + b.rolls.join(', ')].filter(Boolean).join(' · ');
    }
    // Pin the splice to its bucket even when the chart is too dense for a label above a candle.
    const dates = find('.tc-window'), move = find('[data-change]'), scale = chart.timeScale();
    const splice = bars.find(b => b.splice), marker = find('[data-splice]');
    function positionSplice() {
      const x = splice ? scale.timeToCoordinate(splice.time) : null;
      marker.hidden = x == null || x < 0 || x > scale.width();
      if (marker.hidden) return;
      marker.style.left = x + 'px';
      marker.firstElementChild.style.transform = 'translateX(' + (x < 65 ? 0 : x > scale.width()-65 ? -100 : -50) + '%)';
    }
    scale.subscribeSizeChange(positionSplice);
    function visible(range) {
      if (!range) return;
      positionSplice();
      // fitContent can return a fractional rounding residue at either edge.
      const left = bars[Math.max(0,Math.min(bars.length-1,Math.ceil(range.from-1e-8)))];
      const right = bars[Math.max(0,Math.min(bars.length-1,Math.floor(range.to+1e-8)))];
      dates.textContent = event ? eventDay(left.first) + ' – ' + eventDay(right.time) : left.first + ' – ' + right.time;
      move.textContent = change(meta,left.firstClose,right.close);
    }
    const focus = byTime.get(event?.end) || last;
    // A chart can appear directly under the pointer that selected the date.
    // Keep the selected session in the quote until a real chart gesture.
    let tracking = !event;
    if (event) for (const type of ['pointerdown','pointermove'])
      chart.chartElement().addEventListener(type, () => { tracking = true; }, {capture:true, once:true});
    chart.subscribeCrosshairMove(e => {
      if (tracking) readout(byTime.get(e.time) || focus);
      else if (e.time) chart.clearCrosshairPosition();
    });
    scale.subscribeVisibleLogicalRangeChange(visible);
    scale.fitContent();
    visible(scale.getVisibleLogicalRange());
    readout(focus);
    find('[data-frame]').textContent = frame + ' · ' + meta.unit;
    return chart;
  }

  async function open({meta,data,from,to,lagText,event}) {
    if (active || !data.d.length) return;
    const at = event && data.d.indexOf(event.end);
    if (event && at < 0) throw Error('No bar for this event');
    // A missing start must not reappear on a weekly or monthly candle.
    const marked = event && !data.d.includes(event.start) ? {end:event.end} : event;
    const dialog = document.createElement('dialog');
    dialog.className = 'tc-sheet history-chart';
    dialog.setAttribute('aria-labelledby','history-chart-title');
    dialog.innerHTML = `
      <style>
        .history-chart { overflow-wrap:anywhere; }
        .history-chart .tc-horizons button { flex:1; padding-inline:2px; min-width:30px; }
        .history-chart .tc-horizons [data-tenor="Event"] { flex:0 0 auto; padding-inline:6px; white-space:nowrap; }
        .history-chart .tc-plot { height:clamp(188px,calc(100dvh - 340px),560px); touch-action:none; }
        .history-chart .tc-tools strong { font-size:1.1rem; font-variant-numeric:tabular-nums; }
        .history-chart .tc-quote { gap:.15rem .6rem; min-height:3.3rem; }
        .history-chart .tc-tools strong { color:var(--accent); }
        .history-chart .tc-tools span { flex:1; text-align:left; margin-left:.55rem; color:var(--muted); }
        .history-chart summary { color:var(--warn); }
        .history-chart [data-locator] summary { color:var(--accent); }
        .history-chart .tc-credit { margin-top:.4rem; }
        .history-chart [data-events] { color:var(--warn); }
        .history-chart [data-splice] { position:absolute; inset-block:.3rem 2rem; border-left:1px dashed var(--muted); z-index:2; pointer-events:none; }
        .history-chart [data-splice] span { display:block; padding:.15rem .4rem; border-radius:4px; background:var(--panel-2); color:var(--ink); font-size:.8rem; }
        .history-chart [data-note] { margin:.35rem 0; color:var(--muted); }
        .history-chart [data-log]:disabled { opacity:.5; }
        .history-chart .tc-heading [data-close] { flex:none; white-space:nowrap; }
        .history-chart .tc-heading h2 { font:650 1.24rem/1.25 var(--sans); }
        @media (min-width:700px) { .history-chart .tc-plot { height:clamp(210px,calc(96dvh - 310px),590px); } }
      </style>
      <header class="tc-heading"><div><h2 id="history-chart-title"></h2><p></p></div><button type="button" data-close>Close</button></header>
      <section class="tc-chart tc-expanded" data-state="loading">
        <div class="tc-tools"><strong data-change></strong><span data-frame></span>
          <button type="button" data-log aria-pressed="false">Log</button><button type="button" data-reset data-tc-reset>Reset</button></div>
        <div class="tc-horizons" role="group" aria-label="Chart tenor"></div>
        <div class="tc-meta"><span class="tc-window"></span><span data-shape></span></div>
        <div class="tc-quote"><time></time><span>O <b></b></span><span>H <b></b></span><span>L <b></b></span><span>C <b></b></span></div>
        <div class="tc-stage"><div class="tc-plot" aria-label="Interactive chart"></div><div hidden data-splice><span>Splice</span></div><div class="tc-message" role="status">Loading chart…</div></div>
        <div data-events></div><p data-note></p>
        <details hidden><summary></summary><p></p></details>
        <details data-locator hidden><summary>Source notes</summary><p></p></details>
        <div class="tc-credit"><a href="https://www.tradingview.com/" target="_blank" rel="noopener noreferrer">TradingView Lightweight Charts™ · © 2025 TradingView, Inc.</a></div>
      </section>`;
    const find = selector => dialog.querySelector(selector);
    const last = data.d.at(-1), choices = horizon(data.d[0],last);
    const title = find('.tc-heading p'), section = find('section'), status = find('.tc-message');
    const banner = document.createElement('div');
    banner.className = 'hist-banner';
    banner.setAttribute('role','status');
    const logButton = find('[data-log]'), reset = find('[data-reset]');
    find('h2').textContent = meta.name || meta.id;
    if (event) {
      const label = document.createElement('p');
      label.dataset.start = event.start;
      label.dataset.end = event.end;
      label.textContent = 'Start ' + eventDay(event.start) + (marked.start ? '' : ' (no bar)') +
        ' · End ' + eventDay(event.end);
      label.style.color = 'var(--ink)';
      title.after(label);
    }
    if (meta.source_note) {
      find('[data-locator] p').textContent = meta.source_note;
      find('[data-locator]').hidden = false;
    }
    function updateTitle() {
      const clock = window.MacroDeskHistory?.timing?.(meta);
      const lag = lagText ?? (meta.stale ? 'stale by ' + meta.stale + (meta.stale === 1 ? ' day' : ' days') : '');
      const failure = meta.status === 'mismatch' ? 'source mismatch' : meta.status === 'failed' ? 'update failed' : '';
      if (clock?.banner) {
        banner.textContent = clock.banner;
        if (!banner.parentNode) section.before(banner);
      } else banner.remove();
      const labels = clock ? [clock.banner ? '' : clock.note] : ['As of ' + (event ? eventDay(last) : last), lag, failure];
      title.textContent = [meta.id, ...labels, data.forward && data.origin].filter(Boolean).join(' · ');
      const warn = clock ? !clock.banner && clock.warning : lag || failure;
      title.style.color = warn ? 'var(--warn)' : data.forward ? 'var(--accent)' : '';
    }
    updateTitle();
    if (data.forward) {
      find('.tc-quote').innerHTML = '<time></time><span>Pips <b></b></span><span>Spot <b></b></span>' +
        '<span>Outright <b></b></span><span>Diff. % p.a. <b></b></span>';
    }
    logButton.hidden = meta.unit !== 'price';
    logButton.disabled = reset.disabled = true;
    const trigger = document.activeElement;
    const token = String(Date.now());
    const back = () => { if (history.state?.deskHistoryChart !== token) close(false); };
    let chart, titleTimer, log = false;
    function close(pop = true) {
      if (active !== close) return;
      active = null;
      clearInterval(titleTimer);
      window.removeEventListener('popstate',back);
      chart?.remove();
      dialog.close();
      dialog.remove();
      if (trigger?.isConnected) trigger.focus({preventScroll:true});
      if (pop && history.state?.deskHistoryChart === token) history.back();
    }
    active = close;
    document.body.append(dialog);
    dialog.showModal();
    titleTimer = setInterval(updateTitle,60000);
    history.pushState({...history.state,deskHistoryChart:token},'');
    window.addEventListener('popstate',back);
    dialog.addEventListener('cancel',e => { e.preventDefault(); close(); });
    find('[data-close]').onclick = () => close();
    try {
      const api = await library();
      if (active !== close) return;
      function show(left,right,name) {
        const frame = name === 'Event' ? 'Daily' : interval(left,right);
        const bars = aggregate(data,left,right,frame,meta.splice);
        chart?.remove();
        chart = null;
        find('[data-splice]').hidden = true;
        for (const b of find('.tc-horizons').children) b.setAttribute('aria-pressed',String(name === b.dataset.tenor));
        reset.disabled = !bars.length;
        logButton.disabled = !bars.length || bars.some(b => (b.low ?? b.close) <= 0);
        logButton.title = logButton.disabled ? 'Log requires positive prices' : 'Toggle logarithmic scale';
        if (logButton.disabled) log = false;
        logButton.setAttribute('aria-pressed',String(log));
        status.hidden = !!bars.length;
        if (!bars.length) {
          status.textContent = 'No completed bars in this range.';
          section.dataset.state = 'empty';
          return;
        }
        const has = bars.some(b => b.candle), mixed = has && bars.some(b => !b.candle);
        find('[data-shape]').textContent = mixed ? 'OHLC + close line' : has ? 'OHLC' : 'Close only';
        const rolls = bars.flatMap(b => b.rolls);
        const prefix = meta.bar_type === 'close' ? (meta.prefix || 'Prior source') : 'Close only';
        find('[data-note]').textContent = [meta.source,meta.splice && prefix + ' before ' + meta.splice,
          meta.bar_type !== 'close' && meta.prefix,
          meta.roll_note,meta.checked ? 'Checked vs ' + meta.checked : 'Unchecked'].filter(Boolean).join(' · ');
        find('details').hidden = !rolls.length;
        find('summary').textContent = '● Roll dates (' + rolls.length + ')';
        find('details p').textContent = rolls.join(' · ');
        chart = draw(api,dialog,meta,bars,log,frame,marked);
        section.dataset.state = 'ready';
      }
      const focus = () => show(data.d[Math.max(0,at-60)],data.d[Math.min(data.d.length-1,at+60)],'Event');
      for (const [name,date] of Object.entries(event ? {Event:null,...choices} : choices)) {
        const b = document.createElement('button');
        b.type = 'button';
        b.dataset.tenor = b.textContent = name;
        b.onclick = name === 'Event' ? focus : () => show(date,last,name);
        find('.tc-horizons').append(b);
      }
      reset.onclick = () => {
        chart.priceScale('right').applyOptions({autoScale:true});
        chart.timeScale().fitContent();
      };
      logButton.onclick = () => {
        log = !log;
        logButton.setAttribute('aria-pressed',String(log));
        chart.priceScale('right').applyOptions({mode:log ? api.PriceScaleMode.Logarithmic : api.PriceScaleMode.Normal,autoScale:true});
      };
      const left = from || choices['1Y'] || choices.Max;
      const selected = (!to || to === last) && Object.keys(choices).find(k => choices[k] === left);
      if (event) focus();
      else show(left,to || last,selected);
    } catch {
      section.dataset.state = 'error';
      status.hidden = false;
      status.textContent = 'Chart unavailable. Close and try again.';
    }
  }

  // A chart request can download its renderer in parallel with the private read.
  // open() handles failures and can retry after the failed script has been removed.
  function prepare() { library().catch(() => {}); }

  window.MacroDeskHistoryChart = {open,prepare,close:() => active?.(),aggregate,horizon,interval,change};
})();
