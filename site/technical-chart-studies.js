/* Presentation of A51 study histories returned by the authenticated candle route. */
(() => {
  'use strict';

  const overlay = 'Price overlays', pane = 'Lower pane', marker = 'Bar markers';
  const STUDIES = {
    sma50200: [overlay, 'SMA 50/200', ['sma50', 'sma200']],
    sma535: [overlay, 'SMA 5/35', ['sma5', 'sma35']],
    ema2050: [overlay, 'EMA 20/50', ['ema20', 'ema50']],
    stretch200: [overlay, 'Price vs SMA 200', ['sma200']],
    bollinger: [overlay, 'Bollinger', ['bb_mid', 'bb_upper', 'bb_lower']],
    keltner: [overlay, 'Keltner', ['ema20', 'keltner_upper', 'keltner_lower']],
    donchian20: [overlay, 'Donchian 20', ['upper', 'lower']],
    donchian55: [overlay, 'Donchian 55', ['upper', 'lower']],
    ichimoku: [overlay, 'Ichimoku', ['tenkan', 'kijun', 'cloud_a', 'cloud_b']],
    sar: [overlay, 'Parabolic SAR', ['sar']],
    supertrend: [overlay, 'Supertrend', ['supertrend']],
    highlow52: [overlay, '52-week high / low', ['prior_year_high', 'prior_year_low']],
    rsi: [pane, 'RSI 14', ['reading'], [30, 70]],
    macd: [pane, 'MACD 12/26/9', ['macd', 'macd_signal', 'macd_hist'], [0]],
    stochastic: [pane, 'Stochastic 14/3/3', ['reading', 'stoch_d'], [20, 80]],
    adx: [pane, 'ADX / DMI', ['reading', 'plus_di', 'minus_di'], [25]],
    cci: [pane, 'CCI 20', ['reading'], [-100, 100]],
    willr: [pane, 'Williams %R', ['reading'], [-80, -20]],
    momentum12: [pane, '12-month momentum', ['reading'], [0]],
    outside: [marker, 'Outside bar', []],
    reversal: [marker, 'Key reversal', []],
    contraction: [marker, 'Inside / NR4 / NR7', []],
    td: [marker, 'DeMark 9/13', []],
  };
  const GROUPS = [overlay, pane, marker];
  const FIELD_NAMES = {
    sma50:'SMA 50', sma200:'SMA 200', sma5:'SMA 5', sma35:'SMA 35', ema20:'EMA 20', ema50:'EMA 50',
    bb_mid:'Mid', bb_upper:'Upper', bb_lower:'Lower', keltner_upper:'Upper', keltner_lower:'Lower',
    upper:'Upper', lower:'Lower', tenkan:'Tenkan', kijun:'Kijun', cloud_a:'Span A', cloud_b:'Span B',
    sar:'SAR', supertrend:'Band', prior_year_high:'52w high', prior_year_low:'52w low',
    macd:'MACD', macd_signal:'Signal', macd_hist:'Histogram', stoch_d:'%D', plus_di:'+DI', minus_di:'−DI',
  };
  const MARKED = new Set(['outside', 'reversal', 'contraction', 'td', 'macd', 'sma50200', 'sma535', 'ema2050', 'stretch200']);
  const SHORT_FLAGS = {golden:'50/200', death:'50/200', price_up:'P/200', price_down:'P/200',
    zero_up:'0', zero_down:'0', signal_up:'Sig', signal_down:'Sig', inside_bar:'IB', nr4:'NR4', nr7:'NR7',
    buy9:'9', buy13:'13', sell9:'9', sell13:'13'};
  const TD_FLAGS = {buy9:'Downside setup 9', sell9:'Upside setup 9',
    buy13:'Downside countdown 13', sell13:'Upside countdown 13'};

  const isLower = id => STUDIES[id]?.[0] === pane;
  const label = id => STUDIES[id][1];
  const has = id => Object.hasOwn(STUDIES, id);

  function populatePicker(host) {
    for (const group of GROUPS) {
      const box = document.createElement('fieldset');
      const legend = document.createElement('legend');
      legend.textContent = group;
      box.append(legend);
      for (const [id, [kind, name]] of Object.entries(STUDIES)) {
        if (kind !== group) continue;
        const button = document.createElement('button');
        button.type = 'button'; button.dataset.tcStudy = id; button.textContent = name;
        button.setAttribute('aria-pressed', 'false');
        box.append(button);
      }
      host.append(box);
    }
  }

  // A chart and its native panes have a single time scale and crosshair. Each
  // entry owns only its series. All event studies share one candle marker layer.
  function renderer(chart, api, base, dates, format, catalog, color, cloudFill, markerSeriesFor, breaksAfter) {
    const entries = new Map(), lookup = new Map(dates.map((date, i) => [date, i]));
    const markerLayers = new Map();
    const lineColor = i => color('tc-line-' + ((i % 4) + 1));
    const flagMeta = (id, flag) => catalog.get(id)?.flags?.[flag];
    function direction(id, flag) {
      return flagMeta(id, flag)?.side ||
        (/down$|^sell|^death$/.test(flag) ? 'bear' : /up$|^buy|^golden$/.test(flag) ? 'bull' : 'neutral');
    }

    function updateMarkers() {
      const groups = new Map();
      for (const [id, entry] of entries) {
        if (!MARKED.has(id)) continue;
        for (const [i, flags] of entry.flags) for (const flag of flags) {
          const side = direction(id, flag), key = i + '/' + side;
          if (!groups.has(key)) groups.set(key, {i, side, labels:new Set()});
          const text = SHORT_FLAGS[flag];
          if (text) groups.get(key).labels.add(text);
        }
      }
      const colors = {bull:color('pos'), bear:color('neg'), neutral:color('warn')};
      const bySeries = new Map();
      for (const {i, side, labels} of Array.from(groups.values()).sort((a, b) => a.i - b.i)) {
        // Mixed histories have genuine close-only observations. Attach their
        // crosses to that day's close instead of a neighboring full candle.
        const target = markerSeriesFor(i);
        if (!bySeries.has(target)) bySeries.set(target, []);
        bySeries.get(target).push({
          time:dates[i], position:side === 'bull' ? 'belowBar' : 'aboveBar',
          shape:side === 'bull' ? 'arrowUp' : side === 'bear' ? 'arrowDown' : 'circle',
          color:colors[side], size:.65, text:Array.from(labels).join('/'),
        });
      }
      for (const [target, layer] of markerLayers) layer.setMarkers(bySeries.get(target) || []);
      for (const [target, points] of bySeries) if (!markerLayers.has(target))
        markerLayers.set(target, api.createSeriesMarkers(target, points));
    }

    function valueAt(data, field) { return field === 'reading' ? data.reading : data.lines[field]; }

    function add(id, data) {
      const [, , fields, levels = []] = STUDIES[id];
      if (!Array.isArray(data.dates) || data.dates.length !== dates.length || data.dates.some((d, i) => d !== dates[i]) ||
        !Array.isArray(data.reading) || data.reading.length !== dates.length || !data.lines || !data.events ||
        fields.some(field => !Array.isArray(valueAt(data, field)) || valueAt(data, field).length !== dates.length))
        throw Error('Study and candle dates differ');
      const entry = {data, flags:new Map(), series:[], levels:[]};
      for (const [flag, offsets] of Object.entries(data.events)) for (const i of offsets) {
        if (!Number.isInteger(i) || i < 0 || i >= dates.length) throw Error('Invalid study event date');
        if (!entry.flags.has(i)) entry.flags.set(i, []);
        entry.flags.get(i).push(flag);
      }
      entries.set(id, entry);
      const nativePane = isLower(id) ? 1 : 0;
      for (const [index, field] of fields.entries()) {
        const histogram = field === 'macd_hist';
        const opts = {
          priceLineVisible:false, lastValueVisible:false, crosshairMarkerVisible:false, lineWidth:2,
          priceFormat:nativePane && id !== 'macd' ? {type:'price', precision:2, minMove:.01} : format,
          color:lineColor(index),
        };
        if (histogram) opts.base = 0;
        if (id === 'sar') Object.assign(opts, {lineVisible:false, pointMarkersVisible:true, pointMarkersRadius:2});
        if (id === 'momentum12') opts.lineType = api.LineType.WithSteps;
        if (index === 0 && levels.length) {
          opts.autoscaleInfoProvider = original => {
            const info = original();
            if (!info?.priceRange) return info;
            return {...info, priceRange:{
              minValue:Math.min(info.priceRange.minValue, ...levels),
              maxValue:Math.max(info.priceRange.maxValue, ...levels),
            }};
          };
        }
        const series = chart.addSeries(histogram ? api.HistogramSeries : api.LineSeries, opts, nativePane);
        const values = valueAt(data, field);
        const up = color('pos'), down = color('neg');
        const points = dates.map((time, i) => {
          const value = values[i];
          if (!Number.isFinite(value)) return {time};
          if (histogram) return {time, value, color:value < 0 ? down : up};
          return breaksAfter?.has(time) && id !== 'sar' ? {time, value, color:'transparent'} : {time, value};
        });
        series.setData(points);
        entry.series.push({series, index, histogram, points});
        if (index === 0) for (const level of levels) {
          entry.levels.push(series.createPriceLine({price:level, color:color('muted'), lineWidth:1,
            lineStyle:api.LineStyle.Dashed, axisLabelVisible:true, title:''}));
        }
      }
      if (id === 'ichimoku') {
        const points = dates.map((time, i) => ({time, a:data.lines.cloud_a[i], b:data.lines.cloud_b[i]}));
        entry.cloud = cloudFill(points, chart.timeScale(), base, ['rgba(206,89,84,.19)', 'rgba(39,151,115,.20)']);
        base.attachPrimitive(entry.cloud);
      }
      if (nativePane) {
        chart.panes()[0].setStretchFactor(2);
        chart.panes()[1].setStretchFactor(1);
      }
      updateMarkers();
    }

    function remove(id) {
      const entry = entries.get(id);
      if (!entry) return;
      if (entry.cloud) base.detachPrimitive(entry.cloud);
      for (const {series} of entry.series) chart.removeSeries(series);
      entries.delete(id);
      updateMarkers();
    }

    function theme() {
      const up = color('pos'), down = color('neg');
      for (const entry of entries.values()) {
        for (const {series, index, histogram, points} of entry.series) {
          if (histogram) {
            for (const p of points) if (Number.isFinite(p.value)) p.color = p.value < 0 ? down : up;
            series.setData(points);
          } else series.applyOptions({color:lineColor(index)});
        }
        for (const line of entry.levels) line.applyOptions({color:color('muted')});
      }
      updateMarkers();
    }

    function readout(host, date, reference = () => 'no close', signed = n => n.toFixed(2)) {
      const i = lookup.get(date), rows = [];
      if (i != null) for (const [id, {data, flags}] of entries) {
        const row = document.createElement('div');
        row.dataset.quoteStudy = id;
        const heading = document.createElement('strong');
        const fields = STUDIES[id][2], unit = catalog.get(id)?.unit;
        const value = data.reading[i];
        const comparison = series => Number.isFinite(series[i-1]) ?
          signed(series[i]-series[i-1]) + ' vs prior' : 'no prior';
        const suffix = unit && !label(id).includes(unit) ? ' ' + unit : '';
        heading.textContent = label(id) + ' · ' + (Number.isFinite(value) ?
          String(value) + suffix + ' · ' + comparison(data.reading) : '—');
        row.append(heading);
        for (const [index, field] of fields.entries()) {
          if (field === 'reading') continue;
          const component = valueAt(data, field)[i];
          if (!Number.isFinite(component)) continue;
          const item = document.createElement('span');
          const tint = field === 'macd_hist' ? color(component < 0 ? 'neg' : 'pos') : lineColor(index);
          item.style.setProperty('--tc-swatch', tint);
          item.className = 'tc-component';
          item.textContent = FIELD_NAMES[field] + ' ' + Number(component.toFixed(format.precision)) +
            ' · ' + (isLower(id) ? comparison(valueAt(data,field)) : reference(component));
          item.title = String(component);
          row.append(item);
        }
        for (const flag of flags.get(i) || []) {
          const note = document.createElement('span');
          note.className = 'tc-event';
          note.textContent = id === 'td' && Object.hasOwn(TD_FLAGS,flag) ? TD_FLAGS[flag] :
            flagMeta(id, flag)?.label || flag.replaceAll('_', ' ');
          row.append(note);
        }
        rows.push(row);
      }
      host.replaceChildren(...rows);
    }

    return {add, remove, theme, readout};
  }

  window.MacroDeskChartStudies = {has, label, isLower, populatePicker, renderer};
})();
