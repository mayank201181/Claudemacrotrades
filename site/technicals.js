/* Macro Desk Technicals. All readings and statistics come from the published snapshot. */
(() => {
  'use strict';

  const BASE = 'https://raw.githubusercontent.com/mayank201181/Claudemacrotrades/technicals-data/';
  const GROUPS = ['FX G10', 'FX Asia/EM', 'Metals', 'Indices', 'Commodities', 'Rates'];
  const LABELS = ['All labels', 'PASS + WATCH', 'PASS only'];
  const INSTRUMENTS = {spot_fx: 'Spot FX', etf: 'ETF', continuous_front_future: 'Continuous front future',
    fitted_yield: 'Fitted yield', curve_spread: 'Curve spread', spot_fixing: 'Spot fixing',
    spot_metal: 'Spot metal', volatility_index: 'Volatility index', index: 'Index', yield: 'Yield'};
  const DASH = '—';
  const batchSize = 80;
  const numeric = Number.isFinite;
  const fixed = (x, places) => numeric(x) ? x.toFixed(places) : DASH;
  const percent = x => numeric(x) ? (x * 100).toFixed(1) + '%' : DASH;
  const meanR = x => numeric(x) ? (x > 0 ? '+' : '') + x.toFixed(2) + 'R' : DASH;
  const titleCase = x => x === 'short' ? 'Short' : x === 'long' ? 'Long' : DASH;
  const stateFields = [
    ['above50', 'Close vs SMA 50'], ['above200', 'Close vs SMA 200'],
    ['tsmom12', '12M momentum'], ['adx14', 'ADX (14)'], ['adx_dir', 'DI direction'],
    ['rsi14', 'RSI (14)'], ['macd', 'MACD vs signal'], ['nr4', 'NR4'],
    ['nr7', 'NR7'], ['inside', 'Inside bar'], ['bb_pct', 'Bandwidth percentile'],
    ['atr_pct', 'ATR percentile'], ['high52_atr', 'Distance to 52W high'],
    ['low52_atr', 'Distance to 52W low']
  ];
  const commonColumns = [
    ['name', 'Signal'], ['mean', 'OOS mean R'], ['label', 'Label'],
    ['n', 'OOS n'], ['hit', 'OOS hit'], ['bars', 'Bars since'],
    ['stop', 'Stop (ATR)'], ['target', 'Target (ATR)']
  ];
  const assetColumns = [...commonColumns, ['is_n', 'IS n'], ['is_hit', 'IS hit'],
    ['is_mean', 'IS mean R'], ['q', 'IS q'], ['live', 'Status']];
  let visit = 0;

  function unpack(columns, rows) {
    if (!Array.isArray(columns) || !Array.isArray(rows)) throw Error('Missing snapshot columns or rows.');
    return rows.map(values => Object.fromEntries(columns.map((key, i) => [key, values[i]])));
  }

  async function request(path, version) {
    const query = version ? '?v=' + encodeURIComponent(version) : '';
    const response = await fetch(BASE + path + query, {cache: 'no-cache', credentials: 'omit'});
    if (!response.ok) throw Error('HTTP ' + response.status);
    return response.json();
  }

  function compare(a, b, key, desc) {
    const left = a[key], right = b[key];
    if (left == null || right == null) return Number(left == null) - Number(right == null);
    const labels = ['PASS', 'WATCH', 'NO EDGE'];
    const order = key === 'label' ? labels.indexOf(left) - labels.indexOf(right)
      : typeof left === 'string' ? left.localeCompare(right) : Number(left) - Number(right);
    return (desc ? -order : order) || a.name.localeCompare(b.name)
      || a.asset.localeCompare(b.asset) || a.timeframe.localeCompare(b.timeframe)
      || a.direction.localeCompare(b.direction);
  }

  function formatStat(key, value) {
    if (key === 'mean' || key === 'is_mean') return meanR(value);
    if (key === 'hit' || key === 'is_hit') return percent(value);
    if (key === 'stop' || key === 'target') return fixed(value, 2);
    if (key === 'q') return fixed(value, 3);
    if (key === 'live') return value == null ? 'Unavailable' : value ? 'Live' : 'Inactive';
    return value ?? DASH;
  }

  function stateReading(key, value) {
    if (value == null) return DASH;
    if (typeof value === 'boolean') return value ? 'Yes' : 'No';
    if (!numeric(value)) return String(value);
    if (key.endsWith('_pct')) return fixed(value, 1) + '%';
    if (key.endsWith('_atr')) return fixed(value, 2) + ' ATR';
    return Number(value.toFixed(1)).toString();
  }

  async function render(el, {esc, active}) {
    const token = ++visit;
    const host = document.createElement('article');
    host.className = 'te';
    el.replaceChildren(host);
    const current = () => token === visit && active() && el.contains(host);
    const text = value => esc(String(value ?? ''));
    const chip = (key, value, activeValue) => '<button type="button" data-' + key + '="' +
      text(value) + '" aria-pressed="' + (activeValue === value) + '">' + text(value) + '</button>';
    let index, catalog, assets, liveRows, endedRows, observer, requestId = 0;
    let asset = '', group = 'All', label = 'All labels', sortKey = 'mean', descending = true;
    let shard = null, helpTrigger = null;
    const assetCache = new Map();
    let sections = [];

    function enrich(row) {
      const spec = catalog.get(row.id);
      if (!spec || !assets.has(row.asset)) throw Error('A signal refers to an unknown catalogue entry or asset.');
      return {...row, name: spec.name, direction: spec.direction, timeframe: spec.timeframe};
    }

    function matches(row) {
      return (group === 'All' || assets.get(row.asset).group === group)
        && (label === 'All labels' || row.label === 'PASS'
          || (label === 'PASS + WATCH' && row.label === 'WATCH'));
    }

    function picker() {
      const groups = group === 'All' ? GROUPS : [group];
      const options = groups.map(g => {
        const rows = [...assets.values()].filter(a => a.group === g);
        if (!rows.length) return '';
        const opts = rows.map(a => '<option value="' + text(a.id) + '"' +
          (a.id === asset ? ' selected' : '') + '>' + text(a.name === a.id || !a.name
            ? a.id : a.id + ' · ' + a.name) + '</option>').join('');
        return '<optgroup label="' + text(g) + '">' + opts + '</optgroup>';
      }).join('');
      return '<label class="te-picker">Asset<select data-picker><option value="">Today · all matching assets</option>' +
        options + '</select></label>';
    }

    function header() {
      return '<header class="te-head"><div><h1>Technicals</h1><span class="te-dateline">Snapshot ' +
        text(index.snapshot_utc ? index.snapshot_utc.slice(0, 16).replace('T', ' ') + ' UTC' : index.as_of) + '</span></div>' + picker() + '</header>' +
        '<div class="te-filters"><div class="te-chips" role="group" aria-label="Asset class">' +
        ['All', ...GROUPS].map(g => chip('group', g, group)).join('') + '</div>' +
        '<div class="te-chips" role="group" aria-label="Test label">' +
        LABELS.map(l => chip('label', l, label)).join('') + '</div></div>';
    }

    function coverage() {
      const issues = [...assets.values()].filter(a => (group === 'All' || a.group === group) &&
        (a.statusDetail || (a.weeklyStatus && a.weeklyStatus !== 'fresh') ||
        (a.status && !['fresh', 'ok', 'current', 'complete', 'available'].includes(String(a.status).toLowerCase()))));
      if (!issues.length) return '';
      return '<details class="te-coverage"><summary>Coverage notes (' + issues.length + ')</summary><ul>' +
        issues.map(a => '<li><button class="te-link" data-asset="' + text(a.id) + '">' +
        text(a.id) + '</button> · ' + text(a.statusDetail || ('Weekly ' + (a.weeklyStatus || a.status))) + '</li>').join('') + '</ul></details>';
    }

    function statePanel() {
      const state = shard.state || {};
      const format = (key, frame) => text(stateReading(key, state[frame]?.[key]));
      const rows = stateFields.map(([key, name]) => '<tr><th scope="row">' + name +
        '</th><td>' + format(key, 'D') + '</td><td>' + format(key, 'W') + '</td></tr>').join('');
      return '<section class="te-state"><h2>Current state</h2><table><thead><tr><th>Indicator</th><th>Daily</th><th>Weekly</th>' +
        '</tr></thead><tbody>' + rows + '</tbody></table></section>';
    }

    function optionHTML(key, value) {
      return '<option value="' + key + '"' + (sortKey === key ? ' selected' : '') + '>' + value + '</option>';
    }

    function sortControls() {
      return '<div class="te-sort"><label>Sort by <select data-sort-select>' +
        assetColumns.map(([k, name]) => optionHTML(k, name)).join('') +
        '</select></label><button type="button" data-order aria-label="Reverse sort direction">' +
        (descending ? 'Descending ↓' : 'Ascending ↑') + '</button></div>';
    }

    function addTable(title, rows, isAsset, empty) {
      const slot = sections.length, columns = isAsset ? assetColumns : commonColumns;
      sections.push({rows, columns, loaded: 0, isAsset});
      const heads = columns.map(([key, name]) => {
        if (!isAsset) return '<th scope="col">' + name + '</th>';
        const sorted = key === sortKey;
        return '<th scope="col"' + (sorted ? ' aria-sort="' + (descending ? 'descending' : 'ascending') + '"' : '') +
          '><button type="button" data-sort="' + key + '">' + name +
          (sorted ? (descending ? ' ↓' : ' ↑') : '') + '</button></th>';
      }).join('');
      return '<section data-section="' + slot + '"><div class="te-sec-head"><h2>' + title + '</h2><span>' +
        rows.length.toLocaleString('en-GB') + '</span></div>' + (isAsset ? sortControls() : '') +
        (rows.length ? '<div class="te-scroll"><table class="te-table" aria-label="' + title +
          '"><thead><tr>' + heads + '</tr></thead><tbody></tbody></table></div>' +
          '<button type="button" class="te-next" data-next="' + slot + '">Show more rows</button>'
          : '<p class="te-empty">' + empty + '</p>') + '</section>';
    }

    function rowHTML(row, section) {
      const name = '<button class="te-name" type="button" data-help="' + text(row.id) +
        '" aria-haspopup="dialog" title="' + text(catalog.get(row.id).definition) + '">' + text(row.name) + '</button>';
      const symbol = section.isAsset ? '' : '<button type="button" class="te-link" data-asset="' +
        text(row.asset) + '">' + text(row.asset) + '</button><span> · </span>';
      const marker = ['new', 'ended'].includes(row.marker) ? '<span class="te-mark ' +
        row.marker + '">' + (row.marker === 'new' ? 'New today' : 'Ended today') + '</span>' : '';
      const identity = name + '<div class="te-sub">' + symbol + text(row.timeframe) + ' · ' +
        titleCase(row.direction) + (marker ? ' ' + marker : '') + '</div>';
      const cells = section.columns.map(([key, label]) => {
        if (key === 'name') return '<th scope="row" class="te-id">' + identity + '</th>';
        const value = text(formatStat(key, row[key]));
        const content = key === 'label' ? '<span class="te-label ' +
          (value === 'PASS' ? 'te-pass' : value === 'WATCH' ? 'te-watch' : 'te-neutral') +
          '">' + value + '</span>' : value;
        return '<td data-field="' + key + '" data-caption="' + label + '">' + content + '</td>';
      }).join('');
      return '<tr data-id="' + text(row.id) + '">' + cells + '</tr>';
    }

    function loadRows(slot) {
      const section = sections[slot];
      const target = host.querySelector('[data-section="' + slot + '"]');
      const tbody = target?.querySelector('tbody'), button = target?.querySelector('[data-next]');
      if (!section || !tbody || !button) return;
      const end = Math.min(section.loaded + batchSize, section.rows.length);
      tbody.insertAdjacentHTML('beforeend', section.rows.slice(section.loaded, end).map(r => rowHTML(r, section)).join(''));
      section.loaded = end;
      button.hidden = end === section.rows.length;
      if (button.hidden) observer?.unobserve(button);
      else {
        button.textContent = 'Show next ' + Math.min(batchSize, section.rows.length - end) + ' of ' +
          (section.rows.length - end).toLocaleString('en-GB') + ' remaining';
        observer?.observe(button);
      }
    }

    function issue(message, action) {
      return '<div class="te-issue" role="status"><p>' + text(message) +
        '</p><button type="button" data-retry="' + action + '">Retry</button></div>';
    }

    function paint() {
      observer?.disconnect();
      sections = [];
      const byRank = (a, b) => compare(a, b, 'mean', true);
      let body = '';
      if (!asset) {
        const rows = liveRows.filter(matches).sort(byRank);
        body = coverage() + addTable('Today', rows.filter(r => ['PASS', 'WATCH'].includes(r.label)), false,
          'No matching PASS or WATCH signals are live on the latest completed bars.') +
          addTable('Also live today', rows.filter(r => !['PASS', 'WATCH'].includes(r.label)), false,
            'No other live signals match the filters.');
        const ended = endedRows.filter(matches).sort(byRank);
        if (ended.length) body += addTable('Ended today', ended, false, '');
      } else {
        const a = assets.get(asset);
        body = '<div class="te-asset-head"><h2>' + text(a.name || a.id) + '</h2><span>' + text(a.id) +
          ' · ' + text([a.group, INSTRUMENTS[a.instrumentType] || a.instrumentType, a.unit, a.barType === 'close-only' ? 'Close only' : ''].filter(Boolean).join(' · ')) + '</span></div><p class="te-dateline">Completed bars · Daily ' +
          text(a.daily || DASH) + ' · Week ending ' + text(a.weekly || DASH) +
          (a.weeklyStatus && a.weeklyStatus !== 'fresh' ? ' (' + text(a.weeklyStatus) + ')' : '') + '</p>' +
          (a.statusDetail ? '<p class="te-note">' + text(a.statusDetail) + '</p>' : '');
        if (shard?.error) body += issue(shard.error, 'asset');
        else if (!shard) body += '<p role="status">Loading asset readings…</p>';
        else {
          const rows = shard.rows.filter(matches).sort((a, b) => compare(a, b, sortKey, descending));
          body += statePanel() + addTable('Signal catalogue', rows, true, 'No signals match the selected label.');
        }
      }
      host.innerHTML = header() + body +
        '<dialog class="te-help" aria-labelledby="te-help-title"><h2 id="te-help-title"></h2><p></p>' +
        '<button type="button" data-close>Close</button></dialog>';
      sections.forEach((_, i) => loadRows(i));
    }

    async function selectAsset(id) {
      if (id && !assets.has(id)) return;
      const revision = ++requestId;
      asset = id;
      shard = assetCache.get(id) || null;
      paint();
      if (!id || shard) return;
      try {
        const result = await request('assets/' + encodeURIComponent(id) + '.json', index.build_id || index.as_of);
        if (!current() || revision !== requestId) return;
        if (result.as_of !== index.as_of || (index.build_id && result.build_id !== index.build_id)) {
          throw Error('The publication changed while loading this asset. Reload the snapshot.');
        }
        if (result.asset !== id) throw Error('Asset identifier mismatch.');
        result.rows = unpack(result.columns, result.rows).map(r => enrich({...r, asset: id}));
        shard = result;
        assetCache.set(id, result);
      } catch (err) {
        if (!current() || revision !== requestId) return;
        shard = {error: err.message};
      }
      paint();
    }

    async function start(wantedAsset = '') {
      const revision = ++requestId;
      observer?.disconnect();
      host.innerHTML = '<h1>Technicals</h1><p role="status">Loading technicals snapshot…</p>';
      assetCache.clear();
      try {
        const next = await request('index.json');
        if (!current() || revision !== requestId) return;
        if (next.schema !== 1 || !next.as_of || !Array.isArray(next.catalog) || !Array.isArray(next.assets)) {
          throw Error('Unsupported technicals snapshot.');
        }
        index = next;
        catalog = new Map(index.catalog.map(s => [s.id, s]));
        assets = new Map(index.assets.map(a => [a.id, a]));
        liveRows = unpack(index.columns, index.live).map(enrich);
        endedRows = unpack(index.columns, index.ended).map(enrich);
        await selectAsset(assets.has(wantedAsset) ? wantedAsset : '');
      } catch (err) {
        if (current()) host.innerHTML = '<h1>Technicals</h1>' + issue('Snapshot unavailable. ' + err.message, 'index');
      }
    }

    function setSort(key, reverse) {
      if (!assetColumns.some(([k]) => k === key)) return;
      descending = reverse ? !descending : !['name', 'label', 'q'].includes(key);
      sortKey = key;
      paint();
    }

    function closeHelp() {
      const dialog = host.querySelector('dialog');
      if (dialog?.open && typeof dialog.close === 'function') dialog.close();
      else dialog?.removeAttribute('open');
      helpTrigger?.focus();
      helpTrigger = null;
    }

    host.addEventListener('click', event => {
      const button = event.target.closest('button');
      if (!button) return;
      const d = button.dataset;
      if ('help' in d) {
        const spec = catalog.get(Number(d.help));
        if (!spec) return;
        const dialog = host.querySelector('dialog');
        dialog.querySelector('h2').textContent = spec.name + ' · ' + spec.timeframe + ' · ' + titleCase(spec.direction);
        dialog.querySelector('p').textContent = spec.definition;
        helpTrigger = button;
        if (typeof dialog.showModal === 'function') dialog.showModal();
        else dialog.setAttribute('open', '');
        dialog.querySelector('button').focus();
      } else if ('close' in d) closeHelp();
      else if ('asset' in d) selectAsset(d.asset);
      else if ('group' in d) {
        group = d.group;
        if (asset && group !== 'All' && assets.get(asset).group !== group) selectAsset('');
        else paint();
      } else if ('label' in d) {
        label = d.label;
        paint();
      } else if ('sort' in d) setSort(d.sort, d.sort === sortKey);
      else if ('order' in d) setSort(sortKey, true);
      else if ('next' in d) loadRows(Number(d.next));
      else if ('retry' in d) start(d.retry === 'asset' ? asset : '');
    });
    host.addEventListener('change', event => {
      if (event.target.matches('[data-picker]')) selectAsset(event.target.value);
      else if (event.target.matches('[data-sort-select]')) setSort(event.target.value, false);
    });
    host.addEventListener('keydown', event => {
      if (event.key === 'Escape' && host.querySelector('dialog[open]')) {
        event.preventDefault();
        closeHelp();
      }
    });
    if (typeof IntersectionObserver !== 'undefined') {
      observer = new IntersectionObserver(entries => {
        entries.forEach(entry => {
          if (entry.isIntersecting && current() && host.contains(entry.target)) {
            loadRows(Number(entry.target.dataset.next));
          }
        });
      }, {rootMargin: '400px'});
    }
    await start();
  }

  window.MacroDeskTechnicals = {render};
})();
