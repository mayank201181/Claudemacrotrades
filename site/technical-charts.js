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

  // A51 Bollinger uses population dispersion, and its cloud at t was calculated at t−26.
  // The source prepends up to 199 native bars to each visible selection for these windows.
  function overlayValues(rows, first, kind) {
    const values = [];
    function mean(end, n) {
      if (end + 1 < n) return null;
      let sum = 0;
      for (let i = end + 1 - n; i <= end; i++) sum += rows[i][4];
      return sum / n;
    }
    function midpoint(end, n) {
      if (end + 1 < n) return null;
      let high = -Infinity, low = Infinity;
      for (let i = end + 1 - n; i <= end; i++) {
        if (!finite(rows[i][2]) || !finite(rows[i][3])) return null;
        high = Math.max(high, rows[i][2]);
        low = Math.min(low, rows[i][3]);
      }
      return (high + low) / 2;
    }
    for (let i = first; i < rows.length; i++) {
      const time = rows[i][0];
      if (kind === 'ichimoku') {
        const base = i - 26;
        const fast = midpoint(base, 9), slow = midpoint(base, 26);
        values.push({time, a: fast == null || slow == null ? null : (fast + slow) / 2, b: midpoint(base, 52)});
      } else if (kind === 'bollinger') {
        const mid = mean(i, 20);
        let spread = null;
        if (mid != null) {
          let variance = 0;
          for (let j = i - 19; j <= i; j++) variance += (rows[j][4] - mid) ** 2;
          spread = 2 * Math.sqrt(variance / 20);
        }
        values.push({time, mid, hi: mid == null ? null : mid + spread, lo: mid == null ? null : mid - spread});
      } else {
        values.push({time, value:mean(i, kind === 'sma50' ? 50 : 200)});
      }
    }
    return values;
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

  function priceFormat(rows, unit, group) {
    const last = Math.abs(rows.at(-1)[4]);
    let precision = 2;
    if (group?.startsWith('FX')) precision = last >= 50 ? 3 : 5;
    if (last > 0 && last < 1 && unit !== 'bp') precision = Math.max(precision, Math.min(8, 4 - Math.floor(Math.log10(last))));
    return {type:'price', precision, minMove:10 ** -precision};
  }

  function mount(host, asset, options = {}) {
    const root = document.createElement('section');
    root.className = 'tc-chart ' + (host.closest('.tc-sheet') ? 'tc-expanded' : 'tc-inline');
    root.setAttribute('aria-label', 'Price chart for ' + asset.id);
    root.innerHTML = '<div class="tc-tools"><div data-frames role="group" aria-label="Candle interval"></div>' +
      '<button type="button" data-tc-reset>Reset zoom</button></div>' +
      '<div class="tc-horizons" role="group" aria-label="Chart horizon"></div>' +
      '<div class="tc-quote" aria-label="Selected observation"></div>' +
      '<div class="tc-stage"><div class="tc-plot" aria-label="Interactive chart"></div><div class="tc-message" role="status"></div></div>' +
      '<div class="tc-meta"><span class="tc-window"></span><span class="tc-unit"></span></div>' +
      '<div class="tc-overlay" role="group" aria-label="Chart overlays"></div>' +
      '<details class="tc-caution" hidden><summary>History caution</summary><p></p></details>' +
      '<div class="tc-credit"><a href="https://www.tradingview.com/" target="_blank" rel="noopener noreferrer">TradingView Lightweight Charts™ · © 2025 TradingView, Inc.</a></div>';
    host.replaceChildren(root);
    const find = s => root.querySelector(s);
    const plot = find('.tc-plot'), quote = find('.tc-quote'), message = find('.tc-message');
    let frame = 'D', horizon = '6M', feed, chart, base, api, first = 0, lineMode = false, mixed;
    let request = 0, controller, disposed = false, dates = [], selected = new Set(), overlays = new Map();
    let unsubscribeRange, unsubscribeCrosshair, lastReadout = null, precision = 2;
    const frames = find('[data-frames]'), horizons = find('.tc-horizons'), overlayGroup = find('.tc-overlay');
    const reset = find('[data-tc-reset]');
    const color = name => getComputedStyle(root).getPropertyValue('--' + name).trim();
    const quoteEl = document.createElement('time');
    const quoteNums = ['O','H','L','C'].map(label => {
      const item = document.createElement('span');
      const n = document.createElement('b');
      item.append(label + ' ', n);
      return {item,n};
    });
    function showQuote(row) {
      if (!row || lastReadout === row) return;
      lastReadout = row;
      quoteEl.dateTime = row[0]; quoteEl.textContent = row[0];
      quoteNums.forEach(({n}, i) => {
        const value = row[i + 1];
        n.textContent = finite(value) ? value.toFixed(precision) : '—';
        n.title = finite(value) ? String(value) : '';
      });
      if (quote.firstChild !== quoteEl) quote.replaceChildren(quoteEl, ...quoteNums.map(c => c.item));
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
        b.disabled = !chart || (k === 'ichimoku' && lineMode); return b;
      }));
      reset.disabled = !chart;
    }
    function clearChart() {
      if (chart) {
        if (unsubscribeRange) chart.timeScale().unsubscribeVisibleLogicalRangeChange(unsubscribeRange);
        if (unsubscribeCrosshair) chart.unsubscribeCrosshairMove(unsubscribeCrosshair);
        chart.remove();
      }
      chart = base = undefined; unsubscribeRange = unsubscribeCrosshair = undefined;
      overlays = new Map(); dates = []; quote.replaceChildren(); lastReadout = null;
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
      if (lineMode) base.applyOptions({color:color('accent')});
      else base.applyOptions({upColor:color('pos'),downColor:color('neg'),wickUpColor:color('pos'),wickDownColor:color('neg')});
      if (mixed) mixed.applyOptions({color:color('accent')});
    }
    function toggleOverlay(kind, enable) {
      if (!enable) {
        const old = overlays.get(kind);
        if (old?.primitive) base.detachPrimitive(old.primitive);
        old?.lines.forEach(line => chart.removeSeries(line));
        overlays.delete(kind); return;
      }
      const points = overlayValues(feed.bars, first, kind);
      const entry = {lines:[]};
      const fields = kind === 'ichimoku' ? [['a','#278c74'],['b','#b96c68']] :
        kind === 'bollinger' ? [['hi','#647ab4'],['mid','#818ca7'],['lo','#647ab4']] :
        [['value',kind === 'sma50' ? '#ba7c26' : '#8a70ba']];
      fields.forEach(([field, tint]) => {
        const series = chart.addSeries(api.LineSeries, {color:tint,lineWidth:1,priceLineVisible:false,lastValueVisible:false,crosshairMarkerVisible:false,priceFormat:priceFormat(feed.bars, feed.unit, asset.group)});
        series.setData(points.map(p => p[field] == null ? {time:p.time} : {time:p.time,value:p[field]}));
        entry.lines.push(series);
      });
      if (kind === 'ichimoku') {
        entry.primitive = cloudFill(points, chart.timeScale(), base, ['rgba(206,89,84,.19)','rgba(39,151,115,.20)']);
        base.attachPrimitive(entry.primitive);
      }
      overlays.set(kind,entry);
    }
    function show(data) {
      clearChart();
      feed = data; frame = data.frame; horizon = data.horizon;
      const bars = data.bars;
      first = data.visibleFrom ? bars.findIndex(r => r[0] >= data.visibleFrom) : 0;
      const visible = first >= 0 ? bars.slice(first) : [];
      if (!visible.length) {
        root.dataset.state = 'empty';
        textStatus(asset.retained ? 'Matching private chart history is unavailable for this saved reading.'
          : 'No completed bars are available for this interval.');
        updateControls(); return;
      }
      dates = visible.map(row => row[0]);
      const candle = row => row.slice(1,4).every(finite);
      lineMode = !visible.some(candle);
      if (lineMode) selected.delete('ichimoku');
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
      const style = {priceLineVisible:false,lastValueVisible:true,priceFormat:format};
      base = lineMode ? chart.addSeries(api.LineSeries,{...style,lineWidth:2}) :
        chart.addSeries(api.CandlestickSeries,{...style,borderVisible:false});
      mixed = undefined;
      base.setData(visible.map(row => lineMode ? {time:row[0], value:row[4]} : candle(row) ?
        {time:row[0],open:row[1],high:row[2],low:row[3],close:row[4]} : {time:row[0]}));
      if (!lineMode && !visible.every(candle)) {
        mixed = chart.addSeries(api.LineSeries,{...style,lineVisible:false,pointMarkersVisible:true,pointMarkersRadius:2,lastValueVisible:false});
        mixed.setData(visible.map(row => candle(row) ? {time:row[0]} : {time:row[0],value:row[4]}));
      }
      onTheme();
      selected.forEach(k => toggleOverlay(k,true));
      const rowsByDate = new Map(visible.map(row => [row[0],row]));
      unsubscribeCrosshair = e => showQuote(rowsByDate.get(iso(e.time)) || visible.at(-1));
      chart.subscribeCrosshairMove(unsubscribeCrosshair);
      unsubscribeRange = range => {
        if (!range || !dates.length) return;
        const left = dates[Math.max(0,Math.min(dates.length - 1, Math.ceil(range.from)))];
        const right = dates[Math.max(0,Math.min(dates.length - 1, Math.floor(range.to)))];
        find('.tc-window').textContent = left === right ? left : left + ' – ' + right;
      };
      chart.timeScale().subscribeVisibleLogicalRangeChange(unsubscribeRange);
      find('.tc-unit').textContent = [lineMode ? 'Close only' : mixed ? 'Candles + close-only points' : 'OHLC', data.unit, data.status && data.status !== 'fresh' ? data.status : ''].filter(Boolean).join(' · ');
      textStatus(''); updateControls(); chart.timeScale().fitContent();
      unsubscribeRange(chart.timeScale().getVisibleLogicalRange());
      showQuote(visible.at(-1));
      root.dataset.state = 'ready';
    }
    async function refresh() {
      const sequence = ++request;
      controller?.abort(); controller = new AbortController();
      clearChart(); root.dataset.state = 'loading'; textStatus('Loading chart…'); updateControls();
      try {
        const query = {asset:asset.id,frame,horizon,build:options.build,signal:controller.signal};
        const load = options.load || (q => window.MacroDeskChartData.load(q.asset,q.frame,q.horizon,q.signal,q.build));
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
        chart?.priceScale('right').applyOptions({autoScale:true}); chart?.timeScale().fitContent();
      } else if (b.dataset.tcFrame) {
        if (frame !== b.dataset.tcFrame) { frame = b.dataset.tcFrame; refresh(); }
      } else if (b.dataset.tcHorizon) {
        if (horizon !== b.dataset.tcHorizon) { horizon = b.dataset.tcHorizon; refresh(); }
      } else if (b.dataset.tcOverlay) {
        const kind = b.dataset.tcOverlay, enable = !selected.has(kind);
        if (enable) selected.add(kind); else selected.delete(kind);
        toggleOverlay(kind,enable); b.setAttribute('aria-pressed', String(enable));
      } else if (b.hasAttribute('data-tc-retry')) refresh();
      else if (b.hasAttribute('data-tc-reload')) window.location.reload();
    });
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
