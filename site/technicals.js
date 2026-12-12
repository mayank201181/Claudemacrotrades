/* Indicator-first Technicals. All values and rankings refer to completed bars. */
(() => {
  'use strict';

  const BASE = 'https://raw.githubusercontent.com/mayank201181/Claudemacrotrades/technicals-data/';
  const GROUPS = ['All', 'FX G10', 'FX Asia/EM', 'Metals', 'Indices', 'Commodities', 'Rates'];
  const FRAMES = {D: 'Daily', W: 'Weekly'};
  const SIDES = {bull: 'Bullish', bear: 'Bearish', neutral: 'Neutral'};
  const TITLES = {bull: 'Top bullish', bear: 'Top bearish', fresh: 'Most flagged, latest bars'};
  // Fresh window in bars (owner's ask, 12 Dec 2026): 1, 2 (the original count) or 3; fresh1/fresh3 come from the
  // publisher, an older index without them falls back to the 2-bar count.
  const freshKey = (win) => (win === 2 ? 'fresh' : 'fresh' + win);
  const freshOf = (vote, win) => vote[freshKey(win)] ?? vote.fresh;
  const DASH = '—';
  const US_CURVE_LEGS = {US2Y10Y: '10Y minus 2Y', US5Y30Y: '30Y minus 5Y', US2Y30Y: '30Y minus 2Y'};
  const HISTORY_NOTES = {
    USDCNH: 'The source retains anomalous USD/CNH bars from 15 Dec 2025 to 7 Jan 2026. These ranges can distort annual extremes and longer weekly readings.',
    AUDCNH: 'The source retains two anomalous highs in March and August 2025. Weekly ATR-based readings and the ADX/DMI state are sensitive to those bars.'
  };
  function historyNote(asset, frame) {
    if (!asset.historyWarning || (asset.id === 'AUDCNH' && frame === 'D')) return '';
    return HISTORY_NOTES[asset.id] || '';
  }
  const signed = value => value > 0 ? '+' + value : String(value);
  const compareId = (left, right) => left < right ? -1 : left > right ? 1 : 0;
  const reading = value => {
    if (!Number.isFinite(value)) return DASH;
    return String(Number(value.toFixed(value !== 0 && Math.abs(value) < 0.001 ? 6 : 3)));
  };
  const frameDate = (asset, tf) => tf === 'D' ? asset.daily : (asset.weeklySession || asset.weekly);
  const DAY = 86400000;
  const sgtToday = () => Math.floor((Date.now() + 8 * 3600000) / DAY) * DAY;
  const iso = t => new Date(t).toISOString().slice(0, 10);
  const fxHoliday = t => ['01-01', '12-25'].includes(iso(t).slice(5));
  function sessionLag(asset, frame) {
    const date = frameDate(asset, frame);
    if (!date) return null;
    const fx = asset.group?.startsWith('FX') && asset.id !== 'DXY';
    let due = sgtToday() - DAY;
    if (frame === 'W') {
      due -= ((new Date(due).getUTCDay() + 2) % 7) * DAY;
      while (fx && [0,1,2,3,4].some(i => fxHoliday(due - i * DAY))) due -= 7 * DAY;
    }
    if (window.MacroDeskLag?.calendar) {
      // Difference through the Friday label counts the actual last session
      // for each venue, including weeks with a Thursday close.
      const lag = d => window.MacroDeskLag(d, asset.id);
      return Math.max(0, lag(date) - lag(iso(due)));
    }
    // Standalone or rolling deployment with an older shared helper.
    let n = 0;
    for (let t = Date.parse(date) + DAY; t <= due; t += DAY) {
      const w = new Date(t).getUTCDay();
      if (w && w < 6 && !(fx && fxHoliday(t))) n++;
    }
    return n;
  }

  async function fetchFile(path, build) {
    const url = BASE + path + (build ? '?v=' + encodeURIComponent(build) : '');
    const response = await fetch(url, {cache: 'no-cache', credentials: 'omit'});
    if (!response.ok) throw Error('HTTP ' + response.status);
    return response.json();
  }

  // Short chip labels so every study fits on a phone in a few wrapped rows (owner, 5 Dec 2026); full name in the title.
  const SHORT = {rsi:'RSI', macd:'MACD', bollinger:'Bollinger', donchian20:'Donchian 20', donchian55:'Donchian 55',
    sma50200:'50/200', sma535:'5/35', ichimoku:'Ichimoku', outside:'Outside bar', stochastic:'Stochastic',
    adx:'ADX/DMI', td:'DeMark 9/13', sar:'SAR', supertrend:'Supertrend', ema2050:'EMA 20/50', stretch200:'vs 200d',
    highlow52:'52w hi/lo', keltner:'Keltner', cci:'CCI', willr:'Williams %R', contraction:'Inside/NR',
    reversal:'Key reversal', momentum12:'12m mom'};

  // Pegged or tightly managed pairs: left out of every ranking, board and picker (owner, 4 Dec 2026).
  const PEGGED = new Set(['USDTRY', 'USDHKD']);

  function sortBoard(rows, side, win = 2) {
    return rows.filter(({vote}) => side === 'fresh' ? freshOf(vote, win) > 0 :
      (side === 'bull' ? vote.net > 0 : vote.net < 0)).sort((a, b) => {
      const primary = side === 'fresh' ? freshOf(b.vote, win) - freshOf(a.vote, win) :
        (side === 'bull' ? b.vote.net - a.vote.net : a.vote.net - b.vote.net);
      return primary || b.vote.fresh - a.vote.fresh ||
        Math.abs(b.vote.net) - Math.abs(a.vote.net) || compareId(a.asset.id, b.asset.id);
    }).slice(0, 20);
  }

  async function render(el, {esc, active, loadChart}) {
    const host = document.createElement('article');
    host.className = 'ti';
    host.innerHTML = '<p role="status">Loading technical studies…</p>';
    el.replaceChildren(host);
    const here = () => el.contains(host) && active();
    const safe = value => esc(String(value ?? ''));
    let index, studies, assets, currentStudy = '', assetId = '', tf = 'D', group = 'All', freshWin = 2;
    let version = 0, cache = new Map(), restoreRow = '', restoreScroll = 0;
    let disposeChart;
    const expanded = new Set();
    function status(asset, frame) {
      const state = frame === 'D' ? asset.status : asset.weeklyStatus;
      // Offline snapshots without the dashboard clock retain their as-of ranking.
      if (state !== 'fresh' || !index.snapshot_utc || !window.MacroDeskLag) return state;
      const n = sessionLag(asset, frame);
      return n === null ? 'unavailable' : n ? 'stale' : 'fresh';
    }

    const chips = (kind, choices, selected) => choices.map(([id, label]) =>
      `<button type="button" data-${kind}="${safe(id)}" aria-pressed="${selected === id}"${kind === 'study' && studies.has(id) ? ` title="${safe(studies.get(id).name)}"` : ''}>${safe(label)}</button>`
    ).join('');
    const picker = () => '<label class="ti-picker"><span>Asset card</span><select data-picker>' +
      '<option value="">Choose an asset</option>' + GROUPS.slice(1).map(g =>
        `<optgroup label="${safe(g)}">${index.assets.filter(a => a.group === g).map(a =>
          `<option value="${safe(a.id)}"${a.id === assetId ? ' selected' : ''}>${safe(a.id)}${a.name && a.name !== a.id ? ' · ' + safe(a.name) : ''}</option>`
        ).join('')}</optgroup>`).join('') + '</select></label>';

    function controls() {
      const studyChoices = [['', 'Confluence'], ...index.studies.map(s => [s.id, SHORT[s.id] || s.name])];
      return `<header class="ti-heading"><h1>Technicals</h1><p class="ti-asof">Snapshot <time>${safe(index.snapshot_utc ? index.snapshot_utc.slice(0, 16).replace('T', ' ') + ' UTC' : index.as_of)}</time></p></header>
        <div class="ti-nav"><div class="ti-rail" role="group" aria-label="Study">${chips('study', studyChoices, currentStudy)}</div>
        <div class="ti-frames" role="group" aria-label="Timeframe">${Object.entries(FRAMES).map(([id, name]) =>
          `<button type="button" data-frame="${id}" title="${assetId ? 'Asset cards show both timeframes' : name}" aria-label="${name}" aria-pressed="${Boolean(assetId) || id === tf}"${assetId ? ' disabled' : ''}>${id}</button>`).join('')}</div></div>
        <div class="ti-filters">${assetId ? '' : `<div class="ti-groups" role="group" aria-label="Asset class">${chips('group', GROUPS.map(g => [g,g]), group)}</div>`}${picker()}</div>`;
    }

    function barStamp(asset, timeframe) {
      const s = status(asset, timeframe);
      const n = s === 'stale' && sessionLag(asset, timeframe);
      const label = s === 'fresh' ? '' : n ? `stale by ${n} trading day${n === 1 ? '' : 's'}` : (s || 'unavailable');
      return `<small class="ti-stamp"><time>${safe(frameDate(asset, timeframe) || DASH)}</time>${label ? ' · <b class="ti-lag">' + safe(label) + '</b>' : ''}</small>`;
    }
    function chartButton(asset) {
      return `<button type="button" class="ti-chart-button" data-chart="${safe(asset.id)}" aria-label="Open ${safe(asset.id)} chart" title="Open chart"><svg aria-hidden="true" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7"><path d="M5 3v4m0 6v5m7-13v6m0 5v5m7-19v5m0 5v6"/><path d="M3 7h4v6H3zM10 11h4v5h-4zM17 7h4v5h-4z"/></svg></button>`;
    }
    function assetLabel(a, timeframe) {
      const note = historyNote(a,timeframe);
      const warning = note ? '<small class="ti-warning" title="' + safe(note) + '">History caution</small>' : '';
      return `<button type="button" class="ti-open" data-open="${safe(a.id)}" aria-label="Open ${safe(a.id)} asset card">${safe(a.id)}</button>${chartButton(a)}${barStamp(a,timeframe)}${warning}`;
    }
    function badge(state) {
      return state && SIDES[state] ? `<span class="ti-badge ti-${safe(state)}">${SIDES[state]}</span>` : '<span class="ti-muted">Unavailable</span>';
    }
    function flagText(study, ids) {
      return ids.length ? ids.map(id => safe(study.flags[id].label)).join(' · ') : DASH;
    }
    function ages(study, cell) {
      return Object.entries(study.flags).map(([id, def], i) => [id, def.label, cell[3][i]]);
    }
    function lastFlag(study, cell) {
      const previous = ages(study,cell).filter(([, , age]) => Number.isInteger(age));
      if (!previous.length) return DASH;
      const recent = Math.min(...previous.map(([, ,age]) => age));
      return `<span>${safe(previous.filter(([, ,age]) => age === recent).map(([,label]) => label).join(' · '))}</span>
        <small>${recent === 0 ? 'This bar' : recent + (recent === 1 ? ' bar ago' : ' bars ago')}</small>`;
    }
    function coverage() {
      const affected = index.assets.filter(a => (group === 'All' || a.group === group) && status(a,tf) !== 'fresh');
      if (!affected.length) return '';
      return `<details class="ti-coverage"><summary>Stale or unavailable · ${affected.length}</summary><ul>${affected.map(a =>
        `<li>${assetLabel(a,tf)}</li>`).join('')}</ul></details>`;
    }
    function jumpLinks(items) {
      return '<nav class="ti-jumps" aria-label="Jump to section">' + items.map(([id,title]) =>
        `<button type="button" data-jump="${id}">${safe(title)}</button>`).join('') + '</nav>';
    }
    function block(id, title, body) {
      return `<section class="ti-block" data-block="${id}"><h3 tabindex="-1">${safe(title)}</h3>${body}</section>`;
    }
    function makeTable(className, title, names, rows) {
      return `<table class="${className}" aria-label="${safe(title)}"><thead><tr>${names.map(n =>
        `<th scope="col">${safe(n)}</th>`).join('')}</tr></thead><tbody>${rows}</tbody></table>`;
    }
    function boards() {
      const rows = index.assets.filter(a => status(a,tf) === 'fresh' && (group === 'All' || a.group === group))
        .map(asset => ({asset, vote:index.confluence[tf][asset.id]})).filter(r => r.vote.available > 0);
      const sections = Object.entries(TITLES).map(([side,title]) => {
        const fresh = side === 'fresh', win = fresh ? freshWin : 2;
        const leaders = sortBoard(rows, side, win);
        const body = leaders.map(({asset,vote}) => {
          const agreeing = (side === 'bull' ? vote.bull_studies : side === 'bear' ? vote.bear_studies : vote.fresh_studies);
          const names = fresh && win !== 2 ? '' : agreeing.map(id => safe(studies.get(id).name)).join(' · ');
          return `<tr data-row="${safe(asset.id)}"><th scope="row">${assetLabel(asset,tf)}<small class="ti-class">${safe(asset.group)}</small></th>
            <td class="ti-net">${signed(vote.net)}</td><td>${vote.bull}</td><td>${vote.bear}</td><td>${freshOf(vote, win)}</td><td class="ti-agree">${names || (fresh && win !== 2 ? 'see the 2-bar view for study names' : DASH)}</td></tr>`;
        }).join('');
        const label = fresh ? `Most flagged, last ${win} bar${win > 1 ? 's' : ''}` : title;
        const picker = fresh ? `<div class="ti-groups" role="group" aria-label="Fresh window" style="margin:.3rem 0 .5rem">${[1, 2, 3].map(n => `<button type="button" data-fresh="${n}" aria-pressed="${n === win}">${n} bar${n > 1 ? 's' : ''}</button>`).join('')}</div>` : '';
        return block(side, label, picker + (body ? makeTable('ti-leaders',label,['Asset','Net','Bull','Bear','Fresh',fresh ? `New flags by study (${win} bar${win > 1 ? 's' : ''})` : 'Agreeing studies'],body) : '<p class="ti-empty">No qualifying assets in this selection.</p>'));
      }).join('');
      return `<div class="ti-intro"><h2>Confluence</h2><p>Bullish families minus bearish families. Each family counts once per side. Fresh counts families with a new flag on the latest completed bars (pick 1, 2 or 3 on the Most flagged board), including neutral flags; a flag from an earlier bar in the window drops out once it has reversed.</p></div>
        ${jumpLinks(Object.entries(TITLES))}${sections}${coverage()}`;
    }
    function studyRows(entries, study, title) {
      if (!entries.length) return '<p class="ti-empty">No matching assets.</p>';
      return makeTable('ti-ranks',title,['Asset','Reading · ' + study.unit,'State','Latest-bar flags','Last flag'],entries.map(({asset,cell}) =>
        `<tr data-row="${safe(asset.id)}" class="${status(asset,tf) === 'fresh' ? '' : 'ti-stale'}"><th scope="row">${assetLabel(asset,tf)}</th>
          <td class="ti-number" title="${safe(cell[0])}">${reading(cell[0])}</td><td>${badge(cell[1])}</td><td class="ti-flag">${flagText(study,cell[2])}</td><td class="ti-last">${lastFlag(study,cell)}</td></tr>`
      ).join(''));
    }
    function ranking(entries, study, side, direction) {
      const title = side === 'high' ? 'Highest' : 'Lowest';
      const ordered = entries.slice().sort((a,b) => direction * (a.cell[0] - b.cell[0]) || compareId(a.asset.id,b.asset.id));
      const all = expanded.has(side);
      const more = ordered.length > 15 ? `<button type="button" class="ti-more" data-more="${side}" aria-expanded="${all}">${all ? 'Show 15' : 'Show all ' + ordered.length}</button>` : '';
      return block(side, title, studyRows(all ? ordered : ordered.slice(0,15), study, title) + more);
    }
    function studyView(shard) {
      const study = studies.get(currentStudy);
      const entries = index.assets.filter(a => group === 'All' || a.group === group)
        .filter(asset => shard.rows[asset.id]).map(asset => ({asset,cell:shard.rows[asset.id][tf]}));
      const fresh = entries.filter(e => status(e.asset,tf) === 'fresh');
      const ranked = e => status(e.asset,tf) === 'fresh' && Number.isFinite(e.cell[0]) && e.cell[1] != null;
      const usable = entries.filter(ranked);
      const unranked = entries.filter(e => !ranked(e));
      const directions = Object.keys(SIDES).map(side => {
        const matches = fresh.filter(({cell}) => cell[2].some(id => study.flags[id].side === side))
          .sort((a,b) => compareId(a.asset.id,b.asset.id));
        if (side === 'neutral' && !matches.length) return '';
        return `<div class="ti-flag-section" data-side="${side}"><h4>${SIDES[side]} <span>${matches.length}</span></h4>${studyRows(matches,study,SIDES[side] + ' flags')}</div>`;
      }).join('');
      return `<div class="ti-intro"><h2>${safe(study.name)}</h2><p>${safe(study.help)}</p></div>
        ${jumpLinks([['high','Highest'],['low','Lowest'],['flags','Flagging today']])}
        ${ranking(usable,study,'high',-1)}${ranking(usable,study,'low',1)}${block('flags','Flagging today',directions)}
        ${unranked.length ? `<details class="ti-coverage"><summary>Stale or unranked · ${unranked.length}</summary>${studyRows(unranked,study,'Stale or unranked')}</details>` : ''}`;
    }

    function assetCard(shard) {
      const asset = assets.get(assetId), note = historyNote(asset);
      const printMedian = (asset.name || '').includes('DTCC 5Y print median');
      const dataNote = printMedian
        ? 'Studies use the volume-weighted median. The chart shows the first print and the 10th–90th percentile range. Fewer than three trades leaves a gap. Swaps on the same local index can settle locally or in USD, or have undisclosed settlement.'
        : US_CURVE_LEGS[asset.id] ? 'US Treasury par curve, ' + US_CURVE_LEGS[asset.id] + ' in bp. Both yields come from the same dated Treasury observation.'
        : asset.barType === 'close-only' ? 'The latest observation is close-only. Moving averages and crossovers use observed closes. Studies that need a high or low show a dash.' : '';
      const totals = Object.keys(FRAMES).map(frame => {
        const vote = index.confluence[frame][asset.id];
        return `<div class="ti-tally ${status(asset,frame) === 'fresh' ? '' : 'ti-stale'}"><strong>${FRAMES[frame]}</strong> ${barStamp(asset,frame)}
          <p>Net <b>${vote.available ? signed(vote.net) : DASH}</b> · Bull ${vote.bull} · Bear ${vote.bear} · Fresh ${vote.fresh}</p></div>`;
      }).join('');
      function detail(study, frame) {
        const cell = shard.rows[study.id][frame];
        const flags = cell[2].length ? `<div class="ti-card-flags">${flagText(study,cell[2])}</div>` : '';
        const history = ages(study,cell);
        return `<td class="${status(asset,frame) === 'fresh' ? '' : 'ti-stale'}">
          <b class="ti-number" title="${safe(cell[0])}">${reading(cell[0])}</b> ${badge(cell[1])}${barStamp(asset,frame)}<div class="ti-card-text">${safe(cell[4])}</div>${flags}
          ${history.length ? `<details class="ti-history"><summary>Flag ages</summary><dl>${history.map(([,label,age]) =>
            `<dt>${safe(label)}</dt><dd>${Number.isInteger(age) ? age + (age === 1 ? ' bar' : ' bars') : '—'}</dd>`).join('')}</dl></details>` : ''}</td>`;
      }
      const rows = index.studies.map(study => `<tr><th scope="row">${safe(study.name)}<small>${safe(study.unit)}</small></th>${detail(study,'D')}${detail(study,'W')}</tr>`).join('');
      return `<button type="button" class="ti-back" data-back>← Back to ${safe(studies.get(currentStudy)?.name || 'Confluence')}</button><div class="ti-intro">
        <h2 tabindex="-1" data-card-title>${safe(asset.id)}${asset.name && asset.name !== asset.id ? ' · ' + safe(asset.name) : ''}</h2>${chartButton(asset)}<p>${safe(asset.group)}</p>${dataNote ? '<p>' + safe(dataNote) + '</p>' : ''}${note ? '<p class="ti-warning" role="note"><strong>History caution.</strong> ' + safe(note) + '</p>' : ''}</div>
        <div data-asset-chart></div><div class="ti-tallies">${totals}</div>${makeTable('ti-card-table',asset.id + ' studies',['Study','Daily','Weekly'],rows)}`;
    }

    function chartOptions(asset) {
      return {load:loadChart, build:index.build_id, owner:host, catalog:index.studies,
        historyNote: frame => historyNote(asset, frame)};
    }
    function body(html) {
      host.querySelector('[data-content]').innerHTML = html;
    }
    function errorPanel(message, retry) {
      return `<div class="ti-error" role="status"><p>${safe(message)}</p><button type="button" data-retry="${retry}">Retry</button></div>`;
    }
    async function loadIndex(stillCurrent) {
      const snapshot = await fetchFile('indicators.json');
      if (snapshot.schema !== 1 || !snapshot.build_id || !Array.isArray(snapshot.assets) || !Array.isArray(snapshot.studies)) {
        throw Error('Unsupported snapshot');
      }
      if (!stillCurrent()) return;
      index = {...snapshot, assets: snapshot.assets.filter(a => !PEGGED.has(a.id))};
      assets = new Map(index.assets.map(a => [a.id,a]));
      studies = new Map(index.studies.map(s => [s.id,s]));
      cache = new Map();
      if (!studies.has(currentStudy)) currentStudy = '';
      if (!assets.has(assetId)) assetId = '';
    }
    async function draw(refreshed = false) {
      const ticket = ++version;
      const isCurrent = () => ticket === version && here();
      const railOffset = host.querySelector('.ti-rail')?.scrollLeft || 0;
      disposeChart?.();
      disposeChart = undefined;
      host.innerHTML = controls() + '<div data-content aria-live="off"></div>';
      host.querySelector('.ti-rail').scrollLeft = railOffset;
      if (!assetId && !currentStudy) { body(boards()); return; }
      const id = assetId || currentStudy, type = assetId ? 'asset' : 'study';
      const path = (assetId ? 'indicator-assets/' : 'indicator-studies/') + encodeURIComponent(id) + '.json';
      body('<p class="ti-empty" role="status">Loading readings…</p>');
      try {
        if (!cache.has(path)) cache.set(path, fetchFile(path,index.build_id));
        const shard = await cache.get(path);
        if (!isCurrent()) return;
        // The CDN can serve either file from a previous release. A build hash does not imply order.
        if (shard.build_id !== index.build_id) {
          if (!refreshed) {
            await loadIndex(isCurrent);
            if (isCurrent()) await draw(true);
          } else {
            cache.delete(path);
            const title = assetId || studies.get(currentStudy).name;
            body('<div class="ti-intro"><h2>' + safe(title) + '</h2></div>' +
              errorPanel('The study and its dates are from different updates. Retry in a few minutes.', 'index'));
          }
          return;
        }
        if (shard.schema !== 1 || shard[type] !== id || !shard.rows) throw Error('Incompatible shard');
        body(assetId ? assetCard(shard) : studyView(shard));
        if (assetId && window.MacroDeskCharts) {
          const asset = assets.get(assetId);
          disposeChart = window.MacroDeskCharts.mount(host.querySelector('[data-asset-chart]'), asset, chartOptions(asset));
        }
      } catch (err) {
        cache.delete(path);
        if (isCurrent()) body(errorPanel('This snapshot could not be loaded.','page'));
      }
    }

    async function start() {
      const ticket = ++version;
      const isCurrent = () => ticket === version && here();
      try { await loadIndex(isCurrent); if (isCurrent()) await draw(); }
      catch (err) { if (isCurrent()) host.innerHTML = errorPanel('The technicals snapshot is unavailable.','index'); }
    }
    async function openCard(id, origin) {
      if (!assets.has(id)) return;
      if (!assetId) {
        restoreScroll = window.scrollY;
        restoreRow = origin || '';
      }
      assetId = id;
      await draw();
      if (assetId === id && here()) host.querySelector('[data-card-title]')?.focus();
    }
    host.addEventListener('click', async event => {
      const button = event.target.closest('button');
      if (!button) {
        const row = event.target.closest('tr[data-row]');
        if (row) await openCard(row.dataset.row,row.dataset.row);
        return;
      }
      const data = button.dataset;
      if ('chart' in data) {
        const asset = assets.get(data.chart);
        if (asset) {
          const origin = !assetId && currentStudy ? {study:currentStudy, frame:tf} : {};
          window.MacroDeskCharts?.open(asset, {...chartOptions(asset), ...origin, trigger:button});
        }
        return;
      }
      if ('open' in data) { await openCard(data.open,data.open); return; }
      if ('back' in data) {
        assetId = '';
        await draw();
        const focus = [...host.querySelectorAll('[data-open]')].find(btn => btn.dataset.open === restoreRow) || host.querySelector('[data-picker]');
        focus?.focus({preventScroll:true});
        window.scrollTo(0,restoreScroll);
        return;
      }
      if ('jump' in data) {
        const heading = host.querySelector('[data-block="' + data.jump + '"] h3');
        heading?.focus({preventScroll:true});
        heading?.scrollIntoView?.({block:'start'});
        return;
      }
      if ('retry' in data) { await start(); return; }
      if ('more' in data) {
        if (expanded.has(data.more)) expanded.delete(data.more); else expanded.add(data.more);
      } else if ('group' in data) { group = data.group; expanded.clear(); }
      else if ('fresh' in data) { freshWin = Number(data.fresh) || 2; }
      else if ('study' in data) { currentStudy = data.study; assetId = ''; expanded.clear(); }
      else if ('frame' in data) { tf = data.frame; assetId = ''; expanded.clear(); }
      else return;
      const key = ['more','group','fresh','study','frame'].find(k => k in data);
      await draw();
      const next = [...host.querySelectorAll('[data-' + key + ']')].find(b => b.dataset[key] === data[key]);
      next?.focus({preventScroll:true});
    });
    host.addEventListener('change', event => {
      if (event.target.matches('[data-picker]')) {
        if (event.target.value) openCard(event.target.value,'');
        else if (assetId) { assetId = ''; draw(); }
      }
    });
    let checked = sgtToday();
    function resume() {
      if (!here()) document.removeEventListener('visibilitychange', resume);
      else if (!document.hidden && index && checked !== sgtToday()) {
        checked = sgtToday();
        draw();
      }
    }
    document.addEventListener('visibilitychange', resume);
    await start();
  }

  window.MacroDeskTechnicals = {render};
})();
