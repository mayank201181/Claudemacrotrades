/* Private Technicals charts. The public indicator snapshots never carry candle data. */
(() => {
  'use strict';

  const VENDOR = '/vendor/lightweight-charts-5.3.0/lightweight-charts.standalone.production.js';
  const HORIZONS = ['1M', '3M', '6M', '1Y', '2Y', '5Y', '10Y', '20Y', 'ALL'];
  const OVERLAYS = {sma50:'SMA 50', sma200:'SMA 200', bollinger:'Bollinger', ichimoku:'Ichimoku cloud'};
  const HISTORY_KEY = 'macroDeskPriceChart';
  const iso = value => {
    if (typeof value === 'string') return value;
    if (typeof value === 'number') return new Date(value * 1000).toISOString().slice(0, 10);
    return value && [value.year, String(value.month).padStart(2,'0'), String(value.day).padStart(2,'0')].join('-');
  };
  const finite = Number.isFinite;
  let loadLibrary;
  let sheet;

  function library() {
    if (window.LightweightCharts) return Promise.resolve(window.LightweightCharts);
    if (!loadLibrary) loadLibrary = new Promise((resolve, reject) => {
      const script = document.createElement('script');
      script.src = VENDOR;
      script.onload = () => resolve(window.LightweightCharts);
      script.onerror = () => {
        loadLibrary = undefined;
        script.remove();
        reject(Error('Unable to load the chart library.'));
      };
      document.head.append(script);
    });
    return loadLibrary;
  }

  function button(label, dataset, value, pressed) {
    const el = document.createElement('button');
    el.type = 'button';
    el.textContent = label;
    el.dataset[dataset] = value;
    if (pressed != null) el.setAttribute('aria-pressed', String(pressed));
    return el;
  }

  // Legacy releases have candles and warm-up bars but no saved A51 readings.
  // Keep the original finite-window overlays available while authoritative
  // readings load. The unobserved A51 reading remains null.
  function candleBands(id, bars, first) {
    const dates = [], reading = [];
    const lines = id === 'bollinger' ? {bb_lower:[], bb_mid:[], bb_upper:[]} :
      {tenkan:[], kijun:[], cloud_a:[], cloud_b:[]};
    function midpoint(end, n) {
      if (end + 1 < n) return null;
      let high = -Infinity, low = Infinity;
      for (let i = end + 1 - n; i <= end; i++) {
        if (!finite(bars[i][2]) || !finite(bars[i][3])) return null;
        high = Math.max(high, bars[i][2]); low = Math.min(low, bars[i][3]);
      }
      return (high + low) / 2;
    }
    for (let i = first; i < bars.length; i++) {
      dates.push(bars[i][0]); reading.push(null);
      if (id === 'bollinger') {
        const closes = i >= 19 ? bars.slice(i - 19, i + 1).map(row => row[4]) : [];
        const mid = closes.length ? closes.reduce((sum,c) => sum + c, 0) / 20 : null;
        const spread = mid == null ? null : 2 * Math.sqrt(closes.reduce((sum,c) => sum + (c - mid) ** 2, 0) / 20);
        lines.bb_mid.push(mid); lines.bb_lower.push(mid == null ? null : mid - spread);
        lines.bb_upper.push(mid == null ? null : mid + spread);
      } else {
        const fast = midpoint(i - 26, 9), slow = midpoint(i - 26, 26);
        lines.tenkan.push(midpoint(i, 9)); lines.kijun.push(midpoint(i, 26));
        lines.cloud_a.push(fast == null || slow == null ? null : (fast + slow) / 2);
        lines.cloud_b.push(midpoint(i - 26, 52));
      }
    }
    return {dates, reading, lines, events:{}};
  }

  function cloudFill(points, scale, price, colors) {
    const view = {
      zOrder: () => 'bottom',
      renderer: () => ({
        draw(target) {
          const window = scale.getVisibleLogicalRange();
          if (!window) return;
          target.useMediaCoordinateSpace(({context: ctx}) => {
            const paths = [new Path2D(), new Path2D()];
            function quad(side, l, r) {
              const p = paths[side];
              p.moveTo(l.x, l.a); p.lineTo(r.x, r.a);
              p.lineTo(r.x, r.b); p.lineTo(l.x, l.b); p.closePath();
            }
            let left = null;
            const end = Math.min(points.length - 1, Math.ceil(window.to) + 1);
            for (let i = Math.max(0, Math.floor(window.from) - 1); i <= end; i++) {
              const p = points[i];
              if (p.a == null || p.b == null) { left = null; continue; }
              const right = {x:scale.logicalToCoordinate(i), a:price.priceToCoordinate(p.a), b:price.priceToCoordinate(p.b)};
              if (right.x == null || right.a == null || right.b == null) { left = null; continue; }
              if (left) {
                const d0 = left.b - left.a, d1 = right.b - right.a;
                if (d0 * d1 < 0) {
                  const f = d0 / (d0 - d1), y = left.a + (right.a - left.a) * f;
                  const cross = {x:left.x + (right.x - left.x) * f, a:y, b:y};
                  quad(Number(d0 >= 0), left, cross); quad(Number(d1 >= 0), cross, right);
                } else {
                  quad(Number((d0 || d1) >= 0), left, right);
                }
              }
              left = right;
            }
            paths.forEach((path, i) => { ctx.fillStyle = colors[i]; ctx.fill(path); });
          });
        }
      })
    };
    return {paneViews: () => [view]};
  }

  // Native range glyph. Its first (left) and median (right) ticks may lie
  // outside the unweighted interdecile range. All four values affect scaling.
  function printSeries(api) {
    let data, options;
    const renderer = {draw(target, y) {
      if (!data?.visibleRange) return;
      target.useMediaCoordinateSpace(({context: ctx}) => {
        const width = Math.max(.7, Math.min(7, data.barSpacing * .4));
        const segment = (x1, y1, x2, y2, ink, weight) => {
          ctx.strokeStyle = ink; ctx.lineWidth = weight;
          ctx.beginPath(); ctx.moveTo(x1, y1); ctx.lineTo(x2, y2); ctx.stroke();
        };
        for (let i = data.visibleRange.from; i < data.visibleRange.to; i++) {
          const {x, originalData: point} = data.bars[i];
          if (!finite(point.value)) continue;
          segment(x, y(point.p10), x, y(point.p90), options.rangeColor, 1.5);
          segment(x - width, y(point.first), x, y(point.first), options.rangeColor, 1.5);
          segment(x, y(point.value), x + width, y(point.value), options.color, 2.1);
        }
      });
    }};
    return {
      renderer: () => renderer,
      update(next, style) { data = next; options = style; },
      isWhitespace: p => !finite(p.value),
      priceValueBuilder: p => [p.p10, p.p90, p.first, p.value],
      defaultOptions: () => ({...api.customSeriesDefaultOptions, rangeColor:'#77828b'}),
    };
  }

  function priceFormat(rows, unit, group) {
    const last = Math.abs(rows.at(-1)?.[4]);
    let precision = 2;
    if (group?.startsWith('FX')) precision = last >= 50 ? 3 : 5;
    if (last > 0 && last < 1 && unit !== 'bp') precision = Math.max(precision, Math.min(8, 4 - Math.floor(Math.log10(last))));
    return {type:'price', precision, minMove:10 ** -precision};
  }

  function mount(host, asset, options = {}) {
    const studies = window.MacroDeskChartStudies;
    const catalog = new Map((options.catalog || []).map(study => [study.id, study]));
    const root = document.createElement('section');
    root.className = 'tc-chart ' + (host.closest('.tc-sheet') ? 'tc-expanded' : 'tc-inline');
    root.setAttribute('aria-label', 'Price chart for ' + asset.id);
    root.innerHTML = '<div class="tc-tools"><div data-frames role="group" aria-label="Candle interval"></div>' +
      '<details class="tc-study-picker"><summary>Studies</summary><div class="tc-study-list" role="group" aria-label="Chart studies"></div></details>' +
      '<button type="button" data-tc-reset>Reset zoom</button></div>' +
      '<div class="tc-horizons" role="group" aria-label="Chart horizon"></div>' +
      '<div class="tc-quote" aria-label="Selected observation"></div>' +
      '<div class="tc-study-quote" aria-label="Selected study readings"></div>' +
      '<div class="tc-study-status" role="status" hidden></div>' +
      '<div class="tc-stage"><div class="tc-plot" aria-label="Interactive chart"></div><div class="tc-message" role="status"></div></div>' +
      '<div class="tc-meta"><span class="tc-window"></span><span class="tc-unit"></span></div>' +
      '<div class="tc-overlay" role="group" aria-label="Chart overlays"></div>' +
      '<details class="tc-caution" hidden><summary>History caution</summary><p></p></details>' +
      '<div class="tc-credit"><a href="https://www.tradingview.com/" target="_blank" rel="noopener noreferrer">TradingView Lightweight Charts™ · © 2025 TradingView, Inc.</a></div>';
    host.replaceChildren(root);
    const find = s => root.querySelector(s);
    const plot = find('.tc-plot'), quote = find('.tc-quote'), message = find('.tc-message');
    let frame = options.frame === 'W' ? 'W' : 'D', horizon = '6M', feed, chart, base, api, first = 0, lineMode = false, mixed;
    let request = 0, controller, disposed = false, dates = [], studyChart, overlays = new Map();
    const breaksAfter = new Set();
    const selected = new Set(studies.has(options.study) ? [options.study] : []);
    const loaded = new Map(), pending = new Map(), errors = new Set(), localBands = new Set();
    const load = options.load || (q => window.MacroDeskChartData.load(q.asset,q.frame,q.horizon,q.signal,q.build,q.study));
    const picker = find('.tc-study-picker'), studyQuote = find('.tc-study-quote'), studyStatus = find('.tc-study-status');
    studies.populatePicker(find('.tc-study-list'));
    let unsubscribeRange, unsubscribeCrosshair, lastReadout = null, precision = 2;
    const frames = find('[data-frames]'), horizons = find('.tc-horizons'), overlayGroup = find('.tc-overlay');
    const reset = find('[data-tc-reset]');
    const color = name => getComputedStyle(root).getPropertyValue('--' + name).trim();
    const quoteEl = document.createElement('time');
    const sourceEl = document.createElement('span');
    sourceEl.className = 'tc-quote-source';
    const quoteNums = ['O','H','L','C','Prints'].map(label => {
      const item = document.createElement('span');
      const n = document.createElement('b');
      const caption = document.createTextNode(label + ' ');
      item.append(caption, n);
      return {item,n,caption};
    });
    function showStudyQuote() {
      if (!lastReadout || !studyChart) return;
      const date = lastReadout[0];
      studyChart.readout(studyQuote,date);
      for (const [id, overlay] of overlays) {
        const row = document.createElement('div'), name = document.createElement('strong');
        const value = overlay.values.get(date);
        name.textContent = OVERLAYS[id] + ' · ' + (finite(value) ? value.toFixed(precision) : '—');
        row.dataset.quoteStudy = id; row.append(name); studyQuote.append(row);
      }
    }
    function showQuote(row) {
      if (!row || lastReadout === row) return;
      lastReadout = row;
      quoteEl.dateTime = row[0]; quoteEl.textContent = row[0];
      const labels = feed.printSessions ? (frame === 'W'
        ? ['First','Max P90','Min P10','Last median','Prints in valid days']
        : ['First','P90','P10','Median','Prints']) : ['O','H','L','C'];
      const fields = quoteNums.slice(0, labels.length);
      fields.forEach(({caption,n}, i) => {
        caption.textContent = labels[i] + ' ';
        const value = row[i + 1];
        n.textContent = finite(value) ? (i === 4 ? String(value) : value.toFixed(precision)) : '—';
        n.title = finite(value) ? String(value) : '';
      });
      if (quote.firstChild !== quoteEl) quote.replaceChildren(quoteEl, ...fields.map(c => c.item), sourceEl);
      const source = feed.yieldSources?.findLast(([from]) => from <= row[0])?.[1];
      sourceEl.hidden = !source;
      sourceEl.textContent = source ? (row[1] == null ? 'Close-only source · ' : 'Close source · ') + source : '';
      showStudyQuote();
    }
    function updateControls() {
      const available = feed?.available;
      const caution = find('.tc-caution');
      const note = root.classList.contains('tc-expanded') && options.historyNote?.(frame);
      caution.hidden = !note;
      caution.querySelector('p').textContent = note || '';
      frames.replaceChildren(...['D','W'].map(f => {
        const b = button(f === 'D' ? 'Daily' : 'Weekly', 'tcFrame', f, f === frame);
        b.disabled = !available || !(available[f]?.length); return b;
      }));
      horizons.replaceChildren(...HORIZONS.filter(h => available?.[frame]?.includes(h)).map(h =>
        button(h === 'ALL' ? 'All' : h, 'tcHorizon', h, h === horizon)));
      overlayGroup.replaceChildren(...Object.entries(OVERLAYS).map(([k, label]) => {
        const b = button(label, 'tcOverlay', k, selected.has(k));
        b.disabled = !chart; return b;
      }));
      updateStudyControls();
      reset.disabled = !chart;
    }

    function updateStudyControls() {
      for (const b of picker.querySelectorAll('[data-tc-study]')) {
        b.setAttribute('aria-pressed',String(selected.has(b.dataset.tcStudy)));
        b.disabled = !chart;
      }
      for (const b of overlayGroup.children) b.setAttribute('aria-pressed',String(selected.has(b.dataset.tcOverlay)));
      picker.querySelector('summary').textContent = selected.size ? 'Studies (' + selected.size + ')' : 'Studies';
      root.dataset.tcPane = Array.from(selected).find(studies.isLower) || '';
      root.dataset.studiesReady = String(Boolean(chart) && !pending.size && !errors.size);
      studyStatus.replaceChildren();
      if (errors.size) {
        const names = Array.from(errors, studies.label).join(', ');
        const note = Array.from(errors).some(id => localBands.has(id)) ? ' Candle-based bands shown.' : '';
        studyStatus.append(names + ' study history unavailable.' + note + ' ', button('Retry','tcStudyRetry',''));
      } else if (pending.size) {
        studyStatus.textContent = 'Loading ' + Array.from(pending.keys(), studies.label).join(', ') + '…';
      }
      studyStatus.hidden = !studyStatus.hasChildNodes();
      showStudyQuote();
    }
    function clearChart() {
      if (chart) {
        if (unsubscribeRange) chart.timeScale().unsubscribeVisibleLogicalRangeChange(unsubscribeRange);
        if (unsubscribeCrosshair) chart.unsubscribeCrosshairMove(unsubscribeCrosshair);
        chart.remove();
      }
      chart = base = studyChart = undefined; unsubscribeRange = unsubscribeCrosshair = undefined;
      for (const c of pending.values()) c.abort();
      pending.clear(); loaded.clear(); errors.clear(); localBands.clear();
      overlays = new Map(); dates = []; breaksAfter.clear(); quote.replaceChildren(); studyQuote.replaceChildren(); lastReadout = null;
      find('.tc-window').textContent = ''; find('.tc-unit').textContent = '';
    }
    function textStatus(text, action) {
      message.replaceChildren(document.createTextNode(text));
      if (action) message.append(action);
      message.hidden = !text;
    }
    function onTheme() {
      if (!chart) return;
      chart.applyOptions({
        layout:{background:{type:api.ColorType.Solid,color:color('panel')}, textColor:color('muted')},
        grid:{vertLines:{visible:false},horzLines:{color:color('line')}},
        rightPriceScale:{borderColor:color('line')}, timeScale:{borderColor:color('line')},
        crosshair:{vertLine:{color:color('muted'),labelBackgroundColor:color('muted')},horzLine:{color:color('muted'),labelBackgroundColor:color('muted')}}
      });
      if (feed?.printSessions) base.applyOptions({color:color('accent'),rangeColor:color('muted')});
      else if (lineMode) base.applyOptions({color:color('accent')});
      else base.applyOptions({upColor:color('pos'),downColor:color('neg'),wickUpColor:color('pos'),wickDownColor:color('neg')});
      if (mixed) mixed.applyOptions({color:color('accent')});
      studyChart?.theme();
      showStudyQuote();
    }
    // The two standalone A52 SMA toggles only need the existing 199-bar candle
    // warm-up. A51 study selections always use the engine's full-history result.
    function standalone(id) { return id === 'sma50' || id === 'sma200'; }
    function addStandalone(id) {
      const n = id === 'sma50' ? 50 : 200, rows = feed.bars;
      const series = chart.addSeries(api.LineSeries, {color:id === 'sma50' ? '#b77e2b' : '#9878bc',
        lineWidth:1, priceLineVisible:false, lastValueVisible:false, crosshairMarkerVisible:false,
        priceFormat:priceFormat(rows, feed.unit, asset.group)});
      let sum = 0;
      const points = [];
      for (let i = 0; i < rows.length; i++) {
        sum += rows[i][4];
        if (i >= n) sum -= rows[i - n][4];
        if (i < first) continue;
        const time = rows[i][0];
        points.push(i + 1 < n ? {time} : {time,value:sum / n,
          ...(breaksAfter.has(time) ? {color:'transparent'} : {})});
      }
      series.setData(points); overlays.set(id,{series, values:new Map(points.map(p => [p.time, p.value]))});
    }
    async function addStudy(id) {
      if (standalone(id)) { addStandalone(id); return; }
      const c = new AbortController();
      pending.set(id,c); errors.delete(id); updateStudyControls();
      try {
        if ((id === 'bollinger' || id === 'ichimoku') && !loaded.has(id) && !localBands.has(id)) {
          studyChart.add(id, candleBands(id, feed.bars, first));
          localBands.add(id);
          showStudyQuote();
        }
        const data = loaded.get(id) || await load({asset:asset.id, frame, horizon,
          build:options.build, study:id, signal:c.signal});
        if (c.signal.aborted || pending.get(id) !== c) return;
        if (data.asset !== asset.id || data.frame !== frame || data.horizon !== horizon ||
            data.build !== options.build || data.study !== id) throw Error('Mismatched study response');
        if (localBands.delete(id)) studyChart.remove(id);
        studyChart.add(id, data);
        loaded.set(id, data);
      } catch (err) {
        if (c.signal.aborted) return;
        if (!localBands.has(id)) studyChart?.remove(id);
        loaded.delete(id); errors.add(id);
      } finally {
        if (pending.get(id) === c) { pending.delete(id); updateStudyControls(); }
      }
    }
    function removeStudy(id) {
      selected.delete(id); errors.delete(id); localBands.delete(id);
      pending.get(id)?.abort(); pending.delete(id);
      if (overlays.has(id)) { chart.removeSeries(overlays.get(id).series); overlays.delete(id); }
      else studyChart?.remove(id);
    }
    function selectStudy(id) {
      if (selected.has(id)) removeStudy(id);
      else {
        if (studies.isLower(id)) for (const other of selected) if (studies.isLower(other)) removeStudy(other);
        selected.add(id); addStudy(id);
      }
      updateStudyControls();
    }
    function show(data) {
      clearChart();
      feed = data; frame = data.frame; horizon = data.horizon;
      const bars = data.bars;
      first = data.visibleFrom ? bars.findIndex(r => r[0] >= data.visibleFrom) : 0;
      if (first < 0) first = bars.length;
      const visible = bars.slice(first);
      const timeline = data.printSessions || visible;
      // Lightweight Charts colors the outgoing line segment from each point.
      // Preserve contiguous study lines and hide only segments crossing a gap.
      if (data.printSessions) timeline.forEach((row, i) => {
        if (i > 0 && row[4] === null && finite(timeline[i-1][4])) breaksAfter.add(timeline[i-1][0]);
      });
      if (!timeline.length) {
        root.dataset.state = 'empty';
        textStatus(asset.retained ? 'Matching private chart history is unavailable for this saved reading.'
          : 'No completed bars are available for this interval.');
        updateControls(); return;
      }
      dates = visible.map(row => row[0]);
      const candle = row => row.slice(1,4).every(finite);
      lineMode = !visible.some(candle);
      const format = priceFormat(bars, data.unit, asset.group);
      precision = format.precision;
      chart = api.createChart(plot,{
        autoSize:true, localization:{locale:'en-US',timeFormatter:iso},
        layout:{attributionLogo:true,fontFamily:'system-ui, sans-serif',fontSize:11},
        timeScale:{timeVisible:false,secondsVisible:false,rightOffset:0,minBarSpacing:0.01,fixLeftEdge:true,fixRightEdge:true,lockVisibleTimeRangeOnResize:true},
        rightPriceScale:{scaleMargins:{top:.1,bottom:.13},autoScale:true},
        crosshair:{mode:api.CrosshairMode.Normal},
        handleScroll:{mouseWheel:true,pressedMouseMove:true,horzTouchDrag:true,vertTouchDrag:false},
        handleScale:{mouseWheel:true,pinch:true,axisDoubleClickReset:true,axisPressedMouseMove:true}
      });
      // Only the series containing the final close may own the price-axis label.
      const labelOnPoint = !data.printSessions && !lineMode && !candle(visible.at(-1));
      const style = {priceLineVisible:false,lastValueVisible:!labelOnPoint,priceFormat:format};
      base = data.printSessions ? chart.addCustomSeries(printSeries(api), {...style, color:color('accent')}) :
        lineMode ? chart.addSeries(api.LineSeries,{...style,lineWidth:2}) :
        chart.addSeries(api.CandlestickSeries,{...style,borderVisible:false});
      mixed = undefined;
      if (data.printSessions) {
        base.setData(timeline.map(([time,first,p90,p10,value]) =>
          finite(value) ? {time,first,p90,p10,value} : {time}));
      } else base.setData(visible.map(row => lineMode ? {time:row[0], value:row[4]} : candle(row) ?
        {time:row[0],open:row[1],high:row[2],low:row[3],close:row[4]} : {time:row[0]}));
      if (!data.printSessions && !lineMode && !visible.every(candle)) {
        mixed = chart.addSeries(api.LineSeries,{...style,lineVisible:false,pointMarkersVisible:true,pointMarkersRadius:2,lastValueVisible:labelOnPoint});
        mixed.setData(visible.map(row => candle(row) ? {time:row[0]} : {time:row[0],value:row[4]}));
      }
      studyChart = studies.renderer(chart, api, base, dates, format, catalog, color, cloudFill,
        i => mixed && !candle(visible[i]) ? mixed : base, breaksAfter);
      onTheme();
      selected.forEach(addStudy);
      const rowsByDate = new Map(timeline.map(row => [row[0],row]));
      unsubscribeCrosshair = e => showQuote(rowsByDate.get(iso(e.time)) || timeline.at(-1));
      chart.subscribeCrosshairMove(unsubscribeCrosshair);
      unsubscribeRange = range => {
        if (!range) return;
        const left = timeline[Math.max(0,Math.min(timeline.length - 1, Math.ceil(range.from)))][0];
        const right = timeline[Math.max(0,Math.min(timeline.length - 1, Math.floor(range.to)))][0];
        find('.tc-window').textContent = left === right ? left : left + ' – ' + right;
      };
      chart.timeScale().subscribeVisibleLogicalRangeChange(unsubscribeRange);
      const distributionLabel = frame === 'D' ? 'P10–P90 range, first left, median right'
        : 'Weekly range of daily P10–P90, first left, last median right';
      const lastBar = timeline.length ? timeline[timeline.length - 1][0] : '';
      const behind = frame === 'D' && window.MacroDeskLag ? window.MacroDeskLag(lastBar,asset.id) : 0;
      const lagLabel = behind ? `STALE by ${behind} trading day${behind === 1 ? '' : 's'}, last bar ${lastBar}` : data.status && data.status !== 'fresh' ? data.status : '';
      find('.tc-unit').textContent = [data.printSessions ? 'DTCC 5Y print median, not a dealer close · ' + distributionLabel : lineMode ? 'Close only' : mixed ? 'Candles + close-only points' : 'OHLC', data.unit, lagLabel].filter(Boolean).join(' · ');
      find('.tc-unit').classList.toggle('tc-lag', Boolean(behind));
      textStatus(''); updateControls(); chart.timeScale().fitContent();
      unsubscribeRange(chart.timeScale().getVisibleLogicalRange());
      showQuote(timeline.at(-1));
      root.dataset.state = 'ready';
    }
    async function refresh() {
      const sequence = ++request;
      controller?.abort(); controller = new AbortController();
      clearChart(); root.dataset.state = 'loading'; textStatus('Loading chart…'); updateControls();
      try {
        const query = {asset:asset.id,frame,horizon,build:options.build,signal:controller.signal};
        const [kit,data] = await Promise.all([library(),load(query)]);
        if (disposed || sequence !== request) return;
        api = kit;
        if (!data || data.asset !== asset.id || !['D','W'].includes(data.frame) || !Array.isArray(data.bars)) throw Error('Invalid chart response');
        show(data);
      } catch (err) {
        if (disposed || sequence !== request || err?.name === 'AbortError') return;
        clearChart(); feed = undefined; root.dataset.state = 'error'; updateControls();
        if (err?.status === 401 || err?.status === 403) {
          const link = document.createElement('a'); link.href = '/'; link.textContent = 'Open desk sign-in';
          textStatus('A desk session is required for chart history. ', link);
        } else if (err?.status === 409) {
          textStatus('Chart history is unavailable for this indicator update. ', button('Refresh Technicals','tcReload',''));
        } else {
          textStatus('Chart history could not be loaded. ', button('Retry','tcRetry',''));
        }
      }
    }
    root.addEventListener('click', event => {
      const b = event.target.closest('button');
      if (!b || b.disabled) return;
      event.stopPropagation();
      if (b.hasAttribute('data-tc-reset')) {
        chart?.panes().forEach(p => p.priceScale('right').applyOptions({autoScale:true}));
        chart?.timeScale().fitContent();
      } else if (b.dataset.tcFrame) {
        if (frame !== b.dataset.tcFrame) { frame = b.dataset.tcFrame; refresh(); }
      } else if (b.dataset.tcHorizon) {
        if (horizon !== b.dataset.tcHorizon) { horizon = b.dataset.tcHorizon; refresh(); }
      } else if (b.dataset.tcStudy || b.dataset.tcOverlay) {
        selectStudy(b.dataset.tcStudy || b.dataset.tcOverlay);
        if (b.dataset.tcStudy) { picker.open = false; picker.querySelector('summary').focus({preventScroll:true}); }
      } else if (b.hasAttribute('data-tc-study-retry')) Array.from(errors).forEach(addStudy);
      else if (b.hasAttribute('data-tc-retry')) refresh();
      else if (b.hasAttribute('data-tc-reload')) window.location.reload();
    });
    root.addEventListener('keydown', event => {
      if (event.key === 'Escape' && picker.open) {
        event.preventDefault(); event.stopPropagation(); picker.open = false;
        picker.querySelector('summary').focus();
      }
    });
    root.addEventListener('pointerdown', event => { if (!picker.contains(event.target)) picker.open = false; });
    const theme = new MutationObserver(onTheme);
    theme.observe(document.documentElement,{attributes:true,attributeFilter:['data-theme']});
    const preference = window.matchMedia('(prefers-color-scheme: dark)');
    preference.addEventListener('change',onTheme);
    const detach = new MutationObserver(() => { if (!root.isConnected) dispose(); });
    detach.observe(document.body,{childList:true,subtree:true});
    function dispose() {
      if (disposed) return;
      disposed = true; controller?.abort(); detach.disconnect(); theme.disconnect();
      preference.removeEventListener('change',onTheme);
      clearChart(); feed = undefined; root.remove();
    }
    refresh();
    return dispose;
  }

  function open(asset, options = {}) {
    if (sheet) return;
    const dialog = document.createElement('dialog');
    dialog.className = 'tc-sheet';
    const heading = document.createElement('h2');
    heading.id = 'tc-sheet-title'; heading.textContent = asset.id;
    const name = document.createElement('p');
    name.textContent = asset.name || asset.group || '';
    const close = button('Close','tcClose','');
    const head = document.createElement('header'); head.className = 'tc-heading';
    const identity = document.createElement('div'); identity.append(heading,name); head.append(identity,close);
    const body = document.createElement('div'); body.className = 'tc-sheet-body';
    dialog.setAttribute('aria-labelledby',heading.id); dialog.append(head,body);
    const trigger = options.trigger || document.activeElement;
    document.body.append(dialog);
    dialog.showModal();
    const token = asset.id + '/' + Date.now();
    history.pushState({...history.state,[HISTORY_KEY]:token},'');
    const dispose = mount(body,asset,options);
    const ownerWatch = new MutationObserver(() => { if (options.owner && !options.owner.isConnected) finish(true); });
    if (options.owner) ownerWatch.observe(document.body,{childList:true,subtree:true});
    function finish(pop) {
      if (!sheet) return;
      sheet = null;
      window.removeEventListener('popstate',back);
      ownerWatch.disconnect(); dispose(); dialog.close(); dialog.remove();
      if (trigger?.isConnected) trigger.focus({preventScroll:true});
      if (pop && history.state?.[HISTORY_KEY] === token) history.back();
    }
    function back() { if (history.state?.[HISTORY_KEY] !== token) finish(false); }
    dialog.addEventListener('cancel', e => { e.preventDefault(); finish(true); });
    close.addEventListener('click', () => finish(true));
    window.addEventListener('popstate',back);
    sheet = dialog;
    close.focus({preventScroll:true});
  }

  window.MacroDeskCharts = {mount,open};
})();
